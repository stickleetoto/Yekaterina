"""Real-process verification of the v1.5 CAD geometry operations.

Each result from the running binary is checked by a geometric property that
does not reuse the engine's formula: an intersection point must lie on both
inputs, a tangent radius must be perpendicular to the tangent line, a mirror
must preserve distances, and so on. Discovery and the compact spec are checked
too.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "golden"))
from mcp_client import StdioMcpClient, mcp_text

MANIFEST = ROOT / "full_audit" / "opcodes_v15_cad.json"
FIXTURES = ROOT / "full_audit" / "fixtures_v15_cad.json"
TOL = 1e-9


def decode(sample) -> dict:
    text = mcp_text(sample.response)
    if not text:
        raise AssertionError("empty MCP tool response")
    value = json.loads(text)
    if not isinstance(value, dict):
        raise AssertionError(f"expected JSON object, got {value!r}")
    return value


def close(a: float, b: float, what: str, tol: float = TOL) -> None:
    if not math.isclose(a, b, rel_tol=tol, abs_tol=tol):
        raise AssertionError(f"{what}: {a!r} != {b!r}")


def dist(p, q) -> float:
    return math.hypot(p[0] - q[0], p[1] - q[1])


def cross(o, a, b) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def on_line(p, a, b, what: str) -> None:
    close(cross(a, b, p) / dist(a, b), 0.0, f"{what}: off line")


def on_segment(p, a, b, what: str) -> None:
    on_line(p, a, b, what)
    close(dist(a, p) + dist(p, b), dist(a, b), f"{what}: outside segment")


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: verify_v15_cad_runtime.py <yekaterina-executable>", file=sys.stderr)
        return 2

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    fixtures = json.loads(FIXTURES.read_text(encoding="utf-8"))["fixtures"]
    ops = manifest["opcodes"]
    assert manifest.get("count") == 17 == len(ops) and list(fixtures) == ops

    with StdioMcpClient(sys.argv[1], timeout=20.0) as client:
        def compute(op, args):
            out = decode(client.tool_call("yk.compute", {"op": op, "a": args}))
            if "e" in out or "r" not in out:
                raise AssertionError(f"{op}{args!r} failed: {out!r}")
            return out["r"]

        def error(op, args):
            return decode(client.tool_call("yk.compute", {"op": op, "a": args})).get("e")

        # Every operation: compact spec with named arguments, fixture executes.
        for op in ops:
            spec = decode(client.tool_call("yk.spec", {"op": op}))
            if spec.get("op") != op or spec.get("s") != "b" or spec.get("c") != "d" or not spec.get("a"):
                raise AssertionError(f"bad v1.5 spec for {op}: {spec!r}")
            if len(spec["a"]) != len(fixtures[op]):
                raise AssertionError(f"{op}: spec names {spec['a']} vs fixture arity {len(fixtures[op])}")
            compute(op, fixtures[op])

        # Intersections lie on both inputs.
        a1, a2, b1, b2 = [0, 0], [4, 2], [0, 3], [3, 0]
        p = compute("geo.line_intersection", [a1, a2, b1, b2])
        on_line(p, a1, a2, "line_intersection a"); on_line(p, b1, b2, "line_intersection b")
        if error("geo.line_intersection", [[0, 0], [1, 1], [0, 1], [1, 2]]) != "DOMAIN":
            raise AssertionError("parallel lines must be DOMAIN")

        segs = [([0, 0], [4, 4], [0, 4], [4, 0], 1), ([0, 0], [1, 0], [0, 1], [1, 1], 0),
                ([0, 0], [6, 0], [2, 0], [9, 0], 2), ([0, 0], [2, 2], [2, 2], [5, 0], 1)]
        for s1, s2, t1, t2, n in segs:
            pts = compute("geo.segment_intersection", [s1, s2, t1, t2])
            if len(pts) != n:
                raise AssertionError(f"segment_intersection {s1,s2,t1,t2}: {pts!r}, expected {n} points")
            for q in pts:
                on_segment(q, s1, s2, "segment_intersection a"); on_segment(q, t1, t2, "segment_intersection b")

        for c, r, l1, l2, n in [([0, 0], 5, [-10, 1], [10, 1], 2), ([0, 0], 5, [-10, 5], [10, 5], 1),
                                ([2, -1], 3, [-4, 9], [8, -7], 2), ([0, 0], 1, [-3, 2], [3, 2], 0)]:
            pts = compute("geo.line_circle_intersection", [l1, l2, c, r])
            if len(pts) != n:
                raise AssertionError(f"line_circle_intersection: {pts!r}, expected {n}")
            for q in pts:
                close(dist(q, c), r, "line_circle on circle"); on_line(q, l1, l2, "line_circle on line")

        for c1, r1, c2, r2, n in [([0, 0], 5, [6, 0], 5, 2), ([1, 2], 3, [4, 6], 4, 2),
                                  ([0, 0], 2, [4, 0], 2, 1), ([0, 0], 1, [0, 0.2], 3, 0)]:
            pts = compute("geo.circle_circle_intersection", [c1, r1, c2, r2])
            if len(pts) != n:
                raise AssertionError(f"circle_circle_intersection: {pts!r}, expected {n}")
            for q in pts:
                close(dist(q, c1), r1, "circle_circle on c1"); close(dist(q, c2), r2, "circle_circle on c2")

        # Construction.
        for pts3 in ([[0, 0], [4, 0], [0, 3]], [[1, 7], [-2, 3], [5, -1]]):
            cx, cy, r = compute("geo.circle_from_3_points", pts3)
            for q in pts3:
                close(dist(q, [cx, cy]), r, "circle_from_3_points equidistant")
        if error("geo.circle_from_3_points", [[0, 0], [1, 1], [3, 3]]) != "DOMAIN":
            raise AssertionError("collinear points must be DOMAIN")

        p, c, r = [10, 0], [0, 0], 5
        tangents = compute("geo.tangent_points", [p, c, r])
        if len(tangents) != 2:
            raise AssertionError(f"tangent_points: {tangents!r}")
        for t in tangents:
            close(dist(t, c), r, "tangent on circle")
            close((t[0] - c[0]) * (p[0] - t[0]) + (t[1] - c[1]) * (p[1] - t[1]), 0.0, "radius perpendicular to tangent")

        corner, ta, tb, r = [0, 0], [100, 0], [30, 40], 5
        fa, fb, fc = compute("geo.fillet", [corner, ta, tb, r])
        on_line(fa, corner, ta, "fillet tangent a"); on_line(fb, corner, tb, "fillet tangent b")
        close(dist(fc, fa), r, "fillet radius a"); close(dist(fc, fb), r, "fillet radius b")
        close(abs(cross(corner, ta, fc)) / dist(corner, ta), r, "fillet center offset a")
        close(abs(cross(corner, tb, fc)) / dist(corner, tb), r, "fillet center offset b")

        q = compute("geo.closest_point_on_segment", [[3, 4], [0, 0], [10, 0]])
        close(q[0], 3.0, "closest x"); close(q[1], 0.0, "closest y")
        q = compute("geo.closest_point_on_segment", [[-5, 2], [0, 0], [10, 0]])
        close(q[0], 0.0, "closest clamps to start")

        # DXF bulge: both endpoints on the arc, start angle points at start,
        # start + sweep points at end, sweep = 4 * atan(bulge).
        for start, end, bulge in ([[10, 0], [0, 10], math.tan(math.pi / 8)], [[0, 0], [4, 0], -0.5], [[2, 3], [7, -1], 2.0]):
            cx, cy, r, a0, sweep, length = compute("geo.bulge_to_arc", [start, end, bulge])
            close(dist(start, [cx, cy]), r, "bulge start on arc"); close(dist(end, [cx, cy]), r, "bulge end on arc")
            close(sweep, 4 * math.atan(bulge), "bulge sweep")
            close(cx + r * math.cos(a0), start[0], "bulge start angle x"); close(cy + r * math.sin(a0), start[1], "bulge start angle y")
            close(cx + r * math.cos(a0 + sweep), end[0], "bulge end angle x"); close(cy + r * math.sin(a0 + sweep), end[1], "bulge end angle y")
            close(length, r * abs(sweep), "bulge arc length")

        # Transforms preserve the right invariants.
        pts = [[10, 0], [10, 5], [-3, 2]]
        rot = compute("geo.rotate_points", [pts, 0.7, [1, 1]])
        mir = compute("geo.mirror_points", [pts, [0, 0], [1, 2]])
        for i in range(len(pts)):
            for j in range(len(pts)):
                close(dist(rot[i], rot[j]), dist(pts[i], pts[j]), "rotation preserves distance")
                close(dist(mir[i], mir[j]), dist(pts[i], pts[j]), "mirror preserves distance")
            close(dist(rot[i], [1, 1]), dist(pts[i], [1, 1]), "rotation about origin")
            m = [(pts[i][0] + mir[i][0]) / 2, (pts[i][1] + mir[i][1]) / 2]
            on_line(m, [0, 0], [1, 2], "mirror midpoint on axis")
        scaled = compute("geo.scale_points", [pts, 2.5, [5, 5]])
        for p, s in zip(pts, scaled):
            close(dist(s, [5, 5]), 2.5 * dist(p, [5, 5]), "scale distance from origin")
        moved = compute("geo.translate_points", [pts, [-3, 7]])
        for p, s in zip(pts, moved):
            close(s[0], p[0] - 3, "translate x"); close(s[1], p[1] + 7, "translate y")

        # Patterns.
        holes = compute("geo.bolt_circle", [[50, 50], 40, 6, 0.3])
        if len(holes) != 6:
            raise AssertionError(f"bolt_circle count: {holes!r}")
        for k, h in enumerate(holes):
            close(dist(h, [50, 50]), 40, "bolt hole radius")
            close(dist(h, holes[(k + 1) % 6]), 2 * 40 * math.sin(math.pi / 6), "bolt hole pitch")
        close(math.atan2(holes[0][1] - 50, holes[0][0] - 50), 0.3, "bolt start angle")

        grid = compute("geo.grid_points", [[10, 10], 3, 2, [25, 15]])
        expected = [[10 + 25 * i, 10 + 15 * j] for j in range(2) for i in range(3)]
        for g, e in zip(grid, expected):
            close(g[0], e[0], "grid x"); close(g[1], e[1], "grid y")
        if len(grid) != 6:
            raise AssertionError(f"grid count: {grid!r}")

        cloud = [[0, 0], [10, 0], [5, 2], [10, 8], [0, 8], [5, 4], [5, 0], [2, 7]]
        hull = compute("geo.convex_hull", [cloud])
        if sorted(map(tuple, hull)) != sorted([(0, 0), (10, 0), (10, 8), (0, 8)]):
            raise AssertionError(f"convex_hull: {hull!r}")
        for k in range(len(hull)):
            for p in cloud:
                if cross(hull[k], hull[(k + 1) % len(hull)], p) < -TOL:
                    raise AssertionError(f"convex_hull: {p} outside edge {k}")

        for a, v, b in ([[10, 0], [0, 0], [5, 5]], [[3, 1], [1, 1], [-2, 1]], [[2, 9], [4, 4], [8, 5]]):
            angle = compute("geo.vertex_angle", [a, v, b])
            la, lb, lc = dist(a, v), dist(b, v), dist(a, b)
            close(angle, math.acos((la * la + lb * lb - lc * lc) / (2 * la * lb)), "vertex angle law of cosines")

        # Natural-language discovery reaches the CAD operations.
        for query, expected in {
            "line intersection": "geo.line_intersection",
            "circle through three points": "geo.circle_from_3_points",
            "dxf bulge to arc": "geo.bulge_to_arc",
            "bolt circle hole positions": "geo.bolt_circle",
            "fillet radius corner": "geo.fillet",
            "convex hull": "geo.convex_hull",
            "rectangular pattern": "geo.grid_points",
        }.items():
            hits = decode(client.tool_call("yk.find", {"q": query, "l": 5})).get("r", [])
            if not hits or hits[0] != expected:
                raise AssertionError(f"yk.find({query!r}) -> {hits!r}, expected {expected!r} first")

    print("V1.5 CAD RUNTIME PASS")
    print("CAD operations: 17/17 spec + fixture")
    print("geometric property checks: PASS")
    print("natural-language yk.find CAD intents: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
