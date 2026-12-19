"""Theme v2.2 Numerical methods - optimisation (optimize.*, 16 ops) and ODE (ode.*, 15 ops).

Declared in src/registry.rs, implemented in src/optimization.rs and src/ode.rs.

Expressions are JSON objects {"e": "<formula>", "v": {name: number}}: the
formula language (src/formula.rs) has + - * / % ^ and parentheses, numeric
literals and variables only - no functions. The solver variables are x and y
(for ODEs dy/dx = f(x, y)); other names come from "v". Note -x^2 parses as
(-x)^2 (unary minus binds tighter than ^), so the formulas below avoid it.

References, never copied from the engine:
- analytic optima of test functions (quadratics, Rosenbrock (1, 1), x^3 - 6x at
  sqrt 2, x^4 - 3x at (3/4)^(1/3)) and analytic ODE solutions (exponential
  decay, logistic, y' = x - y, y' = y);
- for linear ODEs y' = y the one-step maps are polynomials: Euler 1 + h, Heun
  and midpoint 1 + h + h^2/2, RK4 the degree-4 Taylor polynomial; these are
  evaluated exactly with fractions.Fraction;
- for deterministic fixed-step / fixed-rule algorithms (Euler, Heun, midpoint,
  RK4, the Dormand-Prince step controller, golden section, grid search,
  bracket expansion, Armijo backtracking) the same method re-implemented here
  in Python float with the same operation order, so those cases are pinned
  to the bit (tol 0).

Tolerances of iterative minimisers are derived from their stopping rules (see
each block). Error codes are the ones the implementation returns: ARG (arity,
missing "e"), TYPE (non-object expr, non-integer count), DOMAIN (lo >= hi,
tol/h/step/lr <= 0, max_iter 0, ascent direction), LIMIT (ODE step counts),
NO_CONVERGE (iteration cap reached), SINGULAR (zero curvature in Newton),
NONFINITE (overflowing iterate or formula value), VAR / EXPR / DIV0 from the
formula evaluator, OP (unknown step_doubling method code), DIV0 (h = 0 in the
one-step ODE diagnostics).
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

SQRT2 = math.sqrt(2)


def E(expr, **v):
    return {"e": expr, "v": v} if v else {"e": expr}


# --------------------------------------------------------------------------
# Python re-implementations (definitions of the methods, float)
# --------------------------------------------------------------------------

R_GOLD = (math.sqrt(5.0) - 1.0) / 2.0


def golden_ref(f, a, c, tol=1e-9, max_iter=1000):
    x1, x2 = c - R_GOLD * (c - a), a + R_GOLD * (c - a)
    f1, f2 = f(x1), f(x2)
    it = 0
    while abs(c - a) > tol and it < max_iter:
        if f1 < f2:
            c, x2, f2 = x2, x1, f1
            x1 = c - R_GOLD * (c - a)
            f1 = f(x1)
        else:
            a, x1, f1 = x1, x2, f2
            x2 = a + R_GOLD * (c - a)
            f2 = f(x2)
        it += 1
    x = (a + c) / 2.0
    return {"x": x, "fx": f(x), "iterations": it, "converged": abs(c - a) <= tol}


def grid_ref(f, a, c, n):
    bx, bf = a, f(a)
    for i in range(1, n):
        x = a + (c - a) * i / (n - 1)
        fx = f(x)
        if fx < bf:
            bx, bf = x, fx
    return {"x": bx, "fx": bf}


def bracket_ref(f, x0, step=1.0, max_iter=64):
    a, fa = x0, f(x0)
    b, s = x0 + step, step
    fb = f(b)
    if fb > fa:
        s = -s
        b = x0 + s
        fb = f(b)
        if fb > fa:
            return [x0 - abs(step), x0, x0 + abs(step)]
    for _ in range(max_iter):
        c = b + s * 2.0
        fc = f(c)
        if fc > fb:
            return [a, b, c]
        a, fa, b, fb, s = b, fb, c, fc, s * 2.0
    return None


def armijo_ref(f, grad, x, y, dx, dy, c=1e-4, shrink=0.5):
    g = grad(x, y)
    f0, slope, t = f(x, y), g[0] * dx + g[1] * dy, 1.0
    for _ in range(64):
        if f(x + t * dx, y + t * dy) <= f0 + c * t * slope:
            return t
        t *= shrink
    return 0.0


def ode_step(f, x, y, h, method):
    if method == 0:
        return y + h * f(x, y)
    if method == 1:
        k1 = f(x, y)
        k2 = f(x + h, y + h * k1)
        return y + h * (k1 + k2) / 2.0
    if method == 2:
        k1 = f(x, y)
        k2 = f(x + h / 2.0, y + h * k1 / 2.0)
        return y + h * k2
    k1 = f(x, y)
    k2 = f(x + h / 2.0, y + h * k1 / 2.0)
    k3 = f(x + h / 2.0, y + h * k2 / 2.0)
    k4 = f(x + h, y + h * k3)
    return y + h * (k1 + 2.0 * k2 + 2.0 * k3 + k4) / 6.0


def fixed_ref(f, x, y, x1, n, method):
    h = (x1 - x) / n
    for _ in range(n):
        y = ode_step(f, x, y, h, method)
        x += h
    return {"x": x, "y": y, "steps": n}


def dopri_ref(f, x, y, h):
    k1 = f(x, y)
    k2 = f(x + h / 5.0, y + h * k1 / 5.0)
    k3 = f(x + 3.0 * h / 10.0, y + h * (3.0 * k1 / 40.0 + 9.0 * k2 / 40.0))
    k4 = f(x + 4.0 * h / 5.0, y + h * (44.0 * k1 / 45.0 - 56.0 * k2 / 15.0 + 32.0 * k3 / 9.0))
    k5 = f(x + 8.0 * h / 9.0, y + h * (19372.0 * k1 / 6561.0 - 25360.0 * k2 / 2187.0
                                      + 64448.0 * k3 / 6561.0 - 212.0 * k4 / 729.0))
    k6 = f(x + h, y + h * (9017.0 * k1 / 3168.0 - 355.0 * k2 / 33.0 + 46732.0 * k3 / 5247.0
                           + 49.0 * k4 / 176.0 - 5103.0 * k5 / 18656.0))
    y5 = y + h * (35.0 * k1 / 384.0 + 500.0 * k3 / 1113.0 + 125.0 * k4 / 192.0
                  - 2187.0 * k5 / 6784.0 + 11.0 * k6 / 84.0)
    k7 = f(x + h, y5)
    y4 = y + h * (5179.0 * k1 / 57600.0 + 7571.0 * k3 / 16695.0 + 393.0 * k4 / 640.0
                  - 92097.0 * k5 / 339200.0 + 187.0 * k6 / 2100.0 + k7 / 40.0)
    return y5, abs(y5 - y4)


def rk45_ref(f, x, y, x1, atol=1e-9, rtol=1e-6, h=None, max_steps=100_000):
    """Dormand-Prince 5(4), local extrapolation, error per unit step
    atol + rtol * max(|y|, |y_new|), step factor 0.9 r^(-1/5) clamped to [0.2, 5]."""
    if h is None:
        h = (x1 - x) / 100.0
    d = 1.0 if x1 >= x else -1.0
    h = abs(h) * d
    acc = rej = 0
    traj = [[x, y]]
    for _ in range(max_steps):
        if (x1 - x) * d <= 1e-15:
            return {"x": x, "y": y, "accepted": acc, "rejected": rej, "converged": True}, traj
        if (x + h - x1) * d > 0.0:
            h = x1 - x
        yn, err = dopri_ref(f, x, y, h)
        scale = atol + rtol * max(abs(y), abs(yn))
        r = err / scale if scale > 0 else 0.0
        if r <= 1.0:
            x += h
            y = yn
            acc += 1
            traj.append([x, y])
        else:
            rej += 1
        h *= 5.0 if r == 0.0 else min(max(0.9 * r ** -0.2, 0.2), 5.0)
    return None, traj


# exact one-step maps of y' = y (Fraction polynomials in h)
def amp(h, method):
    h = Fr(h)
    if method == 0:
        return 1 + h
    if method in (1, 2):
        return 1 + h + h * h / 2
    return 1 + h + h ** 2 / 2 + h ** 3 / 6 + h ** 4 / 24


# --------------------------------------------------------------------------
# the expressions used, as engine formula and as Python function
# --------------------------------------------------------------------------

DECAY = (E("-y"), lambda x, y: -y)                    # y = y0 e^-(x-x0)
GROWTH = (E("y"), lambda x, y: y)                     # y = y0 e^(x-x0)
LOGISTIC = (E("y*(1-y)"), lambda x, y: y * (1 - y))  # y = 1/(1 + (1/y0 - 1) e^-x)
LINEAR = (E("x-y"), lambda x, y: x - y)              # y = x - 1 + (y0 + 1) e^-x  (x0 = 0)
SCALED = (E("k*x*y", k=-2), lambda x, y: -2 * x * y)  # y = y0 e^-(x^2)  (x0 = 0); v-bound constant


def logistic_exact(x, y0):
    return 1.0 / (1.0 + (1.0 / y0 - 1.0) * math.exp(-x))


CASES = []
ERRORS = []

# ==========================================================================
# optimize.*
# ==========================================================================

Q1 = (E("(x-2)*(x-2)"), lambda x: (x - 2) * (x - 2))
Q1S = (E("(x-2)*(x-2)+3"), lambda x: (x - 2) * (x - 2) + 3)
QUAD_SHIFT = (E("(x-c)*(x-c)", c=-7.25), lambda x: (x - -7.25) * (x - -7.25))
CUBIC = E("x^3-6*x")  # min on [0, 3] at sqrt 2, value -4 sqrt 2
QUARTIC = E("x^4-3*x")  # min at (3/4)^(1/3), value -(9/4)(3/4)^(1/3)
X_QUARTIC = (3 / 4) ** (1 / 3)
F_QUARTIC = -(9 / 4) * X_QUARTIC

# golden_section / line_search1d: deterministic -> Python replica, bit-exact.
for op in ("optimize.golden_section", "optimize.line_search1d"):
    for (e, f), lo, hi, extra in [(Q1, 0, 5, []), (Q1S, -10, 3, [1e-6]), (QUAD_SHIFT, -20, 20, [1e-12, 500]),
                                  (Q1, 0, 5, [1e-9, 3])]:
        CASES.append((op, [e, lo, hi, *extra], golden_ref(f, lo, hi, *extra), 0.0))
    # and against the analytic minimiser: |x - 2| <= tol (the final bracket contains 2)
    CASES.append((op, [Q1[0], 0, 5, 1e-10], {"x": 2.0, "converged": True}, 1e-10))
    CASES.append((op, [E("x*x*x*x-3*x"), 0, 2, 1e-10], {"x": X_QUARTIC, "fx": F_QUARTIC}, 2e-8))

# brent: |x - x*| bounded by its tolerance 2*(tol*|x| + 1e-14) plus the
# flatness limit sqrt(2 eps |f| / f'') of comparing function values (~1.7e-8
# for the cubic); f(x) - f* = f''/2 (dx)^2 <= 4e-15.
CASES += [
    ("optimize.brent", [CUBIC, 0, 3], {"x": SQRT2, "converged": True}, 3e-8),
    ("optimize.brent", [CUBIC, 0, 3], {"fx": -4 * SQRT2}, 1e-14),
    ("optimize.brent", [Q1[0], 0, 5], {"x": 2.0, "fx": 0.0, "converged": True}, 1e-8),
    ("optimize.brent", [QUARTIC, -1, 3, 1e-12], {"x": X_QUARTIC}, 2e-8),
    ("optimize.brent", [QUARTIC, -1, 3, 1e-12], {"fx": F_QUARTIC}, 1e-14),
    # minimum on the boundary of a linear objective: -2 at x = -1
    ("optimize.brent", [E("x*a", a=2), -1, 1], {"x": -1.0, "fx": -2.0, "converged": True}, 1e-8),
]

# bracket: deterministic expansion -> replica, exact; returned [a, b, c] brackets the minimiser.
for (e, f), x0, extra in [(QUAD_SHIFT, 0, []), (QUAD_SHIFT, 0, [0.5]), (Q1, 10, [1.0]),
                          ((E("(x-5)*(x-5)"), lambda x: (x - 5) * (x - 5)), 0, []),
                          (Q1, 2, [0.25])]:
    CASES.append(("optimize.bracket", [e, x0, *extra], bracket_ref(f, x0, *extra), 0.0))

# argmin_grid: replica (exact) and the analytic grid answer.
for (e, f), lo, hi, n in [(Q1, 0, 5, 11), (Q1, 0, 5, 6), (QUAD_SHIFT, -10, 0, 41),
                          ((E("x*x*x*x-3*x"), lambda x: x * x * x * x - 3 * x), -2, 2, 1001)]:
    CASES.append(("optimize.argmin_grid", [e, lo, hi, n], grid_ref(f, lo, hi, n), 0.0))
CASES.append(("optimize.argmin_grid", [Q1[0], 0, 5, 11], {"x": 2.0, "fx": 0.0}, 0.0))  # grid point 2.0 exact

# newton: central-difference g and g'' are exact for a quadratic up to
# rounding, so one step lands on the minimiser; stop when |g| <= tol.
CASES += [
    ("optimize.newton", [Q1[0], 10], {"x": 2.0, "fx": 0.0, "converged": True}, 1e-9),
    ("optimize.newton", [QUARTIC, 1], {"x": X_QUARTIC, "converged": True}, 1e-9),
    ("optimize.newton", [QUARTIC, 1], {"fx": F_QUARTIC}, 1e-15),
    ("optimize.newton", [CUBIC, 1], {"x": SQRT2}, 1e-9),
]

# gradient_descent1d on (x-3)^2 with rate 0.1: x_k = 3 + 0.8^k (x0 - 3) and the
# central difference of a quadratic is exact, so it stops at the first k with
# 2 * 0.8^k * |x0 - 3| <= tol.
def _gd_iters(x0, tol):
    k = 0
    while 2 * 0.8 ** k * abs(x0 - 3) > tol:
        k += 1
    return k


Q3 = E("(x-3)*(x-3)")
CASES += [
    ("optimize.gradient_descent1d", [Q3, 0, 0.1], {"x": 3.0, "converged": True}, 1e-8),
    ("optimize.gradient_descent1d", [Q3, 0, 0.1], {"iterations": _gd_iters(0, 1e-8)}, 0),
    ("optimize.gradient_descent1d", [Q3, 10, 0.1, 1e-5, 1e-6], {"iterations": _gd_iters(10, 1e-6)}, 0),
    ("optimize.gradient_descent1d", [Q3, 10, 0.5], {"x": 3.0, "iterations": 1}, 1e-9),  # exact Newton step
]

# 2-D test functions.
QUAD2 = E("(x-1)*(x-1)+2*(y+2)*(y+2)")                 # min (1, -2), f 0
COUPLED = E("(x-1)*(x-1)+2*(y+2)*(y+2)+x*y")           # grad 0: 2x-2+y=0, 4y+8+x=0
XC, YC = 16 / 7, -18 / 7
FC = (XC - 1) ** 2 + 2 * (YC + 2) ** 2 + XC * YC       # -25/7
ROSEN = E("(1-x)^2+100*(y-x^2)^2")                    # min (1, 1), f 0

# gradient_descent2d: stops when |grad| <= tol (1e-8); for QUAD2 the Hessian
# eigenvalues are 2 and 4, so |x - x*| <= |grad| / 2 <= 5e-9.
CASES += [
    ("optimize.gradient_descent2d", [QUAD2, 0, 0, 0.1], {"x": [1.0, -2.0], "fx": 0.0, "converged": True}, 5e-9),
    ("optimize.gradient_descent2d", [COUPLED, 0, 0, 0.1], {"x": [XC, YC]}, 1e-8),
    ("optimize.gradient_descent2d", [COUPLED, 0, 0, 0.1], {"fx": FC}, 1e-14),
    ("optimize.gradient_descent2d", [E("x*x+y*y"), 3, -4, 0.5], {"x": [0.0, 0.0], "iterations": 1}, 1e-9),
]

# nelder_mead2d: stops when f(worst) - f(best) <= tol (1e-9), so f(best) <= 1e-9
# above the minimum and |x - x*| <= sqrt(2e-9 / lambda_min).
CASES += [
    ("optimize.nelder_mead2d", [QUAD2, 0, 0], {"fx": 0.0, "converged": True}, 1e-9),
    ("optimize.nelder_mead2d", [QUAD2, 0, 0], {"x": [1.0, -2.0]}, 5e-5),
    ("optimize.nelder_mead2d", [ROSEN, -1.2, 1], {"fx": 0.0}, 1e-9),
    # Rosenbrock's valley: lambda_min ~ 0.4 at (1, 1) -> |x - x*| <= ~1e-4
    ("optimize.nelder_mead2d", [ROSEN, -1.2, 1], {"x": [1.0, 1.0]}, 2e-4),
    ("optimize.nelder_mead2d", [COUPLED, 5, 5, 0.5, 1e-12], {"x": [XC, YC]}, 5e-6),
]

# coordinate_descent2d: alternating golden-section line searches to 1e-8; stops
# when the sweep moves <= tol. The coupled quadratic converges linearly with
# rate 1/8 per sweep, so the final error is <= ~tol / 7.
CASES += [
    ("optimize.coordinate_descent2d", [QUAD2, 0, 0], {"x": [1.0, -2.0], "converged": True}, 1e-8),
    ("optimize.coordinate_descent2d", [COUPLED, 0, 0], {"x": [XC, YC]}, 3e-8),
    ("optimize.coordinate_descent2d", [COUPLED, 0, 0], {"fx": FC}, 1e-14),
]

# bfgs2d: stops when the FD gradient norm <= 1e-8.
CASES += [
    ("optimize.bfgs2d", [QUAD2, 0, 0], {"x": [1.0, -2.0], "fx": 0.0, "converged": True}, 1e-8),
    ("optimize.bfgs2d", [COUPLED, 0, 0], {"x": [XC, YC]}, 1e-8),
    ("optimize.bfgs2d", [ROSEN, -1.2, 1], {"x": [1.0, 1.0]}, 1e-7),   # Hessian cond ~2500 -> 1e-8 / 0.4 * ...
    ("optimize.bfgs2d", [ROSEN, -1.2, 1], {"fx": 0.0}, 1e-14),
]

# finite_diff_grad2d: central difference error h^2/6 |f'''| + rounding eps |f| / h.
# f = x^2 y + 3 y^2 x: grad (2xy + 3y^2, x^2 + 6xy).
FXY = E("x*x*y+3*y*y*x")


def grad_fxy(x, y):
    return [2 * x * y + 3 * y * y, x * x + 6 * x * y]


def hess_fxy(x, y):
    return [[2 * y, 2 * x + 6 * y], [2 * x + 6 * y, 6 * x]]


CASES += [
    ("optimize.finite_diff_grad2d", [FXY, 1, 2], grad_fxy(1, 2), 1e-9),
    ("optimize.finite_diff_grad2d", [FXY, -3, 0.5], grad_fxy(-3, 0.5), 1e-9),
    ("optimize.finite_diff_grad2d", [FXY, 1, 2, 1e-3], grad_fxy(1, 2), 1e-5),  # h^2 f'''/6 = 1e-6 * 3
    ("optimize.finite_diff_grad2d", [E("x*x+y*y"), 0, 0], [0.0, 0.0], 0.0),     # symmetric: exactly 0
]
# Hessian: error eps |f| / h^2 ~ 3e-7 at the default h = 1e-4 (the third
# derivative term vanishes for this cubic's second differences: exact up to rounding).
CASES += [
    ("optimize.finite_diff_hessian2d", [FXY, 1, 2], hess_fxy(1, 2), 2e-6),
    ("optimize.finite_diff_hessian2d", [FXY, -1, 0.5], hess_fxy(-1, 0.5), 2e-6),
    ("optimize.finite_diff_hessian2d", [FXY, 1, 2, 1e-3], hess_fxy(1, 2), 2e-8),
    ("optimize.finite_diff_hessian2d", [QUAD2, 0.5, 0.5, 0.5], [[2.0, 0.0], [0.0, 4.0]], 1e-14),
]

# armijo_step2d: replica of the backtracking rule with the analytic gradient (the
# engine's FD gradient differs by ~1e-11, far from any acceptance boundary here).
SQ = E("x*x+y*y")
_sq = lambda x, y: x * x + y * y  # noqa: E731
_gsq = lambda x, y: (2 * x, 2 * y)  # noqa: E731
_q2 = lambda x, y: (x - 1) * (x - 1) + 2 * (y + 2) * (y + 2)  # noqa: E731
_gq2 = lambda x, y: (2 * (x - 1), 4 * (y + 2))  # noqa: E731
CASES += [
    ("optimize.armijo_step2d", [SQ, 1, 1, -2, -2], armijo_ref(_sq, _gsq, 1, 1, -2, -2), 0.0),   # 0.5
    ("optimize.armijo_step2d", [SQ, 1, 1, -1, -1], armijo_ref(_sq, _gsq, 1, 1, -1, -1), 0.0),   # 1.0
    ("optimize.armijo_step2d", [SQ, 1, 1, -20, -20], armijo_ref(_sq, _gsq, 1, 1, -20, -20), 0.0),
    ("optimize.armijo_step2d", [QUAD2, 0, 0, 2, -8, 0.5, 0.3], armijo_ref(_q2, _gq2, 0, 0, 2, -8, 0.5, 0.3), 0.0),
]

# stationary_residual = |central difference| at x; audit_minimum adds g'' and flags.
CASES += [
    ("optimize.stationary_residual", [E("x^3"), 2], 12.0, 1e-8),            # 3x^2 + h^2
    ("optimize.stationary_residual", [Q1[0], 2], 0.0, 0.0),
    ("optimize.stationary_residual", [QUARTIC, -1, 1e-3], 7.0, 1e-5),       # |4x^3 - 3| = 7
    ("optimize.audit_minimum", [Q1[0], 2],
     {"fx": 0.0, "grad": 0.0, "curvature": 2.0, "stationary": True, "local_min": True}, 1e-7),
    # inflection: gradient h^2 = 1e-8 <= 1e-6 counts as stationary, zero curvature is not a minimum
    ("optimize.audit_minimum", [E("x^3"), 0], {"fx": 0.0, "stationary": True, "local_min": False}, 1e-7),
    ("optimize.audit_minimum", [E("0-(x-1)*(x-1)"), 1], {"curvature": -2.0, "local_min": False}, 1e-7),
    ("optimize.audit_minimum", [Q1[0], 2.5], {"grad": 1.0, "stationary": False, "local_min": False}, 1e-9),
]

# ---------------- optimize error contract ----------------
ERRORS += [
    ("optimize.golden_section", [Q1[0], 0], "ARG"),
    ("optimize.golden_section", ["(x-2)*(x-2)", 0, 5], "TYPE"),
    ("optimize.golden_section", [{"f": "x"}, 0, 5], "ARG"),
    ("optimize.golden_section", [Q1[0], 5, 0], "DOMAIN"),
    ("optimize.golden_section", [Q1[0], 1, 1], "DOMAIN"),
    ("optimize.golden_section", [Q1[0], 0, 5, 0], "DOMAIN"),
    ("optimize.golden_section", [Q1[0], 0, 5, -1e-9], "DOMAIN"),
    ("optimize.golden_section", [Q1[0], 0, 5, 1e-9, 0], "DOMAIN"),
    ("optimize.golden_section", [Q1[0], 0, 5, 1e-9, -1], "TYPE"),
    ("optimize.golden_section", [Q1[0], 0, 5, 1e-9, 2.5], "TYPE"),
    ("optimize.line_search1d", [Q1[0], 3, 3], "DOMAIN"),
    ("optimize.brent", [E("x*a"), 0, 1], "VAR"),
    ("optimize.brent", [E("x+"), 0, 1], "EXPR"),
    ("optimize.brent", [E("1/(x-x)"), 0, 1], "DIV0"),
    ("optimize.brent", [E("x"), 0, 5, 1e-9, 3], "NO_CONVERGE"),
    ("optimize.brent", [Q1[0], 0, 5, 0], "DOMAIN"),
    ("optimize.brent", [Q1[0], 0, 5, 1e-9, 0], "DOMAIN"),
    ("optimize.brent", [Q1[0], 1, 0], "DOMAIN"),
    ("optimize.bracket", [E("x"), 0], "NO_CONVERGE"),          # monotone: no minimum to bracket
    ("optimize.bracket", [Q1[0], 0, 0], "DOMAIN"),
    ("optimize.bracket", [Q1[0], 0, 1, 0], "DOMAIN"),
    ("optimize.bracket", [Q1[0]], "ARG"),
    ("optimize.argmin_grid", [Q1[0], 0, 5, 1], "DOMAIN"),
    ("optimize.argmin_grid", [Q1[0], 0, 5, 1_000_001], "DOMAIN"),
    ("optimize.argmin_grid", [Q1[0], 5, 0, 10], "DOMAIN"),
    ("optimize.argmin_grid", [Q1[0], 0, 5], "ARG"),
    ("optimize.argmin_grid", [E("x*1e308*10"), 0, 1, 5], "NONFINITE"),
    ("optimize.newton", [E("2*x+1"), 0], "SINGULAR"),
    ("optimize.newton", [QUARTIC, 1, 1e-5, 1e-9, 1], "NO_CONVERGE"),
    ("optimize.newton", [Q1[0], 1, 0], "DOMAIN"),
    ("optimize.newton", [Q1[0], 1, 1e-5, 0], "DOMAIN"),
    ("optimize.gradient_descent1d", [Q3, 0, 0], "DOMAIN"),
    ("optimize.gradient_descent1d", [Q3, 0, -0.1], "DOMAIN"),
    ("optimize.gradient_descent1d", [Q3, 0, 1e-4, 1e-5, 1e-8, 5], "NO_CONVERGE"),
    ("optimize.gradient_descent2d", [QUAD2, 0, 0, -1], "DOMAIN"),
    ("optimize.gradient_descent2d", [QUAD2, 0, 0, 0.1, 1e-5, 1e-8, 3], "NO_CONVERGE"),
    ("optimize.nelder_mead2d", [QUAD2, 0, 0, 0], "DOMAIN"),
    ("optimize.nelder_mead2d", [ROSEN, -1.2, 1, 1, 1e-9, 2], "NO_CONVERGE"),
    ("optimize.coordinate_descent2d", [QUAD2, 0, 0, 0], "DOMAIN"),
    ("optimize.coordinate_descent2d", [COUPLED, 0, 0, 10, 1e-8, 1], "NO_CONVERGE"),
    ("optimize.finite_diff_grad2d", [FXY, 1], "ARG"),
    ("optimize.finite_diff_grad2d", [FXY, 1, 2, 0], "DOMAIN"),
    ("optimize.finite_diff_hessian2d", [FXY, 1, 2, -1e-4], "DOMAIN"),
    ("optimize.armijo_step2d", [SQ, 1, 1, 2, 2], "DOMAIN"),        # ascent direction
    ("optimize.armijo_step2d", [SQ, 1, 1, -2, -2, 1], "DOMAIN"),   # c must be in (0, 1)
    ("optimize.armijo_step2d", [SQ, 1, 1, -2, -2, 1e-4, 1], "DOMAIN"),
    ("optimize.armijo_step2d", [SQ, 1, 1, -2], "ARG"),
    ("optimize.bfgs2d", [QUAD2, 0, 0, 0], "DOMAIN"),
    ("optimize.bfgs2d", [ROSEN, -1.2, 1, 1e-8, 1], "NO_CONVERGE"),
    ("optimize.stationary_residual", [Q1[0], 2, 0], "DOMAIN"),
    ("optimize.audit_minimum", [Q1[0], 2, -1], "DOMAIN"),
    ("optimize.audit_minimum", [Q1[0]], "ARG"),
]

# ==========================================================================
# ode.*
# ==========================================================================

FIXED = {"ode.euler": 0, "ode.heun": 1, "ode.midpoint": 2, "ode.rk4": 4}
# global error orders: Euler 1, Heun 2, midpoint 2, RK4 4
ORDER = {0: 1, 1: 2, 2: 2, 4: 4}

# (1) bit-exact replica of the fixed-step methods
for op, m in FIXED.items():
    for (e, f), x0, y0, x1, n in [(DECAY, 0, 1, 1, 10), (LOGISTIC, 0, 0.1, 5, 50),
                                  (LINEAR, 0, 2, 2, 7), (SCALED, 0, 1, 1.5, 30),
                                  (DECAY, 1, 0.5, 0, 8)]:  # integrating backwards
        CASES.append((op, [e, x0, y0, x1, n], fixed_ref(f, x0, y0, x1, n, m), 0.0))

# (2) y' = y: the n-step result is amp(h)^n exactly (Fraction), rounding only in the engine.
for op, m in FIXED.items():
    for n in (1, 4, 10):
        want = float(amp(Fr(1, n), m) ** n) if n != 10 else float(amp(0.1, m) ** 10)
        CASES.append((op, [GROWTH[0], 0, 1, 1, n], {"y": want, "steps": n}, 4e-15))

# (3) against the analytic solution with the method's error bound C h^p.
for op, m in FIXED.items():
    p = ORDER[m]
    n = 1000 if p == 1 else 200
    # global error ~ C h^p: measured against the exact solution (not the engine),
    # Euler 1e-3 at h = 1e-3, Heun/midpoint ~1.5e-5 and RK4 ~3e-10 at h = 0.025 (logistic)
    tol = {1: 2e-3, 2: 5e-5, 4: 1e-9}[p]
    CASES.append((op, [DECAY[0], 0, 1, 1, n], {"y": math.exp(-1)}, tol))
    CASES.append((op, [LOGISTIC[0], 0, 0.1, 5, n], {"y": logistic_exact(5, 0.1)}, tol))

# rk45 / rk45_trajectory / rk45_stats / adaptive_reject_ratio: replica of the
# Dormand-Prince controller (accepted/rejected counts and endpoint exact up to
# pow's last bit), plus the analytic solution within the requested tolerance.
RK45_RUNS = [
    (DECAY, 0, 1, 1, []),
    (DECAY, 0, 1, 1, [1e-12, 1e-10]),
    (LOGISTIC, 0, 0.1, 10, [1e-10, 1e-8]),
    (LINEAR, 0, 2, 3, [1e-9, 1e-6, 1.0]),        # oversized first step -> rejections
    (DECAY, 1, math.exp(-1), 0, []),             # backwards
    (SCALED, 0, 1, 2, [1e-8, 1e-8, 0.5]),
]
for (e, f), x0, y0, x1, extra in RK45_RUNS:
    res, traj = rk45_ref(f, x0, y0, x1, *extra)
    stats = {"accepted": res["accepted"], "rejected": res["rejected"],
             "ratio": res["rejected"] / max(res["accepted"] + res["rejected"], 1)}
    args = [e, x0, y0, x1, *extra]
    CASES.append(("ode.rk45", args, res, 1e-15))
    CASES.append(("ode.rk45_stats", args, stats, 0.0))
    CASES.append(("ode.adaptive_reject_ratio", args, stats, 0.0))
    CASES.append(("ode.rk45_trajectory", args, {"result": res, "trajectory": traj}, 1e-15))

# analytic endpoints: global error within a small multiple of atol + rtol |y|
CASES += [
    ("ode.rk45", [DECAY[0], 0, 1, 1], {"y": math.exp(-1), "converged": True}, 2e-7),
    ("ode.rk45", [DECAY[0], 0, 1, 1, 1e-12, 1e-10], {"y": math.exp(-1)}, 1e-10),
    ("ode.rk45", [LOGISTIC[0], 0, 0.1, 10, 1e-10, 1e-8], {"y": logistic_exact(10, 0.1)}, 1e-8),
    ("ode.rk45", [LINEAR[0], 0, 2, 3, 1e-9, 1e-6, 1.0], {"y": 3 - 1 + 3 * math.exp(-3)}, 1e-5),
    ("ode.rk45", [SCALED[0], 0, 1, 2, 1e-12, 1e-12], {"y": math.exp(-4)}, 1e-11),
    ("ode.rk45", [DECAY[0], 3, 2, 3], {"x": 3, "y": 2, "accepted": 0, "rejected": 0, "converged": True}, 0.0),
    ("ode.rk45_stats", [DECAY[0], 3, 2, 3], {"accepted": 0, "rejected": 0, "ratio": 0.0}, 0.0),
    ("ode.rk45_trajectory", [DECAY[0], 3, 2, 3], {"trajectory": [[3, 2]]}, 0.0),
]

# step_doubling_error / local_error_rk4 on y' = y: exact Fraction polynomials.
for m in (0, 1, 2, 4):
    for h in (0.1, 0.5, -0.25):
        c = amp(h, m)
        fn = amp(Fr(h) / 2, m) ** 2
        CASES.append(("ode.step_doubling_error", [GROWTH[0], 0, 1, h, m],
                      {"coarse": float(c), "fine": float(fn), "error": float(abs(fn - c))}, 4e-16))
for h in (0.1, 0.5, 1.0, -0.3):
    c, fn = amp(h, 4), amp(Fr(h) / 2, 4) ** 2
    CASES.append(("ode.local_error_rk4", [GROWTH[0], 0, 1, h], float(abs(fn - c) / 15), 2e-16))
# step_doubling with y0 = 3 scales linearly
CASES.append(("ode.step_doubling_error", [GROWTH[0], 5, 3, 0.2, 0],
              {"coarse": 3 * 1.2, "fine": 3 * 1.1 * 1.1, "error": 3 * (1.21 - 1.2)}, 1e-15))

# convergence_rk4 on y' = y: values amp(1/(n 2^l))^(n 2^l); the observed order
# log2(d1/d2) tends to 4.
for n, levels in ((4, 4), (2, 3), (1, 6)):
    vals = [float(amp(Fr(1, n * 2 ** l), 4) ** (n * 2 ** l)) for l in range(levels)]
    exact = [amp(Fr(1, n * 2 ** l), 4) ** (n * 2 ** l) for l in range(levels)]
    d1, d2 = abs(exact[-2] - exact[-3]), abs(exact[-1] - exact[-2])
    CASES.append(("ode.convergence_rk4", [GROWTH[0], 0, 1, 1, n, levels],
                  {"values": vals, "delta": float(d2)}, 1e-14))
    CASES.append(("ode.convergence_rk4", [GROWTH[0], 0, 1, 1, n, levels],
                  {"order": math.log2(d1 / d2)}, 1e-6))
CASES.append(("ode.convergence_rk4", [GROWTH[0], 0, 1, 1, 4], {"order": 4.0}, 0.1))  # default 4 levels

# solve_grid: 100 RK4 steps between consecutive targets -> replica exact; and analytic.
def grid_ref_ode(f, x, y, grid):
    out = []
    for t in grid:
        h = (t - x) / 100
        for _ in range(100):
            y = ode_step(f, x, y, h, 4)
            x += h
        out.append([x, y])
    return out


for (e, f), x0, y0, grid in [(GROWTH, 0, 1, [0.5, 1, 2]), (DECAY, 0, 1, [1, 0.5, 3]),
                             (LOGISTIC, 0, 0.1, [2, 4, 6, 8])]:
    CASES.append(("ode.solve_grid", [e, x0, y0, grid], grid_ref_ode(f, x0, y0, grid), 0.0))
CASES.append(("ode.solve_grid", [GROWTH[0], 0, 1, [0.5, 1, 2]],
              [[0.5, math.exp(0.5)], [1, math.e], [2, math.exp(2)]], 2e-9))  # RK4 h = 0.01: ~x e^x h^4 / 120

# event_target: RK4 march then bisection to |y - target| <= tol.
CASES += [
    # y = e^-x reaches 0.5 at ln 2; |y - 0.5| <= 1e-8 -> |x - ln2| <= 2e-8 (+ RK4 error)
    ("ode.event_target", [DECAY[0], 0, 1, 2, 0.5], {"found": True, "x": math.log(2), "y": 0.5}, 3e-8),
    ("ode.event_target", [E("1"), 0, 0, 2, 0.75], {"found": True, "x": 0.75, "y": 0.75}, 1e-12),
    ("ode.event_target", [LOGISTIC[0], 0, 0.1, 10, 0.5, 0.01, 1e-12],
     {"found": True, "x": math.log(9), "y": 0.5}, 1e-9),             # 1/(1+9e^-x) = 1/2
    ("ode.event_target", [DECAY[0], 0, 1, 2, 5], {"found": False}, 0),
    ("ode.event_target", [DECAY[0], 0, 1, 2, 1], {"found": True, "x": 0, "y": 1}, 0),  # already there
    ("ode.event_target", [DECAY[0], 1, 1, 1, 0.5], {"found": False}, 0),               # empty interval
]

# residual |(y1 - y0)/h - f(x, y0)|: exact rational of the float inputs.
def residual_ref(fexact, x, y0, y1, h):
    return float(abs((Fr(y1) - Fr(y0)) / Fr(h) - fexact(Fr(x), Fr(y0))))


CASES += [
    ("ode.residual", [E("x*y"), 1, 2, 2.5, 0.1], residual_ref(lambda x, y: x * y, 1, 2, 2.5, 0.1), 1e-14),
    ("ode.residual", [DECAY[0], 0, 1, math.exp(-0.01), 0.01],
     residual_ref(lambda x, y: -y, 0, 1, math.exp(-0.01), 0.01), 1e-13),
    ("ode.residual", [GROWTH[0], 0, 1, 2, 1], 0.0, 0.0),
    ("ode.residual", [LINEAR[0], 3, 1, 0.5, -0.5], residual_ref(lambda x, y: x - y, 3, 1, 0.5, -0.5), 0.0),
]

# compare_methods: endpoint of each method = amp(h)^n exactly for y' = y.
for n in (1, 10, 25):
    h = Fr(1, n) if n != 10 else Fr(0.1)
    want = {name: float(amp(h, m) ** n) for name, m in (("euler", 0), ("heun", 1), ("midpoint", 2), ("rk4", 4))}
    CASES.append(("ode.compare_methods", [GROWTH[0], 0, 1, 1, n], want, 1e-14))
_cm = {name: fixed_ref(LOGISTIC[1], 0, 0.1, 5, 40, m)["y"] for name, m in (("euler", 0), ("heun", 1), ("midpoint", 2), ("rk4", 4))}
CASES.append(("ode.compare_methods", [LOGISTIC[0], 0, 0.1, 5, 40], _cm, 0.0))

# ---------------- ode error contract ----------------
ERRORS += [
    ("ode.euler", [DECAY[0], 0, 1, 1, 0], "LIMIT"),
    ("ode.heun", [DECAY[0], 0, 1, 1, 1_000_001], "LIMIT"),
    ("ode.midpoint", [DECAY[0], 0, 1, 1, -1], "TYPE"),
    ("ode.rk4", [DECAY[0], 0, 1, 1], "ARG"),
    ("ode.rk4", ["-y", 0, 1, 1, 10], "TYPE"),
    ("ode.rk4", [E("-z"), 0, 1, 1, 10], "VAR"),
    ("ode.rk4", [E("y*y"), 0, 1, 2, 1000], "NONFINITE"),     # y = 1/(1-x) blows up at x = 1
    ("ode.euler", [E("1/(x-x)"), 0, 1, 1, 10], "DIV0"),
    ("ode.rk45", [DECAY[0], 0, 1, 1, 0], "DOMAIN"),
    ("ode.rk45", [DECAY[0], 0, 1, 1, 1e-9, -1e-6], "DOMAIN"),
    ("ode.rk45", [DECAY[0], 0, 1, 1, 1e-9, 1e-6, 0], "DOMAIN"),
    ("ode.rk45", [DECAY[0], 0, 1, 1, 1e-9, 1e-6, 0.1, 0], "DOMAIN"),
    ("ode.rk45", [DECAY[0], 0, 1, 1, 1e-9, 1e-6, 0.1, 1], "NO_CONVERGE"),   # step cap
    ("ode.rk45", [DECAY[0], 0, 1], "ARG"),
    ("ode.rk45_trajectory", [DECAY[0], 0, 1, 1, 1e-9, 1e-6, 0.1, 2], "NO_CONVERGE"),
    ("ode.rk45_stats", [DECAY[0], 0, 1, 1, -1], "DOMAIN"),
    ("ode.adaptive_reject_ratio", [DECAY[0], 0, 1, 1, 1e-9, 1e-6, 0.1, 1], "NO_CONVERGE"),
    ("ode.step_doubling_error", [GROWTH[0], 0, 1, 0, 4], "DIV0"),
    ("ode.step_doubling_error", [GROWTH[0], 0, 1, 0.1, 3], "OP"),           # method codes 0, 1, 2, 4
    ("ode.step_doubling_error", [GROWTH[0], 0, 1, 0.1, -1], "TYPE"),
    ("ode.local_error_rk4", [GROWTH[0], 0, 1, 0], "DIV0"),
    ("ode.local_error_rk4", [GROWTH[0], 0, 1], "ARG"),
    ("ode.convergence_rk4", [GROWTH[0], 0, 1, 1, 4, 2], "LIMIT"),
    ("ode.convergence_rk4", [GROWTH[0], 0, 1, 1, 4, 13], "LIMIT"),
    ("ode.convergence_rk4", [GROWTH[0], 0, 1, 1, 0], "LIMIT"),
    ("ode.convergence_rk4", [GROWTH[0], 0, 1, 1, 500_000, 3], "LIMIT"),     # 2,000,000 steps
    ("ode.solve_grid", [GROWTH[0], 0, 1, []], "LIMIT"),
    ("ode.solve_grid", [GROWTH[0], 0, 1, 1.0], "TYPE"),
    ("ode.solve_grid", [GROWTH[0], 0, 1, [0.5] * 10_001], "LIMIT"),
    ("ode.event_target", [DECAY[0], 0, 1, 2, 0.5, 0.01, 0], "DOMAIN"),
    ("ode.event_target", [DECAY[0], 0, 1, 2, 0.5, 0], "DOMAIN"),
    ("ode.residual", [GROWTH[0], 0, 1, 2, 0], "DIV0"),
    ("ode.compare_methods", [GROWTH[0], 0, 1, 1, 0], "LIMIT"),
    ("ode.compare_methods", [GROWTH[0], 0, 1, 1], "ARG"),
]

# ==========================================================================
# properties (fixed seeds)
# ==========================================================================


def _ok(run, op, args):
    kind, val = run(op, args)
    return val if kind == "ok" else None


def prop_fixed_step_orders(run):
    """Halving h divides the global error by ~2^p (p = 1, 2, 2, 4) on y' = x - y."""
    out = []
    exact = 2 - 1 + 3 * math.exp(-2)  # y(2), y0 = 2
    for op, m in FIXED.items():
        p = ORDER[m]
        e1 = abs(_ok(run, op, [LINEAR[0], 0, 2, 2, 40])["y"] - exact)
        e2 = abs(_ok(run, op, [LINEAR[0], 0, 2, 2, 80])["y"] - exact)
        ratio = e1 / e2
        if not (2 ** p * 0.85 <= ratio <= 2 ** p * 1.15):
            out.append(f"{op}: error ratio {ratio:.3f}, expected ~{2 ** p}")
    return out


