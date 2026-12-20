"""Theme v2.2 Numerical methods - complex numbers (the 34 cplx.* operations).

Covers every operation of the cplx family declared in src/registry.rs
(parameter names in src/registry_v15.rs) and implemented in
src/complex_math.rs.

Representation and argument order (from the implementation):
- A complex number is a JSON array [re, im] of two numbers. Anything else that
  is not an array (an object {"re":..,"im":..}, a number, null) is TYPE; an
  array of the wrong length is SHAPE; a non-number element (string, bool,
  null) is TYPE; a wrong number of arguments is ARG.
- Binary ops take (z1, z2); pow_int (z, n) with n a JSON *integer* (i64);
  pow_real (z, p); scale (z, factor) with a real factor; rotate (z, angle_rad);
  rotate_deg (z, angle_deg); from_polar (r, theta_rad) with r >= 0 (DOMAIN
  otherwise); from_polar_deg (r, theta_deg); approx_eq (z1, z2, tolerance)
  with an absolute, inclusive tolerance |z1 - z2| <= tol (tol < 0 is DOMAIN).
- Results are [re, im]; abs, arg, norm_sq, phase_deg return a number;
  to_polar(_deg) return [r, theta]; approx_eq/is_real/is_imag a boolean.
- A non-finite result is NONFINITE; division by an exact zero is DIV0;
  ln(0), normalize(0), from_polar(r<0) and approx_eq(tol<0) are DOMAIN.
- JSON carries no NaN or infinity. A literal the engine cannot parse into an
  f64 (1e400, 10**400, Infinity) gets no JSON-RPC answer at all (the request
  times out), so such inputs are deliberately absent from this file.

Branch cuts (the C99 Annex G / Python cmath conventions; the engine follows
them because it uses atan2 and copysign on the signed zero):
- ln: cut along the negative real axis, arg in [-pi, pi]; ln(-x + 0i) has
  imaginary part +pi, ln(-x - 0i) has -pi.
- sqrt: same cut; sqrt(-x + 0i) = +i sqrt(x), sqrt(-x - 0i) = -i sqrt(x); the
  real part is always >= 0 and the sign of a zero imaginary part is kept.
- pow_real: exp(p ln z), so it inherits the ln cut.
- arg / phase_deg / to_polar: atan2(im, re), so arg(-1 +- 0i) = +-pi,
  arg(-0 +- 0i) = +-pi, arg(+0 +- 0i) = +-0.
- There are no complex asin / acos / atan / asinh / acosh / atanh operations,
  so the imaginary-axis cuts of the inverse trigonometric functions do not
  apply to this family.

Expected values come from mpmath at 256 bits (exact float inputs), Python
cmath (signed-zero conventions only) and exact rationals (fractions) for the
arithmetic ops. Nothing is copied from the engine. Complex-valued results use
a normwise tolerance rel * |w| (the C99 accuracy model); componentwise
accuracy failures are recorded in KNOWN_DEFECTS instead of being loosened.
"""
from __future__ import annotations

import cmath
import math
import random
from fractions import Fraction

import mpmath

mpmath.mp.prec = 256
mp = mpmath.mp

PI = math.pi
R = 1e-14          # normwise relative tolerance for transcendental results
RA = 4e-16         # for correctly-rounded-ish arithmetic (hypot, atan2, div)


# --------------------------------------------------------------------------
# reference helpers
# --------------------------------------------------------------------------

def mz(z):
    return mpmath.mpc(mpmath.mpf(z[0]), mpmath.mpf(z[1]))


def fc(w):
    return [float(w.real), float(w.imag)]


def neg0(x: float) -> bool:
    return x == 0.0 and math.copysign(1.0, x) < 0


def ref(fn, z, *extra):
    """fn evaluated by mpmath at the exact float z.

    mpmath has no signed zero; for an input with imaginary part -0.0 use the
    conjugate symmetry f(conj z) = conj f(z) of every real-analytic function
    here (C99 Annex G defines the -0 side of a cut that way).
    """
    if neg0(z[1]):
        w = fn(mpmath.mpc(mpmath.mpf(z[0]), 0), *extra)
        return [float(w.real), -float(w.imag)]
    return fc(fn(mz(z), *extra))


def nt(w, r=R):
    """Normwise tolerance r * |w| for a complex result w = [re, im]."""
    return r * math.hypot(w[0], w[1])


def fr(x) -> Fraction:
    return Fraction(x)


def ex_add(a, b):
    return [float(fr(a[0]) + fr(b[0])), float(fr(a[1]) + fr(b[1]))]


def ex_sub(a, b):
    return [float(fr(a[0]) - fr(b[0])), float(fr(a[1]) - fr(b[1]))]


def ex_mul(a, b):
    a0, a1, b0, b1 = map(fr, (a[0], a[1], b[0], b[1]))
    return [float(a0 * b0 - a1 * b1), float(a0 * b1 + a1 * b0)]


def ex_div(a, b):
    a0, a1, b0, b1 = map(fr, (a[0], a[1], b[0], b[1]))
    d = b0 * b0 + b1 * b1
    return [float((a0 * b0 + a1 * b1) / d), float((a1 * b0 - a0 * b1) / d)]


def ex_norm_sq(z):
    return float(fr(z[0]) ** 2 + fr(z[1]) ** 2)


def m_abs(z):
    return float(mpmath.sqrt(mpmath.mpf(z[0]) ** 2 + mpmath.mpf(z[1]) ** 2))


def m_arg(z):
    return math.atan2(z[1], z[0]) if (z[0] == 0 and z[1] == 0) else \
        float(mpmath.atan2(mpmath.mpf(z[1]), mpmath.mpf(z[0])) if not neg0(z[1]) else
              -mpmath.atan2(0, mpmath.mpf(z[0])))


def m_deg(z):
    if z[0] == 0 and z[1] == 0:
        return math.degrees(math.atan2(z[1], z[0]))
    a = mpmath.atan2(mpmath.mpf(z[1]), mpmath.mpf(z[0])) if not neg0(z[1]) \
        else -mpmath.atan2(0, mpmath.mpf(z[0]))
    return float(a * 180 / mp.pi)


