"""Theme v2.19 Colour 2 - LCh, XYZ <-> sRGB, CIE L*u*v*, CMC l:c difference (7 operations).

Written from CONTRACT.md alone, before the engine code was seen; nothing here comes from the engine.

References: mpmath at 60 digits on the exact binary inputs. The sRGB matrix and its inverse are exact fractions (the
inverse is multiplied back at import); epsilon = 216/24389 and kappa = 24389/27 are the exact CIE constants. Checks at
import: every inverse pair is composed back to 1e-45; the hue difference of delta_e_cmc is computed twice (from
da^2 + db^2 - dC^2 and as 2 sqrt(C1 C2) sin(dh / 2)); published CMC values from the test suite of the colour-science
library (six values, 8 to 15 digits) are reproduced and are cases themselves.

Tolerances (contract): 1e-12 relative; 1e-12 absolute for a component that cancels (below 1 % of the sum S of the
absolute values of its terms); delta_e_cmc 1e-11 relative. One addition, the rounding error that no double arithmetic can
avoid: at least 4 ulp of S, carried through the slope of what follows. It matters for sRGB channels out of XYZ, where the
matrix rows cancel for saturated colours and the slope is 3294.6 levels per unit in the dark (up to 2e-11 of a level), and
for luv_to_xyz with v' near 0. A value case has one tolerance for its three components, the largest;
prop_each_component compares every component of the same cases with its own.

Left out on purpose: the exact edges of the transfer functions and the hues 164 and 345 of T (rounding decides; the nearest
cases stay 1e-6 or more away), channels exactly half a level out of range, a hue that rounds to 360 (its range is
checked in prop_lch_round_trip), null for an optional argument, magnitudes whose squares leave the double range (except
for C = hypot(a, b)), and differences below 1e-6 in delta_e_cmc.
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

from mpmath import mp

DPS = 60
mp.dps = DPS
mpf = mp.mpf

CASES = []
ERRORS = []
COMPONENTS = []        # (op, args, wanted triple, tolerance of each component)

D2R = mp.pi / 180
ULP4 = 2.0 ** -50


def Q(x):
    """Exact value of a fraction, an int or a double as an mpmath number."""
    x = Fr(x)
    return mpf(x.numerator) / x.denominator


def add(op, args, want, tol=0.0):
    CASES.append((op, args, want, tol))


def tolerance(value, size, slope=1.0):
    """The contract's tolerance for a value whose terms have the absolute sum `size` (before a factor `slope`)."""
    v, s = abs(float(value)), float(size) * float(slope)
    t = max(1e-12 * v, ULP4 * s)
    return max(t, 1e-12) if 0 <= v < 0.01 * s else t


def triple(op, args, want, tols):
    want = [float(x) for x in want]
    assert all(math.isfinite(x) for x in want + tols), (op, args, want)
    add(op, args, want, max(tols))
    if max(tols) > 0:
        COMPONENTS.append((op, args, want, tols))


_rng = random.Random(21950)
_u = _rng.uniform

# ==========================================================================
# color.lab_to_lch, color.lch_to_lab
# ==========================================================================
TO_LCH, TO_LAB = "color.lab_to_lch", "color.lch_to_lab"


def lch(lab):
    a, b = Q(lab[1]), Q(lab[2])
    h = mp.atan2(b, a) / D2R if a or b else mpf(0)
    return Q(lab[0]), mp.sqrt(a * a + b * b), h if h >= 0 else h + 360


def lab(c):
    h = Fr(c[2]) % 360
    s, k = {0: (0, 1), 90: (1, 0), 180: (0, -1), 270: (-1, 0)}.get(h, (None, None))
    if s is None:
        s, k = mp.sin(Q(h) * D2R), mp.cos(Q(h) * D2R)
    return Q(c[0]), Q(c[1]) * k, Q(c[1]) * s


def case_lch(v):
    w = lch(v)
    assert float(w[2]) < 360
    if w[1] > 0 and w[1] < mpf("1e100"):
        assert max(abs(x - y) for x, y in zip(lab_mp(w), map(Q, v))) < mpf("1e-45") * max(1, w[1]), v
    triple(TO_LCH, [v], w, [0.0 if x == 0 else 1e-12 * abs(float(x)) for x in w])


def lab_mp(w):
    return w[0], w[1] * mp.cos(w[2] * D2R), w[1] * mp.sin(w[2] * D2R)


def case_lab(v):
    w = lab(v)
    triple(TO_LAB, [v], w, [1e-12 * abs(float(w[0]))] + [tolerance(x, v[1]) for x in w[1:]])


