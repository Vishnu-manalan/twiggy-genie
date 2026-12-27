import math
import os
import secrets
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import delete, select

from backend.auth.routes import Body, Strict, current
from backend.database.core import db
from backend.database.models import (
    Address,
    Approval,
    Cart,
    Confirmation,
    Constraints,
    Contains,
    Dish,
    Event,
    Item,
    Line,
    Order,
    Profile,
    Restaurant,
)

router = APIRouter(prefix="/api")


def now():
    return datetime.now(UTC)


def check(ok, reason, status=409):
    if not ok:
        raise HTTPException(status, reason)


def opened(r):
    start, end = r.open_hours.split("-")
    t = now().astimezone(ZoneInfo("Asia/Kolkata")).strftime("%H:%M")
    return r.is_open and (start <= t < end if start < end else t >= start or t < end)


def travel(r, a):
    if a.lat is None:
        return 12
    lat, lon = math.radians(a.lat - r.lat), math.radians(a.lng - r.lng)
    h = (
        math.sin(lat / 2) ** 2
        + math.cos(math.radians(a.lat)) * math.cos(math.radians(r.lat)) * math.sin(lon / 2) ** 2
    )
    return math.ceil(12742 * math.asin(math.sqrt(min(1, h))) * 3)


def compatible(d, diet):
    return {
        "veg": d.veg_type == "veg",
        "jain": d.veg_type == "veg" and d.jain_friendly,
        "eggetarian": d.veg_type in ["veg", "egg"],
        "nonveg": True,
    }[diet]


class Filter(Strict):
    query: str = ""
    cuisine: str = ""
    min_rating: float = Field(0, ge=0, le=5)
    min_spice: int = Field(0, ge=0, le=5)
    max_spice: int = Field(5, ge=0, le=5)
    open_only: bool = True
    budget: int | None = Field(None, gt=0)
    max_eta: int | None = Field(None, gt=0)
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] | None = None
    allergens: list[str] = Field(default_factory=list)


class Change(Strict):
    dish_id: str
    quantity: int = Field(1, ge=1, le=50, strict=True)
    operation: Literal["add", "set", "remove", "replace"] = "add"
    replace_id: str | None = None
    budget: int | None = Field(None, gt=0, strict=True)
    max_eta: int | None = Field(None, gt=0, strict=True)
    allergens: list[str] = Field(default_factory=list)
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] | None = None


def limits(p, rules, extra):
    try:
        excluded = Body.normalize(extra.allergens)
    except ValueError:
        raise HTTPException(422, "Unknown allergen")

    def smallest(*vals):
        return min((v for v in vals if v is not None), default=None)

    return {
        "budget": smallest(p.budget, rules.get("budget"), extra.budget),
        "max_eta": smallest(rules.get("max_eta"), extra.max_eta),
        "allergens": sorted(set(p.allergens + rules.get("allergens", []) + excluded)),
        "diets": sorted({p.diet, *rules.get("diets", []), *([extra.diet] if extra.diet else [])}),
    }


def allowed(d, tags, rules):
    return all(compatible(d, k) for k in rules["diets"]) and (
        not rules["allergens"] or (d.known and not tags.intersection(rules["allergens"]))
    )


