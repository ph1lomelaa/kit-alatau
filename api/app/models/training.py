"""Дисциплины, группы, расписание и конкретные тренировки."""

import uuid
from datetime import date, datetime, time

from sqlalchemy import (
    Boolean, Date, DateTime, Enum, ForeignKey, Integer, SmallInteger, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.enums import AgeGroup, SessionStatus
from app.models.mixins import Timestamps, UUIDPk


class Discipline(Base, UUIDPk):
    __tablename__ = "disciplines"

    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)  # bjj_gi, nogi
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Group(Base, UUIDPk, Timestamps):
    __tablename__ = "groups"

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    discipline_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("disciplines.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    age_group: Mapped[AgeGroup] = mapped_column(Enum(AgeGroup, name="age_group"), nullable=False)
    trainer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    age_min: Mapped[int | None] = mapped_column(SmallInteger)
    age_max: Mapped[int | None] = mapped_column(SmallInteger)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    discipline: Mapped["Discipline"] = relationship()


class GroupMember(Base, Timestamps):
    """Кто в какой группе занимается. Ученик может ходить в несколько."""

    __tablename__ = "group_members"

    group_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("groups.id", ondelete="CASCADE"), primary_key=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    joined_at: Mapped[date] = mapped_column(Date, nullable=False)
    left_at: Mapped[date | None] = mapped_column(Date)


class ScheduleTemplate(Base, UUIDPk, Timestamps):
    """Повторяющаяся строка расписания: «вторник, 19:00, 90 минут»."""

    __tablename__ = "schedule_templates"

    group_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("groups.id", ondelete="CASCADE"), nullable=False, index=True
    )
    weekday: Mapped[int] = mapped_column(SmallInteger, nullable=False)  # 0 = понедельник
    start_time: Mapped[time] = mapped_column(nullable=False)
    duration_min: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    trainer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    group: Mapped["Group"] = relationship()

    __table_args__ = (UniqueConstraint("group_id", "weekday", "start_time", name="uq_template_slot"),)


class ClassSession(Base, UUIDPk, Timestamps):
    """Конкретная тренировка.

    Отделена от шаблона намеренно: расписание повторяется еженедельно,
    но отдельное занятие могут отменить или провести другим тренером.
    Сессии генерируются на две недели вперёд фоновой задачей.
    """

    __tablename__ = "class_sessions"

    template_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("schedule_templates.id", ondelete="SET NULL"), index=True
    )
    group_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("groups.id", ondelete="CASCADE"), nullable=False, index=True
    )
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    trainer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    status: Mapped[SessionStatus] = mapped_column(
        Enum(SessionStatus, name="session_status"), default=SessionStatus.planned, nullable=False
    )
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("curriculum_topics.id", ondelete="SET NULL")
    )
    note: Mapped[str | None] = mapped_column(Text)

    group: Mapped["Group"] = relationship()

    __table_args__ = (UniqueConstraint("group_id", "starts_at", name="uq_session_slot"),)
