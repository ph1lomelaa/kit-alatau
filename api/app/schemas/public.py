"""Схемы витрины: то, что отдаётся без авторизации."""

import re
import uuid
from datetime import time

from pydantic import BaseModel, Field, field_validator

from app.models.enums import AgeGroup, LeadStatus
from app.schemas.auth import _normalize_phone
from app.schemas.common import ORMModel


class DisciplineOut(ORMModel):
    id: uuid.UUID
    code: str
    name: str
    description: str | None


class GroupOut(ORMModel):
    id: uuid.UUID
    name: str
    slug: str
    age_group: AgeGroup
    age_min: int | None
    age_max: int | None
    discipline: DisciplineOut


class ScheduleSlotOut(BaseModel):
    id: uuid.UUID
    group_id: uuid.UUID
    group_name: str
    discipline: str
    age_group: AgeGroup
    weekday: int
    start_time: time
    duration_min: int


class PlanOut(ORMModel):
    id: uuid.UUID
    code: str
    name: str
    sessions_per_week: int | None
    duration_days: int
    price_kzt: int
    description: str | None


class BeltOut(ORMModel):
    id: uuid.UUID
    code: str
    name: str
    order_index: int
    color_hex: str
    max_stripes: int
    is_kids: bool


class LeadCreate(BaseModel):
    """Форма заявки с сайта. Единственная точка, где неавторизованный
    пользователь пишет в БД, — поэтому валидация строгая."""

    name: str = Field(min_length=2, max_length=160)
    phone: str
    interest: str | None = Field(default=None, max_length=120)
    source: str | None = Field(default=None, max_length=64)
    comment: str | None = Field(default=None, max_length=1000)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _normalize_phone(v)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return re.sub(r"\s+", " ", v).strip()


class LeadOut(ORMModel):
    id: uuid.UUID
    name: str
    phone: str
    status: LeadStatus
