"""Theme v2.5 CAD geometry: the operations v2.5 adds.

References: exact rational arithmetic (fractions.Fraction on the exact binary
values) for orient2d, incircle and point-in-polygon, including Shewchuk-style
near-degenerate grids; the Bernstein form for Bezier points; scipy's BSpline
for B-spline points; exact shoelace sums for polygons with holes. Never
engine output.
"""
import random
from fractions import Fraction as F
from math import comb

import numpy as np
from scipy.interpolate import BSpline


def sgn(x):
    return (x > 0) - (x < 0)


def orient_exact(a, b, c):
    a, b, c = [tuple(F(v) for v in p) for p in (a, b, c)]
    return sgn((a[0] - c[0]) * (b[1] - c[1]) - (a[1] - c[1]) * (b[0] - c[0]))


def incircle_exact(a, b, c, d):
    a, b, c, d = [tuple(F(v) for v in p) for p in (a, b, c, d)]
    rows = [(p[0] - d[0], p[1] - d[1]) for p in (a, b, c)]
    lift = [x * x + y * y for x, y in rows]
    (ax, ay), (bx, by), (cx, cy) = rows
    det = lift[0] * (bx * cy - cx * by) + lift[1] * (cx * ay - ax * cy) + lift[2] * (ax * by - bx * ay)
    return sgn(det) * orient_exact(a, b, c)


