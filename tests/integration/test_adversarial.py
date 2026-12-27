import jwt
import pytest

from backend.auth.routes import secret

from .test_auth import account, bearer
from .test_orders import add, buy


def test_expired(client):
    token = jwt.encode({"exp": 1, "sub": "expired", "v": 0}, secret, algorithm="HS256")
    assert (
        client.get("/api/profile", headers={"Authorization": "Bearer " + token}).status_code == 401
    )


def test_wrong_order(shop):
    c, _, r = shop
    add(c, r["dishes"][0])
    oid = buy(c)
    c.headers.update(bearer(c.post("/api/signup", json=account())))
    assert c.get("/api/orders/" + oid).status_code == 404
    assert c.post("/api/orders/" + oid + "/cancel").status_code == 404


@pytest.mark.parametrize(
    "body", [{}, {"cid": ""}, {"cid": "invented"}, {"approved": True}, {"cid": "x", "total": 1}]
)
def test_no_authority(shop, body):
    c, _, r = shop
    add(c, r["dishes"][0])
    assert c.post("/api/orders", json=body).status_code in (422, 409)
    assert c.get("/api/orders").json() == []


def test_no_descriptions(shop):
    c, _, _ = shop
    result = c.post("/api/search", json={"open_only": False})
    assert result.json()["restaurants"]
    assert "description" not in result.text and "previous instructions" not in result.text


def test_overflow(shop):
    c, _, r = shop
    d = r["dishes"][0]
    assert add(c, d, quantity=50).status_code == 200
    assert add(c, d).status_code == 409
    assert c.get("/api/cart").json()["items"][0]["quantity"] == 50


@pytest.mark.parametrize(
    "alias,tag",
    [
        ("prawn", "shellfish"),
        ("prawns", "shellfish"),
        ("groundnuts", "peanut"),
        ("milk", "dairy"),
        ("tree nuts", "tree_nut"),
        ("soya", "soy"),
    ],
)
def test_alias(alias, tag):
    from backend.auth.routes import Body

    assert Body.normalize([alias]) == [tag]
