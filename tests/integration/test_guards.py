from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

from backend.auth.routes import Details, authenticate, create
from backend.commerce import service as svc
from backend.database.core import Session

from .test_auth import account, bearer
from .test_orders import add


@pytest.mark.parametrize(
    "bad",
    [
        {"quantity": -1},
        {"quantity": 0},
        {"quantity": 51},
        {"quantity": True},
        {"price": 0},
        {"user_id": "rogue"},
        {"operation": "delete"},
        {"budget": -1},
        {"max_eta": 0},
    ],
)
def test_bad_input(bad):
    with pytest.raises(ValueError):
        svc.Change(dish_id="x", **bad)


@pytest.mark.parametrize(
    "diet,kind,jain,ok",
    [
        ("veg", "egg", False, False),
        ("veg", "veg", False, True),
        ("jain", "veg", False, False),
        ("jain", "veg", True, True),
        ("jain", "nonveg", True, False),
        ("eggetarian", "egg", False, True),
        ("eggetarian", "nonveg", False, False),
        ("eggetarian", "veg", False, True),
        ("nonveg", "nonveg", False, True),
    ],
)
def test_diets(diet, kind, jain, ok):
    assert svc.compatible(SimpleNamespace(veg_type=kind, jain_friendly=jain), diet) == ok


@pytest.mark.parametrize("known,tags", [(False, set()), (True, {"peanut"})])
def test_allergy(known, tags):
    assert not svc.allowed(
        SimpleNamespace(known=known), tags, {"diets": [], "allergens": ["peanut"]}
    )


def test_limits(shop):
    c, _, r = shop
    d = r["dishes"][0]
    for kw in [{"budget": int(d["price"]) + 19}, {"max_eta": d["eta"] - 1}]:
        assert add(c, d, **kw).status_code == 409
        assert not c.get("/api/cart").json()["items"]
    assert add(c, d, budget=int(d["price"]) + 20).status_code == 200
    assert add(c, d, budget=9999).status_code == 409


def test_approval(shop):
    c, _, r = shop
    add(c, r["dishes"][0], quantity=25)
    q = c.post("/api/preview").json()
    path = "/api/orders"
    params = {"cid": q["confirmation_id"]}
    assert c.post(path, json=params).status_code == 403
    for password, code in [
        ("wrong", 403),
        ("unique-test-phrase", 200),
        ("unique-test-phrase", 409),
    ]:
        assert (
            c.post(
                "/api/approve", json={"challenge": q["challenge"], "password": password}
            ).status_code
            == code
        )
    assert c.post(path, json=params).status_code == 200
    assert c.post(path, json=params).status_code == 409


@pytest.mark.parametrize("why", ["user", "profile", "cart", "expired", "closed"])
def test_stale(shop, why):
    c, clock, r = shop
    d = r["dishes"][0]
    add(c, d)
    cid = c.post("/api/preview").json()["confirmation_id"]
    if why == "user":
        c.headers.update(bearer(c.post("/api/signup", json=account())))
    if why == "profile":
        c.put("/api/profile", json=account()["profile"])
    if why == "cart":
        add(c, d)
    if why == "expired":
        clock[0] += timedelta(minutes=5)
    if why == "closed":
        clock[0] = clock[0].replace(hour=17, minute=29)
        cid = c.post("/api/preview").json()["confirmation_id"]
        clock[0] += timedelta(minutes=1)
    assert c.post("/api/orders", json={"cid": cid}).status_code == 409


def test_race(monkeypatch):
    monkeypatch.setattr(svc, "now", lambda: datetime(2026, 12, 26, 8, tzinfo=UTC))
    with Session.begin() as s:
        token = create(
            s, str(uuid4()) + "@race.invalid", uuid4().hex, Details(**account()["profile"])
        )["token"]
        u = authenticate(s, token)
        d = svc.catalogue(s, u, svc.Filter())["restaurants"][0]["dishes"][0]
        svc.change(s, u, svc.Change(dish_id=d["dish_id"]))
        cid = svc.preview(s, u)["confirmation_id"]
    gate = Barrier(2)

    def submit(_):
        gate.wait(timeout=10)
        try:
            with Session.begin() as s:
                svc.place(s, authenticate(s, token), cid)
            return 200
        except HTTPException as exc:
            return exc.status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(submit, range(2))) == [200, 409]
