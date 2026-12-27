from fastapi import FastAPI

from backend.agent.chat import router as chat
from backend.api.events import router as events
from backend.auth.routes import router
from backend.commerce.recommend import router as picks
from backend.commerce.service import router as commerce
from backend.guardrails.approval import router as approvals
from backend.mcp_server.server import Gateway, lifespan
from backend.mcp_server.server import router as evaluation

app = FastAPI(lifespan=lifespan, title="Twiggy Genie")


@app.get("/health")
def health():
    return {"status": "ok"}


app.include_router(router)

app.include_router(commerce)

app.include_router(approvals)

app.include_router(evaluation)
app.include_router(chat)
app.include_router(events)
app.include_router(picks)
from pathlib import Path

from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if (dist / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=dist / "assets"))

    @app.get("/", include_in_schema=False)
    def home():
        return FileResponse(dist / "index.html")

app.mount("/", Gateway())
