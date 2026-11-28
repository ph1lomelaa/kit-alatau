"""Этап 10: занятия из расписания, QR-чек-ин, ручная отметка, «камера не работает»."""

from datetime import date, datetime, timedelta

import pytest
from starlette.requests import Request

from app.core import clock
from app.core.config import settings
from app.core.limiter import client_ip
from app.models.attendance import Attendance
from app.models.enums import MembershipStatus, Role, SessionStatus
from app.models.membership import Membership, Plan
from app.models.training import ClassSession
from app.services import checkin_service

pytestmark = pytest.mark.usefixtures("no_rate_limit")

TUESDAY = date(2026, 11, 17)  # у bjj-adults в фикстуре club занятия во вторник и четверг в 19:00, 90 мин


@pytest.fixture
def at(monkeypatch):
    """Подменить «сейчас»: время Алматы."""

    def _set(day: date, hh: int, mm: int = 0, ss: int = 0):
        moment = datetime(day.year, day.month, day.day, hh, mm, ss, tzinfo=clock.CLUB_TZ)
        monkeypatch.setattr(clock, "now", lambda: moment)
        monkeypatch.setattr(clock, "today", lambda: moment.date())
        return moment

    return _set


@pytest.fixture
def setup(db, club, make_user, auth, join_group, at):
    at(TUESDAY, 12)
    checkin_service.ensure_sessions(db, TUESDAY, 3)
    session = db.query(ClassSession).filter_by(group_id=club.bjj_adults.id, date=TUESDAY).one()
    student = make_user()
    join_group(student, club.bjj_adults, joined_at=date(2025, 1, 1))
    trainer = make_user(Role.trainer)
    return session, student, auth(student), auth(trainer)


def _token(client, th, session):
    r = client.post(f"/admin/sessions/{session.id}/token", headers=th)
    assert r.status_code == 200, r.text
    return r.json()["token"]


# ── Генерация занятий ───────────────────────────────────────────────────


def test_generation_is_idempotent_and_respects_changes(db, club):
    created = checkin_service.ensure_sessions(db, TUESDAY, 7)
    assert created == 4  # вт и чт BJJ, ср дети, пт грэпплинг
    assert checkin_service.ensure_sessions(db, TUESDAY, 7) == 0

    s = db.query(ClassSession).filter_by(group_id=club.bjj_adults.id, date=TUESDAY).one()
    starts = s.starts_at.astimezone(clock.CLUB_TZ)
    assert (starts.hour, starts.minute) == (19, 0)
    assert s.ends_at - s.starts_at == timedelta(minutes=90)

    # перенос на час позже и отмена не пересоздают исходное занятие
    s.starts_at += timedelta(hours=1)
    s.ends_at += timedelta(hours=1)
    db.commit()
    assert checkin_service.ensure_sessions(db, TUESDAY, 7) == 0


# ── QR ──────────────────────────────────────────────────────────────────


def test_qr_checkin_flow(client, db, setup, at):
    session, student, sh, th = setup
    at(TUESDAY, 18, 40)
    token = _token(client, th, session)
    db.refresh(session)
    assert session.status == SessionStatus.open

    r = client.post("/checkin", headers=sh, json={"token": token})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["already"] is False
    assert body["attendance"]["is_late"] is False
    assert body["attendance"]["method"] == "qr"
    assert body["session"]["group_name"] == "bjj-adults"

    again = client.post("/checkin", headers=sh, json={"token": token}).json()
    assert again["already"] is True
    assert db.query(Attendance).filter_by(session_id=session.id).count() == 1


def test_late_and_observer(client, setup, at):
    session, _, sh, th = setup
    at(TUESDAY, 19, 15)
    token = _token(client, th, session)
    r = client.post("/checkin", headers=sh, json={"token": token, "participation": "observer"})
    assert r.json()["attendance"]["is_late"] is True
    assert r.json()["attendance"]["participation"] == "observer"


