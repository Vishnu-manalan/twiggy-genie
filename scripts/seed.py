import json

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert

from backend.database.core import Session
from backend.database.models import Allergen, Contains, Dish, Restaurant
from scripts.audit_dataset import DATA
from scripts.download_dataset import main


def upsert(s, model, rows):
    stmt = insert(model)
    updates = {c.name: stmt.excluded[c.name] for c in model.__table__.columns if not c.primary_key}
    s.execute(
        stmt.on_conflict_do_update(index_elements=["id"], set_=updates)
        if updates
        else stmt.on_conflict_do_nothing(),
        rows,
    )


def seed():
    main()

    def read(name):
        return json.loads((DATA / (name + ".json")).read_text(encoding="utf8"))

    dishes = read("dishes")
    links = []
    for dish in dishes:
        a = dish.pop("allergens", None)
        dish["known"] = isinstance(a, list)
        dish["price"] *= 100
        links.extend({"dish_id": dish["id"], "allergen_id": k} for k in a or [])
    with Session.begin() as s:
        upsert(s, Restaurant, read("restaurants"))
        upsert(s, Dish, dishes)
        upsert(s, Allergen, [{"id": a} for a in sorted({x["allergen_id"] for x in links})])
        s.execute(delete(Contains).where(Contains.dish_id.in_([x["id"] for x in dishes])))
        upsert(s, Contains, links)


if __name__ == "__main__":
    seed()
