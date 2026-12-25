"""Tuning requests must not be held-out requests.

    python scripts/check_discovery_sets.py

Compares every tuning set (full_audit/*tuning*.json) with every held-out set
(full_audit/*holdout*.json). A tuning request that uses the same words as a
held-out one (same word set, or 80 % of the words of both in common) fails. Only the
tuning request and the held-out file are printed, never the held-out request.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

AUDIT = Path(__file__).resolve().parent.parent / "full_audit"
STOP = set("a an the of to for from on in at by with and or is are do does what how i my me it this that".split())


def words(text: str) -> frozenset[str]:
    return frozenset(w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP)


def requests(path: Path) -> list[tuple[str, frozenset[str]]]:
    return [(q[0], words(q[0])) for q in json.loads(path.read_text(encoding="utf-8"))["queries"]]


def main() -> int:
    held = {p.name: requests(p) for p in sorted(AUDIT.glob("*holdout*.json"))}
    tuning = {p.name: requests(p) for p in sorted(AUDIT.glob("*tuning*.json"))}
    clashes = 0
    for name, rows in tuning.items():
        for text, ws in rows:
            for other, theirs in held.items():
                if any(ws == t or (ws and len(ws & t) / len(ws | t) >= 0.8) for _, t in theirs):
                    print(f"{name}: {text!r} is too close to a request in {other}")
                    clashes += 1
    print(f"{sum(map(len, tuning.values()))} tuning and {sum(map(len, held.values()))} held-out requests: "
          + ("disjoint" if not clashes else f"{clashes} clash(es)"))
    return 1 if clashes else 0


if __name__ == "__main__":
    sys.exit(main())
