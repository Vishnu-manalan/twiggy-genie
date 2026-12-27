"""Run against an authorized competition sandbox. Creates two evaluation accounts."""
import runpy
import sys
from urllib.parse import urlsplit

import httpx


def main():
    origin = sys.argv[1].rstrip("/")
    url = urlsplit(origin)
    if url.scheme != "https" and url.hostname != "127.0.0.1":
        raise ValueError("Remote checks require HTTPS")
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    with httpx.Client(base_url=origin, timeout=120) as client:
        assert client.get("/health").json()["status"] == "ok"
        assert "Twiggy Genie" in client.get("/").text
    runpy.run_path("tests/integration/test_mcp.py")["test_protocol"](origin)
    print("Health, UI shell, evaluation accounts, MCP discovery and all eight calls passed")


if __name__ == "__main__":
    main()
