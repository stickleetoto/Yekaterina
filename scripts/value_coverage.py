"""Value-check coverage: which visible operations are checked against a value.

An operation counts as value-checked when a value-checking source names it:

- golden/cases.json (each case has an expected value);
- the verifiers that compare results with independent references:
  verify_v12_operations, verify_statistics, verify_multiplicity,
  verify_v13_transformer_runtime, verify_v14_math_agent_runtime,
  verify_v15_cad_std, verify_v15_cad_mech, verify_v15_cad_3d;
- verify_v15_cad_runtime, which checks every CAD operation by geometric
  properties (all operations in full_audit/opcodes_v15_cad.json);
- src/selftest.rs;
- the theme reference files verify/themes/*.py (CASES with expected values).

Not counted: verifiers that only execute fixtures (signatures, full audit),
check error codes (guards) or compare two operations (hidden duplicates).
Hidden duplicates are not visible and are not counted.

usage: value_coverage.py [--gate] [--write]

--gate fails when the total or any family falls below
full_audit/value_coverage.json; --write records the current counts there
(do it only when coverage rose).
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FLOORS = ROOT / "full_audit" / "value_coverage.json"
VERIFIERS = [
    "scripts/verify_v12_operations.py",
    "scripts/verify_statistics.py",
    "scripts/verify_multiplicity.py",
    "scripts/verify_v13_transformer_runtime.py",
    "scripts/verify_v14_math_agent_runtime.py",
    "scripts/verify_v15_cad_std.py",
    "scripts/verify_v15_cad_mech.py",
    "scripts/verify_v15_cad_3d.py",
    "src/selftest.rs",
]
OPCODE = re.compile(r'"([a-z][a-z0-9]*\.[a-z0-9_]+)"')


def registered() -> list[str]:
    text = lambda rel: (ROOT / rel).read_text(encoding="utf-8")
    v12 = re.findall(r'^\s*op\("([^"]+)"', text("src/registry.rs"), re.M)
    v13 = re.findall(r'^\s*op\("(xfmr\.[^"]+)"', text("src/registry_v13.rs"), re.M)
    v14 = re.findall(r'^\s*op\(\s*\n?\s*"([^"]+)"', text("src/registry_v14.rs"), re.M)
    cad = json.loads(text("full_audit/opcodes_v15_cad.json"))["opcodes"]
    v2 = json.loads(text("full_audit/opcodes_v2.json"))["opcodes"]
    return v12 + v13 + v14 + cad + v2


def visible(ops: list[str]) -> list[str]:
    hidden = json.loads((ROOT / "full_audit" / "hidden_v15.json").read_text(encoding="utf-8"))["hidden"]
    return [op for op in ops if op not in hidden]


def checked(ops: set[str]) -> dict[str, set[str]]:
    sources: dict[str, set[str]] = {}
    cases = json.loads((ROOT / "golden" / "cases.json").read_text(encoding="utf-8"))["cases"]
    sources["golden"] = {c["op"] for c in cases} & ops
    for rel in VERIFIERS:
        sources[Path(rel).stem] = set(OPCODE.findall((ROOT / rel).read_text(encoding="utf-8"))) & ops
    cad = json.loads((ROOT / "full_audit" / "opcodes_v15_cad.json").read_text(encoding="utf-8"))["opcodes"]
    sources["verify_v15_cad_runtime"] = set(cad) & ops
    for path in sorted((ROOT / "verify" / "themes").glob("*.py")):
        sources[f"themes/{path.stem}"] = set(OPCODE.findall(path.read_text(encoding="utf-8"))) & ops
    return sources


def main() -> int:
    args = sys.argv[1:]
    ops = visible(registered())
    opset = set(ops)
    sources = checked(opset)
    covered = set().union(*sources.values())
    total = Counter(op.split(".")[0] for op in ops)
    done = Counter(op.split(".")[0] for op in covered)
    print(f"value-checked visible operations: {len(covered)} of {len(ops)} ({len(covered) / len(ops):.1%})")
    for name, found in sources.items():
        print(f"  {name:<34} {len(found):5d}")
    rows = sorted(total, key=lambda f: (done[f] / total[f], f))
    print("by family (weakest first):")
    print("  " + ", ".join(f"{f} {done[f]}/{total[f]}" for f in rows))
    current = {"total": len(covered), "visible": len(ops), "families": {f: done[f] for f in sorted(total)}}
    if "--write" in args:
        FLOORS.write_text(json.dumps(current, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {FLOORS.relative_to(ROOT)}")
    if "--gate" in args:
        floors = json.loads(FLOORS.read_text(encoding="utf-8"))
        fell = [f"{f} {done.get(f, 0)} < {n}" for f, n in floors["families"].items() if done.get(f, 0) < n]
        if len(covered) < floors["total"] or fell:
            print(f"VALUE COVERAGE GATE FAIL: total {len(covered)} (floor {floors['total']}); fell: {fell}")
            return 1
        print("VALUE COVERAGE GATE PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