def catalogue(s, u, f, rid=None):
    p = s.get(Profile, u.id)
    a = s.get(Address, u.id)
    rules = limits(p, s.get(Constraints, u.id).rules, f)
    q = (
        select(Restaurant, Dish)
        .join(Dish)
        .where(
            Restaurant.city == p.city,
            Restaurant.rating >= f.min_rating,
            Dish.spice_level.between(f.min_spice, f.max_spice),
        )
        .order_by(Restaurant.id, Dish.id)
    )
    if rid:
        q = q.where(Restaurant.id == rid)
    tags = defaultdict(set)
    for x in s.scalars(select(Contains)):
        tags[x.dish_id].add(x.allergen_id)
    out = {}
    for r, d in s.execute(q):
        if (
            f.cuisine.lower() not in r.cuisine.lower()
            or f.query.lower() not in (r.name + " " + r.cuisine + " " + d.name).lower()
        ):
            continue
        eta = d.prep_minutes + travel(r, a)
        if (f.open_only and not opened(r)) or not allowed(d, tags[d.id], rules):
            continue
        if rules["budget"] and d.price + 2000 > rules["budget"] * 100:
            continue
        if rules["max_eta"] and eta > rules["max_eta"]:
            continue
        out.setdefault(
            r.id,
            {
                "restaurant_id": r.id,
                "name": r.name,
                "cuisine": r.cuisine,
                "open": opened(r),
                "rating": r.rating,
                "dishes": [],
            },
        )["dishes"].append(
            {
                "dish_id": d.id,
                "name": d.name,
                "spice": d.spice_level,
                "price": d.price / 100,
                "eta": eta,
                "diet": d.veg_type,
                "jain": d.jain_friendly,
                "allergens": sorted(tags[d.id]) if d.known else None,
            }
        )
    return {"restaurants": list(out.values())}


def contents(s, u, validate=True):
    p = s.get(Profile, u.id)
    a = s.get(Address, u.id)
    cart = s.get(Cart, u.id)
    rules = limits(p, s.get(Constraints, u.id).rules, Filter())
    lines = []
    total = eta = 0
    restaurants = set()
    for item, d, r in s.execute(
        select(Item, Dish, Restaurant)
        .join(Dish, Item.dish_id == Dish.id)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .where(Item.cart_id == u.id)
        .order_by(Dish.id)
        .with_for_update(read=True)
    ):
        restaurants.add(r.id)
        tags = set(s.scalars(select(Contains.allergen_id).where(Contains.dish_id == d.id)))
        if validate:
            check(opened(r) and r.city == p.city, "Restaurant unavailable")
            check(allowed(d, tags, rules), "Diet or allergy conflict")
        total += d.price * item.qty
        eta = max(eta, d.prep_minutes + travel(r, a))
        lines.append(
            {
                "dish_id": d.id,
                "name": d.name,
                "price": d.price // 100,
                "quantity": item.qty,
                "allergens": sorted(tags) if d.known else None,
            }
        )
    fee = 2000 if lines else 0
    total += fee
    if validate:
        check(len(restaurants) <= 1, "One restaurant per order")
        check(not rules["budget"] or total <= rules["budget"] * 100, "Over budget")
        check(not rules["max_eta"] or eta <= rules["max_eta"], "Delivery too late")
    return {
        "items": lines,
        "total": total // 100,
        "fee": fee // 100,
        "eta": eta,
        "currency": "INR",
        "constraints": rules,
        "version": cart.version,
        "revision": p.revision,
        "address": a.address,
        "restaurant_id": next(iter(restaurants), None),
    }


def change(s, u, x):
    cart = s.get(Cart, u.id)
    constraints = s.get(Constraints, u.id)
    item = s.get(Item, (u.id, x.dish_id))
    if x.operation in ("remove", "set"):
        check(item, "Missing item", 404)
    if x.operation == "remove":
        s.delete(item)
    else:
        check(s.get(Dish, x.dish_id), "Unknown dish", 404)
        if x.operation == "replace":
            check(x.replace_id and x.replace_id != x.dish_id, "Specify another dish")
            old = s.get(Item, (u.id, x.replace_id))
            check(old, "Missing item", 404)
            s.delete(old)
        qty = x.quantity + (item.qty if item and x.operation != "set" else 0)
        check(qty <= 50, "Excessive quantity")
        if item:
            item.qty = qty
        else:
            s.add(Item(cart_id=u.id, dish_id=x.dish_id, qty=qty))
        constraints.rules = limits(s.get(Profile, u.id), constraints.rules, x)
    cart.version += 1
    s.flush()
    result = contents(s, u, x.operation != "remove")
    if not result["items"]:
        constraints.rules = {}
        return contents(s, u)
    return result


