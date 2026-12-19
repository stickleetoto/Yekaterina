"""Theme v2.2 Numerical methods - special functions (the 21 special.* operations).

Declared in src/registry.rs, implemented in src/special_functions.rs:
gamma/erf/erfc/j0/j1/jn are libm; log_gamma is libm lgamma (x <= 0 rejected);
beta/log_beta are exp/sum of lgamma; digamma/trigamma are recurrence + an
asymptotic series; i0/i1 a power series; zeta = eta / (1 - 2^(1-s)) with eta
by a 128-term Euler transform; Lambert W by Halley iteration; gamma_p/gamma_q/
beta_inc by the series / Lentz continued-fraction pair (300-iteration cap).

Reference: mpmath at 50 significant digits, evaluated at the exact binary value
of each double argument, then correctly rounded to float. No value is copied
from the engine.

Tolerance of a case (absolute, as the runner applies it):

    tol = REL[op] * |f| + ulp(float(f))            (one ulp of the result)
        + |f'(x)| * ulp(x)    only for points marked NEAR

NEAR points sit on a zero or a branch point (J0/J1/Jn zeros, Lambert W near
-1/e) where the problem's condition number is huge: there a backward-stable
result (exact f of an argument within one ulp of x) is what a double-precision
library can promise, so the slack is the one-ulp backward error, computed from
the mpmath derivative. Everywhere else the tolerance is purely relative.

REL per function is about twice the worst relative error measured over the
table (the measured worst is stated next to it). Points where the engine is
worse than 1e-12 relative (or wrong) are not in CASES but in KNOWN_DEFECTS,
with the cause read from src/special_functions.rs.

Error contract (from the implementation): wrong arity ARG; non-number TYPE
(bessel_jn order must be a JSON non-negative integer, else TYPE; order > 64
LIMIT); a NaN or infinite result, i.e. a pole, overflow or out-of-domain
argument, is DOMAIN (also overflow: gamma(171.7) is DOMAIN, not NONFINITE).
"""
from __future__ import annotations

import math
import random

import mpmath as mp

mp.mp.dps = 50
M = mp.mpf

# --------------------------------------------------------------------------
# reference functions (mpmath, 50 digits)
# --------------------------------------------------------------------------


def _sinc(x):
    return M(1) if x == 0 else mp.sin(M(x)) / M(x)


def _beta_inc(a, b, x):
    if a == b and x == 0.5:
        return M(1) / 2  # symmetry I_(1/2)(a, a) = 1/2 exactly
    return mp.betainc(M(a), M(b), 0, M(x), regularized=True)


REF = {
    "special.gamma": lambda x: mp.gamma(M(x)),
    "special.log_gamma": lambda x: mp.loggamma(M(x)).real,
    "special.beta": lambda a, b: mp.beta(M(a), M(b)),
    "special.log_beta": lambda a, b: mp.log(mp.beta(M(a), M(b))),
    "special.erf": lambda x: mp.erf(M(x)),
    "special.erfc": lambda x: mp.erfc(M(x)),
    "special.digamma": lambda x: mp.digamma(M(x)),
    "special.trigamma": lambda x: mp.psi(1, M(x)),
    "special.bessel_j0": lambda x: mp.besselj(0, M(x)),
    "special.bessel_j1": lambda x: mp.besselj(1, M(x)),
    "special.bessel_jn": lambda n, x: mp.besselj(n, M(x)),
    "special.bessel_i0": lambda x: mp.besseli(0, M(x)),
    "special.bessel_i1": lambda x: mp.besseli(1, M(x)),
    "special.zeta": lambda s: mp.zeta(M(s)),
    "special.eta": lambda s: mp.altzeta(M(s)),
    "special.lambert_w0": lambda x: mp.lambertw(M(x), 0).real,
    "special.lambert_wm1": lambda x: mp.lambertw(M(x), -1).real,
    "special.sinc": _sinc,
    "special.gamma_p": lambda a, x: mp.gammainc(M(a), 0, M(x), regularized=True),
    "special.gamma_q": lambda a, x: mp.gammainc(M(a), M(x), mp.inf, regularized=True),
    "special.beta_inc": _beta_inc,
}

