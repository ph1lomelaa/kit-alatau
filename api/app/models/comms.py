"""Объявления, заявки с сайта, очередь уведомлений."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.enums import Audience, LeadStatus, NotificationKind, NotificationStatus
from app.models.mixins import Timestamps, UUIDPk


class Announcement(Base, UUIDPk, Timestamps):
    """Объявление с сегментацией: всем, одной группе или одному поясу."""

    __tablename__ = "announcements"

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    audience: Mapped[Audience] = mapped_column(
        Enum(Audience, name="audience"), default=Audience.all, nullable=False
    )
    group_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("groups.id", ondelete="CASCADE"))
    belt_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("belt_ranks.id", ondelete="CASCADE")
    )
    author_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)


class Lead(Base, UUIDPk, Timestamps):
    """Заявка с сайта. Доска «новый → созвон → пробное → купил»
    превращает витрину из визитки в инструмент."""

    __tablename__ = "leads"

    name: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    interest: Mapped[str | None] = mapped_column(String(120))  # дисциплина или группа
    source: Mapped[str | None] = mapped_column(String(64))     # site, qr_poster, instagram
    status: Mapped[LeadStatus] = mapped_column(
        Enum(LeadStatus, name="lead_status"), default=LeadStatus.new, nullable=False, index=True
    )
    comment: Mapped[str | None] = mapped_column(Text)
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    converted_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )


class Notification(Base, UUIDPk, Timestamps):
    """Очередь автоуведомлений: повышение пояса, истекающий абонемент, пропуски.
    Заменяет ручную рассылку в WhatsApp."""

    __tablename__ = "notifications"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[NotificationKind] = mapped_column(
        Enum(NotificationKind, name="notification_kind"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str | None] = mapped_column(Text)
    payload: Mapped[dict | None] = mapped_column(JSONB)
    status: Mapped[NotificationStatus] = mapped_column(
        Enum(NotificationStatus, name="notification_status"),
        default=NotificationStatus.queued,
        nullable=False,
        index=True,
    )
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