def test_token_expires_and_window(client, setup, at):
    session, _, sh, th = setup
    at(TUESDAY, 19, 0)
    token = _token(client, th, session)
    at(TUESDAY, 19, 0, settings.checkin_token_ttl_sec + 1)
    assert client.post("/checkin", headers=sh, json={"token": token}).status_code == 410

    assert client.post("/checkin", headers=sh, json={"token": "x" * 24}).status_code == 404

    # после конца занятия код больше не выдаётся
    at(TUESDAY, 20, 31)
    assert client.post(f"/admin/sessions/{session.id}/token", headers=th).status_code == 409


def test_too_early_is_closed(client, setup, at):
    session, _, sh, th = setup
    at(TUESDAY, 18, 0)  # окно открывается в 18:30
    token = _token(client, th, session)
    assert client.post("/checkin", headers=sh, json={"token": token}).status_code == 409


def test_staff_cannot_check_in_and_student_cannot_issue(client, setup, at):
    session, _, sh, th = setup
    at(TUESDAY, 19, 0)
    token = _token(client, th, session)
    assert client.post("/checkin", headers=th, json={"token": token}).status_code == 403
    assert client.post(f"/admin/sessions/{session.id}/token", headers=sh).status_code == 403


def test_guest_from_other_group_counts(client, setup, make_user, auth, at):
    session, _, _, th = setup
    guest = make_user()
    at(TUESDAY, 19, 0)
    token = _token(client, th, session)
    assert client.post("/checkin", headers=auth(guest), json={"token": token}).status_code == 200
    roster = client.get(f"/admin/sessions/{session.id}", headers=th).json()["roster"]
    g = next(r for r in roster if r["student_id"] == str(guest.id))
    assert g["in_group"] is False and g["attendance"] is not None


def test_expired_membership_marks_debt(client, db, setup, at):
    session, student, sh, th = setup
    plan = Plan(code="m", name="Месяц", duration_days=30, price_kzt=1)
    db.add(plan)
    db.flush()
    db.add(Membership(student_id=student.id, plan_id=plan.id, starts_at=date(2026, 9, 1),
                      ends_at=date(2026, 10, 1), status=MembershipStatus.active))
    db.flush()
    at(TUESDAY, 19, 0)
    r = client.post("/checkin", headers=sh, json={"token": _token(client, th, session)})
    assert r.status_code == 200
    assert r.json()["has_debt"] is True


# ── Экран ученика ───────────────────────────────────────────────────────


def test_current_session_for_student(client, setup, at):
    session, _, sh, th = setup
    at(TUESDAY, 17, 0)
    cur = client.get("/checkin/current", headers=sh).json()
    assert cur["session"]["id"] == str(session.id)
    assert cur["can_check_in"] is False

    at(TUESDAY, 18, 45)
    cur = client.get("/checkin/current", headers=sh).json()
    assert cur["can_check_in"] is True and cur["attendance"] is None

    client.post("/checkin", headers=sh, json={"token": _token(client, th, session)})
    assert client.get("/checkin/current", headers=sh).json()["attendance"]["method"] == "qr"

    at(TUESDAY, 21, 0)  # занятие кончилось, других сегодня нет
    assert client.get("/checkin/current", headers=sh).json()["session"] is None


# ── «Камера не работает» ────────────────────────────────────────────────


def test_request_then_trainer_approves(client, db, setup, at):
    session, student, sh, th = setup
    at(TUESDAY, 19, 5)
    r = client.post("/checkin/request", headers=sh, json={"session_id": str(session.id)})
    assert r.status_code == 204
    assert client.get("/checkin/current", headers=sh).json()["request"] == "pending"

    listed = client.get("/admin/sessions", headers=th, params={"day": TUESDAY.isoformat()}).json()
    item = next(s for s in listed if s["id"] == str(session.id))
    assert (item["pending_requests"], item["present"], item["expected"]) == (1, 0, 1)
    assert item["is_now"] is True

    detail = client.get(f"/admin/sessions/{session.id}", headers=th).json()
    assert [q["student_id"] for q in detail["requests"]] == [str(student.id)]

    # подтверждение = отметка тренером
    r = client.post(f"/admin/sessions/{session.id}/attendance", headers=th,
                    json={"student_ids": [str(student.id)]})
    assert r.status_code == 200
    assert r.json()["requests"] == []
    me = client.get("/checkin/current", headers=sh).json()
    assert me["attendance"]["method"] == "manual" and me["request"] is None