# Relative tolerance per function; the comment is the worst relative error
# measured over the table below (engine v2.1.1 binary, Windows x86-64).
REL = {
    "special.gamma": 8e-16,       # max rel err 4.1e-16 (5.4e-16 over 250 random points)
    "special.log_gamma": 4e-16,   # max rel err 1.6e-16 (also near the zeros at 1 and 2)
    "special.beta": 4e-13,        # max rel err 2.0e-13 at (100, 100): exp of a difference of lgammas
    "special.log_beta": 2e-15,    # max rel err 1.05e-15
    "special.erf": 2e-16,         # every table value correctly rounded
    "special.erfc": 4e-16,        # max rel err 1.5e-16 (subnormal results: within 1 ulp)
    "special.digamma": 1e-14,     # 2.2e-15; only x >= 100 or tiny x pass, see KNOWN_DEFECTS
    "special.trigamma": 1e-14,    # 2.1e-16; only x >= 100 or tiny x pass, see KNOWN_DEFECTS
    "special.bessel_j0": 4e-16,   # max rel err 2.3e-16 away from zeros; at zeros abs err 5.5e-18 (< 1-ulp backward error)
    "special.bessel_j1": 4e-16,   # max rel err 1.9e-16 away from zeros; at zero abs err 1.3e-17
    "special.bessel_jn": 2e-15,   # max rel err 1.2e-15 at (30, 30); at zero of J2 abs err 1.2e-19
    # i0/i1: the power-series term recurrence accumulates ~|x| eps of rounding:
    # max rel err 2.3e-14 at |x| ~ 560 (random sample), 1e-16 for |x| <= 5.
    "special.bessel_i0": 5e-14,
    "special.bessel_i1": 5e-14,
    "special.zeta": 1.5e-15,      # max rel err 6.7e-16 (incl. s = 1 +- 1e-7, 1 + 2e-15)
    "special.eta": 1.2e-15,       # max rel err 6.7e-16
    "special.lambert_w0": 1e-13,  # max rel err 3.7e-14 (non-NEAR); NEAR points within the 1-ulp backward error
    "special.lambert_wm1": 1e-13, # max rel err 3.4e-14 at x = -0.367879
    "special.sinc": 2e-16,        # max rel err 1.1e-16
    "special.gamma_p": 2.5e-13,   # max rel err 1.1e-13 at (200, 180): lgamma front factor
    "special.gamma_q": 5e-13,     # max rel err 2.3e-13 at (0.01, 1): Q = 1 - P cancellation
    "special.beta_inc": 5e-13,    # max rel err 2.0e-13 at (100, 100, 0.5)
}

NEAR = "near"  # marker: add the one-ulp backward-error slack

J0_Z1 = 2.404825557695773    # first zero of J0 (double nearest)
J1_Z1 = 3.8317059702075125   # first zero of J1
J2_Z1 = 5.135622301840683    # first zero of J2
INV_E = -0.36787944117144233  # double nearest -1/e; lies 1.2e-17 BELOW -1/e

