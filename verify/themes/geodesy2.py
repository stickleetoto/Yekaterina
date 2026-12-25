"""Theme v2.19 Geodesy 2 - geodesics on WGS84, Universal Polar Stereographic, MGRS (6 operations).

Written from CONTRACT.md alone, before the engine code was seen; nothing here comes from the engine.

Geodesics (mpmath, 50 digits, exact binary inputs). With reduced latitude beta, alpha0 the azimuth at the equator and
k = e' cos(alpha0):  s = b int sqrt(1 + k^2 sin^2 t) dt,  lambda = omega - f sin(alpha0) int (2 - f) / (1 + (1 - f)
sqrt(1 + k^2 sin^2 t)) dt.  Both integrands are analytic and pi-periodic, so they are integrated through their Fourier
coefficients, which are computed numerically from 19 sampled values (error below 1e-45). No published series is used
(neither Karney's nor Vincenty's). Direct problem: Newton on s(sigma). Inverse problem: a bracketed root search for the
azimuth at the point farther from the equator, in [0, 180] degrees, plus closed answers on meridians and the equator.
Checked at import: the integrals against elliptic functions and adaptive quadrature; the direct solution against a
Bulirsch-Stoer integration of the geodesic equation in Cartesian coordinates; the inverse against a scan of ALL
geodesics up to one turn (every azimuth, both arrivals, east and west) for seven pairs, six of them near-antipodal, where
several exist (the same scan was run once over every pair of the file: none has a shorter line);
the reduced length against a finite difference; published values (GeographicLib's test table, 20 rows, and others).

UPS: closed polar stereographic formula. UTM for MGRS: the transverse Mercator projection as the analytic continuation of
the meridian arc, with Fourier coefficients of the rectifying latitude computed numerically (order 16, 1e-40); checked
at import against a complex Newton solution and a complex quadrature of the meridian arc, which use no series at all.
MGRS letters: NGA.STND.0037 (Universal Grids and Grid Reference Systems, 2014) figures B-1, B-2, B-3 read by eye; the
tables below reproduce its panels, and its examples 45SXT4791 and YXK3543 are cases (see the note at 18SUJ).

Tolerances (contract): inverse distance 2e-8 m; azimuths 1e-12 degree + 2e-8 m / |m12| (m12 = reduced length); direct
2e-8 m + 2e-15 s, turned into degrees at the end point; UPS 1e-8 m, scale 1e-14 relative, inverse 1e-13 degree of
latitude; MGRS centre 1e-11 degree, everything else of MGRS exact. An angle that may come back on the other side of
0/360 or +-180 is compared around the circle in prop_angles_round_the_circle instead of CASES.
Azimuths are left out of the value cases, and are judged by following them (prop_follow_the_azimuth), when several
shortest lines exist or when the tolerance exceeds a degree.

Left out on purpose: UTM squares that only touch their band along the equator (38MPF, 38NPE: the corner on latitude 0 is
in band N, so the literal rule and the usual one differ for 38NPE), squares with a corner within 1e-6 degree of a band
limit, tabs and other white space in references, digits = 5.0,
null for an optional argument, the longitude returned at a pole, and points nearer than 1e-5 m to the edge of a
square unless the coordinate is exact by construction (equator, central meridian, pole, polar axes). The zone of
longitude +-180 is only compared with geod.latlon_to_utm (prop_mgrs_agrees_with_utm).
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

import mpmath
from mpmath import mp

DPS = 50
mp.dps = DPS
mpf = mp.mpf
fp = mpmath.fp

CASES = []
ERRORS = []
ANGLES = []            # (op, args, key, wanted, tolerance): compared modulo 360
PAIRS = []             # every inverse request, for the properties

A = mpf(6378137)
F = 1 / mpf("298.257223563")
B = A * (1 - F)
E2 = F * (2 - F)
EP2 = E2 / (1 - E2)
E1 = mp.sqrt(E2)
PI = +mp.pi
D2R = PI / 180


def add(op, args, want, tol=0.0):
    CASES.append((op, args, want, tol))


def wrap180(d):
    """Reduce to (-180, 180]."""
    d = d % 360
    return d - 360 if d > 180 else d


def angle(op, args, key, want, tol, full):
    """An angle: a plain case, or a comparison round the circle when it lies on the seam."""
    want = want % 360 if full else wrap180(want)
    room = min(want, 360 - want) if full else 180 - abs(want)
    if room <= 2 * tol or room == 0:
        ANGLES.append((op, args, key, float(want), tol))
    else:
        add(op, args, {key: float(want)}, tol)


# ==========================================================================
# Integrals along a geodesic
# ==========================================================================


class Tables:
    """Nodes and cosines for the Fourier coefficients of an even, pi-periodic function."""

    def __init__(self, m, n):
        self.m, self.n = m, n                    # n + 1 nodes 0 .. pi/2, coefficients 0 .. n-1
        self.sin2 = [m.sin(m.pi * j / (2 * n)) ** 2 for j in range(n + 1)]
        self.sin2[0], self.sin2[n] = m.mpf(0), m.mpf(1)
        self.rows = [[m.cos(m.pi * j * i / n) * (1 if 0 < j < n else m.mpf(1) / 2) * 2 / n for j in range(n + 1)]
                     for i in range(n)]
        self.f, self.b = m.mpf(F), m.mpf(B)
        self.ep2 = m.mpf(EP2)

    def coefficients(self, values):
        return [self.m.fdot(r, values) for r in self.rows]


MP = Tables(mp, 18)
FP = Tables(fp, 7)


def integral(m, c, s):
    """int_0^s of c0/2 + sum c_n cos(2 n t), by Clenshaw's recurrence."""
    x = 2 * m.cos(2 * s)
    b1 = b2 = m.mpf(0)
    for n in range(len(c) - 1, 0, -1):
        b1, b2 = c[n] / (2 * n) + x * b1 - b2, b1
    return c[0] / 2 * s + b1 * m.sin(2 * s)


class Line:
    """The geodesics with a given alpha0 (cosine >= 0, sine of either sign)."""

    def __init__(self, t, sin0, cos0):
        self.t, self.sin0, self.cos0 = t, sin0, cos0
        self.k2 = t.ep2 * cos0 * cos0
        self.w = [t.m.sqrt(1 + self.k2 * x) for x in t.sin2]
        self.cd = None
        g = 1 - t.f
        self.cl = t.coefficients([(1 + g) / (1 + g * x) for x in self.w])

    def dist(self, s):
        if self.cd is None:
            self.cd = self.t.coefficients(self.w)
        return self.t.b * integral(self.t.m, self.cd, s)

    def lon_part(self, s):
        return self.t.f * self.sin0 * integral(self.t.m, self.cl, s)

    def red(self, s):
        c = self.t.coefficients([x - 1 / x for x in self.w])
        return integral(self.t.m, c, s)


def reduced(m, phi):
    """(sin, cos) of the reduced latitude."""
    s, c = (1 - m.mpf(F)) * m.sin(phi), m.cos(phi)
    h = m.hypot(s, c)
    return s / h, c / h


def arrive(t, sb1, cb1, sb2, cb2, a1, descending=False):
    """From point 1 with azimuth a1 to the parallel of point 2: (line, sigma1, sigma2, lambda12 unrolled, azimuth2)."""
    m = t.m
    sa, ca = (m.sin(a1), m.cos(a1)) if 0 != a1 != m.pi else (m.mpf(0), m.mpf(1 if a1 == 0 else -1))
    sin0, cos0 = sa * cb1, m.sqrt(ca * ca + (sa * sb1) ** 2)
    line = Line(t, sin0, cos0)
    ca2 = m.sqrt(max(m.mpf(0), (ca * cb1) ** 2 + (cb2 - cb1) * (cb2 + cb1))) / cb2
    if descending:
        ca2 = -ca2
    s1, o1 = m.atan2(sb1, ca * cb1), m.atan2(sin0 * sb1, ca * cb1)
    s2, o2 = m.atan2(sb2, ca2 * cb2), m.atan2(sin0 * sb2, ca2 * cb2)
    if a1 == m.pi:
        o1 = -m.pi                                  # southward over the pole
    if s2 < s1:
        s2, o2 = s2 + 2 * m.pi, o2 + 2 * m.pi * (1 if sin0 >= 0 else -1)
    return line, s1, s2, o2 - o1 - line.lon_part(s2) + line.lon_part(s1), m.atan2(sin0 / cb2, ca2)


def bracketed(func, a, b, fa, fb, eps, m):
    """Root of func in [a, b] (Chandrupatla's method: inverse quadratic steps guarded by bisection)."""
    c, fc, t = a, fa, m.mpf(1) / 2
    for _ in range(400):
        x = a + t * (b - a)
        fx = func(x)
        if (fx > 0) == (fa > 0):
            c, fc = a, fa
        else:
            c, b, fc, fb = b, a, fb, fa
        a, fa = x, fx
        xm, fm = (a, fa) if abs(fa) < abs(fb) else (b, fb)
        tol = eps * (abs(xm) + eps)
        if fm == 0 or abs(b - a) <= 2 * tol:
            return xm
        xi, ph = (a - b) / (c - b), (fa - fb) / (fc - fb)
        t = m.mpf(1) / 2
        if ph * ph < xi and (1 - ph) ** 2 < 1 - xi:
            t = fa / (fb - fa) * fc / (fb - fc) + (c - a) / (b - a) * fa / (fc - fa) * fb / (fc - fb)
        tl = tol / abs(b - a)
        t = min(1 - tl, max(tl, t))
    raise AssertionError("no root")


def solve_azimuth(phi1, phi2, lam):
    """phi1 <= 0, |phi2| <= |phi1|, 0 < lam < pi: azimuth at 1 of the shortest geodesic."""
    q = [*reduced(mp, phi1), *reduced(mp, phi2)]
    qf, lf = [float(x) for x in q], float(lam)

    def g(a):
        return arrive(MP, *q, a)[3] - lam

    a0 = bracketed(lambda a: arrive(FP, *qf, a)[3] - lf, 0.0, math.pi, -lf, math.pi - lf, 1e-15, fp)
    x0 = mpf(a0)
    x1 = x0 + mpf("1e-10")
    if x1 >= PI or x0 <= 0:
        x0, x1 = x0 * (1 - mpf("1e-9")), x0
    f0, f1 = g(x0), g(x1)
    for _ in range(9):                             # secant from the double precision root
        if f1 == f0:
            break
        x0, f0, x1 = x1, f1, x1 - f1 * (x1 - x0) / (f1 - f0)
        if not 0 < x1 < PI:
            break
        f1 = g(x1)
        if abs(x1 - x0) < mpf("1e-24") and abs(f1) < mpf("1e-42"):
            return x1
    return bracketed(g, mpf(0), PI, -lam, PI - lam, mpf("1e-46"), mp)


def meridian_arc(phi1, phi2):
    """Length along a meridian from the equator side: s(phi2) - s(phi1)."""
    out = []
    for p in (phi1, phi2):
        sb, cb = reduced(mp, p)
        out.append(MERIDIAN.dist(mp.atan2(sb, cb)))
    return out[1] - out[0]


