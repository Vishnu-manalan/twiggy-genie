# Twiggy Genie

```text
Browser → TLS proxy → FastAPI → React bundle, REST, SSE
                         ↓
                  LangGraph → HTTP MCP client ┐
External assistant → /mcp → FastMCP ←─────────┘
                               ↓
REST routes ───────────→ commerce service → PostgreSQL
```

One ASGI process owns the stateless Streamable HTTP transport. The browser uses
relative API paths. Chat and order updates use SSE. Genie sends the authenticated
bearer to the loopback MCP endpoint. The public host is explicitly allowed by
the SDK. Optional Groq parsing supplements deterministic conversation handling.
Catalogue prose is untrusted. The tool set provides no shell or database access.

Argon2 password verification precedes 12-hour signed sessions. Database identity
comes from verified claims. Commerce checks open hours, profile constraints,
allergens and cart totals, including a simulated ₹20 fee. Travel time is estimated.
The server issues a five-minute preview tied to the cart and account. Placement
locks and rechecks state before consuming it. Above ₹2,000 the web client also
requires password approval. External clients must obtain consent separately.

Order progress is calculated from persisted timestamps and ORDER_STEP_SECONDS
(default 60). No resident scheduler is needed. See [schema](docs/DATABASE_DESIGN.md)
and [threat model](docs/THREAT_MODEL.md). A single replica keeps rate limits
process-local. A restart clears those counters and interrupts open streams.
