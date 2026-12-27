from collections import Counter
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends
from sqlalchemy import select

from backend.auth.routes import current
from backend.commerce import service
from backend.database.core import db
from backend.database.models import Dish, Event, Line, Order, Restaurant

router = APIRouter()


def meal(hour):
    if 5 <= hour < 11:
        return "Breakfast", ("dosa", "idli", "poha", "paratha")
    if 11 <= hour < 16:
        return "Lunch", ("rice", "thali", "biryani")
    if 16 <= hour < 19:
        return "Snack", ("chaat", "samosa", "roll")
    return "Dinner", ("dal", "paneer", "curry", "biryani")


@router.get("/api/picks")
def picks(u=Depends(current), s=Depends(db, scope="function")):
    freq, places, cuisines, spices = Counter(), Counter(), Counter(), Counter()
    for dish, r in s.execute(
        select(Dish, Restaurant)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .join(Line, Line.dish_id == Dish.id)
        .join(Order, Line.order_id == Order.id)
        .join(Event, Event.order_id == Order.id)
        .where(Order.user_id == u.id, Event.status == "DELIVERED")
    ):
        freq[dish.id] += 1
        places[r.id] += 1
        cuisines[r.cuisine] += 1
        spices[dish.spice_level] += 1
    label, terms = meal(service.now().astimezone(ZoneInfo("Asia/Kolkata")).hour)
    ranked = []
    for r in service.catalogue(s, u, service.Filter())["restaurants"]:
        for d in r["dishes"]:
            repeat = freq[d["dish_id"]]
            match = any(word in d["name"].lower() for word in terms)
            score = (
                repeat * 20
                + places[r["restaurant_id"]] * 3
                + cuisines[r["cuisine"]]
                + spices[d["spice"]]
                + 4 * match
            )
            if score:
                ranked.append(
                    (
                        score,
                        {
                            **d,
                            "reason": "Ordered before"
                            if repeat
                            else label + " pick"
                            if match
                            else "Similar to past orders",
                            "restaurant": r["name"],
                        },
                    )
                )
    return [d for _, d in sorted(ranked, key=lambda x: -x[0])[:3]]
