"""Кабинет ученика: /me/* и регистрация с дисциплиной."""

from datetime import date, datetime

import pytest

from app.models.enums import Participation
from app.models.training import GroupMember

pytestmark = pytest.mark.usefixtures("no_rate_limit")

ME_ENDPOINTS = [
    ("get", "/me/profile"),
    ("patch", "/me/profile"),
    ("get", "/me/progress"),
    ("get", "/me/groups"),
    ("get", "/me/schedule"),
    ("get", "/me/attendance"),
]


@pytest.mark.parametrize(("method", "path"), ME_ENDPOINTS)
def test_me_requires_token(client, method, path):
    kwargs = {"json": {}} if method == "patch" else {}
    assert getattr(client, method)(path, **kwargs).status_code == 401


# ── Регистрация ─────────────────────────────────────────────────────────


def _register(client, payload):
    r = client.post("/auth/register", json=payload)
    return r, {"Authorization": f"Bearer {r.json().get('access_token')}"}


def test_register_without_discipline_still_works(client, club, student_payload):
    r, h = _register(client, student_payload)
    assert r.status_code == 201
    assert client.get("/me/progress", headers=h).json() == []


def test_register_with_discipline_and_level(client, club, student_payload):
    r, h = _register(client, {**student_payload, "discipline_code": "bjj",
                              "belt_code": "blue", "stripes": 2})
    assert r.status_code == 201, r.text
    [p] = client.get("/me/progress", headers=h).json()
    assert p["discipline"]["code"] == "bjj"
    assert p["current_belt"]["code"] == "blue"
    assert p["stripes"] == 2
    assert p["is_default_belt"] is False
    assert p["next_belt"]["code"] == "purple"


def test_register_with_discipline_only_picks_first_belt_by_age(client, club, student_payload):
    kid = {**student_payload, "birth_date": "2016-01-01", "discipline_code": "bjj"}
    r, h = _register(client, kid)
    assert r.status_code == 201, r.text
    [p] = client.get("/me/progress", headers=h).json()
    assert p["current_belt"]["code"] == "kids_white"


@pytest.mark.parametrize(
    "extra",
    [
        {"discipline_code": "karate"},
        {"belt_code": "blue"},                                   # пояс без дисциплины
        {"discipline_code": "bjj", "belt_code": "beginner"},    # пояс чужой дисциплины
        {"discipline_code": "bjj", "belt_code": "kids_grey"},   # взрослому детский
        {"discipline_code": "grappling", "stripes": 1},         # у уровней нет страйпов
    ],
)
def test_register_rejects_bad_discipline_or_level(client, club, student_payload, extra):
    r = client.post("/auth/register", json={**student_payload, **extra})
    assert r.status_code == 422, r.text


# ── Профиль ─────────────────────────────────────────────────────────────


def test_profile_read_and_patch(client, make_user, auth):
    s = make_user(full_name="Старое Имя")
    h = auth(s)
    r = client.get("/me/profile", headers=h)
    assert r.status_code == 200
    assert r.json()["full_name"] == "Старое Имя"
    assert r.json()["join_date"] == "2025-01-01"

    r = client.patch("/me/profile", headers=h, json={
        "full_name": "  Новое   Имя ", "about": "Синий пояс из Шымкента",
        "emergency_contact": "Мама +77010000000", "birth_date": "1999-12-31",
    })
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["full_name"] == "Новое Имя"
    assert body["about"] == "Синий пояс из Шымкента"
    assert body["birth_date"] == "1999-12-31"

    # присланное поле меняется, остальное не трогается
    r = client.patch("/me/profile", headers=h, json={"about": ""})
    assert r.json()["about"] is None
    assert r.json()["emergency_contact"] == "Мама +77010000000"


@pytest.mark.parametrize(
    "body",
    [
        {"full_name": None},
        {"full_name": "Я"},
        {"about": "x" * 2001},
        {"emergency_contact": "x" * 161},
        {"birth_date": "2999-01-01"},
        {"phone": "+77019999999"},   # телефон так не меняется
        {"role": "owner"},
    ],
)
def test_profile_patch_validation(client, make_user, auth, body):
    r = client.patch("/me/profile", headers=auth(make_user()), json=body)
    assert r.status_code == 422, body


# ── Группы и расписание ─────────────────────────────────────────────────


def test_groups_and_schedule(client, club, make_user, auth, join_group):
    s = make_user()
    h = auth(s)
    assert client.get("/me/groups", headers=h).json() == []
    sched = client.get("/me/schedule", headers=h).json()
    assert sched["has_groups"] is False
    assert len(sched["slots"]) == 4  # всё расписание клуба

    join_group(s, club.bjj_adults)
    join_group(s, club.grappling_adults, left_at=date(2025, 2, 1))  # уже вышел
    [g] = client.get("/me/groups", headers=h).json()
    assert g["slug"] == "bjj-adults"
    assert g["discipline"]["code"] == "bjj"
    sched = client.get("/me/schedule", headers=h).json()
    assert sched["has_groups"] is True
    assert {slot["group_id"] for slot in sched["slots"]} == {str(club.bjj_adults.id)}
    assert len(sched["slots"]) == 2

    # группа даёт дисциплину — прогресс появляется без аттестаций
    [p] = client.get("/me/progress", headers=h).json()
    assert p["current_belt"]["code"] == "white" and p["is_default_belt"] is True


def test_progress_by_discipline_param(client, club, make_user, auth):
    h = auth(make_user())
    [p] = client.get("/me/progress?discipline=grappling", headers=h).json()
    assert p["current_belt"]["code"] == "beginner"
    assert client.get("/me/progress?discipline=karate", headers=h).status_code == 404


# ── История тренировок ──────────────────────────────────────────────────


def test_attendance_month(client, club, make_user, auth, join_group, make_session, attend):
    s = make_user()
    join_group(s, club.bjj_adults, joined_at=date(2025, 3, 1))
    attend(make_session(club.bjj_adults, datetime(2025, 3, 4, 19)), s)
    attend(make_session(club.bjj_adults, datetime(2025, 3, 6, 19)), s, Participation.observer)
    make_session(club.bjj_adults, datetime(2025, 3, 11, 19))
    make_session(club.bjj_adults, datetime(2025, 4, 1, 19))  # другой месяц

    r = client.get("/me/attendance?month=2025-03", headers=auth(s))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["month"] == "2025-03"
    assert [i["date"] for i in body["items"]] == ["2025-03-11", "2025-03-06", "2025-03-04"]
    assert [i["status_label"] for i in body["items"]] == ["Пропуск", "Присутствовал", "Присутствовал"]
    assert body["items"][1]["participation"] == "observer"
    assert (body["present"], body["absent"], body["total"]) == (2, 1, 3)
    assert body["attendance_pct"] == 66.7
    assert body["training_hours"] == 1.5


def test_attendance_empty_month_and_bad_param(client, make_user, auth):
    h = auth(make_user())
    body = client.get("/me/attendance?month=2024-02", headers=h).json()
    assert body["items"] == [] and body["attendance_pct"] is None
    assert client.get("/me/attendance", headers=h).status_code == 200  # текущий месяц
    for bad in ("2025-13", "2025-3", "март"):
        assert client.get(f"/me/attendance?month={bad}", headers=h).status_code == 422


def test_me_never_shows_other_students_data(client, club, make_user, auth, join_group, db):
    me, other = make_user(), make_user()
    join_group(other, club.bjj_adults)
    assert client.get("/me/groups", headers=auth(me)).json() == []
    assert db.get(GroupMember, (club.bjj_adults.id, other.id)) is not None