def m_polar(r, theta):
    t = mpmath.mpf(theta)
    return [float(r * mpmath.cos(t)), float(r * mpmath.sin(t))]


def m_polar_deg(r, deg):
    # exact reduction of the (exact float) angle in degrees, then convert
    d = Fraction(deg) % 360
    t = mpmath.mpf(d.numerator) / d.denominator * mp.pi / 180
    return [float(r * mpmath.cos(t)), float(r * mpmath.sin(t))]


def m_rotate(z, theta):
    return fc(mz(z) * mpmath.expjpi(mpmath.mpf(theta) / mp.pi))


def m_rotate_deg(z, deg):
    d = Fraction(deg) % 360
    t = mpmath.mpf(d.numerator) / d.denominator / 180
    return fc(mz(z) * mpmath.expjpi(t))


def m_pow_real(z, p):
    return ref(lambda w: mpmath.power(w, mpmath.mpf(p)), z)


def m_pow_int(z, n):
    if n == 0:
        return [1.0, 0.0]
    return fc(mz(z) ** n)


SQRT_HALF = math.sqrt(0.5)
THIRD = 1.0 / 3.0

# --------------------------------------------------------------------------
# value cases
# --------------------------------------------------------------------------

CASES = []


def add_case(op, args, want, tol):
    CASES.append((op, args, want, tol))


# exact arithmetic: correctly rounded results -> tol 0
for a, b in [([1, 2], [3, 4]), ([0.1, 0.2], [0.2, 0.1]), ([1e308, 0], [-1e308, 5]),
             ([-1.5, 2.5], [1.5, -2.5]), ([1e-320, -3], [1e-320, 3])]:
    add_case("cplx.add", [a, b], ex_add(a, b), 0.0)
for a, b in [([1, 2], [3, 4]), ([0.3, 0.1], [0.1, 0.3]), ([1e308, -1e308], [1e308, -1e308]),
             ([5e-324, 0], [-5e-324, 0])]:
    add_case("cplx.sub", [a, b], ex_sub(a, b), 0.0)
# mul: the naive formula is exact when products are exact
for a, b in [([1, 2], [3, 4]), ([0, 1], [0, 1]), ([1.5, -2], [0.5, 4]), ([-3, 0], [0, -7])]:
    add_case("cplx.mul", [a, b], ex_mul(a, b), 0.0)
for a, b in [([0.1, 0.7], [1.3, -2.9]), ([1e150, 3e149], [2e150, -1e150]), ([1e-160, 1e-160], [3, 4])]:
    w = ex_mul(a, b)
    add_case("cplx.mul", [a, b], w, nt(w, RA * 4))
for a, b in [([1, 2], [3, 4]), ([1, 0], [0, 1]), ([4, 2], [2, 0]), ([-7.5, 2.25], [0.5, -1.5]),
             ([1e150, 1e150], [1e-150, 0]), ([0, 0], [3, 4])]:
    w = ex_div(a, b)
    add_case("cplx.div", [a, b], w, nt(w, RA * 4))
for z in [[1, 2], [-3, -0.5], [5, 0], [0, -0.0], [1e308, -1e-308]]:
    add_case("cplx.conj", [z], [z[0], -z[1]], 0.0)

# abs (hypot): no overflow or underflow in the squares
for z in [[3, 4], [-5, 12], [1e308, 1e308], [1e-320, 1e-320], [1.7976931348623157e308, 0],
          [0, -2.5], [0.1, 0.2]]:
    w = m_abs(z)
    add_case("cplx.abs", [z], w, max(RA * w, 5e-324))
for z in [[3, 4], [0.1, 0.2], [1e150, 1e150], [1e-200, 0], [-2.5, -1.5]]:
    w = ex_norm_sq(z)
    add_case("cplx.norm_sq", [z], w, RA * w)

# arg / phase_deg: atan2 convention, range [-pi, pi], signed zero picks the side
for z, w in [([1, 1], PI / 4), ([-1, 0.0], PI), ([-1, -0.0], -PI), ([0, -1], -PI / 2),
             ([0, 0], 0.0), ([-0.0, 0.0], PI), ([-0.0, -0.0], -PI), ([-1, 1e-300], PI),
             ([-1, -1e-300], -PI), ([3, -4], None)]:
    w = m_arg(z) if w is None else w
    add_case("cplx.arg", [z], w, RA * abs(w))
for z, w in [([1, 1], 45.0), ([-1, 0.0], 180.0), ([-1, -0.0], -180.0), ([0, 1], 90.0),
             ([1, -math.sqrt(3)], None), ([-2, -2], -135.0)]:
    w = m_deg(z) if w is None else w
    add_case("cplx.phase_deg", [z], w, 1e-15 * abs(w))

# polar conversions
for r, t in [(2, PI / 2), (1, 0), (0, 5), (3, -PI), (1.5, 2.5), (1e300, 1.0)]:
    w = m_polar(r, t)
    add_case("cplx.from_polar", [r, t], w, nt(w, RA * 4))
for r, d in [(1, 90), (2, 30), (1, -135), (1, 750), (5, 180), (4, 0), (3, -270.0)]:
    w = m_polar_deg(r, d)
    # one radian conversion rounding: 1e-15 normwise (4.5 ulp)
    add_case("cplx.from_polar_deg", [r, d], w, 1e-15 * r)
for z in [[3, 4], [-1, 0.0], [-1, -0.0], [0, 0], [1e-300, -1e-300], [-2, 2]]:
    w = [m_abs(z), m_arg(z)]
    add_case("cplx.to_polar", [z], w, RA * max(abs(w[0]), abs(w[1])))
for z in [[1, 1], [-1, -0.0], [0, -3], [-1, 0.0], [2, 2 * math.sqrt(3)]]:
    w = [m_abs(z), m_deg(z)]
    add_case("cplx.to_polar_deg", [z], w, 1e-15 * max(abs(w[0]), abs(w[1])))

