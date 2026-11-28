"""Посещаемость и QR-чек-ин."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.enums import CheckinMethod, CheckinRequestStatus, Participation
from app.models.mixins import Timestamps, UUIDPk


class Attendance(Base, UUIDPk, Timestamps):
    __tablename__ = "attendance"

    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("class_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    checked_in_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    method: Mapped[CheckinMethod] = mapped_column(
        Enum(CheckinMethod, name="checkin_method"), nullable=False
    )
    participation: Mapped[Participation] = mapped_column(
        Enum(Participation, name="participation"), default=Participation.training, nullable=False
    )
    is_late: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Абонемент истёк, но человека на тренировку пустили: отметка проходит,
    # долг помечается флагом и всплывает в отчёте, а не блокирует вход.
    has_debt: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    marked_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    # Geofence — флагом, а не запретом: GPS в помещении шумит,
    # ложный отказ на входе раздражает сильнее редкой накрутки.
    geo_ok: Mapped[bool | None] = mapped_column(Boolean)

    # Одна отметка на человека за тренировку — правило уровня БД,
    # чтобы двойной тап по кнопке не создавал дубль.
    __table_args__ = (UniqueConstraint("session_id", "student_id", name="uq_attendance_once"),)


class CheckinToken(Base, UUIDPk):
    """Ротирующийся токен QR-кода.

    Экран тренера обновляет код каждые 20 секунд, токен живёт 40.
    Пересланный скриншот протухает раньше, чем им успеют воспользоваться.
    Храним хеш: из дампа таблицы не должно получаться рабочего QR.
    """

    __tablename__ = "checkin_tokens"

    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("class_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_count: Mapped[int] = mapped_column(default=0, nullable=False)


class GuestVisit(Base, UUIDPk, Timestamps):
    """Разовый визит: пробная тренировка или гость из другого клуба."""

    __tablename__ = "guest_visits"

    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("class_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(32))
    lead_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("leads.id", ondelete="SET NULL"))
    note: Mapped[str | None] = mapped_column(Text)
    visited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CheckinRequest(Base, UUIDPk, Timestamps):
    """«Я пришёл — камера не работает»: ученик просит отметить, тренер подтверждает.

    Отдельно от attendance: до подтверждения человек не считается пришедшим,
    иначе кнопка стала бы способом отметиться из дома.
    """

    __tablename__ = "checkin_requests"

    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("class_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[CheckinRequestStatus] = mapped_column(
        Enum(CheckinRequestStatus, name="checkin_request_status"),
        default=CheckinRequestStatus.pending,
        nullable=False,
    )
    participation: Mapped[Participation] = mapped_column(
        Enum(Participation, name="participation", create_type=False),
        default=Participation.training,
        nullable=False,
    )
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    __table_args__ = (UniqueConstraint("session_id", "student_id", name="uq_checkin_request_once"),)
