"""Перечисления домена.

Хранятся в Postgres нативными enum-типами: неверное значение
не должно попадать в таблицу даже через ручной SQL.
"""

import enum


class Role(str, enum.Enum):
    student = "student"
    trainer = "trainer"
    owner = "owner"


class AgeGroup(str, enum.Enum):
    kids = "kids"
    teens = "teens"
    adults = "adults"


class SessionStatus(str, enum.Enum):
    planned = "planned"
    open = "open"
    closed = "closed"
    cancelled = "cancelled"


class CheckinMethod(str, enum.Enum):
    qr = "qr"
    manual = "manual"
    mass = "mass"
    kiosk = "kiosk"


class CheckinRequestStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class Participation(str, enum.Enum):
    """Наблюдатель — травмированный: присутствовал, но не тренировался.
    Серия посещений не рвётся, часы на татами не растут."""

    training = "training"
    observer = "observer"


class TestingStatus(str, enum.Enum):
    planned = "planned"
    held = "held"
    cancelled = "cancelled"


class TestingResult(str, enum.Enum):
    pending = "pending"
    passed = "passed"
    failed = "failed"
    absent = "absent"


class CriterionUnit(str, enum.Enum):
    """Единица измерения требования к поясу."""

    hours = "hours"                 # часов на татами
    months_in_belt = "months_in_belt"
    topics_ratio = "topics_ratio"   # доля освоенных тем программы, 0..1
    attendance_pct = "attendance_pct"
    competitions = "competitions"
    manual = "manual"               # проверяется тренером глазами


class TopicProgressStatus(str, enum.Enum):
    not_started = "not_started"
    learning = "learning"
    mastered = "mastered"


class MembershipStatus(str, enum.Enum):
    active = "active"
    expired = "expired"
    frozen = "frozen"
    cancelled = "cancelled"


class Audience(str, enum.Enum):
    all = "all"
    group = "group"
    belt = "belt"


class LeadStatus(str, enum.Enum):
    new = "new"
    contacted = "contacted"
    trial = "trial"
    joined = "joined"
    lost = "lost"


class NotificationKind(str, enum.Enum):
    promotion = "promotion"
    membership_expiring = "membership_expiring"
    absence_streak = "absence_streak"
    announcement = "announcement"


class NotificationStatus(str, enum.Enum):
    queued = "queued"
    sent = "sent"
    failed = "failed"
