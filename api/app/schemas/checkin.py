"""Чек-ин: занятия, QR-токен, отметки, запросы «камера не работает»."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.models.enums import CheckinMethod, Participation, SessionStatus
from app.schemas.admin import MembershipState


class SessionBriefOut(BaseModel):
    id: uuid.UUID
    group_id: uuid.UUID
    group_name: str
    discipline_name: str
    starts_at: datetime
    ends_at: datetime
    status: SessionStatus
    note: str | None


# ── Ученик ──────────────────────────────────────────────────────────────


class MyCheckinOut(BaseModel):
    participation: Participation
    is_late: bool
    checked_in_at: datetime
    method: CheckinMethod


class CurrentSessionOut(BaseModel):
    """Что показать на экране чек-ина ученика."""

    session: SessionBriefOut | None
    # True — сейчас можно отметиться (окно открыто), False — занятие ещё впереди.
    can_check_in: bool
    opens_at: datetime | None
    attendance: MyCheckinOut | None
    request: Literal["pending", "rejected"] | None


class CheckinIn(BaseModel):
    token: str = Field(min_length=10, max_length=128)
    participation: Participation = Participation.training


class CheckinOut(BaseModel):
    session: SessionBriefOut
    attendance: MyCheckinOut
    # True — отметка уже была (повторный скан того же кода), новая не создавалась.
    already: bool
    has_debt: bool


class CheckinRequestIn(BaseModel):
    session_id: uuid.UUID
    participation: Participation = Participation.training


# ── Тренер ──────────────────────────────────────────────────────────────


class SessionListItemOut(SessionBriefOut):
    present: int
    expected: int
    pending_requests: int
    # Окно отметки открыто прямо сейчас.
    is_now: bool


class RosterItemOut(BaseModel):
    student_id: uuid.UUID
    full_name: str
    in_group: bool
    membership_status: MembershipState
    attendance: MyCheckinOut | None
    has_debt: bool


class RequestItemOut(BaseModel):
    student_id: uuid.UUID
    full_name: str
    participation: Participation
    created_at: datetime


class SessionDetailOut(BaseModel):
    session: SessionBriefOut
    is_now: bool
    roster: list[RosterItemOut]
    requests: list[RequestItemOut]


class TokenOut(BaseModel):
    token: str
    expires_at: datetime
    rotate_sec: int


class MarkIn(BaseModel):
    student_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)
    participation: Participation = Participation.training


class SessionPatch(BaseModel):
    """Отменить, вернуть, перенести занятие или оставить заметку («зал занят до 11»)."""

    status: Literal["planned", "cancelled"] | None = None
    starts_at: datetime | None = None
    duration_min: int | None = Field(default=None, ge=15, le=360)
    note: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def tz_aware(self) -> "SessionPatch":
        if self.starts_at is not None and self.starts_at.tzinfo is None:
            raise ValueError("Время начала — с часовым поясом")
        return self
