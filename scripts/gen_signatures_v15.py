"""Regenerate the V15_SIGNATURES, V15_HIDDEN and V15_SUMMARIES tables in src/registry_v15.rs.

The source of truth is full_audit/signatures_v15.json: for each of the 320
operations that the frozen v1.2 table declares as `args...`, it records the
argument names, an argument list the real binary accepts (`fixture`), where in
the code the names come from (`evidence`) and anything unusual (`note`).

Run after editing the JSON:

    python scripts/gen_signatures_v15.py

full_audit/guards_v15.json is the source of V15_NONNEGATIVE in src/guards_v15.rs.

full_audit/hidden_v15.json is the source of V15_HIDDEN: operations hidden from
`yk.find` because a canonical operation gives the same result.

full_audit/summaries_v15.json is the source of V15_SUMMARIES: search-friendly
summaries for operations whose frozen summary is only the opcode words.

`scripts/static_audit_v15.py` fails if a Rust table and its JSON disagree.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JSON_PATH = ROOT / "full_audit" / "signatures_v15.json"
RUST_PATH = ROOT / "src" / "registry_v15.rs"
HIDDEN_PATH = ROOT / "full_audit" / "hidden_v15.json"
BEGIN = "// BEGIN GENERATED V15_SIGNATURES"
END = "// END GENERATED V15_SIGNATURES"
HIDDEN_BEGIN = "// BEGIN GENERATED V15_HIDDEN"
HIDDEN_END = "// END GENERATED V15_HIDDEN"
GUARDS_PATH = ROOT / "full_audit" / "guards_v15.json"
SUMMARIES_PATH = ROOT / "full_audit" / "summaries_v15.json"
SUMMARIES_BEGIN = "// BEGIN GENERATED V15_SUMMARIES"
SUMMARIES_END = "// END GENERATED V15_SUMMARIES"
GUARDS_RUST = ROOT / "src" / "guards_v15.rs"
GUARDS_BEGIN = "// BEGIN GENERATED V15_NONNEGATIVE"
GUARDS_END = "// END GENERATED V15_NONNEGATIVE"


def render(signatures: dict[str, dict]) -> str:
    lines = [BEGIN, "pub const V15_SIGNATURES: &[(&str, &[&str])] = &["]
    for opcode, entry in signatures.items():
        names = ", ".join(f'"{name}"' for name in entry["args"])
        lines.append(f'    ("{opcode}", &[{names}]),')
    lines.append("];")
    lines.append(END)
    return "\n".join(lines)


def render_hidden(hidden: dict[str, dict]) -> str:
    lines = [HIDDEN_BEGIN, "pub const V15_HIDDEN: &[(&str, &str, &[&str])] = &["]
    for opcode, entry in hidden.items():
        extra = ", ".join(f'"{arg}"' for arg in entry["extra_args"])
        lines.append(f'    ("{opcode}", "{entry["canonical"]}", &[{extra}]),')
    lines.append("];")
    lines.append(HIDDEN_END)
    return "\n".join(lines)


def render_guards(guards: dict[str, dict]) -> str:
    lines = [GUARDS_BEGIN, "pub const V15_NONNEGATIVE: &[(&str, &[usize])] = &["]
    for opcode, entry in guards.items():
        idx = ", ".join(str(i) for i in entry["nonnegative_args"])
        lines.append(f'    ("{opcode}", &[{idx}]),')
    lines.append("];")
    lines.append(GUARDS_END)
    return "\n".join(lines)


def render_summaries(summaries: dict[str, str]) -> str:
    lines = [SUMMARIES_BEGIN, "pub const V15_SUMMARIES: &[(&str, &str)] = &["]
    for opcode, text in summaries.items():
        lines.append(f'    ("{opcode}", "{text}"),')
    lines.append("];")
    lines.append(SUMMARIES_END)
    return "\n".join(lines)


def replace_block(rust: str, begin: str, end: str, block: str) -> str:
    pattern = re.compile(re.escape(begin) + r".*?" + re.escape(end), re.S)
    if not pattern.search(rust):
        raise SystemExit(f"generated block markers {begin!r} not found in {RUST_PATH}")
    return pattern.sub(lambda _: block, rust, count=1)


def main() -> int:
    doc = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    signatures = doc["signatures"]
    hidden = json.loads(HIDDEN_PATH.read_text(encoding="utf-8"))["hidden"]
    rust = RUST_PATH.read_text(encoding="utf-8")
    rust = replace_block(rust, BEGIN, END, render(signatures))
    rust = replace_block(rust, HIDDEN_BEGIN, HIDDEN_END, render_hidden(hidden))
    summaries = json.loads(SUMMARIES_PATH.read_text(encoding="utf-8"))["summaries"]
    rust = replace_block(rust, SUMMARIES_BEGIN, SUMMARIES_END, render_summaries(summaries))
    RUST_PATH.write_text(rust, encoding="utf-8", newline="\n")
    guards = json.loads(GUARDS_PATH.read_text(encoding="utf-8"))["guards"]
    guard_rust = replace_block(GUARDS_RUST.read_text(encoding="utf-8"), GUARDS_BEGIN, GUARDS_END, render_guards(guards))
    GUARDS_RUST.write_text(guard_rust, encoding="utf-8", newline="\n")
    print(f"wrote {len(guards)} guarded operations to {GUARDS_RUST.relative_to(ROOT)}")
    print(f"wrote {len(signatures)} signatures, {len(hidden)} hidden operations and {len(summaries)} summaries "
          f"to {RUST_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
