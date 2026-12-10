"""Regenerate the V15_SIGNATURES table in src/registry_v15.rs.

The source of truth is full_audit/signatures_v15.json: for each of the 320
operations that the frozen v1.2 table declares as `args...`, it records the
argument names, an argument list the real binary accepts (`fixture`), where in
the code the names come from (`evidence`) and anything unusual (`note`).

Run after editing the JSON:

    python scripts/gen_signatures_v15.py

`scripts/static_audit_v15.py` fails if the Rust table and the JSON disagree.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JSON_PATH = ROOT / "full_audit" / "signatures_v15.json"
RUST_PATH = ROOT / "src" / "registry_v15.rs"
BEGIN = "// BEGIN GENERATED V15_SIGNATURES"
END = "// END GENERATED V15_SIGNATURES"


def render(signatures: dict[str, dict]) -> str:
    lines = [BEGIN, "pub const V15_SIGNATURES: &[(&str, &[&str])] = &["]
    for opcode, entry in signatures.items():
        names = ", ".join(f'"{name}"' for name in entry["args"])
        lines.append(f'    ("{opcode}", &[{names}]),')
    lines.append("];")
    lines.append(END)
    return "\n".join(lines)


def main() -> int:
    doc = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    signatures = doc["signatures"]
    rust = RUST_PATH.read_text(encoding="utf-8")
    pattern = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END), re.S)
    if not pattern.search(rust):
        raise SystemExit(f"generated block markers not found in {RUST_PATH}")
    updated = pattern.sub(lambda _: render(signatures), rust, count=1)
    RUST_PATH.write_text(updated, encoding="utf-8", newline="\n")
    print(f"wrote {len(signatures)} signatures to {RUST_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
