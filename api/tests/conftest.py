"""Общая обвязка тестов.

Тесты идут против настоящего Postgres, а не SQLite: схема опирается
на нативные enum-типы и gen_random_uuid(), и на SQLite она просто не
соберётся. Проверять надо то, что поедет в бой.
"""

import os
import uuid
from datetime import date, datetime, time, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://ktt:ktt@localhost:5433/ktt")

from app.core.clock import CLUB_TZ  # noqa: E402
from app.core.db import Base, get_db  # noqa: E402
from app.core.limiter import limiter  # noqa: E402
from app.core.security import create_access_token  # noqa: E402
from app.main import app  # noqa: E402
from app.models.attendance import Attendance  # noqa: E402
from app.models.enums import (  # noqa: E402
    AgeGroup,
    CheckinMethod,
    CriterionUnit,
    Participation,
    Role,
    SessionStatus,
)
from app.models.progress import BeltRank, CurriculumTopic, PromotionCriterion  # noqa: E402
from app.models.training import (  # noqa: E402
    ClassSession,
    Discipline,
    Group,
    GroupMember,
    ScheduleTemplate,
)
from app.models.user import StudentProfile, User  # noqa: E402

TEST_DB_URL = os.environ["DATABASE_URL"] + "_test"


@pytest.fixture(scope="session")
def engine():
    admin_url = os.environ["DATABASE_URL"]
    admin = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    db_name = TEST_DB_URL.rsplit("/", 1)[-1]
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{db_name}"'))
    admin.dispose()

    eng = create_engine(TEST_DB_URL)
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine):
    """Каждый тест — своя транзакция с откатом: тесты не видят друг друга."""
    connection = engine.connect()
    transaction = connection.begin()
    session = sessionmaker(bind=connection, autoflush=False)()
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def no_rate_limit():
    """Лимит регистрации 10/час общий на весь прогон — новые тесты его не тратят,
    иначе упадут старые тесты авторизации."""
    limiter.enabled = False
    yield
    limiter.enabled = True


@pytest.fixture
def auth():
    def _headers(user: User) -> dict[str, str]:
        return {"Authorization": f"Bearer {create_access_token(user.id, user.role.value)}"}

    return _headers


@pytest.fixture
def make_user(db):
    def _make(
        role: Role = Role.student,
        *,
        full_name: str = "Ученик Тестов",
        birth_date: date | None = date(2000, 3, 14),
        join_date: date = date(2025, 1, 1),
        phone: str | None = None,
    ) -> User:
        tail = uuid.uuid4().int % 10_000_000
        user = User(
            role=role,
            phone=phone or f"+7702{tail:07d}",
            full_name=full_name,
            password_hash="не-для-входа",
            birth_date=birth_date,
        )
        if role == Role.student:
            user.student_profile = StudentProfile(join_date=join_date)
        db.add(user)
        db.flush()
        return user

    return _make