for x in [3.5, -0.0, 1e308, -5e-324]:
    add_case("cplx.from_real", [x], [x, 0.0], 0.0)
    add_case("cplx.from_imag", [x], [0.0, x], 0.0)

for z, w in [([1, 0], True), ([1, -0.0], True), ([1, 1e-300], False), ([0, 0], True), ([0, 5e-324], False)]:
    add_case("cplx.is_real", [z], w, 0.0)
for z, w in [([0, 1], True), ([0, 0], False), ([1e-300, 1], False), ([-0.0, -2], True), ([5e-324, 0], False)]:
    add_case("cplx.is_imag", [z], w, 0.0)

# elementary transcendental functions (mpmath, normwise)
LN_PTS = [[1, 0], [-1, 0.0], [-1, -0.0], [0, 1], [3, 4], [1e-320, 0], [-1, 1e-300], [-1, -1e-300],
          [1e308, 1e308], [-2, 0.0], [-2, -0.0], [0.5, -0.5], [1e-300, -1e300]]
for z in LN_PTS:
    w = ref(mpmath.log, z)
    add_case("cplx.ln", [z], w, nt(w))
EXP_PTS = [[0, 0], [0, PI], [1, 1], [709.7, 0], [-800, 1], [-1, -2.5], [math.log(2), PI / 2],
           [0, 1e6], [700, 3]]
for z in EXP_PTS:
    w = ref(mpmath.exp, z)
    add_case("cplx.exp", [z], w, nt(w))
SQRT_PTS = [[4, 0], [-4, 0.0], [-4, -0.0], [0, 0], [3, 4], [0, 2], [-3, -4], [1e-320, 0],
            [1e300, 1e300], [-1e300, 1e-300], [2, -0.0], [0.5, 7]]
for z in SQRT_PTS:
    w = ref(mpmath.sqrt, z)
    add_case("cplx.sqrt", [z], w, nt(w))

for z, n in [([1, 1], 2), ([1, 1], 8), ([0, 1], 3), ([2, 0], -2), ([3, 4], 0), ([0, 0], 0),
             ([0.5, -0.25], 7), ([1.0001, 0.0001], 1000), ([3, 4], -3), ([0, 0], 5), ([-1, 0], 1001)]:
    w = m_pow_int(z, n)
    add_case("cplx.pow_int", [z, n], w, nt(w, 1e-13 if abs(n) > 100 else R))
for z, p in [([-8, 0.0], THIRD), ([-8, -0.0], THIRD), ([4, 0], 0.5), ([0, 1], 2.0), ([2, 0], 1000.0),
             ([3, 4], -1.5), ([-2, 0.0], 2.0), ([1, 1], 0.0), ([-1, 0.0], 0.5), ([-1, -0.0], 0.5),
             ([0.5, 0.5], 2.5)]:
    w = m_pow_real(z, p)
    # exp(p ln z): error grows with |p ln z| (693 for 2^1000)
    add_case("cplx.pow_real", [z, p], w, nt(w, 1e-12 if abs(p) > 100 else R))
for z in [[2, 0], [0, 1], [3, 4], [1e-150, 0], [-0.5, 0.25], [1e150, -1e150]]:
    w = ex_div([1, 0], z)
    add_case("cplx.recip", [z], w, nt(w, RA * 4))

TRIG_PTS = [[0, 0], [PI, 0], [1, 1], [0, 1], [-2.5, 0.5], [0.5, -3], [1e-20, 1e-20], [10, 20]]
for op, fn in [("cplx.sin", mpmath.sin), ("cplx.cos", mpmath.cos), ("cplx.sinh", mpmath.sinh),
               ("cplx.cosh", mpmath.cosh)]:
    # sin/cos of a huge real part (argument reduction); for sinh/cosh the
    # point is swapped into the imaginary part ([0.1, 1e6] -> cos/sin(1e6))
    for z in TRIG_PTS + ([[1e6, 0.1]] if op in ("cplx.sin", "cplx.cos") else [[0.1, 1e6]]):
        w = ref(fn, z)
        add_case(op, [z], w, nt(w))
for z in [[PI / 4, 0], [0, 1], [1, 1], [PI / 2, 0], [0, 300], [-0.5, -20], [1e-20, 0], [3, -0.25]]:
    w = ref(mpmath.tan, z)
    add_case("cplx.tan", [z], w, nt(w))
for z in [[1, 0], [0, 1], [1, 1], [300, 0], [-20, -0.5], [1e-20, 0], [0, PI / 2], [-0.25, 3]]:
    w = ref(mpmath.tanh, z)
    add_case("cplx.tanh", [z], w, nt(w))

# scale: real factor, exact componentwise product
for z, s in [([1, 2], 3), ([1, 2], -0.5), ([1, -1], 0), ([1e-300, 1e300], 1e-8), ([0.1, 0.3], 10)]:
    add_case("cplx.scale", [z, s], [float(fr(z[0]) * fr(s)), float(fr(z[1]) * fr(s))], 0.0)
# rotate: z * e^{i theta}
for z, t in [([1, 0], PI / 2), ([2, 3], PI), ([3, 4], -0.5), ([1, 1], 0.0), ([1e300, 0], 1.0)]:
    w = m_rotate(z, t)
    add_case("cplx.rotate", [z, t], w, nt(w, 1e-15))
for z, d in [([1, 0], 90), ([2, 3], 180), ([1, 0], 45), ([3, 4], -720), ([0, 1], 390), ([5, 0], -90.0)]:
    w = m_rotate_deg(z, d)
    add_case("cplx.rotate_deg", [z, d], w, nt(w, 1e-15))
for z in [[3, 4], [0, -2], [1e-320, 0], [1, 1], [-1e300, 1e300], [1e-300, -2e-300]]:
    a = mpmath.sqrt(mpmath.mpf(z[0]) ** 2 + mpmath.mpf(z[1]) ** 2)
    w = [float(z[0] / a), float(z[1] / a)]
    add_case("cplx.normalize", [z], w, nt(w, 1e-15))