TABLE = {
    "special.gamma": [[0.5], [1], [5], [10.5], [2.5], [30.1], [171.5], [171.6], [0.001], [1e-10],
                      [1e-300], [-1e-10], [-0.5], [-1.5], [-2.5], [-10.3], [-170.5], [-0.999999],
                      [0.9999999999], [1.4616321449683622], [-180.5]],
    "special.log_gamma": [[1], [2], [0.5], [3.5], [1.0000001], [2.0000001], [0.9999], [1.9999],
                          [1e-300], [1e-10], [10], [100.5], [1e5], [1e300]],
    "special.beta": [[1, 1], [0.5, 0.5], [2, 3], [10, 20], [100, 100], [1e-10, 1], [0.1, 50],
                     [1000, 1000]],
    "special.log_beta": [[1, 1], [0.5, 0.5], [2, 3], [3, 4], [1000, 1000], [1e5, 1e5], [1e-300, 1],
                         [1, 2.0000001]],
    "special.erf": [[0], [1e-20], [0.1], [0.5], [1], [-1], [-0.3], [2], [3.5], [5], [6]],
    "special.erfc": [[0], [-1], [-5], [0.01], [0.5], [1], [3], [5], [10], [26], [27], [-30]],
    "special.digamma": [[100], [1e6], [1e-5], [1e-10]],
    "special.trigamma": [[100], [1e6], [1e-5], [1e-10]],
    "special.bessel_j0": [[0], [1e-10], [0.5], [1], [5], [-5], [10], [30], [100], [1000], [1e5],
                          [J0_Z1, NEAR]],
    "special.bessel_j1": [[0], [1e-10], [0.5], [1], [-2], [10], [100], [1000], [1e5], [J1_Z1, NEAR]],
    "special.bessel_jn": [[0, 1], [1, 1], [2, 1], [2, 0], [5, 2.5], [10, 10], [20, 1], [30, 30],
                          [50, 10], [64, 1], [64, 100], [3, -2], [10, 1000], [2, J2_Z1, NEAR]],
    "special.bessel_i0": [[0], [1e-10], [0.5], [1], [-1], [5], [20], [-30], [100], [500], [700]],
    "special.bessel_i1": [[0], [1e-10], [0.5], [1], [-1], [5], [20], [-30], [100], [500], [700]],
    "special.zeta": [[2], [3], [4], [10], [20.5], [50], [100], [1.5], [0.5], [0.1], [1e-5], [1e-10],
                     [0.999], [1.0000001], [0.9999999], [1.0000000001], [1.000000000000002]],
    "special.eta": [[1], [2], [3], [10], [50], [100], [0.5], [0.1], [1e-5], [1e-10], [0.9999]],
    "special.lambert_w0": [[0], [1], [math.e], [3], [2.99], [10], [100], [1e10], [1e300], [1e-10],
                           [-1e-10], [-0.1], [-0.3], [-0.36], [0.5], [-0.367879],
                           [-0.3678794, NEAR], [-0.3678794411714, NEAR]],
    "special.lambert_wm1": [[-0.1], [-0.2], [-0.3], [-0.36], [-1e-5], [-1e-10], [-1e-100], [-1e-300],
                            [-0.367879], [-0.3678794, NEAR], [-0.3678794411714, NEAR]],
    "special.sinc": [[0], [1e-16], [1e-8], [1e-5], [0.5], [1], [-2], [math.pi], [100], [1e10]],
    "special.gamma_p": [[1, 1], [0.5, 2], [2, 1], [10, 5], [10, 15], [100, 90], [100, 110],
                        [200, 180], [300, 300], [500, 520], [1000, 1000], [2000, 2050], [0.01, 0.01],
                        [5, 0.1], [1e-5, 1], [3, 1e-5], [50, 200]],
    "special.gamma_q": [[1, 1], [0.5, 2], [0.5, 1.4], [2, 1], [10, 5], [10, 15], [100, 90],
                        [100, 110], [200, 180], [300, 300], [1000, 1000], [1, 50], [1, 700],
                        [0.1, 1.05], [0.01, 1.0], [5, 30], [30, 100]],
    "special.beta_inc": [[1, 1, 0.3], [2, 3, 0.4], [0.5, 0.5, 0.5], [10, 20, 0.2], [100, 100, 0.5],
                         [100, 100, 0.45], [0.1, 0.1, 0.01], [5, 2, 0.999], [2, 5, 1e-5], [1, 3, 0.5],
                         [50, 0.5, 0.9], [1e-3, 1e-3, 0.5], [1e-3, 1e-3, 0.3], [3, 7, 0.25],
                         [0.5, 5, 0.05], [20, 30, 0.6], [2, 3, 0], [2, 3, 1]],
}


