import asyncio

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def protocol(url, token):
    async with (
        httpx.AsyncClient(headers={"Authorization": "Bearer " + token}, trust_env=False) as client,
        streamable_http_client(url + "/mcp", http_client=client) as (read, write, _),
        ClientSession(read, write) as m,
    ):
        await m.initialize()
        tools = (await m.list_tools()).tools
        assert {x.name for x in tools} == {
            "search_restaurants",
            "get_menu",
            "add_to_cart",
            "view_cart",
            "preview_order",
            "place_order",
            "track_order",
            "cancel_order",
        }
        assert all(t.outputSchema for t in tools)

        async def call(name, **args):
            result = await m.call_tool(name, args)
            assert not result.isError, result.content
            assert result.structuredContent["ok"], result.structuredContent
            return result.structuredContent["data"]

        rows = (await call("search_restaurants"))["restaurants"]
        assert rows, "No eligible open restaurant at verification time"
        r = rows[0]
        d = (await call("get_menu", restaurant_id=r["restaurant_id"]))["restaurants"][0]["dishes"][
            0
        ]
        await call("add_to_cart", dish_id=d["dish_id"])
        assert (await call("view_cart"))["items"]
        q = await call("preview_order")
        oid = (await call("place_order", confirmation_id=q["confirmation_id"]))["order_id"]
        assert (await call("track_order", order_id=oid))["status"] == "PLACED"
        assert (await call("cancel_order", order_id=oid))["status"] == "CANCELLED"


def test_protocol(live):
    with httpx.Client(base_url=live, trust_env=False) as c:
        assert c.post("/mcp").status_code == 401
        p = {"diet": "veg", "allergens": ["peanuts"], "city": "Chennai", "budget": 500}
        a, b = [c.post("/api/eval/token", json=p).json() for _ in range(2)]
        assert set(a) == {"token"} and a != b
        asyncio.run(protocol(live, a["token"]))
        assert c.get("/api/orders", headers={"Authorization": "Bearer " + b["token"]}).json() == []
