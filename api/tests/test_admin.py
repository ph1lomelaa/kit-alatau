"""Панель тренера: права по ролям и данные спортсменов."""

import uuid
from datetime import date, datetime, timedelta

import pytest

from app.core import clock
from app.models.enums import MembershipStatus, Role
from app.models.membership import Membership, Plan
from app.models.progress import Promotion
from app.models.training import GroupMember
from app.cli import run as cli_run

pytestmark = pytest.mark.usefixtures("no_rate_limit")

STAFF_BODY = {"full_name": "Тренер Тренеров", "phone": "+77075550011", "password": "trener12345"}


# ── Права ───────────────────────────────────────────────────────────────


def test_admin_requires_token(client):
    sid = uuid.uuid4()
    assert client.post("/admin/staff", json=STAFF_BODY).status_code == 401
    assert client.get("/admin/students").status_code == 401
    assert client.get(f"/admin/students/{sid}").status_code == 401
    assert client.put(f"/admin/students/{sid}/groups", json={"group_ids": []}).status_code == 401


def test_student_cannot_use_admin(client, make_user, auth):
    me, other = make_user(), make_user()
    h = auth(me)
    assert client.get("/admin/students", headers=h).status_code == 403
    # ученик не читает другого ученика — и себя через админку тоже
    assert client.get(f"/admin/students/{other.id}", headers=h).status_code == 403
    assert client.get(f"/admin/students/{me.id}", headers=h).status_code == 403
    r = client.put(f"/admin/students/{other.id}/groups", headers=h, json={"group_ids": []})
    assert r.status_code == 403
    assert client.post("/admin/staff", headers=h, json=STAFF_BODY).status_code == 403


def test_trainer_cannot_create_staff(client, make_user, auth):
    trainer = make_user(Role.trainer)
    assert client.post("/admin/staff", headers=auth(trainer), json=STAFF_BODY).status_code == 403


def test_owner_creates_trainer_who_can_log_in(client, make_user, auth):
    owner = make_user(Role.owner)
    r = client.post("/admin/staff", headers=auth(owner), json={**STAFF_BODY, "phone": "87075550011"})
    assert r.status_code == 201, r.text
    assert r.json()["role"] == "trainer"
    assert r.json()["phone"] == "+77075550011"

    login = client.post("/auth/login", json={"phone": "+77075550011", "password": "trener12345"})
    assert login.status_code == 200
    h = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/admin/students", headers=h).status_code == 200

    assert client.post("/admin/staff", headers=auth(owner), json=STAFF_BODY).status_code == 409
    short = {**STAFF_BODY, "phone": "+77075550022", "password": "korotk"}
    assert client.post("/admin/staff", headers=auth(owner), json=short).status_code == 422


# ── CLI ─────────────────────────────────────────────────────────────────


def test_cli_creates_owner(db, client):
    args = ["create-owner", "--phone", "8 707 123 45 67", "--name", "Владелец Клуба",
            "--password", "vladelec123"]
    assert cli_run(args, db) == 0
    assert cli_run(args, db) == 1  # второй раз тот же телефон — отказ
    assert cli_run([*args[:-1], "korotko"], db) == 2

    login = client.post("/auth/login", json={"phone": "+77071234567", "password": "vladelec123"})
    assert login.status_code == 200
    h = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/auth/me", headers=h).json()["user"]["role"] == "owner"
    assert client.post("/admin/staff", headers=h, json=STAFF_BODY).status_code == 201


# ── Список спортсменов ──────────────────────────────────────────────────


@pytest.fixture
def roster(db, club, make_user, join_group, make_session, attend):
    today = clock.today()
    plan = Plan(code=f"p-{uuid.uuid4().hex[:6]}", name="Месяц", duration_days=30, price_kzt=1)
    db.add(plan)
    db.flush()

    aida = make_user(full_name="Аида Серикова", phone="+77011110001")
    bolat = make_user(full_name="Болат Нурланов", phone="+77012220002")
    make_user(Role.trainer, full_name="Аида Тренер")  # персонал в список не попадает

    join_group(aida, club.bjj_adults, joined_at=date(2025, 3, 1))
    db.add(Promotion(student_id=aida.id, discipline_id=club.bjj.id, to_belt_id=club.blue.id,
                     stripes=1, promoted_at=date(2025, 2, 1)))
    attend(make_session(club.bjj_adults, datetime(2025, 3, 4, 19)), aida)
    make_session(club.bjj_adults, datetime(2025, 3, 6, 19))

    db.add_all([
        Membership(student_id=aida.id, plan_id=plan.id, starts_at=today - timedelta(days=5),
                   ends_at=today + timedelta(days=25), status=MembershipStatus.active),
        Membership(student_id=bolat.id, plan_id=plan.id, starts_at=today - timedelta(days=60),
                   ends_at=today - timedelta(days=30), status=MembershipStatus.active),
    ])
    db.flush()
    return aida, bolat


