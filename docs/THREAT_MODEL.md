# Threat model

Any client with a bearer token can invoke tools directly. The commerce layer makes authorization decisions. The agent cannot add arbitrary prices or user IDs. Verify JWT signature and expiry and compare the current revocation version. Logout invalidates every session for that account. User rows serialize cart and order transactions. FastAPI commits database dependencies before delivering a successful response.

Restaurant descriptions are untrusted. Catalogue responses allowlist fields and exclude descriptions. Search and checkout combine profile allergies with extra restrictions. Unknown allergen lists block allergy-constrained additions. Menu data cannot rule out real-world cross-contact.

The confirmation ID is a short-lived capability tied to an account and full preview. Store it only in memory or the private conversation state. Submit via request body. A separate password challenge is required over INR 2000. The public MCP tools never accept passwords. Never grant a model access to the approval route. External MCP clients remain responsible for human confirmation. Ordinary order IDs do not confer authorization.

## Before public exposure

Use HTTPS, database encryption, retention controls and access restrictions for messages, addresses and order snapshots. Put rate and size limits at the edge. Restrict evaluation mode to the competition window. Use a dedicated database for tests. Apply per-account login throttling. The current evaluation limiter is process-local. Provider configuration sends user text to the selected service. Never place credentials in a chat. Concurrent chat turns are not serialized across the whole agent run. The database checkout transaction remains authoritative.
