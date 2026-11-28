"""Люди и доступ."""

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.enums import Role
from app.models.mixins import Timestamps, UUIDPk


class User(Base, UUIDPk, Timestamps):
    __tablename__ = "users"

    role: Mapped[Role] = mapped_column(Enum(Role, name="role"), nullable=False, default=Role.student)
    phone: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), unique=True, index=True)
    google_sub: Mapped[str | None] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    birth_date: Mapped[date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Явная галочка согласия при регистрации — закон РК о персональных данных.
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    student_profile: Mapped["StudentProfile | None"] = relationship(
        back_populates="user",
        foreign_keys="StudentProfile.user_id",
        uselist=False,
        cascade="all, delete-orphan",
    )
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class StudentProfile(Base, Timestamps):
    """Профиль ученика. Отдельная таблица, а не колонки в users:
    тренер и владелец — тоже users, но профиля ученика у них нет."""

    __tablename__ = "student_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    join_date: Mapped[date] = mapped_column(Date, nullable=False)
    about: Mapped[str | None] = mapped_column(Text)
    emergency_contact: Mapped[str | None] = mapped_column(String(160))

    # Семейный аккаунт: родитель видит кабинеты своих детей.
    parent_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )

    user: Mapped["User"] = relationship(back_populates="student_profile", foreign_keys=[user_id])
    parent: Mapped["User | None"] = relationship(foreign_keys=[parent_user_id])


class Waiver(Base, UUIDPk):
    """Электронный вейвер. Версия текста фиксируется вместе с подписью:
    иначе через год не доказать, под чем именно человек подписался."""

    __tablename__ = "waivers"

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    signed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    signed_by: Mapped[str] = mapped_column(String(160), nullable=False)  # сам ученик или родитель


class RefreshToken(Base, UUIDPk):
    """Хеш refresh-токена. Нужен, чтобы выход из аккаунта что-то значил:
    без записи в БД отозвать выданный JWT нельзя."""

    __tablename__ = "refresh_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    user_agent: Mapped[str | None] = mapped_column(String(255))

    user: Mapped["User"] = relationship(back_populates="refresh_tokens")
