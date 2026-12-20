"""Theme v2.2 Numerical methods - the num.* and series.* families.

Covers the 35 visible num.* operations (src/numerical.rs, src/advanced_numerical.rs,
num.round_sigfig in src/math_v14.rs) and the 16 series.* operations
(src/series.rs). num.lerp and num.root_mean_square_error are hidden aliases of
math.lerp / stat.rmse (registry_v15 hidden table) and are not covered here.

Every expected value is computed here from the method's definition, never
copied from the engine:
- sample-based rules (trapezoid, Simpson, finite differences, Richardson,
  Newton step, interpolation, Euler transform, Aitken, Taylor/power partial
  sums, geometric sums, ODE steppers) in exact rational arithmetic
  (fractions.Fraction) on the exact binary value of every input, then rounded
  once to float;
- iterative root finders (secant, false position, Newton) replayed with mpmath
  at 50 digits, bisection replayed exactly in dyadic rationals;
- logspace / geomspace / Fourier evaluation with mpmath;
- Fourier coefficients from numpy's FFT and Chebyshev coefficients from
  numpy.polynomial.chebyshev (different algorithms from the engine's direct
  sums).
PROPERTIES additionally check the convergence order each rule promises
(error ratio when the step halves) and reproduction laws.

Conventions taken from the implementation:
- Expressions are objects {"e": text, "v": {name: number}?}. The formula
  language has only numbers, variables, + - * / % ^ and parentheses (no
  functions, no constants); single-variable ops bind x, the ODE ops bind x and
  y. An unknown name is VAR, a syntax error EXPR, a zero divisor DIV0.
- num.bisect(expr, lo, hi, tol=1e-10, max_iter=128) stops when |f(mid)| <= tol
  or hi-lo <= tol and otherwise returns the midpoint after max_iter halvings.
- num.newton(expr, x0, tol=1e-10, max_iter=64) uses a central-difference
  derivative with h = 1e-6 (1+|x|); after max_iter steps it returns the iterate.
- num.secant / num.false_position give NO_CONVERGE after max_iter (default
  100); a flat secant / no sign change is DOMAIN.
- num.backward_diff deliberately returns the same list as num.forward_diff
  (summary: "same formula as forward_diff in this code").
- num.round_sigfig rounds the exact binary value half-to-even (Rust's
  exponent formatter); sig figs 1..15.
- series.taylor_eval is series.power_eval; coefficients are lowest order first.
- series.chebyshev_coefficients returns c with c[0] already halved, so the
  approximation is sum c_k T_k(t), t = (2x-lo-hi)/(hi-lo).

Accuracy decisions:
- series.taylor_exp/sin/cos sum the terms forward in float. For alternating
  large-|x| sums the tolerance is the method's forward-summation error bound
  (a few eps times the sum of |terms|), stated per case.
- num.geomspace multiplies a by powers of a rounded ratio; it is checked
  elementwise with a relative tolerance in a property. Its endpoint is not
  pinned to `stop` (KNOWN_DEFECTS).
"""
from __future__ import annotations

import functools
import math
import operator
import random
from fractions import Fraction

import mpmath
import numpy as np
from numpy.polynomial import chebyshev as npcheb

mpmath.mp.dps = 50
EPS = 2.0 ** -52
F = Fraction


def fl(q) -> float:
    return float(q)


def rel(x: float, r: float = 1e-13) -> float:
    return r * abs(x)


def rel1(x: float, r: float = 1e-13) -> float:
    return r * max(1.0, abs(x))


def E(text: str, **v) -> dict:
    return {"e": text, "v": v} if v else {"e": text}


# --------------------------------------------------------------------------
# reference implementations of the methods (exact rationals)
# --------------------------------------------------------------------------


def trap_samples(xs, ys):
    xs, ys = [F(x) for x in xs], [F(y) for y in ys]
    return sum((xs[i] - xs[i - 1]) * (ys[i] + ys[i - 1]) / 2 for i in range(1, len(xs)))


def cum_trap(xs, ys):
    xs, ys = [F(x) for x in xs], [F(y) for y in ys]
    out, s = [F(0)], F(0)
    for i in range(1, len(xs)):
        s += (xs[i] - xs[i - 1]) * (ys[i] + ys[i - 1]) / 2
        out.append(s)
    return [fl(v) for v in out]


def simpson_samples(ys, dx):
    ys, dx = [F(y) for y in ys], F(dx)
    n = len(ys) - 1
    s = ys[0] + ys[n] + sum((4 if i % 2 else 2) * ys[i] for i in range(1, n))
    return s * dx / 3


def trap_rule(f, a, b, n):
    a, b = F(a), F(b)
    h = (b - a) / n
    return h * ((f(a) + f(b)) / 2 + sum(f(a + i * h) for i in range(1, n)))


def mid_rule(f, a, b, n):
    a, b = F(a), F(b)
    h = (b - a) / n
    return h * sum(f(a + (2 * i + 1) * h / 2) for i in range(n))


def simpson_rule(f, a, b, n):
    a, b = F(a), F(b)
    h = (b - a) / n
    return h / 3 * (f(a) + f(b) + sum((4 if i % 2 else 2) * f(a + i * h) for i in range(1, n)))


def central(f, x, h):
    x, h = F(x), F(h)
    return (f(x + h) - f(x - h)) / (2 * h)


def second_central(f, x, h):
    x, h = F(x), F(h)
    return (f(x + h) - 2 * f(x) + f(x - h)) / (h * h)


def richardson_d(f, x, h):
    return (4 * central(f, x, F(h) / 2) - central(f, x, h)) / 3


def euler_ode(f, x0, y0, x1, n):
    x, y = F(x0), F(y0)
    h = (F(x1) - x) / n
    for _ in range(n):
        y += h * f(x, y)
        x += h
    return y


def rk4_ode(f, x0, y0, x1, n):
    x, y = F(x0), F(y0)
    h = (F(x1) - x) / n
    for _ in range(n):
        k1 = f(x, y)
        k2 = f(x + h / 2, y + h * k1 / 2)
        k3 = f(x + h / 2, y + h * k2 / 2)
        k4 = f(x + h, y + h * k3)
        y += h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
        x += h
    return y


def lagrange(xs, ys, q):
    xs, ys, q = [F(x) for x in xs], [F(y) for y in ys], F(q)
    s = F(0)
    for i in range(len(xs)):
        t = ys[i]
        for j in range(len(xs)):
            if i != j:
                t *= (q - xs[j]) / (xs[i] - xs[j])
        s += t
    return s


def interp_linear(xs, ys, q):
    xs, ys, q = [F(x) for x in xs], [F(y) for y in ys], F(q)
    for i in range(1, len(xs)):
        if xs[i - 1] <= q <= xs[i]:
            return ys[i - 1] + (ys[i] - ys[i - 1]) * (q - xs[i - 1]) / (xs[i] - xs[i - 1])
    raise ValueError


def diffs(ys, h):
    return [fl((F(ys[i + 1]) - F(ys[i])) / F(h)) for i in range(len(ys) - 1)]


def cdiffs(ys, h):
    return [fl((F(ys[i + 1]) - F(ys[i - 1])) / (2 * F(h))) for i in range(1, len(ys) - 1)]


def bisect_ref(f, lo, hi, tol, max_iter):
    """Bisection in exact dyadic rationals (every midpoint is a float)."""
    lo, hi, tol = F(lo), F(hi), F(tol)
    flo, fhi = f(lo), f(hi)
    if flo == 0:
        return lo
    if fhi == 0:
        return hi
    for _ in range(max_iter):
        mid = (lo + hi) / 2
        fm = f(mid)
        if abs(fm) <= tol or hi - lo <= tol:
            return mid
        if (flo > 0) != (fm > 0) and fm != 0:
            hi = mid
        else:
            lo, flo = mid, fm
    return (lo + hi) / 2


def newton_ref(f, df, x0, n):
    x = mpmath.mpf(x0)
    for _ in range(n):
        x = x - f(x) / df(x)
    return x


def secant_ref(f, x0, x1, tol=1e-10, max_iter=100):
    x0, x1 = mpmath.mpf(x0), mpmath.mpf(x1)
    for _ in range(max_iter):
        f0, f1 = f(x0), f(x1)
        x2 = x1 - f1 * (x1 - x0) / (f1 - f0)
        if abs(x2 - x1) <= tol:
            return x2
        x0, x1 = x1, x2
    raise ValueError("no convergence")


def false_position_ref(f, a, b, tol=1e-10, max_iter=100):
    a, b = mpmath.mpf(a), mpmath.mpf(b)
    fa, fb = f(a), f(b)
    for _ in range(max_iter):
        c = (a * fb - b * fa) / (fb - fa)
        fc = f(c)
        if abs(fc) <= tol:
            return c
        if fa * fc < 0:
            b, fb = c, fc
        else:
            a, fa = c, fc
    raise ValueError("no convergence")


def poly_eval(coeffs, x, center=0):
    z = F(x) - F(center)
    return sum(F(c) * z**k for k, c in enumerate(coeffs))


def taylor_terms(kind, x, n):
    x = F(x)
    if kind == "exp":
        return [x**k / math.factorial(k) for k in range(n)]
    if kind == "sin":
        return [(-1) ** k * x ** (2 * k + 1) / math.factorial(2 * k + 1) for k in range(n)]
    return [(-1) ** k * x ** (2 * k) / math.factorial(2 * k) for k in range(n)]


