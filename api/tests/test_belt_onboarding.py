"""Этап 9: пояс со слов ученика при регистрации, правка тренером, ученик от тренера."""

from datetime import date, datetime, time, timedelta

import pytest

from app.core import clock
from app.models.enums import Role
from app.models.progress import Promotion

pytestmark = pytest.mark.usefixtures("no_rate_limit")


def _register(client, payload, **belt):
    r = client.post("/auth/register", json={**payload, **belt})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_register_with_belt_since_counts_time_in_belt(client, club, student_payload):
    since = clock.today() - timedelta(days=400)
    h = _register(client, student_payload, discipline_code="bjj", belt_code="blue",
                  stripes=2, belt_since=since.isoformat())
    [p] = client.get("/me/progress", headers=h).json()
    assert p["current_belt"]["code"] == "blue"
    assert p["stripes"] == 2
    assert p["belt_since"] == since.isoformat()
    assert p["months_in_belt"] >= 13
    assert p["self_reported"] is True
    assert p["is_default_belt"] is False


def test_register_belt_since_rules(client, club, student_payload):
    future = (clock.today() + timedelta(days=2)).isoformat()
    r = client.post("/auth/register", json={**student_payload, "discipline_code": "bjj",
                                             "belt_code": "white", "belt_since": future})
    assert r.status_code == 422
    r = client.post("/auth/register", json={**student_payload, "discipline_code": "bjj",
                                             "belt_code": "white", "belt_since": "1999-01-01"})
    assert r.status_code == 422  # раньше даты рождения
    r = client.post("/auth/register", json={**student_payload, "belt_since": "2024-01-01"})
    assert r.status_code == 422  # без дисциплины


def test_staff_fixes_self_reported_belt(client, db, club, make_user, auth, student_payload):
    h = _register(client, student_payload, discipline_code="bjj", belt_code="purple", stripes=1,
                  belt_since="2024-05-01")
    me = client.get("/me/profile", headers=h).json()
    trainer = make_user(Role.trainer)
    th = auth(trainer)

    listed = client.get("/admin/students", headers=th, params={"q": "Тестов"}).json()["items"]
    badge = next(i for i in listed if i["id"] == me["id"])["belts"][0]
    assert badge["self_reported"] is True

    r = client.put(f"/admin/students/{me['id']}/belt", headers=th,
                   json={"discipline_code": "bjj", "belt_code": "blue", "stripes": 3,
                         "belt_since": "2024-06-01"})
    assert r.status_code == 200, r.text
    [p] = r.json()
    assert (p["current_belt"]["code"], p["stripes"], p["self_reported"]) == ("blue", 3, False)
    assert p["belt_since"] == "2024-06-01"

    # правка той же записи, а не новая: история без «исправлений»
    rows = db.query(Promotion).filter(Promotion.student_id == me["id"]).all()
    assert len(rows) == 1
    assert rows[0].edited_by == trainer.id

    # следующая правка уже добавляет запись (как аттестация)
    r = client.put(f"/admin/students/{me['id']}/belt", headers=th,
                   json={"discipline_code": "bjj", "belt_code": "blue", "stripes": 4})
    assert r.json()[0]["stripes"] == 4
    assert db.query(Promotion).filter(Promotion.student_id == me["id"]).count() == 2


def test_set_belt_validation_and_rights(client, club, make_user, auth):
    s = make_user()
    th = auth(make_user(Role.trainer))
    url = f"/admin/students/{s.id}/belt"
    assert client.put(url, headers=auth(s), json={"discipline_code": "bjj",
                                                  "belt_code": "blue"}).status_code == 403
    assert client.put(url, headers=th, json={"discipline_code": "bjj", "belt_code": "nope"}
                      ).status_code == 422
    assert client.put(url, headers=th, json={"discipline_code": "grappling",
                                             "belt_code": "beginner", "stripes": 1}
                      ).status_code == 422  # у уровней грэпплинга нет страйпов
    r = client.put(url, headers=th, json={"discipline_code": "grappling", "belt_code": "beginner"})
    assert r.status_code == 200
    assert r.json()[0]["current_belt"]["code"] == "beginner"


def test_trainer_adds_student_with_temp_password(client, club, make_user, auth):
    th = auth(make_user(Role.trainer))
    body = {"full_name": "Новый Ученик", "phone": "+77079990011", "consent": True,
            "birth_date": "1995-02-02", "discipline_code": "bjj", "belt_code": "blue",
            "stripes": 1, "group_ids": [str(club.bjj_adults.id)]}
    r = client.post("/admin/students", headers=th, json=body)
    assert r.status_code == 201, r.text
    out = r.json()
    assert len(out["temp_password"]) == 8

    login = client.post("/auth/login", json={"phone": "+77079990011",
                                             "password": out["temp_password"]})
    assert login.status_code == 200
    card = client.get(f"/admin/students/{out['id']}", headers=th).json()
    assert [g["slug"] for g in card["groups"]] == ["bjj-adults"]
    assert card["progress"][0]["current_belt"]["code"] == "blue"
    assert card["progress"][0]["self_reported"] is False  # указал тренер

    assert client.post("/admin/students", headers=th, json=body).status_code == 409
    no_consent = {**body, "phone": "+77079990012", "consent": False}
    assert client.post("/admin/students", headers=th, json=no_consent).status_code == 422
    with_pwd = {**body, "phone": "+77079990013", "password": "parol12345"}
    assert client.post("/admin/students", headers=th, json=with_pwd).json()["temp_password"] is None


def test_student_cannot_add_students(client, make_user, auth):
    r = client.post("/admin/students", headers=auth(make_user()),
                    json={"full_name": "X Y", "phone": "+77079990014", "consent": True})
    assert r.status_code == 403


def test_public_belts_by_discipline(client, club):
    codes = [b["code"] for b in client.get("/public/belts", params={"discipline": "grappling"}).json()]
    assert codes == ["beginner", "intermediate"]
    assert client.get("/public/belts", params={"discipline": "nope"}).json() == []


def test_list_has_last_visit(client, club, make_user, auth, join_group, make_session, attend):
    s = make_user()
    join_group(s, club.bjj_adults, joined_at=date(2025, 1, 1))
    day = clock.today() - timedelta(days=3)
    session = make_session(club.bjj_adults, datetime.combine(day, time(19, 0)))
    attend(session, s)
    items = client.get("/admin/students", headers=auth(make_user(Role.trainer))).json()["items"]
    item = next(i for i in items if i["id"] == str(s.id))
    assert item["last_visit_at"] == (clock.today() - timedelta(days=3)).isoformat()
