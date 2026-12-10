"""Behavioural duplicate scan for Yekaterina operations.

Operations whose working fixtures have the same JSON shape are run on a shared
set of inputs. Two operations are reported as duplicates when every shared
input gives the same result (or the same error code), at least three inputs
succeed, and the results are not one constant.

Usage (learned_fixtures.json comes from a full_audit/run_full_audit.py --out run):

    python scripts/duplicate_scan_v15.py <repo> <exe> <classes_out.json> <learned_fixtures.json>

See docs/V15_DUPLICATE_AUDIT.md.
"""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(sys.argv[1])
EXE = sys.argv[2]
OUT = Path(sys.argv[3])
sys.path.insert(0, str(REPO / "golden"))
from mcp_client import StdioMcpClient, mcp_text  # noqa: E402

LEARNED = Path(sys.argv[4])

fixtures = dict(json.loads(LEARNED.read_text(encoding="utf-8")))
for name in ["fixtures_v13_transformer.json", "fixtures_v14_math_agent.json", "fixtures_v15_cad.json"]:
    fixtures.update(json.loads((REPO / "full_audit" / name).read_text(encoding="utf-8"))["fixtures"])
fixtures.pop("expr.eval", None)
CONTROL = ("udo.",)
fixtures = {op: a for op, a in fixtures.items() if not op.startswith(CONTROL)}


def shape(v):
    if isinstance(v, bool):
        return "b"
    if isinstance(v, (int, float)):
        return "n"
    if isinstance(v, str):
        return "s"
    if isinstance(v, list):
        return "[" + ",".join(shape(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{" + ",".join(sorted(v)) + "}"
    return "?"


def perturb(v, k):
    """Integer-preserving variants so integer-only operations still run."""
    if isinstance(v, bool) or isinstance(v, str):
        return v
    if isinstance(v, int):
        return v + k if k > 0 else v
    if isinstance(v, float):
        return v * (1.0 + 0.137 * k)
    if isinstance(v, list):
        return [perturb(x, k) for x in v]
    if isinstance(v, dict):
        return {key: perturb(x, k) for key, x in v.items()}
    return v


groups = defaultdict(list)
for op, a in fixtures.items():
    groups[shape(a)].append(op)

MAX_INPUTS = 10


def same(x, y):
    if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool) and not isinstance(y, bool):
        return math.isclose(float(x), float(y), rel_tol=1e-9, abs_tol=1e-12)
    if isinstance(x, list) and isinstance(y, list):
        return len(x) == len(y) and all(same(a, b) for a, b in zip(x, y))
    if isinstance(x, dict) and isinstance(y, dict):
        return x.keys() == y.keys() and all(same(x[k], y[k]) for k in x)
    return x == y


results = {}
with StdioMcpClient(EXE, timeout=30.0) as client:
    for key, ops in groups.items():
        if len(ops) < 2:
            continue
        inputs = []
        seen = set()
        for op in ops:
            for k in (0, 1, 2):
                cand = perturb(fixtures[op], k)
                tag = json.dumps(cand, sort_keys=True)
                if tag not in seen:
                    seen.add(tag)
                    inputs.append(cand)
        inputs = inputs[: max(MAX_INPUTS, 3)]
        for op in ops:
            row = []
            for a in inputs:
                text = mcp_text(client.tool_call("yk.compute", {"op": op, "a": a}).response)
                try:
                    out = json.loads(text)
                except Exception:
                    out = {"e": "PARSE"}
                row.append(("e", out["e"]) if "e" in out else ("r", out.get("r")))
            results[op] = (key, row)

classes = []
done = set()
by_group = defaultdict(list)
for op, (key, row) in results.items():
    by_group[key].append(op)
for key, ops in by_group.items():
    for i, a in enumerate(ops):
        if a in done:
            continue
        ra = results[a][1]
        ok = [v for t, v in ra if t == "r"]
        if len(ok) < 3:
            continue
        if all(same(v, ok[0]) for v in ok):
            continue
        cls = [a]
        for b in ops[i + 1:]:
            if b in done:
                continue
            rb = results[b][1]
            if all(ta == tb and (same(va, vb) if ta == "r" else va == vb) for (ta, va), (tb, vb) in zip(ra, rb)):
                cls.append(b)
        if len(cls) > 1:
            done.update(cls)
            classes.append({"ops": cls, "shape": key, "successes": len(ok), "sample": ra[0]})

OUT.write_text(json.dumps(classes, ensure_ascii=False, indent=1), encoding="utf-8")
print("scanned", len(results), "ops in", sum(1 for k, v in by_group.items()), "shape groups")
print("duplicate classes", len(classes), "ops involved", sum(len(c["ops"]) for c in classes))
for c in classes:
    print(" = ".join(c["ops"]))
