"""Register v2 theme operations in registry_v15.rs and full_audit/opcodes_v2.json.

    python scripts/register_v2_ops.py CONFIG.json

CONFIG: theme, module (the file that dispatches the theme's operations: the
static audit allows one module per theme entry, so an operation dispatched
elsewhere needs its own theme entry), after (the last lines of the registry
entry to insert behind), optional comment, and ops: [{opcode, aliases, params,
returns, summary, cost ("n" or "h", optional)}]. Updates V2_COUNT and the
registry test totals; run gen_source_integrity_v12.py and the static audit after.
(register_ops.py serves the frozen v1 registry.)
"""
import json, os, re, sys
from pathlib import Path
if len(sys.argv) != 2:
    raise SystemExit(__doc__)
CONFIG = Path(sys.argv[1]).resolve()
os.chdir(Path(__file__).resolve().parent.parent)
cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
R = Path("src/registry_v15.rs"); s = R.read_bytes().decode()
def q(xs): return "&[" + ", ".join(json.dumps(x) for x in xs) + "]"
entries = ""
if cfg.get("comment"): entries += f"    // {cfg['comment']}\n"
for o in cfg["ops"]:
    entries += f"    op({json.dumps(o['opcode'])}, {q(o['aliases'])}, {q(o['params'])}, {json.dumps(o['returns'])},\n        {json.dumps(o['summary'])}),\n"
anchor = cfg["after"]  # text of the last existing entry's summary line
i = s.index(anchor) + len(anchor); i = s.index("\n", i) + 1
s = s[:i] + entries + s[i:]
n = len(cfg["ops"])
m = re.search(r"pub const V2_COUNT: usize = (\d+);", s); old = int(m.group(1))
s = s.replace(m.group(0), f"pub const V2_COUNT: usize = {old + n};")
t = re.findall(r"assert_eq!\(OPERATIONS(?:\.iter\(\)\.count\(\)|\.len\(\)), (\d+)\);", s)
tot = int(t[0])
s = s.replace(f"OPERATIONS.len(), {tot});", f"OPERATIONS.len(), {tot + n});").replace(f"OPERATIONS.iter().count(), {tot});", f"OPERATIONS.iter().count(), {tot + n});")
for code in ("n", "h"):
    ops = [o["opcode"] for o in cfg["ops"] if o.get("cost") == code]
    if ops:
        line = "        " + " | ".join(json.dumps(x) for x in ops) + f' => "{code}",\n'
        k = s.index("        _ if cad_spec(opcode).is_some()")
        s = s[:k] + line + s[k:]
R.write_bytes(s.encode())
J = Path("full_audit/opcodes_v2.json"); d = json.loads(J.read_bytes())
th = d["themes"].setdefault(cfg["theme"], {"module": cfg["module"], "opcodes": []})
for o in cfg["ops"]:
    th["opcodes"].append(o["opcode"]); d["opcodes"].append(o["opcode"])
d["count"] = len(d["opcodes"])
J.write_bytes((json.dumps(d, indent=1, ensure_ascii=False) + "\n").encode())
print(f"V2_COUNT {old}->{old+n}, OPERATIONS {tot}->{tot+n}, opcodes_v2 {d['count']}")