def test_students_list(client, club, make_user, auth, roster):
    aida, bolat = roster
    carl = make_user(full_name="Карл Без Абонемента")
    h = auth(make_user(Role.trainer))

    body = client.get("/admin/students", headers=h).json()
    assert body["total"] == 3
    rows = {row["id"]: row for row in body["items"]}
    a = rows[str(aida.id)]
    assert a["phone"] == "+77011110001"
    assert [(b["belt_code"], b["stripes"]) for b in a["belts"]] == [("blue", 1)]
    assert [g["slug"] for g in a["groups"]] == ["bjj-adults"]
    assert a["training_hours"] == 1.5
    assert a["attendance_pct"] == 50.0
    assert a["membership_status"] == "active"
    assert rows[str(bolat.id)]["membership_status"] == "expired"
    assert rows[str(bolat.id)]["belts"] == []
    assert rows[str(carl.id)]["membership_status"] == "none"
    assert rows[str(carl.id)]["attendance_pct"] is None


def test_students_search_and_group_filter(client, club, make_user, auth, roster):
    aida, bolat = roster
    h = auth(make_user(Role.owner))

    def ids(query):
        return [row["id"] for row in client.get(f"/admin/students{query}", headers=h).json()["items"]]

    assert ids("?q=Аида") == [str(aida.id)]
    assert ids("?q=222") == [str(bolat.id)]                    # часть телефона
    assert ids("?q=%25") == []                                 # «%» ищется буквально
    assert ids(f"?group_id={club.bjj_adults.id}") == [str(aida.id)]
    assert ids(f"?group_id={club.bjj_kids.id}") == []
    r = client.get("/admin/students?limit=1", headers=h).json()
    assert r["total"] == 2 and len(r["items"]) == 1


# ── Карточка и группы ───────────────────────────────────────────────────


def test_student_card(client, club, make_user, auth, roster):
    aida, _ = roster
    h = auth(make_user(Role.trainer))
    r = client.get(f"/admin/students/{aida.id}", headers=h)
    assert r.status_code == 200, r.text
    card = r.json()
    assert card["profile"]["full_name"] == "Аида Серикова"
    assert [g["slug"] for g in card["groups"]] == ["bjj-adults"]
    [p] = card["progress"]
    assert p["current_belt"]["code"] == "blue" and p["stripes"] == 1
    assert card["membership_status"] == "active"
    assert card["attendance_pct"] == 50.0

    trainer = make_user(Role.trainer)
    assert client.get(f"/admin/students/{trainer.id}", headers=h).status_code == 404
    assert client.get(f"/admin/students/{uuid.uuid4()}", headers=h).status_code == 404


def test_set_student_groups(client, db, club, make_user, auth, join_group):
    s = make_user()
    old = join_group(s, club.bjj_adults, joined_at=date(2025, 1, 1))
    h = auth(make_user(Role.trainer))
    url = f"/admin/students/{s.id}/groups"

    r = client.put(url, headers=h, json={"group_ids": [str(club.bjj_kids.id),
                                                       str(club.grappling_adults.id)]})
    assert r.status_code == 200, r.text
    assert sorted(g["slug"] for g in r.json()) == ["bjj-kids", "grappling-adults"]

    # старое членство закрыто вчерашним днём, а не удалено — история остаётся
    db.refresh(old)
    assert old.left_at == clock.today() - timedelta(days=1)
    student_view = client.get("/me/groups", headers=auth(s)).json()
    assert sorted(g["slug"] for g in student_view) == ["bjj-kids", "grappling-adults"]

    # запись, созданная сегодня, при удалении просто исчезает
    r = client.put(url, headers=h, json={"group_ids": [str(club.bjj_kids.id)]})
    assert [g["slug"] for g in r.json()] == ["bjj-kids"]
    assert db.get(GroupMember, (club.grappling_adults.id, s.id)) is None

    # возвращение в старую группу открывает членство заново
    r = client.put(url, headers=h, json={"group_ids": [str(club.bjj_adults.id)]})
    assert [g["slug"] for g in r.json()] == ["bjj-adults"]

    assert client.put(url, headers=h, json={"group_ids": []}).json() == []
    bad = client.put(url, headers=h, json={"group_ids": [str(uuid.uuid4())]})
    assert bad.status_code == 422
    other_staff = make_user(Role.trainer)
    r = client.put(f"/admin/students/{other_staff.id}/groups", headers=h, json={"group_ids": []})
    assert r.status_code == 404