MERIDIAN = Line(MP, mpf(0), mpf(1))
QUARTER = MERIDIAN.dist(PI / 2)
assert abs(QUARTER - mpf("10001965.729313")) < 1e-5 and abs(QUARTER - B * mp.ellipe(-EP2)) < mpf("1e-37")


def reduced_length(line, s1, s2):
    k2 = line.k2
    sn1, cn1, sn2, cn2 = mp.sin(s1), mp.cos(s1), mp.sin(s2), mp.cos(s2)
    return B * (mp.sqrt(1 + k2 * sn2 ** 2) * cn1 * sn2 - mp.sqrt(1 + k2 * sn1 ** 2) * sn1 * cn2
                - cn1 * cn2 * (line.red(s2) - line.red(s1)))


def inverse(lat1, lon1, lat2, lon2):
    """(distance, azimuth1, azimuth2, m12, several): degrees, shortest geodesic; `several` marks (near) ties."""
    p1, p2 = mpf(lat1), mpf(lat2)
    dl = wrap180(mpf(lon2) - mpf(lon1))
    if p1 == p2 and (dl == 0 or abs(p1) == 90):
        return mpf(0), mpf(0), mpf(0), mpf(0), False
    if abs(p1) == 90 or abs(p2) == 90:
        s = abs(meridian_arc(p1 * D2R, p2 * D2R))
        if abs(p1) == 90 and abs(p2) == 90:
            return s, mpf(0), mpf(0), mpf(0), True
        if abs(p1) == 90:
            a1, a2 = (180 - dl, mpf(180)) if p1 > 0 else (dl, mpf(0))
        else:                                       # arriving at the pole given with longitude lon2 along lon1
            a1, a2 = (mpf(0), dl) if p2 > 0 else (mpf(180), 180 - dl)
        q = (reduced(mp, p1 * D2R), reduced(mp, p2 * D2R))
        s1, s2 = (mp.atan2(*x) for x in q)
        return s, a1 % 360, a2 % 360, abs(reduced_length(MERIDIAN, s1, s2)), False
    east = 1 if dl >= 0 else -1
    lam = abs(dl)
    swap = abs(p1) < abs(p2)
    q1, q2 = (p2, p1) if swap else (p1, p2)
    flip = q1 > 0
    if flip:
        q1, q2 = -q1, -q2
    several = False
    if q1 == 0 and lam <= 180 * (1 - F):
        s, a1, a2 = A * lam * D2R, PI / 2, PI / 2
        s1, s2 = mpf(0), lam * D2R / (1 - F)
        line = Line(MP, mpf(1), mpf(0))
    elif q1 == 0:                                   # sigma12 = pi, the northern one of two mirror images
        def g(x):
            ln = Line(MP, mp.sin(x), mp.cos(x))
            return PI - ln.lon_part(PI) - lam * D2R
        a1 = mpf(0) if lam == 180 else bracketed(g, mpf(0), PI / 2, g(mpf(0)), g(PI / 2), mpf("1e-46"), mp)
        a2 = PI - a1
        line, s1, s2 = Line(MP, mp.sin(a1), mp.cos(a1)), mpf(0), PI
        s = line.dist(PI)
    else:
        if lam == 0 or lam == 180:
            a1 = mpf(0) if lam == 0 else PI
        else:
            a1 = solve_azimuth(q1 * D2R, q2 * D2R, lam * D2R)
        line, s1, s2, got, a2 = arrive(MP, *reduced(mp, q1 * D2R), *reduced(mp, q2 * D2R), a1)
        assert abs(got - lam * D2R) < mpf("1e-40"), (lat1, lon1, lat2, lon2, got - lam * D2R)
        s = line.dist(s2) - line.dist(s1)
        several = abs(q1 + q2) < 1e-11 and a1 > PI / 2 + mpf("1e-9")
        several = several or (0 < 180 - lam < 1e-11 and mp.sin(a1) > 1e-13)
    m12 = reduced_length(line, s1, s2)
    if flip:
        a1, a2 = PI - a1, PI - a2
    if swap:
        a1, a2 = PI - a2, PI - a1
    return s, (east * a1 / D2R) % 360, (east * a2 / D2R) % 360, m12, several


def direct(lat, lon, az, dist):
    """(lat2, lon2, azimuth2) in degrees, mpf."""
    p, l0, a, s = mpf(lat), mpf(lon), mpf(az) % 360, mpf(dist)
    if abs(p) == 90:                                # along the meridian l0 + 180 - az (north) or l0 + az (south)
        l0, a = (l0 + 180 - a, mpf(180)) if p > 0 else (l0 + a, mpf(0))
        sin0, cos0, s1, o1 = mpf(0), mpf(1), mpf(p) * D2R, mpf(0)
        if p > 0:                                   # measure sigma upwards along the opposite meridian
            s1, o1 = PI / 2, PI
    else:
        sb, cb = reduced(mp, p * D2R)
        sa, ca = (mpf(v) for v in {0: (0, 1), 90: (1, 0), 180: (0, -1), 270: (-1, 0)}.get(a, (0, 0)))
        if sa == ca:
            sa, ca = mp.sin(a * D2R), mp.cos(a * D2R)
        sin0, cos0 = sa * cb, mp.hypot(ca, sa * sb)
        s1, o1 = mp.atan2(sb, ca * cb), mp.atan2(sin0 * sb, ca * cb)
        if sin0 == 0:
            o1 = mpf(0) if ca * cb > 0 else PI
    line = Line(MP, sin0, cos0)
    start = line.dist(s1)
    x = s1 + s / (line.cd[0] / 2 * B)
    for _ in range(30):
        d = (line.dist(x) - start - s) / (B * mp.sqrt(1 + line.k2 * mp.sin(x) ** 2))
        x -= d
        if abs(d) < mpf("1e-38"):
            break
    sn, cn = mp.sin(x), mp.cos(x)
    sb2, cb2 = cos0 * sn, mp.hypot(cos0 * cn, sin0)
    o2 = mp.atan2(sin0 * sn, cn)
    lam = o2 - o1 - line.lon_part(x) + line.lon_part(s1)
    return (mp.atan2(sb2, (1 - F) * cb2) / D2R, wrap180(l0 + lam / D2R), (mp.atan2(sin0, cos0 * cn) / D2R) % 360)


def metres_to_degrees(lat):
    """Degrees of latitude and of longitude per metre at a latitude (degrees)."""
    w = math.sqrt(1 - float(E2) * math.sin(math.radians(float(lat))) ** 2)
    c = float(mp.cos(mpf(lat) * D2R))
    m = float(A * (1 - E2)) / w ** 3
    return math.degrees(1 / m), math.degrees(w / (float(A) * c)) if c > 1e-300 else 360.0


def azimuth_tol(m12):
    return 1e-12 + math.degrees(2e-8 / abs(float(m12))) if m12 != 0 else 360.0


# --- self checks ---------------------------------------------------------------------------------------


def _check_integrals():
    for a0 in ("0.03", "0.9", "1.5"):
        ln = Line(MP, mp.sin(mpf(a0)), mp.cos(mpf(a0)))
        for s in (mpf("0.4"), mpf("-2.7"), mpf(9)):
            assert abs(ln.dist(s) - B * mp.ellipe(s, -ln.k2)) < mpf("1e-36")
    ln = Line(MP, mp.sin(mpf("0.3")), mp.cos(mpf("0.3")))
    k2 = ln.k2
    q = mp.quad(lambda t: (2 - F) / (1 + (1 - F) * mp.sqrt(1 + k2 * mp.sin(t) ** 2)), [0, 1, 2, 3])
    assert abs(ln.lon_part(mpf(3)) - F * ln.sin0 * q) < mpf("1e-40")


def ode_direct(lat, lon, az, dist, steps):
    """The geodesic equation r'' = -(v.Hv / |Hr|^2) Hr on x^2/a^2 + y^2/a^2 + z^2/b^2 = 1, extrapolated midpoint rule."""
    p, l, a = mpf(lat) * D2R, mpf(lon) * D2R, mpf(az) * D2R
    n = A / mp.sqrt(1 - E2 * mp.sin(p) ** 2)
    y = [n * mp.cos(p) * mp.cos(l), n * mp.cos(p) * mp.sin(l), n * (1 - E2) * mp.sin(p),
         -mp.sin(p) * mp.cos(l) * mp.cos(a) - mp.sin(l) * mp.sin(a),
         -mp.sin(p) * mp.sin(l) * mp.cos(a) + mp.cos(l) * mp.sin(a), mp.cos(p) * mp.cos(a)]
    y = [v / A for v in y[:3]] + y[3:]
    h3 = 1 / (1 - F) ** 2
    big = mpf(dist) / A / steps

    def deriv(u):
        g = (u[0], u[1], u[2] * h3)
        q = -(u[3] ** 2 + u[4] ** 2 + h3 * u[5] ** 2) / (g[0] ** 2 + g[1] ** 2 + g[2] ** 2)
        return [u[3], u[4], u[5], q * g[0], q * g[1], q * g[2]]

    for _ in range(steps):
        table = []
        for j in range(1, 11):
            k = 2 * j
            h = big / k
            u0, d = y, deriv(y)
            u1 = [v + h * w for v, w in zip(y, d)]
            for _ in range(k - 1):
                d = deriv(u1)
                u0, u1 = u1, [v + 2 * h * w for v, w in zip(u0, d)]
            row = [[(v + w + h * z) / 2 for v, w, z in zip(u0, u1, deriv(u1))]]
            for i, prev in enumerate(table[-1] if table else []):
                r = (mpf(k) / (k - 2 * (i + 1))) ** 2 - 1
                row.append([v + (v - w) / r for v, w in zip(row[-1], prev)])
            table.append(row)
        y = table[-1][-1]
    lat2 = mp.atan2(y[2] * h3, mp.hypot(y[0], y[1]))
    lon2 = mp.atan2(y[1], y[0])
    north = -mp.sin(lat2) * (mp.cos(lon2) * y[3] + mp.sin(lon2) * y[4]) + mp.cos(lat2) * y[5]
    return lat2 / D2R, lon2 / D2R, mp.atan2(mp.cos(lon2) * y[4] - mp.sin(lon2) * y[3], north) / D2R % 360


def _check_direct_by_ode():
    with mp.workdps(30):
        for args, steps in (((40, 10, 30, 9000000), 10), ((-25, -100, 251.5, 3000000), 4)):
            got, want = ode_direct(*args, steps), direct(*args)
            assert max(abs(x - y) for x, y in zip(got, want)) < mpf("1e-18"), (args, got, want)


