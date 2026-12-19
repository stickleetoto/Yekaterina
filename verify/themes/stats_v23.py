"""Theme v2.3 Statistics and probability: the operations v2.3 adds.

References: numpy.quantile (all nine methods), exact Fractions for weighted
variances, scipy.stats.shapiro, scipy.stats distributions and mpmath at 50
digits for the tails and quantiles, and a Python re-implementation of the
bootstrap (same SplitMix64 stream, same percentile rule). Never engine output.
"""
import random
from fractions import Fraction

import mpmath as mp
import numpy as np
from scipy import stats

mp.mp.dps = 50

METHODS = ["inverted_cdf", "averaged_inverted_cdf", "closest_observation", "interpolated_inverted_cdf",
           "hazen", "weibull", "linear", "median_unbiased", "normal_unbiased"]

CASES = []
_rnd = random.Random(23)
DATASETS = [
    [7, 1, 10, 3, 5, 2, 9, 4, 8, 6],
    [3.5],
    [2, 2, 2, 9],
    [-5.5, 0.25, 1e3, -1e-3, 42, 7.75, 0],
    [_rnd.gauss(0, 1) for _ in range(31)],
]
for data in DATASETS:
    for m in METHODS:
        for q in [0.0, 0.05, 0.25, 0.3, 0.5, 0.9, 1.0]:
            want = float(np.quantile(np.array(data, dtype=float), q, method=m))
            CASES.append(("stat.quantile_method", [data, q, m], want, 4e-16 * max(1.0, abs(want))))
CASES.append(("stat.quantile_method", [[1, 2, 3, 4], [0.25, 0.75]], [1.75, 3.25], 0))   # default linear

# Weighted variance from exact rationals.
def _wvar(x, w, kind):
    x = [Fraction(v) for v in x]
    w = [Fraction(v) for v in w]
    W = sum(w)
    m = sum(a * b for a, b in zip(x, w)) / W
    s = sum(b * (a - m) ** 2 for a, b in zip(x, w))
    d = {"population": W, "frequency": W - 1, "reliability": W - sum(b * b for b in w) / W}[kind]
    return float(s / d)


for x, w in [([1, 2, 3, 4], [1, 1, 1, 1]), ([1, 2, 3], [1, 2, 3]), ([2.5, -1, 4, 10], [0.1, 0.4, 0.3, 0.2]),
             ([1e9 + 1, 1e9 + 2, 1e9 + 3], [1, 1, 2]), ([5, 5, 5], [1, 2, 3])]:
    for kind in ["population", "frequency", "reliability"]:
        if kind == "frequency" and sum(w) <= 1:
            continue
        want = _wvar(x, w, kind)
        CASES.append(("stat.weighted_variance", [x, w, kind], want, 1e-14 * max(1.0, abs(want))))
CASES.append(("stat.weighted_variance", [[1, 2, 3, 4], [1, 1, 1, 1]], 1.25, 0))   # default population


# Bootstrap: the same SplitMix64 stream and percentile rule in Python.
M64 = (1 << 64) - 1


def _splitmix(seed):
    state = seed
    while True:
        state = (state + 0x9E3779B97F4A7C15) & M64
        z = state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & M64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & M64
        yield z ^ (z >> 31)


def _stat(name, xs):
    n = len(xs)
    mean = sum(xs) / n
    if name == "mean":
        return mean
    if name == "median":
        return float(np.quantile(np.array(xs), 0.5))
    v = sum((a - mean) ** 2 for a in xs) / (n - 1)
    return v ** 0.5 if name == "std" else v


def _bootstrap(xs, name, conf, resamples, seed):
    rng = _splitmix(seed)
    n = len(xs)
    vals = []
    for _ in range(resamples):
        sample = [xs[(next(rng) * n) >> 64] for _ in range(n)]
        vals.append(_stat(name, sample))
    vals.sort()
    lo = float(np.quantile(np.array(vals), (1 - conf) / 2))
    hi = float(np.quantile(np.array(vals), (1 + conf) / 2))
    return {"estimate": _stat(name, list(xs)), "low": lo, "high": hi, "confidence": conf, "resamples": resamples, "seed": seed}


BOOT = [2.1, 3.4, 1.9, 5.6, 4.4, 3.3, 2.8, 4.9, 3.0, 3.7]
for name, conf, res, seed in [("mean", 0.95, 400, 0), ("median", 0.9, 300, 7), ("std", 0.8, 200, 123), ("variance", 0.95, 150, 2**63)]:
    want = _bootstrap(BOOT, name, conf, res, seed)
    CASES.append(("stat.bootstrap_ci", [BOOT, name, conf, res, seed], want, 1e-12))