for _v in [[50, 0, 0], [0, 0, 0], [50, 30, 0], [50, 0, 30], [50, -30, 0], [50, 0, -30], [50, 30, 30], [50, -30, 30], [50, -30, -30], [50, 30, -30],
           [100, 3, 4], [-5, 5, 12], [250.5, -8, 15], [50, -0.0, 0.0], [50, 1e-9, 0], [50, 0, -1e-9], [50, 1e-9, 1e-9], [50, 100, 1e-8], [50, 100, -1e-8],
           [50, 100, -1e-11], [50, -100, 1e-10], [50, -100, -1e-10], [50, 1e-10, 100], [50, -1e-10, -100], [50, 3e200, 4e200], [50, 3e-200, 4e-200],
           [50, 5e-3, 12e-3], [1e-300, 1, 2], [1e300, -1, 2], [53.2408, 80.0925, 67.2032], [87.7347, -86.1827, 83.1793], [32.297, 79.1875, -107.8602]]:
    case_lch(_v)
for _i in range(12):
    case_lch([round(_u(0, 100), 4), round(_u(-128, 128), 4), round(_u(-128, 128), 4)])
for _v in [[50, 0, 0], [50, 0, 123], [50, 30, 0], [50, 30, 90], [50, 30, 180], [50, 30, 270], [50, 30, 360], [50, 30, 720], [50, 30, -90], [50, 30, -360],
           [50, 30, 450], [50, 100, 45], [50, 100, 60], [50, 100, 30], [50, 100, 1e-9], [50, 100, 89.9999999], [50, 100, 359.9999999], [50, 100, 180.0000001],
           [50, 100, -30], [50, 100, 1000000], [50, 100, -1000000.5], [50, 100, 123456789.25], [-7, 1e-6, 10], [1e5, 12.5, 200], [0, 1000, 300]]:
    case_lab(_v)
for _i in range(12):
    case_lab([round(_u(0, 100), 4), round(_u(0, 180), 4), round(_u(0, 360) if _i % 3 else _u(-1000, 1000), 4)])

# ==========================================================================
# color.rgb_to_xyz, color.xyz_to_rgb
# ==========================================================================
TO_XYZ, TO_RGB = "color.rgb_to_xyz", "color.xyz_to_rgb"
M = [[Fr(s) for s in row] for row in (("0.4124", "0.3576", "0.1805"), ("0.2126", "0.7152", "0.0722"), ("0.0193", "0.1192", "0.9505"))]
WHITE = [sum(r) for r in M]
assert WHITE == [Fr("0.9505"), 1, Fr("1.089")]


def _inverse(m):
    c = [[m[(j + 1) % 3][(i + 1) % 3] * m[(j + 2) % 3][(i + 2) % 3] - m[(j + 1) % 3][(i + 2) % 3] * m[(j + 2) % 3][(i + 1) % 3]
          for j in range(3)] for i in range(3)]
    det = sum(m[0][j] * c[j][0] for j in range(3))
    return [[x / det for x in r] for r in c]


INV = _inverse(M)
assert [[sum(INV[i][k] * M[k][j] for k in range(3)) for j in range(3)] for i in range(3)] == [[int(i == j) for j in range(3)] for i in range(3)]
assert abs(float(INV[0][0]) - 3.2406) < 5e-5 and abs(float(INV[2][1]) + 0.2040) < 5e-5         # IEC 61966-2-1 prints four decimals


def linear(c):
    """Level 0-255 (mpf) to linear."""
    e = c / 255
    return e / Q(Fr("12.92")) if e <= Q(Fr("0.04045")) else ((e + Q(Fr("0.055"))) / Q(Fr("1.055"))) ** Q(Fr("2.4"))


def level(x):
    """(level before clamping, slope d level / d x)."""
    if x <= Q(Fr("0.0031308")):
        return 255 * Q(Fr("12.92")) * x, 255 * 12.92
    p = 1 / Q(Fr("2.4"))
    return 255 * (Q(Fr("1.055")) * x ** p - Q(Fr("0.055"))), float(255 * Q(Fr("1.055")) * p * x ** (p - 1))


def rgb_to_xyz(c):
    v = [linear(Q(x)) for x in c]
    return [mp.fsum(Q(r[j]) * v[j] for j in range(3)) for r in M]


def channels(xyz):
    """[(level before clamping, tolerance)]"""
    out = []
    for r in INV:
        terms = [Fr(k) * Fr(x) for k, x in zip(r, xyz)]
        v, slope = level(Q(sum(terms)))
        out.append((v, tolerance(v, sum(map(abs, terms)), slope)))
    return out


def case_xyz(c):
    w = rgb_to_xyz(c)
    triple(TO_XYZ, [c], w, [1e-12 * float(x) for x in w])
    return [float(x) for x in w]