def every_geodesic(lat1, lon1, lat2, lon2, grid=720):
    """Lengths of all geodesics of less than one turn between the points (double precision scan over the azimuth)."""
    q = [float(x) for p in (lat1, lat2) for x in reduced(mp, mpf(p) * D2R)]
    lam = float(wrap180(mpf(lon2) - mpf(lon1)) * D2R)
    out = []

    def off(a, down):
        r = arrive(FP, *q, a, down)
        d = (r[3] - lam) % (2 * math.pi)
        return (d - 2 * math.pi if d > math.pi else d), r[0].dist(r[2]) - r[0].dist(r[1])

    for down in (False, True):
        xs = [2 * math.pi * (i + 0.5) / grid for i in range(grid + 1)]        # all round, and once over the start
        v = [off(x, down) for x in xs]
        for i in range(grid):
            if (v[i][0] > 0) != (v[i + 1][0] > 0) and abs(v[i][0]) < 1 and abs(v[i + 1][0]) < 1:
                lo, hi = xs[i], xs[i + 1]
                up = v[i][0] > 0
                for _ in range(50):
                    x = (lo + hi) / 2
                    if (off(x, down)[0] > 0) == up:
                        lo = x
                    else:
                        hi = x
                r = off(lo, down)
                if abs(r[0]) < 1e-9:                # a root, not the jump of the arrival point
                    out.append(r[1])
    return sorted(out)


def _check_shortest(pairs, grid=720):
    for pr in pairs:
        s = float(inverse(*pr)[0])
        if abs(pr[0]) < abs(pr[2]):
            pr = (pr[2], pr[3], pr[0], pr[1])       # start at the point farther from the equator: every azimuth arrives
        found = every_geodesic(*pr, grid)
        assert found and abs(found[0] - s) < 1e-5, (pr, s, found)


def _check_reduced_length():
    for args in ((35.60777, -139.44815, -11.17491, -69.95921), (-30, 0, 29.9, 179.8), (10, 0, 10.001, 0.002)):
        s, a1, _, m12, _ = inverse(*args)
        h = mpf("1e-15")
        p = [direct(args[0], args[1], a1 + d, s) for d in (-h, h)]
        w = mp.sqrt(1 - E2 * mp.sin(p[0][0] * D2R) ** 2)
        dn, de = (p[1][0] - p[0][0]) * D2R * A * (1 - E2) / w ** 3, (p[1][1] - p[0][1]) * D2R * A * mp.cos(p[0][0] * D2R) / w
        assert abs(mp.hypot(dn, de) / (2 * h * D2R) / abs(m12) - 1) < mpf("1e-10"), args


# GeographicLib, table of geodesic test cases: lat1 lon1 azi1 lat2 lon2 azi2 s12 m12
PUBLISHED = """
35.60777 -139.44815 111.098748429560326 -11.17491 -69.95921 129.289270889708762 8935244.5604818305 6273170.2055303837
55.52454 106.05087 22.020059880982801 77.03196 197.18234 109.112041110671519 4105086.1713924406 3828869.3344387607
-21.97856 142.59065 -32.44456876433189 41.84138 98.56635 -41.84359951440466 8394328.894657671 6161154.5773110616
-66.99028 112.2363 173.73491240878403 -12.70631 285.90344 2.512956620913668 11150344.2312080241 6289939.5670446687
-17.42761 173.34268 -159.033557661192928 -15.84784 5.93557 -20.787484651536988 16076603.1631180673 3732902.1583877189
32.84994 48.28919 150.492927788121982 -56.28556 202.29132 48.113449399816759 16727068.9438164461 3147838.1910180939
6.96833 52.74123 92.581585386317712 -7.39675 206.17291 90.721692165923907 17102477.2496958388 2772035.6169917581
-50.56724 -16.30485 -105.439679907590164 -33.56571 -94.97412 -47.348547835650331 6455670.5118668696 5409150.7979815838
-58.93002 -8.90775 140.965397902500679 -8.91104 133.13503 19.255429433416599 11756066.0219864627 6151101.2270708536
-68.82867 -74.28391 93.774347763114881 -50.63005 -8.36685 34.65564085411343 3956936.926063544 3708890.9544062657
-10.62672 -32.0898 -86.426713286747751 5.883 -134.31681 -80.473780971034875 11470869.3864563009 6184411.6622659713
-21.76221 166.90563 29.319421206936428 48.72884 213.97627 43.508671946410168 9098627.3986554915 6299240.9166992283
-19.79938 -174.47484 71.167275780171533 -11.99349 -154.35109 65.589099775199228 2319004.8601169389 2267960.8703918325
-11.95887 -116.94513 92.712619830452549 4.57352 7.16501 78.64960934409585 13834722.5801401374 5228093.177931598
-87.85331 85.66836 -65.120313040242748 66.48646 16.09921 -4.888658719272296 17286615.3147144645 2635887.4729110181
1.74708 128.32011 -101.584843631173858 -11.16617 11.87109 -86.325793296437476 12942901.1241347408 5682744.8413270572
-25.72959 -144.90758 -153.647468693117198 -57.70581 -269.17879 -48.343983158876487 9413446.7452453107 6356176.6898881281
-41.22777 122.32875 14.285113402275739 -7.57291 130.37946 10.805303085187369 3812686.035106021 3588703.8812128856
11.01307 138.25278 79.43682622782374 6.62726 247.05981 103.708090215522657 11911190.819018408 6070904.722786735
-29.47124 95.14681 -163.779130441688382 -27.46601 -69.15955 -15.909335945554969 13487015.8381145492 5481428.9945736388
"""
# Published checks of single results (GeographicLib test suite; first row: Karney 2013): value, absolute tolerance
PUBLISHED_INVERSE = [
    ((-30, 0, 29.9, 179.8), ("19989832.827610", 1e-6), ("161.89052473633", 1e-11), ("18.09073724574", 1e-11)),
    ((40.6, -73.8, 49.01666667, 2.55), ("5853226", 0.5), ("53.47022", 5e-6), ("111.59367", 5e-6)),
    ((88.202499451857, 0, -88.202499451857, 179.981022032992859592), ("20003898.214", 1e-3), None, None),
    ((89.262080389218, 0, -89.262080389218, 179.992207982775375662), ("20003925.854", 1e-3), None, None),
    ((89.333123580033, 0, -89.333123580032997687, 179.99295812360148422), ("20003926.881", 1e-3), None, None),
    ((56.320923501171, 0, -56.320923501171, 179.664747671772880215), ("19993558.287", 1e-3), None, None),
    ((52.784459512564, 0, -52.784459512563990912, 179.634407464943777557), ("19991596.095", 1e-3), None, None),
    ((48.522876735459, 0, -48.52287673545898293, 179.599720456223079643), ("19989144.774", 1e-3), None, None),
    ((0, 0, 0, 179), ("19926189", 0.5), ("90", 1e-12), ("90", 1e-12)),
    ((0, 0, 0, 179.5), ("19980862", 0.5), ("55.96650", 5e-6), ("124.03350", 5e-6)),
    ((0, 0, 0, 180), ("20003931", 0.5), ("0", 1e-12), ("180", 1e-12)),
    ((0, 0, 1, 180), ("19893357", 0.5), ("0", 1e-12), ("180", 1e-12)),
    ((5, 0.00000000000001, 10, 180), ("18345191.174332713", 1e-8), ("0.000000000000035", 5e-15), None),
    ((54.1589, 15.3872, 54.1591, 15.3877), ("39.527686385", 5e-9), ("55.723110355", 5e-9), ("55.723515675", 5e-9)),
    ((27.2, 0.0, -27.1, 179.5), ("19974354.765767", 1e-6), ("45.82468716758", 1e-11), ("134.22776532670", 1e-11)),
    ((37.757540000000006, -122.47018, 37.75754, -122.470177), ("0.264", 1e-3), ("89.99999923", 1e-7), ("90.00000106", 1e-7)),
    ((45.0, 0.0, -45.0, 179.572719), ("19987083.007", 1e-3), ("90.00000028", 1e-8), ("90.00000028", 1e-8)),
    ((0, 539, 0, 181), ("222639", 0.5), ("90", 1e-12), ("90", 1e-12)),
]


# ==========================================================================
# geod.geodesic_inverse
# ==========================================================================
INV, DIR = "geod.geodesic_inverse", "geod.geodesic_direct"


def case_inverse(*args):
    args = list(args)
    r = inverse(*args)
    s, a1, a2, m12, several = r
    PAIRS.append((args, r))
    if s == 0:
        add(INV, args, {"distance": 0.0, "azimuth1": 0.0, "azimuth2": 0.0})
        return r
    add(INV, args, {"distance": float(s)}, 2e-8)
    tol = azimuth_tol(m12)
    if not several and tol < 1:
        angle(INV, args, "azimuth1", a1, tol, True)
        angle(INV, args, "azimuth2", a2, tol, True)
    return r


_check_integrals()
_check_direct_by_ode()
_check_reduced_length()

for _row in PUBLISHED.split("\n"):
    if _row:
        _v = _row.split()
        _s, _a1, _a2, _m, _ = case_inverse(*(float(_v[i]) for i in (0, 1, 3, 4)))
        for _got, _want, _t in ((_s, _v[6], 1e-8), (wrap180(_a1), _v[2], 1e-13), (wrap180(_a2), _v[5], 1e-13), (_m, _v[7], 1e-8)):
            assert abs(_got - mpf(_want)) < _t, (_v, _got, _want)
for _args, *_wants in PUBLISHED_INVERSE:
    _r = case_inverse(*_args)
    for _got, _w in zip(_r, _wants):
        assert _w is None or abs(_got - mpf(_w[0])) <= _w[1], (_args, _got, _w)

_rng = random.Random(21901)
_u = _rng.uniform
for _i in range(24):                                # anywhere on the globe
    case_inverse(round(math.degrees(math.asin(_u(-1, 1))), 6), round(_u(-180, 180), 6),
                 round(math.degrees(math.asin(_u(-1, 1))), 6), round(_u(-180, 180), 6))
for _i, _size in enumerate([1e-8, 1e-8, 2e-8, 1e-7, 1e-7, 1e-6, 1e-6, 1e-5, 1e-5, 1e-4, 1e-4, 1e-3, 1e-3, 1e-2, 1e-2, 0.1, 0.1, 1, 1, 5]):
    _la, _lo = round(_u(-80, 80), 5), round(_u(-179, 179), 5)         # 1 mm to 500 km
    case_inverse(_la, _lo, _la + _size * _u(-1, 1), _lo + _size * _u(-1, 1) / math.cos(math.radians(_la)))
for _args in [(45, 10, 45, 10 + 1e-8), (45, 10, 45, 10.001), (0, 0, 0, 1e-8), (0, 0, 1e-8, 0), (0, 0, 1e-8, 1e-8), (-60, 5, -60, 5.5),
              (60, 0, 60, 90), (60, 0, 60, 179), (60, 0, 60, 180), (1e-9, 0, -1e-9, 1), (89.99999, 0, 89.99999, 90),
              (89.99999, 0, 89.99999, 180), (-89.9999999, 20, -89.9999999, 21), (89.9, 0, -89.9, 90), (30, 40, -30, 140),
              (30, 40, -30, 40), (1e-12, 0, 0, 1), (12.5, -3, 12.5, -4)]:
    case_inverse(*_args)
