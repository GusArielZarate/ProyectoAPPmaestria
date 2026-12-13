"""Autenticación JWT, hash de contraseñas y dependencias de autorización por rol."""
from datetime import timedelta

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_db
from .models import Role, User
from .utils import utcnow

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(user: User) -> str:
    s = get_settings()
    expire = utcnow() + timedelta(minutes=s.access_token_expire_minutes)
    payload = {"sub": str(user.id), "role": user.role.value, "exp": expire}
    return jwt.encode(payload, s.secret_key, algorithm=s.jwt_algorithm)


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    s = get_settings()
    cred_exc = HTTPException(status.HTTP_401_UNAUTHORIZED, "Credenciales inválidas o sesión expirada",
                             headers={"WWW-Authenticate": "Bearer"})
    try:
        payload = jwt.decode(token, s.secret_key, algorithms=[s.jwt_algorithm])
        user_id = int(payload.get("sub"))
    except (JWTError, TypeError, ValueError):
        raise cred_exc
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise cred_exc
    return user


def require_roles(*roles: Role):
    """Dependencia que restringe un endpoint a ciertos roles."""
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "No tiene permisos para esta operación")
        return user
    return checker


STAFF = (Role.admin, Role.coordinator, Role.tutor)
MANAGERS = (Role.admin, Role.coordinator)