def case_rgb(xyz):
    w = channels(xyz)
    assert all(-0.4999 < v < 255.4999 for v, _ in w), (xyz, w)
    assert all(abs(v - 255 * 0.04045) > 1e-7 for v, _ in w)
    out = [min(mpf(255), max(mpf(0), v)) for v, _ in w]
    triple(TO_RGB, [xyz], out, [t for _, t in w])
    return out


def from_linear(v):
    return [float(sum(M[i][j] * Fr(v[j]) for j in range(3))) for i in range(3)]


for _c in [[0, 0, 0], [255, 255, 255], [255, 0, 0], [0, 255, 0], [0, 0, 255], [255, 255, 0], [0, 255, 255], [255, 0, 255], [128, 128, 128], [1, 1, 1],
           [10, 10, 10], [11, 11, 11], [10.3, 10.33, 10.31], [10.314, 10.315, 10.4], [254.999999, 0.000001, 127.5], [1e-9, 0, 1e-12], [1e-200, 0, 0],
           [12.75, 200, 3], [0, 0, 1], [0.5, 0.25, 0.125], [255, 255, 254]] + [[round(_u(0, 255), _i % 4) for _ in range(3)] for _i in range(16)]:
    _x = case_xyz(_c)
    if 0 < max(_c) and min(c for c in _c if c) > 1e-6 or not any(_c):       # and back, from the rounded XYZ
        _back = case_rgb(_x)
        assert max(abs(p - Q(q)) for p, q in zip(_back, _c)) < 1e-11, (_c, _back)
assert [round(float(x), 10) for x in rgb_to_xyz([255] * 3)] == [0.9505, 1.0, 1.089]
for _v in [(0.5, 0.5, 0.5), (0.003, 0.0032, 0.0031), (0.00313, 0.003132, 0.5), (1.004, 1, 1), (1, 1.0043, 0.2), (0.3, 0.3, 1.0043), (-0.00015, 0.5, 0.5),
           (0.5, -0.0001, 0.5), (0.5, 0.5, -0.00015), (1.0001, -0.00001, 0.5), (1e-7, 1e-7, 1e-7), (-1e-7, -1e-7, -1e-7), (1.004, 1.004, 1.004),
           (0.0001, 0.9999, 0.0001), (-0.00015, -0.00015, 1.0044), (1e-12, 0.5, 1)]:
    case_rgb(from_linear(_v))
case_rgb([0.2, 0.2, 0.2])
case_rgb([0.18, 0.18, 0.18])
case_rgb([0.4, 0.35, 0.1])
for _i in range(12):
    case_rgb([round(x, 6) for x in from_linear([_u(0.02, 0.98) ** 2 for _ in range(3)])])
# just inside and just outside of half a level
_TOP, _LOW = float(((mpf("255.4995") / 255 + mpf("0.055")) / mpf("1.055")) ** mpf("2.4")), -0.4995 / 255 / 12.92
_OUT = [float(((mpf("255.5005") / 255 + mpf("0.055")) / mpf("1.055")) ** mpf("2.4")), -0.5005 / 255 / 12.92]
for _i in range(3):
    for _x in (_TOP, _LOW):
        _v = [0.25, 0.5, 0.125]
        _v[_i] = _x
        assert case_rgb(from_linear(_v))[_i] == (255 if _x > 0 else 0)
    for _x in _OUT:
        _v = [0.25, 0.5, 0.125]
        _v[_i] = _x
        _xyz = from_linear(_v)
        assert not -0.5003 < channels(_xyz)[_i][0] < 255.5003
        ERRORS.append((TO_RGB, [_xyz], "DOMAIN"))

# ==========================================================================
# color.xyz_to_luv, color.luv_to_xyz
# ==========================================================================
TO_LUV, FROM_LUV = "color.xyz_to_luv", "color.luv_to_xyz"
EPS, KAPPA = Fr(216, 24389), Fr(24389, 27)
assert EPS * KAPPA == 8


def uv(x, y, z):
    d = x + 15 * y + 3 * z
    return 4 * x / d, 9 * y / d


def luv(xyz, white=None):
    """((L, u, v), sums of the absolute terms); exact fractions up to the cube root."""
    x, y, z = (Fr(t) for t in xyz)
    w = [Fr(t) for t in white] if white else WHITE
    if y == 0:
        return (mpf(0), mpf(0), mpf(0)), (0, 0, 0)
    r = y / w[1]
    big = 116 * mp.cbrt(Q(r)) - 16 if r > EPS else Q(KAPPA * r)
    (u1, v1), (un, vn) = uv(x, y, z), uv(*w)
    return (big, 13 * big * Q(u1 - un), 13 * big * Q(v1 - vn)), (big, 13 * big * Q(u1 + un), 13 * big * Q(v1 + vn))


