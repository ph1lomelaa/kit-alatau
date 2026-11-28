"""Реэкспорт моделей.

Alembic видит таблицу только если её модуль импортирован до автогенерации —
поэтому все модели собраны здесь, а env.py импортирует один этот пакет.
"""

from app.models.attendance import Attendance, CheckinRequest, CheckinToken, GuestVisit
from app.models.comms import Announcement, Lead, Notification
from app.models.membership import Membership, Plan
from app.models.progress import (
    BeltRank,
    Competition,
    CompetitionResult,
    CurriculumTopic,
    Promotion,
    PromotionCriterion,
    SessionTopic,
    StudentTopicProgress,
    TestingEvent,
    TestingParticipant,
    TrainerNote,
)
from app.models.training import ClassSession, Discipline, Group, GroupMember, ScheduleTemplate
from app.models.user import RefreshToken, StudentProfile, User, Waiver

__all__ = [
    "Announcement",
    "Attendance",
    "BeltRank",
    "CheckinRequest",
    "CheckinToken",
    "ClassSession",
    "Competition",
    "CompetitionResult",
    "CurriculumTopic",
    "Discipline",
    "Group",
    "GroupMember",
    "GuestVisit",
    "Lead",
    "Membership",
    "Notification",
    "Plan",
    "Promotion",
    "PromotionCriterion",
    "RefreshToken",
    "ScheduleTemplate",
    "SessionTopic",
    "StudentProfile",
    "StudentTopicProgress",
    "TestingEvent",
    "TestingParticipant",
    "TrainerNote",
    "User",
    "Waiver",
]
