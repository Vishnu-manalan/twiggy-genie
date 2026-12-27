import json
import os
import re
from datetime import UTC, datetime
from typing import Literal, TypedDict

import httpx
from fastapi import APIRouter, Depends
from fastapi.security import HTTPBearer
from langgraph.graph import END, START, StateGraph
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from pydantic import Field
from starlette.concurrency import run_in_threadpool

from backend.auth.routes import Body, Strict, authenticate
from backend.database.core import Session
from backend.database.models import Conversation, Message

router = APIRouter()
bearer = HTTPBearer()


class Turn(Strict):
    text: str = Field(min_length=1, max_length=1000)


class Plan(Strict):
    action: Literal["search", "set", "remove", "swap", "track", "cancel", "preview", "clarify"] = (
        "search"
    )
    query: str = ""
    quantity: int = Field(1, ge=1, le=50)


class State(TypedDict, total=False):
    text: str
    memory: dict
    plan: Plan
    usage: dict
    reply: dict


def normalize(text):
    t = (
        text.lower()
        .replace("moongfali", "peanuts")
        .replace("teekha", "spicy")
        .replace("tikha", "spicy")
    )
    t = re.sub(r"(\d+)\s*(?:ke andar|se kam)", r"under \1", t)
    return re.sub(r"(\w+)\s+nahi\b", r"no \1", t)


def parse(t):
    venue = re.search(r"\bfrom ([a-z ]+ \d+)\b", t)
    if venue:
        return Plan(query=venue[1])

    q = re.search(
        r"\b(\d+|one|two|three|four|do|teen)\b(?!\s*(?:min|rupees))",
        re.sub(r"(under|below|within|budget|less than)\s*[₹]?\s*\d+", "", t),
    )
    count = {"one": 1, "two": 2, "three": 3, "four": 4, "do": 2, "teen": 3}
    n = count.get(q[1], int(q[1]) if q and q[1].isdigit() else 1) if q else 1
    action = next(
        (
            v
            for pattern, v in [
                ("cancel", "cancel"),
                ("track|where is", "track"),
                ("remove|delete", "remove"),
                ("swap|replace|less spicy", "swap"),
                ("make it|quantity", "set"),
                ("preview|checkout", "preview"),
            ]
            if re.search(pattern, t)
        ),
        "search",
    )
    food = re.search(
        r"(?:paneer |chicken |veg )?biryani|prawn curry|egg fried rice|paneer|pizza|dosa|dessert|chinese|burger|pasta|thali|idli|noodles|chicken|dal|samosa|ice cream",
        t,
    )
    if n > 50 or n < 1:
        return Plan(action="clarify")
    if (
        t != "add it"
        and not food
        and action == "search"
        and not re.search(
            "spicy|veg|jain|under|allerg|without|lunch|dinner|breakfast|no |food|snack|khana", t
        )
    ):
        action = "clarify"
    return Plan(action=action, query=food[0] if food else "", quantity=n)


async def interpret(state: State):
    t = normalize(state["text"])
    plan = parse(t)
    key = os.getenv("GROQ_API_KEY")
    model = os.getenv("GROQ_MODEL")
    if key and model and plan.action == "search":
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": "Bearer " + key},
                json={
                    "model": model,
                    "messages": [
                        {
                            "role": "system",
                            "content": "Extract a short food search phrase and quantity only. Never authorize orders.",
                        },
                        {"role": "user", "content": t},
                    ],
                    "tools": [
                        {
                            "type": "function",
                            "function": {
                                "name": "search",
                                "parameters": {
                                    "type": "object",
                                    "properties": {
                                        "query": {"type": "string"},
                                        "quantity": {"type": "integer"},
                                    },
                                    "required": ["query", "quantity"],
                                },
                            },
                        }
                    ],
                    "tool_choice": "required",
                },
            )
            r.raise_for_status()
            data = r.json()
            args = json.loads(
                data["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"]
            )
            return {
                "plan": Plan(action="search", query=args["query"], quantity=args["quantity"]),
                "usage": data["usage"],
            }
    return {"plan": plan}


def constrain(t, m):
    rules = m.setdefault("rules", {})
    for key, pattern in [
        ("budget", r"(?:under|below|within|budget|less than|₹)\s*₹?\s*(\d+)"),
        ("max_eta", r"(\d+)\s*min"),
    ]:
        match = re.search(pattern, t)
        if match:
            n = int(match[1]) - (1 if key == "budget" and ("under" in t or "below" in t) else 0)
            rules[key] = min(n, rules.get(key, n))
    diet = next((d for d in ["jain", "eggetarian", "veg"] if re.search(r"\b" + d, t)), None)
    if diet and rules.get("diet") and diet != rules["diet"]:
        return False
    if diet:
        rules["diet"] = diet
    if re.search(r"no |without |free|allerg|avoid", t):
        tags = re.findall(
            r"peanuts?|groundnuts?|tree nuts?|shellfish|soy|milk|dairy|gluten|eggs?|prawns?", t
        )
        if not tags:
            return False
        rules["allergens"] = Body.normalize(tags + rules.get("allergens", []))
    if "spicy" in t and "less spicy" not in t:
        m["min_spice"] = 4
    return True


