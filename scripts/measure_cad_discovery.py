"""Measure yk.find discovery for the v1.5 CAD operations.

Runs every query in full_audit/cad_discovery_v15.json against the running
binary and reports the top-1 and top-5 hit rates, and every miss. With
--gate it fails below the floors recorded in the query file ("floor_top1",
"floor_top5"); raise the floors when discovery improves, never lower them to
pass. The held-out file must never be used to tune yk.find.

usage: measure_cad_discovery.py <yekaterina-executable> [--gate] [--json OUT] [--queries FILE]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "golden"))
from mcp_client import StdioMcpClient, mcp_text

QUERIES = ROOT / "full_audit" / "cad_discovery_v15.json"


def main() -> int:
    args = sys.argv[1:]
    if not args:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    exe, gate = args[0], "--gate" in args
    out_path = Path(args[args.index("--json") + 1]) if "--json" in args else None
    source = Path(args[args.index("--queries") + 1]) if "--queries" in args else QUERIES
    doc = json.loads(source.read_text(encoding="utf-8"))
    queries = doc["queries"]
    floor1, floor5 = doc.get("floor_top1", 0.0), doc.get("floor_top5", 0.0)
    rows = []
    with StdioMcpClient(exe, timeout=30.0) as client:
        for query, expected in queries:
            text = mcp_text(client.tool_call("yk.find", {"q": query, "l": 5}).response)
            hits = json.loads(text).get("r", []) if text else []
            rank = hits.index(expected) + 1 if expected in hits else None
            rows.append({"query": query, "expected": expected, "rank": rank, "hits": hits})
    n = len(rows)
    top1 = sum(r["rank"] == 1 for r in rows) / n
    top5 = sum(r["rank"] is not None for r in rows) / n
    for r in rows:
        if r["rank"] != 1:
            print(f"{'MISS' if r['rank'] is None else 'RANK ' + str(r['rank'])}: {r['query']!r} -> {r['hits']} "
                  f"(expected {r['expected']})")
    print(f"CAD discovery ({source.name}): {n} queries, top-1 {top1:.1%}, top-5 {top5:.1%}")
    if out_path:
        out_path.write_text(json.dumps({"queries": n, "top1": top1, "top5": top5, "rows": rows}, indent=1),
                            encoding="utf-8")
    if gate and (top1 < floor1 or top5 < floor5):
        print(f"CAD DISCOVERY GATE FAIL: floors top-1 {floor1:.1%}, top-5 {floor5:.1%}")
        return 1
    if gate:
        print("CAD DISCOVERY GATE PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
