"""Пояса, программа, аттестация, заметки, соревнования."""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean, Date, DateTime, Enum, ForeignKey, Integer, Numeric, SmallInteger, String, Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.enums import CriterionUnit, TestingResult, TestingStatus, TopicProgressStatus
from app.models.mixins import Timestamps, UUIDPk


class BeltRank(Base, UUIDPk):
    """Справочник поясов. Порядок задан order_index — по нему считается,
    какой пояс следующий и куда откатывать при отмене аттестации."""

    __tablename__ = "belt_ranks"

    discipline_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("disciplines.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)  # white, blue, grey_white...
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    order_index: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    color_hex: Mapped[str] = mapped_column(String(7), nullable=False)
    max_stripes: Mapped[int] = mapped_column(SmallInteger, default=4, nullable=False)
    is_kids: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    __table_args__ = (
        UniqueConstraint("discipline_id", "code", name="uq_belt_code"),
        UniqueConstraint("discipline_id", "order_index", "is_kids", name="uq_belt_order"),
    )


class Promotion(Base, UUIDPk, Timestamps):
    """История аттестаций, а не текущий пояс.

    Текущий пояс — последняя запись. Именно это даёт откат: ошибочную
    запись удаляют, и ученик автоматически возвращается на прежний пояс.
    Белый пояс — первая запись, её удалить нельзя (проверка в сервисе).
    """

    __tablename__ = "promotions"

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    discipline_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("disciplines.id", ondelete="RESTRICT"), nullable=False
    )
    from_belt_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("belt_ranks.id", ondelete="RESTRICT")
    )
    to_belt_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("belt_ranks.id", ondelete="RESTRICT"), nullable=False
    )
    stripes: Mapped[int] = mapped_column(SmallInteger, default=0, nullable=False)
    promoted_at: Mapped[date] = mapped_column(Date, nullable=False)
    awarded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    testing_event_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("testing_events.id", ondelete="SET NULL"), index=True
    )
    note: Mapped[str | None] = mapped_column(Text)
    # Пояс со слов ученика при регистрации — засчитывается сразу, но тренер
    # видит пометку и может поправить. После правки флаг снимается.
    self_reported: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    edited_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    to_belt: Mapped["BeltRank"] = relationship(foreign_keys=[to_belt_id])
    from_belt: Mapped["BeltRank | None"] = relationship(foreign_keys=[from_belt_id])


class TestingEvent(Base, UUIDPk, Timestamps):
    """Аттестация как мероприятие: дата, состав, результаты.

    В прототипе повышение было разовым действием; в клубе это событие,
    к которому готовятся, и у него есть список участников.
    """

    __tablename__ = "testing_events"

    title: Mapped[str] = mapped_column(String(160), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    discipline_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("disciplines.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[TestingStatus] = mapped_column(
        Enum(TestingStatus, name="testing_status"), default=TestingStatus.planned, nullable=False
    )
    location: Mapped[str | None] = mapped_column(String(200))
    notes: Mapped[str | None] = mapped_column(Text)


class TestingParticipant(Base, Timestamps):
    __tablename__ = "testing_participants"

    testing_event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("testing_events.id", ondelete="CASCADE"), primary_key=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    result: Mapped[TestingResult] = mapped_column(
        Enum(TestingResult, name="testing_result"), default=TestingResult.pending, nullable=False
    )
    comment: Mapped[str | None] = mapped_column(Text)


class PromotionCriterion(Base, UUIDPk):
    """Требование к переходу на следующий пояс.

    Считается автоматически по единице измерения; `manual` — то,
    что машина не проверит и подтверждает тренер.
    """

    __tablename__ = "promotion_criteria"

    discipline_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("disciplines.id", ondelete="CASCADE"), nullable=False, index=True
    )
    belt_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # пояс-источник
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    unit: Mapped[CriterionUnit] = mapped_column(Enum(CriterionUnit, name="criterion_unit"), nullable=False)
    required_value: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    __table_args__ = (
        UniqueConstraint("discipline_id", "belt_code", "code", name="uq_criterion_code"),
    )


class CurriculumTopic(Base, UUIDPk, Timestamps):
    """Узел программы. Иерархия строится через parent_id, три уровня —
    как в прототипе: раздел («Guard») → подтема («Пассинги») → техника
    («Torreando Pass»). Глубже не уходим: считать освоенное надо по техникам,
    а четвёртый уровень их дробит и ломает счёт."""

    __tablename__ = "curriculum_topics"

    discipline_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("disciplines.id", ondelete="CASCADE"), nullable=False, index=True
    )
    belt_level: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("curriculum_topics.id", ondelete="CASCADE"), index=True
    )
    video_url: Mapped[str | None] = mapped_column(String(500))
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    children: Mapped[list["CurriculumTopic"]] = relationship(
        back_populates="parent", cascade="all, delete-orphan"
    )
    parent: Mapped["CurriculumTopic | None"] = relationship(
        back_populates="children", remote_side="CurriculumTopic.id"
    )


class SessionTopic(Base):
    """Что разбирали на конкретной тренировке."""

    __tablename__ = "session_topics"

    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("class_sessions.id", ondelete="CASCADE"), primary_key=True
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("curriculum_topics.id", ondelete="CASCADE"), primary_key=True
    )


class StudentTopicProgress(Base, Timestamps):
    __tablename__ = "student_topic_progress"

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("curriculum_topics.id", ondelete="CASCADE"), primary_key=True
    )
    status: Mapped[TopicProgressStatus] = mapped_column(
        Enum(TopicProgressStatus, name="topic_progress_status"),
        default=TopicProgressStatus.not_started,
        nullable=False,
    )
    marked_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class TrainerNote(Base, UUIDPk, Timestamps):
    """Заметка тренера. Часть приватная (травма, характер),
    часть открыта ученику — решает флаг."""

    __tablename__ = "trainer_notes"

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_visible_to_student: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class Competition(Base, UUIDPk, Timestamps):
    __tablename__ = "competitions"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    location: Mapped[str | None] = mapped_column(String(200))
    url: Mapped[str | None] = mapped_column(String(500))
    description: Mapped[str | None] = mapped_column(Text)


class CompetitionResult(Base, UUIDPk, Timestamps):
    __tablename__ = "competition_results"

    competition_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("competitions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    division: Mapped[str | None] = mapped_column(String(120))
    place: Mapped[int | None] = mapped_column(SmallInteger)
    matches_won: Mapped[int | None] = mapped_column(SmallInteger)
    matches_total: Mapped[int | None] = mapped_column(SmallInteger)
    note: Mapped[str | None] = mapped_column(Text)
    registered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        UniqueConstraint("competition_id", "student_id", "division", name="uq_competition_entry"),
    )
