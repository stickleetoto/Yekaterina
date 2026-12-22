"""Download published Windows releases and check their SHA-256 (baselines for A/B runs).

    python scripts/fetch_release.py 2.5.0 2.14.0

Writes dist/releases/yk_vVERSION.exe (dist/ is not tracked).
"""
from __future__ import annotations

import hashlib
import io
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://github.com/stickleetoto/Yekaterina/releases/download"


def get(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def main() -> int:
    versions = sys.argv[1:]
    if not versions or not all(re.fullmatch(r"\d+\.\d+\.\d+", v) for v in versions):
        raise SystemExit(__doc__)
    out = ROOT / "dist" / "releases"
    out.mkdir(parents=True, exist_ok=True)
    for v in versions:
        name = f"Yekaterina_v{v}_windows-x64.zip"
        data = get(f"{BASE}/v{v}/{name}")
        want = get(f"{BASE}/v{v}/{name}.sha256.txt").decode("utf-8-sig").split()[0].lower()
        got = hashlib.sha256(data).hexdigest()
        if got != want:
            raise SystemExit(f"v{v}: SHA-256 mismatch: published {want}, downloaded {got}")
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            member = [n for n in z.namelist() if n.rsplit("/", 1)[-1] == "yekaterina.exe"]
            if len(member) != 1:
                raise SystemExit(f"v{v}: expected one yekaterina.exe in the archive, found {member}")
            target = out / f"yk_v{v}.exe"
            target.write_bytes(z.read(member[0]))
        print(f"v{v}: SHA-256 {got[:16]}... ok -> {target.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