def _backward_slack(op, args):
    """|f'(x)| * ulp(x): change of f under a one-ulp change of its (last) argument."""
    f = REF[op]
    head, x = args[:-1], args[-1]
    d = mp.diff(lambda t: f(*head, t), M(x))
    return float(abs(d)) * math.ulp(x)


def _case(op, raw):
    near = bool(raw) and raw[-1] == NEAR
    args = list(raw[:-1]) if near else list(raw)
    ref = REF[op](*args)
    want = float(ref)
    tol = REL[op] * abs(want) + math.ulp(want)
    if near:
        tol += _backward_slack(op, args)
    return (op, args, want, tol)


CASES = [_case(op, raw) for op, rows in TABLE.items() for raw in rows]

# Special points with exact or by-design values.
CASES += [
    # -1/e itself is not a double; its nearest double is 1.2e-17 below it, i.e.
    # outside the real domain. The engine snaps |x + 1/e| <= 8 eps to the branch
    # value -1 (src/special_functions.rs lambert_w) for both branches.
    ("special.lambert_w0", [INV_E], -1.0, 0.0),
    ("special.lambert_wm1", [INV_E], -1.0, 0.0),
    ("special.gamma", [-180.5], 0.0, 0.0),        # |Gamma| = 1.2e-330 underflows (sign -0.0)
    ("special.beta", [3000, 3000], 0.0, 0.0),     # 4.3e-1808 underflows to 0
]

# --------------------------------------------------------------------------
# error contract
# --------------------------------------------------------------------------

ERRORS = [
    # arity
    ("special.gamma", [], "ARG"),
    ("special.gamma", [1, 2], "ARG"),
    ("special.beta", [1], "ARG"),
    ("special.gamma_q", [1], "ARG"),
    ("special.beta_inc", [1, 1], "ARG"),
    ("special.bessel_jn", [1], "ARG"),
    # types
    ("special.gamma", ["a"], "TYPE"),
    ("special.gamma", [True], "TYPE"),
    ("special.erf", [None], "TYPE"),
    ("special.bessel_jn", [2.5, 1], "TYPE"),
    ("special.bessel_jn", [-1, 1], "TYPE"),
    ("special.bessel_jn", ["2", 1], "TYPE"),
    ("special.bessel_jn", [65, 1], "LIMIT"),
    # poles, overflow and domain
    ("special.gamma", [0], "DOMAIN"),
    ("special.gamma", [-1], "DOMAIN"),
    ("special.gamma", [-3], "DOMAIN"),
    ("special.gamma", [171.7], "DOMAIN"),         # 2.65e308 > max double
    ("special.log_gamma", [0], "DOMAIN"),
    ("special.log_gamma", [-1.5], "DOMAIN"),      # real lgamma exists; the op rejects x <= 0
    ("special.beta", [0, 1], "DOMAIN"),
    ("special.beta", [1, -0.5], "DOMAIN"),
    ("special.log_beta", [-1, 2], "DOMAIN"),
    ("special.digamma", [0], "DOMAIN"),
    ("special.digamma", [-1.5], "DOMAIN"),
    ("special.trigamma", [-0.5], "DOMAIN"),
    ("special.trigamma", [0], "DOMAIN"),
    ("special.bessel_i0", [800], "DOMAIN"),       # overflow
    ("special.bessel_i1", [-800], "DOMAIN"),
    ("special.zeta", [1], "DOMAIN"),
    ("special.zeta", [0], "DOMAIN"),
    ("special.zeta", [-1], "DOMAIN"),             # documented: positive s except one
    ("special.eta", [0], "DOMAIN"),
    ("special.eta", [-2], "DOMAIN"),
    ("special.lambert_w0", [-0.4], "DOMAIN"),
    ("special.lambert_wm1", [0], "DOMAIN"),
    ("special.lambert_wm1", [0.1], "DOMAIN"),
    ("special.lambert_wm1", [-0.4], "DOMAIN"),
    ("special.gamma_p", [0, 1], "DOMAIN"),
    ("special.gamma_p", [1, -1], "DOMAIN"),
    ("special.gamma_q", [-1, 1], "DOMAIN"),
    ("special.beta_inc", [1, 1, 1.5], "DOMAIN"),
    ("special.beta_inc", [1, 1, -0.1], "DOMAIN"),
    ("special.beta_inc", [0, 1, 0.5], "DOMAIN"),
]

