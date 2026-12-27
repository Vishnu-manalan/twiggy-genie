import pytest
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.database.core import Session, db, engine


@pytest.fixture
def client():
    with engine.connect() as c:
        tx = c.begin()

        def isolated():
            with Session(bind=c, join_transaction_mode="create_savepoint") as s, s.begin():
                yield s

        app.dependency_overrides[db] = isolated
        try:
            with TestClient(app) as client:
                yield client
        finally:
            app.dependency_overrides.clear()
            tx.rollback()


from datetime import UTC, datetime

from backend.commerce import service

from .test_auth import account, bearer


@pytest.fixture
def shop(client, monkeypatch):
    clock = [datetime(2026, 12, 26, 8, tzinfo=UTC)]
    monkeypatch.setattr(service, "now", lambda: clock[0])
    client.headers.update(bearer(client.post("/api/signup", json=account())))
    choices = client.post("/api/search", json={}).json()["restaurants"]
    row = next(r for r in choices if len(r["dishes"]) > 2)
    return client, clock, row


import socket
import threading
import time

import pytest
import uvicorn


@pytest.fixture
def live(monkeypatch):
    monkeypatch.setenv("ENABLE_EVAL", "1")
    monkeypatch.setattr(service, "now", lambda: datetime(2026, 12, 26, 8, tzinfo=UTC))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", ws="none"))
        t = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        t.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            assert server.started
            yield url
        finally:
            server.should_exit = True
            t.join(10)
