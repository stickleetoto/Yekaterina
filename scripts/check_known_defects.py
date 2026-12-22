"""Rerun the defects a theme reference file records and report which are fixed.

    python scripts/check_known_defects.py EXE THEME

Reads KNOWN_DEFECTS as (op, args, engine result, correct result, ...) from
verify/themes/THEME.py. verify_themes.py leaves those entries out of its checks,
so a pass there says nothing about them. Exits 1 while any is still wrong.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "golden"))


def close(got, want) -> bool:
    if isinstance(want, (list, tuple)):
        return isinstance(got, list) and len(got) == len(want) and all(close(g, w) for g, w in zip(got, want))
    if isinstance(want, bool) or isinstance(got, bool):
        return got is want
    if isinstance(want, (int, float)) and isinstance(got, (int, float)):
        return got == want or abs(got - want) <= 1e-13 * abs(want)
    return got == want


def fixed(got: dict, want) -> bool:
    if isinstance(want, tuple) and len(want) == 2 and want[0] in ("ok", "err"):
        kind, want = want
        return got.get("e") == want if kind == "err" else "r" in got and close(got["r"], want)
    if isinstance(want, str) and want.isupper():
        return got.get("e") == want
    return "r" in got and close(got["r"], want)


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    exe, theme = sys.argv[1:]
    os.environ["YEKATERINA_HOME"] = tempfile.mkdtemp(prefix="yk_defects_")
    from mcp_client import StdioMcpClient, mcp_text

    spec = importlib.util.spec_from_file_location(theme, ROOT / "verify" / "themes" / f"{theme}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    wrong = 0
    with StdioMcpClient(exe, timeout=120.0) as client:
        for op, args, _, want, *_ in module.KNOWN_DEFECTS:
            got = json.loads(mcp_text(client.tool_call("yk.compute", {"op": op, "a": args}).response))
            if not fixed(got, want):
                wrong += 1
                print("STILL WRONG", op, str(args)[:70], "got", str(got)[:60], "want", str(want)[:60])
    print(f"{len(module.KNOWN_DEFECTS) - wrong} of {len(module.KNOWN_DEFECTS)} recorded defects fixed")
    return 1 if wrong else 0


if __name__ == "__main__":
    raise SystemExit(main())
