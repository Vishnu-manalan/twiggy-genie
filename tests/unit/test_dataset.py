import zipfile

import pytest

from scripts.audit_dataset import audit
from scripts.download_dataset import unpack


def test_data():
    a = audit()
    for k, n in [("restaurants", 120), ("dishes", 3000), ("intents", 40)]:
        assert a[k]["count"] == n and not a[k]["duplicates"]
    assert a["restaurants"]["csv_equal"] and a["dishes"]["csv_equal"]
    assert len(a["city"]) == 6 and not a["orphans"] and a["menu_sizes"] == {25: 120}
    assert len(a["outcomes"]) == 40 and a["suspicious"]


def test_traversal(tmp_path):
    p = tmp_path / "bad.zip"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("../escape", "bad")
    with pytest.raises(ValueError):
        unpack(p, tmp_path / "out")
    assert not (tmp_path / "escape").exists()


def test_health():
    from fastapi.testclient import TestClient

    from backend.api.main import app

    assert TestClient(app).get("/health").json() == {"status": "ok"}
