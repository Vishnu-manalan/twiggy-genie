import os
import subprocess
from pathlib import Path


def test_browser(live, monkeypatch):
    monkeypatch.setenv("MCP_URL", live + "/mcp")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    subprocess.run(
        ["node", "smoke.mjs", live], cwd=Path("frontend"), env=os.environ, check=True, timeout=120
    )
