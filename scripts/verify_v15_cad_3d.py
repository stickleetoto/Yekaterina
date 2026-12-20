"""Real-process verification of the v1.5 3D CAD basics (CAD week 4).

Every check uses a property or an independent construction, not the engine's
formula:

- planes: the three points lie on the plane, the normal is unit and follows
  the right-hand rule; projections lie on the plane along the normal; a
  line-plane point lies on both; a plane-plane line lies on both planes, is
  perpendicular to both normals, and its point is the one nearest the origin;
- 3D segment distance: equal to a brute-force minimum over a 401 x 401 grid of
  segment parameters refined by golden-section search, and never above it;
- rotation: equal to rotation by a unit quaternion;
- meshes: boxes, translated and rotated boxes (inertia transforms as R I R^T),
  a regular-polygon prism against its exact polygon formulas, and a tetrahedron.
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


def decode(sample):
    text = mcp_text(sample.response)
    if not text:
        raise AssertionError("empty MCP tool response")
    return json.loads(text)


def sub(a, b): return [a[i] - b[i] for i in range(3)]
def add(a, b): return [a[i] + b[i] for i in range(3)]
def mul(a, s): return [x * s for x in a]
def dot(a, b): return sum(a[i] * b[i] for i in range(3))
def cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
def norm(a): return math.sqrt(dot(a, a))


def rand_point(rng, span=10.0):
    return [rng.uniform(-span, span) for _ in range(3)]


def quat_rotate(p, origin, axis, angle):
    k = mul(axis, 1 / norm(axis))
    w, s = math.cos(angle / 2), math.sin(angle / 2)
    q = (w, k[0] * s, k[1] * s, k[2] * s)

    def qmul(a, b):
        return (a[0] * b[0] - a[1] * b[1] - a[2] * b[2] - a[3] * b[3],
                a[0] * b[1] + a[1] * b[0] + a[2] * b[3] - a[3] * b[2],
                a[0] * b[2] - a[1] * b[3] + a[2] * b[0] + a[3] * b[1],
                a[0] * b[3] + a[1] * b[2] - a[2] * b[1] + a[3] * b[0])

    v = sub(p, origin)
    r = qmul(qmul(q, (0.0, *v)), (q[0], -q[1], -q[2], -q[3]))
    return add(origin, list(r[1:]))


def seg_brute(a1, a2, b1, b2):
    """Minimum distance by grid search then golden-section refinement."""
    pa = lambda s: add(a1, mul(sub(a2, a1), s))
    pb = lambda t: add(b1, mul(sub(b2, b1), t))
    best = (float("inf"), 0.0, 0.0)
    n = 400
    for i in range(n + 1):
        s = i / n
        p = pa(s)
        for j in range(n + 1):
            t = j / n
            d = norm(sub(p, pb(t)))
            if d < best[0]:
                best = (d, s, t)
    # Alternate exact 1D minimisations (each is a projection onto a segment).
    _, s, t = best
    for _ in range(200):
        u = sub(b2, b1)
        uu = dot(u, u)
        t = min(1.0, max(0.0, dot(sub(pa(s), b1), u) / uu)) if uu else 0.0
        v = sub(a2, a1)
        vv = dot(v, v)
        s = min(1.0, max(0.0, dot(sub(pb(t), a1), v) / vv)) if vv else 0.0
    return min(best[0], norm(sub(pa(s), pb(t))))


def box_mesh(a, b, c):
    v = [[0, 0, 0], [a, 0, 0], [a, b, 0], [0, b, 0], [0, 0, c], [a, 0, c], [a, b, c], [0, b, c]]
    f = [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4],
         [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]]
    return v, f


def prism_mesh(n, r, h):
    """Regular n-gon prism, axis z, base at z = 0."""
    v = [[r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z] for z in (0.0, h) for i in range(n)]
    v += [[0.0, 0.0, 0.0], [0.0, 0.0, h]]
    bc, tc = 2 * n, 2 * n + 1
    f = []
    for i in range(n):
        j = (i + 1) % n
        f += [[bc, j, i], [tc, n + i, n + j], [i, j, n + j], [i, n + j, n + i]]
    return v, f


def rot_matrix(axis, angle):
    k = mul(axis, 1 / norm(axis))
    c, s = math.cos(angle), math.sin(angle)
    x, y, z = k
    return [[c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s],
            [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
            [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)]]


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: verify_v15_cad_3d.py <yekaterina-executable>", file=sys.stderr)
        return 2
    rng = random.Random(20261211)
    failures: list[str] = []
    counts = {"planes": 0, "segments": 0, "rotations": 0, "meshes": 0}

    with StdioMcpClient(sys.argv[1], timeout=60.0) as client:
        def run(op, args):
            out = decode(client.tool_call("yk.compute", {"op": op, "a": args}))
            return out["r"] if "r" in out else ("e", out.get("e"))

        def near(a, b, tol):
            return abs(a - b) <= tol * max(1.0, abs(b))

        # 1. Planes.
        for _ in range(200):
            p1, p2, p3 = rand_point(rng), rand_point(rng), rand_point(rng)
            pl = run("geo.plane_from_3_points", [p1, p2, p3])
            n, d = pl[:3], pl[3]
            if not near(norm(n), 1.0, 1e-12) or dot(n, cross(sub(p2, p1), sub(p3, p1))) <= 0:
                failures.append(f"plane normal {pl}")
            for p in (p1, p2, p3):
                if abs(dot(n, p) - d) > 1e-9:
                    failures.append(f"point {p} off plane {pl}")
            # A non-unit copy of the same plane must give the same answers.
            k = rng.uniform(0.1, 7.0)
            scaled = [x * k for x in pl]
            q = rand_point(rng, 20)
            dist = run("geo.point_plane_distance", [q, scaled])
            if abs(dist - (dot(n, q) - d)) > 1e-9:
                failures.append(f"distance {q} {pl}: {dist}")
            proj = run("geo.project_point_plane", [q, scaled])
            if abs(dot(n, proj) - d) > 1e-9 or norm(cross(sub(q, proj), n)) > 1e-9:
                failures.append(f"projection {q} {pl}: {proj}")
            a, b = rand_point(rng, 20), rand_point(rng, 20)
            hit = run("geo.line_plane_intersection", [a, b, scaled])
            if isinstance(hit, list):
                if abs(dot(n, hit) - d) > 1e-7 or norm(cross(sub(hit, a), sub(b, a))) > 1e-7 * max(1, norm(sub(hit, a))):
                    failures.append(f"line-plane {a} {b} {pl}: {hit}")
            other = run("geo.plane_from_3_points", [rand_point(rng), rand_point(rng), rand_point(rng)])
            line = run("geo.plane_plane_intersection", [pl, other])
            if isinstance(line, list):
                pt, u = line
                m, e = other[:3], other[3]
                if (abs(dot(n, pt) - d) > 1e-7 or abs(dot(m, pt) - e) > 1e-7 or abs(dot(u, n)) > 1e-9
                        or abs(dot(u, m)) > 1e-9 or abs(dot(pt, u)) > 1e-7 or not near(norm(u), 1.0, 1e-12)):
                    failures.append(f"plane-plane {pl} {other}: {line}")
            counts["planes"] += 1
        if run("geo.line_plane_intersection", [[0, 0, 0], [1, 2, 0], [0, 0, 1, 3]]) != ("e", "DOMAIN"):
            failures.append("parallel line and plane not DOMAIN")
        if run("geo.plane_plane_intersection", [[0, 0, 1, 0], [0, 0, -3, 5]]) != ("e", "DOMAIN"):
            failures.append("parallel planes not DOMAIN")

        # 2. Segment distances against brute force, including near-parallel,
        # touching and zero-length segments.
        cases = []
        for _ in range(40):
            cases.append([rand_point(rng, 5) for _ in range(4)])
        for _ in range(10):
            a1 = rand_point(rng, 5)
            u = rand_point(rng, 3)
            b1 = add(a1, rand_point(rng, 1))
            cases.append([a1, add(a1, u), b1, add(b1, mul(u, rng.uniform(0.5, 2) * (1 + 1e-9)))])
        cases.append([[0, 0, 0], [1, 0, 0], [1, 0, 0], [1, 1, 1]])
        cases.append([[2, 2, 2], [2, 2, 2], [0, 0, 0], [4, 0, 0]])
        for a1, a2, b1, b2 in cases:
            got = run("geo.segment_distance3d", [a1, a2, b1, b2])
            brute = seg_brute(a1, a2, b1, b2)
            pa, pb = got["point_a"], got["point_b"]
            on_a = norm(cross(sub(pa, a1), sub(a2, a1))) <= 1e-9 * max(1, norm(sub(a2, a1)) ** 2)
            on_b = norm(cross(sub(pb, b1), sub(b2, b1))) <= 1e-9 * max(1, norm(sub(b2, b1)) ** 2)
            if got["distance"] > brute + 1e-9 or brute - got["distance"] > 1e-6 or not (on_a and on_b) \
                    or abs(norm(sub(pa, pb)) - got["distance"]) > 1e-12:
                failures.append(f"segments {a1} {a2} {b1} {b2}: {got}, brute {brute}")
            counts["segments"] += 1

        # 3. Rotation against quaternions.
        for _ in range(100):
            pts = [rand_point(rng) for _ in range(5)]
            origin, axis, angle = rand_point(rng), rand_point(rng), rng.uniform(-7, 7)
            got = run("geo.rotate_points3d", [pts, origin, axis, angle])
            for p, g in zip(pts, got):
                want = quat_rotate(p, origin, axis, angle)
                if norm(sub(g, want)) > 1e-9:
                    failures.append(f"rotate {p} about {origin} {axis} by {angle}: {g} vs {want}")
            counts["rotations"] += 1

        # 4. Meshes.
        for a, b, c in ((1, 1, 1), (2, 3, 5), (0.1, 40, 7)):
            v, f = box_mesh(a, b, c)
            m = run("geo.mesh_properties", [v, f])
            vol = a * b * c
            want_i = [vol * (b * b + c * c) / 12, vol * (a * a + c * c) / 12, vol * (a * a + b * b) / 12]
            ok = (m["closed"] and near(m["volume"], vol, 1e-12) and near(m["area"], 2 * (a * b + b * c + a * c), 1e-12)
                  and all(near(m["centroid"][i], [a / 2, b / 2, c / 2][i], 1e-12) for i in range(3))
                  and all(near(m["inertia"][i][i], want_i[i], 1e-12) for i in range(3))
                  and all(abs(m["inertia"][i][j]) <= 1e-12 * max(want_i) for i in range(3) for j in range(3) if i != j))
            if not ok:
                failures.append(f"box {a}x{b}x{c}: {m}")
            # Move and turn it: volume and centroid follow, inertia is R I R^T.
            axis, angle, shift = rand_point(rng), rng.uniform(-3, 3), rand_point(rng, 50)
            R = rot_matrix(axis, angle)
            moved = [add([sum(R[i][k] * p[k] for k in range(3)) for i in range(3)], shift) for p in v]
            mm = run("geo.mesh_properties", [moved, f])
            cen = add([sum(R[i][k] * [a / 2, b / 2, c / 2][k] for k in range(3)) for i in range(3)], shift)
            D = [[want_i[i] if i == j else 0.0 for j in range(3)] for i in range(3)]
            want = [[sum(R[i][k] * D[k][l] * R[j][l] for k in range(3) for l in range(3)) for j in range(3)] for i in range(3)]
            scale = max(want_i)
            if (not near(mm["volume"], vol, 1e-9) or norm(sub(mm["centroid"], cen)) > 1e-9 * max(1, norm(cen))
                    or any(abs(mm["inertia"][i][j] - want[i][j]) > 1e-9 * scale for i in range(3) for j in range(3))):
                failures.append(f"moved box {a}x{b}x{c}: {mm} want centroid {cen} inertia {want}")
            counts["meshes"] += 2

        for n in (3, 6, 64, 720):
            r, h = 3.0, 5.0
            v, f = prism_mesh(n, r, h)
            m = run("geo.mesh_properties", [v, f])
            area_poly = n / 2 * r * r * math.sin(2 * math.pi / n)
            vol = area_poly * h
            # Regular polygon of circumradius r about its centre: n triangles O-P1-P2,
            # each J = (A/6)(|P1|^2 + |P2|^2 + P1.P2), so J = n r^4 sin(2pi/n) (2 + cos(2pi/n)) / 12,
            # and Ix = Iy = J / 2 (a regular polygon is isotropic).
            j_poly = n * r ** 4 * math.sin(2 * math.pi / n) * (2 + math.cos(2 * math.pi / n)) / 12
            izz = j_poly * h
            ixx = j_poly / 2 * h + vol * h * h / 12
            side = 2 * r * math.sin(math.pi / n)
            area = 2 * area_poly + n * side * h
            ok = (m["closed"] and near(m["volume"], vol, 1e-11) and near(m["area"], area, 1e-11)
                  and abs(m["centroid"][2] - h / 2) < 1e-11 and abs(m["centroid"][0]) < 1e-11
                  and near(m["inertia"][2][2], izz, 1e-10) and near(m["inertia"][0][0], ixx, 1e-10)
                  and near(m["inertia"][1][1], ixx, 1e-10))
            if not ok:
                failures.append(f"prism n={n}: {m} want volume {vol} izz {izz} ixx {ixx}")
            counts["meshes"] += 1
        tet = run("geo.mesh_properties", [[[0, 0, 0], [2, 0, 0], [0, 3, 0], [0, 0, 4]],
                                          [[0, 2, 1], [0, 1, 3], [1, 2, 3], [0, 3, 2]]])
        if not (tet["closed"] and near(tet["volume"], 4.0, 1e-12) and norm(sub(tet["centroid"], [0.5, 0.75, 1.0])) < 1e-12):
            failures.append(f"tetrahedron: {tet}")
        counts["meshes"] += 1
        v, f = box_mesh(1, 1, 1)
        holed = run("geo.mesh_properties", [v, f[:-1]])
        if holed["closed"] or holed["volume"] is not None:
            failures.append(f"open mesh reported as solid: {holed}")

    if failures:
        for line in failures[:25]:
            print(f"FAIL: {line}")
        print(f"V1.5 CAD 3D FAIL: {len(failures)} problems")
        return 1
    print("V1.5 CAD 3D PASS")
    print("checks: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
