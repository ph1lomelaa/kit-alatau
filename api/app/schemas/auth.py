"""Схемы регистрации и входа.

Правило пароля одно на весь проект: минимум 8 символов,
проверка и здесь, и на клиенте.
"""

import re
import uuid
from datetime import date, datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.config import settings
from app.models.enums import Role
from app.schemas.common import ORMModel

PHONE_RE = re.compile(r"^\+?[0-9]{10,15}$")


def _normalize_phone(value: str) -> str:
    digits = re.sub(r"[^\d+]", "", value)
    if digits.startswith("8") and len(digits) == 11:
        digits = "+7" + digits[1:]      # привычный казахстанский формат 8XXX…
    elif not digits.startswith("+"):
        digits = "+" + digits
    if not PHONE_RE.match(digits):
        raise ValueError("Телефон должен быть в формате +7XXXXXXXXXX")
    return digits


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    phone: str
    email: EmailStr | None = None
    password: str
    birth_date: date | None = None
    about: str | None = None
    emergency_contact: str | None = None
    consent: bool = Field(description="Согласие на обработку персональных данных")

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _normalize_phone(v)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        if len(v) < settings.password_min_length:
            raise ValueError(f"Пароль не короче {settings.password_min_length} символов")
        return v

    @field_validator("consent")
    @classmethod
    def check_consent(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Без согласия на обработку данных регистрация невозможна")
        return v


class LoginRequest(BaseModel):
    phone: str
    password: str

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _normalize_phone(v)


class TokenResponse(BaseModel):
    """refresh в теле не возвращается — он уходит httpOnly-кукой."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserOut(ORMModel):
    id: uuid.UUID
    role: Role
    full_name: str
    phone: str
    email: str | None
    birth_date: date | None
    is_active: bool
    created_at: datetime


class StudentProfileOut(ORMModel):
    join_date: date
    about: str | None
    emergency_contact: str | None
    parent_user_id: uuid.UUID | None


class MeResponse(BaseModel):
    user: UserOut
    profile: StudentProfileOut | None = None
