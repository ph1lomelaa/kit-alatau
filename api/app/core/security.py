"""Пароли и JWT.

Самописных хешей здесь нет и быть не должно: argon2 через passlib.
Access-токен уходит в заголовок, refresh — в httpOnly-куку, и его
хеш лежит в БД, чтобы сессию можно было отозвать.
"""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return pwd_context.verify(password, password_hash)


def _now() -> datetime:
    return datetime.now(UTC)


def create_access_token(user_id: uuid.UUID, role: str) -> str:
    issued = _now()
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": issued,
        "exp": issued + timedelta(minutes=settings.access_token_ttl_min),
        "jti": secrets.token_urlsafe(8),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str, expected_type: str = "access") -> dict:
    """Бросает jwt.PyJWTError на любой некорректный токен —
    вызывающая сторона превращает это в 401."""
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("unexpected token type")
    return payload


def new_refresh_token() -> tuple[str, str, datetime]:
    """Возвращает (сырой токен, его хеш, срок жизни).

    В БД кладём только хеш: дамп таблицы не должен давать доступ к аккаунтам.
    """
    raw = secrets.token_urlsafe(48)
    return raw, hash_refresh_token(raw), _now() + timedelta(days=settings.refresh_token_ttl_days)


def hash_refresh_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()
