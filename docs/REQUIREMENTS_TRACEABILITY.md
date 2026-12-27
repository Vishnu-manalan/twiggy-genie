# Competition evidence

| Area | Implementation | Evidence and scope |
|---|---|---|
| M1 identity and data | backend/auth, backend/database, alembic | test_auth, local migration and seed passed |
| M2 commerce | backend/commerce/service.py, backend/api/events.py | test_orders and test_browser passed locally |
| M3 Streamable HTTP and evaluation token | backend/mcp_server/server.py | test_mcp passed locally, remote pending |
| M4 chat | backend/agent/chat.py, frontend/main.tsx | test_chat and test_browser passed, Groq pending |
| M5 constraints, approval, injection | backend/guardrails, backend/commerce | test_guards and test_adversarial passed locally |
| M6 supplied intents | evals/run.py | reports/EVAL_RESULTS.json, deterministic 34/40 |
| B1, B2, B5 memory, Hinglish and meal suggestions | backend/commerce/recommend.py, backend/agent/chat.py | test_bonus passed locally |
| B3 voice | frontend/main.tsx | browser support required, voice unverified |
| B4 and B6 groups and weather | absent | unavailable |
| Release | Dockerfile, render.yaml, scripts/serve.py | see reports/TEST_REPORT.md |