@pytest.fixture
def club(db):
    """Мини-справочник клуба: BJJ с детской и взрослой линейкой, грэпплинг без
    детской, критерии белого пояса, программа из 4 техник, группы с расписанием."""
    bjj = Discipline(code="bjj", name="BJJ", sort_order=1)
    grappling = Discipline(code="grappling", name="Грэпплинг", sort_order=2)
    db.add_all([bjj, grappling])
    db.flush()

    def belt(d, code, order, kids=False, stripes=4):
        b = BeltRank(discipline_id=d.id, code=code, name=code, order_index=order,
                     color_hex="#000000", max_stripes=stripes, is_kids=kids)
        db.add(b)
        return b

    ns = SimpleNamespace(bjj=bjj, grappling=grappling)
    ns.white, ns.blue, ns.purple = belt(bjj, "white", 1), belt(bjj, "blue", 2), belt(bjj, "purple", 3)
    ns.kids_white, ns.kids_grey = belt(bjj, "kids_white", 1, True), belt(bjj, "kids_grey", 2, True)
    ns.beginner = belt(grappling, "beginner", 1, stripes=0)
    ns.intermediate = belt(grappling, "intermediate", 2, stripes=0)
    db.flush()

    for i, (code, unit, required) in enumerate([
        ("mat_hours", CriterionUnit.hours, 3),
        ("attendance", CriterionUnit.attendance_pct, 50),
        ("topics", CriterionUnit.topics_ratio, 50),
        ("months", CriterionUnit.months_in_belt, 1),
    ]):
        db.add(PromotionCriterion(discipline_id=bjj.id, belt_code="white", code=code,
                                  title=code, unit=unit, required_value=required, sort_order=i))

    # Дерево: раздел → 2 техники; раздел → подтема → 2 техники. Листьев 4.
    guard = CurriculumTopic(discipline_id=bjj.id, belt_level="white", title="Guard")
    mount = CurriculumTopic(discipline_id=bjj.id, belt_level="white", title="Mount")
    db.add_all([guard, mount])
    db.flush()
    attacks = CurriculumTopic(discipline_id=bjj.id, belt_level="white", title="Атаки",
                              parent_id=mount.id)
    db.add(attacks)
    db.flush()
    ns.sections = [guard, mount, attacks]
    ns.techniques = [
        CurriculumTopic(discipline_id=bjj.id, belt_level="white", title=t, parent_id=p.id)
        for t, p in [("Armbar", guard), ("Triangle", guard), ("Americana", attacks),
                     ("Ezekiel", attacks)]
    ]
    db.add_all(ns.techniques)

    def group(slug, d, age):
        g = Group(slug=slug, name=slug, discipline_id=d.id, age_group=age)
        db.add(g)
        return g

    ns.bjj_adults = group("bjj-adults", bjj, AgeGroup.adults)
    ns.bjj_kids = group("bjj-kids", bjj, AgeGroup.kids)
    ns.grappling_adults = group("grappling-adults", grappling, AgeGroup.adults)
    db.flush()
    for g, weekday in [(ns.bjj_adults, 1), (ns.bjj_adults, 3), (ns.bjj_kids, 2),
                       (ns.grappling_adults, 4)]:
        db.add(ScheduleTemplate(group_id=g.id, weekday=weekday, start_time=time(19, 0),
                                duration_min=90))
    db.flush()
    return ns


@pytest.fixture
def make_session(db):
    """Тренировка группы. starts_at — наивное время Алматы."""

    def _make(group, starts_at: datetime, minutes: int = 90,
              status: SessionStatus = SessionStatus.closed) -> ClassSession:
        start = starts_at.replace(tzinfo=CLUB_TZ)
        s = ClassSession(group_id=group.id, date=start.date(), starts_at=start,
                         ends_at=start + timedelta(minutes=minutes), status=status)
        db.add(s)
        db.flush()
        return s

    return _make


@pytest.fixture
def attend(db):
    def _attend(session: ClassSession, student: User,
                participation: Participation = Participation.training,
                is_late: bool = False) -> Attendance:
        a = Attendance(session_id=session.id, student_id=student.id,
                       checked_in_at=session.starts_at, method=CheckinMethod.manual,
                       participation=participation, is_late=is_late)
        db.add(a)
        db.flush()
        return a

    return _attend


@pytest.fixture
def join_group(db):
    def _join(student: User, group, joined_at: date = date(2025, 1, 1),
              left_at: date | None = None) -> GroupMember:
        m = GroupMember(group_id=group.id, student_id=student.id, joined_at=joined_at,
                        left_at=left_at)
        db.add(m)
        db.flush()
        return m

    return _join


@pytest.fixture
def student_payload():
    """Уникальный телефон на каждый вызов: телефон — уникальный ключ."""
    tail = uuid.uuid4().int % 10_000_000
    return {
        "full_name": "Тестов Тест",
        "phone": f"+7701{tail:07d}",
        "password": "parol12345",
        "birth_date": "2000-03-14",
        "consent": True,
    }
