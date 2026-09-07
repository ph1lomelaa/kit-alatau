"""Авторизация. Проверяем правила, которые план фиксирует в разделе 12."""

import pytest


def test_register_returns_access_token(client, student_payload):
    r = client.post("/auth/register", json=student_payload)
    assert r.status_code == 201, r.text
    assert r.json()["access_token"]
    # refresh уходит только в куку и в теле ответа его быть не должно
    assert "refresh" not in r.text.lower()
    assert "ktt_refresh" in r.cookies


def test_password_shorter_than_eight_is_rejected(client, student_payload):
    """В прототипах правило было то 6, то 8 символов. Теперь одно: 8."""
    r = client.post("/auth/register", json={**student_payload, "password": "korot12"})
    assert r.status_code == 422


def test_registration_requires_consent(client, student_payload):
    """Закон РК о персональных данных: без галочки регистрации нет."""
    r = client.post("/auth/register", json={**student_payload, "consent": False})
    assert r.status_code == 422


def test_duplicate_phone_is_rejected(client, student_payload):
    client.post("/auth/register", json=student_payload)
    r = client.post("/auth/register", json=student_payload)
    assert r.status_code == 409


@pytest.mark.parametrize("typed", ["87011112233", "8 701 111 22 33", "+7 (701) 111-22-33"])
def test_phone_is_normalised_to_plus_seven(client, student_payload, typed):
    """Один и тот же телефон, набранный по-разному, — один аккаунт."""
    client.post("/auth/register", json={**student_payload, "phone": typed})
    r = client.post("/auth/login", json={"phone": "+77011112233", "password": "parol12345"})
    assert r.status_code == 200


def test_wrong_password_is_rejected(client, student_payload):
    client.post("/auth/register", json=student_payload)
    r = client.post(
        "/auth/login", json={"phone": student_payload["phone"], "password": "nepravilny"}
    )
    assert r.status_code == 401


def test_me_requires_token(client):
    assert client.get("/auth/me").status_code == 401


def test_me_returns_own_profile(client, student_payload):
    token = client.post("/auth/register", json=student_payload).json()["access_token"]
    r = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.json()["user"]["phone"] == student_payload["phone"]
    assert r.json()["user"]["role"] == "student"
    assert r.json()["profile"] is not None


def test_refresh_rotates_and_old_token_stops_working(client, student_payload):
    """Одноразовость refresh — то, ради чего он вообще лежит в БД:
    утёкший токен не должен работать после первого обмена."""
    client.post("/auth/register", json=student_payload)
    old = client.cookies["ktt_refresh"]

    assert client.post("/auth/refresh").status_code == 200
    assert client.cookies["ktt_refresh"] != old

    client.cookies.set("ktt_refresh", old)
    assert client.post("/auth/refresh").status_code == 401


def test_logout_kills_the_session(client, student_payload):
    client.post("/auth/register", json=student_payload)
    assert client.post("/auth/logout").status_code == 200
    assert client.post("/auth/refresh").status_code == 401