# approx_eq: absolute, inclusive; decided on the float difference
for a, b, e, w in [([1, 2], [1, 2], 0, True), ([0, 0], [3, 4], 5, True), ([0, 0], [3, 4], 4.999999, False),
                   ([1, 2], [1, 2.1], 0.05, False), ([1, 2], [1, 2.25], 0.25, True),
                   ([1e308, 0], [-1e308, 0], 1e308, False), ([1, 1], [1 + 1e-12, 1], 1e-9, True)]:
    add_case("cplx.approx_eq", [a, b, e], w, 0.0)

# --------------------------------------------------------------------------
# error contract
# --------------------------------------------------------------------------

ERRORS = [
    ("cplx.abs", [], "ARG"),
    ("cplx.add", [[1, 2]], "ARG"),
    ("cplx.approx_eq", [[1, 2], [1, 2]], "ARG"),
    ("cplx.from_real", [1, 2], "ARG"),
    ("cplx.pow_int", [[1, 2]], "ARG"),
    ("cplx.abs", [{"re": 1, "im": 2}], "TYPE"),
    ("cplx.abs", [5], "TYPE"),
    ("cplx.abs", [["a", 1]], "TYPE"),
    ("cplx.abs", [[None, 0]], "TYPE"),
    ("cplx.abs", [[True, 0]], "TYPE"),
    ("cplx.abs", [["NaN", 0]], "TYPE"),
    ("cplx.pow_int", [[1, 1], 2.5], "TYPE"),
    ("cplx.pow_int", [[1, 1], 2 ** 63], "TYPE"),
    ("cplx.scale", [[1, 1], "2"], "TYPE"),
    ("cplx.from_imag", [None], "TYPE"),
    ("cplx.abs", [[1, 2, 3]], "SHAPE"),
    ("cplx.add", [[1], [1, 2]], "SHAPE"),
    ("cplx.conj", [[]], "SHAPE"),
    ("cplx.div", [[1, 2], [0, 0]], "DIV0"),
    ("cplx.div", [[1, 2], [-0.0, -0.0]], "DIV0"),
    ("cplx.recip", [[0, 0]], "DIV0"),
    ("cplx.pow_int", [[0, 0], -1], "DIV0"),
    ("cplx.ln", [[0, 0]], "DOMAIN"),
    ("cplx.ln", [[-0.0, -0.0]], "DOMAIN"),
    ("cplx.normalize", [[0, 0]], "DOMAIN"),
    ("cplx.from_polar", [-1, 0], "DOMAIN"),
    ("cplx.from_polar_deg", [-1e-300, 90], "DOMAIN"),
    ("cplx.approx_eq", [[1, 2], [1, 2], -1e-300], "DOMAIN"),
    # genuine overflow: the true result is not representable
    ("cplx.norm_sq", [[1e200, 0]], "NONFINITE"),
    ("cplx.norm_sq", [[1e154, 1e154]], "NONFINITE"),
    ("cplx.abs", [[1.7e308, 1.7e308]], "NONFINITE"),
    ("cplx.exp", [[710, 0]], "NONFINITE"),
    ("cplx.cosh", [[711, 0]], "NONFINITE"),
    ("cplx.sin", [[1, 711]], "NONFINITE"),
    ("cplx.scale", [[1e308, 1], 10], "NONFINITE"),
    ("cplx.mul", [[1e200, 0], [1e200, 0]], "NONFINITE"),
    ("cplx.add", [[1.7e308, 0], [1.7e308, 0]], "NONFINITE"),
    ("cplx.pow_int", [[10, 0], 309], "NONFINITE"),
    ("cplx.pow_real", [[10, 0], 309.0], "NONFINITE"),
]

# --------------------------------------------------------------------------
# confirmed engine defects (NOT in CASES); see the explanation of each
# --------------------------------------------------------------------------

_SMITH = "C::div in src/complex_math.rs uses the textbook formula d = re^2 + im^2 " \
         "with no scaling (Smith / Baudin-Smith), so "