# --------------------------------------------------------------------------
# properties (fixed seeds)
# --------------------------------------------------------------------------


def _ok(run, op, args):
    kind, val = run(op, args)
    return val if kind == "ok" else None


def _relerr(got, want):
    return abs(got - want) / abs(want) if want != 0 else abs(got)


def _random_vs_mpmath(run, op, gen, rel, n=30, seed=2202):
    rng, out = random.Random(seed), []
    for _ in range(n):
        args = gen(rng)
        want = float(REF[op](*args))
        got = _ok(run, op, args)
        if got is None or abs(got - want) > rel * abs(want) + math.ulp(want):
            out.append(f"{op}{args} = {got!r}, mpmath {want!r}")
    return out


def prop_random_accuracy(run):
    """Random arguments against mpmath with the same tolerances as the table."""
    out = []
    out += _random_vs_mpmath(run, "special.gamma", lambda r: [r.uniform(-30, 170)], REL["special.gamma"])
    out += _random_vs_mpmath(run, "special.log_gamma", lambda r: [10 ** r.uniform(-5, 10)], REL["special.log_gamma"])
    out += _random_vs_mpmath(run, "special.erf", lambda r: [r.uniform(-6, 6)], REL["special.erf"])
    out += _random_vs_mpmath(run, "special.erfc", lambda r: [r.uniform(-6, 26)], REL["special.erfc"])
    out += _random_vs_mpmath(run, "special.bessel_i0", lambda r: [r.uniform(-700, 700)], REL["special.bessel_i0"])
    out += _random_vs_mpmath(run, "special.bessel_i1", lambda r: [r.uniform(-700, 700)], REL["special.bessel_i1"])
    out += _random_vs_mpmath(run, "special.zeta", lambda r: [10 ** r.uniform(-6, 2)], REL["special.zeta"])
    out += _random_vs_mpmath(run, "special.eta", lambda r: [10 ** r.uniform(-6, 2)], REL["special.eta"])
    out += _random_vs_mpmath(run, "special.lambert_w0", lambda r: [r.uniform(-0.35, 1e3)], REL["special.lambert_w0"])
    out += _random_vs_mpmath(run, "special.lambert_wm1", lambda r: [-(10 ** r.uniform(-300, math.log10(0.35)))],
                             REL["special.lambert_wm1"])
    out += _random_vs_mpmath(run, "special.sinc", lambda r: [r.uniform(-50, 50)], REL["special.sinc"])
    out += _random_vs_mpmath(run, "special.gamma_p", lambda r: [r.uniform(0.1, 50), r.uniform(0, 80)], REL["special.gamma_p"])
    out += _random_vs_mpmath(run, "special.beta_inc", lambda r: [r.uniform(0.2, 20), r.uniform(0.2, 20), r.random()],
                             REL["special.beta_inc"])
    return out


def prop_gamma_recurrence_reflection(run):
    """Gamma(x+1) = x Gamma(x); Gamma(y) Gamma(1-y) = pi / sin(pi y).

    y is drawn from [0.5, 0.99] so 1 - y is exact in binary (Sterbenz).
    """
    rng, out = random.Random(11), []
    for _ in range(25):
        x = rng.randrange(52, 30 * 1024) / 1024  # dyadic: x + 1 is exact
        g, g1 = _ok(run, "special.gamma", [x]), _ok(run, "special.gamma", [x + 1])
        if g is None or g1 is None or _relerr(x * g, g1) > 2e-15:
            out.append(f"Gamma({x}+1) = {g1!r}, x*Gamma(x) = {None if g is None else x * g!r}")
        y = rng.uniform(0.5, 0.99)
        a, b = _ok(run, "special.gamma", [y]), _ok(run, "special.gamma", [1 - y])
        want = float(mp.pi / mp.sin(mp.pi * M(y)))
        if a is None or b is None or _relerr(a * b, want) > 2e-15:
            out.append(f"reflection at {y}: {None if a is None else a * b!r} vs {want!r}")
    return out


