from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .auth import decode_subject
from .database import get_db
from .models import User
from .models import UserRole

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def get_current_user(token: Annotated[str, Depends(oauth2_scheme)], db: Annotated[Session, Depends(get_db)]) -> User:
    subject = decode_subject(token)
    user = db.get(User, int(subject)) if subject and subject.isdigit() else None
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    return user


def require_admin(user: Annotated[User, Depends(get_current_user)]) -> User:
    if user.role != UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator access required")
    return user


def resolve_hospital_id(requested_id: int | None, user: User) -> int | None:
    if user.role == UserRole.ADMIN:
        return requested_id
    if requested_id is not None and requested_id != user.hospital_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access to this hospital is not allowed")
    if user.hospital_id is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is not assigned to a hospital")
    return user.hospital_id

