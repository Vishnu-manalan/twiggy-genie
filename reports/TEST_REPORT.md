# Release verification · 27 December 2026

Fresh isolated PostgreSQL 16 database, Python virtual environment, local Edge
and the production React bundle. Alembic upgrade head, official seed and
npm run build completed. The MCP host allowlist was enabled for the suite.

```
python -m pytest -q
67 passed in 209.51s (0:03:29)
```

The SDK test obtained two fresh evaluation tokens and called all eight tools
over loopback HTTP. Browser coverage includes signup, menu, streamed Genie,
checkout, cancellation and 380px width. The live fixture controls the clock.
This does not verify a public URL, service lifetime or paid inference.

See [first run](INITIAL_EVAL.json) and [latest evaluation](EVAL_RESULTS.json).

The Linux image built successfully with the verified official download.
The isolated PostgreSQL instance initially lacked TLS and the application
refused to connect. After TLS activation, the 512 MiB web container migrated
the database and seeded 3,000 dishes. The real-clock release probe passed
health, UI shell, evaluation accounts, MCP discovery and all eight calls.
A fresh headless Edge session signed up, loaded menus and received HTTP 200
text/event-stream with search_restaurants. This was local Docker verification.
Public hosting and public browser checks remain pending.
