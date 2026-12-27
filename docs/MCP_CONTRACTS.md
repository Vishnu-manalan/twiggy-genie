# Tool contract

See [client setup](MCP.md) and backend/mcp_server/server.py for authoritative signatures. Use Streamable HTTP on /mcp. All results expose ok, code, data and error. Protocol schema failures can instead arrive as MCP tool errors.

| Tool | Key inputs | Result |
|---|---|---|
| search_restaurants | Optional query, cuisine, rating, spice bounds, budget, max_eta, diet, allergens, open_only | Compatible restaurants and dishes |
| get_menu | restaurant_id | Matching menu in profile city |
| add_to_cart | dish_id, quantity, operation, replace_id and applicable constraints | Current cart |
| view_cart | None | Current cart and total |
| preview_order | None | Cart, confirmation_id, expiry and optional challenge |
| place_order | confirmation_id | Order ID and status |
| track_order | order_id | User-owned order |
| cancel_order | order_id | Cancelled order if eligible |

An empty search is a valid result. A failed mutation rolls back. Display errors and request a new preview after any changes.