def pip_exact(p, poly):
    P = tuple(F(v) for v in p)
    R = [tuple(F(v) for v in q) for q in poly]
    n = len(R)
    inside = False
    for i in range(n):
        a, b = R[i], R[(i + 1) % n]
        cross = (b[0] - a[0]) * (P[1] - a[1]) - (b[1] - a[1]) * (P[0] - a[0])
        if cross == 0 and min(a[0], b[0]) <= P[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= P[1] <= max(a[1], b[1]):
            return "boundary"
        if (a[1] > P[1]) != (b[1] > P[1]):
            x = a[0] + (P[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if x > P[0]:
                inside = not inside
    return "inside" if inside else "outside"


CASES = []
rnd = random.Random(25)
EPS = 2.0 ** -52

# Shewchuk's grid: points (0.5 + i eps, 0.5 + j eps) against the line from (12, 12) to (24, 24).
for i in range(0, 64, 7):
    for j in range(0, 64, 9):
        a = [0.5 + i * EPS, 0.5 + j * EPS]
        CASES.append(("predicate.orient2d", [a, [12.0, 12.0], [24.0, 24.0]], orient_exact(a, [12.0, 12.0], [24.0, 24.0]), 0))
for _ in range(60):
    a, b = [rnd.uniform(-1e3, 1e3) for _ in range(2)], [rnd.uniform(-1e3, 1e3) for _ in range(2)]
    t = rnd.random()
    c = [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]          # rounded onto the line
    CASES.append(("predicate.orient2d", [a, b, c], orient_exact(a, b, c), 0))
CASES += [
    ("predicate.orient2d", [[1e15, 1e15], [1e15 + 1, 1e15 + 1], [1e15 + 2, 1e15 + 2]], 0, 0),
    ("predicate.orient2d", [[1e-300, 0], [0, 1e-300], [0, 0]], 1, 0),
    ("predicate.orient2d", [[0, 0], [0, 0], [1, 1]], 0, 0),
]
for _ in range(40):
    a, b, c = [[rnd.uniform(-10, 10) for _ in range(2)] for _ in range(3)]
    if orient_exact(a, b, c) == 0:
        continue
    # d near the circumcircle: center + radius direction, rounded
    ax, ay = a; bx, by = b; cx, cy = c
    dd = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / dd
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / dd
    r = ((ax - ux) ** 2 + (ay - uy) ** 2) ** 0.5
    th = rnd.uniform(0, 6.283)
    d = [ux + r * np.cos(th), uy + r * np.sin(th)]
    CASES.append(("predicate.incircle", [a, b, c, d], incircle_exact(a, b, c, d), 0))
CASES += [
    ("predicate.incircle", [[0, 0], [1, 0], [0, 1], [1, 1]], 0, 0),
    ("predicate.incircle", [[0, 0], [1, 0], [0, 1], [0.5, 0.5]], 1, 0),
    ("predicate.incircle", [[0, 0], [0, 1], [1, 0], [0.5, 0.5]], 1, 0),   # orientation of a, b, c does not matter
]

SQ = [[0, 0], [2, 0], [2, 2], [0, 2]]
STAR = [[0, 0], [3, 1], [6, 0], [5, 3], [6, 6], [3, 5], [0, 6], [1, 3]]
for poly in (SQ, STAR, [[0.1, 0.1], [0.7, 0.2], [0.3, 0.9]]):
    for _ in range(25):
        p = [rnd.uniform(-1, 7), rnd.uniform(-1, 7)]
        CASES.append(("predicate.point_in_polygon_exact", [p, poly], pip_exact(p, poly), 0))
    for k in range(len(poly)):                          # vertices and edge points (exact midpoints)
        a, b = poly[k], poly[(k + 1) % len(poly)]
        CASES.append(("predicate.point_in_polygon_exact", [a, poly], "boundary", 0))
        mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
        CASES.append(("predicate.point_in_polygon_exact", [mid, poly], pip_exact(mid, poly), 0))
CASES.append(("predicate.point_in_polygon_exact", [[1, 2.0000000000000004], SQ], "outside", 0))
CASES.append(("predicate.point_in_polygon_exact", [[1, 1.9999999999999998], SQ], "inside", 0))


def bezier_ref(ctrl, t):
    n = len(ctrl) - 1
    t = F(t)
    return [float(sum(comb(n, i) * (1 - t) ** (n - i) * t ** i * F(p[k]) for i, p in enumerate(ctrl))) for k in range(len(ctrl[0]))]


for ctrl in ([[0, 0], [1, 2], [2, 0]], [[0, 0, 0], [1, 2, 3], [3, -1, 2], [4, 4, 4]], [[1.5]], [[0, 0], [1, 1]],
             [[rnd.uniform(-5, 5), rnd.uniform(-5, 5)] for _ in range(9)]):
    for t in (0.0, 0.25, 0.5, 0.8, 1.0):
        CASES.append(("geo.bezier_point", [ctrl, t], bezier_ref(ctrl, t), 1e-14 * max(1.0, max(abs(v) for p in ctrl for v in p))))

for ctrl, knots, deg in (
    ([[0, 0], [1, 2], [2, 0]], [0, 0, 0, 1, 1, 1], 2),
    ([[0, 0], [1, 2], [3, 3], [4, 0], [6, 1]], [0, 0, 0, 0, 0.5, 1, 1, 1, 1], 3),
    ([[0, 0], [1, 1], [2, 0], [3, 1], [4, 0]], [0, 1, 2, 3, 4, 5, 6, 7], 2),
    ([[1, 2, 3], [4, 5, 6], [7, 8, 9], [1, 0, 1]], [0, 0, 1, 2, 3, 3], 1),
):
    spl = BSpline(np.array(knots, float), np.array(ctrl, float), deg)
    lo, hi = knots[deg], knots[len(ctrl)]
    for f in (0.0, 0.17, 0.5, 0.83, 1.0):
        t = lo + f * (hi - lo)
        CASES.append(("geo.bspline_point", [ctrl, knots, deg, t], [float(v) for v in spl(t)], 1e-13))


def area_centroid(outer, holes):
    def ring(r):
        R = [tuple(F(v) for v in p) for p in r]
        a = cx = cy = F(0)
        for i in range(len(R)):
            (x0, y0), (x1, y1) = R[i], R[(i + 1) % len(R)]
            c = x0 * y1 - x1 * y0
            a += c; cx += (x0 + x1) * c; cy += (y0 + y1) * c
        a /= 2
        return abs(a), cx / (6 * a), cy / (6 * a)
    A, X, Y = ring(outer)
    mx, my = A * X, A * Y
    for h in holes:
        a, x, y = ring(h)
        A -= a; mx -= a * x; my -= a * y
    return {"area": float(A), "centroid": [float(mx / A), float(my / A)]}


for outer, holes in (
    ([[0, 0], [4, 0], [4, 4], [0, 4]], [[[1, 1], [1, 3], [3, 3], [3, 1]]]),
    ([[0, 0], [0, 4], [4, 4], [4, 0]], [[[1, 1], [2, 1], [2, 2]]]),                 # clockwise outer
    ([[0, 0], [10, 0], [10, 6], [0, 6]], [[[1, 1], [3, 1], [3, 2], [1, 2]], [[6, 3], [8, 3], [8, 5]]]),
    ([[1e6, 1e6], [1e6 + 2, 1e6], [1e6 + 2, 1e6 + 1], [1e6, 1e6 + 1]], []),        # far from the origin
    (STAR, []),
):
    want = area_centroid(outer, holes)
    CASES.append(("geo.polygon_with_holes", [outer, holes], want, 1e-12 * max(1.0, abs(want["centroid"][0]))))

ERRORS = [
    ("predicate.orient2d", [[0, 0], [1, 0]], "ARG"),
    ("predicate.orient2d", [[0, 0, 0], [1, 0], [0, 1]], "SHAPE"),
    ("predicate.orient2d", [[0, "a"], [1, 0], [0, 1]], "TYPE"),
    ("predicate.incircle", [[0, 0], [1, 1], [2, 2], [0, 1]], "DOMAIN"),          # collinear: no circle
    ("predicate.point_in_polygon_exact", [[0, 0], [[0, 0], [1, 1]]], "SHAPE"),
    ("geo.bezier_point", [[[0, 0], [1, 1]], 1.5], "DOMAIN"),
    ("geo.bezier_point", [[], 0.5], "ARG"),
    ("geo.bezier_point", [[[0, 0], [1]], 0.5], "SHAPE"),
    ("geo.bspline_point", [[[0, 0], [1, 1]], [0, 0, 1, 1], 2, 0.5], "SHAPE"),     # degree >= number of points
    ("geo.bspline_point", [[[0, 0], [1, 1], [2, 0]], [0, 0, 0, 1, 1], 2, 0.5], "SHAPE"),
    ("geo.bspline_point", [[[0, 0], [1, 1], [2, 0]], [0, 0, 1, 0, 1, 1], 2, 0.5], "DOMAIN"),
    ("geo.bspline_point", [[[0, 0], [1, 1], [2, 0]], [0, 0, 0, 1, 1, 1], 2, 1.5], "DOMAIN"),
    ("geo.polygon_with_holes", [[[0, 0], [1, 0], [0, 1]], [[[0, 0], [2, 0], [0, 2]]]], "DOMAIN"),
    ("geo.polygon_with_holes", [[[0, 0], [1, 0]]], "SHAPE"),
]


def orientation_antisymmetry(run):
    bad = []
    r = random.Random(7)
    for _ in range(50):
        a, b = [r.uniform(-1, 1) for _ in range(2)], [r.uniform(-1, 1) for _ in range(2)]
        c = [(a[0] + b[0]) / 2 + r.choice([0, 1, -1]) * 2.0 ** -60, (a[1] + b[1]) / 2]
        _, s1 = run("predicate.orient2d", [a, b, c])
        _, s2 = run("predicate.orient2d", [b, a, c])
        _, s3 = run("predicate.orient2d", [b, c, a])
        if not (s1 == -s2 == s3 == orient_exact(a, b, c)):
            bad.append(f"orient2d {a} {b} {c}: {s1} {s2} {s3}")
    return bad


PROPERTIES = [orientation_antisymmetry]
