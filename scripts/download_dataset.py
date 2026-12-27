import hashlib
import stat
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip"
SHA = "c05d33d4d9099778d618b759b38c6c995690047e83b50cb12ba56ad35ce5c68f"
FILES = {
    "README.md",
    "restaurants.csv",
    "restaurants.json",
    "dishes.csv",
    "dishes.json",
    "intents.json",
}


def unpack(path, dest):
    with zipfile.ZipFile(path) as z:
        if (
            len(z.namelist()) != 6
            or set(z.namelist()) != {"twiggy_genie_v1/" + n for n in FILES}
            or any(
                i.file_size > 10000000 or stat.S_ISLNK(i.external_attr >> 16) for i in z.infolist()
            )
        ):
            raise ValueError("Unexpected archive layout")
        if z.testzip():
            raise ValueError("CRC failure")
        for name in z.namelist():
            p = dest / name
            if not p.resolve().is_relative_to(dest.resolve()):
                raise ValueError("unsafe destination")
            p.parent.mkdir(parents=True, exist_ok=True)
            data = z.read(name)
            if p.exists():
                if p.read_bytes() != data:
                    raise ValueError("Local file changed " + name)
            else:
                with p.open("xb") as f:
                    f.write(data)


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    (ROOT / "data/processed").mkdir(exist_ok=True)
    p = RAW / "twiggy_genie_v1.zip"
    if not p.exists():
        with urllib.request.urlopen(URL, timeout=30) as r:
            print("HTTP", r.status)
            if r.status != 200:
                raise ValueError("Download failed")
            data = r.read(10000001)
        if hashlib.sha256(data).hexdigest() != SHA:
            raise ValueError("Archive changed")
        with p.open("xb") as f:
            f.write(data)
    if hashlib.sha256(p.read_bytes()).hexdigest() != SHA:
        raise ValueError("Unexpected hash")
    unpack(p, RAW / "dataset")
    print(SHA)


if __name__ == "__main__":
    main()
