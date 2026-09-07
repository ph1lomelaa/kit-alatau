"""Зависимости FastAPI: текущий пользователь и проверка ролей.

Права проверяются здесь, на сервере. Фронт может прятать кнопки,
но решение о доступе принимает только API.
"""

import uuid
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import decode_token
from app.models.enums import Role
from app.models.user import User

bearer = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]

_UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Требуется авторизация",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(
    db: DbSession,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    if creds is None:
        raise _UNAUTHORIZED
    try:
        payload = decode_token(creds.credentials, expected_type="access")
        user_id = uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise _UNAUTHORIZED from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise _UNAUTHORIZED
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: Role):
    """Фабрика зависимости: пускает только перечисленные роли."""

    allowed = set(roles)

    def _dep(user: CurrentUser) -> User:
        if user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Недостаточно прав",
            )
        return user

    return _dep


# Владелец видит всё, что видит тренер, — поэтому его роль входит в staff.
require_staff = require_roles(Role.trainer, Role.owner)
require_owner = require_roles(Role.owner)

StaffUser = Annotated[User, Depends(require_staff)]
OwnerUser = Annotated[User, Depends(require_owner)]


def ensure_can_read_student(actor: User, student_id: uuid.UUID, db: Session) -> None:
    """Ученик видит только себя, родитель — своих детей, персонал — всех.

    Одно место на весь проект: правило будет всплывать в каждом роутере,
    и расходиться копиям нельзя.
    """
    if actor.role in (Role.trainer, Role.owner) or actor.id == student_id:
        return

    from app.models.user import StudentProfile  # локально: иначе цикл импорта

    child = db.get(StudentProfile, student_id)
    if child is not None and child.parent_user_id == actor.id:
        return

    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Недостаточно прав")