async def transact(state: State):
    m = dict(state["memory"])
    t = normalize(state["text"]).strip(" .!")
    p = state["plan"]
    trace = []

    def finish(text, data=None):
        return {
            "memory": m,
            "reply": {"message": text, "data": data, "tools": trace, "usage": state.get("usage")},
        }

    token = state_token.get()
    async with (
        httpx.AsyncClient(
            headers={"Authorization": "Bearer " + token},
            timeout=httpx.Timeout(30, connect=5),
            trust_env=False,
        ) as http,
        streamable_http_client(
            os.getenv("MCP_URL", "http://127.0.0.1:8000/mcp"), http_client=http
        ) as (read, write, _),
        ClientSession(read, write) as client,
    ):
        await client.initialize()

        async def call(name, **args):
            trace.append(name)
            event_sink.get()(name)
            r = await client.call_tool(name, args)
            value = r.structuredContent
            if not value or not value["ok"]:
                return {"error": value["error"] if value else "Cannot complete this request"}
            return value["data"]

        cid = m.pop("pending", None)
        if t in (
            "yes",
            "confirm",
            "yes, place the order",
            "place the order",
            "confirm order",
            "haan",
        ):
            if not cid:
                return finish("Please preview your cart first.")
            order = await call("place_order", confirmation_id=cid)
            if "error" in order:
                return finish(order["error"])
            m.clear()
            m["order"] = order["order_id"]
            return finish("Order placed.", order)
        if p.action in ("track", "cancel"):
            if not m.get("order"):
                return finish("Which order? Select one in your order history.")
            result = await call(p.action + "_order", order_id=m["order"])
            return finish(result.get("error") or result["status"], result)
        if not constrain(t, m) or p.action == "clarify":
            return finish("Which dish or dietary restriction should I use?")
        rules = m["rules"]
        cart = await call("view_cart")
        if "error" in cart:
            return finish(cart["error"])
        items = cart["items"]
        if p.action in ("swap", "remove", "set") and len(items) != 1:
            return finish("Which dish should I change?")
        if p.action == "remove":
            result = await call("add_to_cart", operation="remove", dish_id=items[0]["dish_id"])
            return finish(result.get("error", "Removed."), result)
        if p.action in ("search", "swap"):
            if "less spicy" in t:
                m["min_spice"] = 0
                m["max_spice"] = 2
            result = await call(
                "search_restaurants",
                query="" if p.action == "swap" and "less spicy" in t else p.query,
                min_spice=m.get("min_spice", 0),
                max_spice=m.get("max_spice", 5),
                **rules,
            )
            if "error" in result:
                return finish(result["error"])
            choices = [
                d
                for r in result["restaurants"]
                if not items or r["restaurant_id"] == cart["restaurant_id"]
                for d in r["dishes"]
                if p.action != "swap" or d["dish_id"] != items[0]["dish_id"]
            ]
            if not choices:
                m.pop("suggestion", None)
                return finish(
                    "No compatible match. Your restrictions are unchanged. Would you like to try another dish?"
                )
            choices.sort(key=lambda d: d["price"])
            if (
                not re.search(r"\b(order|add|get me|bring|swap|replace|mangao)\b", t)
                and p.action != "swap"
                and p.quantity == 1
            ):
                m["suggestion"] = choices[0]["dish_id"]
                return finish(
                    "Here are matching dishes. Say “add it” for the first one.", choices[:4]
                )
            d = choices[0]["dish_id"]
            if t == "add it":
                if m.get("suggestion") not in {x["dish_id"] for x in choices}:
                    return finish("Which dish should I add?")
                d = m["suggestion"]
        elif p.action == "set":
            d = items[0]["dish_id"]
        if p.action != "preview":
            result = await call(
                "add_to_cart",
                dish_id=d,
                operation={"set": "set", "swap": "replace"}.get(p.action, "add"),
                quantity=p.quantity,
                replace_id=items[0]["dish_id"] if p.action == "swap" else None,
                **rules,
            )
            if "error" in result:
                return finish(result["error"])
        q = await call("preview_order")
        if "error" in q:
            return finish(q["error"])
        if (
            rules.get("budget")
            and q["total"] > rules["budget"]
            or rules.get("max_eta")
            and q["eta"] > rules["max_eta"]
            or not set(rules.get("allergens", [])).issubset(set(q["constraints"]["allergens"]))
            or rules.get("diet")
            and rules["diet"] not in q["constraints"]["diets"]
        ):
            return finish("Update the cart to apply your latest constraints.")
        m["pending"] = q["confirmation_id"]
        return finish(
            "Review the total and confirm separately."
            if not q.get("challenge")
            else "Extra password approval is required before confirmation.",
            q,
        )


from contextvars import ContextVar

state_token = ContextVar("token")
event_sink = ContextVar("events", default=lambda name: None)
g = StateGraph(State)
g.add_node("interpret", interpret)
g.add_node("transact", transact)
g.add_edge(START, "interpret")
g.add_edge("interpret", "transact")
g.add_edge("transact", END)
graph = g.compile()


def memory(token, turn=None, state=None):
    with Session.begin() as s:
        u = authenticate(s, token)
        c = s.get(Conversation, u.id)
        if c is None:
            c = Conversation(id=u.id, user_id=u.id, state={})
            s.add(c)
            s.flush()
        if state:
            c.state = state["memory"]
            for role, body in [("user", turn.text), ("assistant", state["reply"]["message"])]:
                s.add(
                    Message(conversation_id=u.id, role=role, body=body, created=datetime.now(UTC))
                )
        return c.state


async def run(token, turn, emit=lambda name: None):
    old = await run_in_threadpool(memory, token)
    state_token.set(token)
    event_sink.set(emit)
    result = await graph.ainvoke({"text": turn.text, "memory": old})
    await run_in_threadpool(memory, token, turn, result)
    return result["reply"]


@router.post("/api/chat")
async def chat(turn: Turn, auth=Depends(bearer)):
    return await run(auth.credentials, turn)
