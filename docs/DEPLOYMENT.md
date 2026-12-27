# Free hosting runbook

1. Use a dedicated Neon Free project near the Render region. Keep the direct
   PostgreSQL connection string private, including sslmode=require or verify-full.
   Never copy the developer database. Verify the organization is on Free.
2. In a free Render workspace with available hours, create a Blueprint from
   render.yaml. Supply DATABASE_URL as a secret. Review that the only resource
   is one free Docker web service. Render generates JWT_SECRET and terminates
   TLS. No separate static site, CORS wildcard or paid database is needed.
3. Docker builds the React bundle and checks the dataset hash. scripts.serve
   migrates and upserts catalogue records on startup, then binds PORT. Keep
   ENABLE_EVAL=1 during judging. Leave GROQ_API_KEY and GROQ_MODEL unset unless
   separately authorized. Never include credentials in a URL shared with judges.
4. Set BASE_URL to the verified HTTPS origin. From repository root run
   `python -m scripts.verify_release "$BASE_URL"` during Chennai opening hours.
   This creates isolated accounts and places and cancels one simulated order.
   Open a fresh private browser, sign up, check Discover and Genie, preview,
   confirm and cancel. Inspect both event streams and check narrow-screen layout.
5. Check workspace hours, transfer, build minutes and database compute and
   storage before release and through January 31. Keep the project and service
   active. Free plans do not guarantee uptime. Redeploy the last verified image
   on failure after checking migration compatibility. Do not reset the database.

[Render Free](https://render.com/docs/free) sleeps after 15 minutes idle and
shares 750 hours per workspace per month. Cold starts can delay the first call.
Its free Postgres expires in 30 days. [Neon Free](https://neon.com/pricing)
has no fixed trial deadline, with 100 CU-hours and 1 GB database storage
per project and 5 GB egress. Exhaustion may interrupt access. Idle compute
suspension is distinct from data deletion. No availability guarantee applies.

## Evaluation token

```sh
curl -fsS "$BASE_URL/api/eval/token" -H 'Content-Type: application/json' \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Chennai","budget":500}'
```

Keep the response private. Send Authorization Bearer with the token at /mcp.
The eight tools are search_restaurants, get_menu, add_to_cart, view_cart,
preview_order, place_order, track_order and cancel_order.