def prop_erf_identities(run):
    """erf odd, erf + erfc = 1 (|x| <= 3 so no cancellation dominates)."""
    rng, out = random.Random(12), []
    for _ in range(30):
        x = rng.uniform(-3, 3)
        e, em, c = (_ok(run, "special.erf", [x]), _ok(run, "special.erf", [-x]), _ok(run, "special.erfc", [x]))
        if None in (e, em, c) or em != -e or abs(e + c - 1) > 3e-16:
            out.append(f"x={x}: erf {e!r}, erf(-x) {em!r}, erfc {c!r}")
    return out


def prop_beta_identities(run):
    """B(a,b) = B(b,a); exp(log B) = B; B(a,1) = 1/a."""
    rng, out = random.Random(13), []
    for _ in range(20):
        a, b = rng.uniform(0.1, 30), rng.uniform(0.1, 30)
        ab, ba, lb = (_ok(run, "special.beta", [a, b]), _ok(run, "special.beta", [b, a]),
                      _ok(run, "special.log_beta", [a, b]))
        if None in (ab, ba, lb) or ab != ba or _relerr(math.exp(lb), ab) > 1e-14:
            out.append(f"B({a},{b}) = {ab!r}, B(b,a) = {ba!r}, exp(logB) = {None if lb is None else math.exp(lb)!r}")
        one = _ok(run, "special.beta", [a, 1])
        if one is None or _relerr(one, 1 / a) > REL["special.beta"]:
            out.append(f"B({a},1) = {one!r}, expected {1 / a!r}")
    return out


def prop_incomplete_complements(run):
    """P + Q = 1 and I_x(a,b) + I_(1-x)(b,a) = 1 (moderate a, b)."""
    rng, out = random.Random(14), []
    for _ in range(25):
        a, x = rng.uniform(0.2, 40), rng.uniform(0, 60)
        p, q = _ok(run, "special.gamma_p", [a, x]), _ok(run, "special.gamma_q", [a, x])
        if None in (p, q) or abs(p + q - 1) > 1e-14:
            out.append(f"P+Q at ({a},{x}) = {None if None in (p, q) else p + q!r}")
        a, b, t = rng.uniform(0.2, 20), rng.uniform(0.2, 20), rng.random()
        i1, i2 = _ok(run, "special.beta_inc", [a, b, t]), _ok(run, "special.beta_inc", [b, a, 1 - t])
        if None in (i1, i2) or abs(i1 + i2 - 1) > 1e-13:
            out.append(f"I_x+I_(1-x) at ({a},{b},{t}) = {None if None in (i1, i2) else i1 + i2!r}")
    return out


def prop_zeta_eta_relation(run):
    """eta(s) = (1 - 2^(1-s)) zeta(s)."""
    rng, out = random.Random(15), []
    for _ in range(25):
        s = rng.uniform(1.05, 30) if rng.random() < 0.7 else rng.uniform(0.05, 0.95)
        z, e = _ok(run, "special.zeta", [s]), _ok(run, "special.eta", [s])
        want = float((1 - mp.power(2, 1 - M(s))) * mp.zeta(M(s)))
        if None in (z, e) or _relerr(e, want) > 2e-15 or _relerr(z * (1 - 2 ** (1 - s)), e) > 1e-14:
            out.append(f"s={s}: zeta {z!r} eta {e!r}")
    return out