# near the antipode
_ANTI = []
for _i, _size in enumerate([1e-9, 1e-9, 1e-8, 1e-7, 1e-6, 1e-5, 1e-4, 1e-4, 1e-3, 1e-3, 0.01, 0.01, 0.03, 0.05, 0.1, 0.1, 0.2, 0.2, 0.3, 0.3,
                            0.4, 0.5, 0.5, 0.6, 0.7, 0.8, 1, 1]):
    _la, _lo = round(_u(-89, 89), 4), round(_u(-180, 180), 4)
    _ANTI.append((_la, _lo, -_la + _size * _u(-1, 1), wrap180(_lo + 180) + _size * _u(-1, 1)))
_ANTI += [(30, 0, -30, 179.5), (30, 0, -30, 179.4), (30, 0, -30, 179.9999), (30, 0, -30.0001, 179.9999), (30, 0, -29.9999, 180),
          (30, 0, -30.2, 180), (-30, 0, 30, 179.9), (0.5, 0, -0.5, 179.7), (0.1, 0, 0, 179.5), (0, 0, 0.1, 179.5), (0, 0, 0.5, 179.5),
          (0, 0, -0.5, 179.5), (0, 0, 1, 179), (1e-7, 0, 0, 179.6), (-1e-7, 0, 0, 179.6), (0, 0, 1e-6, 179.9), (89.5, 10, -89.4, -170.5),
          (89.999, 10, -89.998, -100), (60, 0, -60, 179.7), (45, 0, -45, 179.57), (45, 0, -45, 179.58), (5, 0, -5, 179.3968)]
_ANTI = [tuple(float(x) for x in t) for t in _ANTI]
for _args in _ANTI:
    case_inverse(*_args)
_check_shortest([_ANTI[i] for i in (3, 14, 23, 28, 37, 40)] + [(20, 30, -50, 100)], 180)
for _la in (90, 60.25, 30, 1e-9, 0.1, 45, -45, -72.5, 89.999999):    # exactly opposite: half a meridian ellipse for all
    _lo = round(_u(-1440, 1440)) / 8 if _la != 45 else -90.0
    _s = case_inverse(_la, _lo, -_la, _lo + 180 if _lo < 0 else _lo - 180)[0]
    assert abs(_s - 2 * QUARTER) < mpf("1e-36")
# both on the equator; the shortest line leaves it above (1 - f) 180 degrees
_LIMIT = float(180 * (1 - F))
for _d in (1, 90, 170, 179, 179.39, _LIMIT - 1e-9, _LIMIT - 1e-5, _LIMIT + 1e-9, _LIMIT + 1e-5, _LIMIT + 1e-3, 179.4, 179.45, 179.6, 179.8,
           179.9, 179.99, 179.999999, 180 - 1e-9, 180):
    case_inverse(0, 0, 0, _d)
for _args in [(0, 10, 0, -169.7), (0, 100, 0, -80), (0, 170, 0, -170), (0, -170, 0, 170), (0, 5, 0, -5), (0, 90, 0, -90.4), (-0.0, 0, 0, 33)]:
    case_inverse(*_args)
# along meridians and over the poles
for _args in [(10, 20, 50, 20), (50, 20, 10, 20), (-70, 20, 70, 20), (0, 0, 90 - 1e-9, 0), (45, 0, 45, 180), (45, 0, 46, 180), (-45, 30, -20, -150),
              (80, 10, 85, -170), (-89, 100, -89, -80), (30, -90, 10, 90), (-30, -90, 10, 90), (30, -90, -10, 90), (30, 180, 40, 180),
              (30, 180, 40, -180), (30, -180, 40, 0), (1e-9, 0, 0, 180), (89.9, 0, 89.8, 180), (55, 12, 55, 192), (-3, 0.5, -3.00001, 0.5)]:
    case_inverse(*_args)
# points at the poles: the azimuth belongs to the meridian given for the pole
for _args in [(90, 0, 0, 0), (90, 0, 45, 90), (90, 30, 10, 100), (90, 100, 10, 30), (90, -170, -30, 170), (90, 540, 60, -10), (-90, 0, 0, 0),
              (-90, 0, 45, 90), (-90, 30, 10, 100), (-90, 170, -30, -170), (0, 0, 90, 0), (45, 90, 90, 0), (10, 100, 90, 30), (10, 30, 90, 100),
              (-30, 170, 90, -170), (0, 0, -90, 0), (45, 90, -90, 0), (10, 30, -90, 100), (-30, 170, -90, -170), (90, 10, 89.9999999, 50),
              (-89.9999999, 33, -90, -20), (90, 0, -90, 0), (90, 10, -90, 75), (-90, -120, 90, 100), (-90, 0, 90, 180)]:
    case_inverse(*_args)
# longitudes over the date line and beyond one turn
for _args in [(10, 179.5, 12, -179.5), (10, -179.5, 12, 179.5), (10, 179.5, 12, 180.5), (10, 540, 12, -540), (10, 539, 12, -539), (10, 361, 12, 0),
              (10, -400, 12, 400), (-33, 360, -33, 1), (10, 180, 11, -179), (10, -180, 11, 179), (10, -540, -10.3, 359.6), (52, 270, 48, -89.999)]:
    case_inverse(*_args)
for _args in [(0, 0, 0, 0), (12.34, 56.78, 12.34, 56.78), (12, 0, 12, 360), (12, -180, 12, 180), (12, 540, 12, -180), (12, 540, 12, -540),
              (0, 180, 0, -180), (90, 0, 90, 123.4), (-90, 10, -90, -170), (90, 5, 90, 5), (-90, 540, -90, -540)]:
    assert case_inverse(*_args)[0] == 0

# ==========================================================================
# geod.geodesic_direct
# ==========================================================================
LINES = []


def case_direct(lat, lon, az, dist):
    args = [lat, lon, az, dist]
    p, l, a2 = direct(*args)
    LINES.append((args, (p, l, a2)))
    metres = 2e-8 + 2e-15 * dist
    dlat, dlon = metres_to_degrees(p)
    tol = metres * dlat
    add(DIR, args, {"lat": float(p)}, tol)
    if metres * dlon < 1:
        angle(DIR, args, "lon", l, metres * dlon, False)
        angle(DIR, args, "azimuth2", a2, 1e-12 + tol * 1.01 + metres * dlon * abs(math.sin(math.radians(p))), True)
    return p, l, a2


_r = case_direct(40, 0, 30, 1e7)                    # Karney 2013
assert abs(_r[0] - mpf("41.79331020506")) < 1e-11 and abs(_r[1] - mpf("137.84490004377")) < 1e-11 and abs(_r[2] - mpf("149.09016931807")) < 1e-11
_r = case_direct(40.63972222, -73.77888889, 53.5, 5850e3)
assert abs(_r[0] - mpf("49.01467")) < 5e-6 and abs(_r[1] - mpf("2.56106")) < 5e-6 and abs(_r[2] - mpf("111.62947")) < 5e-6
_r = case_direct(40, -75, -10, 2e7)
assert abs(_r[0] + 39) < 1 and abs(_r[1] - 105) < 1 and abs(_r[2] - 190) < 1
for _i in range(26):
    case_direct(round(math.degrees(math.asin(_u(-1, 1))), 6), round(_u(-180, 180), 6), round(_u(0, 360), 6),
                round(10 ** _u(-3, 7.3), 4))
for _i in range(16):                                # round the Earth up to 25 times
    case_direct(round(_u(-85, 85), 5), round(_u(-180, 180), 5), round(_u(0, 360), 5), round(10 ** _u(7.5, 9), 1))
for _args in [
        (10, 20, 30, 0), (10, 380, 400, 0), (-10, -540, -90, 0), (0, 0, 90, 1e6), (0, 0, 270, 1e6), (0, 0, 90, 1e9), (0, 170, 90, 5e6),
        (0, 0, 0, 1e6), (0, 0, 180, 1e6), (0, 0, 45, 1e9), (0, 0, 89.9999, 1e9), (0, 0, 1e-9, 1e9), (30, 40, 0, 1e6), (30, 40, 180, 1e6),
        (30, 40, 0, 1e7), (30, 0, 0, 1e7), (30, 40, 180, 1.5e7), (30, 40, 0, 1e9), (-60, 180, 180, 5e6), (-60, 200, 180, 5e6),
        (30, 40, 90, 1e9), (30, 40, 270, 3e6), (89.9999, 0, 90, 1e5), (-89.9999, 0, 90, 1e5), (89, 10, 0.001, 3e5), (5, -170, 280, 2e6),
        (5, 540, 85, 2e6), (5, -540, 85, 2e6), (5, 360, 85, 2e6), (45, 0, -30, 5e6), (45, 0, 330, 5e6), (45, 0, 750, 5e6),
        (45, 0, 1e6 + 0.25, 5e6), (45, 0, -725.5, 5e6), (45, 0, 1e15 + 0.125, 5e6), (45, 0, 1e300, 5e6), (45, 0, -1e300, 5e6),
        (45, 0, 360, 5e6), (45, 0, -180, 5e6), (45, 0, 1e-12, 1e7), (70, 30, 60, 1e-3), (70, 30, 60, 1e-6), (70, 30, 60, 1), (70, 30, 60, 1e9),
        (90, 0, 180, 1e6), (90, 0, 0, 1e6), (90, 30, 100, 1e6), (90, 30, 280, 2.3e7), (90, 30, 100, 1e9), (90, -170, 90, 4e7), (90, 540, 10, 1e3),
        (-90, 0, 0, 1e6), (-90, 0, 180, 1e6), (-90, 30, 100, 1e6), (-90, 30, 280, 2.3e7), (-90, 30, 100, 1e9), (-90, -170, 350, 1e-3),
        (12.5, 33, 123.456, 999999999.5), (-0.0001, 0, 90, 1e9), (1e-300, 0, 90, 1e6)]:
    case_direct(*_args)
case_direct(45, 0, -0.000000000000000003, 1e7)      # azimuth just below 360: the answer must stay in range

# ==========================================================================
# Universal Polar Stereographic
# ==========================================================================
UPF, UPI = "geod.ups_forward", "geod.ups_inverse"
K0P = mpf("0.994")
UPS_C = 2 * A * K0P / mp.sqrt((1 + E1) ** (1 + E1) * (1 - E1) ** (1 - E1))


def ups_radius(p):
    """Distance from the pole in the grid for a latitude p (degrees, towards the pole positive)."""
    if p == 90:
        return mpf(0)
    s = mp.sin(p * D2R)
    return UPS_C * mp.tan((90 - p) * D2R / 2) * ((1 + E1 * s) / (1 - E1 * s)) ** (E1 / 2)


def sincos_deg(d):
    d = d % 360
    if d % 90 == 0:
        return {0: (0, 1), 90: (1, 0), 180: (0, -1), 270: (-1, 0)}[int(d)]
    return mp.sin(d * D2R), mp.cos(d * D2R)