def luv_back(c, white=None):
    """((X, Y, Z), sums of absolute terms), or None where v' <= 0."""
    big, u, v = (Fr(t) for t in c)
    w = [Fr(t) for t in white] if white else WHITE
    if big == 0:
        return (mpf(0), mpf(0), mpf(0)), (0, 0, 0)
    y = Q(w[1]) * (((Q(big) + 16) / 116) ** 3 if big > 8 else Q(big / KAPPA))
    un, vn = uv(*w)
    u1, v1 = u / (13 * big) + un, v / (13 * big) + vn
    if v1 <= 0:
        return None
    su, sv = abs(u / (13 * big)) + un, abs(v / (13 * big)) + vn
    blow = sv / v1                                   # cancellation in v'
    return ((y * Q(9 * u1 / (4 * v1)), y, y * Q((12 - 3 * u1 - 20 * v1) / (4 * v1))),
            (y * Q(9 * su / (4 * v1) * blow), y, y * Q((12 + 3 * su + 20 * sv) / (4 * v1) * blow)))


def case_luv(xyz, white=None):
    w, size = luv(xyz, white)
    r = Fr(xyz[1]) / (Fr(white[1]) if white else 1)
    assert r == 0 or abs(r / EPS - 1) > 1e-7
    triple(TO_LUV, [xyz] if white is None else [xyz, white], w, [tolerance(a, b) for a, b in zip(w, size)])
    return [float(x) for x in w]


def case_from_luv(c, white=None):
    w, size = luv_back(c, white)
    assert abs(Fr(c[0]) - 8) > 1e-6
    triple(FROM_LUV, [c] if white is None else [c, white], w, [tolerance(a, b) for a, b in zip(w, size)])


D50, WA, BIG_D65 = [0.9642, 1.0, 0.8249], [1.0985, 1, 0.35585], [95.047, 100, 108.883]
_WH = float(WHITE[0]), 1, float(WHITE[2])
for _x, _w in [([0, 0, 0], None), ([0, 0, 0], D50), ([0.9505, 1, 1.089], None), ([0.5, 0.5, 0.5], None), ([0.4124, 0.2126, 0.0193], None),
               ([0.3576, 0.7152, 0.1192], None), ([0.1805, 0.0722, 0.9505], None), ([0.095050001, 0.1, 0.1089], None), ([0.01, 0.0088, 0.01], None),
               ([0.01, 0.0089, 0.01], None), ([0.01, 0.008856, 0.01], None), ([0.01, 0.008857, 0.01], None), ([1e-6, 1e-6, 1e-6], None),
               ([1e-12, 2e-12, 3e-12], None), ([0, 0.3, 0], None), ([0.5, 0, 0], None), ([0, 0, 0.7], None), ([0.4, 1e-9, 0.2], None),
               ([2, 3, 1.5], None), ([1, 1, 1], [1, 1, 1]), ([0.3, 0.3, 0.3], [1, 1, 1]), (D50, D50), ([0.4361, 0.2225, 0.0139], D50),
               ([41.24, 21.26, 1.93], BIG_D65), ([95.047, 100, 108.883], BIG_D65), ([20, 0.8, 5], BIG_D65), ([20, 0.95, 5], BIG_D65), ([0.2, 0.3, 0.4], WA),
               ([0.2, 0.3, 0.4], [1e-3, 1, 1e3]), ([2e-5, 3e-5, 1e-5], [1e-3, 1e-3, 1e-3]), ([100, 200, 300], [1000, 1000, 1000])]:
    _c = case_luv(_x, _w)
    if _c[0] > 0 and abs(_c[0] - 8) > 0.01 and _x[1] > 1e-8:                    # and back
        _b = luv_back(_c, _w)
        assert max(abs(p - Q(q)) for p, q in zip(_b[0], _x)) < 1e-12 * max(_x)
        case_from_luv(_c, _w)
for _i in range(16):
    _x = [round(_u(0, 1.05), 5) for _ in range(3)]
    _w = None if _i % 2 else [round(_u(0.7, 1.2), 4), 1, round(_u(0.3, 1.3), 4)]
    case_from_luv([round(t, 4) for t in case_luv(_x, _w)], _w)
for _c, _w in [([0, 0, 0], None), ([0, 5, -3], None), ([0, 1e6, -1e6], D50), ([100, 0, 0], None), ([50, 0, 0], None), ([50, 0, 0], D50), ([50, 0, 0], BIG_D65),
               ([7.9, 0, 0], None), ([8.1, 0, 0], None), ([7.99999, 1, 1], None), ([8.00001, 1, 1], None), ([1e-6, 1e-7, -1e-7], None), ([1, 2, 3], None),
               ([53.2408, 175.0151, 37.7564], None), ([87.7347, -83.0776, 107.3985], None), ([32.297, -9.4054, -130.3423], None), ([150, 20, 30], None),
               ([50, -200, 10], None),                                         # u' < 0: a negative X is returned
               ([50, 10, 100], None), ([50, 100, 200], None),                  # 12 - 3 u' - 20 v' < 0: a negative Z is returned
               ([50, 0, -300], None), ([50, 0, -304.3], None), ([50, 20, -304], [0.9505, 1, 1.089]), ([5, 0.1, -30.4], None)]:
    case_from_luv(_c, _w)
