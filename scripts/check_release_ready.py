"""Fail while a release placeholder is left in a tracked text file.

    python scripts/check_release_ready.py

A release branch may carry placeholders for figures that are measured last
(RELEASE_DATE, QUIET_RESULT, TODO(quiet-window run), ...). CI runs this on
`main` and on pull requests into `main`, so none can be published. A temporary
handoff file (docs/HANDOFF_V*.md) counts too: it is deleted at release.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLACEHOLDER = re.compile(r"RELEASE_DATE|QUIET_[A-Z]+|TODO\(quiet-window run\)")
TEXT = (".md", ".txt", ".toml", ".json", ".yml")
SELF = {"scripts/check_release_ready.py"}


def main() -> int:
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    found = []
    for name in files:
        if re.fullmatch(r"docs/HANDOFF_V[0-9_]+\.md", name):
            found.append(f"{name}: temporary handoff file, delete it at release")
            continue
        if not name.endswith(TEXT) or name in SELF:
            continue
        text = (ROOT / name).read_text(encoding="utf-8", errors="replace")
        for number, line in enumerate(text.splitlines(), 1):
            for m in PLACEHOLDER.finditer(line):
                found.append(f"{name}:{number}: {m.group(0)}")
    for f in found:
        print(f)
    print(f"RELEASE READY: no placeholder left" if not found else f"NOT READY: {len(found)} placeholder(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
