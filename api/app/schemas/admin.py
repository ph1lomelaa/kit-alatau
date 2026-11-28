"""Схемы панели тренера: персонал и спортсмены."""

import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.config import settings
from app.schemas.auth import RegisterRequest, _normalize_phone
from app.schemas.student import GroupBriefOut, MyGroupOut, ProfileOut, ProgressOut

MembershipState = Literal["active", "expired", "none"]


class StaffCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    phone: str
    email: EmailStr | None = None
    password: str

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _normalize_phone(v)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return " ".join(v.split())

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        if len(v) < settings.password_min_length:
            raise ValueError(f"Пароль не короче {settings.password_min_length} символов")
        return v


class BeltBadgeOut(BaseModel):
    discipline_code: str
    discipline_name: str
    belt_code: str
    belt_name: str
    color_hex: str
    stripes: int
    max_stripes: int
    is_default: bool
    self_reported: bool


class StudentListItemOut(BaseModel):
    id: uuid.UUID
    full_name: str
    phone: str
    birth_date: date | None
    age: int | None
    is_active: bool
    belts: list[BeltBadgeOut]
    groups: list[GroupBriefOut]
    training_hours: float
    attendance_pct: float | None
    membership_status: MembershipState
    membership_ends_at: date | None
    # Последняя отметка на тренировке — для фильтра «пропал 3+ недели».
    last_visit_at: date | None


class StudentListOut(BaseModel):
    total: int
    items: list[StudentListItemOut]


class StudentCardOut(BaseModel):
    profile: ProfileOut
    is_active: bool
    groups: list[MyGroupOut]
    progress: list[ProgressOut]
    training_hours: float
    attendance_pct: float | None
    membership_status: MembershipState
    membership_ends_at: date | None


class SetGroupsRequest(BaseModel):
    group_ids: list[uuid.UUID] = Field(max_length=20)

    @field_validator("group_ids")
    @classmethod
    def unique(cls, v: list[uuid.UUID]) -> list[uuid.UUID]:
        return list(dict.fromkeys(v))


class StudentCreate(RegisterRequest):
    """Тренер заводит ученика сам — например, того, у кого нет смартфона.

    Те же поля и проверки, что у регистрации. Пароль необязателен: если его нет,
    сервер выдаёт временный, и тренер передаёт его ученику. Согласие на обработку
    данных тренер подтверждает галочкой — без него, как и при регистрации, нельзя.
    """

    password: str | None = None  # type: ignore[assignment]
    group_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str | None) -> str | None:
        if v is not None and len(v) < settings.password_min_length:
            raise ValueError(f"Пароль не короче {settings.password_min_length} символов")
        return v


class StudentCreatedOut(BaseModel):
    id: uuid.UUID
    # Показывается тренеру один раз; в базе лежит только хеш.
    temp_password: str | None


class BeltSet(BaseModel):
    """Текущий пояс ученика в дисциплине — поправить или подтвердить."""

    discipline_code: str = Field(max_length=32)
    belt_code: str = Field(max_length=32)
    stripes: int = Field(default=0, ge=0, le=6)
    belt_since: date | None = None

    @field_validator("belt_since")
    @classmethod
    def not_future(cls, v: date | None) -> date | None:
        if v is not None and v > date.today():
            raise ValueError("Дата получения пояса не может быть в будущем")
        return v