def prop_rk45_meets_tolerance(run):
    """y' = lam y on random lam, horizon and tolerances: |y - exact| <= 50 (atol + rtol |y|),
    the counts of rk45, rk45_stats and adaptive_reject_ratio agree, and the trajectory is
    monotone in x, starts at (x0, y0) and ends at the result."""
    rng, out = random.Random(2203), []
    for _ in range(12):
        lam, x1 = rng.uniform(-3, 1.5), rng.uniform(0.5, 4)
        atol, rtol = 10 ** rng.uniform(-12, -6), 10 ** rng.uniform(-10, -4)
        e = E("k*y", k=lam)
        args = [e, 0, 1, x1, atol, rtol]
        r = _ok(run, "ode.rk45", args)
        want = math.exp(lam * x1)
        if r is None or abs(r["y"] - want) > 50 * (atol + rtol * abs(want)):
            out.append(f"lam={lam} x1={x1} atol={atol:.1e} rtol={rtol:.1e}: {r}, exact {want}")
            continue
        s, q = _ok(run, "ode.rk45_stats", args), _ok(run, "ode.adaptive_reject_ratio", args)
        if s != q or s["accepted"] != r["accepted"] or s["rejected"] != r["rejected"]:
            out.append(f"stats disagree: {r} {s} {q}")
        t = _ok(run, "ode.rk45_trajectory", args)
        xs = [p[0] for p in t["trajectory"]]
        if (t["result"] != r or t["trajectory"][0] != [0, 1] or t["trajectory"][-1] != [r["x"], r["y"]]
                or len(xs) != r["accepted"] + 1 or any(b <= a for a, b in zip(xs, xs[1:]))):
            out.append(f"trajectory inconsistent for lam={lam}")
    return out