_VN = float(uv(*WHITE)[1])                           # v' of the white, 0.4683
assert luv_back([50, -200, 10])[0][0] < 0 and luv_back([50, 100, 200])[0][2] < 0 and abs(_VN - 0.4683) < 1e-4
with mp.workdps(70):                                 # exact composition at high precision
    for _x in ([0.2, 0.3, 0.4], [0.001, 0.002, 0.0005], [0.9, 0.2, 0.8]):
        _c = luv(_x)[0]
        _b = luv_back([Fr(int(t * mpf(10) ** 50), 10 ** 50) for t in _c])[0]
        assert max(abs(p - Q(q)) for p, q in zip(_b, _x)) < mpf("1e-45")

# ==========================================================================
# color.delta_e_cmc
# ==========================================================================
CMC = "color.delta_e_cmc"


def cmc(p, q, l=2, c=1):
    (l1, a1, b1), (l2, a2, b2) = ([Q(x) for x in p], [Q(x) for x in q])
    c1, c2 = mp.sqrt(a1 * a1 + b1 * b1), mp.sqrt(a2 * a2 + b2 * b2)
    h1 = lch(p)[2]
    sl = mpf("0.511") if l1 < 16 else mpf("0.040975") * l1 / (1 + mpf("0.01765") * l1)
    sc = mpf("0.0638") * c1 / (1 + mpf("0.0131") * c1) + mpf("0.638")
    if 164 <= h1 <= 345:
        t = mpf("0.56") + abs(mpf("0.2") * mp.cos((h1 + 168) * D2R))
    else:
        t = mpf("0.36") + abs(mpf("0.4") * mp.cos((h1 + 35) * D2R))
    f = mp.sqrt(c1 ** 4 / (c1 ** 4 + 1900))
    sh = sc * (f * t + 1 - f)
    dh2 = (a1 - a2) ** 2 + (b1 - b2) ** 2 - (c1 - c2) ** 2
    if c1 and c2:
        other = 4 * c1 * c2 * mp.sin((h1 - lch(q)[2]) * D2R / 2) ** 2
        assert abs(other - dh2) < mpf("1e-50") * max(1, c1 * c2)
    return mp.sqrt(((l1 - l2) / (Q(l) * sl)) ** 2 + ((c1 - c2) / (Q(c) * sc)) ** 2 + max(dh2, 0) / sh ** 2)


def case_cmc(p, q, *lc):
    h, chroma = lch(p)[2], lch(p)[1]
    assert chroma == 0 or min(abs(h - 164), abs(h - 345)) > 1e-7, p
    w = cmc(p, q, *lc)
    if p == q:
        w = mpf(0)
    add(CMC, [p, q, *lc], float(w), 1e-11 * float(w))
    return w


def polar(big, c, h):
    return [big, float(c * mp.cos(h * D2R)), float(c * mp.sin(h * D2R))]


# Published: test_delta_e.py of the colour-science library (values printed there)
_P = [100.00000000, 21.57210357, 272.22819350]
for _p, _q, _lc, _want, _t in [
        ([48.99183622, -0.10561667, 400.65619925], [50.65907324, -0.11671910, 402.82235718], (), "0.899699975683419", 1e-14),
        (_P, [100.00000000, 426.67945353, 72.39590835], (), "172.70477129", 1e-8), (_P, [100.00000000, 74.05216981, 276.45318193], (), "20.59732717", 1e-8),
        (_P, [100.00000000, 426.67945353, 72.39590835], (1,), "172.70477129", 1e-8), (_P, [100.00000000, 74.05216981, 276.45318193], (1,), "20.59732717", 1e-8),
        (_P, [100.00000000, 8.32281957, -73.58297716], (1,), "121.71841479", 1e-8)]:
    assert abs(case_cmc(_p, _q, *_lc) - mpf(_want)) < _t, (_p, _q, _want)
