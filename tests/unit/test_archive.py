import hashlib
import stat
import zipfile

import pytest

from scripts.download_dataset import FILES, RAW, SHA, unpack


def test_original():
    p = RAW / "twiggy_genie_v1.zip"
    assert hashlib.sha256(p.read_bytes()).hexdigest() == SHA
    with zipfile.ZipFile(p) as z:
        for entry in z.namelist():
            assert (RAW / "dataset" / entry).read_bytes() == z.read(entry)


def test_no_replace(tmp_path):
    p = tmp_path / "twiggy_genie_v1/README.md"
    p.parent.mkdir()
    p.write_text("local edit")
    with pytest.raises(ValueError, match="Local file changed"):
        unpack(RAW / "twiggy_genie_v1.zip", tmp_path)
    assert p.read_text() == "local edit"


def test_symlink(tmp_path):
    p = tmp_path / "bad.zip"
    with zipfile.ZipFile(p, "w") as z:
        for name in FILES:
            info = zipfile.ZipInfo("twiggy_genie_v1/" + name)
            if name == "README.md":
                info.external_attr = stat.S_IFLNK << 16
            z.writestr(info, "target")
    with pytest.raises(ValueError):
        unpack(p, tmp_path / "out")
    assert not (tmp_path / "out").exists()