def ups(lat, lon):
    """(hemisphere, easting, northing, scale, convergence), mpf."""
    hem = 1 if lat > 0 else -1
    p, l = abs(mpf(lat)), wrap180(mpf(lon))
    r = ups_radius(p)
    if r == 0:
        return "NS"[hem < 0], mpf(2000000), mpf(2000000), K0P, mpf(0)
    s, c = sincos_deg(l)
    k = r * mp.sqrt(1 - E2 * mp.sin(p * D2R) ** 2) / (A * mp.cos(p * D2R))
    return "NS"[hem < 0], 2000000 + r * s, 2000000 - hem * r * c, k, wrap180(hem * l)


def ups_back(hem, e, n):
    """(lat, lon), mpf."""
    x, y = mpf(e) - 2000000, mpf(n) - 2000000
    if x == 0 and y == 0:
        return mpf(90 if hem == "N" else -90), mpf(0)
    r = mp.hypot(x, y)
    p = 90 - 2 * mp.atan(r / UPS_C) / D2R
    for _ in range(60):                            # fixed point of the stereographic formula, contraction e^2
        s = mp.sin(p * D2R)
        q = 90 - 2 * mp.atan(r / UPS_C * ((1 - E1 * s) / (1 + E1 * s)) ** (E1 / 2)) / D2R
        done = abs(q - p) < mpf("1e-44")
        p = q
        if done:
            break
    assert abs(ups_radius(p) - r) < mpf("1e-34")
    return (p, wrap180(mp.atan2(x, -y) / D2R)) if hem == "N" else (-p, wrap180(mp.atan2(x, y) / D2R))


assert abs(ups(86, 0)[2] - mpf("1555731.570643")) < 1e-6 and ups(86, 0)[1] == 2000000            # GeographicLib test GeoConvert8
assert abs(ups_radius(mpf("81.11451787")) * mp.sqrt(1 - E2 * mp.sin(mpf("81.11451787") * D2R) ** 2)
           / (A * mp.cos(mpf("81.11451787") * D2R)) - 1) < 1e-9                                   # its standard parallel, by NGA


def case_ups(lat, lon):
    args = [lat, lon]
    h, e, n, k, g = ups(lat, lon)
    add(UPF, args, {"hemisphere": h, "easting": float(e), "northing": float(n)}, 1e-8)
    add(UPF, args, {"scale": float(k)}, 1e-14 * float(k))
    if abs(g) == 180:
        add(UPF, args, {"convergence": 180.0}, 0.0)
    else:
        angle(UPF, args, "convergence", g, 1e-12, False)


def case_ups_inverse(hem, e, n):
    args = [hem, e, n]
    p, l = ups_back(*args)
    assert p > 83.5 + 1e-9 if hem == "N" else p < -79.5 - 1e-9
    add(UPI, args, {"lat": float(p)}, 1e-13)
    r = mp.hypot(mpf(e) - 2000000, mpf(n) - 2000000)
    if r == 0:
        add(UPI, args, {"lat": float(p), "lon": 0.0})
    else:
        angle(UPI, args, "lon", l, math.degrees(1.12e-8 / float(r)) + 3e-14, False)


for _args in [(90, 0), (90, 77), (90, -180), (-90, 0), (-90, -123.4), (-90, 540), (86, 0), (86, 90), (86, 180), (86, -180), (86, -90), (86, 45),
              (-86, 0), (-86, 90), (-86, 180), (-86, -180), (-86, -90), (-86, -45), (83.5, 10), (83.5, -170), (-79.5, 10), (-79.5, -170), (84, 30), (-80, 30),
              (89.9999999, 20), (-89.9999999, 20), (90 - 1e-12, 100), (88, 539), (88, -539), (88, 360), (88, 200), (-88, 200), (-88, -200), (81.2 + 5, 33.3),
              (89, 1e-9), (-85, 179.9999999)]:
    case_ups(*_args)
for _i in range(16):
    _la = round(_u(83.5, 90), 6) if _i % 2 else round(_u(-90, -79.5), 6)
    _lo = round(_u(-540, 540), 6)
    case_ups(_la, _lo)
    _h, _e, _n = ups(_la, _lo)[:3]
    case_ups_inverse(_h, round(float(_e), 3), round(float(_n), 3))
for _args in [("N", 2000000, 2000000), ("S", 2000000, 2000000), ("N", 2000000, 1555731.570643), ("N", 2000000, 2300000), ("N", 2300000, 2000000),
              ("N", 1700000, 2000000), ("S", 2000000, 2300000), ("S", 2000000, 1700000), ("S", 2300000, 2000000), ("S", 1700000, 2000000),
              ("N", 2000000.001, 2000000), ("S", 2000000, 1999999.999), ("N", 2500000, 2500000), ("N", 1500000, 1500000), ("S", 2800000, 2800000),
              ("S", 1200000, 2800000), ("N", 1735000, 2243000), ("S", 2173854.98, 2985980.58), ("N", 2700000, 2100000), ("S", 850000, 2050000)]:
    case_ups_inverse(*_args)

# ==========================================================================
# Transverse Mercator (UTM) in high precision
# ==========================================================================
K0 = mpf("0.9996")


def conformal(p):
    """Conformal latitude (also of a complex latitude)."""
    s = mp.sin(p)
    return mp.asin(mp.tanh(mp.atanh(s) - E1 * mp.atanh(E1 * s)))


def from_conformal(chi):
    """Latitude for a real conformal latitude (Newton on the isometric latitude)."""
    if abs(chi) == PI / 2:
        return chi
    psi, p = mp.atanh(mp.sin(chi)), chi
    for _ in range(60):
        s = mp.sin(p)
        d = (mp.atanh(s) - E1 * mp.atanh(E1 * s) - psi) * mp.cos(p) * (1 - E2 * s * s) / (1 - E2)
        p -= d
        if abs(d) < mpf("1e-46"):
            break
    return p


def _rectifying():
    """(quarter meridian / (pi/2), coefficients a_j of mu = chi + sum a_j sin(2 j chi)), by a discrete sine transform."""
    n = 18
    mu = []
    for i in range(1, n):
        p = from_conformal(PI * i / (2 * n))
        sb, cb = reduced(mp, p)
        mu.append(MERIDIAN.dist(mp.atan2(sb, cb)) / QUARTER * PI / 2 - PI * i / (2 * n))
    return QUARTER / (PI / 2), [2 * mp.fsum(v * mp.sin(PI * j * (i + 1) / n) for i, v in enumerate(mu)) / n for j in range(1, 17)]


RECT, ALPHA = _rectifying()
assert abs(ALPHA[-1]) < mpf("1e-38") < abs(ALPHA[8])