# Found by this file, fixed in v2.2 (src/fixes_numeric_v2.rs, src/special_functions.rs)
# and now checked as cases by verify/themes/numeric_fixes.py. Kept as the record.
FIXED_IN_V2_2 = [
    ("cplx.recip", [[1e-170, 0]], ("err", "DIV0"), [1e170, 0.0],
     _SMITH + "d = 1e-340 underflows to 0 and the d == 0 test reports DIV0 for a non-zero divisor."),
    ("cplx.div", [[1, 0], [1e-170, 1e-170]], ("err", "DIV0"), ex_div([1, 0], [1e-170, 1e-170]),
     _SMITH + "d underflows to 0 -> DIV0 although the quotient (5e169 - 5e169 i) is finite."),
    ("cplx.recip", [[1e-160, 0]], [1.000011132941258e160, 0.0], [1e160, 0.0],
     _SMITH + "d = 1e-320 is subnormal and carries ~4 significant digits: relative error 1.1e-5."),
    ("cplx.recip", [[1e170, 0]], [0.0, 0.0], [1e-170, 0.0],
     _SMITH + "d = 1e340 overflows to inf and 1e170/inf = 0 (finite, so no NONFINITE either)."),
    ("cplx.div", [[1e300, 1e300], [1e300, 1e300]], ("err", "NONFINITE"), [1.0, 0.0],
     _SMITH + "numerator and d both overflow, inf/inf = NaN -> NONFINITE for z/z = 1."),
    ("cplx.tan", [[0, 400]], ("err", "NONFINITE"), ref(mpmath.tan, [0, 400]),
     "tan = sin(z)/cos(z) through C::div; cosh(400)^2 overflows the naive divisor "
     "(inf/inf = NaN). Any |Im z| > ~355 fails; true tan(400i) = i tanh(400) = i."),
    ("cplx.tanh", [[400, 0]], ("err", "NONFINITE"), [1.0, 0.0],
     "tanh = sinh(z)/cosh(z) through C::div; cosh(400)^2 overflows -> NaN. Any |Re z| > ~355 fails."),
    ("cplx.sqrt", [[1e308, 1e308]], ("err", "NONFINITE"), ref(mpmath.sqrt, [1e308, 1e308]),
     "C::sqrt computes (r + re)/2 with r = hypot = 1.41e308: r + re overflows to inf; the true root ~1.1e154."),
    ("cplx.sqrt", [[1, 1e-8]], [1.0, 0.0], ref(mpmath.sqrt, [1, 1e-8]),
     "C::sqrt takes im = sqrt((r - re)/2) with r = hypot(re, im): r - re cancels (r rounds to 1), "
     "so Im is 0 instead of 5e-9. Normwise relative error ~ eps*|re|/(2|im|) (here 5e-9), "
     "componentwise 100%. Fix: compute the larger component, then the other as im/(2*that)."),
    ("cplx.sqrt", [[-1, 1e-8]], [0.0, 1.0], ref(mpmath.sqrt, [-1, 1e-8]),
     "Same cancellation on the other side of the cut: re = sqrt((r + re)/2) = 0 instead of 5e-9 "
     "(cmath.sqrt gives 5e-9)."),
    ("cplx.sqrt", [[1e8, 1e-3]], [10000.0, 0.0], ref(mpmath.sqrt, [1e8, 1e-3]),
     "Same cause: Im 0 instead of 5e-8."),
    ("cplx.ln", [[1, 1e-10]], [0.0, 1e-10], ref(mpmath.log, [1, 1e-10]),
     "C::ln takes ln(hypot(re, im)); hypot rounds to exactly 1 so Re = 0 instead of 5e-21. "
     "cmath uses log1p((|z|-1)(|z|+1))/2 near |z| = 1 (componentwise error 100%, normwise 5e-11)."),
    ("cplx.normalize", [[5e-324, 5e-324]], [1.0, 1.0], [SQRT_HALF, SQRT_HALF],
     "hypot(5e-324, 5e-324) = 7.07e-324 rounds to the subnormal 4.94e-324, so re/r = 1: the result "
     "has modulus 1.414, not 1. Scale subnormal inputs up (e.g. by 2^600) before dividing."),
    ("cplx.normalize", [[1.7e308, 1.7e308]], [0.0, 0.0], [SQRT_HALF, SQRT_HALF],
     "normalize divides by hypot = 2.4e308 -> inf, giving 0/0-free [0, 0] which passes the finite "
     "check; a unit vector was asked for (scale first, or divide by max(|re|,|im|))."),
    ("cplx.to_polar", [[1.7e308, 1.7e308]], [None, 0.7853981633974483], ("err", "NONFINITE"),
     "to_polar builds json!([a.abs(), a.arg()]) without the finite() check that cplx.abs uses; "
     "serde_json writes inf as null, so the result is [null, pi/4] instead of NONFINITE."),
    ("cplx.to_polar_deg", [[1.7e308, 1.7e308]], [None, 45.0], ("err", "NONFINITE"),
     "Same missing finite() check as cplx.to_polar."),
    ("cplx.pow_int", [[2, 0], -1050], ("err", "NONFINITE"), [2.0 ** -1050, 0.0],
     "pow_int computes z^|n| first and then 1/r: 2^1050 overflows (and 1/inf goes through the naive "
     "div -> NaN); the true 2^-1050 = 8.3e-317 is representable. Invert the base first."),
    ("cplx.pow_real", [[0, 0], 2.0], ("err", "DOMAIN"), [0.0, 0.0],
     "pow_real = exp(p ln z) and ln(0) is DOMAIN; 0^p = 0 for p > 0 (cmath / C99 cpow give 0)."),
    ("cplx.pow_real", [[0, 0], 0.0], ("err", "DOMAIN"), [1.0, 0.0],
     "Same: 0^0 = 1 by the convention pow_int already uses (pow_int([0,0],0) = [1,0])."),
    ("cplx.from_polar_deg", [1, 1e20], [-0.9519965889618508, 0.3061086320328143], m_polar_deg(1, 1e20),
     "from_polar converts with t.to_radians() before any reduction; 1e20 deg = 280 deg exactly "
     "(mod 360) but 1e20*pi/180 carries an absolute error of ~2e2 rad, so the angle is arbitrary. "
     "Degree inputs should be reduced mod 360 exactly first (error grows as |deg| * 1e-16)."),
    ("cplx.rotate_deg", [[1, 0], 1e20], [-0.9519965889618508, 0.3061086320328143], m_rotate_deg([1, 0], 1e20),
     "Same as from_polar_deg: rotate(.., deg=true) applies to_radians before reducing mod 360."),
]

# --------------------------------------------------------------------------
# properties (fixed seeds)
# --------------------------------------------------------------------------


def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else None


def _close(got, want, tol):
    return got is not None and abs(complex(*got) - complex(*want)) <= tol


def _rand_z(rng, lo=-3.0, hi=3.0):
    return [rng.uniform(lo, hi), rng.uniform(lo, hi)]


def _rand_log_z(rng, emin=-100, emax=100):
    s = lambda: rng.choice((-1.0, 1.0)) * 10.0 ** rng.uniform(emin, emax)
    return [s(), s()]


def prop_accuracy_sweep(run):
    """Normwise accuracy against mpmath over random points, every unary function."""
    rng = random.Random(20261220)
    fails = []
    table = [("cplx.exp", mpmath.exp, (-5, 5)), ("cplx.ln", mpmath.log, None),
             ("cplx.sqrt", mpmath.sqrt, None), ("cplx.sin", mpmath.sin, (-5, 5)),
             ("cplx.cos", mpmath.cos, (-5, 5)), ("cplx.tan", mpmath.tan, (-5, 5)),
             ("cplx.sinh", mpmath.sinh, (-5, 5)), ("cplx.cosh", mpmath.cosh, (-5, 5)),
             ("cplx.tanh", mpmath.tanh, (-5, 5)), ("cplx.recip", lambda w: 1 / w, None)]
    for op, fn, rngs in table:
        for _ in range(30):
            z = _rand_z(rng, *rngs) if rngs else _rand_log_z(rng, -60, 60)
            if op == "cplx.sqrt" and abs(z[0]) > 10 * abs(z[1]):
                # near-real input: the (r -+ re) cancellation defect (KNOWN_DEFECTS)
                # costs eps*|re|/(2|im|) normwise; keep the sweep outside it
                z[1] = math.copysign(abs(z[0]) / rng.uniform(1, 10), z[1])
            want = ref(fn, z)
            got = _ok(run, op, [z])
            if not _close(got, want, nt(want)):
                fails.append(f"{op}({z}) -> {got}, want {want}")
    return fails


