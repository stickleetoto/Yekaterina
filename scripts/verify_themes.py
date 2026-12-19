"""Run the theme reference files in verify/themes/ against the binary.

Each theme file is a Python module with:

- CASES: list of (op, args, expected, tol). `expected` is computed in the
  file from the definition (Python math, fractions, decimal), never copied
  from the engine. `tol` is absolute for numbers; lists compare elementwise;
  anything else compares exactly. A dict `expected` compares only its keys.
- ERRORS (optional): list of (op, args, code) - the error code the engine
  must return.
- PROPERTIES (optional): list of functions taking `run(op, args)` and
  returning a list of failure messages (empty when the law holds).

usage: verify_themes.py <yekaterina-executable> [theme ...]
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "golden"))
from mcp_client import StdioMcpClient, mcp_text

# Reference values use exact integers and Decimal far beyond 4,300 digits;
# CPython limits int<->str conversion to 4,300 digits by default, and the pure
# Python decimal module (used where the C module is absent) converts through str.
if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)

THEMES = ROOT / "verify" / "themes"


def load(path: Path):
    spec = importlib.util.spec_from_file_location(f"theme_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def same(got, want, tol: float) -> bool:
    if isinstance(want, bool) or isinstance(got, bool):
        return got == want
    if isinstance(want, (int, float)) and isinstance(got, (int, float)):
        if math.isnan(want):
            return isinstance(got, float) and math.isnan(got)
        return abs(got - want) <= tol
    if isinstance(want, list) and isinstance(got, list):
        return len(got) == len(want) and all(same(g, w, tol) for g, w in zip(got, want))
    if isinstance(want, dict) and isinstance(got, dict):
        return all(k in got and same(got[k], v, tol) for k, v in want.items())
    return got == want


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    exe, wanted = sys.argv[1], set(sys.argv[2:])
    paths = [p for p in sorted(THEMES.glob("*.py")) if not wanted or p.stem in wanted]
    failures: list[str] = []
    counts: dict[str, tuple[int, int, int, set]] = {}
    with StdioMcpClient(exe, timeout=60.0) as client:
        def run(op, args):
            out = json.loads(mcp_text(client.tool_call("yk.compute", {"op": op, "a": args}).response))
            return ("ok", out["r"]) if "r" in out else ("err", out.get("e"))

        for path in paths:
            theme = load(path)
            ops: set[str] = set()
            n_cases = n_errors = n_props = 0
            for op, args, expected, tol in getattr(theme, "CASES", []):
                kind, got = run(op, args)
                ops.add(op)
                n_cases += 1
                if kind != "ok" or not same(got, expected, tol):
                    failures.append(f"{path.stem}: {op}{args} -> {kind} {got!r}, expected {expected!r} (tol {tol})")
            for op, args, code in getattr(theme, "ERRORS", []):
                kind, got = run(op, args)
                n_errors += 1
                if kind != "err" or got != code:
                    failures.append(f"{path.stem}: {op}{args} -> {kind} {got!r}, expected error {code}")
            for prop in getattr(theme, "PROPERTIES", []):
                n_props += 1
                for message in prop(run):
                    failures.append(f"{path.stem}: {prop.__name__}: {message}")
            counts[path.stem] = (n_cases, n_errors, n_props, ops)
    for name, (c, e, p, ops) in counts.items():
        print(f"{name}: {c} value cases over {len(ops)} operations, {e} error cases, {p} properties")
    if failures:
        for line in failures[:40]:
            print(f"FAIL: {line}")
        print(f"THEME VERIFICATION FAIL: {len(failures)} problems")
        return 1
    print("THEME VERIFICATION PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
