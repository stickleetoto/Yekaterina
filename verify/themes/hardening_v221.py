"""Reference for v2.21 (docs/THEME_HARDENING.md).

Distributions with very large degrees of freedom: the densities are written
from their definitions and integrated by Gauss-Legendre quadrature in ln t (F,
chi-square) or t (Student), with enough digits that the normalizing constant
does not cancel. The implementation uses asymptotic expansions and continued
fractions, so the two have nothing in common. Quantiles are checked by feeding
back a probability computed here; tolerances follow from the double nearest to
that probability.

Then the operations that answered null for a value outside the double range:
they are errors now, and the nulls that are answers still are.
"""
from mpmath import cos, exp, gammainc, log, loggamma, mp, mpf, pi, sqrt

mp.dps = 30


def _nodes(n):
    out = []
    for i in range(1, n + 1):
        x = cos(pi * (i - mpf(1) / 4) / (n + mpf(1) / 2))
        for _ in range(8):
            p0, p1 = mpf(1), x
            for k in range(2, n + 1):
                p0, p1 = p1, ((2 * k - 1) * x * p1 - (k - 1) * p0) / k
            slope = n * (x * p1 - p0) / (x * x - 1)
            x -= p1 / slope
        out.append((x, 2 / ((1 - x * x) * slope * slope)))
    return out


NODES = _nodes(24)


def _integral(g, start, step, pieces):
    total = mpf(0)
    for k in range(pieces):
        mid, half = start + step * (k + mpf(1) / 2), step / 2
        total += half * sum(w * g(mid + half * x) for x, w in NODES)
    return abs(total)


def _digits(*sizes):
    return 32 + int(max(log(mpf(s), 10) for s in sizes))


def f_tails(f, d1, d2):
    with mp.workdps(_digits(d1, d2)):
        f, d1, d2 = mpf(f), mpf(d1), mpf(d2)
        a, b = d1 / 2, d2 / 2
        c = loggamma(a + b) - loggamma(a) - loggamma(b) + a * log(d1 / d2)
        g = lambda u: exp(c + a * u - (a + b) * log(1 + d1 * exp(u) / d2))
        width = min(sqrt(2 / d1 + 2 / d2), mpf(1))
        low, high = _integral(g, log(f), -width, 45 if width < 0.3 else 90), _integral(g, log(f), width, 45)
        assert abs(low + high - 1) < mpf(10) ** -20, (f, d1, d2, low + high)
        return low, high


def chi2_tails(x, k):
    with mp.workdps(_digits(k)):
        x, a = mpf(x), mpf(k) / 2
        c = -loggamma(a)
        g = lambda u: exp(c + a * u - exp(u))
        width = 1 / sqrt(a)
        low, high = _integral(g, log(x / 2), -width, 45), _integral(g, log(x / 2), width, 45)
        assert abs(low + high - 1) < mpf(10) ** -20
        return low, high


def t_tail(t, df):
    with mp.workdps(_digits(df)):
        t, v = mpf(t), mpf(df)
        c = loggamma((v + 1) / 2) - loggamma(v / 2) - log(pi * v) / 2
        g = lambda x: exp(c - (v + 1) / 2 * log(1 + x * x / v))
        return _integral(g, t, 1 / max(t, mpf(1)), 80)


CASES = []


def _add(op, args, value, relative):
    CASES.append((op, args, float(value), float(abs(value)) * relative))


for d1, d2 in ((10, 2e4), (10, 1e9), (10, 1e13), (10, 1e18), (3, 1e24), (10, 1e45), (1e12, 7), (1e18, 7), (1e45, 7),
               (500, 1e13), (1e13, 5000), (3e9, 3e9), (1e12, 1e14), (1e15, 4e9), (2e4, 3e4)):
    s = float(sqrt(2 / mpf(d1) + 2 / mpf(d2)))
    for z in (-2.5, -0.3, 1.0, 5.0):
        f = 1 + z * s if s < 0.3 else 2.0 ** z
        low, high = f_tails(f, d1, d2)
        _add("prob.f_cdf", [f, d1, d2], low, 3e-11)
        _add("prob.f_sf", [f, d1, d2], high, 3e-11)
        if z < 2:
            # dx = dP / density; the density in units of the width is above 0.02 here
            CASES.append(("prob.f_ppf", [float(low), d1, d2], f, f * (4e-15 + s * 1e-9)))

for k in (4e9, 1e11, 1e14, 1e20, 1e40):
    for z in (-6.0, -1.0, 0.0, 0.5, 4.0):
        x = k + z * (2 * k) ** 0.5
        if x == k and z:
            continue
        low, high = chi2_tails(x, k)
        _add("prob.chi2_cdf", [x, k], low, 2e-11)
        _add("prob.chi2_sf", [x, k], high, 2e-11)
        if abs(z) < 2:
            CASES.append(("prob.chi2_ppf", [float(low), k], x, 1e-9 * (2 * k) ** 0.5 + 4e-16 * k))