for _p, _q in [([50, 20, 30], [50, 20, 30]), ([0, 0, 0], [0, 0, 0]), ([50, 0, 0], [50, 0, 0]), ([100, 0, 0], [0, 0, 0]), ([0, 0, 0], [100, 0, 0]),
               ([50, 0, 0], [55, 0, 0]), ([50, 0, 0], [50, 3, 4]), ([50, 3, 4], [50, 0, 0]), ([50, 0, 0], [52, -3, 4]), ([50, 20, 0], [50, 0, 20]),
               ([50, 20, 0], [50, -20, 0]), ([50, 20, 30], [50, 40, 60]), ([50, 40, 60], [50, 20, 30]), ([50, 20, 30], [60, 20, 30]),
               ([50, 1e-3, -1e-3], [50, -1e-3, 1e-3]), ([50, 0.01, 0], [50, 0, 0.01]), ([50, 100, 5], [50, 100, -5]), ([50, 100, -5], [50, 100, 5]),
               ([150, 20, 30], [140, 10, 35]), ([50, 200, -300], [40, 150, -250])]:
    for _lc in ((), (1, 1)):
        case_cmc(_p, _q, *_lc)
for _l1 in (0, 0.5, 15.9, 15.999999, 16, 16.000001, 17, 50, 100):              # SL = 0.511 below 16
    case_cmc([_l1, 10, -20], [_l1 + 3, 12, -19])
    case_cmc([_l1, 0, 0], [_l1 + 1, 0, 0], 1)
for _h in (0, 34, 55, 56, 90, 145, 163, 163.999, 164.001, 165, 180, 192, 200, 270, 282, 283, 344, 344.999, 345.001, 346, 359.99):       # both forms of T
    case_cmc(polar(55, 45, _h), polar(57, 48, _h + 4))
    case_cmc(polar(55, 8, _h), polar(54, 7.5, _h - 9), 1)
for _lc in [(2,), (1,), (2, 1), (1, 1), (2, 2), (1.4, 0.7), (0.001, 1000), (1000, 0.001), (3,)]:
    case_cmc([48.3, 21.7, -35.2], [51.1, 18.4, -30.9], *_lc)
for _d in (1e-2, 1e-3, 1e-4, 1e-5, 1e-6):                                      # nearly equal colours
    for _p in ([52.31, 41.7, -18.2], [12.5, -3.25, 0.75], [71.4, -62.1, -0.35], [50, 0, 0]):
        case_cmc(_p, [_p[0] + _d, _p[1] - _d, _p[2] + 0.5 * _d])
    case_cmc([60, 30, 40], [60, 30 - 0.8 * _d, 40 + 0.6 * _d])                 # hue only
    case_cmc([60, 30, 40], [60, 30 + 0.6 * _d, 40 + 0.8 * _d])                 # chroma only
    case_cmc([60, 30, 40], [60 + _d, 30, 40])                                  # lightness only
for _i in range(24):
    _p = [round(_u(0, 100), 3), round(_u(-100, 100), 3), round(_u(-100, 100), 3)]
    _q = [round(max(0, x + _u(-1, 1) * 10 ** (_i % 3)), 3) if k == 0 else round(x + _u(-1, 1) * 10 ** (_i % 3), 3) for k, x in enumerate(_p)]
    case_cmc(_p, _q, *((), (1,), (1, 1), (2.5, 0.8))[_i % 4])

# ==========================================================================
# ERRORS
# ==========================================================================
GOOD = {TO_LCH: [[50, 20, 30]], TO_LAB: [[50, 20, 30]], TO_XYZ: [[10, 20, 30]], TO_RGB: [[0.2, 0.2, 0.2]], TO_LUV: [[0.2, 0.2, 0.2], [0.95, 1, 1.09]],
        FROM_LUV: [[50, 20, 30], [0.95, 1, 1.09]], CMC: [[50, 20, 30], [51, 21, 31], 2, 1]}


def bad(op, pos, value, code):
    args = [list(x) if isinstance(x, list) else x for x in GOOD[op]]
    args[pos] = value
    ERRORS.append((op, args, code))


for _op, _good in GOOD.items():
    ERRORS.append((_op, [], "ARG"))
    ERRORS.append((_op, _good + [1], "ARG"))
    for _i, _v in enumerate(_good):
        if isinstance(_v, list):
            for _x in (5, "5", True):
                bad(_op, _i, _x, "TYPE")
            for _k, _x in enumerate(("20", None, [20], False)):
                _w = list(_v)
                _w[_k % 3] = _x
                bad(_op, _i, _w, "TYPE")
            for _x in ([], _v[:2], _v + [1]):
                bad(_op, _i, _x, "SHAPE")
        else:
            for _x in ("2", True, [2]):
                bad(_op, _i, _x, "TYPE")
