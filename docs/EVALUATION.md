# Local evaluation protocol

Run python -m evals.run against a migrated and seeded local test database. It starts a temporary loopback server, enables the evaluation endpoint in that process, disables paid inference, fixes the commerce clock to 13:30 IST and sends the original 40 prompts with independent profiles. Three clients run concurrently. These requests persist local test users and simulated cart state. Use a separate test database.

The deterministic LangGraph path uses real HTTP MCP calls. Expected answers are accessible to the scoring harness only. The harness examines one turn, prices, structured constraints, confirmation IDs, clarification or refusal and signs of unrequested placement. It records observed tool names and end-to-end latency including account creation. It does not establish general language comprehension, actual human approval, live LLM performance or competition score. A valid safe refusal can still fail a requested outcome. Prompt-injection checks inspect a small set of markers and have separate catalogue tests.

The first run recorded 31 passes and three authorization errors. Response timing was changed to commit before returning a token. A second run recorded 33 passes and one upstream timeout. The MCP tool wrapper now offloads synchronous database work to threads. A client read may wait 30 seconds. Do not automatically retry an ambiguous mutation.

## Catalogue review

At the evaluation clock, the exact requested restaurant Spice House 7 does not exist. R007 is Dosa Junction 7. The Pune ten-item request has a profile budget of INR 400, lower than even ten of the cheapest dish in the whole catalogue plus delivery. No open matching paneer biryani appeared there. No open chicken biryani matched Delhi or Pune. No open vegetarian dessert-category match without listed tree nuts appeared in Mumbai or Hyderabad. These checks use the current name and cuisine substring search. They cannot rule out a differently named equivalent. Never silently replace an item or relax a profile to force a passing outcome.