def taylor_case(kind, x, n):
    terms = taylor_terms(kind, x, n)
    want = fl(sum(terms))
    bound = 4 * (n + 2) * EPS * fl(sum(abs(t) for t in terms))
    return (f"series.taylor_{kind}", [x, n], want, max(bound, rel(want, 1e-15)))


def euler_transform_ref(a):
    """sum_k 2^-(k+1) sum_j (-1)^j C(k,j) a_j  (binomial form, not iterated differences)."""
    a = [F(v) for v in a]
    n = len(a)
    return sum(
        F(1, 2 ** (k + 1)) * sum((-1) ** j * math.comb(k, j) * a[j] for j in range(k + 1))
        for k in range(n)
    )


def aitken_ref(seq):
    a, b, c = (F(v) for v in seq[-3:])
    return a - (b - a) ** 2 / (c - 2 * b + a)


def geometric_ref(a, r, n):
    a, r = F(a), F(r)
    return sum(a * r**k for k in range(n))


def convergence_ref(xs, abs_tol=1e-9, rel_tol=1e-6):
    p, q, s = (F(v) for v in xs[-3:])
    d1, d2 = abs(q - p), abs(s - q)
    scale = max(abs(s), abs(q))
    return {
        "value": fl(s),
        "delta": fl(d2),
        "ratio": fl(d2 / d1) if d1 else 0.0,
        "converged": d2 <= max(F(abs_tol), F(rel_tol) * scale),
    }


