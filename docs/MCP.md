# MCP connection

Run the API on 127.0.0.1 port 8000. Set ENABLE_EVAL=1 only in a controlled evaluation environment. POST /api/eval/token with JSON {"diet":"veg","allergens":["peanuts"],"city":"Chennai","budget":500}. Each response contains a fresh token. This endpoint allows 60 requests per client IP per minute per process. The city supplies a simulated address with 12 minutes of travel. Ordinary users sign in at /api/login.

In MCP Inspector select Streamable HTTP, URL http://127.0.0.1:8000/mcp and add Authorization with value Bearer followed by a space and the token. In Cursor add a remote MCP server with that URL and the same authorization header in private user settings. Keep credentials out of project files. Only the Python SDK integration has been exercised here.

Call search_restaurants then get_menu, add_to_cart and view_cart. Supply budget, max_eta, allergens and diet on cart mutations. preview_order returns a temporary confirmation_id. Display the entire preview and wait for consent. External clients must collect actual consent themselves. For totals over INR 2000 the account holder must also POST challenge and password to /api/approve via a separate authenticated interface. Never send passwords to models. Call place_order with confirmation_id then track_order or cancel_order with order_id. Tool results include ok, code, data and error.
