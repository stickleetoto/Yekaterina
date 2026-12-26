"""Read src/operations.rs, the table of all operations.

Imported by the audits and generators in this folder. A row the pattern does
not understand is an error, not a row less.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import NamedTuple

TABLE = Path(__file__).resolve().parents[1] / "src" / "operations.rs"
ROW = re.compile(
    r'    op\("([^"]+)", &\[([^\]]*)\], &\[((?:"[^"]*"(?:, )?)*)\], "([^"]*)", "(\w+)", "(\w+)", (\w+), "([^"]*)"\)'
    r'((?:\.\w+\((?:[^"()]|"[^"]*")*\))*),')
CALL = re.compile(r'\.(\w+)\(((?:[^"()]|"[^"]*")*)\)')
TEXT = re.compile(r'"([^"]*)"')


class Row(NamedTuple):
    opcode: str
    aliases: list[str]
    args: list[str]
    returns: str
    capability: str
    cost: str
    module: str
    summary: str
    fixed: list[str]
    nonneg: list[int]
    hidden: tuple[str, list[str]] | None
    was: str | None


def rows(path: Path = TABLE) -> list[Row]:
    text = path.read_text(encoding="utf-8")
    body = text[text.index("OPERATIONS: &[OperationSpec] = &["):]
    out = []
    for line in body.splitlines()[1:]:
        if line == "];":
            return out
        if not line.strip() or line.lstrip().startswith("//"):
            continue
        m = ROW.fullmatch(line)
        if m is None:
            raise SystemExit(f"FAIL: {path.name}: row not understood: {line[:120]}")
        opcode, aliases, args, returns, capability, cost, module, summary, calls = m.groups()
        made = {}
        for name, inner in CALL.findall(calls):
            if name in made or name not in ("fixed", "nonneg", "hidden", "was"):
                raise SystemExit(f"FAIL: {path.name}: {opcode}: .{name} unknown or twice")
            made[name] = inner
        hidden = None
        if "hidden" in made:
            canonical, *extra = TEXT.findall(made["hidden"])
            hidden = (canonical, extra)
        out.append(Row(
            opcode, TEXT.findall(aliases), TEXT.findall(args), returns, capability, cost, module, summary,
            re.findall(r"\w+", made.get("fixed", "")), [int(i) for i in re.findall(r"\d+", made.get("nonneg", ""))],
            hidden, TEXT.findall(made["was"])[0] if "was" in made else None))
    raise SystemExit(f"FAIL: {path.name}: the table has no end")


def opcodes() -> list[str]:
    return [row.opcode for row in rows()]
