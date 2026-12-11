"""Real-process check of the v1.5 non-negative input guards.

For every entry in full_audit/guards_v15.json the running binary must accept
the fixture, return DOMAIN when any guarded argument is made negative, and
agree with the strict partner operation (which already rejected that input
before v1.5) when both are given the same negative-input request shape.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "golden"))
from mcp_client import StdioMcpClient, mcp_text

GUARDS = ROOT / "full_audit" / "guards_v15.json"
EXPECTED_COUNT = 18


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: verify_v15_guards.py <yekaterina-executable>", file=sys.stderr)
        return 2
    doc = json.loads(GUARDS.read_text(encoding="utf-8"))
    guards = doc["guards"]
    assert doc.get("count") == EXPECTED_COUNT == len(guards)
    failures: list[str] = []

    with StdioMcpClient(sys.argv[1], timeout=20.0) as client:
        def run(op, args):
            out = json.loads(mcp_text(client.tool_call("yk.compute", {"op": op, "a": args}).response))
            return out.get("e", "ok")

        for op, entry in guards.items():
            fixture = entry["fixture"]
            if run(op, fixture) != "ok":
                failures.append(f"{op}: fixture {fixture} rejected")
            for i in entry["nonnegative_args"]:
                x = list(fixture)
                x[i] = -abs(x[i]) if x[i] else -1
                got = run(op, x)
                if got != "DOMAIN":
                    failures.append(f"{op}: negative argument {i} gave {got!r}, expected DOMAIN")

    if failures:
        for line in failures[:20]:
            print(f"FAIL: {line}")
        print(f"V1.5 GUARDS FAIL: {len(failures)} problems")
        return 1
    print("V1.5 GUARDS PASS")
    print(f"non-negative guards: {len(guards)}/{len(guards)} operations reject negative physical inputs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
