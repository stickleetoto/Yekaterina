"""Theme v2.2 Numerical methods: the operations v2.2 adds and its expression language.

References: mpmath at 50 digits (roots by findroot, integrals by quad with
exact limits, polynomial roots by polyroots), numpy for polynomial roots of
moderate degree, closed forms where they exist. Never engine output.
"""
import mpmath as mp

mp.mp.dps = 50


def _f(x):
    return float(x)


def _root(expr, lo, hi):
    return _f(mp.findroot(expr, (mp.mpf(lo), mp.mpf(hi)), solver="bisect"))


ROOTS = [
    ("x*x - 2", 0, 2, lambda x: x * x - 2),
    ("x^3 - 2*x - 5", 2, 3, lambda x: x**3 - 2 * x - 5),
    ("cos(x) - x", 0, 1, lambda x: mp.cos(x) - x),
    ("exp(-x) - x", 0, 1, lambda x: mp.exp(-x) - x),
    ("ln(x) - 1", 1, 4, lambda x: mp.log(x) - 1),
    ("x^5 - x - 1", 1, 2, lambda x: x**5 - x - 1),
    ("tan(x) - x", 4, 4.6, lambda x: mp.tan(x) - x),
    ("atan(x) - 0.5", -5, 5, lambda x: mp.atan(x) - mp.mpf("0.5")),
    ("sin(x)", 3, 4, lambda x: mp.sin(x)),
    ("x^3", -1, 2, lambda x: x**3),
    ("1e-12*(x - 7)", 0, 10, lambda x: x - 7),
    ("(x - 1)^3 - 0.001", 0, 3, lambda x: (x - 1) ** 3 - mp.mpf("0.001")),
]

CASES = []
for expr, lo, hi, f in ROOTS:
    r = _root(f, lo, hi)
    # Brent's guarantee: within tol + 4 eps |x| of a sign change (tol 1e-12 default)
    CASES.append(("num.root_brent", [{"e": expr}, lo, hi], r, 1e-12 + 4.5e-16 * abs(r)))
CASES += [
    ("num.root_brent", [{"e": "x^2 - k", "v": {"k": 10}}, 0, 10], _f(mp.sqrt(10)), 1e-12),
    ("num.root_brent", [{"e": "x - 2"}, 2, 5], 2.0, 0),          # root at an endpoint
    ("num.root_brent", [{"e": "x*x - 2"}, 0, 2, 1e-15], _f(mp.sqrt(2)), 1e-15 + 4.5e-16 * 1.5),
    ("num.root_brent", [{"e": "-x^2 + 4"}, 0, 5], 2.0, 1e-12),   # -x^2 is -(x^2)
]

INTEGRALS = [
    ("sin(x)", 0, "pi", lambda x: mp.sin(x), 0, mp.pi),
    ("exp(-x^2)", "-inf", "inf", lambda x: mp.exp(-x * x), -mp.inf, mp.inf),
    ("exp(-x)", 0, "inf", lambda x: mp.exp(-x), 0, mp.inf),
    ("1/(1+x^2)", "-inf", 0, lambda x: 1 / (1 + x * x), -mp.inf, 0),
    ("1/sqrt(x)", 0, 1, lambda x: 1 / mp.sqrt(x), 0, 1),
    ("ln(x)", 0, 1, lambda x: mp.log(x), 0, 1),
    ("x^3 - 2*x", 2, -1, lambda x: x**3 - 2 * x, 2, -1),
    ("sqrt(1 - x^2)", -1, 1, lambda x: mp.sqrt(1 - x * x), -1, 1),
    ("cos(10*x)^2", 0, 3, lambda x: mp.cos(10 * x) ** 2, 0, 3),
    ("x^2 * exp(-x)", 0, "inf", lambda x: x * x * mp.exp(-x), 0, mp.inf),
    ("1/(x*x)", 1, "inf", lambda x: 1 / (x * x), 1, mp.inf),
    ("abs(x - 0.3)", 0, 1, lambda x: abs(x - mp.mpf("0.3")), 0, 1),
]


def _limit(v):
    return v if isinstance(v, str) and "inf" in v else (_f(mp.pi) if v == "pi" else v)


def integral_values(run):
    bad = []
    for expr, a, b, f, ma, mb in INTEGRALS:
        want = _f(mp.quad(f, [ma, mp.mpf("0.3"), mb] if "abs" in expr else [ma, mb]))
        if ma == 0 and mb == mp.pi:
            want = 2.0
        kind, got = run("num.integrate_adaptive", [{"e": expr}, _limit(a), _limit(b)])
        if kind != "ok":
            bad.append(f"integrate {expr} [{a}, {b}]: {kind} {got}")
            continue
        v, e = got["value"], got["error"]
        # the reported estimate meets the request, and the true error is within it (x10)
        if e > max(1e-10, 1e-10 * abs(v)) or abs(v - want) > 10 * max(e, 1e-15 * abs(want)) + 1e-14:
            bad.append(f"integrate {expr} [{a}, {b}] = {v} (est {e}), true {want}")
        if got["intervals"] < 1 or got["evaluations"] < 15:
            bad.append(f"integrate {expr}: counts {got}")
    return bad


