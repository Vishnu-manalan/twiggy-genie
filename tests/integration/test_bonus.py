from datetime import timedelta

import pytest

from backend.agent.chat import constrain, normalize
from backend.commerce import service
from backend.commerce.recommend import meal

from .test_orders import add, buy


@pytest.mark.parametrize(
    "query",
    [
        "300 ke andar kuch spicy veg chahiye, peanuts nahi",
        "veg teekha 300 se kam, moongfali nahi",
        "spicy veg under 300 no peanuts",
    ],
)
def test_hinglish(query):
    m = {}
    assert constrain(normalize(query), m)
    assert (
        m["rules"] == {"diet": "veg", "allergens": ["peanut"], "budget": 299}
        and m["min_spice"] == 4
    )


@pytest.mark.parametrize(
    "hour,label", [(8, "Breakfast"), (13, "Lunch"), (17, "Snack"), (21, "Dinner")]
)
def test_meal(hour, label):
    assert meal(hour)[0] == label


def test_memory(shop):
    c, clock, r = shop
    d = r["dishes"][0]
    add(c, d)
    buy(c)
    clock[0] += timedelta(seconds=4 * service.STEP)
    assert c.get("/api/orders").json()[0]["status"] == "DELIVERED"
    assert c.get("/api/picks").json()[0]["dish_id"] == d["dish_id"]
    profile = c.get("/api/profile").json()
    profile["budget"] = 1
    c.put("/api/profile", json=profile)
    assert c.get("/api/picks").json() == []
