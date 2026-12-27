import asyncio
import json

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from backend.agent.chat import Turn, bearer, run
from backend.auth.routes import authenticate, current
from backend.commerce.service import track
from backend.database.core import Session, db
from backend.database.models import Message
from backend.mcp_server.server import verify

router = APIRouter()


def frame(**d):
    return "data: " + json.dumps(d) + "\n\n"


@router.get("/api/messages")
def messages(u=Depends(current), s=Depends(db, scope="function")):
    rows = s.scalars(
        select(Message)
        .where(Message.conversation_id == u.id)
        .order_by(Message.created.desc())
        .limit(40)
    )
    return [{"who": m.role, "message": m.body} for m in rows][::-1]


@router.post("/api/chat/stream")
async def stream(turn: Turn, auth=Depends(bearer)):
    await run_in_threadpool(verify, auth.credentials)

    async def events():
        q = asyncio.Queue()

        async def work():
            try:
                result = await run(
                    auth.credentials,
                    turn,
                    lambda tool: q.put_nowait(frame(tool=tool, status="running")),
                )
                await q.put(frame(result=result))
            except (ExceptionGroup, TimeoutError, ValueError, RuntimeError):
                await q.put(frame(error="Genie could not finish. Check your cart before retrying."))
            finally:
                await q.put(None)

        task = asyncio.create_task(work())
        try:
            while (event := await q.get()) is not None:
                yield event
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@router.get("/api/orders/{oid}/stream")
async def watch(oid: str, auth=Depends(bearer)):
    def read():
        with Session.begin() as s:
            return track(s, authenticate(s, auth.credentials), oid)

    first = await run_in_threadpool(read)

    async def events():
        data = first
        while True:
            yield frame(order=data)
            if data["status"] in ("CANCELLED", "DELIVERED"):
                return
            await asyncio.sleep(4)
            data = await run_in_threadpool(read)

    return StreamingResponse(
        events(), media_type="text/event-stream", headers={"Cache-Control": "no-store"}
    )
