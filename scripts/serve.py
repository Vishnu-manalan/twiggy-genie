"""Single-instance web entry point behind Render TLS."""
import os
import subprocess
import sys

import uvicorn
from sqlalchemy.engine import make_url


def main():
    port = int(os.getenv("PORT", "8000"))
    url = make_url(os.environ["DATABASE_URL"])
    if os.getenv("RENDER"):
        if url.query.get("sslmode") not in {"require", "verify-full"}:
            raise ValueError("Database TLS required")
        if not os.getenv("RENDER_EXTERNAL_HOSTNAME"):
            raise ValueError("Missing public hostname")
    os.environ["DATABASE_URL"] = url.set(drivername="postgresql+psycopg").render_as_string(
        hide_password=False
    )
    os.environ["MCP_URL"] = f"http://127.0.0.1:{port}/mcp"
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
    subprocess.run([sys.executable, "-m", "scripts.seed"], check=True)
    uvicorn.run("backend.api.main:app", host="0.0.0.0" if os.getenv("RENDER") else "127.0.0.1",
                port=port, access_log=False)


if __name__ == "__main__":
    main()
