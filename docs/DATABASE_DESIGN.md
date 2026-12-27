# PostgreSQL storage

See alembic/versions/9f941a13064a_foundation.py for the initial DDL. User identity anchors a profile, address, preferences, cart and conversation. The profile revision and cart version invalidate old previews. Catalogue IDs remain unchanged. Dish allergen relationships use composite keys and a separate known flag distinguishes missing information from an empty list.

Cart items reference existing dishes. Per-cart constraints retain additional restrictions. Confirmation snapshots bind the exact payable total and delivery details. Approvals reference a unique confirmation. Orders use unique confirmation references, normalized line snapshots, and append-only status events with a compound order and status key. Money columns hold paise. The v1 catalogue contains whole rupees.

Messages reference conversations. Tool logs store tool name, success and time for successful calls. Run migrations before seeding. Repeat seeding only in a maintenance window. It refreshes menu facts and allergen membership for the supplied IDs and preserves users and orders.