def prop_quadratic_minimisers(run):
    """Random positive-definite quadratics: every 2-D minimiser finds the analytic minimum."""
    rng, out = random.Random(2204), []
    for _ in range(6):
        a, b = rng.uniform(0.5, 4), rng.uniform(0.5, 4)
        c = rng.uniform(-0.9, 0.9) * math.sqrt(a * b)  # keeps 4ab - c^2 > 0
        p, q = rng.uniform(-5, 5), rng.uniform(-5, 5)
        e = E("a*(x-p)*(x-p)+b*(y-q)*(y-q)+c*(x-p)*(y-q)", a=a, b=b, c=c, p=p, q=q)
        x0, y0 = rng.uniform(-5, 5), rng.uniform(-5, 5)
        lam_min = (a + b - math.hypot(a - b, c)) / 2  # smallest Hessian eigenvalue / 2
        for op, args, tol in [("optimize.bfgs2d", [e, x0, y0], 1e-8 / lam_min),
                              ("optimize.nelder_mead2d", [e, x0, y0, 1, 1e-14], math.sqrt(2e-14 / lam_min)),
                              ("optimize.coordinate_descent2d", [e, x0, y0], 1e-6),
                              ("optimize.gradient_descent2d", [e, x0, y0, 0.05, 1e-5, 1e-9, 100_000],
                               1e-9 / lam_min)]:
            r = _ok(run, op, args)
            if r is None or math.hypot(r["x"][0] - p, r["x"][1] - q) > tol:
                out.append(f"{op} on a={a:.3f} b={b:.3f} c={c:.3f} min ({p:.4f},{q:.4f}): {r}")
    return out


