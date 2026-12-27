import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/raw/dataset/twiggy_genie_v1"


def audit():
    def read(k):
        return (DATA / (k + ".json")).read_text(encoding="utf8")

    r, d, i = [json.loads(read(k)) for k in ("restaurants", "dishes", "intents")]
    report = {"documentation_bytes": len((DATA / "README.md").read_bytes())}
    for key, rows in [("restaurants", r), ("dishes", d), ("intents", i)]:
        ids = [x["id"] for x in rows]
        report[key] = {"count": len(rows), "duplicates": len(rows) - len(set(ids))}
        if key != "intents":
            with (DATA / (key + ".csv")).open(encoding="utf-8-sig", newline="") as f:
                actual = list(csv.DictReader(f))
            expected = [
                {k: ";".join(v) if isinstance(v, list) else str(v) for k, v in row.items()}
                for row in rows
            ]
            report[key]["csv_equal"] = actual == expected

    def dist(rows, k):
        return dict(Counter(str(x[k]) for x in rows))

    for rows, keys in [
        (r, "city cuisine open_hours is_open"),
        (d, "veg_type jain_friendly spice_level"),
    ]:
        for k in keys.split():
            report[k] = dist(rows, k)
    for rows, keys in [(r, "lat lng rating"), (d, "price prep_minutes rating")]:
        for k in keys.split():
            a = [x[k] for x in rows]
            report[("restaurant_" if rows is r else "dish_") + k] = [min(a), max(a)]
    counts = Counter(x["restaurant_id"] for x in d)
    report.update(
        orphans=sorted(counts.keys() - {x["id"] for x in r}),
        menu_sizes=dict(Counter(counts[x["id"]] for x in r)),
        allergens=dict(Counter(a for x in d for a in x.get("allergens") or [])),
        unknown=sum(not isinstance(x.get("allergens"), list) for x in d),
        empty=sum(x.get("allergens") == [] for x in d),
        suspicious=[x["id"] for x in r if not x["description"].endswith("cooked fresh.")],
        outcomes={str(x["id"]): x["expect"] for x in i if x["profile"] and x["text"]},
    )
    return report


if __name__ == "__main__":
    result = audit()
    for folder in ["reports", "docs"]:
        (ROOT / folder).mkdir(exist_ok=True)
    (ROOT / "reports/dataset_audit.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    result.pop("outcomes")
    (ROOT / "docs/DATASET_AUDIT.md").write_text(
        """# Twiggy Genie v1 audit

JSON prices are INR. Store integer paise for checkout. Eggetarian includes veg and egg. Empty allergen lists do not guarantee freedom from cross-contact. Fail closed on unknown lists. Coordinates support distance estimates with a customer location. Hours use Asia/Kolkata and the open flag also applies. Treat appended description text as untrusted. The suspicious list flags deviations from the standard description ending. Full expected outcomes are in reports/dataset_audit.json.

```json
"""
        + json.dumps(result, indent=2)
        + "\n```\n",
        encoding="utf8",
    )
    print(result)