def prop_lambert_inverse(run):
    """W(x) e^W(x) = x on both branches; W0 >= -1 >= W-1."""
    rng, out = random.Random(16), []
    for _ in range(30):
        x = rng.uniform(-0.36, 50)
        w = _ok(run, "special.lambert_w0", [x])
        if w is None or w < -1 or abs(w * math.exp(w) - x) > 1e-14 * max(1.0, abs(x)):
            out.append(f"W0({x}) = {w!r}")
        xm = -rng.uniform(1e-6, 0.36)
        wm = _ok(run, "special.lambert_wm1", [xm])
        if wm is None or wm > -1 or abs(wm * math.exp(wm) - xm) > 1e-15:
            out.append(f"W-1({xm}) = {wm!r}")
    return out


def prop_bessel_relations(run):
    """J_(n-1) + J_(n+1) = (2n/x) J_n; jn(0)=j0, jn(1)=j1; I0 even, I1 odd; sinc even."""
    rng, out = random.Random(17), []
    for _ in range(25):
        x = rng.uniform(0.5, 40)
        n = rng.randrange(1, 20)
        a, b, c = (_ok(run, "special.bessel_jn", [n - 1, x]), _ok(run, "special.bessel_jn", [n, x]),
                   _ok(run, "special.bessel_jn", [n + 1, x]))
        scale = max(abs(a), abs(b) * 2 * n / x, abs(c)) if None not in (a, b, c) else 0
        if None in (a, b, c) or abs(a + c - 2 * n / x * b) > 4e-15 * max(scale, 1e-300) + 1e-17:
            out.append(f"recurrence n={n} x={x}: {a!r} {b!r} {c!r}")
        if _ok(run, "special.bessel_jn", [0, x]) != _ok(run, "special.bessel_j0", [x]):
            out.append(f"jn(0,{x}) != j0({x})")
        if _ok(run, "special.bessel_jn", [1, x]) != _ok(run, "special.bessel_j1", [x]):
            out.append(f"jn(1,{x}) != j1({x})")
        if _ok(run, "special.bessel_i0", [-x]) != _ok(run, "special.bessel_i0", [x]):
            out.append(f"I0 not even at {x}")
        if _ok(run, "special.bessel_i1", [-x]) != -_ok(run, "special.bessel_i1", [x]):
            out.append(f"I1 not odd at {x}")
        if _ok(run, "special.sinc", [-x]) != _ok(run, "special.sinc", [x]):
            out.append(f"sinc not even at {x}")
    return out


PROPERTIES = [
    prop_random_accuracy,
    prop_gamma_recurrence_reflection,
    prop_erf_identities,
    prop_beta_identities,
    prop_incomplete_complements,
    prop_zeta_eta_relation,
    prop_lambert_inverse,
    prop_bessel_relations,
]

# --------------------------------------------------------------------------
# confirmed engine defects (kept out of CASES): (op, args, engine, correct, cause)
# --------------------------------------------------------------------------


def _r(op, *args):
    return float(REF[op](*args))


_ASYM_PSI = ("the asymptotic series is applied after shifting x up to [8, 9) only and is cut after "
             "the 1/(252 x^6) term; the next term 1/(240 x^8) is 2.5e-10 at x = 8, so every x "
             "below ~100 carries an absolute error of ~1e-10 (src/special_functions.rs digamma)")
_ASYM_PSI1 = ("same truncation as digamma: shift to x >= 8, series cut after 1/(42 x^7); the "
              "omitted -1/(30 x^9) is 2.5e-10 at x = 8, rel err ~1e-9 (trigamma)")
_CAP = ("INC_MAX_ITER = 300 caps the series / continued fraction; for x near a the series "
        "terms decay like exp(-n^2 / 2a), needing ~sqrt(72 a) terms (850 at a = 1e4), so the "
        "sum is silently truncated. The comment above the constant claims convergence for "
        "every admitted argument; no NO_CONVERGE is reported")