def preview(s, u):
    data = contents(s, u)
    check(data["items"], "Empty cart")
    c = Confirmation(
        id=secrets.token_urlsafe(32),
        user_id=u.id,
        preview=data,
        expires=now() + timedelta(minutes=5),
    )
    s.add(c)
    s.flush()
    result = {**data, "confirmation_id": c.id, "expires": c.expires.isoformat()}
    if data["total"] > 2000:
        a = Approval(id=secrets.token_urlsafe(32), confirmation_id=c.id)
        s.add(a)
        result["challenge"] = a.id
    return result


def place(s, u, cid):
    c = s.get(Confirmation, cid, with_for_update=True)
    check(c and c.user_id == u.id and not c.used and now() < c.expires, "Invalid confirmation")
    data = contents(s, u)
    check(c.preview == data, "Stale preview")
    if data["total"] > 2000:
        a = s.scalar(select(Approval).where(Approval.confirmation_id == cid))
        check(a and a.approved, "Additional approval required", 403)
    c.used = True
    order = Order(
        user_id=u.id, confirmation_id=cid, created=now(), total=data["total"] * 100, delivery=data
    )
    s.add(order)
    s.flush()
    for x in data["items"]:
        s.add(
            Line(order_id=order.id, dish_id=x["dish_id"], qty=x["quantity"], price=x["price"] * 100)
        )
    s.add(Event(order_id=order.id, status="PLACED", at=order.created))
    s.execute(delete(Item).where(Item.cart_id == u.id))
    s.get(Cart, u.id).version += 1
    s.get(Constraints, u.id).rules = {}
    return track(s, u, order.id)


STATES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
STEP = max(1, int(os.getenv("ORDER_STEP_SECONDS", "60")))


def track(s, u, oid, cancel=False):
    o = s.scalar(select(Order).where(Order.user_id == u.id, Order.id == oid).with_for_update())
    check(o, "Unknown order", 404)
    events = list(s.scalars(select(Event).where(Event.order_id == oid).order_by(Event.at)))
    state = "CANCELLED" if any(e.status == "CANCELLED" for e in events) else events[-1].status
    if state != "CANCELLED":
        for n in range(
            STATES.index(state) + 1, min(5, 1 + int((now() - o.created).total_seconds() // STEP))
        ):
            state = STATES[n]
            s.add(Event(order_id=oid, status=state, at=o.created + timedelta(seconds=n * STEP)))
    if cancel:
        check(state in STATES[:2], "Cancellation window closed")
        state = "CANCELLED"
        s.add(Event(order_id=oid, status=state, at=now()))
    return {"order_id": oid, "status": state, "total": o.total / 100, "items": o.delivery["items"]}


@router.post("/search")
def search(f: Filter, u=Depends(current), s=Depends(db, scope="function")):
    return catalogue(s, u, f)


@router.get("/menu/{rid}")
def menu(rid: str, u=Depends(current), s=Depends(db, scope="function")):
    return catalogue(s, u, Filter(open_only=False), rid)


@router.post("/cart")
def mutate(x: Change, u=Depends(current), s=Depends(db, scope="function")):
    return change(s, u, x)


@router.get("/cart")
def view(u=Depends(current), s=Depends(db, scope="function")):
    return contents(s, u, False)


@router.post("/preview")
def quote(u=Depends(current), s=Depends(db, scope="function")):
    return preview(s, u)


class Submission(Strict):
    cid: str


@router.post("/orders")
def submit(payload: Submission, u=Depends(current), s=Depends(db, scope="function")):
    return place(s, u, payload.cid)


@router.get("/orders")
def history(u=Depends(current), s=Depends(db, scope="function")):
    return [
        track(s, u, k)
        for k in s.scalars(
            select(Order.id).where(Order.user_id == u.id).order_by(Order.created.desc())
        )
    ]


@router.get("/orders/{oid}")
def status(oid: str, u=Depends(current), s=Depends(db, scope="function")):
    return track(s, u, oid)


@router.post("/orders/{oid}/cancel")
def cancel(oid: str, u=Depends(current), s=Depends(db, scope="function")):
    return track(s, u, oid, True)