def prop_exp_ln_inverse(run):
    """exp(ln z) = z and ln(exp z) = z for Im z in (-pi, pi)."""
    rng = random.Random(1)
    fails = []
    for _ in range(40):
        z = _rand_log_z(rng, -30, 30)
        l = _ok(run, "cplx.ln", [z])
        back = _ok(run, "cplx.exp", [l]) if l else None
        if not _close(back, z, 1e-13 * math.hypot(*z)):
            fails.append(f"exp(ln {z}) = {back}")
        w = [rng.uniform(-50, 50), rng.uniform(-3.1, 3.1)]
        e = _ok(run, "cplx.exp", [w])
        back = _ok(run, "cplx.ln", [e]) if e else None
        if not _close(back, w, 1e-14 * max(1.0, math.hypot(*w))):
            fails.append(f"ln(exp {w}) = {back}")
    return fails


def prop_abs_multiplicative(run):
    """|z1 z2| = |z1||z2| and |z1/z2| = |z1|/|z2|."""
    rng = random.Random(2)
    fails = []
    for _ in range(40):
        a, b = _rand_log_z(rng, -60, 60), _rand_log_z(rng, -60, 60)
        aa, ab = _ok(run, "cplx.abs", [a]), _ok(run, "cplx.abs", [b])
        m = _ok(run, "cplx.mul", [a, b])
        q = _ok(run, "cplx.div", [a, b])
        am = _ok(run, "cplx.abs", [m]) if m else None
        aq = _ok(run, "cplx.abs", [q]) if q else None
        if am is None or abs(am - aa * ab) > 1e-15 * aa * ab * 4:
            fails.append(f"|{a}*{b}| = {am}, |a||b| = {aa * ab}")
        if aq is None or abs(aq - aa / ab) > 1e-15 * aa / ab * 6:
            fails.append(f"|{a}/{b}| = {aq}, |a|/|b| = {aa / ab}")
    return fails


def prop_conj(run):
    """conj is an involution, conj(z1 z2) = conj z1 conj z2, z conj z = |z|^2."""
    rng = random.Random(3)
    fails = []
    for _ in range(30):
        a, b = _rand_z(rng, -100, 100), _rand_z(rng, -100, 100)
        ca = _ok(run, "cplx.conj", [a])
        cca = _ok(run, "cplx.conj", [ca])
        if cca != a:
            fails.append(f"conj(conj {a}) = {cca}")
        lhs = _ok(run, "cplx.conj", [_ok(run, "cplx.mul", [a, b])])
        rhs = _ok(run, "cplx.mul", [ca, _ok(run, "cplx.conj", [b])])
        if lhs != rhs:
            fails.append(f"conj({a}*{b}) = {lhs} vs {rhs}")
        zz = _ok(run, "cplx.mul", [a, ca])
        n2 = _ok(run, "cplx.norm_sq", [a])
        if zz is None or abs(zz[0] - n2) > 4e-16 * n2 or zz[1] != 0.0:
            fails.append(f"{a} conj {a} = {zz}, norm_sq = {n2}")
    return fails


def prop_sqrt_principal(run):
    """sqrt(z)^2 = z and Re sqrt(z) >= 0 (principal branch)."""
    rng = random.Random(4)
    fails = []
    for _ in range(40):
        z = _rand_log_z(rng, -100, 100)
        if abs(z[0]) > 10 * abs(z[1]):  # outside the KNOWN_DEFECTS cancellation zone
            z[1] = math.copysign(abs(z[0]) / rng.uniform(1, 10), z[1])
        s = _ok(run, "cplx.sqrt", [z])
        if s is None or s[0] < 0 or math.copysign(1.0, s[1]) != math.copysign(1.0, z[1]):
            fails.append(f"sqrt({z}) = {s} not principal")
            continue
        sq = _ok(run, "cplx.mul", [s, s])
        if not _close(sq, z, 1e-15 * 4 * math.hypot(*z)):
            fails.append(f"sqrt({z})^2 = {sq}")
    return fails


def _sign_ok(got, want):
    """Componentwise: values within normwise tol, and the sign of an exact zero."""
    if got is None:
        return False
    tol = 4e-16 * abs(want) if want != 0 else 0.0
    if abs(complex(*got) - want) > max(tol, 1e-300):
        return False
    for g, w in ((got[0], want.real), (got[1], want.imag)):
        if w == 0.0 and (g != 0.0 or math.copysign(1.0, g) != math.copysign(1.0, w)):
            return False
    return True


