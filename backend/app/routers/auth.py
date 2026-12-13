from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import schemas
from ..audit import log_action
from ..database import get_db
from ..models import ApplicantProfile, Role, User
from ..security import create_access_token, get_current_user, hash_password, verify_password
from ..services.notifications import notify
from ..utils import utcnow

router = APIRouter(prefix="/api/auth", tags=["Autenticación"])


@router.post("/register", response_model=schemas.Token, status_code=201)
def register(data: schemas.RegisterIn, db: Session = Depends(get_db)):
    """Registro público: siempre crea un usuario con rol Postulante."""
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya existe una cuenta con ese correo")
    user = User(email=email, full_name=data.full_name.strip(), phone=data.phone, role=Role.applicant,
                hashed_password=hash_password(data.password), last_login_at=utcnow())
    user.profile = ApplicantProfile()
    db.add(user)
    db.flush()
    log_action(db, user, "user_registered", "user", user.id, f"Registro del postulante {user.full_name}",
               applicant_id=user.id)
    notify(db, user, "registration", "Registro completado",
           f"Hola {user.full_name},\n\nTu cuenta en la plataforma fue creada correctamente. "
           f"Completa tu perfil y selecciona el programa de maestría al que postulas.",
           dedupe_key=f"registration:{user.id}", applicant_id=user.id)
    db.commit()
    return schemas.Token(access_token=create_access_token(user), user=schemas.UserOut.model_validate(user))


@router.post("/login", response_model=schemas.Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == form.username.lower()))
    if not user or not verify_password(form.password, user.hashed_password):
        log_action(db, None, "login_failed", "user", user.id if user else None,
                   f"Intento de inicio de sesión fallido para {form.username}")
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Correo o contraseña incorrectos")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "La cuenta está desactivada")
    user.last_login_at = utcnow()
    log_action(db, user, "login", "user", user.id, f"Inicio de sesión de {user.full_name}",
               applicant_id=user.id if user.role == Role.applicant else None)
    db.commit()
    return schemas.Token(access_token=create_access_token(user), user=schemas.UserOut.model_validate(user))


@router.get("/me", response_model=schemas.MeOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/change-password", status_code=204)
def change_password(data: schemas.PasswordChange, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    if not verify_password(data.current_password, user.hashed_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "La contraseña actual no es correcta")
    user.hashed_password = hash_password(data.new_password)
    log_action(db, user, "password_changed", "user", user.id, "Cambio de contraseña")
    db.commit()
