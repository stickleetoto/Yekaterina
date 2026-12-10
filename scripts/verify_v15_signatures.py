"""Real-process check of the v1.5 argument-signature overlay.

For every operation in full_audit/signatures_v15.json, the running binary must
report the recorded names through yk.spec, and yk.compute must accept the
recorded fixture, which has exactly one value per name.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "golden"))
from mcp_client import StdioMcpClient, mcp_text

SIGNATURES = ROOT / "full_audit" / "signatures_v15.json"
EXPECTED_COUNT = 320


def decode(sample) -> dict:
    text = mcp_text(sample.response)
    if not text:
        raise AssertionError("empty MCP tool response")
    value = json.loads(text)
    if not isinstance(value, dict):
        raise AssertionError(f"expected JSON object, got {value!r}")
    return value


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: verify_v15_signatures.py <yekaterina-executable>", file=sys.stderr)
        return 2

    doc = json.loads(SIGNATURES.read_text(encoding="utf-8"))
    signatures = doc["signatures"]
    assert doc.get("count") == EXPECTED_COUNT == len(signatures)

    failures: list[str] = []
    with StdioMcpClient(sys.argv[1], timeout=20.0) as client:
        for opcode, entry in signatures.items():
            names = entry["args"]
            spec = decode(client.tool_call("yk.spec", {"op": opcode}))
            if spec.get("op") != opcode or spec.get("a") != names:
                failures.append(f"{opcode}: yk.spec reported {spec.get('a')!r}, expected {names!r}")
                continue
            result = decode(client.tool_call("yk.compute", {"op": opcode, "a": entry["fixture"]}))
            if "e" in result or "r" not in result:
                failures.append(f"{opcode}: fixture rejected: {result!r}")

        unnamed = decode(client.tool_call("yk.spec", {"op": "alg.arithmetic_sum"}))
        if unnamed.get("a") == ["args..."]:
            failures.append("alg.arithmetic_sum still reports args...")

    if failures:
        for line in failures[:20]:
            print(f"FAIL: {line}")
        print(f"V1.5 SIGNATURES FAIL: {len(failures)} of {len(signatures)}")
        return 1

    print("V1.5 SIGNATURES PASS")
    print(f"yk.spec names + fixture execution: {len(signatures)}/{len(signatures)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