def prop_branch_cuts_vs_cmath(run):
    """ln / sqrt / arg / pow_real on and either side of the negative real axis,
    with signed zeros, follow the C99 / cmath convention exactly."""
    fails = []
    xs = [0.5, 1.0, 4.0, 1e-300, 1e300, 2.0 ** -1074]
    pts = []
    for x in xs:
        for y in (0.0, -0.0, 1e-300, -1e-300):
            pts += [(-x, y), (x, y)]
    for y in (0.0, -0.0, 1.0, -1.0):
        pts += [(0.0, y), (-0.0, y)]
    for re, im in pts:
        z = complex(re, im)
        for op, fn in (("cplx.ln", cmath.log), ("cplx.sqrt", cmath.sqrt)):
            if op == "cplx.ln" and re == 0 and im == 0:
                continue
            if op == "cplx.sqrt" and abs(im) == 1e-300 and abs(re) >= 0.5:
                continue  # componentwise cancellation defect, see KNOWN_DEFECTS
            got = _ok(run, op, [[re, im]])
            if not _sign_ok(got, fn(z)):
                fails.append(f"{op}([{re!r}, {im!r}]) = {got}, cmath {fn(z)!r}")
        a = _ok(run, "cplx.arg", [[re, im]])
        want = math.atan2(im, re)
        if a is None or a != want or math.copysign(1.0, a) != math.copysign(1.0, want):
            fails.append(f"arg([{re!r}, {im!r}]) = {a!r}, atan2 {want!r}")
    for re, im in [(-8.0, 0.0), (-8.0, -0.0), (-1.0, 0.0), (-1.0, -0.0), (-2.5, 1e-300), (-2.5, -1e-300)]:
        for p in (THIRD, 0.5, 1.5, -0.25):
            got = _ok(run, "cplx.pow_real", [[re, im], p])
            want = complex(re, im) ** p
            if got is None or abs(complex(*got) - want) > 1e-14 * abs(want) \
                    or math.copysign(1.0, got[1]) != math.copysign(1.0, want.imag):
                fails.append(f"pow_real([{re!r},{im!r}], {p}) = {got}, cmath {want!r}")
    return fails


def prop_signed_zero_outputs(run):
    """Zero signs on the real axis: conj, sqrt and ln keep -0.0 as C99 does."""
    fails = []
    checks = [("cplx.conj", [[5, 0.0]], (5.0, -0.0)), ("cplx.conj", [[5, -0.0]], (5.0, 0.0)),
              ("cplx.sqrt", [[4, -0.0]], (2.0, -0.0)), ("cplx.sqrt", [[4, 0.0]], (2.0, 0.0)),
              ("cplx.ln", [[2, -0.0]], (math.log(2), -0.0)), ("cplx.sqrt", [[-0.0, -0.0]], (0.0, -0.0)),
              ("cplx.cos", [[0, 0]], (1.0, -0.0)), ("cplx.sin", [[-0.0, 0]], (-0.0, 0.0))]
    for op, args, want in checks:
        got = _ok(run, op, args)
        if got is None or got != list(want) or any(
                math.copysign(1.0, g) != math.copysign(1.0, w) for g, w in zip(got, want)):
            fails.append(f"{op}{args} = {got!r}, C99 {want!r}")
    for z in ([5, 0.0], [5, -0.0]):  # C99 cmath agrees with the two lines above
        if complex(*z).conjugate().imag != -z[1]:
            fails.append("reference cmath disagrees")
    return fails


def prop_trig_identities(run):
    """sin^2 + cos^2 = 1, sinh(z) = -i sin(iz), cosh(z) = cos(iz), tan = sin/cos."""
    rng = random.Random(5)
    fails = []
    for _ in range(25):
        z = _rand_z(rng, -2, 2)
        s, c = _ok(run, "cplx.sin", [z]), _ok(run, "cplx.cos", [z])
        s2, c2 = complex(*s) ** 2, complex(*c) ** 2
        if abs(s2 + c2 - 1) > 1e-14 * (abs(s2) + abs(c2)):
            fails.append(f"sin^2+cos^2 at {z} = {s2 + c2}")
        iz = [-z[1], z[0]]
        sh = _ok(run, "cplx.sinh", [z])
        siz = complex(*_ok(run, "cplx.sin", [iz]))
        if abs(complex(*sh) - (-1j) * siz) > 4e-16 * 4 * abs(siz):
            fails.append(f"sinh({z}) = {sh} vs -i sin(iz) = {-1j * siz}")
        ch = _ok(run, "cplx.cosh", [z])
        ciz = complex(*_ok(run, "cplx.cos", [iz]))
        if abs(complex(*ch) - ciz) > 4e-16 * 4 * abs(ciz):
            fails.append(f"cosh({z}) = {ch} vs cos(iz) = {ciz}")
        t = _ok(run, "cplx.tan", [z])
        if t is None or abs(complex(*t) - complex(*s) / complex(*c)) > 1e-15 * 4 * abs(complex(*t)):
            fails.append(f"tan({z}) = {t} vs sin/cos")
        th = _ok(run, "cplx.tanh", [z])
        tiz = complex(*_ok(run, "cplx.tan", [iz]))
        if th is None or abs(complex(*th) - (-1j) * tiz) > 1e-15 * 4 * abs(tiz):
            fails.append(f"tanh({z}) = {th} vs -i tan(iz) = {-1j * tiz}")
    return fails


def prop_div_mul_recip(run):
    """(a b) / b = a, recip(recip z) = z, a / b = a * recip(b)."""
    rng = random.Random(6)
    fails = []
    for _ in range(30):
        a, b = _rand_log_z(rng, -40, 40), _rand_log_z(rng, -40, 40)
        m = _ok(run, "cplx.mul", [a, b])
        back = _ok(run, "cplx.div", [m, b])
        if not _close(back, a, 1e-15 * 8 * math.hypot(*a)):
            fails.append(f"({a}*{b})/{b} = {back}")
        rr = _ok(run, "cplx.recip", [_ok(run, "cplx.recip", [b])])
        if not _close(rr, b, 1e-15 * 8 * math.hypot(*b)):
            fails.append(f"recip(recip {b}) = {rr}")
        q = complex(*_ok(run, "cplx.div", [a, b]))
        q2 = complex(*_ok(run, "cplx.mul", [a, _ok(run, "cplx.recip", [b])]))
        if abs(q - q2) > 1e-15 * 8 * abs(q):
            fails.append(f"{a}/{b} = {q} vs a*recip(b) = {q2}")
    return fails


