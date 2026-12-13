from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import schemas
from ..audit import log_action
from ..database import get_db
from ..models import ApplicantProfile, Role, User
from ..security import MANAGERS, get_current_user, hash_password, require_roles

router = APIRouter(prefix="/api/users", tags=["Usuarios"])


@router.get("", response_model=schemas.Page[schemas.UserOut])
def list_users(role: Role | None = None, q: str | None = None, skip: int = 0, limit: int = Query(50, le=500),
               user: User = Depends(require_roles(*MANAGERS)), db: Session = Depends(get_db)):
    """Administrador: todos. Coordinador: solo puede listar tutores y postulantes (para asignaciones)."""
    stmt = select(User)
    if user.role == Role.coordinator:
        stmt = stmt.where(User.role.in_([Role.tutor, Role.applicant, Role.coordinator]))
    if role:
        stmt = stmt.where(User.role == role)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(func.lower(User.full_name).like(like), func.lower(User.email).like(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(stmt.order_by(User.full_name).offset(skip).limit(limit)).all()
    return {"items": items, "total": total}


@router.post("", response_model=schemas.UserOut, status_code=201)
def create_user(data: schemas.UserCreate, admin: User = Depends(require_roles(Role.admin)),
                db: Session = Depends(get_db)):
    user = User(email=data.email.lower(), full_name=data.full_name, phone=data.phone, role=data.role,
                hashed_password=hash_password(data.password))
    if data.role == Role.applicant:
        user.profile = ApplicantProfile()
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya existe una cuenta con ese correo")
    log_action(db, admin, "user_created", "user", user.id, f"Creó el usuario {user.email} con rol {user.role.value}",
               data={"role": user.role.value})
    db.commit()
    return user


@router.patch("/{user_id}", response_model=schemas.UserOut)
def update_user(user_id: int, data: schemas.UserUpdate, admin: User = Depends(require_roles(Role.admin)),
                db: Session = Depends(get_db)):
    user = db.get(User, user_id) or _404()
    changes = data.model_dump(exclude_unset=True)
    if user.id == admin.id and (changes.get("is_active") is False or changes.get("role", Role.admin) != Role.admin):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No puede desactivarse ni quitarse el rol a sí mismo")
    before = {k: getattr(user, k).value if hasattr(getattr(user, k), "value") else getattr(user, k)
              for k in changes if k != "password"}
    for k, v in changes.items():
        if k == "password":
            user.hashed_password = hash_password(v)
        else:
            setattr(user, k, v)
    if user.role == Role.applicant and user.profile is None:
        user.profile = ApplicantProfile()
    log_action(db, admin, "user_updated", "user", user.id, f"Actualizó el usuario {user.email}",
               data={"before": before, "after": {k: (v.value if hasattr(v, "value") else v)
                                                 for k, v in changes.items() if k != "password"}})
    db.commit()
    return user


@router.put("/me/profile", response_model=schemas.MeOut)
def update_my_profile(data: schemas.ProfileIn, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    changes = data.model_dump(exclude_unset=True)
    for k in ("full_name", "phone"):
        if k in changes and changes[k] is not None:
            setattr(user, k, changes.pop(k))
        else:
            changes.pop(k, None)
    if changes:
        if user.role != Role.applicant:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Solo los postulantes tienen perfil académico")
        if user.profile is None:
            user.profile = ApplicantProfile()
        for k, v in changes.items():
            setattr(user.profile, k, v)
    try:
        log_action(db, user, "profile_updated", "user", user.id, "Actualizó su perfil",
                   applicant_id=user.id if user.role == Role.applicant else None,
                   data={k: str(v) for k, v in data.model_dump(exclude_unset=True).items()})
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "El documento de identidad ya está registrado")
    return user


@router.get("/{user_id}", response_model=schemas.MeOut)
def get_user(user_id: int, _: User = Depends(require_roles(*MANAGERS)), db: Session = Depends(get_db)):
    return db.get(User, user_id) or _404()


def _404():
    raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuario no encontrado")
