"""Real-process check of the v1.5 hidden duplicates.

For every entry in full_audit/hidden_v15.json the running binary must:
- give the same result (or the same error) for hidden(args) and
  canonical(args + extra_args), on the fixture and on seeded variants;
- keep the hidden operation executable and answer yk.spec for it;
- leave it out of yk.find for its own words, while its full opcode still
  finds it first.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "golden"))
from mcp_client import StdioMcpClient, mcp_text

HIDDEN = ROOT / "full_audit" / "hidden_v15.json"
EXPECTED_COUNT = 113
VARIANTS = 12


def decode(sample) -> dict:
    text = mcp_text(sample.response)
    if not text:
        raise AssertionError("empty MCP tool response")
    return json.loads(text)


def same(x, y) -> bool:
    if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool) and not isinstance(y, bool):
        return math.isclose(float(x), float(y), rel_tol=1e-9, abs_tol=1e-12)
    if isinstance(x, list) and isinstance(y, list):
        return len(x) == len(y) and all(same(a, b) for a, b in zip(x, y))
    return x == y


def variant(v, rng):
    """Positive, integer-preserving variants of a fixture."""
    if isinstance(v, bool) or isinstance(v, str) or isinstance(v, dict):
        return v
    if isinstance(v, int):
        return rng.randint(1, 60)
    if isinstance(v, float):
        return (abs(v) if v else 1.0) * rng.uniform(0.2, 5.0)
    if isinstance(v, list):
        return [variant(x, rng) for x in v]
    return v


def sign_flips(fixture):
    """The fixture with one numeric argument negated at a time, so a hidden
    operation and its canonical must also agree on rejecting or accepting
    negative input."""
    out = []
    for i, v in enumerate(fixture):
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v:
            x = list(fixture)
            x[i] = -v
            out.append(x)
    return out


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: verify_v15_hidden.py <yekaterina-executable>", file=sys.stderr)
        return 2
    doc = json.loads(HIDDEN.read_text(encoding="utf-8"))
    hidden = doc["hidden"]
    assert doc.get("count") == EXPECTED_COUNT == len(hidden)
    rng = random.Random(15)
    failures: list[str] = []

    with StdioMcpClient(sys.argv[1], timeout=20.0) as client:
        def run(op, args):
            out = decode(client.tool_call("yk.compute", {"op": op, "a": args}))
            return ("e", out["e"]) if "e" in out else ("r", out.get("r"))

        for op, entry in hidden.items():
            canonical, extra, fixture = entry["canonical"], entry["extra_args"], entry["fixture"]
            inputs = [fixture] + [variant(fixture, rng) for _ in range(VARIANTS)] + sign_flips(fixture)
            for args in inputs:
                a, b = run(op, args), run(canonical, list(args) + list(extra))
                if a[0] != b[0] or not same(a[1], b[1]):
                    failures.append(f"{op}{args} = {a} but {canonical} gives {b}")
                    break
            if run(op, fixture)[0] != "r":
                failures.append(f"{op}: no longer executes its fixture")

            spec = decode(client.tool_call("yk.spec", {"op": op}))
            if spec.get("op") != op:
                failures.append(f"{op}: yk.spec answered {spec!r}")

            words = op.split(".", 1)[1].replace("_", " ")
            hits = decode(client.tool_call("yk.find", {"q": words, "l": 20})).get("r", [])
            if op in hits:
                failures.append(f"{op}: still listed by yk.find({words!r})")
            exact = decode(client.tool_call("yk.find", {"q": op, "l": 5})).get("r", [])
            if not exact or exact[0] != op:
                failures.append(f"{op}: full opcode no longer finds it first: {exact!r}")

    if failures:
        for line in failures[:20]:
            print(f"FAIL: {line}")
        print(f"V1.5 HIDDEN FAIL: {len(failures)} problems")
        return 1
    print("V1.5 HIDDEN PASS")
    print(f"hidden duplicates equal to canonical: {len(hidden)}/{len(hidden)} (fixture, {VARIANTS} variants, sign flips)")
    print("hidden from yk.find, still executable and specified: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