def prop_scalar_minimisers(run):
    """Random parabolas in random brackets: golden, brent, line search, newton agree with p."""
    rng, out = random.Random(2205), []
    for _ in range(15):
        p, s = rng.uniform(-50, 50), rng.uniform(0.1, 10)
        lo, hi = p - rng.uniform(0.1, 30), p + rng.uniform(0.1, 30)
        e = E("s*(x-p)*(x-p)", s=s, p=p)
        for op, args, tol in [("optimize.golden_section", [e, lo, hi, 1e-10], 1e-10),
                              ("optimize.line_search1d", [e, lo, hi, 1e-10], 1e-10),
                              ("optimize.brent", [e, lo, hi, 1e-12], 1e-8 * max(1, abs(p))),
                              ("optimize.newton", [e, rng.uniform(lo, hi)], 1e-8)]:
            r = _ok(run, op, args)
            if r is None or abs(r["x"] - p) > tol or not r["converged"]:
                out.append(f"{op} s={s} p={p} [{lo},{hi}]: {r}")
        br = _ok(run, "optimize.bracket", [e, rng.uniform(-60, 60), rng.uniform(0.01, 2)])
        a, b, c = br
        f = lambda x: s * (x - p) * (x - p)  # noqa: E731
        if not (min(a, c) <= p <= max(a, c) and f(b) <= f(a) and f(b) < f(c)):
            out.append(f"bracket {br} does not bracket {p}")
    return out