# Found by this file, fixed in v2.2 (src/fixes_numeric_v2.rs, src/special_functions.rs)
# and now checked as cases by verify/themes/numeric_fixes.py. Kept as the record.
FIXED_IN_V2_2 = [
    ("special.digamma", [1], -0.5772156651431194, _r("special.digamma", 1),
     "psi(1) = -Euler gamma; rel err 4.2e-10: " + _ASYM_PSI),
    ("special.digamma", [8], 2.015641477714023, _r("special.digamma", 8), "rel err 1.2e-10: " + _ASYM_PSI),
    ("special.digamma", [1.4616321449683622], -1.5466877821904146e-10,
     _r("special.digamma", 1.4616321449683622),
     "at the positive root of psi the absolute error 1.5e-10 is all of the result "
     "(one-ulp backward error would allow 2e-16): " + _ASYM_PSI),
    ("special.trigamma", [1], 1.6449340670881898, _r("special.trigamma", 1),
     "psi1(1) = pi^2/6; rel err 1.5e-10: " + _ASYM_PSI1),
    ("special.trigamma", [8.5], 0.12483811905851173, _r("special.trigamma", 8.5),
     "rel err 1.1e-9: " + _ASYM_PSI1),
    ("special.gamma_p", [10000, 10000], 0.4999430905781328, _r("special.gamma_p", 10000, 10000),
     "rel err 2.8e-3: " + _CAP),
    ("special.gamma_p", [10000, 9800], 0.022207279113781588, _r("special.gamma_p", 10000, 9800),
     "rel err 1.2e-5: " + _CAP),
    ("special.gamma_p", [1000000, 1000000], 0.11829289474668199, _r("special.gamma_p", 1000000, 1000000),
     "0.118 instead of 0.500: " + _CAP),
    ("special.gamma_q", [10000, 10000], 0.5000569094218672, _r("special.gamma_q", 10000, 10000),
     "Q = 1 - P inherits the truncated P: " + _CAP),
    ("special.gamma_q", [0.001, 1], 0.0002196083575849439, _r("special.gamma_q", 0.001, 1),
     "rel err 2.8e-12: for x < a + 1 gamma_q returns 1 - gamma_p_series, cancelling ~12 "
     "digits when P is close to 1 (small a); the doc comment says Q is computed on its own "
     "branch to keep the tail's relative accuracy, which only holds for x >= a + 1"),
    ("special.beta", [1e-5, 1e5], 99987.91059609667, _r("special.beta", 1e-5, 1e5),
     "rel err 6.8e-11: B = exp(lgamma(a) + lgamma(b) - lgamma(a+b)) subtracts two lgamma "
     "values of ~1.05e6 that agree to 11 digits; the absolute rounding of each (~1e-10) "
     "becomes the relative error of B (needs a ratio / Lanczos-style formula for large b)"),
    ("special.beta_inc", [10000, 10000, 0.5], 0.5000000000141214, 0.5,
     "I_(1/2)(a, a) = 1/2 exactly; err 1.4e-11 from the front factor exp(lgamma(a+b) - "
     "lgamma(a) - lgamma(b) + a ln x + b ln(1-x)) whose terms are ~1.8e5"),
    ("special.beta_inc", [1000000, 1000000, 0.5], 0.499999620346396, 0.5,
     "err 3.8e-7: the Lentz continued fraction needs 526 iterations here but INC_MAX_ITER "
     "stops it at 300 (a Python replica of beta_cf with the cap reproduces 0.499999620346396 "
     "exactly; without the cap it gives 0.50000000047, the rest being the front factor)"),
    ("special.lambert_w0", [-0.367879441171441], -1.0, _r("special.lambert_w0", -0.367879441171441),
     "|x + 1/e| = 1.3e-15 <= 8*EPSILON, so lambert_w snaps to the branch value -1. The "
     "window is 32 ulps of x wide, and inside it W differs from -1 by up to 1e-7 (here "
     "8.5e-8, 48x the one-ulp backward-error bound); a window of 1-2 ulps would suffice"),
    ("special.lambert_wm1", [-0.367879441171441], -1.0, _r("special.lambert_wm1", -0.367879441171441),
     "same 8*EPSILON snapping window as lambert_w0, on the -1 branch"),
]
