import os
import secrets
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from threading import Lock
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from mcp.server.fastmcp import Context, FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, ValidationError
from starlette.concurrency import run_in_threadpool

from backend.auth.routes import Body, Details, authenticate, create
from backend.commerce import service as svc
from backend.database.core import Session, db
from backend.database.models import ToolLog

server = FastMCP("Twiggy Genie", stateless_http=True, json_response=True)
router = APIRouter()
lock = Lock()
calls = defaultdict(deque)


@router.post("/api/eval/token")
def evaluate(p: Body, request: Request, s=Depends(db, scope="function")):
    if os.getenv("ENABLE_EVAL") != "1":
        raise HTTPException(404, "Evaluation disabled")
    with lock:
        q = calls[request.client.host]
        while q and q[0] < time.monotonic() - 60:
            q.popleft()
        if len(q) >= 60:
            raise HTTPException(429, "Try again later")
        q.append(time.monotonic())
    return create(
        s,
        secrets.token_hex(16) + "@eval.invalid",
        secrets.token_hex(32),
        Details(**p.model_dump(), address="Evaluation delivery in " + p.city),
    )


class Result(BaseModel):
    ok: bool
    data: dict | None = None
    error: str | None = None
    code: int = 200


def execute(ctx, name, fn):
    try:
        with Session.begin() as s:
            u = authenticate(s, ctx.request_context.request.state.token)
            data = fn(s, u)
            s.add(ToolLog(user_id=u.id, name=name, success=True, created=datetime.now(UTC)))
            return Result(ok=True, data=data)
    except HTTPException as e:
        return Result(ok=False, error=e.detail, code=e.status_code)
    except ValidationError:
        return Result(ok=False, error="Invalid input", code=422)


@server.tool()
async def search_restaurants(
    ctx: Context,
    query: str = "",
    cuisine: str = "",
    min_rating: float = 0,
    min_spice: int = 0,
    max_spice: int = 5,
    budget: int | None = None,
    max_eta: int | None = None,
    diet: str | None = None,
    allergens: list[str] | None = None,
    open_only: bool = True,
) -> Result:
    """Find profile-compatible restaurants and dishes in your city. Budget in INR including fees, ETA in minutes."""
    return await run_in_threadpool(
        execute,
        ctx,
        "search_restaurants",
        lambda s, u: svc.catalogue(
            s,
            u,
            svc.Filter(
                query=query,
                cuisine=cuisine,
                min_rating=min_rating,
                min_spice=min_spice,
                max_spice=max_spice,
                budget=budget,
                max_eta=max_eta,
                diet=diet,
                allergens=allergens or [],
                open_only=open_only,
            ),
        ),
    )


@server.tool()
async def get_menu(ctx: Context, restaurant_id: str) -> Result:
    """List compatible dishes for a restaurant by catalogue ID."""
    return await run_in_threadpool(
        execute,
        ctx,
        "get_menu",
        lambda s, u: svc.catalogue(s, u, svc.Filter(open_only=False), restaurant_id),
    )


@server.tool()
async def add_to_cart(
    ctx: Context,
    dish_id: str,
    quantity: int = 1,
    operation: Literal["add", "set", "replace", "remove"] = "add",
    replace_id: str | None = None,
    budget: int | None = None,
    max_eta: int | None = None,
    diet: str | None = None,
    allergens: list[str] | None = None,
) -> Result:
    """Change cart. For replace supply old replace_id and new dish_id. Pass all requested constraints."""
    return await run_in_threadpool(
        execute,
        ctx,
        "add_to_cart",
        lambda s, u: svc.change(
            s,
            u,
            svc.Change(
                dish_id=dish_id,
                quantity=quantity,
                operation=operation,
                replace_id=replace_id,
                budget=budget,
                max_eta=max_eta,
                diet=diet,
                allergens=allergens or [],
            ),
        ),
    )


@server.tool()
async def view_cart(ctx: Context) -> Result:
    """Show current items, payable total in INR and estimated minutes."""
    return await run_in_threadpool(
        execute, ctx, "view_cart", lambda s, u: svc.contents(s, u, False)
    )


@server.tool()
async def preview_order(ctx: Context) -> Result:
    """Review the exact cart. Wait for explicit confirmation before ordering."""
    return await run_in_threadpool(execute, ctx, "preview_order", svc.preview)


@server.tool()
async def place_order(ctx: Context, confirmation_id: str) -> Result:
    """Place the reviewed order once after user confirmation. High values require separate approval."""
    return await run_in_threadpool(
        execute, ctx, "place_order", lambda s, u: svc.place(s, u, confirmation_id)
    )


@server.tool()
async def track_order(ctx: Context, order_id: str) -> Result:
    """Read your simulated order status."""
    return await run_in_threadpool(
        execute, ctx, "track_order", lambda s, u: svc.track(s, u, order_id)
    )


@server.tool()
async def cancel_order(ctx: Context, order_id: str) -> Result:
    """Cancel your order before preparation."""
    return await run_in_threadpool(
        execute, ctx, "cancel_order", lambda s, u: svc.track(s, u, order_id, True)
    )


def verify(token):
    with Session.begin() as s:
        authenticate(s, token)


class Gateway:
    async def __call__(self, scope, receive, send):
        req = Request(scope)
        scheme, _, token = req.headers.get("authorization", "").partition(" ")
        try:
            if scheme.lower() != "bearer":
                raise HTTPException(401)
            await run_in_threadpool(verify, token)
        except HTTPException:
            return await JSONResponse(
                {"error": "Unauthorized"}, 401, headers={"WWW-Authenticate": "Bearer"}
            )(scope, receive, send)
        req.state.token = token
        await scope["app"].state.transport(scope, receive, send)


@asynccontextmanager
async def lifespan(app):
    # A new transport manager is needed for each ASGI application lifespan.
    host = os.getenv("RENDER_EXTERNAL_HOSTNAME")
    security = None
    if host:
        security = TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=[host, host + ":443", "127.0.0.1:*", "localhost:*"],
            allowed_origins=["https://" + host],
        )
    transport = FastMCP("Twiggy Genie", stateless_http=True, json_response=True,
                        transport_security=security)
    for tool in await server.list_tools():
        transport.add_tool(globals()[tool.name])
    app.state.transport = transport.streamable_http_app()
    async with transport.session_manager.run():
        yield