def test_request_reject_and_rules(client, setup, make_user, auth, at):
    session, student, sh, th = setup
    at(TUESDAY, 19, 5)
    stranger = make_user()
    r = client.post("/checkin/request", headers=auth(stranger), json={"session_id": str(session.id)})
    assert r.status_code == 403

    client.post("/checkin/request", headers=sh, json={"session_id": str(session.id)})
    r = client.post(f"/admin/sessions/{session.id}/requests/{student.id}/reject", headers=th)
    assert r.json()["requests"] == []
    assert client.get("/checkin/current", headers=sh).json()["request"] == "rejected"

    at(TUESDAY, 21, 0)
    r = client.post("/checkin/request", headers=sh, json={"session_id": str(session.id)})
    assert r.status_code == 409


# ── Тренер: ручная и массовая отметка, отмена, перенос ─────────────────


def test_mass_mark_change_participation_unmark(client, setup, make_user, join_group, club, at):
    session, student, _, th = setup
    other = make_user()
    join_group(other, club.bjj_adults, joined_at=date(2025, 1, 1))
    at(TUESDAY, 22, 0)  # отмечают после тренировки

    url = f"/admin/sessions/{session.id}/attendance"
    r = client.post(url, headers=th, json={"student_ids": [str(student.id), str(other.id)]})
    roster = {x["student_id"]: x for x in r.json()["roster"]}
    a = roster[str(student.id)]["attendance"]
    assert a["method"] == "mass" and a["is_late"] is False

    r = client.post(url, headers=th, json={"student_ids": [str(other.id)], "participation": "observer"})
    roster = {x["student_id"]: x for x in r.json()["roster"]}
    assert roster[str(other.id)]["attendance"]["participation"] == "observer"

    r = client.delete(f"{url}/{student.id}", headers=th)
    roster = {x["student_id"]: x for x in r.json()["roster"]}
    assert roster[str(student.id)]["attendance"] is None

    bad = client.post(url, headers=th, json={"student_ids": [str(make_user(Role.trainer).id)]})
    assert bad.status_code == 422


def test_cancel_and_move(client, setup, at):
    session, _, sh, th = setup
    at(TUESDAY, 12)
    url = f"/admin/sessions/{session.id}"
    r = client.patch(url, headers=th, json={"status": "cancelled", "note": "Зал занят"})
    assert r.json()["session"]["status"] == "cancelled"
    assert client.post(f"{url}/token", headers=th).status_code == 409
    assert client.get("/checkin/current", headers=sh).json()["session"] is None

    new_start = datetime(2026, 11, 17, 20, 0, tzinfo=clock.CLUB_TZ).isoformat()
    r = client.patch(url, headers=th, json={"status": "planned", "starts_at": new_start, "duration_min": 60})
    s = r.json()["session"]
    assert s["status"] == "planned" and s["note"] == "Зал занят"
    assert datetime.fromisoformat(s["ends_at"]) - datetime.fromisoformat(s["starts_at"]) == timedelta(hours=1)

    naive = client.patch(url, headers=th, json={"starts_at": "2026-11-17T20:00:00"})
    assert naive.status_code == 422


def test_checkin_shows_in_my_attendance(client, setup, at):
    session, _, sh, th = setup
    at(TUESDAY, 18, 50)
    client.post("/checkin", headers=sh, json={"token": _token(client, th, session)})
    at(TUESDAY, 21, 0)
    month = client.get("/me/attendance", headers=sh, params={"month": "2026-11"}).json()
    assert month["present"] == 1
    assert month["training_hours"] == 1.5


def test_client_ip_uses_forwarded_for():
    req = Request({"type": "http", "headers": [(b"x-forwarded-for", b"203.0.113.7, 172.18.0.4")],
                   "client": ("172.18.0.4", 1234)})
    assert client_ip(req) == "203.0.113.7"
    plain = Request({"type": "http", "headers": [], "client": ("10.0.0.2", 1)})
    assert client_ip(plain) == "10.0.0.2"