def utm_zone(lat, lon):
    lon = wrap180(Fr(lon))
    z = min(int((lon + 180) // 6) + 1, 60)
    if 56 <= lat < 64 and 3 <= lon < 12:
        z = 32
    if 72 <= lat <= 84 and 0 <= lon < 42:
        z = 31 if lon < 9 else 33 if lon < 21 else 35 if lon < 33 else 37
    return z


def bend(z):
    """sum a_j sin(2 j z) for a complex z (Clenshaw)."""
    x, b1, b2 = 2 * mp.cos(2 * z), mpf(0), mpf(0)
    for a in reversed(ALPHA):
        b1, b2 = a + x * b1 - b2, b1
    return b1 * mp.sin(2 * z), x


def utm(lat, lon, zone):
    """(easting, northing), mpf; southern northings with 10,000,000 added."""
    dl = wrap180(mpf(lon) - (6 * zone - 183))
    chi = conformal(mpf(lat) * D2R)
    sl, cl = sincos_deg(dl)
    xi = mp.atan2(mp.sin(chi), mp.cos(chi) * cl)
    eta = mp.atanh(mp.cos(chi) * sl)
    z = mp.mpc(xi, eta)
    z += bend(z)[0]
    return 500000 + K0 * RECT * z.imag, K0 * RECT * z.real + (0 if lat >= 0 else 10 ** 7)


def utm_back(zone, south, e, n):
    """(lat, lon), mpf."""
    w = mp.mpc((mpf(n) - (10 ** 7 if south else 0)) / (K0 * RECT), (mpf(e) - 500000) / (K0 * RECT))
    z = w
    for _ in range(40):
        g, x = bend(z)
        d = (z + g - w) / (1 + ALPHA[0] * x)          # leading part of the derivative: gains five digits a step
        z -= d
        if abs(d) < mpf("1e-42"):
            break
    chi = mp.asin(mp.sin(z.real) / mp.cosh(z.imag))
    lam = mp.atan2(mp.sinh(z.imag), mp.cos(z.real))
    return from_conformal(chi) / D2R, wrap180(lam / D2R + 6 * zone - 183)


def utm_exact(lat, lon, zone):
    """The defining property without any series: k0 times the meridian arc at the complex isometric latitude psi + i lambda."""
    p = mpf(lat) * D2R
    s = mp.sin(p)
    w = mp.mpc(mp.atanh(s) - E1 * mp.atanh(E1 * s), wrap180(mpf(lon) - (6 * zone - 183)) * D2R)
    z = mp.asin(mp.tanh(w))
    for _ in range(60):
        s = mp.sin(z)
        d = (mp.atanh(s) - E1 * mp.atanh(E1 * s) - w) * mp.cos(z) * (1 - E2 * s * s) / (1 - E2)
        z -= d
        if abs(d) < mpf("1e-42"):
            break
    arc = A * (1 - E2) * mp.quad(lambda t: z * (1 - E2 * mp.sin(t * z) ** 2) ** mpf(-1.5), [0, 1])
    return 500000 + K0 * arc.imag, K0 * arc.real + (0 if lat >= 0 else 10 ** 7)


for _args in [(33.3, 44.4, 38), (-79.9, 6.1, 32), (83.9, 8.99, 31), (0.5, -174.01, 1), (60.5, 3.01, 32), (72.1, 33.1, 37)]:
    _x, _y = utm(*_args), utm_exact(*_args)
    assert max(abs(_x[0] - _y[0]), abs(_x[1] - _y[1])) < mpf("1e-30"), _args
    _x = utm_back(_args[2], _args[0] < 0, *_x)
    assert max(abs(_x[0] - _args[0]), abs(_x[1] - _args[1])) < mpf("1e-36")
assert max(abs(utm(33.3, 44.4, 38)[0] - mpf("444140.54")), abs(utm(33.3, 44.4, 38)[1] - mpf("3684706.36"))) < 0.006
assert utm(-1, 3, 31)[0] == 500000 and abs(utm(-1, 3, 31)[1] - 9889470) < 0.5

# ==========================================================================
# MGRS
# ==========================================================================
ENC, DEC = "geod.mgrs_encode", "geod.mgrs_decode"
BANDS = "CDEFGHJKLMNPQRSTUVWX"
COLUMNS = {1: "ABCDEFGH", 2: "JKLMNPQR", 0: "STUVWXYZ"}                       # by zone mod 3, from 100 km (figure B-3)
ROWS = {1: "ABCDEFGHJKLMNPQRSTUV", 0: "FGHJKLMNPQRSTUVABCDE"}                 # by zone mod 2, from 0 km (figure B-3)
POLAR = {"A": ("JKLPQRSTUXYZ", 800), "B": ("ABCFGHJKLPQR", 2000), "Y": ("RSTUXYZ", 1300), "Z": ("ABCFGHJ", 2000)}
POLAR_ROWS = {"S": ("ABCDEFGHJKLMNPQRSTUVWXYZ", 800), "N": ("ABCDEFGHJKLMNP", 1300)}       # figures B-2 and B-1
assert [COLUMNS[z % 3][0] + ROWS[z % 2][0] for z in range(1, 7)] == ["AA", "JF", "SA", "AF", "JA", "SF"]   # bottom left of sets 1-6


def band(lat):
    return "X" if lat >= 72 else BANDS[int((Fr(lat) + 80) // 8)]


def band_limits(b):
    lo = -80 + 8 * BANDS.index(b)
    return lo, 84 if b == "X" else lo + 8


def grid_reference(lat, lon):
    """(prefix, easting, northing, is each exact): the grid the position belongs to."""
    if -80 <= lat <= 84:
        z = utm_zone(lat, lon)
        e, n = utm(lat, lon, z)
        exact = (wrap180(mpf(lon) - (6 * z - 183)) == 0, lat == 0)
        ie, i_n = int(mp.floor(e / 100000)), int(mp.floor(n / 100000))
        name = f"{z:02d}{band(lat)}{COLUMNS[z % 3][ie - 1]}{ROWS[z % 2][i_n % 20]}"
    else:
        h, e, n = ups(lat, lon)[:3]
        letter = ("AB" if h == "S" else "YZ")[e >= 2000000]
        cols, c0 = POLAR[letter]
        rows, r0 = POLAR_ROWS[h]
        exact = (mpf(lon) % 180 == 0 or abs(lat) == 90, mpf(lon) % 180 == 90 or abs(lat) == 90)
        ie, i_n = int(mp.floor(e / 100000)), int(mp.floor(n / 100000))
        name = letter + cols[ie - c0 // 100] + rows[i_n - r0 // 100]
    return name, e, n, exact


def encode(lat, lon, digits=5):
    """The reference; asserts that the position is clear of the edges of its 1 m square (or exact)."""
    name, e, n, exact = grid_reference(lat, lon)
    for v, ex in zip((e, n), exact):
        gap = abs(v - mp.nint(v))
        assert (ex and gap < mpf("1e-30")) or gap >= 1e-5, (lat, lon, v)
    out = name
    for v in (e, n):
        w = int(mp.floor(v + mpf("1e-25"))) % 100000
        out += f"{w // 10 ** (5 - digits):0{digits}d}" if digits else ""
    return out


def clear(lat, lon):
    _, e, n, exact = grid_reference(lat, lon)
    return all(ex or 2e-5 < v - mp.floor(v) < 1 - 2e-5 for v, ex in zip((e, n), exact))


USED = set()


def case_encode(lat, lon, digits=None):
    ref = encode(lat, lon, 5 if digits is None else digits)
    add(ENC, [lat, lon] if digits is None else [lat, lon, digits], ref)
    USED.add(encode(lat, lon, 0))
    return ref


assert case_encode(33.3, 44.4) == "38SMB4414084706" and case_encode(33.3, 44.4, 2) == "38SMB4484"       # GeographicLib
assert case_encode(-79.9, 6.1) == "32CMS4324728161" and case_encode(-79.9, 6.1, 2) == "32CMS4328"
assert encode(86 + 46 / 60, -132.5, 1)[:4] == "YXK3"                                                     # NGA example, by scaling
case_encode(86 + 46 / 60, -132.5)
assert encode(34.25, 88.6, 1) == "45SXT49"
case_encode(34.25, 88.6, 1)
for _args in [(90, 0), (90, 123), (-90, 0), (-90, -45), (0, 3), (0, -177), (0, 9), (0, 4), (45, 3), (-45, 9), (12.5, 105), (85, 0), (85, 180), (85, 90),
              (85, -90), (-85, 0), (-85, 180), (-85, 90), (-85, -90), (-0.0, 100)]:                    # exact on an edge
    case_encode(*_args)
assert encode(90, 0) == "ZAH0000000000" and encode(-90, 0) == "BAN0000000000" and encode(0, 3) == "31NEA0000000000"
for _i, _b in enumerate(BANDS):                      # every band, all column sets and both row offsets, all digit counts
    _lo, _hi = band_limits(_b)
    for _j in range(3):
        while True:
            _z = 1 + (_i * 3 + _j * 7 + _rng.randrange(6) * 6) % 60
            _la, _lo2 = round(_u(_lo + 0.01, _hi - 0.01), 6), round(6 * _z - 183 + _u(-2.9, 2.9), 6)
            if clear(_la, _lo2):
                break
        case_encode(_la, _lo2, (5, None, (_i + _j) % 5)[_j])
for _la, _lo2, _w in [(8, 1, "31P"), (7.999999, 1, "31N"), (-8, 1, "31M"), (-8.000001, 1, "31L"), (72, 1, "31X"), (71.999999, 1, "31W"), (84, 1.5, "31X"),
                      (84, -100.5, "14X"), (80, -100.5, "14X"), (-80, 100.5, "47C"), (-79.999, -100.5, "14C"), (-72, 100.5, "47D"), (-1e-9, 1, "31M"),
                      (1e-9, 1, None), (10, 6, "32P"), (10, 5.999999, "31P"), (10, 0, "31P"), (10, -0.000001, "30P"), (10, 179.999999, "60P"),
                      (10, -179.999999, "01P"), (10, 180.000001, "01P"), (10, 539.5, "60P"), (10, -539.5, "01P"), (10, 366.5, "32P"),
                      (56, 3, "32V"), (60.5, 3.000001, "32V"), (60.5, 2.999999, "31V"), (63.999999, 5, "32V"), (64, 5, "31W"), (55.999999, 5, "31U"),
                      (60.5, 11.999, "32V"), (60.5, 12, "33V"), (60.5, 363.5, "32V"), (72, 6.5, "31X"), (75, 8.999999, "31X"), (75, 9, "33X"),
                      (75, 20.999, "33X"), (75, 21, "35X"), (75, 32.999, "35X"), (75, 33, "37X"), (75, 41.999, "37X"), (75, 42, "38X"), (84, 9.5, "33X"),
                      (71.999, 6.5, "32W"), (71.999, 20, "34W"), (71.999, 35, "36W"), (75, -0.001, "30X"), (84, 33.5, "37X"),
                      (84.000001, 1, "Z"), (84.000001, -1, "Y"), (-80.000001, 1, "B"), (-80.000001, -1, "A"), (84.5, 179, "Z"), (84.5, -179, "Y"),
                      (-81, 179, "B"), (-81, -179, "A"), (84.5, 181, "Y"), (-81, 539, "B")]:
    if _w is None or not clear(_la, _lo2):
        assert _w is None or _w in ("31X", "37X"), (_la, _lo2)
        continue
    assert case_encode(_la, _lo2).startswith(_w), (_la, _lo2, _w)
_k = 0
while _k < 36:                                       # polar areas, all four letters
    _la = round(_u(84.01, 89.9), 6) if _k % 2 else round(_u(-89.9, -80.01), 6)
    _lo2 = round(_u(-180, 180), 6)
    if clear(_la, _lo2):
        case_encode(_la, _lo2, (None, 5, _k % 5)[_k % 3])
        _k += 1
# truncated, never rounded: 0.99 m or more into the square, and all digits nine
for _z, _s, _e, _n in [(31, False, 448251.996, 5411932.997), (18, False, 399999.99, 4999999.99), (55, True, 699999.995, 5999999.995), (4, False, 599999.9, 199999.9),
                       (20, True, 500000.5, 9999999.9), (33, False, 499999.9995, 1000000.0005)]:
    _la, _lo2 = (float(v) for v in utm_back(_z, _s, _e, _n))
    for _d in range(6):
        _ref = case_encode(_la, _lo2, _d)
        assert _d < 5 or int(_ref[-10:-5]) == int(_e) % 100000 and int(_ref[-5:]) == int(_n) % 100000
for _h, _e, _n in [("N", 2099999.99, 1899999.99), ("S", 1699999.9, 2799999.9), ("N", 1999999.999, 2000000.001), ("S", 1999999.999, 1999999.999)]:
    _la, _lo2 = (float(v) for v in ups_back(_h, _e, _n))
    for _d in (0, 3, 5):
        case_encode(_la, _lo2, _d)
assert {(int(r[:2]) % 3, int(r[:2]) % 2) for r in USED if r[0].isdigit()} == {(i, j) for i in range(3) for j in range(2)}
assert {r[2] for r in USED if r[0].isdigit()} == set(BANDS) and {r[0] for r in USED if not r[0].isdigit()} == set("ABYZ")


def decode(text):
    """The contract's reading of a reference: a dict with exact corner and mpf centre, or None (not a reference).
    Asserts that no doubtful comparison was needed."""
    t = text.replace(" ", "").upper()
    k = 0
    while k < len(t) and t[k] in "0123456789":
        k += 1
    zone, rest = t[:k], t[k:]
    if len(zone) > 2 or len(rest) < 3 or not all("A" <= c <= "Z" for c in rest[:3]):
        return None
    b, col, row, num = rest[0], rest[1], rest[2], rest[3:]
    if len(num) > 10 or len(num) % 2 or not all(c in "0123456789" for c in num):
        return None
    d = len(num) // 2
    size = 10 ** (5 - d)
    de, dn = (int(num[:d]) * size, int(num[d:]) * size) if d else (0, 0)
    if not zone:
        if b not in POLAR or col not in POLAR[b][0]:
            return None
        h = "S" if b in "AB" else "N"
        if row not in POLAR_ROWS[h][0]:
            return None
        e = 1000 * POLAR[b][1] + 100000 * POLAR[b][0].index(col) + de
        n = 1000 * POLAR_ROWS[h][1] + 100000 * POLAR_ROWS[h][0].index(row) + dn
        near = [max(lo - 2000000, 0, 2000000 - lo - size) for lo in (e, n)]
        margin = ups_radius(mpf(84 if h == "N" else 80)) - math.hypot(*near)
        assert abs(margin) > 0.1, text
        if margin < 0:
            return None
        lat, lon = ups_back(h, e + mpf(size) / 2, n + mpf(size) / 2)
        return {"zone": 0, "hemisphere": h, "easting": e, "northing": n, "size": size, "lat": lat, "lon": lon}
    z = int(zone)
    if not 1 <= z <= 60 or b not in BANDS or (b == "X" and z in (32, 34, 36)):
        return None
    if col not in COLUMNS[z % 3] or row not in ROWS[z % 2]:
        return None
    e = 100000 * (1 + COLUMNS[z % 3].index(col)) + de
    south = b < "N"
    lo, hi = band_limits(b)
    found = []
    for turn in range(5):
        n = 2000000 * turn + 100000 * ROWS[z % 2].index(row) + dn
        if south and n + size > 10000000 or not south and n + size > 9500000:
            continue
        lats = [utm_back(z, south, x, y)[0] for x in (e, e + size) for y in (n, n + size)]
        for v in lats:                               # latitude 0 is exact and belongs to band N
            assert v == 0 or min(abs(v - lo), abs(v - hi)) > 1e-6 or abs(v) < 1e-30, (text, float(v))
        inside = [lo <= v < hi or (b == "X" and v == hi) for v in lats if abs(v) > 1e-30]
        inside += [b == "N" for v in lats if abs(v) <= 1e-30]
        if any(inside):
            found.append(n)
        else:
            assert not (min(lats) < lo and max(lats) > hi), text
    if not found:
        return None
    assert len(found) == 1, text
    lat, lon = utm_back(z, south, e + mpf(size) / 2, found[0] + mpf(size) / 2)
    return {"zone": z, "hemisphere": "S" if south else "N", "easting": e, "northing": found[0], "size": size, "lat": lat, "lon": lon}


def case_decode(text):
    r = decode(text)
    assert r is not None, text
    add(DEC, [text], {k: r[k] for k in ("zone", "hemisphere", "easting", "northing", "size")})
    add(DEC, [text], {"lat": float(r["lat"])}, 1e-11)
    angle(DEC, [text], "lon", r["lon"], 1e-11, False)
    return r


_r = case_decode("38SMB4488")                       # GeographicLib documentation: corner and centre
assert (_r["easting"], _r["northing"], _r["size"]) == (444000, 3688000, 1000)
assert abs(_r["lat"] - mpf("33.33424")) < 5e-6 and abs(_r["lon"] - mpf("44.40363")) < 5e-6
_r = case_decode("38smb")
assert abs(_r["lat"] - (32 + mpf(59) / 60 + mpf("14.1") / 3600)) < 2e-5 and abs(_r["lon"] - (44 + mpf(27) / 60 + mpf("53.4") / 3600)) < 2e-5
_r = case_decode("BKH41")
assert (_r["hemisphere"], _r["easting"], _r["northing"]) == ("S", 2740000, 1510000)
_r = case_decode("YXK3543")                         # NGA.STND.0037, appendix B
assert (_r["hemisphere"], _r["easting"], _r["northing"]) == ("N", 1735000, 2243000)
_r = case_decode("45SXT4791")
assert (_r["zone"], _r["easting"], _r["northing"]) == (45, 647000, 3791000)
# The running example of NGA.STND.0037 section 3-4, "18SUU8362601432" (Washington), has the row letter of the legacy scheme
# (its appendix C: shifted by ten letters, NAD 27); in the WGS84 scheme of figure B-3 it is J, and 18SUU is 30 degrees
# north, outside band S. So the WGS84 spelling is a value case and the printed one is among the errors.
for _t in ("18SUJ", "18SUJ80", "18SUJ8301", "18SUJ836014", "18SUJ83620143", "18SUJ8362601432"):
    case_decode(_t)
for _t in ("04QFJ1234567890", "4QFJ1234567890", "4qfj1234567890", " 4 Q F J 1 2 3 4 5 6 7 8 9 0 ", "0 4QFJ 12345 67890", "04qFj", "4QFJ12",
           "31CEM6066227959", "32CMS4324728161", "38NNF0000000063", "ZAH0000000000", "BAN0000000000", "ZAH", "YZG", "BAN", "AZM", "zah 99999 99999",
           "YZG99999 99999", "AZN0000000000", "31NEA0000000000", "31MEV9999999999", "31NEA", "31MEV", "01NAA", "01NAA0000", "01NBA5555", "60NZF9999",
           "60NZF", "38VLS", "38WLS", "38WMS", "31XEN", "33XVG", "35XMG", "37XDG", "32VKM", "31VEH", "01CDM", "31SEA", "31CEA", "31XEA", "14CNS", "ARG5555", "BQS", "YRH", "ZJG", "ZGM",
           "AKN", "BRN0000", "BAA9999"):
    case_decode(_t)
for _i, _ref in enumerate(sorted(USED)):             # one square of every kind that the encoder cases met
    _t = _ref + ("", "37", "0469", "123987", "50009999", "0000199999")[_i // 2 % 6]
    if _i % 2 == 0 and decode(_t):                   # (a small square may lie outside the band)
        case_decode(_t)

# ==========================================================================
# ERRORS
# ==========================================================================
GOOD = {INV: [10, 20, 30, 40], DIR: [10, 20, 30, 1e6], UPF: [85, 10], UPI: ["N", 2100000, 2100000], ENC: [10, 20, 5], DEC: ["04QFJ1234567890"]}


def bad(op, pos, value, code):
    args = list(GOOD[op])
    args[pos] = value
    ERRORS.append((op, args, code))


for _op, _good in GOOD.items():
    ERRORS.append((_op, [], "ARG"))
    ERRORS.append((_op, _good + [1], "ARG"))
    if len(_good) > 1:
        ERRORS.append((_op, _good[:1], "ARG"))
    for _i, _v in enumerate(_good):
        for _x in ((None, True, 5, ["N"]) if isinstance(_v, str) else (True, "5", [5]) if _op == ENC and _i == 2 else (None, False, "5", [5])):
            bad(_op, _i, _x, "TYPE")
for _op, _pos in ((INV, 0), (INV, 2), (DIR, 0), (ENC, 0)):
    for _x in (90.0000001, -90.0000001, 1e300):
        bad(_op, _pos, _x, "DOMAIN")
for _op, _pos in ((INV, 1), (INV, 3), (DIR, 1), (UPF, 1), (ENC, 1)):
    for _x in (540.0000001, -540.0000001, 1e300):
        bad(_op, _pos, _x, "DOMAIN")
for _x in (-1e-9, -1, 1000000000.5, 1e300):
    bad(DIR, 3, _x, "DOMAIN")
for _x in (83.4999999, 0, -79.4999999, 45, 90.0000001, -91):
    bad(UPF, 0, _x, "DOMAIN")
for _x in ("n", "s", "", "North", "N ", "E", "Z"):
    bad(UPI, 0, _x, "DOMAIN")
for _h, _lim in (("N", 83.5), ("S", -79.5)):
    _rad = float(ups_radius(mpf(abs(_lim))))
    for _dx, _dy in ((1, 0), (0, 1), (-1, 0), (0, -1), (0.8, 0.6)):
        ERRORS.append((UPI, [_h, 2000000 + _dx * (_rad + 0.001), 2000000 + _dy * (_rad + 0.001)], "DOMAIN"))
        case_ups_inverse(_h, 2000000 + _dx * (_rad - 0.001), 2000000 + _dy * (_rad - 0.001))
    ERRORS += [(UPI, [_h, 0, 0], "DOMAIN"), (UPI, [_h, 1e300, 2000000], "DOMAIN"), (UPI, [_h, 2000000, -1e9], "DOMAIN")]
for _x in (-1, 6, 100):
    bad(ENC, 2, _x, "DOMAIN")
bad(ENC, 2, 2.5, "TYPE")
MALFORMED = [
    "", " ", "31", "31N", "31NE", "Z", "ZA", "A", "NEA", "N", "1234567890", "garbage", "04QFJ1", "04QFJ123", "04QFJ123456789", "04QFJ12345678901",
    "04QFJ123456789012", "ZAH1", "ZAH123", "ZAH123456789012",                               # incomplete, odd, too long
    "00QFJ1234", "0QFJ1234", "61NAA", "61QAF1234", "99QFJ", "004QFJ1234", "104QFJ1234", "-4QFJ1234", "+4QFJ1234", "4.0QFJ1234",   # zone
    "31IEA", "31OEA", "31AEA", "31BEA", "31YEA", "31ZEA", "1ZAH", "01BAN", "QFJ1234", "NEA1234", "IAA", "OAA",                    # band
    "31NIA", "31NOA", "31NEI", "31NEO", "31NEW", "31NEX", "31NEZ", "32NKW",                                                    # unused letters
    "31NJA", "31NSA", "32NAF", "32NSF", "33NAA", "33NJA", "33NRA", "34NJF", "35NHA", "36NRF",                                  # column of another set
    "32XMG", "34XDG", "36XVG", "32XMG1234", "34XDG55", "36XVG0000000000",                                                    # zones that do not exist in X
    "31NEU", "31PEA", "31SEF", "31SMB1234", "31CEF", "38VMS", "31XES", "04QFA", "31WEA", "18SUU", "18SUU8362601432", "31MEA5555", "31LEV",      # square outside its band
    "ZDH", "ZEH", "ZMH", "ZNH", "ZVH", "ZWH", "ZIH", "ZOH", "ZKH", "ZRH", "YAH", "YJH", "YQH", "YVH", "YWH", "ZAI", "ZAO", "ZAQ", "ZAZ",
    "ADN", "AEN", "AMN", "ANN", "AVN", "AWN", "AHN", "AIN", "BDN", "BSN", "BZN", "BIN", "BAI", "BAO",                        # polar letters
    "ZJP", "ZJA", "YRA", "YRP", "BRZ", "BRA", "AJZ", "AJA", "BBZ1945517770", "AZA0000", "ZAA0000",                          # not poleward of 84 N / 80 S
    "04QFJ12a4", "04QFJ-1234", "04QFJ12.34", "04QFJ12,34", "04-QFJ", "04QFJ/1234", "04QFJ12345E67890", "\uff10\uff14QFJ1234", "04QFJ\u0661\u0662",
    "04QF\u00c91234", "04QFJ1234\u00b0"]
for _t in MALFORMED:
    assert decode(_t) is None, _t
    bad(DEC, 0, _t, "DOMAIN")

# ==========================================================================
# PROPERTIES (fixed seeds)
# ==========================================================================


def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else ("ERR", v)


def _num(*xs):
    return all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in xs)


def _fields(r, *names):
    return isinstance(r, dict) and _num(*(r.get(k) for k in names))


def _circle(x, y):
    return abs(math.remainder(x - y, 360.0))


def _metres(p, q):
    """Distance in metres of two close positions (lat, lon in degrees); right at the poles and over the date line."""
    v = []
    for la, lo in (p, q):
        s, c = mp.sin(mpf(la) * D2R), mp.cos(mpf(la) * D2R)
        n = A / mp.sqrt(1 - E2 * s * s)
        v.append((n * c * mp.cos(mpf(lo) * D2R), n * c * mp.sin(mpf(lo) * D2R), n * (1 - E2) * s))
    return float(mp.sqrt(sum((x - y) ** 2 for x, y in zip(*v))))


def _place(rng):
    return round(math.degrees(math.asin(rng.uniform(-1, 1))), 7), round(rng.uniform(-180, 180), 7)


def prop_angles_round_the_circle(run):
    """Angles whose exact value lies on the seam of their range (0/360 or +-180), and the ranges themselves."""
    out = []
    for op, args, key, want, tol in ANGLES:
        r = _ok(run, op, args)
        if not _fields(r, key) or _circle(r[key], want) > tol:
            out.append(f"{op}{args} {key}: {r}, expected {want} (tol {tol}, modulo 360)")
        elif not (0 <= r[key] < 360 if key.startswith("azimuth") else -180 < r[key] <= 180):
            out.append(f"{op}{args} {key}: {r[key]} outside its range")
    return out


def prop_follow_the_azimuth(run):
    """For every inverse case: azimuths in [0, 360); following azimuth1 for the distance (own high precision solution)
    ends within 4e-8 m of point 2, arriving with azimuth2."""
    out = []
    for args, (s, _, _, m12, _) in PAIRS:
        r = _ok(run, INV, args)
        if not _fields(r, "distance", "azimuth1", "azimuth2"):
            out.append(f"inverse{args}: {r}")
            continue
        d, a1, a2 = r["distance"], r["azimuth1"], r["azimuth2"]
        if not (0 <= a1 < 360 and 0 <= a2 < 360):
            out.append(f"inverse{args}: azimuth out of range {r}")
        if s == 0:
            continue
        p, l, end = direct(args[0], args[1], a1, d)
        gap = _metres((p, l), (args[2], args[3]))
        if gap > 4e-8:
            out.append(f"inverse{args}: following {a1} for {d} m misses point 2 by {gap} m")
        if abs(args[2]) == 90:                      # the azimuth at a pole belongs to the longitude given for it
            m = args[1] if abs(args[0]) != 90 else (args[1] + 180 - a1 if args[0] > 0 else args[1] + a1)
            end = args[3] - m if args[2] > 0 else 180 - (args[3] - m)
        # both azimuths of one line: the end azimuth of the line actually followed
        tol = 2e-12 + math.degrees(8e-8 / min(6e6, max(1e-9, float(s)))) + math.degrees(4e-8 / 6.3e6) * abs(math.tan(math.radians(min(89.9999999, abs(args[2])))))
        if tol < 1 and _circle(a2, float(end)) > tol and abs(args[2]) < 89.9999:
            out.append(f"inverse{args}: azimuth2 {a2}, but the line arrives with {float(end)} (tol {tol})")
        elif abs(args[2]) == 90 and _circle(a2, float(end)) > 1e-11:
            out.append(f"inverse{args}: azimuth2 {a2} at the pole, expected {float(end)}")
    return out


def prop_direct_undoes_inverse(run):
    """geodesic_direct(point 1, azimuth1, distance) of the engine reaches point 2."""
    rng, out = random.Random(21911), []
    for i in range(150):
        p = _place(rng)
        if i % 3 == 0:
            q = (max(-90.0, min(90.0, -p[0] + rng.uniform(-1, 1))), p[1] + 180 + rng.uniform(-1, 1))
        elif i % 3 == 1:
            q = (max(-90.0, min(90.0, p[0] + 10 ** rng.uniform(-8, 0))), p[1] + 10 ** rng.uniform(-8, 0))
        else:
            q = _place(rng)
        r = _ok(run, INV, [*p, *q])
        e = _ok(run, DIR, [*p, r["azimuth1"], r["distance"]]) if _fields(r, "azimuth1", "distance") else r
        if not _fields(e, "lat", "lon", "azimuth2") or _metres((e["lat"], e["lon"]), q) > 1.1e-7:
            out.append(f"direct(inverse) {p} {q}: {r} -> {e}")
    return out


def prop_inverse_reversed_and_turned(run):
    """The way back is as long, with azimuths turned by 180 degrees; a common shift of the longitudes and a mirror in the
    equator do not change the distance."""
    rng, out = random.Random(21912), []
    for _ in range(80):
        (a, b), (c, d) = _place(rng), _place(rng)
        r, back = _ok(run, INV, [a, b, c, d]), _ok(run, INV, [c, d, a, b])
        turned, mirror = _ok(run, INV, [a, b + 256, c, d + 256]), _ok(run, INV, [-a, b, -c, d])
        if not all(_fields(x, "distance", "azimuth1", "azimuth2") for x in (r, back, turned, mirror)):
            out.append(f"inverse {a} {b} {c} {d}: {r} {back} {turned} {mirror}")
            continue
        m = abs(inverse(a, b, c, d)[3])
        tol = 2 * azimuth_tol(m)
        if max(abs(x["distance"] - r["distance"]) for x in (back, turned, mirror)) > 5e-8:
            out.append(f"distances {a} {b} {c} {d}: {r} {back} {turned} {mirror}")
        if _circle(back["azimuth1"], r["azimuth2"] + 180) > tol or _circle(back["azimuth2"], r["azimuth1"] + 180) > tol:
            out.append(f"reversed azimuths {a} {b} {c} {d}: {r} {back}")
        if _circle(mirror["azimuth1"], 180 - r["azimuth1"]) > tol or _circle(mirror["azimuth2"], 180 - r["azimuth2"]) > tol:
            out.append(f"mirrored azimuths {a} {b} {c} {d}: {r} {mirror}")
    return out


def prop_direct_in_two_steps(run):
    """Going s1 and then s2 with the arrival azimuth is going s1 + s2."""
    rng, out = random.Random(21913), []
    for _ in range(80):
        (a, b), az = _place(rng), rng.uniform(0, 360)
        s1, s2 = float(rng.randint(1, 10 ** rng.randint(1, 8))), float(rng.randint(1, 10 ** rng.randint(1, 8)))
        x = _ok(run, DIR, [a, b, az, s1])
        y = _ok(run, DIR, [x["lat"], x["lon"], x["azimuth2"], s2]) if _fields(x, "lat", "lon", "azimuth2") else x
        z = _ok(run, DIR, [a, b, az, s1 + s2])
        if not _fields(y, "lat", "lon") or not _fields(z, "lat", "lon"):
            out.append(f"direct {a} {b} {az} {s1} {s2}: {x} {y} {z}")
        elif abs(x["lat"]) < 89 and _metres((y["lat"], y["lon"]), (z["lat"], z["lon"])) > 4e-7 + 3e-14 * (s1 + s2):
            out.append(f"direct in two steps {a} {b} {az} {s1} {s2}: {y} != {z}")
    return out


def prop_pole_to_pole(run):
    """From pole to pole every meridian is a shortest line: the pair of azimuths belongs to one of them."""
    out = []
    for l1, l2 in ((0, 0), (10, 75), (-120, 100), (179, -179), (540, -540), (33.25, -91.5)):
        for p in (90, -90):
            r = _ok(run, INV, [p, l1, -p, l2])
            total = l1 - l2 if p > 0 else l2 - l1     # (180 - M + l1) + (180 - l2 + M), or (M - l1) + (l2 - M)
            if not _fields(r, "azimuth1", "azimuth2") or _circle(r["azimuth1"] + r["azimuth2"], total) > 1e-11:
                out.append(f"pole to pole {p} {l1} {l2}: {r}")
    return out


def prop_ups_round_trip(run):
    """ups_inverse(ups_forward) gives the point; meridian and parallel stay orthogonal through the scale factor."""
    rng, out = random.Random(21914), []
    for i in range(80):
        la = rng.uniform(83.5, 90) * (1 if i % 2 else -1) if i % 4 < 2 else rng.choice([1, -1]) * (90 - 10 ** rng.uniform(-9, 0.5))
        lo = rng.uniform(-180, 180)
        r = _ok(run, UPF, [la, lo])
        b = _ok(run, UPI, [r["hemisphere"], r["easting"], r["northing"]]) if _fields(r, "easting", "northing") else r
        if not _fields(b, "lat", "lon") or _metres((b["lat"], b["lon"]), (la, lo)) > 3e-8:
            out.append(f"ups {la} {lo}: {r} -> {b}")
    return out


def prop_mgrs_round_trip(run):
    """decode(encode(p, digits)) is the square that contains p; its centre encodes to the same string; fewer digits are a
    truncation of more digits."""
    rng, out = random.Random(21915), []
    for i in range(120):
        la, lo = _place(rng)
        if i % 3 == 0:
            la = rng.choice([1, -1]) * rng.uniform(80, 90)
        full = _ok(run, ENC, [la, lo])
        d = i % 6
        ref = _ok(run, ENC, [la, lo, d])
        if not isinstance(full, str) or not isinstance(ref, str):
            out.append(f"encode {la} {lo}: {full} {ref}")
            continue
        head = len(full) - 10
        if ref != full[:head] + full[head:head + d] + full[head + 5:head + 5 + d]:
            out.append(f"encode {la} {lo}: {ref} is not {full} truncated to {d} digits")
        sq = _ok(run, DEC, [ref])
        if not _fields(sq, "zone", "easting", "northing", "size", "lat", "lon"):
            out.append(f"decode {ref} (from {la} {lo}): {sq}")
            continue
        with mp.workdps(30):
            e, n = grid_reference(la, lo)[1:3]
        if not (-1e-8 <= e - sq["easting"] <= sq["size"] + 1e-8 and -1e-8 <= n - sq["northing"] <= sq["size"] + 1e-8):
            out.append(f"decode {ref}: {sq} does not contain {la} {lo}")
        if d >= 4:                                  # a large square may have its centre in another zone, band or area
            again = _ok(run, ENC, [sq["lat"], sq["lon"], d])
            if again != ref and grid_reference(sq["lat"], sq["lon"])[0] == ref[:len(ref) - 2 * d]:
                out.append(f"encode(centre of {ref}) = {again}")
    return out


def prop_mgrs_agrees_with_utm(run):
    """Zone, 100 km letters and digits agree with geod.latlon_to_utm, also at longitude +-180."""
    rng, out = random.Random(21916), []
    pts = [(rng.uniform(-80, 84), rng.uniform(-180, 180)) for _ in range(60)]
    pts += [(la, lo) for la in (-79.3, -33.3, 0.3, 12.3, 60.3, 83.3) for lo in (180, -180, 540, -540)]
    for la, lo in pts:
        r, u = _ok(run, ENC, [la, lo]), _ok(run, "geod.latlon_to_utm", [la, lo])
        if not isinstance(r, str) or not _fields(u, "zone", "easting", "northing"):
            out.append(f"{la} {lo}: {r} {u}")
            continue
        z, e, n = u["zone"], u["easting"], u["northing"]
        if min(abs(v - round(v)) for v in (e, n)) < 2e-3:      # latlon_to_utm promises 1 mm
            continue
        want = f"{z:02d}{band(la)}{COLUMNS[z % 3][int(e // 100000) - 1]}{ROWS[z % 2][int(n // 100000) % 20]}{int(e) % 100000:05d}{int(n) % 100000:05d}"
        if r != want:
            out.append(f"mgrs {la} {lo}: {r}, from UTM {want}")
    return out


PROPERTIES = [prop_angles_round_the_circle, prop_follow_the_azimuth, prop_direct_undoes_inverse, prop_inverse_reversed_and_turned,
              prop_direct_in_two_steps, prop_pole_to_pole, prop_ups_round_trip, prop_mgrs_round_trip, prop_mgrs_agrees_with_utm]