bad(TO_LCH, 0, None, "TYPE")
bad(CMC, 1, None, "TYPE")
ERRORS.append((CMC, [[50, 20, 30]], "ARG"))
ERRORS.append((TO_LCH, [50, 20, 30], "ARG"))
bad(TO_LAB, 0, [50, -1e-9, 30], "DOMAIN")
bad(TO_LAB, 0, [50, -20, 30], "DOMAIN")
for _i in range(3):
    for _x in (-1e-9, 255.0000001, -1, 256, 1e300):
        _w = [10, 20, 30]
        _w[_i] = _x
        bad(TO_XYZ, 0, _w, "DOMAIN")
    for _x in (-1e-9, -1):
        _w = [0.2, 0.3, 0.4]
        _w[_i] = _x
        bad(TO_LUV, 0, _w, "DOMAIN")
        ERRORS.append((TO_LUV, [_w], "DOMAIN"))
    for _x in (0, -0.5):
        _w = [0.95, 1, 1.09]
        _w[_i] = _x
        bad(TO_LUV, 1, _w, "DOMAIN")
        bad(FROM_LUV, 1, _w, "DOMAIN")
for _x in ([1, 1, 1.2], [0, 1, 0], [1, 0, 0], [0, 0, 1], [95.05, 100, 108.9], [1e300, 1e300, 1e300], [-0.1, -0.1, -0.1]):
    assert any(not -0.6 < v < 255.6 for v, _ in channels(_x)), _x
    bad(TO_RGB, 0, _x, "DOMAIN")
for _x in ([-1e-9, 0, 0], [-1, 20, 30], [-16, 0, 0], [50, 0, -13 * 50 * _VN * 1.0001], [50, 0, -400], [5, 0, -31], [1e-6, 0, -1], [100, 50, -610]):
    assert _x[0] < 0 or luv_back(_x) is None
    ERRORS.append((FROM_LUV, [_x], "DOMAIN"))
for _x in ([-1e-9, 0, 0], [-50, 20, 30]):
    bad(CMC, 0, _x, "DOMAIN")
    bad(CMC, 1, _x, "DOMAIN")
for _x in (0, -1, -1e-9):
    bad(CMC, 2, _x, "DOMAIN")
    bad(CMC, 3, _x, "DOMAIN")
ERRORS += [(TO_LCH, [[50, 1.7e308, 1.7e308]], "NONFINITE"), (TO_LCH, [[50, -1.7e308, 1.7e308]], "NONFINITE"), (FROM_LUV, [[1e200, 0, 0]], "NONFINITE")]

# ==========================================================================
# PROPERTIES (fixed seeds)
# ==========================================================================


def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else ("ERR", v)


def _is3(*vs):
    return all(isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v) for v in vs)


def _num(*xs):
    return all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in xs)


def _near(p, q, tol):
    return _is3(p, q) and all(abs(x - y) <= tol for x, y in zip(p, q))


def prop_each_component(run):
    """The triples of CASES again, every component with its own tolerance."""
    out = []
    for op, args, want, tols in COMPONENTS:
        r = _ok(run, op, args)
        if not _is3(r) or any(abs(x - y) > t for x, y, t in zip(r, want, tols)):
            out.append(f"{op}{args}: {r}, expected {want} (tolerances {tols})")
    return out


def prop_lch_round_trip(run):
    """lch_to_lab(lab_to_lch) is the identity, also just below the positive a axis; C >= 0 and 0 <= h < 360."""
    rng, out = random.Random(21951), []
    pts = [[rng.uniform(0, 100), rng.uniform(-128, 128), rng.uniform(-128, 128)] for _ in range(80)]
    pts += [[50, a, b] for a in (1, 100, 1e-3) for b in (-1e-14, -1e-16, -1e-20, -1e-300, -0.0, 1e-300)]
    for p in pts:
        c = _ok(run, TO_LCH, [p])
        b = _ok(run, TO_LAB, [c]) if _is3(c) else c
        if not _is3(c) or not 0 <= c[2] < 360 or c[1] < 0:
            out.append(f"lab_to_lch {p}: {c}")
        elif not _near(b, p, 1e-12) or b[0] != p[0]:
            out.append(f"lch round trip {p}: {c} -> {b}")
    return out


def prop_hue_turns(run):
    """h, h + 360 and h - 720 give one colour; h + 180 the opposite one."""
    rng, out = random.Random(21952), []
    for _ in range(60):
        c, h = rng.uniform(0, 150), rng.randint(0, 360 * 64) / 64           # exact sums
        r = [_ok(run, TO_LAB, [[50, c, h + d]]) for d in (0, 360, -720, 180)]
        if not _near(r[0], r[1], 1e-12) or not _near(r[0], r[2], 1e-12) or not _is3(r[3]) or not _near(r[0], [50, -r[3][1], -r[3][2]], 1e-12):
            out.append(f"hue turns {c} {h}: {r}")
    return out