def integral_tolerance_is_honoured(run):
    bad = []
    for tol in [1e-4, 1e-8, 1e-12]:
        kind, got = run("num.integrate_adaptive", [{"e": "exp(x)*cos(5*x)"}, 0, 2, tol])
        want = _f(mp.quad(lambda x: mp.exp(x) * mp.cos(5 * x), [0, 2]))
        if kind != "ok" or abs(got["value"] - want) > 10 * max(tol, tol * abs(want)):
            bad.append(f"tol {tol}: {got} vs {want}")
    return bad


def _sorted_roots(coeffs):
    rs = mp.polyroots([mp.mpf(c) if not isinstance(c, list) else mp.mpc(*c) for c in coeffs], maxsteps=200, extraprec=200)
    rs = [mp.mpc(r) for r in rs]
    return sorted(([_f(r.real), _f(r.imag)] for r in rs), key=lambda z: (z[0], z[1]))


POLYS = [
    [1, -6, 11, -6],
    [1, 0, 1],
    [2, -3, 1],
    [1, 0, 0, 0, -1],
    [1, 2, 3, 4, 5],
    [3, -2, 0, 7, -1, 4],
    [1, -10, 35, -50, 24],
    [1e-3, 1, 1],                 # badly scaled
    [1, 0, 0, 0, 0, 0, 0, 0, -256],
]


def poly_roots_match(run):
    bad = []
    for c in POLYS:
        kind, got = run("alg.poly_roots", [c])
        want = _sorted_roots(c)
        if kind != "ok" or len(got) != len(want):
            bad.append(f"poly_roots({c}) = {kind} {got}")
            continue
        scale = max(1.0, max(abs(complex(*w)) for w in want))
        # match each reference root to the nearest unused engine root
        left = [complex(*g) for g in got]
        for w in want:
            k = min(range(len(left)), key=lambda i: abs(left[i] - complex(*w)))
            if abs(left[k] - complex(*w)) > 1e-12 * scale:
                bad.append(f"poly_roots({c}): {got} vs {want}")
                break
            left.pop(k)
        # real coefficients: exact conjugate pairs
        if sorted((g[0], g[1]) for g in got) != sorted((g[0], -g[1]) for g in got):
            bad.append(f"poly_roots({c}) not conjugate-symmetric: {got}")
    # complex coefficients
    for c in [[1, [2, -1], [0, -2]], [[1, 1], [0, 0], [-2, 3]], [[0, 1], 1, [1, 1], 2]]:
        kind, got = run("cplx.poly_roots", [c])
        want = _sorted_roots(c)
        if kind != "ok" or any(abs(complex(*g) - complex(*w)) > 1e-12 * max(1, abs(complex(*w))) for g, w in zip(got, want)):
            bad.append(f"cplx.poly_roots({c}) = {got} vs {want}")
    return bad


def poly_roots_residuals(run):
    import random
    rnd = random.Random(22)
    bad = []
    for deg in [5, 10, 20, 40]:
        c = [rnd.uniform(-1, 1) for _ in range(deg + 1)]
        kind, got = run("alg.poly_roots", [c])
        if kind != "ok" or len(got) != deg:
            bad.append(f"degree {deg}: {kind}")
            continue
        for re, im in got:
            z = mp.mpc(re, im)
            p = mp.polyval([mp.mpf(x) for x in c], z)
            dp = mp.polyval([mp.mpf(x) * (deg - i) for i, x in enumerate(c[:-1])], z)
            # backward-stable: the Newton correction is at rounding level
            if abs(p / dp) > 1e-12 * max(1, abs(z)):
                bad.append(f"degree {deg}: root {re}+{im}i has |p/p'| = {float(abs(p / dp))}")
                break
    return bad


CASES += [
    ("alg.poly_roots", [[1, -3, 2]], [[1.0, 0.0], [2.0, 0.0]], 1e-15),
    ("alg.poly_roots", [[0, 0, 5, -10]], [[2.0, 0.0]], 1e-15),       # leading zeros dropped
    ("alg.poly_roots", [[1, 0, 0]], [[0.0, 0.0], [0.0, 0.0]], 0),    # trailing zeros are exact roots
    ("alg.poly_roots", [[7]], [], 0),
    ("cplx.poly_eval", [[[1, 1], 0, 2], [0, 1]], [1.0, -1.0], 0),
    ("cplx.poly_eval", [[1, -3, 2], [1.5, 0]], [-0.25, 0.0], 0),
    ("cplx.poly_eval", [[[0, 1], [0, 1]], [2, 3]], [-3.0, 3.0], 0),   # i z + i at 2 + 3i = -3 + 3i
    ("cplx.poly_eval", [[3], [9, 9]], [3.0, 0.0], 0),
]