def fourier_ref(ys, k):
    n = len(ys)
    c = np.fft.fft(np.array(ys, dtype=float))
    a, b = [], []
    for j in range(k + 1):
        end = j == 0 or (n % 2 == 0 and j == n // 2)
        s = 1.0 / n if end else 2.0 / n
        a.append(float(c[j].real) * s)
        b.append(0.0 if end else float(-c[j].imag) * s)
    return a, b


def fourier_eval_ref(a, b, x, period=2 * math.pi):
    x, p = mpmath.mpf(x), mpmath.mpf(period)
    s = mpmath.mpf(a[0])
    for k in range(1, len(a)):
        th = 2 * mpmath.pi * k * x / p
        s += a[k] * mpmath.cos(th) + b[k] * mpmath.sin(th)
    return float(s)


def cheb_interp_ref(func, lo, hi, n):
    """Coefficients of the degree n-1 interpolant at first-kind Chebyshev points."""
    mapped = lambda t: func((lo + hi) / 2 + (hi - lo) * t / 2)  # noqa: E731
    return list(npcheb.chebinterpolate(np.vectorize(mapped), n - 1))


def cheb_eval_ref(c, lo, hi, x):
    q = (2 * F(x) - F(lo) - F(hi)) / (F(hi) - F(lo))
    t = mpmath.mpf(q.numerator) / q.denominator
    return float(sum(mpmath.mpf(ck) * mpmath.chebyt(k, t) for k, ck in enumerate(c)))


def sigfig_ref(x, n):
    from decimal import ROUND_HALF_EVEN, Decimal

    d = Decimal(x)
    q = Decimal(1).scaleb(d.adjusted() - n + 1)
    r = d.quantize(q, rounding=ROUND_HALF_EVEN)
    return float(r)


# polynomial right-hand sides as (engine text, exact reference)
P = {
    "x*x-2": lambda x: x * x - 2,
    "x^3-2*x-5": lambda x: x**3 - 2 * x - 5,
    "x*x": lambda x: x * x,
    "x^3": lambda x: x**3,
    "x^4": lambda x: x**4,
    "x^5": lambda x: x**5,
    "x^6": lambda x: x**6,
    "1/(1+x*x)": lambda x: 1 / (1 + x * x),
    "3*x^2-2*x+1": lambda x: 3 * x * x - 2 * x + 1,
}
SQRT2 = float(mpmath.sqrt(2))
# real root of x^3-2x-5 (Newton's classic example)
R3 = float(mpmath.findroot(lambda t: t**3 - 2 * t - 5, 2))

# --------------------------------------------------------------------------
# value cases
# --------------------------------------------------------------------------

_cases: list = []


def add(op, args, want, tol):
    _cases.append((op, args, want, tol))


# ---- num.inv_lerp / num.map_range ----
add("num.inv_lerp", [0, 10, 2.5], fl((F(2.5) - 0) / 10), 0)
add("num.inv_lerp", [10, 0, 2.5], fl((F(2.5) - 10) / (0 - 10)), 0)
add("num.inv_lerp", [-3, 5, 9], fl(F(12) / 8), 0)            # extrapolation, t > 1
add("num.inv_lerp", [1, 2, 0.1], fl((F(0.1) - 1) / 1), 1e-16)
add("num.inv_lerp", [1e-300, 3e-300, 2e-300], fl((F(2e-300) - F(1e-300)) / (F(3e-300) - F(1e-300))), 1e-15)
add("num.map_range", [5, 0, 10, 0, 100], 50.0, 0)
add("num.map_range", [5, 0, 10, 100, 0], 50.0, 0)
add("num.map_range", [-1, 0, 4, 10, 20], fl(10 + F(-1) * 10 / 4), 0)
add("num.map_range", [0.3, 0, 1, -1, 1], fl(-1 + F(0.3) * 2), 1e-15)
add("num.map_range", [2, 2, 3, 7, 9], 7.0, 0)

# ---- num.trapezoid (x, y samples) ----
for xs, ys in [([0, 1, 2], [0, 1, 4]), ([0, 0.5, 2, 3], [1, -1, 2, 5]), ([3, 1], [1, 1]),
               ([0, 1], [5, 5]), ([-1e-3, 0, 2e-3], [1e3, 2e3, -1e3])]:
    add("num.trapezoid", [xs, ys], fl(trap_samples(xs, ys)), rel1(fl(trap_samples(xs, ys)), 1e-15))

# ---- num.simpson_uniform (y samples, dx) ----
for ys, dx in [([0, 1, 4], 1), ([0, 1, 8, 27, 64], 1), ([1, 2, 3], 0.5), ([1, 4, 9, 16, 25], -0.25),
               ([0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7], 0.1)]:
    want = fl(simpson_samples(ys, dx))
    add("num.simpson_uniform", [ys, dx], want, rel1(want, 1e-15))
# Simpson integrates x^3 on [0,4] exactly with 4 panels: 64
add("num.simpson_uniform", [[0, 1, 8, 27, 64], 1], 64.0, 0)

# ---- num.derivative3 / num.derivative5 ----
add("num.derivative3", [1, 9, 2], fl(F(9 - 1) / 4), 0)
add("num.derivative3", [0.1, 0.3, 0.1], fl((F(0.3) - F(0.1)) / (2 * F(0.1))), 1e-15)
add("num.derivative3", [5, 5, 1e-8], 0.0, 0)
add("num.derivative3", [3, 1, -0.5], fl(F(1 - 3) / F(-1)), 0)
add("num.derivative5", [-8, -1, 1, 8, 1], fl(F(-8 - 8 * -1 + 8 * 1 - 8) / 12), 0)
_x5 = [F(1.0 + k * 0.125) ** 5 for k in (-2, -1, 1, 2)]  # x^5 around 1 with h = 1/8 (exact)
add("num.derivative5", [fl(v) for v in _x5] + [0.125], fl((_x5[0] - 8 * _x5[1] + 8 * _x5[2] - _x5[3]) / (12 * F(0.125))), 1e-14)
add("num.derivative5", [2, 2, 2, 2, 0.01], 0.0, 0)

# ---- num.bisect ----
add("num.bisect", [E("x*x-2"), 0, 2, 1e-300, 5], fl(bisect_ref(P["x*x-2"], 0, 2, 1e-300, 5)), 0)
add("num.bisect", [E("x*x-2"), 0, 2, 1e-300, 20], fl(bisect_ref(P["x*x-2"], 0, 2, 1e-300, 20)), 0)
add("num.bisect", [E("x*x-2"), 0, 2], SQRT2, 1e-10)
add("num.bisect", [E("x*x-a", a=2), -2, 0], -SQRT2, 1e-10)
add("num.bisect", [E("x-1"), 0, 2], 1.0, 0)                    # first midpoint is the root
add("num.bisect", [E("x"), 0, 5], 0.0, 0)                      # root at lo returned as is
add("num.bisect", [E("x-5"), 0, 5], 5.0, 0)                    # root at hi
add("num.bisect", [E("x^3-2*x-5"), 2, 3, 1e-12], R3, 1e-12)

# ---- num.integrate (composite trapezoid, default 1024 steps) ----
for e, a, b, n in [("x*x", 0, 1, 4), ("x*x", 0, 1, None), ("x^3", -1, 2, 3), ("3*x^2-2*x+1", 2, -1, 7),
                   ("1/(1+x*x)", 0, 1, 64)]:
    want = fl(trap_rule(P[e], a, b, n or 1024))
    add("num.integrate", [E(e), a, b] + ([n] if n else []), want, rel1(want, 1e-13))
add("num.integrate", [E("c", c=2.5), 1, 3, 1], 5.0, 0)

# ---- num.derivative_expr (central difference, default h = 1e-5 (1+|x|)) ----
add("num.derivative_expr", [E("x^3"), 1, 0.5], fl(central(P["x^3"], 1, 0.5)), 1e-15)
add("num.derivative_expr", [E("x^3"), -2, 0.25], fl(central(P["x^3"], -2, 0.25)), 1e-14)
add("num.derivative_expr", [E("x*x"), 3], 6.0, 1e-9)       # exact for quadratics up to rounding
add("num.derivative_expr", [E("k*x", k=-4), 100, 2], -4.0, 1e-15)
_hd = 1e-5 * (1 + 2.0)
add("num.derivative_expr", [E("x^4"), 2], fl(central(P["x^4"], 2, _hd)), 1e-8)

# ---- num.newton ----
_f2 = lambda x: x * x - 2  # noqa: E731
_d2 = lambda x: 2 * x  # noqa: E731
for k in (1, 2, 3):
    add("num.newton", [E("x*x-2"), 1, 1e-300, k], float(newton_ref(_f2, _d2, 1, k)), 1e-9)
add("num.newton", [E("x*x-2"), 1], SQRT2, 1e-10)
add("num.newton", [E("x*x-2"), -3], -SQRT2, 1e-10)
add("num.newton", [E("x^3-2*x-5"), 2], R3, 1e-10)
add("num.newton", [E("x-7"), 7], 7.0, 0)                        # already a root
add("num.newton", [E("x*x-a", a=1e6), 1000.5, 1e-12], 1000.0, 1e-9)

# ---- num.round_sigfig ----
for x, n in [(1234.567, 3), (0.012345, 3), (-9876.5, 2), (125, 2), (2.5, 1), (0.125, 2), (1e-300 * 3.14159, 3),
             (1.7976931348623157e308, 6), (123456789012345.6, 15), (0.1, 1), (9.99, 2), (-0.0004449, 3)]:
    add("num.round_sigfig", [x, n], sigfig_ref(x, n), 0)
add("num.round_sigfig", [0, 4], 0.0, 0)

# ---- error metrics ----
for exact, approx in [(10, 9.5), (-4, -5), (3, 3), (0.1, 0.30000000000000004), (1e-200, 2e-200)]:
    d = abs(F(approx) - F(exact))
    add("num.absolute_error", [exact, approx], fl(d), 0)
    add("num.relative_error", [exact, approx], fl(d / abs(F(exact))), rel(fl(d / abs(F(exact))), 4e-16))
    add("num.percent_error", [exact, approx], fl(100 * d / abs(F(exact))), rel(fl(100 * d / abs(F(exact))), 4e-16))
add("num.absolute_error", [0, -2.5], 2.5, 0)

# ---- argmin / argmax (first extreme, 0-based) ----
for xs in [[3, 1, 4, 1, 5, 9, 2, 6], [7], [-1, -1, -1], [2, 9, 9, -5, -5], [1e-300, -1e300, 1e300]]:
    add("num.argmin", [xs], xs.index(min(xs)), 0)
    add("num.argmax", [xs], xs.index(max(xs)), 0)

# ---- finite-difference lists ----
for ys, h in [([1, 4, 9, 16], 1), ([0, 0.5, 0.25], 0.5), ([2, 2], -0.1), ([1e300, -1e300], 1e10)]:
    add("num.forward_diff", [ys, h], diffs(ys, h), max(abs(v) for v in diffs(ys, h)) * 1e-15)
    add("num.backward_diff", [ys, h], diffs(ys, h), max(abs(v) for v in diffs(ys, h)) * 1e-15)
for ys, h in [([1, 4, 9, 16], 1), ([0, 1, 8, 27, 64], 0.5), ([5, 5, 5], 3), ([0.1, 0.2, 0.4], 0.1)]:
    add("num.central_diff", [ys, h], cdiffs(ys, h), max(1, max(abs(v) for v in cdiffs(ys, h))) * 1e-15)

# ---- trapezoid_uniform / cumulative_trapezoid ----
for ys, h in [([1, 2, 3], 1), ([0, 1, 4, 9], 0.5), ([7, 7], 2), ([1, -1, 1, -1, 1], 0.1), ([3, 4, 5], 0)]:
    want = fl(F(h) * (F(ys[0]) / 2 + F(ys[-1]) / 2 + sum(F(v) for v in ys[1:-1])))
    add("num.trapezoid_uniform", [ys, h], want, rel1(want, 1e-15))
for xs, ys in [([0, 1, 2, 3], [0, 1, 4, 9]), ([0, 0.5], [2, 4]), ([1, 0, -1], [1, 2, 3]), ([0, 1e-3, 3e-3], [1e3, 1e3, 0])]:
    want = cum_trap(xs, ys)
    add("num.cumulative_trapezoid", [xs, ys], want, max(abs(v) for v in want) * 1e-15)

# ---- integrate_midpoint / integrate_simpson_expr ----
for e, a, b, n in [("x*x", 0, 1, 1), ("x*x", 0, 1, 4), ("x^3", -1, 2, 6), ("1/(1+x*x)", 0, 1, 50), ("x^4", 1, 0, 3)]:
    want = fl(mid_rule(P[e], a, b, n))
    add("num.integrate_midpoint", [E(e), a, b, n], want, rel1(want, 1e-13))
for e, a, b, n in [("x^3", 0, 2, 2), ("x^4", 0, 1, 2), ("x^4", 0, 1, 10), ("1/(1+x*x)", 0, 1, 16), ("x*x", 3, -1, 4)]:
    want = fl(simpson_rule(P[e], a, b, n))
    add("num.integrate_simpson_expr", [E(e), a, b, n], want, rel1(want, 1e-13))
add("num.integrate_simpson_expr", [E("x^3"), 0, 2, 2], 4.0, 1e-15)  # exact for cubics

# ---- ODE steppers (y' = f(x, y)) ----
ODE = {
    "y": lambda x, y: y,
    "x+y": lambda x, y: x + y,
    "x*y": lambda x, y: x * y,
    "x*x-2*y": lambda x, y: x * x - 2 * y,
}
for e, x0, y0, x1, n in [("y", 0, 1, 1, 4), ("y", 0, 1, 1, 1), ("x+y", 0, 1, 1, 10), ("x*y", 1, 2, 0, 5),
                         ("x*x-2*y", 0, 0.5, 2, 16)]:
    want_e = fl(euler_ode(ODE[e], x0, y0, x1, n))
    want_r = fl(rk4_ode(ODE[e], x0, y0, x1, n))
    add("num.euler_ode", [E(e), x0, y0, x1, n], want_e, rel1(want_e, 1e-13))
    add("num.rk4_ode", [E(e), x0, y0, x1, n], want_r, rel1(want_r, 1e-13))
add("num.euler_ode", [E("x+y+z", z=1), 0, 1, 1, 4], fl(euler_ode(lambda x, y: x + y + 1, 0, 1, 1, 4)), 1e-14)
add("num.rk4_ode", [E("0*y"), 0, -3.5, 10, 3], -3.5, 0)

# ---- interpolation ----
for xs, ys, q in [([0, 1, 2], [1, 3, 2], 0.5), ([0, 1, 2], [1, 3, 2], 2), ([0, 1, 2], [1, 3, 2], 0),
                  ([-1, 0.5, 4], [10, -10, 0], 3.2), ([1, 2], [5, 5], 1.75)]:
    want = fl(interp_linear(xs, ys, q))
    add("num.interpolate_linear", [xs, ys, q], want, rel1(want, 1e-15))
for xs, ys, q in [([0, 1, 2], [1, 3, 2], 0.5), ([0, 1, 2], [0, 1, 4], 5), ([1, 2, 3, 4], [1, 8, 27, 64], 2.5),
                  ([7], [3], 100), ([-1, 0, 1], [1, 0, 1], 0.3), ([0, 0.1, 0.2, 0.3, 0.4], [1, 2, 0, 2, 1], 0.25)]:
    want = fl(lagrange(xs, ys, q))
    add("num.interpolate_lagrange", [xs, ys, q], want, rel1(want, 1e-13))

# ---- linspace / logspace ----
for a, b, n in [(0, 1, 5), (1, 0, 3), (-2, 2, 4), (3, 3, 3), (5, 9, 1), (0, 1, 2), (1e300, -1e300, 3)]:
    want = [fl(F(a) + i * (F(b) - F(a)) / (n - 1)) for i in range(n)] if n > 1 else [float(a)]
    add("num.linspace", [a, b, n], want, max(1.0, max(abs(v) for v in want)) * 4e-16)
for a, b, n, base in [(0, 3, 4, None), (0, 3, 4, 2), (-2, 0, 3, None), (1, 1, 1, None), (0, 1, 5, 16), (2, -1, 4, 0.5)]:
    bb = 10 if base is None else base
    if n == 1:
        want = [float(mpmath.mpf(bb) ** a)]
    else:
        want = [float(mpmath.mpf(bb) ** (mpmath.mpf(a) + i * mpmath.mpf(b - a) / (n - 1))) for i in range(n)]
    add("num.logspace", [a, b, n] + ([base] if base is not None else []), want, max(abs(v) for v in want) * 1e-14)

# ---- geomspace (small ranges here; wide ranges in a property) ----
for a, b, n in [(1, 1000, 4), (2, 2, 3), (1, 16, 5), (3, 1, 2), (7, 9, 1)]:
    want = [float(mpmath.mpf(a) * (mpmath.mpf(b) / a) ** (mpmath.mpf(i) / (n - 1))) for i in range(n)] if n > 1 else [float(a)]
    add("num.geomspace", [a, b, n], want, max(abs(v) for v in want) * 4e-15)

# ---- newton_forward_step ----
for x, fx, dfx, damp in [(1, -1, 2, 1), (1.5, 0.25, 3, 1), (2, 4, -8, 0.5), (0, 1e-300, 1e300, 1), (10, 3, 7, 0)]:
    want = fl(F(x) - F(damp) * F(fx) / F(dfx))
    add("num.newton_forward_step", [x, fx, dfx, damp], want, rel1(want, 4e-16))

# ---- richardson_derivative / second_derivative_expr ----
for e, x, h in [("x^5", 1, 0.5), ("x^4", -1, 0.25), ("x^3", 2, 0.125), ("1/(1+x*x)", 0.5, 0.0625)]:
    want = fl(richardson_d(P[e], x, h))
    add("num.richardson_derivative", [E(e), x, h], want, rel1(want, 1e-13))
add("num.richardson_derivative", [E("x^4"), 1, 0.5], 4.0, 1e-13)  # exact on quartics: error term ~ f^(5)
for e, x, h in [("x^3", 1, 0.5), ("x^4", 2, 0.25), ("x*x", -3, 1), ("1/(1+x*x)", 0, 0.125)]:
    want = fl(second_central(P[e], x, h))
    add("num.second_derivative_expr", [E(e), x, h], want, rel1(want, 1e-13))
add("num.second_derivative_expr", [E("x^3"), 1], 6.0, 1e-6)         # default h = 1e-4
add("num.second_derivative_expr", [E("a*x*x", a=0.5), 7], 1.0, 1e-6)

# ---- secant / false_position ----
_m2 = lambda x: x * x - 2  # noqa: E731
_m3 = lambda x: x**3 - 2 * x - 5  # noqa: E731
add("num.secant", [E("x*x-2"), 1, 2], float(secant_ref(_m2, 1, 2)), 1e-15)
add("num.secant", [E("x*x-2"), 1, 2], SQRT2, 1e-10)
add("num.secant", [E("x^3-2*x-5"), 2, 3, 1e-12], float(secant_ref(_m3, 2, 3, 1e-12)), 1e-15)
add("num.secant", [E("x-a", a=-4.5), 0, 1], -4.5, 0)            # linear: exact in one step
add("num.secant", [E("x*x-2"), -1, -2], -SQRT2, 1e-10)
add("num.false_position", [E("x*x-2"), 1, 2], float(false_position_ref(_m2, 1, 2)), 1e-13)
add("num.false_position", [E("x*x-2"), 1, 2], SQRT2, 1e-10)
add("num.false_position", [E("x^3-2*x-5"), 2, 3, 1e-12], float(false_position_ref(_m3, 2, 3, 1e-12)), 1e-13)
add("num.false_position", [E("2*x-3"), 0, 4], 1.5, 0)            # linear: first chord hits the root
add("num.false_position", [E("x*x-2"), 2, 1], SQRT2, 1e-10)      # reversed bracket still brackets

# ---- series.partial_sum / kahan_sum ----
for xs in [[1, 2, 3, 4], [0.5, 0.25, 0.125], [-1, 1, -1], [7], [1e300, -1e300, 5]]:
    add("series.partial_sum", [xs], fl(sum(F(v) for v in xs)), 0)
add("series.partial_sum", [[]], 0.0, 0)
add("series.partial_sum", [[0.1] * 10], functools.reduce(operator.add, [0.1] * 10), 0)  # plain left-to-right float sum
# (Python >= 3.12 builtin sum() of floats is compensated, so it is not used as the reference)
for xs in [[1, 2, 3, 4], [1.0] + [1e-16] * 10, [0.1] * 10, [1e16, 1, -1e16], [], [-0.5]]:
    want = math.fsum(xs)
    add("series.kahan_sum", [xs], want, 2 * EPS * sum(abs(v) for v in xs))

# ---- series.convergence ----
for args in [[[1, 1.5, 1.75]], [[1, 1.5, 1.75, 1.875]], [[1, 1, 1]], [[0, 2, 2.0000000001]], [[3, 2, 1], 2],
             [[100, 101, 101.00005], 0, 1e-6], [[100, 101, 101.0002], 0, 1e-6]]:
    add("series.convergence", args, convergence_ref(*args), 1e-15)

# ---- series.aitken ----
add("series.aitken", [[1, 1.5, 1.75]], 2.0, 0)                  # geometric partial sums -> exact limit
add("series.aitken", [[5, 1, 1, 1.5, 1.75]], 2.0, 0)            # uses only the last three
_ps = [sum(F((-1) ** k, k + 1) for k in range(n)) for n in (8, 9, 10)]
add("series.aitken", [[fl(v) for v in _ps]], fl(aitken_ref([fl(v) for v in _ps])), 1e-14)
add("series.aitken", [[0.1, 0.3, 0.2]], fl(aitken_ref([0.1, 0.3, 0.2])), 1e-15)

# ---- series.richardson_limit ----
for c, f_, p in [(1, 1.5, 1), (0.5, 0.75, 2), (2, 1, 4), (3.1, 3.14, 0.5), (1, 1, 3)]:
    d = mpmath.mpf(2) ** p - 1
    want = float(mpmath.mpf(f_) + (mpmath.mpf(f_) - c) / d)
    add("series.richardson_limit", [c, f_, p], want, rel1(want, 4e-16))

# ---- series.euler_transform ----
for a in [[1], [1, 0.5, 0.3333333333333333], [1, 1, 1, 1], [1, 0.5, 0.25, 0.125, 0.0625],
          [1 / (k + 1) for k in range(12)], [2, -1, 0.5]]:
    add("series.euler_transform", [a], fl(euler_transform_ref(a)), 1e-14)

# ---- series.geometric_sum ----
for a, r, n in [(1, 0.5, 10), (3, -2, 5), (2, 1, 7), (1, 0.5, 0), (-1.5, 0.1, 3), (1, -1, 4), (1, 0.5, 1000000)]:
    want = fl(geometric_ref(a, r, n)) if n < 1000 else fl(F(a) * (1 - F(r) ** n) / (1 - F(r)))
    add("series.geometric_sum", [a, r, n], want, rel1(want, 1e-15))
for a, r in [(1, 0.5), (2, -0.5), (1, 0), (-3, 0.9)]:
    want = fl(F(a) / (1 - F(r)))
    add("series.geometric_sum", [a, r], want, rel(want, 4e-16))

# ---- series.power_eval / taylor_eval ----
for c, x, ctr in [([1, 2, 3], 2, None), ([1, 2, 3], 2, 1), ([0, 0, 0, 1], -1.5, None), ([], 3, None),
                  ([5], 1e300, None), ([1, -1, 0.5, -1 / 6], 0.1, 0), ([2, 0, -1], 1e5, 1e5)]:
    want = fl(poly_eval(c, x, ctr or 0))
    args = [c, x] + ([ctr] if ctr is not None else [])
    add("series.power_eval", args, want, rel1(want, 1e-15))
    add("series.taylor_eval", args, want, rel1(want, 1e-15))

# ---- series.taylor_exp / sin / cos ----
for kind, x, n in [("exp", 1, 20), ("exp", 1, 1), ("exp", 0.5, 5), ("exp", -1, 25), ("exp", 10, 60), ("exp", -20, 100),
                   ("sin", 1, 10), ("sin", 3, 2), ("sin", 0, 5), ("sin", -10, 40),
                   ("cos", 1, 10), ("cos", 0.5, 1), ("cos", 3.5, 3), ("cos", 20, 60)]:
    add(*taylor_case(kind, x, n))
add("series.taylor_exp", [1, 30], float(mpmath.e), 30 * EPS * math.e)  # converged partial sum vs e, forward-sum bound

# ---- series.fourier_coefficients ----
for ys, k, per in [([1, 2, 3, 4], 2, None), ([0, 1, 0, -1], 1, None), ([3, 3, 3], 1, 2.0), ([1, 0, 2, 5, -1, 4, 0.5], 3, None),
                   ([1, -1], 1, None), ([0.5, 1.5, -2, 4, 1, 0], 0, 10)]:
    a, b = fourier_ref(ys, k)
    want = {"a": a, "b": b, "period": 2 * math.pi if per is None else float(per)}
    add("series.fourier_coefficients", [ys, k] + ([per] if per is not None else []), want, 1e-14)

# ---- series.fourier_eval ----
for a, b, x, per in [([1, 2], [0, 3], 0.7, None), ([0.5, 0, 1], [0, 1, -1], 2.0, None), ([1, 1, 1], [1, 1, 1], 1.25, 5),
                     ([4], [0], 9.0, None), ([0, 1], [0, 0], 0.25, 1)]:
    obj = {"a": a, "b": b} if per is None else {"a": a, "b": b, "period": per}
    want = fourier_eval_ref(a, b, x, 2 * math.pi if per is None else per)
    add("series.fourier_eval", [obj, x], want, rel1(want, 1e-14))

# ---- series.chebyshev_coefficients ----
for e, lo, hi, n, poly in [("x*x", -1, 1, 3, [0, 0, 1]), ("x^3", -1, 1, 4, [0, 0, 0, 1]), ("x^3", -1, 1, 6, [0, 0, 0, 1]),
                           ("3*x^2-2*x+1", -1, 1, 3, [1, -2, 3]), ("5", 0, 10, 2, [5])]:
    c = list(npcheb.poly2cheb(poly)) + [0.0] * (n - len(poly))
    add("series.chebyshev_coefficients", [E(e), lo, hi, n], {"c": c, "lo": float(lo), "hi": float(hi)}, 1e-14)
# a shifted interval and a non-polynomial: compare with numpy's interpolant at first-kind points
for e, lo, hi, n in [("x*x", 0, 2, 4), ("1/(1+x*x)", -1, 1, 9), ("1/(1+x*x)", 2, 5, 6)]:
    fn = lambda t, e=e: fl(P[e](F(float(t))))  # noqa: E731
    add("series.chebyshev_coefficients", [E(e), lo, hi, n], {"c": cheb_interp_ref(fn, lo, hi, n), "lo": float(lo), "hi": float(hi)}, 1e-13)

# ---- series.chebyshev_eval ----
for c, lo, hi, x in [([1], -1, 1, 0.3), ([0.5, 0, 0.5], -1, 1, 0.3), ([1, 2, 3, 4], -1, 1, -0.6), ([1, 2, 3, 4], 0, 4, 3),
                     ([0, 1], 2, 6, 10), ([0.25, -1, 0.5, 0.125, -0.0625], -3, -1, -2.2)]:
    want = cheb_eval_ref(c, lo, hi, x)
    add("series.chebyshev_eval", [{"c": c, "lo": lo, "hi": hi}, x], want, rel1(want, 1e-14))

CASES = _cases

# --------------------------------------------------------------------------
# error contract
# --------------------------------------------------------------------------

_X = E("x*x-2")
ERRORS = [
    # inv_lerp / map_range
    ("num.inv_lerp", [1, 1, 3], "DIV0"), ("num.inv_lerp", [1, 2], "ARG"), ("num.inv_lerp", [1, "2", 3], "TYPE"),
    ("num.map_range", [1, 4, 4, 0, 1], "DIV0"), ("num.map_range", [1, 2, 3, 4], "ARG"), ("num.map_range", [1, 2, 3, 4, None], "TYPE"),
    # trapezoid / simpson / derivative3/5
    ("num.trapezoid", [[0, 1], [1]], "SHAPE"), ("num.trapezoid", [[0], [1]], "SHAPE"), ("num.trapezoid", [[], []], "SHAPE"),
    ("num.trapezoid", [0, [1]], "TYPE"), ("num.trapezoid", [[0, 1]], "ARG"),
    ("num.trapezoid", [[0, 2], [1e308, 1e308]], "NONFINITE"),
    ("num.simpson_uniform", [[1, 2, 3, 4], 1], "SHAPE"), ("num.simpson_uniform", [[1, 2], 1], "SHAPE"),
    ("num.simpson_uniform", [[1, 2, 3], 0], "SHAPE"), ("num.simpson_uniform", [[1, 2, 3]], "ARG"),
    ("num.simpson_uniform", [[1, 2, 3], "1"], "TYPE"),
    ("num.derivative3", [1, 2, 0], "DIV0"), ("num.derivative3", [1, 2], "ARG"),
    ("num.derivative3", [1, 2, 1e-320], "NONFINITE"),
    ("num.derivative5", [1, 2, 3, 4, 0], "DIV0"), ("num.derivative5", [1, 2, 3, 4], "ARG"),
    # bisect
    ("num.bisect", [_X, 2, 0], "DOMAIN"), ("num.bisect", [_X, 1, 1], "DOMAIN"), ("num.bisect", [_X, 0, 2, 0], "DOMAIN"),
    ("num.bisect", [_X, 0, 2, -1], "DOMAIN"), ("num.bisect", [E("x*x+1"), -1, 1], "BRACKET"),
    ("num.bisect", [_X, 0, 2, 1e-10, -1], "TYPE"), ("num.bisect", [_X, 0], "ARG"), ("num.bisect", ["x*x-2", 0, 2], "TYPE"),
    ("num.bisect", [{"v": {}}, 0, 2], "ARG"), ("num.bisect", [E("x*q"), 0, 2], "VAR"), ("num.bisect", [E("x*("), 0, 2], "EXPR"),
    ("num.bisect", [E("1/x"), 0, 2], "DIV0"),
    # integrate / derivative_expr / newton
    ("num.integrate", [_X, 0, 1, 0], "LIMIT"), ("num.integrate", [_X, 0, 1, 100001], "LIMIT"),
    ("num.integrate", [_X, 0, 1, 2.5], "TYPE"), ("num.integrate", [E("y"), 0, 1], "VAR"), ("num.integrate", [E("1/x"), 0, 1], "DIV0"),
    ("num.integrate", [_X, 0], "ARG"), ("num.integrate", [E("x^400"), 1, 10, 4], "NONFINITE"),
    ("num.derivative_expr", [_X, 1, 0], "DIV0"), ("num.derivative_expr", [_X], "ARG"), ("num.derivative_expr", [E("x+"), 1], "EXPR"),
    ("num.newton", [_X, 1, 0], "DOMAIN"), ("num.newton", [_X, 1, -1e-3], "DOMAIN"), ("num.newton", [E("x*x+1"), 0], "DERIV"),
    ("num.newton", [E("5"), 0], "DERIV"), ("num.newton", [_X], "ARG"), ("num.newton", [_X, "1"], "TYPE"),
    # round_sigfig
    ("num.round_sigfig", [12.3, 0], "DOMAIN"), ("num.round_sigfig", [12.3, 16], "DOMAIN"), ("num.round_sigfig", [12.3, -1], "DOMAIN"),
    ("num.round_sigfig", [12.3, 2.5], "TYPE"), ("num.round_sigfig", [12.3], "ARG"), ("num.round_sigfig", ["1", 2], "TYPE"),
    ("num.round_sigfig", [1.7976931348623157e308, 1], "NONFINITE"),   # rounds up to 2e308
    ("num.round_sigfig", [1.7976931348623157e308, 5], "NONFINITE"),   # 1.7977e308 > max float
    # error metrics
    ("num.relative_error", [0, 1], "DIV0"), ("num.percent_error", [0, 1], "DIV0"), ("num.absolute_error", [1], "ARG"),
    ("num.relative_error", [1, 2, 3], "ARG"), ("num.percent_error", [1, "x"], "TYPE"),
    ("num.absolute_error", [-1e308, 1e308], "NONFINITE"), ("num.percent_error", [1e-300, 1e300], "NONFINITE"),
    # argmin / argmax
    ("num.argmax", [[]], "EMPTY"), ("num.argmin", [[]], "EMPTY"), ("num.argmax", [1], "TYPE"),
    ("num.argmin", [[1], [2]], "ARG"), ("num.argmax", [[1, "a"]], "TYPE"),
    # finite differences
    ("num.forward_diff", [[1], 1], "SHAPE"), ("num.forward_diff", [[1, 2], 0], "SHAPE"), ("num.backward_diff", [[1], 1], "SHAPE"),
    ("num.backward_diff", [[1, 2], 0], "SHAPE"), ("num.central_diff", [[1, 2], 1], "SHAPE"), ("num.central_diff", [[1, 2, 3], 0], "SHAPE"),
    ("num.central_diff", [[1, 2, 3]], "ARG"), ("num.forward_diff", [5, 1], "TYPE"),
    # trapezoid_uniform / cumulative_trapezoid
    ("num.trapezoid_uniform", [[1], 1], "SHAPE"), ("num.trapezoid_uniform", [[], 1], "SHAPE"), ("num.trapezoid_uniform", [[1, 2]], "ARG"),
    ("num.trapezoid_uniform", [[1e308, 1e308, 1e308], 1], "NONFINITE"),
    ("num.cumulative_trapezoid", [[0, 1], [1]], "SHAPE"), ("num.cumulative_trapezoid", [[0], [1]], "SHAPE"),
    ("num.cumulative_trapezoid", [[0, 1]], "ARG"),
    # midpoint / simpson_expr
    ("num.integrate_midpoint", [_X, 0, 1, 0], "LIMIT"), ("num.integrate_midpoint", [_X, 0, 1, 1000001], "LIMIT"),
    ("num.integrate_midpoint", [_X, 0, 1], "ARG"), ("num.integrate_midpoint", [_X, 0, 1, -2], "TYPE"),
    ("num.integrate_simpson_expr", [_X, 0, 1, 3], "SHAPE"), ("num.integrate_simpson_expr", [_X, 0, 1, 0], "SHAPE"),
    ("num.integrate_simpson_expr", [_X, 0, 1, 1000002], "SHAPE"), ("num.integrate_simpson_expr", [E("z"), 0, 1, 2], "VAR"),
    # ODEs
    ("num.euler_ode", [E("y"), 0, 1, 1, 0], "LIMIT"), ("num.rk4_ode", [E("y"), 0, 1, 1, 0], "LIMIT"),
    ("num.euler_ode", [E("y"), 0, 1, 1], "ARG"), ("num.rk4_ode", [E("y"), 0, 1, 1, 1.5], "TYPE"),
    ("num.euler_ode", [E("y*y*y*y"), 0, 10, 1, 10], "NONFINITE"), ("num.rk4_ode", [E("y*y*y*y"), 0, 10, 1, 10], "NONFINITE"),
    ("num.rk4_ode", [E("t"), 0, 1, 1, 2], "VAR"), ("num.euler_ode", [E("1/(x-0.5)"), 0, 1, 1, 2], "DIV0"),
    # interpolation
    ("num.interpolate_linear", [[0, 1], [1, 2], 2], "DOMAIN"), ("num.interpolate_linear", [[0, 1], [1, 2], -0.1], "DOMAIN"),
    ("num.interpolate_linear", [[0, 0, 1], [1, 2, 3], 0.5], "DOMAIN"), ("num.interpolate_linear", [[1, 0], [1, 2], 0.5], "DOMAIN"),
    ("num.interpolate_linear", [[0], [1], 0], "SHAPE"), ("num.interpolate_linear", [[0, 1], [1], 0.5], "SHAPE"),
    ("num.interpolate_lagrange", [[0, 0], [1, 2], 1], "DOMAIN"), ("num.interpolate_lagrange", [[], [], 1], "SHAPE"),
    ("num.interpolate_lagrange", [[0, 1], [1], 1], "SHAPE"), ("num.interpolate_lagrange", [list(range(101)), [0] * 101, 1], "SHAPE"),
    ("num.interpolate_lagrange", [[0, 1], [1, 2]], "ARG"),
    # spaces
    ("num.linspace", [0, 1, 0], "LIMIT"), ("num.linspace", [0, 1, 100001], "LIMIT"), ("num.linspace", [0, 1, -3], "TYPE"),
    ("num.linspace", [0, 1, 2.5], "TYPE"), ("num.linspace", [0, 1], "ARG"),
    ("num.logspace", [0, 1, 0], "DOMAIN"), ("num.logspace", [0, 1, 3, 1], "DOMAIN"), ("num.logspace", [0, 1, 3, 0], "DOMAIN"),
    ("num.logspace", [0, 1, 3, -2], "DOMAIN"), ("num.logspace", [0, 1, 100001], "DOMAIN"), ("num.logspace", [0, 1], "ARG"),
    ("num.geomspace", [0, 1, 3], "DOMAIN"), ("num.geomspace", [1, -1, 3], "DOMAIN"), ("num.geomspace", [1, 2, 0], "DOMAIN"),
    ("num.geomspace", [1, 2, 100001], "DOMAIN"), ("num.geomspace", [1, 2, 1.5], "TYPE"), ("num.geomspace", [1, 2], "ARG"),
    # newton_forward_step / richardson / second derivative
    ("num.newton_forward_step", [1, 2, 0, 1], "DIV0"), ("num.newton_forward_step", [1, 2, 3], "ARG"),
    ("num.newton_forward_step", [1e308, 1e308, 1e-10, 1], "NONFINITE"),
    ("num.richardson_derivative", [_X, 1, 0], "DOMAIN"), ("num.richardson_derivative", [_X, 1, -0.1], "DOMAIN"),
    ("num.richardson_derivative", [_X, 1], "ARG"),
    ("num.second_derivative_expr", [_X, 1, 0], "DOMAIN"), ("num.second_derivative_expr", [_X, 1, -1], "DOMAIN"),
    ("num.second_derivative_expr", [_X], "ARG"), ("num.second_derivative_expr", [E("w"), 1], "VAR"),
    # secant / false position
    ("num.secant", [E("x*x+1"), -1, 1], "DOMAIN"), ("num.secant", [_X, 1, 1], "DOMAIN"), ("num.secant", [_X, 1, 2, 0], "DOMAIN"),
    ("num.secant", [_X, 1, 2, 1e-12, 3], "NO_CONVERGE"), ("num.secant", [_X, 1], "ARG"), ("num.secant", [_X, 1, 2, 1e-10, 2.5], "TYPE"),
    ("num.false_position", [E("x*x+1"), 0, 1], "DOMAIN"), ("num.false_position", [_X, 2, 3], "DOMAIN"),
    ("num.false_position", [_X, 1, 2, 1e-14, 3], "NO_CONVERGE"), ("num.false_position", [_X, 1, 2, 1e-10, 0], "NO_CONVERGE"),
    ("num.false_position", [_X, 1], "ARG"),
    # series.*
    ("series.partial_sum", [[1e308, 1e308]], "NONFINITE"), ("series.kahan_sum", [[1e308, 1e308]], "NONFINITE"),
    ("series.partial_sum", [1], "TYPE"), ("series.kahan_sum", [[1], [2]], "ARG"), ("series.partial_sum", [[1, "2"]], "TYPE"),
    ("series.convergence", [[1, 2]], "ARG"), ("series.convergence", [], "ARG"), ("series.convergence", [[1, 2, 3], -1], "DOMAIN"),
    ("series.convergence", [[1, 2, 3], 0, -1e-9], "DOMAIN"), ("series.convergence", [[1, 2, 3], 0, 0, 0], "ARG"),
    ("series.aitken", [[1, 2]], "ARG"), ("series.aitken", [[1, 1, 1]], "SINGULAR"), ("series.aitken", [[1, 2, 3]], "SINGULAR"),
    ("series.aitken", [1], "TYPE"),
    ("series.richardson_limit", [1, 2, 0], "DOMAIN"), ("series.richardson_limit", [1, 2, -1], "DOMAIN"),
    ("series.richardson_limit", [1, 2, 2000], "DIV0"), ("series.richardson_limit", [1, 2, 1e-320], "DIV0"),
    ("series.richardson_limit", [1, 2], "ARG"),
    ("series.euler_transform", [[]], "EMPTY"), ("series.euler_transform", [[1] * 4097], "LIMIT"), ("series.euler_transform", [1], "TYPE"),
    ("series.euler_transform", [[1e308, -1e308]], "NONFINITE"),
    ("series.geometric_sum", [1, 1], "DOMAIN"), ("series.geometric_sum", [1, -1], "DOMAIN"), ("series.geometric_sum", [1, 2], "DOMAIN"),
    ("series.geometric_sum", [1, 0.5, 1000001], "LIMIT"), ("series.geometric_sum", [1, 0.5, -1], "TYPE"),
    ("series.geometric_sum", [1, 0.5, 2.5], "TYPE"), ("series.geometric_sum", [1], "ARG"),
    ("series.geometric_sum", [1, 10, 400], "NONFINITE"), ("series.geometric_sum", [1e308, 0.5], "NONFINITE"),
    ("series.power_eval", [[1e308, 1e308], 10], "NONFINITE"), ("series.taylor_eval", [[1], 1, 0, 0], "ARG"),
    ("series.power_eval", [1, 2], "TYPE"),
    ("series.taylor_exp", [1, 0], "LIMIT"), ("series.taylor_sin", [1, 201], "LIMIT"), ("series.taylor_cos", [1, -1], "TYPE"),
    ("series.taylor_exp", [1, 2.5], "TYPE"), ("series.taylor_exp", [10000, 200], "NONFINITE"), ("series.taylor_sin", [1], "ARG"),
    ("series.fourier_coefficients", [[1, 2, 3, 4], 3], "SHAPE"), ("series.fourier_coefficients", [[1], 0], "SHAPE"),
    ("series.fourier_coefficients", [[1, 2], 1, 0], "DOMAIN"), ("series.fourier_coefficients", [[1, 2], 1, -6], "DOMAIN"),
    ("series.fourier_coefficients", [[1, 2], 0.5], "TYPE"), ("series.fourier_coefficients", [[0.0] * 4000, 1999], "LIMIT"),
    ("series.fourier_coefficients", [[1, 2]], "ARG"),
    ("series.fourier_eval", [{"a": [1, 2], "b": [0]}, 0], "SHAPE"), ("series.fourier_eval", [{"a": [], "b": []}, 0], "SHAPE"),
    ("series.fourier_eval", [{"a": [1]}, 0], "ARG"), ("series.fourier_eval", [[1], 0], "TYPE"),
    ("series.fourier_eval", [{"a": [1], "b": [0], "period": 0}, 0], "DOMAIN"), ("series.fourier_eval", [{"a": [1], "b": [0]}], "ARG"),
    ("series.chebyshev_coefficients", [_X, -1, 1, 0], "DOMAIN"), ("series.chebyshev_coefficients", [_X, -1, 1, 257], "DOMAIN"),
    ("series.chebyshev_coefficients", [_X, 1, 1, 3], "DOMAIN"), ("series.chebyshev_coefficients", [_X, 2, 1, 3], "DOMAIN"),
    ("series.chebyshev_coefficients", [E("u"), -1, 1, 3], "VAR"), ("series.chebyshev_coefficients", [_X, -1, 1], "ARG"),
    ("series.chebyshev_coefficients", [_X, -1, 1, 2.5], "TYPE"),
    ("series.chebyshev_eval", [{"c": [1], "lo": 1, "hi": 1}, 0], "DOMAIN"), ("series.chebyshev_eval", [{"lo": -1, "hi": 1}, 0], "ARG"),
    ("series.chebyshev_eval", [{"c": [1], "hi": 1}, 0], "ARG"), ("series.chebyshev_eval", [[1], 0], "TYPE"),
    ("series.chebyshev_eval", [{"c": [1e308, 1e308], "lo": -1, "hi": 1}, 1], "NONFINITE"),
]

# --------------------------------------------------------------------------
# properties
# --------------------------------------------------------------------------


def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else None


def _ratio_check(name, errs, want, lo, hi):
    out = []
    for i in range(1, len(errs)):
        if errs[i - 1] is None or errs[i] is None or errs[i] == 0:
            out.append(f"{name}: missing value or zero error at level {i}: {errs}")
            continue
        r = errs[i - 1] / errs[i]
        if not (lo <= r <= hi):
            out.append(f"{name}: error ratio {r:.4g} at level {i}, expected about {want} ({errs})")
    return out


def prop_quadrature_orders(run):
    """Trapezoid and midpoint are O(h^2) (ratio 4), Simpson O(h^4) (ratio 16) on x^6 over [0,1]."""
    exact = 1 / 7
    out = []
    for op, want, lo, hi, ns in [("num.integrate", 4, 3.9, 4.1, [8, 16, 32, 64]),
                                 ("num.integrate_midpoint", 4, 3.9, 4.1, [8, 16, 32, 64]),
                                 ("num.integrate_simpson_expr", 16, 15.0, 16.5, [8, 16, 32, 64])]:
        errs = []
        for n in ns:
            v = _ok(run, op, [E("x^6"), 0, 1, n])
            errs.append(None if v is None else abs(v - exact))
        out += _ratio_check(op, errs, want, lo, hi)
    # the trapezoid and midpoint leading errors have opposite signs and ratio -2 (h^2/12 vs -h^2/24)
    t = _ok(run, "num.integrate", [E("x^6"), 0, 1, 64])
    m = _ok(run, "num.integrate_midpoint", [E("x^6"), 0, 1, 64])
    if t is None or m is None or not (-2.05 <= (t - exact) / (m - exact) <= -1.95):
        out.append(f"trapezoid/midpoint error ratio not about -2: {t}, {m}")
    return out


def prop_derivative_orders(run):
    """Central differences O(h^2), Richardson and the 5-point rule O(h^4), on x^7 at 1 (f' = 7, f'' = 42)."""
    out = []
    hs = [0.2, 0.1, 0.05, 0.025]
    for op, exact, want, lo, hi in [("num.derivative_expr", 7, 4, 3.8, 4.2), ("num.second_derivative_expr", 42, 4, 3.8, 4.2),
                                    ("num.richardson_derivative", 7, 16, 15, 17)]:
        errs = []
        for h in hs:
            v = _ok(run, op, [E("x^7"), 1, h])
            errs.append(None if v is None else abs(v - exact))
        out += _ratio_check(op, errs, want, lo, hi)
    for op, want, lo, hi in [("num.derivative3", 4, 3.8, 4.2), ("num.derivative5", 16, 15, 17)]:
        errs = []
        for h in hs:
            f = lambda t: fl(F(t) ** 7)  # noqa: E731
            args = [f(1 - h), f(1 + h), h] if op == "num.derivative3" else [f(1 - 2 * h), f(1 - h), f(1 + h), f(1 + 2 * h), h]
            v = _ok(run, op, args)
            errs.append(None if v is None else abs(v - 7))
        out += _ratio_check(op, errs, want, lo, hi)
    return out


def prop_ode_orders(run):
    """Euler is first order (ratio 2), RK4 fourth order (ratio 16) on y' = y, y(0) = 1, x = 1."""
    e = math.e
    out = []
    for op, want, lo, hi in [("num.euler_ode", 2, 1.9, 2.1), ("num.rk4_ode", 16, 15, 16.5)]:
        errs = []
        for n in (16, 32, 64, 128):
            v = _ok(run, op, [E("y"), 0, 1, 1, n])
            errs.append(None if v is None else abs(v - e))
        out += _ratio_check(op, errs, want, lo, hi)
    return out


def prop_root_finders_agree(run):
    """All bracketing / open root finders land on the same roots of random quadratics (x-r)(x-s)."""
    rng, out = random.Random(2202), []
    for _ in range(12):
        r = round(rng.uniform(0.5, 4.0), 3)
        s = round(rng.uniform(-4.0, -0.5), 3)
        ex = E("(x-r)*(x-s)", r=r, s=s)
        lo, hi = r - 0.4, r + 0.6   # brackets only r
        got = {
            "bisect": _ok(run, "num.bisect", [ex, lo, hi, 1e-13]),
            "newton": _ok(run, "num.newton", [ex, hi, 1e-13]),
            "secant": _ok(run, "num.secant", [ex, lo, hi, 1e-13]),
            "false_position": _ok(run, "num.false_position", [ex, lo, hi, 1e-13]),
        }
        for k, v in got.items():
            if v is None or abs(v - r) > 1e-11:
                out.append(f"{k} root of (x-{r})(x-({s})) in [{lo},{hi}]: {v!r}")
    return out


def prop_kahan_vs_fsum(run):
    """Kahan is within 2 eps sum|x| of the exactly rounded sum; plain summation within (n-1) eps sum|x|."""
    rng, out = random.Random(2203), []
    for _ in range(20):
        n = rng.randrange(1, 60)
        xs = [float(f"{rng.uniform(-1, 1):.6e}") * 10 ** rng.randrange(-5, 6) for _ in range(n)]
        ref, mag = math.fsum(xs), sum(abs(v) for v in xs)
        k = _ok(run, "series.kahan_sum", [xs])
        p = _ok(run, "series.partial_sum", [xs])
        if k is None or abs(k - ref) > 2 * EPS * mag + 1e-300:
            out.append(f"kahan_sum({xs}) = {k!r}, fsum {ref!r}")
        if p is None or abs(p - ref) > n * EPS * mag + 1e-300:
            out.append(f"partial_sum({xs}) = {p!r}, fsum {ref!r}")
    return out


def prop_lagrange_reproduces_polynomials(run):
    """Through n nodes, Lagrange interpolation is exact for polynomials of degree < n."""
    rng, out = random.Random(2204), []
    for _ in range(10):
        n = rng.randrange(2, 7)
        xs = sorted({round(rng.uniform(-3, 3), 2) for _ in range(n)})
        coeffs = [round(rng.uniform(-2, 2), 2) for _ in range(len(xs))]
        ys = [fl(poly_eval(coeffs, x)) for x in xs]
        q = round(rng.uniform(-3, 3), 3)
        want = fl(poly_eval(coeffs, q))
        got = _ok(run, "num.interpolate_lagrange", [xs, ys, q])
        if got is None or abs(got - want) > 1e-9 * max(1, abs(want)):
            out.append(f"lagrange {xs},{ys} at {q}: {got!r} vs {want!r}")
    return out


def prop_spaces(run):
    """linspace endpoints and constant step; geomspace/logspace relative accuracy over wide ranges."""
    out = []
    for a, b, n in [(0, 1, 11), (-5, 7, 13), (2.5, -2.5, 6)]:
        v = _ok(run, "num.linspace", [a, b, n])
        if v is None or v[0] != a or abs(v[-1] - b) > 4e-16 * max(1, abs(b)) or len(v) != n:
            out.append(f"linspace({a},{b},{n}) endpoints: {v!r}")
    for a, b, n in [(1, 1e300, 7), (1e-300, 1e-10, 13), (3, 7e5, 9), (1e5, 1e-5, 11)]:
        v = _ok(run, "num.geomspace", [a, b, n])
        for i in range(n):
            w = mpmath.mpf(a) * (mpmath.mpf(b) / a) ** (mpmath.mpf(i) / (n - 1))
            if v is None or v[i] is None or abs(v[i] - w) > 1e-13 * abs(w):
                out.append(f"geomspace({a},{b},{n})[{i}] = {None if v is None else v[i]!r}, want {float(w)!r}")
                break
    for a, b, n in [(-300, 300, 7), (-5.5, 5.5, 12)]:
        v = _ok(run, "num.logspace", [a, b, n])
        for i in range(n):
            w = mpmath.mpf(10) ** (mpmath.mpf(a) + i * mpmath.mpf(b - a) / (n - 1))
            if v is None or v[i] is None or abs(v[i] - w) > 1e-13 * abs(w):
                out.append(f"logspace({a},{b},{n})[{i}] = {None if v is None else v[i]!r}, want {float(w)!r}")
                break
    return out


def prop_forward_equals_backward(run):
    """The declared contract: backward_diff returns the same list as forward_diff."""
    rng, out = random.Random(2205), []
    for _ in range(8):
        ys = [round(rng.uniform(-10, 10), 4) for _ in range(rng.randrange(2, 9))]
        h = round(rng.uniform(0.01, 2), 3)
        f, b = _ok(run, "num.forward_diff", [ys, h]), _ok(run, "num.backward_diff", [ys, h])
        if f is None or f != b or any(abs(u - w) > 4 * EPS * abs(w) for u, w in zip(f, diffs(ys, h))):
            out.append(f"diffs({ys},{h}): forward {f!r}, backward {b!r}")
    return out


def prop_chebyshev_roundtrip(run):
    """chebyshev_eval(chebyshev_coefficients(p)) reproduces a polynomial of degree < terms."""
    rng, out = random.Random(2206), []
    for _ in range(8):
        deg = rng.randrange(0, 5)
        coeffs = [round(rng.uniform(-2, 2), 2) for _ in range(deg + 1)]
        text = "+".join(f"({c})*x^{k}" for k, c in enumerate(coeffs))
        lo = round(rng.uniform(-3, 0), 2)
        hi = lo + round(rng.uniform(0.5, 4), 2)
        obj = _ok(run, "series.chebyshev_coefficients", [E(text), lo, hi, deg + 3])
        if obj is None:
            out.append(f"chebyshev_coefficients({text}) failed")
            continue
        for _ in range(3):
            x = round(rng.uniform(lo, hi), 3)
            got = _ok(run, "series.chebyshev_eval", [obj, x])
            want = fl(poly_eval(coeffs, x))
            if got is None or abs(got - want) > 1e-12 * max(1, sum(abs(c) * 4**k for k, c in enumerate(coeffs))):
                out.append(f"chebyshev roundtrip {text} on [{lo},{hi}] at {x}: {got!r} vs {want!r}")
    return out


def prop_fourier_interpolates(run):
    """With an odd sample count n and n//2 harmonics the trig series passes through every sample."""
    rng, out = random.Random(2207), []
    for _ in range(6):
        n = rng.choice([3, 5, 7, 9])
        per = rng.choice([1.0, 2.0, 10.0])
        ys = [round(rng.uniform(-3, 3), 3) for _ in range(n)]
        obj = _ok(run, "series.fourier_coefficients", [ys, n // 2, per])
        if obj is None:
            out.append(f"fourier_coefficients({ys}) failed")
            continue
        for i, y in enumerate(ys):
            got = _ok(run, "series.fourier_eval", [obj, i * per / n])
            if got is None or abs(got - y) > 1e-12:
                out.append(f"fourier interpolant {ys} at sample {i}: {got!r} vs {y}")
                break
    return out


def prop_series_accelerators(run):
    """Euler transform of 1 - 1/2 + 1/3 - ... converges geometrically to ln 2; Aitken is exact on geometric sums."""
    out = []
    errs = []
    for n in (10, 20, 30, 40):
        v = _ok(run, "series.euler_transform", [[1 / (k + 1) for k in range(n)]])
        errs.append(None if v is None else abs(v - math.log(2)))
    if None in errs or errs[-1] > 1e-12 or not all(errs[i] < errs[i - 1] / 100 for i in range(1, 3)):
        out.append(f"euler_transform errors vs ln 2 not geometric: {errs}")
    rng = random.Random(2208)
    for _ in range(8):
        a = round(rng.uniform(-3, 3), 2) or 1.0
        r = rng.choice([0.5, -0.5, 0.25, 0.75, -0.25])
        sums = [fl(geometric_ref(a, r, n)) for n in (3, 4, 5)]
        got = _ok(run, "series.aitken", [sums])
        want = a / (1 - r)
        if got is None or abs(got - want) > 1e-13 * max(1, abs(want)):
            out.append(f"aitken on geometric partial sums {sums}: {got!r} vs {want!r}")
        gs = _ok(run, "series.geometric_sum", [a, r])
        if gs is None or abs(gs - want) > 4e-16 * abs(want):
            out.append(f"geometric_sum({a},{r}) = {gs!r} vs {want!r}")
    return out


def prop_taylor_converges(run):
    """Taylor partial sums with enough terms reach the function (moderate |x|)."""
    out = []
    for x in (-2.5, -1, -0.1, 0.3, 1.7, 3.0):
        for kind, fn in (("exp", mpmath.exp), ("sin", mpmath.sin), ("cos", mpmath.cos)):
            got = _ok(run, f"series.taylor_{kind}", [x, 40])
            want = float(fn(x))
            if got is None or abs(got - want) > 1e-14 * max(1, abs(want)) * (20 if kind == "exp" and x < 0 else 1):
                out.append(f"taylor_{kind}({x}, 40) = {got!r}, {kind}(x) = {want!r}")
    return out


PROPERTIES = [
    prop_quadrature_orders,
    prop_derivative_orders,
    prop_ode_orders,
    prop_root_finders_agree,
    prop_kahan_vs_fsum,
    prop_lagrange_reproduces_polynomials,
    prop_spaces,
    prop_forward_equals_backward,
    prop_chebyshev_roundtrip,
    prop_fourier_interpolates,
    prop_series_accelerators,
    prop_taylor_converges,
]

# --------------------------------------------------------------------------
# confirmed engine defects (not in CASES; see explanations)
# --------------------------------------------------------------------------

# engine_result is what the fixed v2.1.1 binary returned when the defect was
# confirmed; correct_result is computed here from the definition. "null" means
# the JSON element the engine emitted (serde_json writes a non-finite f64 as null).

_BIG = 1e308
# Found by this file, fixed in v2.2 (src/fixes_numeric_v2.rs, src/special_functions.rs)
# and now checked as cases by verify/themes/numeric_fixes.py. Kept as the record.
FIXED_IN_V2_2 = [
    # -- crash --------------------------------------------------------------
    ("series.chebyshev_eval", [{"c": [], "lo": -1, "hi": 1}, 0],
     "panic: index out of bounds (src/series.rs cheb_eval); the request never answers and the client times out",
     "ARG or SHAPE error (an empty coefficient list has no c[0])",
     "cheb_eval reads c[0] without checking c.is_empty(); vecf accepts []. The panic kills the worker "
     "thread for that request. Not placed in ERRORS because it stalls the runner for the full client timeout."),
    # -- non-finite elements returned as JSON null instead of NONFINITE -------
    ("num.forward_diff", [[_BIG, -_BIG], 1], [None], "error NONFINITE (true value -2e308 overflows)",
     "diff_seq builds the list with json!(Vec<f64>) and never checks finiteness; serde_json serialises inf as null. "
     "Same code path for num.backward_diff."),
    ("num.backward_diff", [[-_BIG, _BIG], 2], [None], [fl((F(_BIG) - F(-_BIG)) / 2)],
     "y[i+1]-y[i] overflows to inf before the division by h although the true quotient 1e308 is finite; "
     "then inf is emitted as null (no finiteness check). Computing y[i+1]/h - y[i]/h or scaling avoids it."),
    ("num.central_diff", [[_BIG, 0, -_BIG], 1], [None], [fl((F(-_BIG) - F(_BIG)) / 2)],
     "central_diff: y[i+1]-y[i-1] overflows to -inf although (y[i+1]-y[i-1])/(2h) = -1e308 is finite; "
     "the list is emitted unchecked, so the element becomes null."),
    ("num.cumulative_trapezoid", [[-_BIG, _BIG], [0.5, 0.5]], [0.0, None], cum_trap([-_BIG, _BIG], [0.5, 0.5]),
     "cum_trap: x[i]-x[i-1] overflows to inf (true integral 1e308 is finite) and the list is not checked, giving null."),
    ("num.linspace", [-_BIG, _BIG, 3], [None, None, None], [-_BIG, 0.0, _BIG],
     "linspace computes h=(b-a)/(n-1) and b-a overflows to inf, so every a+i*h is inf/nan -> null, although "
     "all points are finite. numpy-style a + (b-a)*(i/(n-1)) has the same issue; a*(1-t)+b*t does not."),
    ("num.logspace", [0, 400, 2], [1.0, None], "error NONFINITE (10^400 overflows)",
     "logspace emits base.powf(...) unchecked; overflow becomes null instead of the NONFINITE error."),
    ("num.geomspace", [1e-300, 1e300, 13], [1e-300] + [None] * 12,
     [float(mpmath.mpf(1e-300) * (mpmath.mpf(1e300) / mpmath.mpf(1e-300)) ** (mpmath.mpf(i) / 12)) for i in range(13)],
     "geomspace forms the ratio b/a = 1e600 which overflows to inf, so r = inf and every later point is inf -> null; "
     "all true points (1e-300 * 1e50^i) are finite. Working in logs (exp(ln a + t (ln b - ln a))) avoids it."),
    # -- intermediate overflow gives a wrong finite value or a spurious error -
    ("num.inv_lerp", [-_BIG, _BIG, 0], 0.0, 0.5,
     "(x-a)/(b-a) with b-a = 2e308 -> inf, so 1e308/inf = 0; the true t is 0.5. Same root cause in num.map_range "
     "and num.interpolate_linear (below)."),
    ("num.map_range", [0, -_BIG, _BIG, 0, 1], 0.0, 0.5,
     "c + (x-a)*(d-c)/(b-a): b-a overflows to inf, so the result collapses to c = 0; the true value is 0.5."),
    ("num.interpolate_linear", [[-_BIG, _BIG], [0, 1], 0], 0.0, 0.5,
     "t=(q-x[lo])/(x[hi]-x[lo]) with x[hi]-x[lo] overflowing to inf gives t=0 and y[lo]; the true midpoint value is 0.5."),
    ("num.derivative3", [-_BIG, _BIG, 1], "error NONFINITE", fl((F(_BIG) - F(-_BIG)) / 2),
     "(fp-fm)/(2h): fp-fm overflows to inf before the division; the true result 1e308 is finite "
     "(fp/(2h) - fm/(2h) would not overflow)."),
    ("num.derivative5", [-_BIG, -_BIG, _BIG, _BIG, 1], "error NONFINITE",
     fl((F(-_BIG) - 8 * F(-_BIG) + 8 * F(_BIG) - F(_BIG)) / 12),
     "(fm2-8fm1+8fp1-fp2)/(12h): the numerator 14e308 overflows although the quotient ~1.1667e308 is finite."),
    # -- accuracy / scaling ------------------------------------------------
    ("series.geometric_sum", [1, 0.9999999999, 10], 10.0, fl(geometric_ref(1, 0.9999999999, 10)),
     "closed form a(1-r^n)/(1-r) suffers catastrophic cancellation when r is near 1 (only |r-1| < 1e-15 is "
     "special-cased): both 1-r^n and 1-r lose ~10 digits and the result is off by 4.5e-9 (relative 4.5e-10, "
     "about 2e6 ulp). The exact sum of the 10 terms with the given float r is 9.9999999955. Direct summation "
     "(n is at most 1e6) or expm1/log1p would keep full accuracy."),
    ("series.aitken", [[1e-20, 2e-20, 2.5e-20]], "error SINGULAR", fl(aitken_ref([1e-20, 2e-20, 2.5e-20])),
     "the singularity test |c-2b+a| < 1e-15 is absolute, so any sequence at scale below ~1e-15 is rejected; "
     "the same sequence times 1e20 gives 3.0. The limit is 3e-20. The test should be relative to the terms' magnitude."),
    ("num.geomspace", [1, 1000, 4], [1.0, 9.999999999999998, 99.99999999999997, 999.9999999999994],
     [1.0, 10.0, 100.0, 1000.0],
     "the registry summary promises numpy geomspace, which returns the endpoints exactly; the engine computes "
     "a*r^i with a rounded r=(b/a)^(1/(n-1)), so the last point misses `stop` by 5 ulp (and up to ~170 ulp for "
     "geomspace(1, 1e300, 7)). Interior points are within 1e-13 relative (checked in prop_spaces)."),
]