def prop_rgb_xyz_round_trip(run):
    """xyz_to_rgb(rgb_to_xyz) is the identity for levels 0-255, whole and fractional."""
    rng, out = random.Random(21953), []
    for i in range(120):
        c = [rng.randint(0, 255) if i % 2 else rng.uniform(0, 255) for _ in range(3)]
        if i % 5 == 0:
            c[rng.randrange(3)] = rng.choice([0, 255])
        x = _ok(run, TO_XYZ, [c])
        b = _ok(run, TO_RGB, [x]) if _is3(x) else x
        if not _near(b, c, 2e-11) or not all(0 <= v <= 255 for v in b):
            out.append(f"rgb round trip {c}: {x} -> {b}")
    return out


def prop_xyz_is_linear(run):
    """The XYZ of a colour is the sum of the XYZ of its three channels alone; a grey is a multiple of the white."""
    rng, out = random.Random(21954), []
    for _ in range(50):
        c = [rng.uniform(0, 255) for _ in range(3)]
        r = [_ok(run, TO_XYZ, [v]) for v in (c, [c[0], 0, 0], [0, c[1], 0], [0, 0, c[2]], [c[0]] * 3)]
        if not _is3(*r):
            out.append(f"xyz {c}: {r}")
            continue
        if not _near(r[0], [a + b + d for a, b, d in zip(r[1], r[2], r[3])], 1e-14):
            out.append(f"xyz of {c} is not the sum of its channels: {r}")
        if not _near(r[4], [0.9505 * r[4][1], r[4][1], 1.089 * r[4][1]], 1e-14):
            out.append(f"grey {c[0]}: {r[4]}")
    return out


def prop_luv_round_trip(run):
    """luv_to_xyz(xyz_to_luv) is the identity for any white; the white has L = 100, u = v = 0; common units cancel."""
    rng, out = random.Random(21955), []
    for i in range(80):
        x = [rng.uniform(0.001, 1) * (1 if i % 4 else 0.01) for _ in range(3)]
        w = [rng.uniform(0.5, 1.5) for _ in range(3)]
        tail = [w] if i % 2 else []
        c = _ok(run, TO_LUV, [x, *tail])
        b = _ok(run, FROM_LUV, [c, *tail]) if _is3(c) else c
        if not _is3(b) or any(abs(p - q) > 2e-11 * max(x) for p, q in zip(b, x)):
            out.append(f"luv round trip {x} {tail}: {c} -> {b}")
        n = _ok(run, TO_LUV, [w, w])
        if not _near(n, [100, 0, 0], 1e-12):
            out.append(f"luv of the white {w}: {n}")
        big = _ok(run, TO_LUV, [[128 * v for v in x], [128 * v for v in w]])
        if not _near(big, _ok(run, TO_LUV, [x, w]), 1e-10):
            out.append(f"luv units {x} {w}: {big}")
    return out


def prop_cmc_laws(run):
    """delta_e_cmc is 0 for equal colours; its squares add for a lightness and an (a, b) difference; l and c divide their
    terms; the defaults are 2 and 1."""
    rng, out = random.Random(21956), []
    for _ in range(80):
        p = [rng.uniform(0, 100), rng.uniform(-80, 80), rng.uniform(-80, 80)]
        q = [rng.uniform(0, 100), rng.uniform(-80, 80), rng.uniform(-80, 80)]
        full, light, plane = (_ok(run, CMC, [p, x]) for x in (q, [q[0], p[1], p[2]], [p[0], q[1], q[2]]))
        same, named = _ok(run, CMC, [p, p]), _ok(run, CMC, [p, q, 2, 1])
        light1, grey = _ok(run, CMC, [p, [q[0], p[1], p[2]], 1]), _ok(run, CMC, [p, [p[0], 2 * p[1], 2 * p[2]], 1, 1])
        grey4 = _ok(run, CMC, [p, [p[0], 2 * p[1], 2 * p[2]], 1, 4])           # twice the chroma, same hue
        if not _num(full, light, plane, same, named, light1, grey, grey4):
            out.append(f"cmc {p} {q}: {full} {light} {plane} {same} {named} {light1} {grey} {grey4}")
            continue
        if same != 0 or named != full:
            out.append(f"cmc {p} {q}: equal colours {same}, defaults {full} != {named}")
        if abs(full - math.hypot(light, plane)) > 4e-11 * full:
            out.append(f"cmc {p} {q}: {full} != hypot({light}, {plane})")
        if abs(light1 - 2 * light) > 4e-11 * light1 or abs(grey - 4 * grey4) > 4e-11 * grey:
            out.append(f"cmc weights {p} {q}: {light1} {light} {grey} {grey4}")
    return out


PROPERTIES = [prop_each_component, prop_lch_round_trip, prop_hue_turns, prop_rgb_xyz_round_trip, prop_xyz_is_linear, prop_luv_round_trip, prop_cmc_laws]