# Expression language: functions, constants, precedence.
CASES += [
    ("num.root_brent", [{"e": "sin(x) - 0.5"}, 0, 1], _f(mp.pi / 6), 1e-12),
    ("num.root_brent", [{"e": "log(x, 2) - 3"}, 1, 20], 8.0, 1e-11),
    ("num.root_brent", [{"e": "max(x, 1) - 2"}, 0, 5], 2.0, 1e-12),
    ("num.root_brent", [{"e": "atan2(x, 1) - pi/4"}, 0, 5], 1.0, 1e-12),
    ("num.root_brent", [{"e": "e^x - 3"}, 0, 5], _f(mp.log(3)), 1e-12),
    ("num.root_brent", [{"e": "e*x - 1", "v": {"e": 4}}, 0, 1], 0.25, 1e-12),   # a variable e wins
    ("num.root_brent", [{"e": "2^-x - 0.25"}, 0, 5], 2.0, 1e-12),
]

ERRORS = [
    ("num.root_brent", [{"e": "x*x + 1"}, -1, 1], "BRACKET"),
    ("num.root_brent", [{"e": "x"}, 1, -1], "DOMAIN"),
    ("num.root_brent", [{"e": "x"}, -1, 1, 0], "DOMAIN"),
    ("num.root_brent", [{"e": "x"}, -1, 1, 1e-12, 0], "DOMAIN"),
    ("num.root_brent", [{"e": "x"}, -1, 1, 1e-12, 10001], "LIMIT"),
    ("num.root_brent", [{"e": "x - 0.3"}, -1, 1, 1e-15, 2], "NO_CONVERGE"),
    ("num.root_brent", [{"e": "x"}, -1], "ARG"),
    ("num.root_brent", ["x", -1, 1], "TYPE"),
    ("num.root_brent", [{"e": "y"}, -1, 1], "VAR"),
    ("num.root_brent", [{"e": "foo(x)"}, -1, 1], "VAR"),
    ("num.root_brent", [{"e": "sin(x, 2)"}, -1, 1], "ARG"),
    ("num.root_brent", [{"e": "x +"}, -1, 1], "EXPR"),
    ("num.root_brent", [{"e": "1/x"}, 0, 1], "DIV0"),
    ("num.root_brent", [{"e": "sqrt(x)"}, -1, 1], "NONFINITE"),
    ("num.root_brent", [{"e": "x", "v": {"k": "1"}}, -1, 1], "TYPE"),
    ("num.integrate_adaptive", [{"e": "1/x"}, 0, 1, 1e-10, 50], "NO_CONVERGE"),
    ("num.integrate_adaptive", [{"e": "x"}, "inf", "inf"], "DOMAIN"),
    ("num.integrate_adaptive", [{"e": "x"}, "up", 1], "TYPE"),
    ("num.integrate_adaptive", [{"e": "x"}, 0, 1, -1], "DOMAIN"),
    ("num.integrate_adaptive", [{"e": "x"}, 0, 1, 1e-10, 10001], "LIMIT"),
    ("num.integrate_adaptive", [{"e": "x"}, 0], "ARG"),
    ("num.integrate_adaptive", [{"e": "ln(x)"}, -1, 1], "NONFINITE"),
    ("alg.poly_roots", [[0, 0]], "DOMAIN"),
    ("alg.poly_roots", [[]], "ARG"),
    ("alg.poly_roots", [[1, [2, 0]]], "TYPE"),
    ("alg.poly_roots", [[1] * 202], "LIMIT"),
    ("alg.poly_roots", [1], "TYPE"),
    ("cplx.poly_roots", [[[1, 2, 3]]], "SHAPE"),
    ("cplx.poly_eval", [[], 0], "ARG"),
    ("cplx.poly_eval", [[1], [1, 2, 3]], "SHAPE"),
    ("cplx.poly_eval", [[1e308, 1e308], 10], "NONFINITE"),
]

ZERO_INTEGRAL = ("num.integrate_adaptive", [{"e": "x"}, 1, 1])


def zero_width_and_reversal(run):
    bad = []
    kind, got = run(*ZERO_INTEGRAL)
    if kind != "ok" or got["value"] != 0.0:
        bad.append(f"zero width: {got}")
    _, f = run("num.integrate_adaptive", [{"e": "x^2"}, 0, 3])
    _, r = run("num.integrate_adaptive", [{"e": "x^2"}, 3, 0])
    if abs(f["value"] - 9.0) > 1e-13 or r["value"] != -f["value"]:
        bad.append(f"reversal: {f} {r}")
    return bad


PROPERTIES = [integral_values, integral_tolerance_is_honoured, poly_roots_match, poly_roots_residuals,
              zero_width_and_reversal]
