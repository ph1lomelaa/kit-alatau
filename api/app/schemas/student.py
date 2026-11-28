"""Схемы кабинета ученика: профиль, пояс и путь к следующему, группы, посещаемость."""

import uuid
from datetime import date, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import AgeGroup, CriterionUnit, Participation, Role
from app.schemas.common import ORMModel
from app.schemas.public import BeltOut, DisciplineOut, ScheduleSlotOut

# ── Профиль ─────────────────────────────────────────────────────────────


class ProfileOut(BaseModel):
    id: uuid.UUID
    role: Role
    full_name: str
    phone: str
    email: str | None
    birth_date: date | None
    age: int | None
    # У тренера и владельца профиля ученика нет — эти поля будут null.
    join_date: date | None
    about: str | None
    emergency_contact: str | None


class ProfileUpdate(BaseModel):
    """PATCH: меняются только присланные поля. Лишние поля — 422:
    через этот эндпоинт нельзя поменять ни телефон, ни роль."""

    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    birth_date: date | None = None
    about: str | None = Field(default=None, max_length=2000)
    emergency_contact: str | None = Field(default=None, max_length=160)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str | None) -> str:
        if v is None:
            raise ValueError("Имя не может быть пустым")
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("Имя не короче 2 символов")
        return v

    @field_validator("birth_date")
    @classmethod
    def check_birth_date(cls, v: date | None) -> date | None:
        if v is None:
            return v
        today = date.today()
        if v > today:
            raise ValueError("Дата рождения не может быть в будущем")
        if v < today - timedelta(days=365 * 110):
            raise ValueError("Проверьте дату рождения")
        return v

    @field_validator("about", "emergency_contact")
    @classmethod
    def empty_to_none(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        return v or None


# ── Группы и расписание ─────────────────────────────────────────────────


class GroupBriefOut(ORMModel):
    id: uuid.UUID
    name: str
    slug: str


class MyGroupOut(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    age_group: AgeGroup
    age_min: int | None
    age_max: int | None
    discipline: DisciplineOut
    joined_at: date
    trainer_name: str | None


class MyScheduleOut(BaseModel):
    # False — ученик ещё ни в одной группе, и в slots лежит расписание всего клуба.
    has_groups: bool
    slots: list[ScheduleSlotOut]


# ── Пояс и путь к следующему ────────────────────────────────────────────


class CriterionOut(BaseModel):
    code: str
    title: str
    unit: CriterionUnit
    required_value: float
    # null — критерий типа manual: машина его не посчитает, подтверждает тренер.
    current_value: float | None
    met: bool


class DisciplineBriefOut(ORMModel):
    id: uuid.UUID
    code: str
    name: str


class ProgressOut(BaseModel):
    discipline: DisciplineBriefOut
    current_belt: BeltOut
    stripes: int
    # True — аттестаций ещё не было, пояс выведен по возрасту (первый в линейке).
    is_default_belt: bool
    # True — пояс указал сам ученик при регистрации, тренер ещё не подтвердил.
    self_reported: bool
    belt_since: date
    days_in_belt: int
    months_in_belt: int
    next_belt: BeltOut | None
    criteria: list[CriterionOut]
    # null — у пояса нет критериев (последний пояс линейки или они не заведены).
    readiness_pct: int | None
    ready_for_promotion: bool  # «все критерии выполнены — тренер назначит дату»
    training_hours_in_belt: float
    training_hours_total: float
    attendance_pct_in_belt: float | None
    attendance_pct_total: float | None
    topics_mastered: int
    topics_total: int
    competitions_in_belt: int


# ── История тренировок ──────────────────────────────────────────────────


class AttendanceItemOut(BaseModel):
    session_id: uuid.UUID
    date: date
    starts_at: datetime
    ends_at: datetime
    group_id: uuid.UUID
    group_name: str
    status: Literal["present", "absent"]
    status_label: str  # «Присутствовал» / «Пропуск»
    participation: Participation | None
    is_late: bool
    checked_in_at: datetime | None


class AttendanceMonthOut(BaseModel):
    month: str  # YYYY-MM
    items: list[AttendanceItemOut]
    present: int
    absent: int
    total: int
    attendance_pct: float | None
    training_hours: float
