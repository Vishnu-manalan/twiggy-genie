from datetime import timedelta

from backend.commerce import service


def add(c, d, **kw):
    return c.post("/api/cart", json={"dish_id": d["dish_id"], **kw})


def buy(c):
    q = c.post("/api/preview").json()
    return c.post("/api/orders", json={"cid": q["confirmation_id"]}).json()["order_id"]


def test_cart(shop):
    c, _, r = shop
    a, b = r["dishes"][:2]
    assert c.get("/api/menu/" + r["restaurant_id"]).json()["restaurants"][0]["name"] == r["name"]
    assert add(c, a).json()["total"] == a["price"] + 20
    assert add(c, a, operation="set", quantity=2).json()["total"] == a["price"] * 2 + 20
    assert (
        add(c, b, operation="replace", replace_id=a["dish_id"]).json()["items"][0]["name"]
        == b["name"]
    )
    assert add(c, b, operation="remove").json()["items"] == []
    assert c.post("/api/preview").status_code == 409


def test_lifecycle(shop):
    c, clock, r = shop
    add(c, r["dishes"][0])
    oid = buy(c)
    for state in service.STATES:
        assert c.get("/api/orders/" + oid).json()["status"] == state
        clock[0] += timedelta(seconds=service.STEP)
    assert c.post("/api/orders/" + oid + "/cancel").status_code == 409
    assert c.get("/api/orders").json()[0]["status"] == "DELIVERED"


def test_cancel(shop):
    c, clock, r = shop
    add(c, r["dishes"][0])
    path = "/api/orders/" + buy(c)
    assert c.post(path + "/cancel").json()["status"] == "CANCELLED"
    clock[0] += timedelta(days=1)
    assert c.get(path).json()["status"] == "CANCELLED"


def test_search(shop):
    c, _, _r = shop
    f = {"min_spice": 3, "max_eta": 30, "budget": 350, "min_rating": 4}
    rows = c.post("/api/search", json=f).json()["restaurants"]
    assert rows
    for row in rows:
        assert row["rating"] >= 4 and row["open"]
        for d in row["dishes"]:
            assert (
                d["price"] + 20 <= 350
                and d["spice"] >= 3
                and d["eta"] <= 30
                and "peanut" not in d["allergens"]
                and d["diet"] == "veg"
            )