for df in (2e6, 1e8, 1e12, 1e15, 1e20, 1e40):
    for t in (1.0, 1.7, 3.0, 8.0, 30.0):
        tail = t_tail(t, df)
        _add("prob.t_sf", [t, df], tail, 1e-11)
        _add("prob.t_cdf", [-t, df], tail, 1e-11)
        CASES.append(("prob.t_ppf", [float(tail), df], -t, t * 1e-13))

# Q(a, x) for a small a and a small x, where the continued fraction stopped too early.
with mp.workdps(40):
    for a, x in ((1e-3, 1.01e-4), (1e-3, 1e-5), (1e-10, 1e-8), (1e-16, 1e-3), (0.009, 1e-4), (0.05, 0.01), (0.02, 0.3), (0.1, 0.45)):
        _add("special.gamma_q", [a, x], gammainc(mpf(a), mpf(x), regularized=True), 2e-13)
CASES.append(("disc.sum_n", [2**64 - 1], str((2**64 - 1) * 2**63), 0.0))

BIG = 1.7976931348623157e308
ERRORS = [
    ("geo.rect_section", [1e300, 1e-300], "NONFINITE"),
    ("geo.rect_section", [1e30, BIG], "NONFINITE"),
    ("geo.circle_section", [2e82, 0.0], "NONFINITE"),
    ("geo.i_section", [266, 2e167, 9e18, 164], "NONFINITE"),
    ("alg.quadratic_roots", [1, 1e300, -2], "NONFINITE"),
    ("alg.poly_derivative", [[315, -BIG, 0, 1]], "NONFINITE"),
    ("alg.synthetic_div", [[1, -6, 11, -6], -6.5e197], "NONFINITE"),
    ("linalg.gram", [[[1e100, 1], [1, 9e199]]], "NONFINITE"),
    ("linalg.covariance", [[[BIG, 1000.0], [0.2, 2000.0]]], "NONFINITE"),
    ("linalg.orthogonality_error", [[[2e182, 1], [0, 1]]], "NONFINITE"),
    ("curve.arc_length", [[[0, 0], [1, 0], [BIG, 1], [0, 1], [0, 0]]], "NONFINITE"),
    ("ode.local_error_rk4", [{"e": "y"}, 0, 1, 4.5e40], "NONFINITE"),
    ("reg.predict", [-1.5, 1e9, [1e160, BIG]], "NONFINITE"),
    ("reg.linear", [[1, 2, 3, 4], [2, 4, 1.8e19, -7.7e184]], "NONFINITE"),
    ("test.ci_mean", [[1.5e165, 3.0], 0.9], "NONFINITE"),
    ("test.odds_ratio_ci", [1.17e-12, 5, 7, 15, 0.95], "NONFINITE"),
    ("test.mcnemar", [BIG, 12], "NONFINITE"),
    ("stat.bootstrap_ci", [[2.1, 3.4, 1.9, 5.6, -BIG, 3.3, 2.8, 4.9, 3.0, 3.7], "mean", 0.95, 400, 0], "NONFINITE"),
    ("verify.percent_error", [1, -1.02387e-318], "NONFINITE"),
    ("verify.rel_change", [1e300, -BIG], "NONFINITE"),
    ("series.convergence", [[0, 5e-324, 2.0]], "NONFINITE"),
]


def nulls_that_are_answers(run):
    checks = [
        ("linalg.condition_number", [[[1, 2], [2, 4]]], lambda r: r is None),
        ("control.second_order_metrics", [2.0, 1.0], lambda r: r["peak_time"] is None and r["rise_time"] > 0),
        ("control.bode", [[2.0, 0.0], [1.0, 0.4, 4.0], [0.0, 0.5]], lambda r: r["magnitude_db"][0] is None),
        ("verify.convergence", [[1.0, 2.0]], lambda r: r["p"] is None),
        ("astro.orbital_elements", [[1.0, 0.0, 0.0], [0.0, 2.0, 0.0], 2.0], lambda r: r["a"] is None and r["e"] == 1.0),
    ]
    for op, args, good in checks:
        kind, got = run(op, args)
        if kind != "ok" or not good(got):
            yield f"{op}{args} -> {kind} {got}"


def exact_products(run):
    """n! = n (n-1)!, C(n, k) k = C(n, k-1) (n-k+1), P(n, k) = C(n, k) k! at the sizes that used to take a second."""
    ask = lambda op, *a: int(run(op, list(a))[1])
    import sys

    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(0)
    import math

    for n in (25_001, 60_000):
        if ask("alg.factorial", n) != math.factorial(n):
            yield f"factorial {n}"
        if ask("alg.permutation_exact", n, n // 3) != math.perm(n, n // 3):
            yield f"permutation {n}"
    for n, k in ((100_000, 50_000), (99_991, 7), (65_536, 32_768), (99_999, 33_333)):
        if ask("alg.combination_exact", n, k) != math.comb(n, k) or ask("disc.lattice_paths", k, n - k) != math.comb(n, k):
            yield f"combination {n} {k}"
    row = [1]
    for _ in range(299):
        new = [row[-1]]
        for x in row:
            new.append(new[-1] + x)
        row = new
    if ask("disc.bell", 300) != row[-1]:
        yield "bell 300"


PROPERTIES = [nulls_that_are_answers, exact_products]