# Shapiro-Wilk against scipy (AS R94 with 7-digit normal scores: W to ~1e-6).
for data in [
    [148, 154, 158, 160, 161, 162, 166, 170, 182, 195, 236, 140],
    [1, 2, 3],
    [2.3, 4.1, 0.5, 3.3],
    [1.2, 0.8, 1.9, 2.4, 0.1, 3.3, 1.1],
    [_rnd.gauss(10, 2) for _ in range(50)],
    [_rnd.expovariate(1.0) for _ in range(200)],
    [_rnd.uniform(0, 1) for _ in range(1000)],
]:
    r = stats.shapiro(data)
    CASES.append(("test.shapiro_wilk", [data], {"w": float(r.statistic), "p": float(r.pvalue)}, 2e-6))


# Distribution tails and quantiles against mpmath.
def _gamma_sf(x, k, t):
    return float(mp.gammainc(k, x / t, mp.inf, regularized=True))


def _beta_sf(x, a, b):
    return float(1 - mp.betainc(a, b, 0, x, regularized=True)) if x < 0.5 else float(mp.betainc(a, b, x, 1, regularized=True))


for x, k, t in [(2, 1, 1), (0.5, 3, 2), (50, 2.5, 1), (400, 10, 3), (1e-3, 0.3, 1), (30, 30, 1)]:
    want = _gamma_sf(x, k, t)
    CASES.append(("prob.gamma_sf", [x, k, t], want, 1e-13 * want))
for x, a, b in [(0.3, 1, 1), (0.2, 2, 5), (0.99, 3, 0.5), (0.999, 10, 10), (0.01, 0.5, 0.5)]:
    want = _beta_sf(x, a, b)
    CASES.append(("prob.beta_sf", [x, a, b], want, 1e-13 * want))
for lam, k in [(2, 1), (10, 30), (0.5, 0), (100, 150), (3, 25)]:
    want = float(mp.gammainc(k + 1, 0, lam, regularized=True))   # P(X > k) = P(k + 1, lambda)
    CASES.append(("prob.poisson_sf", [lam, k], want, 1e-13 * want))
for n, k, p in [(4, 2, 0.5), (20, 15, 0.3), (100, 90, 0.5), (10, 0, 0.1), (50, 49, 0.2)]:
    want = float(sum(mp.binomial(n, j) * mp.mpf(p) ** j * (1 - mp.mpf(p)) ** (n - j) for j in range(k + 1, n + 1)))
    CASES.append(("prob.binomial_sf", [n, k, p], want, 1e-12 * want))
for p, rate in [(0.5, 2), (0.999, 0.1), (1e-12, 1)]:
    want = float(-mp.log1p(-mp.mpf(p)) / rate)
    CASES.append(("prob.exponential_ppf", [p, rate], want, 2e-16 * want))
for p, mu, s in [(0.5, 0, 1), (0.975, 1, 0.5), (0.01, -2, 2)]:
    want = float(mp.exp(mu + s * mp.sqrt(2) * mp.erfinv(2 * mp.mpf(p) - 1)))
    CASES.append(("prob.lognormal_ppf", [p, mu, s], want, 1e-14 * want))
for p, k, lam in [(0.5, 1.5, 2), (0.99, 0.5, 1), (0.1, 3, 10)]:
    want = float(lam * (-mp.log1p(-mp.mpf(p))) ** (1 / mp.mpf(k)))
    CASES.append(("prob.weibull_ppf", [p, k, lam], want, 4e-16 * want))


def quantile_round_trips(run):
    bad = []
    for p in [1e-10, 0.001, 0.1, 0.5, 0.9, 0.999, 1 - 1e-9]:
        for k, t in [(0.5, 1), (2, 3), (50, 0.1)]:
            kind, x = run("prob.gamma_ppf", [p, k, t])
            kind2, c = run("prob.gamma_cdf", [x, k, t]) if kind == "ok" else ("err", None)
            if kind != "ok" or kind2 != "ok" or abs(c - p) > 1e-13 * max(p, 1e-300) + 1e-15:
                bad.append(f"gamma_ppf({p}, {k}, {t}) = {x}, cdf back {c}")
        for a, b in [(0.5, 0.5), (2, 5), (30, 3)]:
            kind, x = run("prob.beta_ppf", [p, a, b])
            ref = float(stats.beta.ppf(p, a, b))   # Boost ibeta_inv
            if kind != "ok" or abs(x - ref) > 1e-12 * max(ref, 1e-300):
                bad.append(f"beta_ppf({p}, {a}, {b}) = {x}, mpmath {ref}")
    return bad


def gamma_ppf_matches_scipy(run):
    bad = []
    for p, k, t in [(0.5, 1, 1), (0.95, 2.5, 2), (0.01, 10, 1), (0.999, 0.3, 4)]:
        ref = float(stats.gamma.ppf(p, k, scale=t))   # Boost gamma_p_inv
        kind, x = run("prob.gamma_ppf", [p, k, t])
        if kind != "ok" or abs(x - ref) > 1e-12 * ref:
            bad.append(f"gamma_ppf({p}, {k}, {t}) = {x}, mpmath {ref}")
    return bad