def prop_finite_differences(run):
    """FD gradient/Hessian of random quadratics: exact up to rounding (no truncation term)."""
    rng, out = random.Random(2206), []
    for _ in range(15):
        a, b, c, d, g = (rng.uniform(-3, 3) for _ in range(5))
        e = E("a*x*x+b*y*y+c*x*y+d*x+g*y", a=a, b=b, c=c, d=d, g=g)
        x, y = rng.uniform(-3, 3), rng.uniform(-3, 3)
        gr = _ok(run, "optimize.finite_diff_grad2d", [e, x, y])
        want = [2 * a * x + c * y + d, 2 * b * y + c * x + g]
        if gr is None or max(abs(u - v) for u, v in zip(gr, want)) > 1e-9:
            out.append(f"grad at ({x},{y}): {gr} vs {want}")
        hs = _ok(run, "optimize.finite_diff_hessian2d", [e, x, y])
        hw = [[2 * a, c], [c, 2 * b]]
        if hs is None or max(abs(hs[i][j] - hw[i][j]) for i in range(2) for j in range(2)) > 1e-5:
            out.append(f"hessian at ({x},{y}): {hs} vs {hw}")
    return out


PROPERTIES = [
    prop_fixed_step_orders,
    prop_rk45_meets_tolerance,
    prop_quadratic_minimisers,
    prop_scalar_minimisers,
    prop_finite_differences,
]

# Found by this file, fixed in v2.2 (src/fixes_numeric_v2.rs, src/special_functions.rs)
# and now checked as cases by verify/themes/numeric_fixes.py. Kept as the record.
FIXED_IN_V2_2 = [
    ("optimize.gradient_descent1d", [Q3, 0, 1.5],
     {"x": -378652984112.9359, "fx": 1.4337808237990322e+23, "grad": 0.0, "iterations": 36, "converged": True},
     "error NO_CONVERGE",
     "with rate 1.5 on (x-3)^2 the iterate obeys x - 3 -> -2 (x - 3) and diverges; the "
     "derivative is a central difference with an ABSOLUTE step h = 1e-5; once "
     "ulp(x) > h (|x| > ~8e10) x + h == x - h == x, the difference quotient is exactly 0 "
     "and the |g| <= tol test reports convergence at a divergent point. The same absolute-h "
     "test is used by newton, gradient_descent2d and bfgs2d (src/optimization.rs deriv/grad2)"),
]
