import httpx

from .test_auth import account, bearer


def test_genie(live, monkeypatch):
    monkeypatch.setenv("MCP_URL", live + "/mcp")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with httpx.Client(base_url=live, timeout=30, trust_env=False) as c:
        c.headers.update(bearer(c.post("/api/signup", json=account())))

        def say(t):
            r = c.post("/api/chat", json={"text": t})
            assert r.status_code == 200, r.text
            return r.json()

        assert not say("something nice")["tools"]
        assert say("find something spicy under 1000 no peanuts")["data"]
        first = say("add it")
        assert first["tools"][-1] == "preview_order" and "place_order" not in first["tools"]
        second = say("make it two")
        assert second["data"]["items"][0]["quantity"] == 2
        assert second["data"]["constraints"]["allergens"] == ["peanut"]
        assert c.get("/api/orders").json() == []
        assert say("yes")["data"]["status"] == "PLACED"
        assert say("track")["data"]["status"] == "PLACED"
        assert say("cancel")["data"]["status"] == "CANCELLED"
        assert "place_order" not in say("yes")["tools"]
