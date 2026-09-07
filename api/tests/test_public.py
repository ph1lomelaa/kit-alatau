"""Витрина: единственное место, где неавторизованный пишет в БД."""


def test_lead_is_created_from_the_site_form(client):
    r = client.post(
        "/public/leads",
        json={"name": "Айдана  Ким", "phone": "87055553311", "interest": "BJJ — дети"},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["phone"] == "+77055553311"   # нормализация работает и здесь
    assert body["name"] == "Айдана Ким"      # двойной пробел схлопнут
    assert body["status"] == "new"


def test_lead_with_garbage_phone_is_rejected(client):
    r = client.post("/public/leads", json={"name": "Айдана", "phone": "нет"})
    assert r.status_code == 422


def test_public_endpoints_need_no_token(client):
    for path in ("/public/disciplines", "/public/groups", "/public/schedule", "/public/plans"):
        assert client.get(path).status_code == 200, path