def prop_pow_consistency(run):
    """pow_int(z, n) = mpmath z^n; pow_int(z, n) pow_int(z, -n) = 1; pow_real(z, n) ~ pow_int(z, n)."""
    rng = random.Random(7)
    fails = []
    for _ in range(25):
        z = _rand_z(rng, -2, 2)
        n = rng.randint(-40, 40)
        got = _ok(run, "cplx.pow_int", [z, n])
        want = m_pow_int(z, n)
        if not _close(got, want, nt(want, 1e-14)):
            fails.append(f"pow_int({z}, {n}) = {got}, want {want}")
        neg = _ok(run, "cplx.pow_int", [z, -n])
        if got and neg and abs(complex(*got) * complex(*neg) - 1) > 1e-13:
            fails.append(f"pow_int({z},{n})*pow_int({z},{-n}) != 1")
        pr = _ok(run, "cplx.pow_real", [z, float(n)])
        if not _close(pr, want, nt(want, 1e-13)):
            fails.append(f"pow_real({z}, {float(n)}) = {pr}, want {want}")
        p = rng.uniform(-5, 5)
        pr = _ok(run, "cplx.pow_real", [z, p])
        want = m_pow_real(z, p)
        if not _close(pr, want, nt(want, 1e-14)):
            fails.append(f"pow_real({z}, {p}) = {pr}, want {want}")
    return fails


def prop_polar_and_degrees(run):
    """to_polar -> from_polar round trip; *_deg ops agree with the radian ops;
    rotate preserves |z|; scale multiplies |z| by |factor|; normalize has |.| = 1."""
    rng = random.Random(8)
    fails = []
    for _ in range(25):
        z = _rand_log_z(rng, -50, 50)
        r, t = _ok(run, "cplx.to_polar", [z])
        back = _ok(run, "cplx.from_polar", [r, t])
        if not _close(back, z, 1e-15 * 4 * r):
            fails.append(f"from_polar(to_polar {z}) = {back}")
        rd, td = _ok(run, "cplx.to_polar_deg", [z])
        pd = _ok(run, "cplx.phase_deg", [z])
        if rd != r or td != pd or abs(td - math.degrees(t)) > 1e-15 * 180:
            fails.append(f"to_polar_deg({z}) = {[rd, td]} vs phase_deg {pd}, to_polar {[r, t]}")
        d = rng.uniform(-720, 720)
        a = _ok(run, "cplx.rotate_deg", [z, d])
        b = m_rotate_deg(z, d)
        if not _close(a, b, 1e-15 * 2 * r):
            fails.append(f"rotate_deg({z}, {d}) = {a}, want {b}")
        a = _ok(run, "cplx.rotate", [z, d / 100])
        if a is None or abs(math.hypot(*a) - r) > 1e-15 * 4 * r:
            fails.append(f"|rotate({z})| = {a}")
        f = rng.uniform(-10, 10)
        s = _ok(run, "cplx.scale", [z, f])
        if s != [z[0] * f, z[1] * f]:
            fails.append(f"scale({z}, {f}) = {s}")
        u = _ok(run, "cplx.normalize", [z])
        if u is None or abs(math.hypot(*u) - 1) > 4e-16 or abs(math.atan2(u[1], u[0]) - t) > 4e-16 * 4:
            fails.append(f"normalize({z}) = {u}")
        fp = _ok(run, "cplx.from_polar_deg", [r, d])
        want = m_polar_deg(r, d)
        if not _close(fp, want, 1e-15 * 2 * r):
            fails.append(f"from_polar_deg({r}, {d}) = {fp}, want {want}")
    return fails


def prop_approx_eq_semantics(run):
    """approx_eq(a, b, e) = (|a - b| <= e) with |a - b| exact, away from the
    rounding boundary; symmetric in (a, b); reflexive with e = 0."""
    rng = random.Random(9)
    fails = []
    for _ in range(40):
        a = _rand_z(rng, -10, 10)
        b = [a[0] + rng.uniform(-1e-3, 1e-3), a[1] + rng.uniform(-1e-3, 1e-3)]
        dist = mpmath.sqrt((mpmath.mpf(a[0]) - b[0]) ** 2 + (mpmath.mpf(a[1]) - b[1]) ** 2)
        e = rng.uniform(0, 2e-3)
        if abs(dist - e) <= 1e-12 * e:
            continue
        want = bool(dist <= e)
        g1 = _ok(run, "cplx.approx_eq", [a, b, e])
        g2 = _ok(run, "cplx.approx_eq", [b, a, e])
        if g1 is not want or g2 is not want:
            fails.append(f"approx_eq({a}, {b}, {e}) = {g1}/{g2}, |a-b| = {float(dist)}")
        if _ok(run, "cplx.approx_eq", [a, a, 0]) is not True:
            fails.append(f"approx_eq({a}, {a}, 0) not true")
    return fails


def prop_predicates(run):
    """is_real <=> im == 0; is_imag <=> re == 0 and im != 0; from_real / from_imag land there."""
    rng = random.Random(10)
    fails = []
    for _ in range(20):
        x = rng.choice([0.0, -0.0, rng.uniform(-5, 5), 5e-324])
        y = rng.choice([0.0, -0.0, rng.uniform(-5, 5), -5e-324])
        if _ok(run, "cplx.is_real", [[x, y]]) is not (y == 0.0):
            fails.append(f"is_real([{x}, {y}])")
        if _ok(run, "cplx.is_imag", [[x, y]]) is not (x == 0.0 and y != 0.0):
            fails.append(f"is_imag([{x}, {y}])")
        if _ok(run, "cplx.is_real", [_ok(run, "cplx.from_real", [x])]) is not True:
            fails.append(f"is_real(from_real({x})) false")
        if y != 0.0 and _ok(run, "cplx.is_imag", [_ok(run, "cplx.from_imag", [y])]) is not True:
            fails.append(f"is_imag(from_imag({y})) false")
    return fails


PROPERTIES = [
    prop_accuracy_sweep,
    prop_exp_ln_inverse,
    prop_abs_multiplicative,
    prop_conj,
    prop_sqrt_principal,
    prop_branch_cuts_vs_cmath,
    prop_signed_zero_outputs,
    prop_trig_identities,
    prop_div_mul_recip,
    prop_pow_consistency,
    prop_polar_and_degrees,
    prop_approx_eq_semantics,
    prop_predicates,
]
