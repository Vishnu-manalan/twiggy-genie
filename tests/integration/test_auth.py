from uuid import uuid4

from sqlalchemy import func, select

from backend.database.core import Session
from backend.database.models import Contains, Dish, Restaurant
from scripts.audit_dataset import audit


def account():
    return {
        "email": f"{uuid4()}@example.org",
        "password": "unique-test-phrase",
        "profile": {
            "city": "Delhi",
            "address": "Test address",
            "diet": "veg",
            "allergens": ["Peanuts"],
        },
    }


def bearer(response):
    return {"Authorization": "Bearer " + response.json()["token"]}


def test_catalogue():
    with Session() as s:
        for m, n in [
            (Restaurant, 120),
            (Dish, 3000),
            (Contains, sum(audit()["allergens"].values())),
        ]:
            assert s.scalar(select(func.count()).select_from(m)) == n
        assert s.get(Dish, "D0001").price == 34300


def test_sessions(client):
    a = account()
    r = client.post("/api/signup", json=a)
    assert r.status_code == 201, r.text
    h = bearer(r)
    assert client.post("/api/signup", json=a).status_code == 409
    assert client.get("/api/profile").status_code in (401, 403)
    assert client.get("/api/profile", headers=h).json()["allergens"] == ["peanut"]
    a.pop("profile")
    assert client.post("/api/login", json={**a, "password": "bad-test-phrase"}).status_code == 401
    other = bearer(client.post("/api/login", json=a))
    assert client.post("/api/logout", headers=h).status_code == 200
    for x in [other, h, {"Authorization": "Bearer invalid"}]:
        assert client.get("/api/profile", headers=x).status_code == 401


def test_isolation(client):
    a, b = account(), account()
    first, second = [bearer(client.post("/api/signup", json=x)) for x in (a, b)]
    p = {**a["profile"], "city": "Mumbai"}
    assert client.put("/api/profile", json=p, headers=first).status_code == 200
    assert client.get("/api/profile", headers=second).json()["city"] == "Delhi"
    for invalid in [
        {"user_id": "other"},
        {"allergens": ["unknown"]},
        {"lat": 12},
        {"budget": -1},
    ]:
        assert client.put("/api/profile", json={**p, **invalid}, headers=first).status_code == 422