def sf_plus_cdf_is_one(run):
    bad = []
    for x, k, t in [(1, 2, 1), (5, 3, 2)]:
        _, s = run("prob.gamma_sf", [x, k, t])
        _, c = run("prob.gamma_cdf", [x, k, t])
        if abs(s + c - 1) > 1e-14:
            bad.append(f"gamma sf + cdf at {x}: {s + c}")
    for lam, k in [(4, 2), (10, 12)]:
        _, s = run("prob.poisson_sf", [lam, k])
        _, c = run("prob.poisson_cdf", [lam, k])
        if abs(s + c - 1) > 1e-14:
            bad.append(f"poisson sf + cdf: {s + c}")
    return bad


def bootstrap_reproducible_and_seeded(run):
    a = run("stat.bootstrap_ci", [BOOT, "mean", 0.9, 300, 5])
    b = run("stat.bootstrap_ci", [BOOT, "mean", 0.9, 300, 5])
    c = run("stat.bootstrap_ci", [BOOT, "mean", 0.9, 300, 6])
    bad = []
    if a != b:
        bad.append("same seed, different result")
    if a == c:
        bad.append("different seed, same result")
    return bad


PROPERTIES = [quantile_round_trips, gamma_ppf_matches_scipy, sf_plus_cdf_is_one, bootstrap_reproducible_and_seeded]

ERRORS = [
    ("stat.quantile_method", [[1, 2], 0.5, "nope"], "DOMAIN"),
    ("stat.quantile_method", [[], 0.5], "ARG"),
    ("stat.quantile_method", [[1, 2], 1.5], "DOMAIN"),
    ("stat.quantile_method", [[1, 2], -0.1], "DOMAIN"),
    ("stat.quantile_method", [[1, 2], 0.5, 7], "TYPE"),
    ("stat.quantile_method", [[1, "a"], 0.5], "TYPE"),
    ("stat.quantile_method", [[1, 2]], "ARG"),
    ("stat.weighted_variance", [[1, 2], [1]], "SHAPE"),
    ("stat.weighted_variance", [[1, 2], [1, -1]], "DOMAIN"),
    ("stat.weighted_variance", [[1, 2], [0, 0]], "DOMAIN"),
    ("stat.weighted_variance", [[1, 2], [0.5, 0.25], "frequency"], "DOMAIN"),   # sum of weights <= 1
    ("stat.weighted_variance", [[1, 2], [1, 1], "other"], "DOMAIN"),
    ("stat.weighted_variance", [[], []], "ARG"),
    ("stat.bootstrap_ci", [BOOT, "mode"], "DOMAIN"),
    ("stat.bootstrap_ci", [BOOT, "mean", 1.0], "DOMAIN"),
    ("stat.bootstrap_ci", [BOOT, "mean", 0.9, 5], "DOMAIN"),
    ("stat.bootstrap_ci", [BOOT, "mean", 0.9, 100001], "LIMIT"),
    ("stat.bootstrap_ci", [[1.0] * 10000, "mean", 0.9, 5000], "LIMIT"),
    ("stat.bootstrap_ci", [[1], "std"], "ARG"),
    ("stat.bootstrap_ci", [[]], "ARG"),
    ("test.shapiro_wilk", [[1, 2]], "ARG"),
    ("test.shapiro_wilk", [[3, 3, 3]], "DOMAIN"),
    ("test.shapiro_wilk", [list(range(5001))], "LIMIT"),
    ("prob.gamma_ppf", [1.5, 1, 1], "DOMAIN"),
    ("prob.gamma_ppf", [1, 1, 1], "NONFINITE"),
    ("prob.gamma_ppf", [0.5, 0, 1], "DOMAIN"),
    ("prob.gamma_sf", [1, 1, -1], "DOMAIN"),
    ("prob.beta_sf", [1.5, 1, 1], "DOMAIN"),
    ("prob.beta_ppf", [0.5, 1, 0], "DOMAIN"),
    ("prob.exponential_ppf", [0.5, 0], "DOMAIN"),
    ("prob.exponential_ppf", [1, 1], "NONFINITE"),
    ("prob.lognormal_ppf", [0.5, 0, 0], "DOMAIN"),
    ("prob.weibull_ppf", [-0.1, 1, 1], "DOMAIN"),
    ("prob.poisson_sf", [0, 1], "DOMAIN"),
    ("prob.poisson_sf", [1, 1.5], "TYPE"),
    ("prob.binomial_sf", [10, 2, 1.5], "DOMAIN"),
    ("prob.binomial_sf", [10.5, 2, 0.5], "TYPE"),
    ("prob.binomial_sf", [10, 2], "ARG"),
]
CASES += [
    ("prob.beta_ppf", [1, 2, 3], 1.0, 0),
    ("prob.gamma_ppf", [0, 2, 3], 0.0, 0),
    ("prob.poisson_sf", [3, -1], 1.0, 0),
    ("prob.binomial_sf", [10, 10, 0.5], 0.0, 0),
    ("prob.binomial_sf", [10, -1, 0.5], 1.0, 0),
]
