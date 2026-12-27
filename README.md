# Twiggy Genie

Find meals across six Indian cities by diet, allergens, spice, budget and delivery time.<br>
Chat in English or Hinglish, edit your cart and review the full price before confirming.<br>
Follow simulated orders in the web app or use the same commerce tools through MCP.

## Competition release

React and FastAPI share one origin in the release image. See [architecture](ARCHITECTURE.md),
[deployment and checks](docs/DEPLOYMENT.md), [MCP setup](docs/MCP.md) and
[evaluation method](docs/EVALUATION.md). The [recorded run](reports/EVAL_RESULTS.json)
passed 34 of 40 deterministic first-turn cases with no detected violations.
Live Groq inference is unverified. Browser voice features depend on speech API support.
Recommendations include time of day and eligible past orders. Group orders and weather
are outside this build. No real payments, courier dispatch or allergy guarantees.

The [official dataset](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip)
contains 120 restaurants and 3,000 dishes. Redistribution rights are unconfirmed.
The downloader verifies a pinned SHA-256 before extraction. See [audit](docs/DATASET_AUDIT.md).

## Local setup

Use Node 22, Python 3.12, Docker Compose and PostgreSQL 16. Copy .env.example to .env
only on first setup. Generate independent random hex strings with
`python -c "import secrets; print(secrets.token_hex(32))"` for POSTGRES_PASSWORD
and JWT_SECRET. Use the same database password in DATABASE_URL. Complete the database
steps below before starting Uvicorn. For one origin, run npm ci and npm run build
from frontend before launching the API, then open http://127.0.0.1:8000/.

Use Python 3.12 on Windows. In PowerShell from the repository root run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/download_dataset.py
.\.venv\Scripts\python.exe scripts/audit_dataset.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn backend.api.main:app
```

GET /health reports process liveness. For local database development use a private .env following .env.example, an independent random JWT_SECRET of at least 32 bytes and a DATABASE_URL of the form postgresql+psycopg://twiggy:YOUR_PASSWORD@127.0.0.1:55432/twiggy. Run docker compose up -d --wait db. Never publish .env or raw data.

Run python -m scripts.audit_dataset to reproduce the catalogue audit.

Before testing, activate the virtual environment, configure .env, start db, then run python -m alembic upgrade head and python -m scripts.seed. Repeated seeding synchronizes catalogue fields. Use /docs for authenticated REST routes. Budget inputs use whole rupees, catalogue storage uses paise. Logout revokes all current sessions for the authenticated account.

From frontend run npm ci, npm run build and npm run dev. Vite proxies /api to port 8000. For the browser test install Microsoft Edge. Run pytest from the root after building. The live tests create isolated local accounts. Do not point the test suite at a production database.
