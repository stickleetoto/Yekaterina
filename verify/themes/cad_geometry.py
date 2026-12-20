"""Theme v2.5 CAD geometry - curve.* (16), predicate.* (16 + the polygon_bbox
alias) and a robustness audit of the orientation / intersection / containment
decisions of geo.* (2D).

Operations: src/registry.rs lines "curve.is_closed" .. "predicate.polygon_bbox",
implemented in src/curve.rs and src/predicate.rs; the geo predicates audited
here are in src/cad_v15.rs (geo values themselves are covered elsewhere).

Reference: exact rational arithmetic (fractions.Fraction) on the exact binary
values of the inputs. Orientation, on-segment, segment intersection, point in
polygon, circle and box tests are all decided exactly; lengths are the exact
squared length rounded once and square-rooted. Nothing is copied from the
engine. (shapely 2.1 was used offline only to double-check the slot polygon of
the polygon_in_polygon defect; it is not imported.)

Conventions (read from the Rust code and pinned by the cases below)
-------------------------------------------------------------------
Inputs
- A point is [x, y]; a curve / polygon is a list of 2..2048 points (fewer than
  2 -> ARG, more -> LIMIT, a point of length != 2 -> SHAPE, a non-number ->
  TYPE). Optional `tol` (curve ops, point_on_segment) defaults to 1e-9 and is
  ABSOLUTE in length units; negative -> DOMAIN. Radii < 0 -> DOMAIN (0 is
  allowed). An AABB is [[xmin, ymin], [xmax, ymax]]; xmin > xmax -> DOMAIN.
- Closure: a curve is closed iff |first - last| <= tol. If it has > 2 points
  and is closed, the repeated last point is dropped ("effective" points), so
  [A, B, C, A] and [A, B, C] give the same area / centroid / orientation.
  Polygons in predicate.* drop a last point within 1e-9 (fixed) of the first.
  A polygon without the repeated point is implicitly closed.

Curves
- signed_area: shoelace of the effective points, positive counter-clockwise;
  < 3 effective points -> ARG. Self-intersecting input gives the shoelace
  diagnostic (a bow-tie gives 0). area = |signed_area|.
- orientation: "ccw" if signed area > 1e-12, "cw" if < -1e-12, else
  "degenerate". The threshold is ABSOLUTE, in area units (see defects).
- arc_length / min_segment / max_segment / point_at_fraction work on the raw
  list (a closing segment exists only if the last point repeats the first).
  point_at_fraction(points, f): f in [0, 1] else DOMAIN; total length 0 ->
  DEGENERATE; f = 0 -> first point, f = 1 -> last point.
- self_intersections: number of NON-ADJACENT segment pairs that intersect
  (closed curves also skip the first/last pair); touching counts.
- duplicate_points: points (closing point excluded) lying within tol of an
  earlier point, each counted once.
- backtrack_count: interior vertices where the path reverses: both adjacent
  segments longer than tol, |sin(turn)| <= tol and the turn is > 90 degrees.
  Here tol is used as a dimensionless sine, not a length. Only raw consecutive
  triples are checked (no wrap-around at the closure).
- is_simple_closed: closed, >= 3 effective points, no self-intersection, no
  duplicate point, no backtrack.
- centroid: area centroid of the effective polygon; |signed area| <= 1e-12 ->
  DEGENERATE (absolute, area units).
- audit: {"c": closed, "s": simple closed, "x": self intersections,
  "a": |area| (0 with < 3 effective points), "l": raw arc length,
  "ce": closure error, "bt": backtracks}.
- bbox / predicate.polygon_bbox: [[xmin, ymin], [xmax, ymax]] of all points.

Predicates - boundary policy: CLOSED sets everywhere
- point_in_polygon: on an edge or a vertex counts as inside (even-odd ray
  rule otherwise; degenerate < 3-vertex polygon -> false).
- point_on_segment(p, a, b, tol=1e-9): distance(p, segment) <= tol.
- segments_intersect(a, b, c, d): closed segments; touching at an endpoint,
  T-junctions and collinear overlap all count.
- point_in_circle: d <= r (on the circle counts). circle_in_circle(ci, ri,
  co, ro): d + ri <= ro (internal tangency counts). circles_intersect: the
  two CIRCLE CURVES share a point: |r1 - r2| <= d <= r1 + r2 (one circle
  strictly inside the other -> false; tangency -> true).
- aabb_intersects / aabb_contains / point_in_aabb: inclusive comparisons
  (touching boxes intersect, a box contains itself).
- polygons_intersect: share any point (edges touch/cross, or one inside the
  other); disjoint is its negation.
- polygon_in_polygon(inner, outer): every vertex and every edge MIDPOINT of
  inner is in outer (boundary allowed) - a sampling test, see defects.
- circle_in_polygon: centre in polygon and distance(centre, boundary) +
  1e-12 >= r (tangent inside counts).
- circle_polygon_clearance: d - r if the centre is in the polygon (boundary
  included), else -(d + r); point_polygon_clearance: +d inside, -d outside,
  0 on the boundary (d = distance to the boundary).
- segment_circle_intersect: distance(centre, segment) <= r, i.e. the segment
  meets the closed DISC (a segment wholly inside the circle -> true).

Where the engine decides exactly and where it uses a tolerance
- curve.rs / predicate.rs: every orientation test is the plain float cross
  product (b - a) x (c - a) compared with an ABSOLUTE EPS = 1e-12 (area units,
  undocumented). With unit-size coordinates this snaps points within ~1e-12 /
  |ab| of a line onto it; with features below ~1e-6 it swallows the geometry
  entirely; with large coordinates (cross >> 1) it is effectively the float
  sign, which is still not robust (ray crossing abscissa is rounded). Integer
  or small dyadic inputs are decided exactly (PROPERTIES below).
- point_segment_distance (shared by point_on_segment, segment_circle_intersect,
  clearances) treats a segment whose SQUARED length is <= 1e-12 as a point.
- circle_in_polygon adds an absolute 1e-12 slack to the boundary distance.
- geo.* (src/cad_v15.rs) documents "EPS = 1e-12 relative tolerance for
  parallel, collinear, tangent and on-boundary tests" and implements it scaled
  (|r x s| <= 1e-12 |r||s|, i.e. sin(angle) <= 1e-12): recorded as a
  CONVENTION. Its parameter window for segment_intersection is t, u in
  [-1e-12, 1 + 1e-12] (dimensionless), result clamped onto the segment.
  geo.segment_distance tests crossing exactly (no EPS). geo.convex_hull uses
  the plain float sign (turn <= 0 pops) with no tolerance - not robust.

Known defects: see KNOWN_DEFECTS at the end (not in CASES).
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as F

# ---------------------------------------------------------------- exact helpers


def fp(p):
    return (F(p[0]), F(p[1]))


def orient(a, b, c):
    a, b, c = fp(a), fp(b), fp(c)
    v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return (v > 0) - (v < 0)


def on_seg(p, a, b):
    if orient(a, b, p) != 0:
        return False
    P, A, B = fp(p), fp(a), fp(b)
    return min(A[0], B[0]) <= P[0] <= max(A[0], B[0]) and min(A[1], B[1]) <= P[1] <= max(A[1], B[1])


def seg_x(a, b, c, d):
    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    if o1 * o2 < 0 and o3 * o4 < 0:
        return True
    return on_seg(c, a, b) or on_seg(d, a, b) or on_seg(a, c, d) or on_seg(b, c, d)


def pip(p, poly):
    """Exact closed point-in-polygon (even-odd), boundary inside."""
    n = len(poly)
    if n < 3:
        return False
    for i in range(n):
        if on_seg(p, poly[i], poly[(i + 1) % n]):
            return True
    P = fp(p)
    inside = False
    for i in range(n):
        a, b = fp(poly[i]), fp(poly[(i + 1) % n])
        if (a[1] > P[1]) != (b[1] > P[1]):
            x = a[0] + (P[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if P[0] < x:
                inside = not inside
    return inside


def d2(a, b):
    a, b = fp(a), fp(b)
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def fsqrt(q: F) -> float:
    """sqrt of an exact non-negative rational, to ~1 ulp."""
    if q == 0:
        return 0.0
    # scale to avoid float under/overflow of q itself
    k = (q.numerator.bit_length() - q.denominator.bit_length()) // 2
    s = q / F(4) ** k
    return math.ldexp(math.sqrt(float(s)), k)


def seg_dist2(p, a, b):
    """Exact squared distance point - closed segment."""
    P, A, B = fp(p), fp(a), fp(b)
    dx, dy = B[0] - A[0], B[1] - A[1]
    L = dx * dx + dy * dy
    if L == 0:
        return d2(p, a)
    t = ((P[0] - A[0]) * dx + (P[1] - A[1]) * dy) / L
    t = min(max(t, F(0)), F(1))
    q = (A[0] + t * dx, A[1] + t * dy)
    return (P[0] - q[0]) ** 2 + (P[1] - q[1]) ** 2


def poly_edges(poly):
    q = poly[:-1] if len(poly) > 1 and poly[0] == poly[-1] else poly
    return [(q[i], q[(i + 1) % len(q)]) for i in range(len(q))]


def bdist(p, poly):
    return fsqrt(min(seg_dist2(p, a, b) for a, b in poly_edges(poly)))


def eff(ps):
    return ps[:-1] if len(ps) > 2 and ps[0] == ps[-1] else ps


def sarea(ps):
    q = eff(ps)
    s = F(0)
    for i in range(len(q)):
        a, b = fp(q[i]), fp(q[(i + 1) % len(q)])
        s += a[0] * b[1] - b[0] * a[1]
    return s / 2


def centroid(ps):
    q = eff(ps)
    A = sarea(ps)
    cx = cy = F(0)
    for i in range(len(q)):
        a, b = fp(q[i]), fp(q[(i + 1) % len(q)])
        cr = a[0] * b[1] - b[0] * a[1]
        cx += (a[0] + b[0]) * cr
        cy += (a[1] + b[1]) * cr
    return [float(cx / (6 * A)), float(cy / (6 * A))]


def length(ps):
    return math.fsum(fsqrt(d2(ps[i], ps[i + 1])) for i in range(len(ps) - 1))


def self_x(ps):
    """Non-adjacent intersecting segment pairs (closed iff first == last)."""
    closed = ps[0] == ps[-1]
    q = eff(ps)
    seg = [(q[i], q[i + 1]) for i in range(len(q) - 1)]
    if closed and len(q) >= 3:
        seg.append((q[-1], q[0]))
    n, c = len(seg), 0
    for i in range(n):
        for j in range(i + 2, n):
            if closed and i == 0 and j == n - 1:
                continue
            if seg_x(*seg[i], *seg[j]):
                c += 1
    return c


def exact_hull(ps):
    ps = sorted(set(map(tuple, ps)))
    if len(ps) < 3:
        return [list(map(float, p)) for p in ps]
    h = []
    for p in ps:
        while len(h) >= 2 and orient(h[-2], h[-1], p) <= 0:
            h.pop()
        h.append(p)
    lo = len(h) + 1
    for p in reversed(ps[:-1]):
        while len(h) >= lo and orient(h[-2], h[-1], p) <= 0:
            h.pop()
        h.append(p)
    h.pop()
    return [list(map(float, p)) for p in h]


SQ = [[0, 0], [1, 0], [1, 1], [0, 1]]          # unit square, ccw, open
SQC = SQ + [[0, 0]]                             # same, explicitly closed
SQ4 = [[0, 0], [4, 0], [4, 4], [0, 4]]
L_SHAPE = [[0, 0], [4, 0], [4, 1], [1, 1], [1, 3], [0, 3]]
BOWTIE = [[0, 0], [2, 2], [2, 0], [0, 2]]
TRI = [[0, 0], [4, 0], [0, 3]]
DIAMOND = [[0, -1], [1, 0], [0, 1], [-1, 0]]
STAR = [[0, 0], [6, 0], [6, 6], [3, 2], [0, 6]]  # concave (notch from the top)

CASES = []


def C(op, args, exp, tol=0.0):
    CASES.append((op, args, exp, tol))


# ---------------------------------------------------------------- curve.*
C("curve.is_closed", [SQC], True)
C("curve.is_closed", [SQ], False)
C("curve.is_closed", [[[0, 0], [1, 0], [5e-10, 0]]], True)        # within default 1e-9
C("curve.is_closed", [[[0, 0], [1, 0], [2e-9, 0]]], False)
C("curve.is_closed", [[[0, 0], [1, 0], [2e-9, 0]], 1e-8], True)
C("curve.is_closed", [[[0, 0], [1, 0], [2 ** -60, 0]], 0], False)   # tol 0 = exact equality
C("curve.is_closed", [[[0.1, 0.2], [0.1, 0.2]], 0], True)

C("curve.closure_error", [[[0, 0], [3, 4]]], 5.0)
C("curve.closure_error", [SQC], 0.0)
C("curve.closure_error", [[[1, 1], [2, 2], [1, 1 + 2 ** -30]]], 2.0 ** -30)
C("curve.closure_error", [[[-7, 2], [5, -3]]], 13.0)
C("curve.closure_error", [[[0, 0], [3e100, 4e100]]], 5e100, 5e100 * 1e-15)

for pts, tol in [(SQ, 0.0), (SQC, 0.0), (list(reversed(SQ)), 0.0), (TRI, 0.0), (L_SHAPE, 0.0),
                 (BOWTIE, 0.0), ([[0.1, 0.2], [0.7, 0.3], [0.4, 0.9]], 1e-16),
                 ([[1e6 + 1, 1e6], [1e6 + 2, 1e6 + 1], [1e6, 1e6 + 3]], 0.0)]:
    C("curve.signed_area", [pts], float(sarea(pts)), tol)
    C("curve.area", [pts], float(abs(sarea(pts))), tol)
# closing point dropped only when within tol
C("curve.signed_area", [[[0, 0], [2, 0], [2, 2], [0, 2], [1e-10, 0]]], 4.0, 1e-9)
C("curve.signed_area", [[[0, 0], [2, 0], [2, 2], [0, 2], [1e-3, 0]], 1e-2], 4.0, 1e-9)

for pts in [[[0, 0], [3, 4], [3, 10]], SQC, SQ, [[0, 0], [1, 1]], [[0.1, 0.2], [0.4, -0.3], [-1.5, 2.25]]]:
    C("curve.arc_length", [pts], length(pts), 1e-15 * max(1.0, length(pts)))

C("curve.bbox", [[[3, -1], [-2, 5], [0, 0]]], [[-2.0, -1.0], [3.0, 5.0]])
C("curve.bbox", [[[1.5, 1.5], [1.5, 1.5]]], [[1.5, 1.5], [1.5, 1.5]])
C("curve.bbox", [L_SHAPE], [[0.0, 0.0], [4.0, 3.0]])
C("predicate.polygon_bbox", [[[3, -1], [-2, 5], [0, 0]]], [[-2.0, -1.0], [3.0, 5.0]])
C("predicate.polygon_bbox", [STAR], [[0.0, 0.0], [6.0, 6.0]])
C("predicate.polygon_bbox", [[[-1e300, 2], [1e300, -2]]], [[-1e300, -2.0], [1e300, 2.0]])

C("curve.orientation", [SQ], "ccw")
C("curve.orientation", [list(reversed(SQ))], "cw")
C("curve.orientation", [[[0, 0], [1, 1], [2, 2]]], "degenerate")
C("curve.orientation", [BOWTIE], "degenerate")
C("curve.orientation", [STAR], "ccw")
C("curve.orientation", [[[2 ** 20, 2 ** 20], [2 ** 20 + 1, 2 ** 20], [2 ** 20, 2 ** 20 + 1]]], "ccw")

for pts in [BOWTIE, BOWTIE + [[0, 0]], SQC, SQ, [[0, 0], [2, 0], [2, 2], [1, -1]],
            [[0, 0], [4, 0], [4, 4], [2, 0]], [[0, 0], [2, 0], [4, 0], [1, 0]], STAR + [[0, 0]]]:
    C("curve.self_intersections", [pts], self_x(pts))

C("curve.is_simple_closed", [SQC], True)
C("curve.is_simple_closed", [SQ], False)                               # not closed
C("curve.is_simple_closed", [BOWTIE + [[0, 0]]], False)                # crossing
C("curve.is_simple_closed", [[[0, 0], [2, 0], [2, 2], [2, 0], [0, 2], [0, 0]]], False)  # dup+backtrack
C("curve.is_simple_closed", [STAR + [[0, 0]]], True)
C("curve.is_simple_closed", [[[0, 0], [1, 0], [0, 0]]], False)        # < 3 effective points

C("curve.min_segment", [[[0, 0], [3, 4], [3, 5], [10, 5]]], 1.0)
C("curve.max_segment", [[[0, 0], [3, 4], [3, 5], [10, 5]]], 7.0)
C("curve.min_segment", [[[0, 0], [0, 0], [1, 0]]], 0.0)
C("curve.max_segment", [[[0, 0], [0, 0]]], 0.0)
C("curve.min_segment", [[[0.1, 0.2], [0.4, 0.6]]], fsqrt(d2([0.1, 0.2], [0.4, 0.6])), 1e-16)
C("curve.max_segment", [SQC], 1.0)

C("curve.duplicate_points", [[[0, 0], [1, 0], [0, 0], [1, 0]]], 2)
C("curve.duplicate_points", [SQC], 0)                                  # closing point excluded
C("curve.duplicate_points", [[[0, 0], [1, 0], [1, 5e-10], [2, 0]]], 1)
C("curve.duplicate_points", [[[0, 0], [1, 0], [1, 5e-10], [2, 0]], 1e-10], 0)
C("curve.duplicate_points", [[[0, 0], [1, 0], [1, 0], [1, 0], [3, 0]]], 2)

C("curve.backtrack_count", [[[0, 0], [2, 0], [1, 0], [3, 0]]], 2)
C("curve.backtrack_count", [SQC], 0)
C("curve.backtrack_count", [[[0, 0], [2, 0], [0, 1e-12]]], 1)          # sin = 5e-13 <= 1e-9
C("curve.backtrack_count", [[[0, 0], [2, 0], [0, 1e-3]]], 0)
C("curve.backtrack_count", [[[0, 0], [2, 0], [0, 1e-3]], 1e-2], 1)
C("curve.backtrack_count", [[[0, 0], [2, 0], [4, 0]]], 0)              # straight, not a reversal

for pts in [SQ4, list(reversed(SQ4)), TRI, L_SHAPE, L_SHAPE + [[0, 0]], STAR,
            [[0.1, 0.2], [0.7, 0.3], [0.4, 0.9]]]:
    C("curve.centroid", [pts], centroid(pts), 1e-15 * 8)

C("curve.point_at_fraction", [[[0, 0], [3, 0], [3, 4]], 0.5], [3.0, 0.5])
C("curve.point_at_fraction", [[[0, 0], [3, 0], [3, 4]], 0.0], [0.0, 0.0])
C("curve.point_at_fraction", [[[0, 0], [3, 0], [3, 4]], 1.0], [3.0, 4.0])
C("curve.point_at_fraction", [[[0, 0], [3, 0], [3, 4]], 0.25], [1.75, 0.0])
C("curve.point_at_fraction", [[[0, 0], [0, 0], [4, 0]], 0.5], [2.0, 0.0])
C("curve.point_at_fraction", [SQC, 0.625], [0.5, 1.0])

C("curve.audit", [SQC], {"c": True, "s": True, "x": 0, "a": 1.0, "l": 4.0, "ce": 0.0, "bt": 0})
C("curve.audit", [BOWTIE + [[0, 0]]],
  {"c": True, "s": False, "x": self_x(BOWTIE + [[0, 0]]), "a": 0.0, "l": 4 + 4 * math.sqrt(2), "ce": 0.0, "bt": 0},
  1e-14)
C("curve.audit", [[[0, 0], [3, 4]]], {"c": False, "s": False, "x": 0, "a": 0.0, "l": 5.0, "ce": 5.0, "bt": 0})
C("curve.audit", [[[0, 0], [2, 0], [1, 0], [3, 0]]],
  {"c": False, "s": False, "x": self_x([[0, 0], [2, 0], [1, 0], [3, 0]]), "a": 0.0, "l": 5.0, "ce": 3.0, "bt": 2})

# ---------------------------------------------------------------- predicate.*
for p, poly in [([0.5, 0.5], SQ), ([0, 0], SQ), ([0.5, 0], SQ), ([1, 1], SQ), ([1.5, 0.5], SQ),
                ([-1, 0], SQ), ([2, 1], SQ),                     # ray along horizontal edge line
                ([-2, 0], DIAMOND), ([0.5, 0], DIAMOND), ([0, 0], DIAMOND), ([0.5, 0.5], DIAMOND),
                ([0.5, 0.5 + 2 ** -30], DIAMOND),
                ([3, 3], STAR), ([3, 1], STAR), ([3, 2], STAR), ([1, 5], STAR), ([2, 4.5], STAR),
                ([0.5, 0.5], SQC), ([5, 0], [[0, 0], [1, 0]])]:
    C("predicate.point_in_polygon", [p, poly], pip(p, eff(poly)))

C("predicate.point_on_segment", [[1, 1], [0, 0], [2, 2]], True)
C("predicate.point_on_segment", [[2, 2], [0, 0], [2, 2]], True)
C("predicate.point_on_segment", [[3, 3], [0, 0], [2, 2]], False)       # on line, past the end
C("predicate.point_on_segment", [[1, 1 + 5e-10], [0, 0], [2, 2]], True)   # tol 1e-9 (distance)
C("predicate.point_on_segment", [[1, 1 + 1e-8], [0, 0], [2, 2]], False)
C("predicate.point_on_segment", [[1, 1.1], [0, 0], [2, 2], 0.1], True)
C("predicate.point_on_segment", [[1, 1 + 1e-12], [0, 0], [2, 2], 0], False)
C("predicate.point_on_segment", [[0, 0], [0, 0], [0, 0]], True)

for a, b, c, d in [([0, 0], [2, 2], [0, 2], [2, 0]),       # proper crossing
                   ([0, 0], [2, 0], [2, 0], [3, 5]),       # shared endpoint
                   ([0, 0], [2, 0], [1, 0], [1, 5]),       # T-junction
                   ([0, 0], [4, 0], [2, 0], [6, 0]),       # collinear overlap
                   ([0, 0], [1, 0], [2, 0], [3, 0]),       # collinear, disjoint
                   ([0, 0], [1, 0], [1, 0], [2, 0]),       # collinear, touching
                   ([0, 0], [2, 0], [0, 1], [2, 1]),       # parallel
                   ([0, 0], [1, 1], [3, 0], [2, 1]),       # lines cross outside
                   ([1e15, 1e15], [1e15 + 4, 1e15 + 4], [1e15, 1e15 + 4], [1e15 + 4, 1e15]),
                   ([1e15, 1e15], [1e15 + 4, 1e15 + 4], [1e15 + 3, 1e15], [1e15 + 4, 1e15 + 2]),
                   ([2 ** 30, 0], [2 ** 30 + 2 ** -20, 2 ** -20], [2 ** 30, 2 ** -20], [2 ** 30 + 2 ** -20, 0]),
                   ([0, 0], [1, 1], [0.5, 0.5 + 1e-6], [0.5, 1])]:
    C("predicate.segments_intersect", [a, b, c, d], seg_x(a, b, c, d))


def PIC(p, c, r):
    return d2(p, c) <= F(r) ** 2


def CIC(ci, ri, co, ro):
    return F(ro) - F(ri) >= 0 and d2(ci, co) <= (F(ro) - F(ri)) ** 2


def CX(c1, r1, c2, r2):
    D = d2(c1, c2)
    return (F(r1) - F(r2)) ** 2 <= D <= (F(r1) + F(r2)) ** 2


for p, c, r in [([3, 4], [0, 0], 5), ([3, 4], [0, 0], 4.999999), ([0, 0], [0, 0], 0), ([1, 1], [0, 0], 1.5),
                ([0.75, 1], [0, 0], 1.25), ([0.75, 1], [0, 0], 1.2499999999999998)]:
    C("predicate.point_in_circle", [p, c, r], PIC(p, c, r))
for args in [([0, 0], 1, [0, 0], 2), ([3, 4], 5, [0, 0], 10), ([3, 4], 5.5, [0, 0], 10), ([0, 0], 2, [0, 0], 1),
             ([1, 0], 1, [0, 0], 2)]:
    C("predicate.circle_in_circle", list(args), CIC(*args))
for args in [([0, 0], 1, [3, 0], 2), ([0, 0], 1, [3.5, 0], 2), ([0, 0], 5, [1, 0], 1), ([0, 0], 5, [3, 4], 10),
             ([0, 0], 1, [0, 0], 1), ([0, 0], 2, [0, 3], 2)]:
    C("predicate.circles_intersect", list(args), CX(*args))

B1 = [[0, 0], [2, 2]]
for a, b, w in [(B1, [[2, 2], [3, 3]], True), (B1, [[2.5, 0], [3, 1]], False), (B1, [[1, 1], [1, 1]], True),
                (B1, [[-1, 3], [3, 4]], False), (B1, [[-1, -1], [3, 3]], True)]:
    C("predicate.aabb_intersects", [a, b], w)
for o, i, w in [(B1, [[0, 0], [2, 2]], True), (B1, [[0.5, 0.5], [1, 2]], True), (B1, [[0.5, 0.5], [1, 2.1]], False),
                ([[-1, -1], [3, 3]], B1, True)]:
    C("predicate.aabb_contains", [o, i], w)
for p, w in [([1, 1], True), ([0, 2], True), ([2, 2.0000001], False), ([-1e-300, 1], False)]:
    C("predicate.point_in_aabb", [p, B1], w)

SLOTLESS = [[0, 0], [10, 0], [10, 10], [0, 10]]
for inner, outer, w in [([[1, 1], [2, 1], [2, 2]], SQ4, True),
                        (SQ4, SQ4, True),                                   # identical: boundary counts
                        ([[1, 1], [5, 1], [5, 2]], SQ4, False),
                        ([[1, 1], [5, 1], [3, 5]], STAR, False),            # vertex in the notch
                        ([[0, 0], [6, 0], [3, 1]], STAR, True),
                        ([[1, 3], [5, 3], [5, 4], [1, 4]], STAR, False)]:   # midpoint (3,3) in notch
    C("predicate.polygon_in_polygon", [inner, outer], w)

for a, b, w in [(SQ4, [[2, 2], [6, 2], [6, 6]], True),          # crossing edges
                (SQ4, [[4, 4], [6, 4], [6, 6]], True),          # touching at a vertex
                (SQ4, [[4, 1], [6, 1], [6, 3], [4, 3]], True),  # sharing part of an edge
                (SQ4, [[1, 1], [2, 1], [2, 2]], True),          # inside, no edge contact
                (SQ4, [[5, 5], [6, 5], [6, 6]], False),
                (STAR, [[2.5, 5], [3.5, 5], [3, 6]], False)]:   # sits inside the notch
    C("predicate.polygons_intersect", [a, b], w)
    C("predicate.disjoint", [a, b], not w)
    C("predicate.polygons_intersect", [b, a], w)

for c, r, poly, w in [([2, 2], 2, SQ4, True), ([2, 2], 2.000001, SQ4, False), ([2, 2], 1, SQ4, True),
                      ([5, 2], 0.5, SQ4, False), ([3, 3.5], 1, STAR, False), ([0, 2], 0, SQ4, True)]:
    C("predicate.circle_in_polygon", [c, r, poly], w)

for c, r, poly in [([2, 2], 1, SQ4), ([2, 1], 0.5, SQ4), ([6, 2], 1, SQ4), ([0, 2], 1, SQ4), ([3, 4], 0.25, STAR)]:
    d = bdist(c, poly)
    C("predicate.circle_polygon_clearance", [c, r, poly], (d - r) if pip(c, poly) else -(d + r), 1e-15)
for p, poly in [([2, 1], SQ4), ([6, 7], SQ4), ([4, 2], SQ4), ([3, 4], STAR), ([3, 1], STAR), ([0.3, 0.1], SQ)]:
    d = bdist(p, poly)
    C("predicate.point_polygon_clearance", [p, poly], d if pip(p, poly) else -d, 1e-15)

for a, b, c, r in [([-5, 0], [5, 0], [0, 3], 3), ([-5, 0], [5, 0], [0, 3], 2.9), ([-1, 0], [1, 0], [0, 0], 10),
                   ([4, 0], [9, 0], [0, 0], 4), ([0, 0], [0, 0], [3, 4], 5), ([3, 4], [6, 8], [0, 0], 4.9)]:
    C("predicate.segment_circle_intersect", [a, b, c, r], seg_dist2(c, a, b) <= F(r) ** 2)

# ---------------------------------------------------------------- geo.* robustness
# segment_intersection: exact configurations decided exactly
C("geo.segment_intersection", [[0, 0], [2, 0], [1, 0], [1, 5]], [[1.0, 0.0]])          # T
C("geo.segment_intersection", [[0, 0], [2, 0], [2, 0], [3, 0]], [[2.0, 0.0]])          # end touch
C("geo.segment_intersection", [[0, 0], [4, 0], [6, 0], [2, 0]], [[2.0, 0.0], [4.0, 0.0]])
C("geo.segment_intersection", [[0, 0], [1, 0], [1 + 2 ** -30, 0], [2, 0]], [])
C("geo.segment_intersection", [[0, 0], [2, 0], [1, 2 ** -30], [1, 5]], [])               # near-miss T
# convention: collinear gap 2^-40 <= 1e-12 (parameter units) counts as touching at the
# start of the second segment; a T near-miss with u = -1.8e-13 >= -1e-12 is clamped onto it
C("geo.segment_intersection", [[0, 0], [1, 0], [1 + 2 ** -40, 0], [2, 0]], [[1.0 + 2 ** -40, 0.0]])
C("geo.segment_intersection", [[0, 0], [2, 0], [1, 2 ** -40], [1, 5]], [[1.0, 0.0]])
C("geo.segment_intersection", [[2 ** 40, 0], [2 ** 40 + 2, 2], [2 ** 40, 2], [2 ** 40 + 2, 0]], [[2.0 ** 40 + 1, 1.0]])
# convention: sin(angle) = 1e-13 <= 1e-12 is "parallel"; offset 5e-14 <= 1e-12 is "collinear"
C("geo.segment_intersection", [[0, 0], [1, 0], [0, -5e-14], [1, 5e-14]], [[0.0, 0.0], [1.0, 0.0]])
# ... while sin = 1e-10 is decided as a crossing at the exact point
C("geo.segment_intersection", [[0, 0], [1, 0], [0, -5e-11], [1, 5e-11]], [[0.5, 0.0]], 1e-15)
C("geo.line_intersection", [[0, 0], [1, 0], [0, -5e-11], [1, 5e-11]], [0.5, 0.0], 1e-15)
C("geo.line_intersection", [[1e15, 1e15], [1e15 + 2, 1e15 + 2], [1e15, 1e15 + 2], [1e15 + 2, 1e15]],
  [1e15 + 1, 1e15 + 1])
C("geo.circle_from_3_points", [[1e15, 0], [1e15 + 2, 0], [1e15 + 1, 1]], [1e15 + 1, 0.0, 1.0])
C("geo.circle_from_3_points", [[0, 0], [1, 1e-6], [2, 0]],
  [1.0, float((F(1e-6) ** 2 - 1) / (2 * F(1e-6))), float((F(1e-6) ** 2 + 1) / (2 * F(1e-6)))], 1e-3)
C("geo.convex_hull", [[[0, 0], [1, 0], [2, 0], [2, 2], [1, 1], [0, 2], [0, 1], [1, 1]]],
  [[0.0, 0.0], [2.0, 0.0], [2.0, 2.0], [0.0, 2.0]])
C("geo.convex_hull", [[[2 ** 40, 0], [2 ** 40 + 1, 0], [2 ** 40 + 2, 0], [2 ** 40 + 1, 1]]],
  [[2.0 ** 40, 0.0], [2.0 ** 40 + 2, 0.0], [2.0 ** 40 + 1, 1.0]])
C("geo.convex_hull", [[[0, 0], [1, 1], [2, 2], [3, 3]]], [[0.0, 0.0], [3.0, 3.0]])
C("geo.segment_distance", [[0, 0], [2, 0], [1, 0], [1, 5]], 0.0)
C("geo.segment_distance", [[0, 0], [2, 0], [1, 2 ** -40], [1, 5]], 2.0 ** -40)
C("geo.segment_distance", [[0, 0], [1, 0], [0, -5e-14], [1, 5e-14]], 0.0)                # exact crossing

# ---------------------------------------------------------------- errors
BIG = [[float(i), 0.0] for i in range(2049)]
ERRORS = [
    ("curve.area", [[[0, 0]]], "ARG"),
    ("curve.area", [[[0, 0], [1, 0]]], "ARG"),                       # < 3 effective points
    ("curve.area", [[[0, 0], [1, 0], [0, 0]]], "ARG"),
    ("curve.signed_area", [[[0, 0], [1, 0, 0], [1, 1]]], "SHAPE"),
    ("curve.signed_area", [[[0, 0], [1, "x"], [1, 1]]], "TYPE"),
    ("curve.signed_area", [SQ, -1e-9], "DOMAIN"),
    ("curve.signed_area", [SQ, 1e-9, 0], "ARG"),
    ("curve.is_closed", [5], "TYPE"),
    ("curve.is_closed", [], "ARG"),
    ("curve.closure_error", [SQ, 1e-9], "ARG"),
    ("curve.arc_length", [BIG], "LIMIT"),
    ("curve.bbox", [[[1, 2]]], "ARG"),
    ("curve.orientation", [[[0, 0], [1, 1]]], "ARG"),
    ("curve.self_intersections", [SQ, -1], "DOMAIN"),
    ("curve.is_simple_closed", ["abc"], "TYPE"),
    ("curve.min_segment", [[[0, 0]]], "ARG"),
    ("curve.max_segment", [[[0, 0], [1]]], "SHAPE"),
    ("curve.duplicate_points", [SQ, -0.5], "DOMAIN"),
    ("curve.backtrack_count", [[[0, 0], [1, None]]], "TYPE"),
    ("curve.centroid", [[[0, 0], [1, 1], [2, 2]]], "DEGENERATE"),
    ("curve.centroid", [BOWTIE], "DEGENERATE"),
    ("curve.point_at_fraction", [SQ, 1.5], "DOMAIN"),
    ("curve.point_at_fraction", [SQ, -0.1], "DOMAIN"),
    ("curve.point_at_fraction", [[[1, 1], [1, 1]], 0.5], "DEGENERATE"),
    ("curve.point_at_fraction", [SQ], "ARG"),
    ("curve.audit", [SQ, "x"], "TYPE"),
    ("predicate.point_in_polygon", [[0, 0]], "ARG"),
    ("predicate.point_in_polygon", [[0, 0, 0], SQ], "SHAPE"),
    ("predicate.point_in_polygon", [[0, 0], [[0, 0]]], "ARG"),
    ("predicate.point_on_segment", [[0, 0], [0, 0], [1, 1], -1], "DOMAIN"),
    ("predicate.point_on_segment", [[0, 0], [0, 0]], "ARG"),
    ("predicate.segments_intersect", [[0, 0], [1, 1], [0, 1]], "ARG"),
    ("predicate.segments_intersect", [[0, 0], [1, 1], [0, 1], "d"], "TYPE"),
    ("predicate.point_in_circle", [[0, 0], [0, 0], -1], "DOMAIN"),
    ("predicate.circle_in_circle", [[0, 0], -1, [0, 0], 2], "DOMAIN"),
    ("predicate.circles_intersect", [[0, 0], 1, [0, 0]], "ARG"),
    ("predicate.aabb_intersects", [[[1, 0], [0, 1]], B1], "DOMAIN"),
    ("predicate.aabb_contains", [B1, [[0, 0]]], "SHAPE"),
    ("predicate.point_in_aabb", [[0, 0], 7], "TYPE"),
    ("predicate.polygon_in_polygon", [SQ], "ARG"),
    ("predicate.polygons_intersect", [SQ, [[0, 0]]], "ARG"),
    ("predicate.disjoint", [SQ, BIG], "LIMIT"),
    ("predicate.circle_in_polygon", [[0, 0], -1, SQ], "DOMAIN"),
    ("predicate.circle_polygon_clearance", [[0, 0], 1], "ARG"),
    ("predicate.point_polygon_clearance", [[0, 0], [[0, 0]]], "ARG"),
    ("predicate.segment_circle_intersect", [[0, 0], [1, 0], [0, 0], -2], "DOMAIN"),
    ("predicate.polygon_bbox", [[[0, 0]]], "ARG"),
    ("geo.segment_intersection", [[0, 0], [0, 0], [1, 0], [1, 1]], "DOMAIN"),
    ("geo.line_intersection", [[0, 0], [1, 0], [0, 1], [1, 1]], "DOMAIN"),
    ("geo.line_intersection", [[0, 0], [1, 0], [0, -5e-14], [1, 5e-14]], "DOMAIN"),   # sin 1e-13: parallel
    ("geo.circle_from_3_points", [[0, 0], [1, 1], [2, 2]], "DOMAIN"),
    ("geo.circle_from_3_points", [[0, 0], [1, 1e-13], [2, 0]], "DOMAIN"),           # within relative EPS
]

# ---------------------------------------------------------------- properties


def _rand_poly(rng, n, R=8):
    """Star-shaped (hence simple) integer polygon around the origin."""
    angs = sorted(rng.uniform(0, 2 * math.pi) for _ in range(n))
    pts = []
    for a in angs:
        r = rng.randint(2, R)
        p = [round(r * math.cos(a)), round(r * math.sin(a))]
        if not pts or p != pts[-1]:
            pts.append(p)
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts.pop()
    return pts


def prop_point_in_polygon_exact(run):
    """Integer polygons, integer and half-integer queries (many on edges/vertices)."""
    rng = random.Random(2501)
    out = []
    for _ in range(40):
        poly = _rand_poly(rng, rng.randint(3, 9))
        if len(poly) < 3 or sarea(poly) == 0:
            continue
        for _ in range(12):
            p = [rng.randint(-18, 18) / 2, rng.randint(-18, 18) / 2]
            kind, got = run("predicate.point_in_polygon", [p, poly])
            if (kind, got) != ("ok", pip(p, poly)):
                out.append(f"point_in_polygon({p}, {poly}) -> {got}")
    return out[:5]


def prop_segments_intersect_exact(run):
    """Small-integer segments (collinear / touching common); symmetric under swaps."""
    rng = random.Random(2502)
    out = []
    for _ in range(250):
        a, b, c, d = ([rng.randint(0, 4), rng.randint(0, 4)] for _ in range(4))
        want = seg_x(a, b, c, d)
        for args in ([a, b, c, d], [c, d, a, b], [b, a, d, c]):
            if run("predicate.segments_intersect", args) != ("ok", want):
                out.append(f"segments_intersect{args} != {want}")
        g = run("geo.segment_intersection", [a, b, c, d])
        if a != b and c != d and (g[0] != "ok" or bool(g[1]) != want):
            out.append(f"geo.segment_intersection{[a, b, c, d]} -> {g}, exact intersects={want}")
        if g[0] == "ok":
            for q in g[1]:
                if seg_dist2(q, a, b) > F(1e-24) or seg_dist2(q, c, d) > F(1e-24):
                    out.append(f"geo.segment_intersection{[a, b, c, d]} point {q} not on both segments")
    return out[:5]


def prop_polygons_intersect_exact(run):
    rng = random.Random(2503)
    out = []
    for _ in range(40):
        A = _rand_poly(rng, rng.randint(3, 7), 6)
        B = [[x + rng.randint(-10, 10), y + rng.randint(-10, 10)] for x, y in _rand_poly(rng, rng.randint(3, 7), 6)]
        if len(A) < 3 or len(B) < 3:
            continue
        want = (any(seg_x(*e, *f) for e in poly_edges(A) for f in poly_edges(B))
                or pip(A[0], B) or pip(B[0], A))
        r1 = run("predicate.polygons_intersect", [A, B])
        r2 = run("predicate.disjoint", [A, B])
        if r1 != ("ok", want) or r2 != ("ok", not want):
            out.append(f"polygons_intersect({A}, {B}) -> {r1}, disjoint {r2}, exact {want}")
    return out[:5]


def prop_circles_and_boxes_exact(run):
    rng = random.Random(2504)
    out = []
    for _ in range(120):
        c1 = [rng.randint(-5, 5), rng.randint(-5, 5)]
        c2 = [rng.randint(-5, 5), rng.randint(-5, 5)]
        r1, r2 = rng.randint(0, 6), rng.randint(0, 6)
        for op, args, want in [("predicate.point_in_circle", [c1, c2, r2], PIC(c1, c2, r2)),
                               ("predicate.circle_in_circle", [c1, r1, c2, r2], CIC(c1, r1, c2, r2)),
                               ("predicate.circles_intersect", [c1, r1, c2, r2], CX(c1, r1, c2, r2))]:
            if run(op, args) != ("ok", want):
                out.append(f"{op}{args} != {want}")
        lo1 = [rng.randint(-4, 2), rng.randint(-4, 2)]
        hi1 = [lo1[0] + rng.randint(0, 4), lo1[1] + rng.randint(0, 4)]
        lo2 = [rng.randint(-4, 2), rng.randint(-4, 2)]
        hi2 = [lo2[0] + rng.randint(0, 4), lo2[1] + rng.randint(0, 4)]
        inter = all(lo1[k] <= hi2[k] and lo2[k] <= hi1[k] for k in range(2))
        cont = all(lo1[k] <= lo2[k] and hi2[k] <= hi1[k] for k in range(2))
        pin = all(lo1[k] <= c1[k] <= hi1[k] for k in range(2))
        for op, args, want in [("predicate.aabb_intersects", [[lo1, hi1], [lo2, hi2]], inter),
                               ("predicate.aabb_contains", [[lo1, hi1], [lo2, hi2]], cont),
                               ("predicate.point_in_aabb", [c1, [lo1, hi1]], pin)]:
            if run(op, args) != ("ok", want):
                out.append(f"{op}{args} != {want}")
    return out[:5]


def prop_curve_exact_integer(run):
    """Area, orientation, centroid, self-intersections on integer polylines; the
    shoelace is exact for integers, and stays so under a 2^20 integer shift."""
    rng = random.Random(2505)
    out = []
    for _ in range(30):
        poly = _rand_poly(rng, rng.randint(3, 8))
        if len(poly) < 3:
            continue
        A = sarea(poly)
        want_o = "ccw" if A > 0 else "cw" if A < 0 else "degenerate"
        shift = [[x + 2 ** 20, y - 2 ** 20] for x, y in poly]
        for pts in (poly, shift, poly + [poly[0]]):
            if run("curve.signed_area", [pts]) != ("ok", float(A)):
                out.append(f"signed_area({pts}) != {float(A)}")
            if run("curve.orientation", [pts]) != ("ok", want_o):
                out.append(f"orientation({pts}) != {want_o}")
        if run("curve.orientation", [poly[::-1]]) != ("ok", {"ccw": "cw", "cw": "ccw"}.get(want_o, want_o)):
            out.append(f"orientation(reversed {poly}) not flipped")
        if A != 0:
            k, g = run("curve.centroid", [poly])
            w = centroid(poly)
            if k != "ok" or any(abs(g[i] - w[i]) > 1e-13 for i in range(2)):
                out.append(f"centroid({poly}) -> {g}, want {w}")
        wild = [[rng.randint(0, 5), rng.randint(0, 5)] for _ in range(rng.randint(3, 7))]
        if rng.random() < 0.5:
            wild.append(list(wild[0]))
        if run("curve.self_intersections", [wild]) != ("ok", self_x(wild)):
            out.append(f"self_intersections({wild}) != {self_x(wild)}")
    return out[:5]


def prop_clearance_consistent(run):
    """Sign of point_polygon_clearance agrees with point_in_polygon (0 on the
    boundary) and |value| is the exact boundary distance."""
    rng = random.Random(2506)
    out = []
    for _ in range(25):
        poly = _rand_poly(rng, rng.randint(3, 8))
        if len(poly) < 3 or sarea(poly) == 0:
            continue
        for _ in range(6):
            p = [rng.randint(-20, 20) / 2, rng.randint(-20, 20) / 2]
            inside = pip(p, poly)
            d = bdist(p, poly)
            want = d if inside else -d
            k, g = run("predicate.point_polygon_clearance", [p, poly])
            if k != "ok" or abs(g - want) > 1e-14 * max(1.0, d):
                out.append(f"point_polygon_clearance({p}, {poly}) -> {g}, want {want}")
            r = rng.randint(0, 3) / 2
            k, g = run("predicate.circle_polygon_clearance", [p, r, poly])
            want = (d - r) if inside else -(d + r)
            if k != "ok" or abs(g - want) > 1e-14 * max(1.0, d + r):
                out.append(f"circle_polygon_clearance({p}, {r}, {poly}) -> {g}, want {want}")
    return out[:5]


def prop_convex_hull_integer(run):
    """With small integer points the float turn test is exact: hull == exact hull."""
    rng = random.Random(2507)
    out = []
    for _ in range(40):
        ps = [[rng.randint(0, 6), rng.randint(0, 6)] for _ in range(rng.randint(1, 12))]
        k, g = run("geo.convex_hull", [ps])
        if (k, g) != ("ok", exact_hull(ps)):
            out.append(f"convex_hull({ps}) -> {g}, want {exact_hull(ps)}")
    return out[:5]


PROPERTIES = [prop_point_in_polygon_exact, prop_segments_intersect_exact, prop_polygons_intersect_exact,
              prop_circles_and_boxes_exact, prop_curve_exact_integer, prop_clearance_consistent,
              prop_convex_hull_integer]

# ---------------------------------------------------------------- KNOWN_DEFECTS
# Confirmed against the binary; NOT part of CASES. (op, args, engine result,
# correct value, explanation)
#
# Cause A (src/curve.rs const EPS = 1e-12, used by cross()/on_segment()/
#   segments_intersect(), orientation_op, centroid_op): an ABSOLUTE threshold on
#   unnormalised cross products / areas (units length^2). It is not scale
#   invariant: features below ~1e-6 are all "collinear" / "degenerate", and at
#   unit scale points ~1e-13 off a line are snapped onto it. Undocumented.
# Cause B (src/curve.rs point_segment_distance): `if d2 <= EPS {dist(p, a)}`
#   - a segment whose squared length is <= 1e-12 (length <= 1e-6) is replaced
#   by its start point.
# Cause C (src/curve.rs signed_area): shoelace on raw coordinates (not relative
#   to a vertex), so x_i*y_j products of ~1e18 cancel catastrophically for a
#   small polygon far from the origin.
# Cause D (src/curve.rs point_in_polygon_raw): the ray-crossing abscissa
#   (pj.x - pi.x)*(p.y - pi.y)/(pj.y - pi.y) + pi.x is rounded relative to the
#   far vertex pi, so a point a few ulps outside an edge with large coordinates
#   is counted inside (the on_segment pre-test does not catch it once
#   |cross| > 1e-12). Not a robust predicate.
# Cause E (src/curve.rs / predicate.rs dist()): sqrt(dx.powi(2) + dy.powi(2))
#   without scaling - underflow to 0 / overflow to inf for representable
#   distances; curve ops do not check results for finiteness, so inf/NaN reach
#   JSON as null instead of NONFINITE.
# Cause F (src/predicate.rs polygon_in_polygon): only vertices and edge
#   midpoints of `inner` are tested, so an inner edge leaving a non-convex
#   outer polygon between its endpoint and midpoint is missed.
# Cause G (src/predicate.rs circle_in_polygon): boundary_distance + 1e-12 >= r
#   (absolute slack) plus Cause A for the centre test.
# Cause H (src/cad_v15.rs convex_hull): float turn sign with `<= 0.0` pops -
#   a true hull vertex 1 ulp off a line is dropped (Kettner et al. failure).
_U = 2.0 ** 20
# Found by this file, fixed in v2.5 and now checked by verify/themes/geometry_fixes.py.
# Kept as the record.
FIXED_IN_V2_5 = [
    ("predicate.segments_intersect", [[0, 0], [1e-6, 1e-6], [5e-7, 4e-7], [5e-7, 3e-7]], ("ok", True), False,
     "Cause A: |cross| = 1e-13 <= 1e-12, and (5e-7, 4e-7) is inside the bbox, so it is 'on' the segment; "
     "its true distance to the line is 7.1e-8 (5% of the segment length)."),
    ("predicate.segments_intersect", [[0, 0], [1, 1], [0.5, 0.5 + 1e-13], [0.5, 1]], ("ok", True), False,
     "Cause A at unit scale: the segment starts 7e-14 above the diagonal (~900 ulps); exact: no contact."),
    ("predicate.point_in_polygon", [[5e-7, 4e-7], [[0, 0], [1e-6, 1e-6], [0, 1e-6]]], ("ok", True), False,
     "Cause A: the point is below the diagonal edge (outside); the edge test snaps it onto the boundary."),
    ("curve.orientation", [[[0, 0], [1e-6, 0], [0, 1e-6]]], ("ok", "degenerate"), "ccw",
     "Cause A: signed area 5e-13 <= 1e-12 absolute; a 1-micrometre triangle is a valid ccw triangle."),
    ("curve.centroid", [[[0, 0], [1e-6, 0], [0, 1e-6]]], ("err", "DEGENERATE"), [1e-6 / 3, 1e-6 / 3],
     "Cause A: |area| <= 1e-12 absolute -> DEGENERATE."),
    ("curve.signed_area", [[[2.0 ** 30, 2.0 ** 30], [2.0 ** 30 + 2 ** -10, 2.0 ** 30],
                            [2.0 ** 30 + 2 ** -10, 2.0 ** 30 + 2 ** -10], [2.0 ** 30, 2.0 ** 30 + 2 ** -10]]],
     ("ok", 0.0), 2.0 ** -20,
     "Cause C: exact square of side 2^-10 at offset 2^30 (all coordinates exact); terms ~1.15e18 cancel."),
    ("curve.orientation", [[[2.0 ** 30, 2.0 ** 30], [2.0 ** 30 + 2 ** -10, 2.0 ** 30],
                            [2.0 ** 30 + 2 ** -10, 2.0 ** 30 + 2 ** -10], [2.0 ** 30, 2.0 ** 30 + 2 ** -10]]],
     ("ok", "degenerate"), "ccw", "Cause C (then A): same square."),
    ("predicate.point_on_segment", [[1e-6, 0], [0, 0], [1e-6, 0]], ("ok", False), True,
     "Cause B: the query is the segment's end point b; the 1e-6 segment is treated as the point a."),
    ("predicate.segment_circle_intersect", [[0, 0], [1e-6, 0], [1e-6, 0], 1e-7], ("ok", False), True,
     "Cause B: the centre lies on the segment (distance 0)."),
    ("predicate.circle_in_polygon", [[5e-13, 5e-13], 1e-12, [[0, 0], [1e-12, 0], [1e-12, 1e-12], [0, 1e-12]]],
     ("ok", True), False,
     "Cause G: a circle of radius 1e-12 in a 1e-12 square (boundary distance 5e-13) sticks out by 5e-13."),
    ("predicate.polygon_in_polygon", [[[1, 5], [9, 5], [9, 6], [1, 6]],
                                      [[0, 0], [10, 0], [10, 10], [7, 10], [7, 3], [6, 3], [6, 10], [0, 10]]],
     ("ok", True), False,
     "Cause F: outer has a slot x in (6, 7), y > 3; the inner rectangle crosses it (shapely: within = False) "
     "but all its vertices and edge midpoints are inside."),
    ("predicate.point_in_polygon", [[0.5 * _U, 0.5 * _U + 2.0 ** -32], [[0, 0], [24 * _U, 24 * _U], [24 * _U, 0]]],
     ("ok", True), False,
     "Cause D: the point is 2^-32 above the edge y = x (2 ulps at 5e5), outside the triangle y <= x."),
    ("curve.arc_length", [[[0, 0], [1e200, 0], [2e200, 0]]], ("ok", None), 2e200,
     "Cause E: (1e200)^2 overflows; length null."),
    ("curve.closure_error", [[[0, 0], [1e-200, 1e-200]]], ("ok", 0.0), fsqrt(d2([0, 0], [1e-200, 1e-200])),
     "Cause E: squares underflow to 0."),
    ("predicate.point_in_circle", [[1e300, 0], [0, 0], 1e300], ("ok", False), True,
     "Cause E: distance overflows to inf; the point is on the circle (boundary counts)."),
    ("curve.centroid", [[[0, 0], [1e300, 0], [0, 1e300]]], ("ok", [None, None]), [1e300 / 3, 1e300 / 3],
     "Cause E: shoelace products overflow; centroid emitted as [null, null] instead of a value or NONFINITE."),
    ("geo.convex_hull", [[[4.250698990413898, 4.250698990413897], [15.138189829907995, 15.138189829907995],
                          [21.671161556139637, 21.671161556139637]]],
     ("ok", [[4.250698990413898, 4.250698990413897], [21.671161556139637, 21.671161556139637]]),
     [[4.250698990413898, 4.250698990413897], [21.671161556139637, 21.671161556139637],
      [15.138189829907995, 15.138189829907995]],
     "Cause H: the first point is 1 ulp below y = x, so the three points form a (thin) ccw triangle; the float "
     "turn evaluates to <= 0 and the middle vertex is dropped, leaving an input point outside the hull."),
    ("predicate.point_in_circle", [[0.6, 0.8], [0, 0], 1], ("ok", True), False,
     "Rounding level (Cause E family, minor): the binary 0.6, 0.8 give d^2 = 1 + 4.4e-17 exactly, so the "
     "point is outside the unit circle; the float d rounds to 1.0. An exact predicate would compare "
     "dx^2 + dy^2 with r^2 exactly. Listed for completeness; a sub-ulp disagreement."),
]
