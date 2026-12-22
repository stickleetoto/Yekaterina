"""Bump the package version and the status documents for a theme release.

    python scripts/release_bump.py CONFIG.json

Edits Cargo.toml, Cargo.lock, static_audit_v15.py, CURRENT_STATE.md, README.md,
docs/ROADMAP.md and CHANGELOG.md, writes releases/vNEW/RELEASE_NOTES.md and
regenerates SOURCE_INTEGRITY_V12.txt. Every replaced text must occur exactly
once: on an assertion error some files are already written, so restore them
with git before running again.

CONFIG keys: old, new, date (YYYY-MM-DD), theme, doc (theme document), next
(next theme), ops_old, ops_new ("1,613"), v2_old, v2_new (127), cover
("1,490 / 1,500"), cover_pct ("99.3"), cover_note, readme (the README paragraph,
starting "**Yekaterina vNEW** "), changelog and notes (full markdown), and
optionally roadmap_extra ([[old text, new text], ...]).
"""
import json, os, re, sys
from pathlib import Path
if len(sys.argv) != 2:
    raise SystemExit(__doc__)
CONFIG = Path(sys.argv[1]).resolve()
os.chdir(Path(__file__).resolve().parent.parent)
c = json.loads(CONFIG.read_text(encoding="utf-8"))
old, new = c["old"], c["new"]
day = c["date"]
def edit(path, pairs):
    q = Path(path); b = q.read_bytes(); crlf = b"\r\n" in b
    t = b.decode("utf-8").replace("\r\n", "\n")
    for o, n in pairs:
        assert t.count(o) == 1, (path, o[:80], t.count(o)); t = t.replace(o, n)
    if crlf: t = t.replace("\n", "\r\n")
    q.write_bytes(t.encode("utf-8"))
edit("Cargo.toml", [(f'version = "{old}"', f'version = "{new}"')])
p = Path("Cargo.lock"); s = p.read_text(encoding="utf-8")
s2, n = re.subn(r'(\[\[package\]\]\nname = "yekaterina"\nversion = )"' + re.escape(old) + '"', r'\g<1>"' + new + '"', s); assert n == 1; p.write_bytes(s2.encode())
p = Path("scripts/static_audit_v15.py"); s = p.read_text(encoding="utf-8"); assert s.count(old) == 6, s.count(old); p.write_bytes(s.replace(old, new).encode())
ops_o, ops_n = c["ops_old"], c["ops_new"]
v2_o, v2_n = c["v2_old"], c["v2_new"]
cur = Path("CURRENT_STATE.md").read_text(encoding="utf-8")
m = re.search(r"^\*\*v" + re.escape(old) + r" released\*\*.*$", cur, re.M); assert m
ps = re.search(r"^\| Published stable \| \*\*v" + re.escape(old) + r"\*\* \(([0-9-]+)\); previous v[0-9.]+ \([0-9-]+\) \|$", cur, re.M); assert ps
edit("CURRENT_STATE.md", [
 (m.group(0), f"**v{new} released** (theme: {c['theme']}, `{c['doc']}`). Development line `dev/v2`; next theme {c['next']} (`docs/ROADMAP.md`)."),
 (ps.group(0), f"| Published stable | **v{new}** ({day}); previous v{old} ({ps.group(1)}) |"),
 (f"| Package metadata | `{old}` |", f"| Package metadata | `{new}` |"),
 (f"| Operations | **{ops_o}** (1,429 + 57 CAD + {v2_o} v2) |", f"| Operations | **{ops_n}** (1,429 + 57 CAD + {v2_n} v2) |"),
])
rd = Path("README.md").read_text(encoding="utf-8")
m = re.search(r"^\*\*Yekaterina v" + re.escape(old) + r"\*\*.*$", rd, re.M); assert m
cov = re.search(r"^\| Value-checked operations \|.*$", rd, re.M); assert cov
edit("README.md", [
 (m.group(0), c["readme"]),
 (f"| Metric | v{old} |", f"| Metric | v{new} |"),
 (f"| Operations | **{ops_o}** (1,429 + 57 CAD + {v2_o} v2) |", f"| Operations | **{ops_n}** (1,429 + 57 CAD + {v2_n} v2) |"),
 (cov.group(0), f"| Value-checked operations | **{c['cover']}** (gated per family; {c['cover_note']}) |"),
 (f"| Package version | **{old}** |", f"| Package version | **{new}** |"),
 ("See [v" + old + " release notes]", f"See [v{new} release notes](releases/v{new}/RELEASE_NOTES.md), [v{old} release notes]"),
])
rm = Path("docs/ROADMAP.md").read_text(encoding="utf-8")
row = re.search(r"^\| v" + re.escape(old) + r" \| [0-9-]+ \|.*$", rm, re.M); assert row
orow = re.search(r"^\| Operations \| registered \| [0-9,]+ \(.*\) \|$", rm, re.M); assert orow
minor = ".".join(new.split(".")[:2])
cv = re.search(r"\| [0-9,]+ of [0-9,]+( = [0-9.]+ %)? after v[0-9.]+ \(v2\.0: 726 of 1,373\) \|", rm); assert cv
edit("docs/ROADMAP.md", [
 (row.group(0), row.group(0) + f"\n| v{new} | {day} | {c['theme']} |"),
 (orow.group(0), f"| Operations | registered | {ops_n} (1,429 + 57 CAD + {v2_n} v2) |"),
 (cv.group(0), f"| {c['cover'].replace(' / ', ' of ')} = {c['cover_pct']} % after v{minor} (v2.0: 726 of 1,373) |"),
] + [tuple(x) for x in c.get("roadmap_extra", [])])
p = Path("CHANGELOG.md"); s = p.read_bytes().decode(); nl = "\r\n" if "\r\n" in s else "\n"
p.write_bytes((c["changelog"].replace("\n", nl) + nl + s).encode())
Path(f"releases/v{new}").mkdir(exist_ok=True)
Path(f"releases/v{new}/RELEASE_NOTES.md").write_bytes(c["notes"].encode("utf-8"))
print("bumped", old, "->", new)
import subprocess
subprocess.run([sys.executable, "scripts/gen_source_integrity_v12.py"], check=True)
