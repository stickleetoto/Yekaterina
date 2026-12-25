"""Release archive for Linux and macOS (Windows: tools/MAKE_WINDOWS_RELEASE.ps1).

    python scripts/package_unix.py --exe PATH --platform linux-x64 --stable DIR --out DIR

--stable is the checkout that holds LICENSE.txt, PRIVACY.md, tools/ and the release
notes. Writes Yekaterina_vX.Y.Z_PLATFORM.tar.gz and its .sha256.txt. The archive holds the
same documents as the Windows ZIP; the program is stored with mode 755.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import subprocess
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LICENCE = re.compile(r"^(LICENSE|LICENCE|COPYING|NOTICE|UNLICENSE)", re.I)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exe", required=True, type=Path)
    ap.add_argument("--platform", required=True, choices=["linux-x64", "macos-arm64", "macos-x64"])
    ap.add_argument("--stable", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    version = re.search(r'^version = "([^"]+)"', (ROOT / "Cargo.toml").read_text(encoding="utf-8"), re.M).group(1)
    exe = args.exe.read_bytes()
    files: dict[str, bytes] = {"yekaterina": exe}
    for name in ("LICENSE.txt", "PRIVACY.md", f"releases/v{version}/RELEASE_NOTES.md", "tools/demo.py", "tools/smoke_test.py"):
        files[name.split("/")[-1] if name.startswith("releases") else name] = (args.stable / name).read_bytes()

    meta = json.loads(subprocess.run(["cargo", "metadata", "--locked", "--format-version", "1", "--manifest-path", str(ROOT / "Cargo.toml")],
                                     check=True, capture_output=True).stdout)
    lines = ["# Third-party components", "", f"Generated from the locked dependency graph used to build Yekaterina v{version}.", "",
             "| Component | Version | Declared license | Repository |", "|---|---:|---|---|"]
    for pkg in sorted((p for p in meta["packages"] if p["id"] != meta["resolve"]["root"]), key=lambda p: (p["name"], p["version"])):
        lines.append(f"| {pkg['name']} | {pkg['version']} | {pkg['license'] or 'NOT DECLARED'} | {pkg['repository'] or ''} |")
        for f in sorted(Path(pkg["manifest_path"]).parent.iterdir()):
            if f.is_file() and LICENCE.match(f.name):
                files[f"third_party_licenses/{pkg['name']}-{pkg['version']}/{f.name}"] = f.read_bytes()
    files["THIRD_PARTY_COMPONENTS.md"] = ("\n".join(lines) + "\n").encode()
    files["SHA256SUMS.txt"] = f"{hashlib.sha256(exe).hexdigest()}  yekaterina\n".encode()

    args.out.mkdir(parents=True, exist_ok=True)
    top = f"Yekaterina_v{version}_{args.platform}"
    archive = args.out / f"{top}.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        for name, data in sorted(files.items()):
            info = tarfile.TarInfo(f"{top}/{name}")
            info.size, info.mode = len(data), 0o755 if name == "yekaterina" else 0o644
            tar.addfile(info, io.BytesIO(data))
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (args.out / f"{archive.name}.sha256.txt").write_bytes(f"{digest}  {archive.name}\n".encode())
    print(f"{archive} ({len(files)} files, sha256 {digest})")


if __name__ == "__main__":
    main()
