"""Add operations to src/operations.rs and full_audit/opcodes_v2.json.

    python scripts/register_v2_ops.py CONFIG.json

CONFIG: theme, module (the file that answers the theme's operations, such as
"src/date_v2.rs": the static audit allows one module per theme entry, so an
operation answered elsewhere needs its own theme entry), and ops: [{opcode,
aliases, params, returns, summary, cost (optional: "1", "n", "h", "n3")}].

The rows go to the end of the table, so a name that an earlier operation has
keeps its meaning; a taken name is refused. Run gen_source_integrity_v12.py and
static_audit_v15.py after, and raise the count in the test of registry.rs.
"""
import json
import re
import sys
from pathlib import Path

from operation_table import ROW, TABLE, rows

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "full_audit" / "opcodes_v2.json"


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    module = Path(cfg["module"]).stem
    taken = {name.lower() for row in rows() for name in (row.opcode, *row.aliases)}
    listed = lambda items: "&[" + ", ".join(f'"{item}"' for item in items) + "]"
    lines = []
    for o in cfg["ops"]:
        names = [o["opcode"], *o["aliases"]]
        clash = [name for name in names if name.lower() in taken]
        if clash:
            raise SystemExit(f"FAIL: {o['opcode']}: already an operation: {clash}")
        taken |= {name.lower() for name in names}
        line = (f'    op("{o["opcode"]}", {listed(o["aliases"])}, {listed(o["params"])}, "{o["returns"]}", "d", '
                f'"{o.get("cost", "1")}", {module}, "{o["summary"]}"),')
        if ROW.fullmatch(line) is None:
            raise SystemExit(f"FAIL: not a row the audits can read: {line}")
        lines.append(line)

    text = TABLE.read_text(encoding="utf-8")
    use = f"    {module}::execute as {module},\n"
    if use not in text:
        block = re.search(r"use crate::\{\n(.*?)\};\n", text, re.S)
        text = text[:block.start(1)] + "".join(sorted([*block.group(1).splitlines(True), use])) + text[block.end(1):]
    if not text.endswith("\n];\n"):
        raise SystemExit("FAIL: the table does not end the file")
    text = text[:-len("];\n")] + "\n".join(lines) + "\n];\n"

    doc = json.loads(MANIFEST.read_text(encoding="utf-8"))
    theme = doc["themes"].setdefault(cfg["theme"], {"module": cfg["module"], "opcodes": []})
    for o in cfg["ops"]:
        theme["opcodes"].append(o["opcode"])
        doc["opcodes"].append(o["opcode"])
    doc["count"] = len(doc["opcodes"])
    TABLE.write_bytes(text.encode())
    MANIFEST.write_bytes((json.dumps(doc, indent=1, ensure_ascii=False) + "\n").encode())
    print(f"{len(lines)} operations added: {len(rows())} in the table, {doc['count']} in opcodes_v2.json")


if __name__ == "__main__":
    main()
