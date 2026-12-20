"""Measure yk.find discovery against a query file.

Runs every query in a query file (default full_audit/cad_discovery_v15.json)
against the running binary and reports the top-1 and top-5 hit rates, and
every miss. Query rows are `[query, expected]` or `[query, expected, style]`;
`expected` is an opcode or a list of acceptable opcodes, and rates are also
reported per style ("sentence", "keyword"). With --gate it fails below the
floors recorded in the query file ("floor_top1", "floor_top5"); raise the
floors when discovery improves, never lower them to pass. Held-out files must
never be used to tune yk.find.

Query files: cad_discovery_v15(_holdout).json for the CAD layer,
discovery_v15_general(_holdout).json for a stratified sample of the rest.

usage: measure_cad_discovery.py <yekaterina-executable> [--gate] [--quiet] [--json OUT] [--queries FILE]
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "golden"))
from mcp_client import StdioMcpClient, mcp_text

QUERIES = ROOT / "full_audit" / "cad_discovery_v15.json"


def rates(rows):
    n = len(rows)
    return (sum(r["rank"] == 1 for r in rows) / n, sum(r["rank"] is not None for r in rows) / n) if n else (0.0, 0.0)


def main() -> int:
    args = sys.argv[1:]
    if not args:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    exe, gate, quiet = args[0], "--gate" in args, "--quiet" in args
    out_path = Path(args[args.index("--json") + 1]) if "--json" in args else None
    source = Path(args[args.index("--queries") + 1]) if "--queries" in args else QUERIES
    doc = json.loads(source.read_text(encoding="utf-8"))
    floor1, floor5 = doc.get("floor_top1", 0.0), doc.get("floor_top5", 0.0)
    rows = []
    with StdioMcpClient(exe, timeout=30.0) as client:
        for row in doc["queries"]:
            query, expected = row[0], row[1]
            style = row[2] if len(row) > 2 else "sentence"
            accept = expected if isinstance(expected, list) else [expected]
            text = mcp_text(client.tool_call("yk.find", {"q": query, "l": 5}).response)
            hits = json.loads(text).get("r", []) if text else []
            ranks = [hits.index(op) + 1 for op in accept if op in hits]
            rows.append({"query": query, "expected": expected, "style": style,
                         "rank": min(ranks) if ranks else None, "hits": hits})
    top1, top5 = rates(rows)
    if not quiet:
        for r in rows:
            if r["rank"] != 1:
                print(f"{'MISS' if r['rank'] is None else 'RANK ' + str(r['rank'])}: {r['query']!r} -> {r['hits']} "
                      f"(expected {r['expected']})")
    by_style = defaultdict(list)
    for r in rows:
        by_style[r["style"]].append(r)
    if len(by_style) > 1:
        for style, group in sorted(by_style.items()):
            s1, s5 = rates(group)
            print(f"  {style}: {len(group)} queries, top-1 {s1:.1%}, top-5 {s5:.1%}")
    print(f"Discovery ({source.name}): {len(rows)} queries, top-1 {top1:.1%}, top-5 {top5:.1%}")
    if out_path:
        out_path.write_text(json.dumps({"queries": len(rows), "top1": top1, "top5": top5, "rows": rows}, indent=1),
                            encoding="utf-8")
    if gate and (top1 < floor1 or top5 < floor5):
        print(f"DISCOVERY GATE FAIL: floors top-1 {floor1:.1%}, top-5 {floor5:.1%}")
        return 1
    if gate:
        print("DISCOVERY GATE PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
