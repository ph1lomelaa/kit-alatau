"""Регистрация, вход, ротация refresh-токена.

Логика живёт здесь, а не в роутере: роутер отвечает только за HTTP.
"""

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    hash_password,
    hash_refresh_token,
    new_refresh_token,
    verify_password,
)
from app.models.enums import Role
from app.models.user import RefreshToken, StudentProfile, User
from app.schemas.auth import RegisterRequest

_BAD_CREDENTIALS = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED, detail="Неверный телефон или пароль"
)


def register_student(db: Session, data: RegisterRequest) -> User:
    exists = db.scalar(select(User).where(User.phone == data.phone))
    if exists is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким телефоном уже зарегистрирован",
        )
    if data.email and db.scalar(select(User).where(User.email == data.email)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Эта почта уже используется"
        )

    now = datetime.now(UTC)
    user = User(
        role=Role.student,
        full_name=data.full_name.strip(),
        phone=data.phone,
        email=data.email,
        password_hash=hash_password(data.password),
        birth_date=data.birth_date,
        consent_at=now,
    )
    user.student_profile = StudentProfile(
        join_date=now.date(),
        about=data.about,
        emergency_contact=data.emergency_contact,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate(db: Session, phone: str, password: str) -> User:
    user = db.scalar(select(User).where(User.phone == phone))
    # Хеш проверяем даже когда пользователя нет: иначе разница во времени
    # ответа подскажет, какие телефоны зарегистрированы.
    if user is None:
        hash_password(password)
        raise _BAD_CREDENTIALS
    if not verify_password(password, user.password_hash):
        raise _BAD_CREDENTIALS
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Аккаунт отключён")
    return user


def issue_tokens(db: Session, user: User, user_agent: str | None = None) -> tuple[str, str]:
    """Возвращает (access, сырой refresh). Сырой refresh в БД не попадает."""
    raw, token_hash, expires_at = new_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=token_hash,
            issued_at=datetime.now(UTC),
            expires_at=expires_at,
            user_agent=(user_agent or "")[:255] or None,
        )
    )
    db.commit()
    return create_access_token(user.id, user.role.value), raw


def rotate_refresh(db: Session, raw_token: str, user_agent: str | None = None) -> tuple[str, str, User]:
    """Обменивает refresh на новую пару и гасит старый.

    Одноразовость важна: если токен утёк, повторное использование
    уже отозванного — сигнал, а не рабочий вход.
    """
    record = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw_token))
    )
    now = datetime.now(UTC)
    if record is None or record.revoked_at is not None or record.expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Сессия истекла, войдите заново"
        )

    record.revoked_at = now
    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Аккаунт недоступен")

    access, new_raw = issue_tokens(db, user, user_agent)
    return access, new_raw, user


def revoke_refresh(db: Session, raw_token: str) -> None:
    record = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw_token))
    )
    if record is not None and record.revoked_at is None:
        record.revoked_at = datetime.now(UTC)
        db.commit()


def revoke_all_for_user(db: Session, user_id: uuid.UUID) -> int:
    now = datetime.now(UTC)
    tokens = db.scalars(
        select(RefreshToken).where(
            RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)
        )
    ).all()
    for token in tokens:
        token.revoked_at = now
    db.commit()
    return len(tokens)
