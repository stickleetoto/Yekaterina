"""Theme v2.3 Statistics and probability - the prob.* family (77 operations:
76 visible in yk.find plus the hidden alias prob.inv_logit).

Declared in src/registry.rs (argument names in src/registry_v15.rs
V15_SIGNATURES), implemented in two modules:

- src/probability.rs (v1.2, frozen): combination, permutation, binomial and
  Poisson pmf/cdf, normal pdf/cdf, exponential and uniform pdf/cdf, sigmoid,
  softmax, logsumexp, binary_entropy, odds, from_odds. normal_cdf uses the
  Abramowitz-Stegun 7.1.26 erf approximation (|error| <= 1.5e-7).
- src/advanced_probability.rs: moments, simple probability rules, Bernoulli
  divergences, and the continuous distributions t / chi2 / F / normal_sf /
  normal_ppf / gamma / beta / lognormal / weibull built on
  special_functions::gamma_p, gamma_q, beta_inc (fixed in v2.2 for large
  parameters) and libm erfc / lgamma. Quantiles: bisection (200 steps) after a
  bracket doubled at most 200 times; normal_ppf is Acklam + two Halley steps.

prob.inv_logit is hidden from yk.find (V15_HIDDEN -> prob.sigmoid) but still
callable and is checked here too.

Reference: mpmath at 50 significant digits, evaluated at the exact binary value
of each double argument (quantiles by root finding in mpmath, seeded from
scipy.stats 1.17), or exact rational arithmetic with `fractions` where the
definition is rational. No value is copied from the engine.

Tolerance of a case (absolute, as the runner applies it):

    tol = REL[op] * |f| + ulp(float(f))  +  |df/dx| * ulp(x)

where x is the FIRST argument (the point x for pdf/cdf/sf, p for a quantile).
The last term is the one-ulp backward error, which is what a double-precision
library can promise where the problem's condition number is large (deep
normal tails exp(-z^2/2), quantiles near p = 1); elsewhere it is far below
REL. REL per function is about twice the worst relative error measured over
the table (engine v2.2 binary, Windows x86-64); the measured value is the
comment next to it. Points where the engine is worse (or wrong) are not in
CASES but in KNOWN_DEFECTS, with the cause read from the Rust source.

Error contract (from the implementation): wrong arity ARG; a non-number, or a
non-integer where a count is expected (n, k of binomial/Poisson/geometric/
hypergeometric/bernoulli x), TYPE; a probability outside [0, 1] (or outside
(0, 1) for logit, odds_ratio, geometric, negative binomial, cross-entropy and
kl q), a non-positive scale/rate/df/std, min >= max, k > n, or x outside the
support of gamma/beta/lognormal/weibull is DOMAIN; an infinite result is
NONFINITE (also overflow, and a pdf pole such as chi2_pdf(0, 1)); conditional
with P(B) = 0 and normalize_weights with zero sum are DIV0; empty lists EMPTY;
mismatched or empty paired lists SHAPE; poisson_pmf k > 170 LIMIT while
poisson_cdf k > 170 is DOMAIN.
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

import mpmath as mp
from scipy import stats as st

mp.mp.dps = 50
M = mp.mpf
F = Fr  # Fraction of the exact binary value of a double: F(0.1) != F(1, 10)

# --------------------------------------------------------------------------
# reference functions
# --------------------------------------------------------------------------


def _ncdf(z):
    return mp.erfc(-z / mp.sqrt(2)) / 2


def _nsf(z):
    return mp.erfc(z / mp.sqrt(2)) / 2


def _t_lower(x, v):
    """P(T <= x) for x <= 0 via the incomplete beta, exact in mpmath."""
    x, v = M(x), M(v)
    return mp.betainc(v / 2, M(1) / 2, 0, v / (v + x * x), regularized=True) / 2


def _t_cdf(x, v):
    return _t_lower(x, v) if x <= 0 else 1 - _t_lower(-x, v)


def _t_sf(x, v):
    return _t_cdf(-x, v)


def _t_pdf(x, v):
    x, v = M(x), M(v)
    return mp.exp(mp.loggamma((v + 1) / 2) - mp.loggamma(v / 2)) / mp.sqrt(v * mp.pi) \
        * (1 + x * x / v) ** (-(v + 1) / 2)


def _chi2_cdf(x, k):
    return M(0) if x <= 0 else mp.gammainc(M(k) / 2, 0, M(x) / 2, regularized=True)


def _chi2_sf(x, k):
    return M(1) if x <= 0 else mp.gammainc(M(k) / 2, M(x) / 2, mp.inf, regularized=True)


def _chi2_pdf(x, k):
    x, h = M(x), M(k) / 2
    if x == 0:
        return M(1) / 2 if k == 2 else M(0)
    return mp.exp((h - 1) * mp.log(x) - x / 2 - h * mp.log(2) - mp.loggamma(h))


def _f_cdf(x, a, b):
    if x <= 0:
        return M(0)
    x, a, b = M(x), M(a), M(b)
    return mp.betainc(a / 2, b / 2, 0, a * x / (a * x + b), regularized=True)


def _f_sf(x, a, b):
    if x <= 0:
        return M(1)
    x, a, b = M(x), M(a), M(b)
    return mp.betainc(b / 2, a / 2, 0, b / (a * x + b), regularized=True)


def _f_pdf(x, a, b):
    x, a, b = M(x), M(a), M(b)
    if x == 0:
        return M(1) if a == 2 else M(0)
    return mp.exp(a / 2 * mp.log(a / b) + (a / 2 - 1) * mp.log(x) - (a + b) / 2 * mp.log(1 + a * x / b)
                  - mp.log(mp.beta(a / 2, b / 2)))


def _gamma_pdf(x, k, t):
    x, k, t = M(x), M(k), M(t)
    if x == 0:
        return 1 / t if k == 1 else M(0)
    return mp.exp((k - 1) * mp.log(x / t) - x / t - mp.log(t) - mp.loggamma(k))


def _beta_pdf(x, a, b):
    x, a, b = M(x), M(a), M(b)
    if x == 0 or x == 1:
        edge = a if x == 0 else b
        return 1 / mp.beta(a, b) if edge == 1 else M(0)
    return mp.exp((a - 1) * mp.log(x) + (b - 1) * mp.log(1 - x) - mp.log(mp.beta(a, b)))


def _lognormal_pdf(x, m, s):
    if x == 0:
        return M(0)
    x, m, s = M(x), M(m), M(s)
    z = (mp.log(x) - m) / s
    return mp.exp(-z * z / 2) / (x * s * mp.sqrt(2 * mp.pi))


def _lognormal_cdf(x, m, s):
    return M(0) if x == 0 else _ncdf((mp.log(M(x)) - M(m)) / M(s))


def _weibull_pdf(x, k, l):
    x, k, l = M(x), M(k), M(l)
    if x == 0:
        return 1 / l if k == 1 else M(0)
    return k / l * (x / l) ** (k - 1) * mp.exp(-(x / l) ** k)


def _weibull_cdf(x, k, l):
    return -mp.expm1(-(M(x) / M(l)) ** M(k))


def _quantile(cdf, sf, p, x0, lo_bound=None):
    """Root of cdf(x) = p (p <= 1/2) or sf(x) = 1 - p, solved in log space by
    the secant method in mpmath, seeded from scipy; 1 - p is exact in mpmath."""
    p = M(p)
    if p <= M(1) / 2:
        g = lambda x: mp.log(cdf(x)) - mp.log(p)
    else:
        g = lambda x: mp.log(sf(x)) - mp.log(1 - p)
    x0 = M(x0)
    x1 = x0 * (1 + M(10) ** -8) if x0 != 0 else M(10) ** -8
    root = mp.findroot(g, (x0, x1), solver="secant", tol=M(10) ** -45, maxsteps=200)
    assert abs(g(root)) < M(10) ** -20, (p, root)
    return root


def _t_ppf(p, v):
    if p == 0.5:
        return M(0)
    if p < 0.5:  # solve on the lower tail, where t_cdf keeps its relative accuracy
        return _quantile(lambda x: _t_cdf(x, v), lambda x: _t_sf(x, v), p, st.t.ppf(p, v))
    return -_t_ppf_lower_mirror(p, v)


def _t_ppf_lower_mirror(p, v):
    q = 1 - M(p)  # exact
    return _quantile(lambda x: _t_cdf(x, v), lambda x: _t_sf(x, v), q, st.t.ppf(float(q), v))


def _normal_ppf(p, m, s):
    if p == 0.5:
        return M(m)
    z = _quantile(lambda x: _ncdf(x), lambda x: _nsf(x), p, st.norm.ppf(p))
    return M(m) + M(s) * z


def _chi2_ppf(p, k):
    if p == 0:
        return M(0)
    return _quantile(lambda x: _chi2_cdf(x, k), lambda x: _chi2_sf(x, k), p, st.chi2.ppf(p, k))


def _f_ppf(p, a, b):
    return _quantile(lambda x: _f_cdf(x, a, b), lambda x: _f_sf(x, a, b), p, st.f.ppf(p, a, b))


def _binom_pmf(n, k, p):
    p = F(p)
    return Fr(math.comb(n, k)) * p ** k * (1 - p) ** (n - k) if k <= n else Fr(0)


def _binom_cdf(n, k, p):
    p, k = M(p), min(k, n)
    return mp.fsum(mp.binomial(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def _poisson_pmf(lam, k):
    lam = M(lam)
    if lam == 0:
        return M(1) if k == 0 else M(0)
    return mp.exp(-lam + k * mp.log(lam) - mp.loggamma(k + 1))


def _poisson_cdf(lam, k):
    if lam == 0:
        return M(1)
    return mp.gammainc(k + 1, M(lam), mp.inf, regularized=True)


def _hyper(N, K, n, k):
    if k > K or k > n or n - k > N - K:
        return Fr(0)
    return Fr(math.comb(K, k) * math.comb(N - K, n - k), math.comb(N, n))


def _entropy2(p):
    p = M(p)
    if p == 0 or p == 1:
        return M(0)
    return -(p * mp.log(p) + (1 - p) * mp.log1p(-p)) / mp.log(2)


def _xlogy(a, b):
    return M(0) if a == 0 else a * mp.log(a / b)


def _kl(p, q):
    p, q = M(p), M(q)
    return _xlogy(p, q) + _xlogy(1 - p, 1 - q)


def _js(p, q):
    p, q = M(p), M(q)
    m = (p + q) / 2
    return (_xlogy(p, m) + _xlogy(1 - p, 1 - m) + _xlogy(q, m) + _xlogy(1 - q, 1 - m)) / 2


def _bce(y, p):
    y, p = M(y), M(p)
    return -(y * mp.log(p) + (1 - y) * mp.log1p(-p))


def _bayes(prior, sens, spec, positive):
    prior, sens, spec = F(prior), F(sens), F(spec)
    if positive:
        a, b = sens * prior, (1 - spec) * (1 - prior)
    else:
        a, b = (1 - sens) * prior, spec * (1 - prior)
    return a / (a + b)


def _expected(xs, ps):
    return sum(F(x) * F(p) for x, p in zip(xs, ps))


def _dvar(xs, ps):
    m = _expected(xs, ps)
    return sum(F(p) * (F(x) - m) ** 2 for x, p in zip(xs, ps))


def _softmax(xs):
    m = max(xs)
    es = [mp.exp(M(x) - M(m)) for x in xs]
    s = mp.fsum(es)
    return [e / s for e in es]


def _sigmoid(x):
    return 1 / (1 + mp.exp(-M(x)))


REF = {
    "prob.combination": lambda n, k: Fr(math.comb(n, k)),
    "prob.permutation": lambda n, k: Fr(math.perm(n, k)),
    "prob.binomial_pmf": _binom_pmf,
    "prob.binomial_cdf": _binom_cdf,
    "prob.poisson_pmf": _poisson_pmf,
    "prob.poisson_cdf": _poisson_cdf,
    "prob.normal_pdf": lambda x, m, s: mp.npdf(M(x), M(m), M(s)),
    "prob.normal_cdf": lambda x, m, s: _ncdf((M(x) - M(m)) / M(s)),
    "prob.normal_sf": lambda x, m, s: _nsf((M(x) - M(m)) / M(s)),
    "prob.normal_ppf": _normal_ppf,
    "prob.exponential_pdf": lambda x, r: M(0) if x < 0 else M(r) * mp.exp(-M(r) * M(x)),
    "prob.exponential_cdf": lambda x, r: M(0) if x < 0 else -mp.expm1(-M(r) * M(x)),
    "prob.uniform_pdf": lambda x, a, b: Fr(0) if x < a or x > b else 1 / (F(b) - F(a)),
    "prob.uniform_cdf": lambda x, a, b: Fr(0) if x <= a else Fr(1) if x >= b else (F(x) - F(a)) / (F(b) - F(a)),
    "prob.sigmoid": _sigmoid,
    "prob.inv_logit": _sigmoid,
    "prob.softmax": _softmax,
    "prob.normalize_weights": lambda ws: [F(w) / sum(F(v) for v in ws) for w in ws],
    "prob.logsumexp": lambda xs: mp.log(mp.fsum(mp.exp(M(x)) for x in xs)),
    "prob.binary_entropy": _entropy2,
    "prob.odds": lambda p: F(p) / (1 - F(p)),
    "prob.from_odds": lambda o: F(o) / (1 + F(o)),
    "prob.logit": lambda p: mp.log(M(p) / (1 - M(p))),
    "prob.binary_cross_entropy": _bce,
    "prob.kl_bernoulli": _kl,
    "prob.js_bernoulli": _js,
    "prob.bayes_positive": lambda a, b, c: _bayes(a, b, c, True),
    "prob.bayes_negative": lambda a, b, c: _bayes(a, b, c, False),
    "prob.complement": lambda p: 1 - F(p),
    "prob.union_independent": lambda a, b: F(a) + F(b) - F(a) * F(b),
    "prob.intersection_independent": lambda a, b: F(a) * F(b),
    "prob.conditional": lambda j, c: F(j) / F(c),
    "prob.total_probability": lambda c, w: _expected(c, w),
    "prob.odds_ratio": lambda a, b: (F(a) / (1 - F(a))) / (F(b) / (1 - F(b))),
    "prob.bernoulli_pmf": lambda x, p: F(p) if x == 1 else 1 - F(p),
    "prob.bernoulli_mean": lambda p: F(p),
    "prob.bernoulli_variance": lambda p: F(p) * (1 - F(p)),
    "prob.binomial_mean": lambda n, p: n * F(p),
    "prob.binomial_variance": lambda n, p: n * F(p) * (1 - F(p)),
    "prob.poisson_mean": lambda l: F(l),
    "prob.poisson_variance": lambda l: F(l),
    "prob.geometric_pmf": lambda k, p: mp.exp((k - 1) * mp.log1p(-M(p))) * M(p),
    "prob.geometric_cdf": lambda k, p: -mp.expm1(k * mp.log1p(-M(p))),
    "prob.geometric_mean": lambda p: 1 / F(p),
    "prob.geometric_variance": lambda p: (1 - F(p)) / F(p) ** 2,
    "prob.negative_binomial_pmf": lambda k, r, p: math.comb(k - 1, r - 1) * F(p) ** r * (1 - F(p)) ** (k - r),
    "prob.hypergeometric_pmf": _hyper,
    "prob.normal_z": lambda x, m, s: (F(x) - F(m)) / F(s),
    "prob.normal_interval": lambda a, b, m, s: _ncdf((M(b) - M(m)) / M(s)) - _ncdf((M(a) - M(m)) / M(s)),
    "prob.normal_mean": lambda m, s: F(m),
    "prob.normal_variance": lambda m, s: F(s) ** 2,
    "prob.exponential_mean": lambda r: 1 / F(r),
    "prob.exponential_variance": lambda r: 1 / F(r) ** 2,
    "prob.uniform_mean": lambda a, b: (F(a) + F(b)) / 2,
    "prob.uniform_variance": lambda a, b: (F(b) - F(a)) ** 2 / 12,
    "prob.expected_value": _expected,
    "prob.discrete_variance": _dvar,
    "prob.t_pdf": _t_pdf,
    "prob.t_cdf": _t_cdf,
    "prob.t_sf": _t_sf,
    "prob.t_ppf": _t_ppf,
    "prob.chi2_pdf": _chi2_pdf,
    "prob.chi2_cdf": _chi2_cdf,
    "prob.chi2_sf": _chi2_sf,
    "prob.chi2_ppf": _chi2_ppf,
    "prob.f_pdf": _f_pdf,
    "prob.f_cdf": _f_cdf,
    "prob.f_sf": _f_sf,
    "prob.f_ppf": _f_ppf,
    "prob.gamma_pdf": _gamma_pdf,
    "prob.gamma_cdf": lambda x, k, t: mp.gammainc(M(k), 0, M(x) / M(t), regularized=True),
    "prob.beta_pdf": _beta_pdf,
    "prob.beta_cdf": lambda x, a, b: mp.betainc(M(a), M(b), 0, M(x), regularized=True),
    "prob.lognormal_pdf": _lognormal_pdf,
    "prob.lognormal_cdf": _lognormal_cdf,
    "prob.weibull_pdf": _weibull_pdf,
    "prob.weibull_cdf": _weibull_cdf,
}

# Operations whose first argument is a continuous point (x, or p of a
# quantile): their tolerance carries the one-ulp backward-error term.
CONTINUOUS = {
    "prob.normal_pdf", "prob.normal_cdf", "prob.normal_sf", "prob.normal_ppf",
    "prob.exponential_pdf", "prob.exponential_cdf", "prob.lognormal_pdf", "prob.lognormal_cdf",
    "prob.t_pdf", "prob.t_cdf", "prob.t_sf", "prob.t_ppf", "prob.chi2_pdf", "prob.chi2_cdf",
    "prob.chi2_sf", "prob.chi2_ppf", "prob.f_pdf", "prob.f_cdf", "prob.f_sf", "prob.f_ppf",
    "prob.gamma_pdf", "prob.gamma_cdf", "prob.beta_pdf", "prob.beta_cdf", "prob.weibull_pdf",
    "prob.weibull_cdf", "prob.sigmoid", "prob.inv_logit", "prob.logit",
}


TABLE = {
    "prob.combination": [[5, 2], [52, 5], [60, 30], [100, 50], [1000, 500], [1029, 514], [0, 0], [10, 0],
                         [10, 10]],
    "prob.permutation": [[5, 2], [10, 10], [20, 0], [100, 30], [170, 170], [171, 100]],
    "prob.binomial_pmf": [[10, 3, 0.5], [20, 0, 0.0], [20, 20, 1.0], [20, 0, 1.0], [100, 50, 0.3],
                          [1000, 500, 0.5], [1000, 1, 1e-3], [1000, 0, 1e-10], [1029, 514, 0.5],
                          [100, 0, 0.9]],
    "prob.binomial_cdf": [[10, 3, 0.5], [10, 10, 0.3], [20, 25, 0.4], [100, 30, 0.3], [100, 40, 0.3],
                          [1000, 10, 0.001], [50, 0, 0.1], [100, 0, 0.9], [500, 200, 0.5]],
    "prob.poisson_pmf": [[3, 2], [0, 0], [0, 3], [100, 100], [0.001, 0], [10, 170], [1e-300, 1],
                         [2.5, 7]],
    "prob.poisson_cdf": [[3, 2], [10, 20], [50, 40], [0, 5], [0.5, 0], [100, 60], [1e-5, 3]],
    "prob.normal_pdf": [[0, 0, 1], [1.5, 0, 1], [-3, 1, 2], [37, 0, 1], [0, 0, 1e-300],
                        [1e10, 1e10, 1e-5], [5, 2, 3], [38.5, 0, 1], [-20, 0, 1]],
    "prob.normal_sf": [[0, 0, 1], [1.96, 0, 1], [5, 0, 1], [10, 0, 1], [37, 0, 1], [-5, 0, 1],
                       [3, 1, 2], [-40, 0, 1], [26.5, 0, 1], [0.1, 0, 1], [1e-8, 0, 1]],
    "prob.normal_ppf": [[0.5, 0, 1], [0.975, 0, 1], [0.025, 0, 1], [1e-10, 0, 1], [1e-300, 0, 1],
                        [0.9999999999, 0, 1], [0.3, 5, 2], [0.02425, 0, 1], [0.97575, 0, 1],
                        [0.5000001, 0, 1], [1e-310, 0, 1], [0.84, -3, 0.5]],
    "prob.exponential_pdf": [[0, 1], [1, 2], [-1, 1], [700, 1], [2, 0.5], [1e-300, 1e300]],
    "prob.exponential_cdf": [[1, 1], [10, 0.1], [-1, 2], [50, 1], [3, 2], [0.5, 1], [0, 3]],
    "prob.uniform_pdf": [[0.5, 0, 1], [2, 0, 4], [5, 0, 4], [0, 0, 4], [4, 0, 4], [1, 0, 3]],
    "prob.uniform_cdf": [[0.5, 0, 1], [1, 0, 3], [-1, 0, 1], [2, 0, 1], [0.25, -1, 1], [0.1, 0, 0.3]],
    "prob.sigmoid": [[0], [1], [-1], [40], [-745], [-800], [37], [-20], [1e-10], [710]],
    "prob.inv_logit": [[0], [2], [-2], [-745], [30], [-1e-300]],
    "prob.logsumexp": [[[0, 0]], [[1000, 1000]], [[1, 2, 3]], [[-1000, -1000]], [[5]], [[-800, 0]],
                       [[1e300, 1e300]]],
    "prob.binary_entropy": [[0.5], [0], [1], [0.1], [0.11], [0.999], [0.25]],
    "prob.odds": [[0.5], [0], [0.75], [0.2], [0.9999999999999999], [1e-300]],
    "prob.from_odds": [[1], [0], [3], [1e300], [1e-300], [0.25]],
    "prob.logit": [[0.5], [0.75], [0.1], [1e-300], [0.9999999], [0.5000001], [0.25]],
    "prob.binary_cross_entropy": [[1, 0.9], [0, 0.9], [0.5, 0.5], [1, 1e-300], [0.3, 0.2], [0, 0.5]],
    "prob.kl_bernoulli": [[0.5, 0.5], [0, 0.5], [1, 0.5], [0.1, 0.9], [0.3, 0.4], [1, 1e-300]],
    "prob.js_bernoulli": [[0.5, 0.5], [0, 1], [0.1, 0.9], [0.3, 0.4], [1, 1], [0, 0], [0, 0.5]],
    "prob.bayes_positive": [[0.01, 0.99, 0.95], [0.5, 0.9, 0.9], [0, 0.9, 0.9], [1, 0.5, 0.5],
                            [0.001, 1, 1], [0.2, 0, 0.7]],
    "prob.bayes_negative": [[0.01, 0.99, 0.95], [0.5, 0.9, 0.9], [0, 0.9, 0.9], [1, 0.5, 0.5],
                            [0.3, 1, 0.8]],
    "prob.complement": [[0.3], [0], [1], [1e-20], [0.75]],
    "prob.union_independent": [[0.5, 0.5], [0, 0], [1, 0.3], [0.1, 0.2], [1e-20, 1e-20]],
    "prob.intersection_independent": [[0.5, 0.5], [0, 1], [1, 1], [0.3, 0.7], [1e-200, 1e-200]],
    "prob.conditional": [[0.2, 0.5], [0, 0.5], [0.5, 0.5], [1e-300, 1e-300], [0.1, 0.3]],
    "prob.total_probability": [[[0.9, 0.2], [0.3, 0.7]], [[1, 0], [0.5, 0.5]], [[0.5], [1]],
                               [[0.1, 0.2, 0.3], [0.2, 0.3, 0.5]]],
    "prob.odds_ratio": [[0.5, 0.5], [0.75, 0.5], [0.2, 0.6], [1e-10, 0.5]],
    "prob.bernoulli_pmf": [[1, 0.3], [0, 0.3], [0, 0], [1, 1], [0, 1]],
    "prob.bernoulli_mean": [[0.3], [0], [1]],
    "prob.bernoulli_variance": [[0.3], [0.5], [0], [1]],
    "prob.binomial_mean": [[10, 0.3], [0, 0.5], [1000000, 1e-6]],
    "prob.binomial_variance": [[10, 0.3], [20, 0.5], [7, 0], [1000000, 1e-6]],
    "prob.poisson_mean": [[3], [1e-300], [1e300]],
    "prob.poisson_variance": [[3], [0.25], [1e300]],
    "prob.geometric_pmf": [[1, 0.3], [3, 0.5], [10, 0.1], [1000, 0.001], [2, 0.9]],
    "prob.geometric_cdf": [[1, 0.5], [3, 0.5], [10, 0.1], [1000, 0.001], [5, 0.9]],
    "prob.geometric_mean": [[0.5], [0.1], [1e-300]],
    "prob.geometric_variance": [[0.5], [0.1], [0.9]],
    "prob.negative_binomial_pmf": [[5, 3, 0.5], [3, 3, 0.2], [10, 1, 0.3], [100, 10, 0.1]],
    "prob.hypergeometric_pmf": [[50, 5, 10, 2], [52, 4, 5, 1], [10, 3, 3, 3], [10, 3, 4, 4],
                                [100, 50, 50, 25], [20, 0, 5, 0], [500, 100, 200, 40]],
    "prob.normal_z": [[5, 3, 2], [0, 0, 1], [1, 0, 3], [-1e300, 1e300, 4]],
    "prob.normal_interval": [[0, 0, 0, 1], [-40, 40, 0, 1], [5, 5, 2, 3], [-50, 50, 10, 2]],
    "prob.normal_mean": [[3, 2], [-1e300, 1], [0, 1e-300]],
    "prob.normal_variance": [[0, 2], [5, 1e-200], [0, 3], [1, 0.1]],
    "prob.exponential_mean": [[2], [1e-300], [3]],
    "prob.exponential_variance": [[2], [3], [1e-150]],
    "prob.uniform_mean": [[0, 1], [-3, 5], [0.1, 0.2]],
    "prob.uniform_variance": [[0, 1], [0, 6], [0.1, 0.2]],
    "prob.expected_value": [[[1, 2, 3], [0.2, 0.5, 0.3]], [[0, 1], [0.5, 0.5]], [[5], [1]],
                            [[-1e300, 1e300], [0.5, 0.5]]],
    "prob.discrete_variance": [[[1, 2, 3], [0.2, 0.5, 0.3]], [[0, 1], [0.5, 0.5]], [[5], [1]],
                               [[1e8, 100000001], [0.5, 0.5]]],
    "prob.t_pdf": [[0, 1], [1, 1], [2, 5], [-3, 10], [100, 3], [1e100, 1], [0.5, 0.1], [0, 1000],
                   [1.5, 30]],
    "prob.t_cdf": [[0, 1], [1, 1], [-1, 1], [2, 5], [-2, 5], [-50, 3], [-1e10, 1], [-1e100, 2],
                   [1.5, 1000], [-40, 30], [3, 0.5], [-0.001, 4]],
    "prob.t_sf": [[0, 1], [2, 5], [50, 3], [1e10, 1], [40, 30], [-2, 5], [1e100, 2], [0.3, 0.2]],
    "prob.t_ppf": [[0.975, 1], [0.975, 10], [0.025, 10], [0.5, 5], [1e-10, 3], [0.999999, 2],
                   [0.1, 1000], [0.3, 0.5], [1e-50, 5]],
    "prob.chi2_pdf": [[1, 1], [2, 2], [0, 2], [0, 3], [10, 5], [1000, 1000], [1e-300, 1], [50, 3]],
    "prob.chi2_cdf": [[1, 1], [3.84, 1], [10, 5], [0, 3], [1e-10, 2], [1000, 1000], [2000, 1000],
                      [0.01, 10], [1e-300, 0.5]],
    "prob.chi2_sf": [[3.84, 1], [100, 5], [1000, 10], [1500, 1000], [0.5, 3], [0, 4], [1e-10, 2]],
    "prob.chi2_ppf": [[0.95, 1], [0.05, 10], [0.5, 2], [1e-10, 5], [0.999999, 3], [0.3, 1000],
                      [0, 3], [0.9999999999999, 50]],
    "prob.f_pdf": [[1, 1, 1], [0.5, 5, 10], [2, 3, 20], [0, 2, 5], [0, 4, 5], [100, 10, 10],
                   [1e-5, 1, 3]],
    "prob.f_cdf": [[1, 1, 1], [2, 5, 10], [0.1, 3, 7], [100, 10, 10], [3, 100, 100], [1e-8, 4, 4]],
    "prob.f_sf": [[2, 5, 10], [100, 10, 10], [1e6, 5, 5], [0.5, 3, 7], [0, 3, 3], [1e-3, 2, 2]],
    "prob.f_ppf": [[0.95, 5, 10], [0.05, 5, 10], [0.5, 1, 1], [0.99, 2, 30], [1e-6, 10, 10],
                   [0.999999999, 3, 3]],
    "prob.gamma_pdf": [[1, 1, 1], [2, 3, 2], [0, 1, 2], [0, 2, 1], [0.5, 0.5, 1], [100, 100, 1],
                       [1e-5, 0.1, 1], [1e3, 2, 1]],
    "prob.gamma_cdf": [[1, 1, 1], [2, 3, 2], [100, 100, 1], [1e-5, 0.1, 1], [50, 2, 1], [0, 2, 1],
                       [5000, 5000, 1]],
    "prob.beta_pdf": [[0.5, 2, 2], [0.3, 2, 5], [0, 1, 3], [1, 3, 1], [0, 2, 2], [0.5, 0.5, 0.5],
                      [0.01, 100, 100], [0.999, 0.5, 2]],
    "prob.beta_cdf": [[0.5, 2, 2], [0.3, 2, 5], [0.9, 0.5, 0.5], [0, 2, 3], [1, 2, 3], [0.2, 100, 100],
                      [1e-10, 0.5, 0.5], [0.5, 2000, 2000]],
    "prob.lognormal_pdf": [[1, 0, 1], [2, 0, 1], [0.5, 1, 0.5], [0, 0, 1], [1e-10, 0, 1], [1e5, 2, 3]],
    "prob.lognormal_cdf": [[1, 0, 1], [2, 0, 1], [1e-10, 0, 1], [0, 0, 1], [1e100, 0, 1], [30, 1, 0.5]],
    "prob.weibull_pdf": [[1, 1, 1], [1, 2, 1], [0, 1, 2], [0, 2, 1], [0.5, 1.5, 2], [10, 0.5, 1]],
    "prob.weibull_cdf": [[1, 1, 1], [1e-10, 1, 1], [2, 2, 1], [0, 2, 3], [100, 1, 1], [0.5, 3, 2]],
    # normal_cdf: only points where the A-S approximation is exact to rounding;
    # every other point is in KNOWN_DEFECTS (documented 1.5e-7 bound: property).
    "prob.normal_cdf": [[10, 0, 1], [40, 0, 1], [1e300, 0, 1], [9, 5, 0.5]],
    "prob.softmax": [[[1, 2, 3]], [[0]], [[1000, 1000]], [[-1000, 0]], [[1e308, -1e308]], [[0.5, -0.25, 2]]],
    "prob.normalize_weights": [[[1, 1, 2]], [[0, 5]], [[1e-300, 3e-300]], [[3]], [[0.1, 0.2, 0.3]]],
}


# Relative tolerance per function: about twice the worst relative error
# measured over the table (v2.2 binary); measured worst in the comment. Deep
# tails beyond it are covered by the one-ulp backward-error term (see top).
REL = {
    "prob.combination": 3e-15,          # 1.5e-15 at C(1029, 514) = 1.43e308 (k-step running product)
    "prob.permutation": 1.5e-15,        # 6.9e-16
    "prob.binomial_pmf": 1.7e-14,       # 8.3e-15 at (1000, 0, 1e-10): (1-p) rounded, then ^1000
    "prob.binomial_cdf": 1.2e-14,       # 5.9e-15 at (100, 30, 0.3)
    "prob.poisson_pmf": 1.5e-15,        # 7.0e-16
    "prob.poisson_cdf": 8e-16,          # 3.2e-16
    "prob.normal_pdf": 5e-16,           # 2.6e-16 (x = 37: within the backward-error term)
    "prob.normal_cdf": 0.0,             # table points exact; see KNOWN_DEFECTS (up to 100% in the lower tail)
    "prob.normal_sf": 1e-15,            # 9.8e-14 at x = 37, 5.4e-14 at 26.5, 8.9e-15 at 10: all below
                                        # the backward-error term (condition number z^2); 2.4e-15 at x = 5
    "prob.normal_ppf": 1e-15,           # 1.1e-16 below p = 0.5; 4.6e-10 at p = 1 - 1e-10 and 1.8e-11 at
                                        # 0.5000001 are below the backward-error term ulp(p)/pdf
    "prob.exponential_pdf": 2e-16,      # exact on the table
    "prob.exponential_cdf": 2e-16,      # exact on the table (small x: KNOWN_DEFECTS)
    "prob.uniform_pdf": 0.0,            # exact
    "prob.uniform_cdf": 0.0,            # exact
    "prob.sigmoid": 4e-16,              # 2.0e-16
    "prob.inv_logit": 4e-16,            # 1.3e-16
    "prob.softmax": 4e-16,              # elementwise, relative to the largest entry
    "prob.normalize_weights": 2e-16,    # elementwise; exact on the table
    "prob.logsumexp": 3e-16,            # 1.3e-16
    "prob.binary_entropy": 4e-16,       # 1 ulp (p <= 1e-10: KNOWN_DEFECTS)
    "prob.odds": 2e-16,                 # exact
    "prob.from_odds": 2e-16,            # exact
    "prob.logit": 3e-16,                # 1 ulp; 1.6e-10 at 0.5000001 is below the backward-error term
    "prob.binary_cross_entropy": 4e-16, # 1.7e-16
    "prob.kl_bernoulli": 1e-15,         # 4.8e-16
    "prob.js_bernoulli": 1e-15,         # 4.7e-16
    "prob.bayes_positive": 3e-16,       # exact
    "prob.bayes_negative": 3e-16,       # 1.3e-16
    "prob.complement": 0.0,
    "prob.union_independent": 2e-16,
    "prob.intersection_independent": 0.0,
    "prob.conditional": 0.0,
    "prob.total_probability": 3e-16,    # 1.4e-16
    "prob.odds_ratio": 2e-16,
    "prob.bernoulli_pmf": 0.0,
    "prob.bernoulli_mean": 0.0,
    "prob.bernoulli_variance": 2e-16,
    "prob.binomial_mean": 2e-16,
    "prob.binomial_variance": 4e-16,    # 2.1e-16
    "prob.poisson_mean": 0.0,
    "prob.poisson_variance": 0.0,
    "prob.geometric_pmf": 2e-15,        # 8.8e-16
    "prob.geometric_cdf": 1e-15,        # 5.3e-16
    "prob.geometric_mean": 2e-16,
    "prob.geometric_variance": 2e-16,
    "prob.negative_binomial_pmf": 6e-15,  # 2.9e-15 at (100, 10, 0.1)
    "prob.hypergeometric_pmf": 4e-15,   # 1.7e-15
    "prob.normal_z": 2e-16,
    "prob.normal_interval": 0.0,        # table points exact; see KNOWN_DEFECTS
    "prob.normal_mean": 0.0,
    "prob.normal_variance": 2e-16,
    "prob.exponential_mean": 2e-16,
    "prob.exponential_variance": 3e-16,
    "prob.uniform_mean": 0.0,
    "prob.uniform_variance": 3e-16,
    "prob.expected_value": 4e-16,       # 2.1e-16
    "prob.discrete_variance": 2e-16,
    "prob.t_pdf": 8e-13,                # 3.8e-13 at df = 1000 (lgamma difference); df >= 1e6: KNOWN_DEFECTS
    "prob.t_cdf": 4e-13,                # 1.75e-13 at (1.5, 1000): beta_inc front factor via lgamma
    "prob.t_sf": 5e-14,                 # 2.2e-14 at (1e100, 2)
    "prob.t_ppf": 1.5e-12,              # 6.7e-13 at (0.1, 1000); 2.3e-14 at (1e-60, 1)
    "prob.chi2_pdf": 3e-13,             # 1.4e-13 at (1000, 1000)
    "prob.chi2_cdf": 1.2e-13,           # 5.4e-14 at (1000, 1000)
    "prob.chi2_sf": 2.5e-13,            # 1.1e-13 at (1500, 1000)
    "prob.chi2_ppf": 1e-14,             # 4.1e-15
    "prob.f_pdf": 8e-15,                # 3.9e-15
    "prob.f_cdf": 1.5e-15,              # 6.6e-16
    "prob.f_sf": 4e-15,                 # 1.6e-15
    "prob.f_ppf": 3e-15,                # 1.3e-15
    "prob.gamma_pdf": 3e-14,            # 1.4e-14 at (100, 100, 1)
    "prob.gamma_cdf": 7e-14,            # 3.4e-14 at (100, 100, 1)
    "prob.beta_pdf": 3e-13,             # 1.5e-13 at (0.01, 100, 100)
    "prob.beta_cdf": 4e-13,             # 1.9e-13 at (0.2, 100, 100)
    "prob.lognormal_pdf": 4e-14,        # 2.0e-14 at x = 1e-10 (z = -23)
    "prob.lognormal_cdf": 1e-13,        # 5.1e-14 at x = 1e-10 (1.3e-117)
    "prob.weibull_pdf": 5e-16,          # 2.6e-16
    "prob.weibull_cdf": 3e-16,          # 1.1e-16
}
assert set(REL) == set(TABLE) == set(REF), set(REF) ^ set(TABLE)


def _float_list(v):
    return [float(x) for x in v]


def _backward_slack(op, args):
    """|f'(x)| * ulp(x) for the first argument x (one-ulp backward error)."""
    if op not in CONTINUOUS:
        return 0.0
    f, x, rest = REF[op], args[0], args[1:]
    if op.endswith("_ppf"):  # dQ/dp = 1 / pdf(Q)
        q = f(*args)
        if x in (0, 1) or not mp.isfinite(q):
            return 0.0
        return float(1 / REF[op[:-4] + "_pdf"](q, *rest)) * math.ulp(x)
    h = abs(M(x)) * M(10) ** -20 if x != 0 else M(10) ** -30
    try:
        d = (f(M(x) + h, *rest) - f(M(x) - h, *rest)) / (2 * h)
    except Exception:  # one-sided at a support boundary
        d = (f(M(x) + h, *rest) - f(M(x), *rest)) / h
    return float(abs(d)) * math.ulp(x)


def _case(op, args):
    ref = REF[op](*args)
    if isinstance(ref, list):
        want = _float_list(ref)
        tol = REL[op] * max(abs(w) for w in want) + max(math.ulp(w) for w in want)
        return (op, args, want, tol)
    want = float(ref)
    tol = REL[op] * abs(want) + math.ulp(want) + _backward_slack(op, args)
    return (op, args, want, tol)


CASES = [_case(op, list(raw)) for op, rows in TABLE.items() for raw in rows]

# Exact by-design values outside the reference functions' domain.
CASES += [
    ("prob.chi2_ppf", [0, 3], 0.0, 0.0),           # p = 0 -> left end of the support
    ("prob.f_ppf", [0, 3, 4], 0.0, 0.0),
    ("prob.normal_variance", [5, 1e-200], 0.0, 0.0),  # 1e-400 underflows to 0
    ("prob.poisson_pmf", [1000, 0], 0.0, 0.0),      # e^-1000 = 5e-435 underflows to 0
    ("prob.logsumexp", [[1e308, 1e308]], 1e308, math.ulp(1e308)),  # 1e308 + ln 2 rounds to 1e308
]

# --------------------------------------------------------------------------
# error contract
# --------------------------------------------------------------------------

ERRORS = [
    # arity and types
    ("prob.combination", [5], "ARG"), ("prob.combination", [5.5, 2], "TYPE"),
    ("prob.combination", [-1, 0], "TYPE"), ("prob.normal_pdf", [0, 0], "ARG"),
    ("prob.sigmoid", [], "ARG"), ("prob.sigmoid", ["x"], "TYPE"), ("prob.inv_logit", ["a"], "TYPE"),
    ("prob.softmax", [5], "TYPE"), ("prob.binomial_pmf", [10, 3, "a"], "TYPE"),
    ("prob.poisson_pmf", [3, 2.5], "TYPE"), ("prob.bernoulli_pmf", [0.5, 0.5], "TYPE"),
    ("prob.binomial_mean", [-3, 0.5], "TYPE"), ("prob.binomial_variance", [3.5, 0.5], "TYPE"),
    ("prob.hypergeometric_pmf", [10, 3, 4], "ARG"), ("prob.hypergeometric_pmf", [10.5, 3, 4, 1], "TYPE"),
    ("prob.t_sf", [1], "ARG"), ("prob.normalize_weights", [3], "TYPE"),
    # counts
    ("prob.combination", [5, 6], "DOMAIN"), ("prob.permutation", [3, 4], "DOMAIN"),
    ("prob.combination", [1030, 515], "NONFINITE"),  # 2.9e308 > max double
    ("prob.permutation", [171, 171], "NONFINITE"),   # 171! overflows
    ("prob.binomial_pmf", [10, 11, 0.5], "DOMAIN"),
    ("prob.poisson_pmf", [-1, 2], "DOMAIN"), ("prob.poisson_cdf", [-0.5, 1], "DOMAIN"),
    # probabilities outside [0, 1] (or the open interval where required)
    ("prob.binomial_pmf", [10, 3, 1.5], "DOMAIN"), ("prob.binomial_pmf", [10, 3, -0.1], "DOMAIN"),
    ("prob.binomial_cdf", [10, 3, 1.01], "DOMAIN"),
    ("prob.complement", [1.5], "DOMAIN"), ("prob.complement", [-0.5], "DOMAIN"),
    ("prob.union_independent", [1.1, 0.5], "DOMAIN"), ("prob.intersection_independent", [0.5, -0.1], "DOMAIN"),
    ("prob.conditional", [0.3, 0], "DIV0"), ("prob.conditional", [0.6, 0.5], "DOMAIN"),
    ("prob.conditional", [-0.1, 0.5], "DOMAIN"),
    ("prob.total_probability", [[1.2, 0.5], [0.5, 0.5]], "DOMAIN"),
    ("prob.total_probability", [[0.5, 0.5], [0.5, 0.6]], "DOMAIN"),
    ("prob.total_probability", [[0.5], [0.5, 0.5]], "SHAPE"), ("prob.total_probability", [[], []], "SHAPE"),
    ("prob.bayes_positive", [0.5, 0, 1], "DOMAIN"),   # P(positive) = 0
    ("prob.bayes_positive", [1.1, 0.9, 0.9], "DOMAIN"), ("prob.bayes_negative", [0.5, 1, 0], "DOMAIN"),
    ("prob.odds", [1], "DOMAIN"), ("prob.odds", [-0.1], "DOMAIN"), ("prob.from_odds", [-1], "DOMAIN"),
    ("prob.odds_ratio", [0, 0.5], "DOMAIN"), ("prob.odds_ratio", [0.5, 1], "DOMAIN"),
    ("prob.logit", [0], "DOMAIN"), ("prob.logit", [1], "DOMAIN"),
    ("prob.binary_entropy", [1.1], "DOMAIN"), ("prob.binary_entropy", [-0.1], "DOMAIN"),
    ("prob.binary_cross_entropy", [1.5, 0.5], "DOMAIN"), ("prob.binary_cross_entropy", [1, 0], "DOMAIN"),
    ("prob.binary_cross_entropy", [1, 1], "DOMAIN"),
    ("prob.kl_bernoulli", [0.5, 0], "DOMAIN"), ("prob.kl_bernoulli", [0.5, 1], "DOMAIN"),
    ("prob.kl_bernoulli", [1.2, 0.5], "DOMAIN"),
    ("prob.js_bernoulli", [-0.1, 0.5], "DOMAIN"), ("prob.js_bernoulli", [0.5, 1.1], "DOMAIN"),
    ("prob.bernoulli_pmf", [2, 0.5], "DOMAIN"), ("prob.bernoulli_pmf", [1, 1.5], "DOMAIN"),
    ("prob.bernoulli_mean", [1.1], "DOMAIN"), ("prob.bernoulli_variance", [-0.1], "DOMAIN"),
    ("prob.binomial_mean", [3, 2], "DOMAIN"),
    ("prob.geometric_pmf", [0, 0.5], "DOMAIN"), ("prob.geometric_pmf", [1, 1], "DOMAIN"),
    ("prob.geometric_pmf", [1, 0], "DOMAIN"), ("prob.geometric_cdf", [0, 0.5], "DOMAIN"),
    ("prob.geometric_mean", [0], "DOMAIN"), ("prob.geometric_mean", [1], "DOMAIN"),
    ("prob.geometric_variance", [1], "DOMAIN"),
    ("prob.negative_binomial_pmf", [2, 3, 0.5], "DOMAIN"), ("prob.negative_binomial_pmf", [5, 0, 0.5], "DOMAIN"),
    ("prob.negative_binomial_pmf", [5, 3, 1], "DOMAIN"),
    # moments and parameters
    ("prob.poisson_mean", [0], "DOMAIN"), ("prob.poisson_variance", [-1], "DOMAIN"),
    ("prob.normal_mean", [0, 0], "DOMAIN"), ("prob.normal_variance", [0, -1], "DOMAIN"),
    ("prob.normal_variance", [0, 1e200], "NONFINITE"),
    ("prob.exponential_mean", [0], "DOMAIN"), ("prob.exponential_variance", [1e-200], "NONFINITE"),
    ("prob.uniform_mean", [1, 1], "DOMAIN"), ("prob.uniform_variance", [2, 1], "DOMAIN"),
    ("prob.uniform_variance", [-1e200, 1e200], "NONFINITE"),
    ("prob.normal_z", [1, 0, 0], "DOMAIN"), ("prob.normal_z", [-1e300, 1e300, 1e-10], "NONFINITE"),
    ("prob.normal_interval", [2, 1, 0, 1], "DOMAIN"), ("prob.normal_interval", [0, 1, 0, 0], "DOMAIN"),
    ("prob.expected_value", [[1, 2], [0.5, 0.6]], "DOMAIN"), ("prob.expected_value", [[1, 2], [-0.5, 1.5]], "DOMAIN"),
    ("prob.expected_value", [[1], [0.5, 0.5]], "SHAPE"), ("prob.expected_value", [[], []], "SHAPE"),
    ("prob.discrete_variance", [[1, 2], [0.3, 0.3]], "DOMAIN"), ("prob.discrete_variance", [[1, 2, 3], [1]], "SHAPE"),
    ("prob.normalize_weights", [[]], "EMPTY"), ("prob.normalize_weights", [[0, 0]], "DIV0"),
    ("prob.normalize_weights", [[-1, 2]], "DOMAIN"),
    ("prob.softmax", [[]], "EMPTY"), ("prob.logsumexp", [[]], "EMPTY"),
    # continuous distributions
    ("prob.normal_pdf", [0, 0, 0], "DOMAIN"), ("prob.normal_pdf", [0, 0, -1], "DOMAIN"),
    ("prob.normal_cdf", [0, 0, 0], "DOMAIN"), ("prob.normal_sf", [0, 0, 0], "DOMAIN"),
    ("prob.normal_ppf", [1.5, 0, 1], "DOMAIN"), ("prob.normal_ppf", [-0.1, 0, 1], "DOMAIN"),
    ("prob.normal_ppf", [0, 0, 1], "NONFINITE"), ("prob.normal_ppf", [1, 0, 1], "NONFINITE"),
    ("prob.normal_ppf", [0.5, 0, 0], "DOMAIN"),
    ("prob.exponential_pdf", [1, 0], "DOMAIN"), ("prob.exponential_cdf", [1, -1], "DOMAIN"),
    ("prob.uniform_pdf", [0, 1, 1], "DOMAIN"), ("prob.uniform_cdf", [0, 2, 1], "DOMAIN"),
    ("prob.t_pdf", [0, 0], "DOMAIN"), ("prob.t_pdf", [0, -1], "DOMAIN"), ("prob.t_cdf", [0, 0], "DOMAIN"),
    ("prob.t_ppf", [1.5, 3], "DOMAIN"), ("prob.t_ppf", [0, 3], "NONFINITE"), ("prob.t_ppf", [1, 3], "NONFINITE"),
    ("prob.t_ppf", [0.5, 0], "DOMAIN"),
    ("prob.chi2_pdf", [-1, 2], "DOMAIN"), ("prob.chi2_pdf", [0, 1], "NONFINITE"), ("prob.chi2_pdf", [1, 0], "DOMAIN"),
    ("prob.chi2_cdf", [1, -2], "DOMAIN"), ("prob.chi2_sf", [1, 0], "DOMAIN"),
    ("prob.chi2_ppf", [1, 3], "NONFINITE"), ("prob.chi2_ppf", [-0.1, 3], "DOMAIN"),
    ("prob.f_pdf", [-1, 2, 3], "DOMAIN"), ("prob.f_pdf", [0, 1, 5], "NONFINITE"), ("prob.f_cdf", [1, 0, 3], "DOMAIN"),
    ("prob.f_sf", [1, 3, -1], "DOMAIN"), ("prob.f_ppf", [1, 3, 3], "NONFINITE"), ("prob.f_ppf", [2, 3, 3], "DOMAIN"),
    ("prob.gamma_pdf", [-1, 2, 1], "DOMAIN"), ("prob.gamma_pdf", [0, 0.5, 1], "NONFINITE"),
    ("prob.gamma_pdf", [1, 0, 1], "DOMAIN"), ("prob.gamma_cdf", [-1, 2, 1], "DOMAIN"),
    ("prob.gamma_cdf", [1, 2, 0], "DOMAIN"),
    ("prob.beta_pdf", [1.5, 2, 2], "DOMAIN"), ("prob.beta_pdf", [0, 0.5, 2], "NONFINITE"),
    ("prob.beta_pdf", [0.5, 0, 2], "DOMAIN"), ("prob.beta_cdf", [-0.1, 2, 2], "DOMAIN"),
    ("prob.lognormal_pdf", [-1, 0, 1], "DOMAIN"), ("prob.lognormal_pdf", [1, 0, 0], "DOMAIN"),
    ("prob.lognormal_cdf", [-1, 0, 1], "DOMAIN"),
    ("prob.weibull_pdf", [-1, 2, 1], "DOMAIN"), ("prob.weibull_pdf", [0, 0.5, 1], "NONFINITE"),
    ("prob.weibull_cdf", [-1, 2, 1], "DOMAIN"), ("prob.weibull_cdf", [1, 2, 0], "DOMAIN"),
]

# --------------------------------------------------------------------------
# properties (fixed seeds; references from scipy.stats where 1e-12 suffices)
# --------------------------------------------------------------------------


def _ok(run, op, args):
    kind, val = run(op, args)
    return val if kind == "ok" else None


def _rel(got, want):
    return abs(got - want) / abs(want) if want else abs(got)


def prop_normal_cdf_documented_bound(run):
    """normal_cdf / normal_interval keep the documented A-S 7.1.26 bound
    |error| <= 1.5e-7 (absolute; KNOWN_ISSUES.md), and normal_sf is the
    accurate complement. Parity failures are listed in KNOWN_DEFECTS."""
    rng, out = random.Random(2301), []
    for _ in range(30):
        x = rng.uniform(-8, 8)
        want = float(_ncdf(M(x)))
        c, sf = _ok(run, "prob.normal_cdf", [x, 0, 1]), _ok(run, "prob.normal_sf", [-x, 0, 1])
        if c is None or abs(c - want) > 1.5e-7:
            out.append(f"normal_cdf({x}) = {c!r}, truth {want!r}")
        if sf is None or _rel(sf, want) > 1e-15 + x * x * 2.3e-16:  # condition number z^2
            out.append(f"normal_sf({-x}) = {sf!r}, truth Phi({x}) = {want!r}")
        a, b = sorted((rng.uniform(-5, 5), rng.uniform(-5, 5)))
        iv, wiv = _ok(run, "prob.normal_interval", [a, b, 0, 1]), float(_ncdf(M(b)) - _ncdf(M(a)))
        if iv is None or abs(iv - wiv) > 3e-7:
            out.append(f"normal_interval({a},{b}) = {iv!r}, truth {wiv!r}")
    return out


def prop_cdf_sf_complement(run):
    """cdf + sf = 1 and the sf keeps its relative accuracy in the far tail."""
    rng, out = random.Random(2302), []
    for _ in range(20):
        df = 10 ** rng.uniform(-0.5, 2.5)
        x = rng.uniform(-30, 30)
        c, s = _ok(run, "prob.t_cdf", [x, df]), _ok(run, "prob.t_sf", [x, df])
        if None in (c, s) or abs(c + s - 1) > 2e-15:
            out.append(f"t cdf+sf at ({x},{df}) = {None if None in (c, s) else c + s!r}")
        if s is not None and _rel(s, st.t.sf(x, df)) > 1e-11:
            out.append(f"t_sf({x},{df}) = {s!r}, scipy {st.t.sf(x, df)!r}")
        k, y = 10 ** rng.uniform(-0.5, 2.5), 10 ** rng.uniform(-2, 2.7)
        c, s = _ok(run, "prob.chi2_cdf", [y, k]), _ok(run, "prob.chi2_sf", [y, k])
        if None in (c, s) or abs(c + s - 1) > 2e-15:
            out.append(f"chi2 cdf+sf at ({y},{k}) = {None if None in (c, s) else c + s!r}")
        if s is not None and _rel(s, st.chi2.sf(y, k)) > 1e-11:
            out.append(f"chi2_sf({y},{k}) = {s!r}, scipy {st.chi2.sf(y, k)!r}")
        d1, d2, z = 10 ** rng.uniform(-0.5, 2), 10 ** rng.uniform(-0.5, 2), 10 ** rng.uniform(-2, 3)
        c, s = _ok(run, "prob.f_cdf", [z, d1, d2]), _ok(run, "prob.f_sf", [z, d1, d2])
        if None in (c, s) or abs(c + s - 1) > 2e-14:  # beta_inc on mirrored sides
            out.append(f"F cdf+sf at ({z},{d1},{d2}) = {None if None in (c, s) else c + s!r}")
        if s is not None and _rel(s, st.f.sf(z, d1, d2)) > 1e-11:
            out.append(f"f_sf({z},{d1},{d2}) = {s!r}, scipy {st.f.sf(z, d1, d2)!r}")
        u = rng.uniform(0, 38)
        a, b = _ok(run, "prob.normal_sf", [u, 0, 1]), _ok(run, "prob.normal_sf", [-u, 0, 1])
        if None in (a, b) or abs(a + b - 1) > 2.3e-16 or _rel(a, float(_nsf(M(u)))) > 1e-15 + u * u * 2.3e-16:
            out.append(f"normal_sf(+-{u}) = {a!r}, {b!r}")
    return out


def prop_ppf_roundtrip(run):
    """cdf(ppf(p)) = p (lower half) and sf(ppf(p)) = 1 - p (upper half)."""
    rng, out = random.Random(2303), []
    for _ in range(15):
        p = 10 ** -rng.uniform(0.31, 12) if rng.random() < 0.5 else 1 - 10 ** -rng.uniform(0.31, 12)
        q = 1 - p
        df, k, d1, d2 = 10 ** rng.uniform(-0.3, 2), 10 ** rng.uniform(-0.3, 2), rng.uniform(1, 40), rng.uniform(1, 40)
        for ppf, cdf, sf, par in (("prob.t_ppf", "prob.t_cdf", "prob.t_sf", [df]),
                                  ("prob.chi2_ppf", "prob.chi2_cdf", "prob.chi2_sf", [k]),
                                  ("prob.f_ppf", "prob.f_cdf", "prob.f_sf", [d1, d2]),
                                  ("prob.normal_ppf", None, "prob.normal_sf", [0, 1])):
            x = _ok(run, ppf, [p] + par)
            if x is None:
                out.append(f"{ppf}({p}, {par}) failed")
                continue
            if p <= 0.5:
                # normal: Phi(x) = sf(-x), since normal_cdf is the inaccurate A-S version
                back = _ok(run, cdf, [x] + par) if cdf else _ok(run, sf, [-x] + par)
                good = _rel(back, p) < 1e-9
            else:
                back = _ok(run, sf, [x] + par)
                good = _rel(back, q) < 1e-9 + 2e-16 / q
            if not good:
                out.append(f"{ppf}({p}, {par}) = {x!r}, back {back!r}")
    return out


def prop_pmf_sums_and_moments(run):
    """pmfs sum to 1; mean / variance ops equal the moments of the pmf."""
    rng, out = random.Random(2304), []
    for _ in range(4):
        n, p = rng.randrange(1, 40), rng.random()
        pm = [_ok(run, "prob.binomial_pmf", [n, k, p]) for k in range(n + 1)]
        tot = math.fsum(pm)
        mean = math.fsum(k * v for k, v in enumerate(pm))
        var = math.fsum((k - mean) ** 2 * v for k, v in enumerate(pm))
        if abs(tot - 1) > 1e-14 or _rel(_ok(run, "prob.binomial_mean", [n, p]), mean) > 1e-13 \
                or _rel(_ok(run, "prob.binomial_variance", [n, p]), var) > 1e-12:
            out.append(f"binomial n={n} p={p}: sum {tot!r} mean {mean!r} var {var!r}")
        cdf = _ok(run, "prob.binomial_cdf", [n, n // 2, p])
        if _rel(cdf, math.fsum(pm[: n // 2 + 1])) > 1e-14:
            out.append(f"binomial_cdf({n},{n // 2},{p}) = {cdf!r} vs sum of pmf")
        lam = rng.uniform(0.1, 30)
        pp = [_ok(run, "prob.poisson_pmf", [lam, k]) for k in range(171)]
        if abs(math.fsum(pp) - 1) > 1e-14 or abs(_ok(run, "prob.poisson_cdf", [lam, 170]) - 1) > 1e-14:
            out.append(f"poisson lambda={lam}: sum {math.fsum(pp)!r}")
        pm2 = math.fsum(k * v for k, v in enumerate(pp))
        if _rel(_ok(run, "prob.poisson_mean", [lam]), pm2) > 1e-13:
            out.append(f"poisson mean {lam} vs {pm2!r}")
        N, K, d = rng.randrange(5, 60), 0, 0
        K, d = rng.randrange(0, N + 1), rng.randrange(0, N + 1)
        hs = [_ok(run, "prob.hypergeometric_pmf", [N, K, d, k]) for k in range(d + 1)]
        hm = math.fsum(k * v for k, v in enumerate(hs))
        if abs(math.fsum(hs) - 1) > 1e-13 or abs(hm - d * K / N) > 1e-12 * max(1, hm):
            out.append(f"hypergeometric ({N},{K},{d}): sum {math.fsum(hs)!r} mean {hm!r}")
        g = rng.uniform(0.05, 0.95)
        gs = [_ok(run, "prob.geometric_pmf", [k, g]) for k in range(1, 30)]
        gc = _ok(run, "prob.geometric_cdf", [29, g])
        if abs(math.fsum(gs) - gc) > 1e-15:
            out.append(f"geometric p={g}: sum pmf {math.fsum(gs)!r} vs cdf {gc!r}")
    for _ in range(10):  # expected value / variance against exact fractions
        xs = [rng.uniform(-10, 10) for _ in range(5)]
        ws = [rng.random() for _ in range(5)]
        ps = _ok(run, "prob.normalize_weights", [ws])
        ev, dv = _ok(run, "prob.expected_value", [xs, ps]), _ok(run, "prob.discrete_variance", [xs, ps])
        if abs(math.fsum(ps) - 1) > 4e-16 or abs(ev - float(_expected(xs, ps))) > 1e-14 \
                or _rel(dv, float(_dvar(xs, ps))) > 1e-14:
            out.append(f"expected/variance of {xs}, {ps}: {ev!r}, {dv!r}")
    return out


def prop_probability_rules(run):
    """Laws among the simple rules, against exact fractions."""
    rng, out = random.Random(2305), []
    for _ in range(25):
        a, b = rng.random(), rng.random()
        u = _ok(run, "prob.union_independent", [a, b])
        i = _ok(run, "prob.intersection_independent", [_ok(run, "prob.complement", [a]),
                                                         _ok(run, "prob.complement", [b])])
        if abs(u - (1 - i)) > 4e-16 or abs(u - float(F(a) + F(b) - F(a) * F(b))) > 2.3e-16:
            out.append(f"union({a},{b}) = {u!r}, 1 - P(not A and not B) = {1 - i!r}")
        prior, sens, spec = rng.random(), rng.random(), rng.random()
        bp = _ok(run, "prob.bayes_positive", [prior, sens, spec])
        tp = _ok(run, "prob.total_probability", [[sens, 1 - spec], [prior, 1 - prior]])
        cond = _ok(run, "prob.conditional", [sens * prior, tp])
        if _rel(bp, float(_bayes(prior, sens, spec, True))) > 4e-16 or _rel(cond, bp) > 2e-15:
            out.append(f"bayes({prior},{sens},{spec}) = {bp!r}, conditional {cond!r}")
        x = rng.uniform(-30, 30)
        s, sm = _ok(run, "prob.sigmoid", [x]), _ok(run, "prob.sigmoid", [-x])
        if abs(s + sm - 1) > 2.3e-16 or _ok(run, "prob.inv_logit", [x]) != s:
            out.append(f"sigmoid({x}) = {s!r}, sigmoid(-x) = {sm!r}")
        p = rng.uniform(0.01, 0.99)
        lo = _ok(run, "prob.logit", [p])
        if abs(_ok(run, "prob.inv_logit", [lo]) - p) > 4e-16:
            out.append(f"inv_logit(logit({p})) != p")
        if _rel(_ok(run, "prob.from_odds", [_ok(run, "prob.odds", [p])]), p) > 4e-16 \
                or _rel(_ok(run, "prob.odds_ratio", [p, a or 0.5]), float((F(p) / (1 - F(p))) / (F(a or 0.5) / (1 - F(a or 0.5))))) > 6e-16:
            out.append(f"odds / from_odds / odds_ratio at {p}")
        if abs(p - (a or 0.5)) < 0.05:  # near p = q the engine cancels digits: KNOWN_DEFECTS
            continue
        kl = _ok(run, "prob.kl_bernoulli", [p, a or 0.5])
        js = _ok(run, "prob.js_bernoulli", [p, a or 0.5])
        if _rel(kl, float(_kl(p, a or 0.5))) > 1e-12 or js < 0 or js > math.log(2) \
                or _rel(js, float(_js(p, a or 0.5))) > 1e-12 \
                or _rel(_ok(run, "prob.js_bernoulli", [a or 0.5, p]), js) > 1e-15:
            out.append(f"kl/js at ({p},{a}) = {kl!r}, {js!r}")
    return out


def prop_t_symmetry(run):
    """t_cdf(-x) = t_sf(x) exactly; t_ppf(1 - p) = -t_ppf(p) for dyadic p."""
    rng, out = random.Random(2306), []
    for _ in range(15):
        x, df = rng.uniform(-20, 20), 10 ** rng.uniform(-0.5, 2)
        if _ok(run, "prob.t_cdf", [-x, df]) != _ok(run, "prob.t_sf", [x, df]):
            out.append(f"t_cdf(-{x},{df}) != t_sf({x},{df})")
        p = rng.randrange(1, 512) / 1024  # 1 - p exact
        if _ok(run, "prob.t_ppf", [1 - p, df]) != -_ok(run, "prob.t_ppf", [p, df]):
            out.append(f"t_ppf(1-{p},{df}) != -t_ppf({p},{df})")
    return out


PROPERTIES = [
    prop_normal_cdf_documented_bound,
    prop_cdf_sf_complement,
    prop_ppf_roundtrip,
    prop_pmf_sums_and_moments,
    prop_probability_rules,
    prop_t_symmetry,
]

# --------------------------------------------------------------------------
# confirmed engine defects (kept out of CASES): (op, args, engine, correct, cause)
# --------------------------------------------------------------------------


def _r(op, *args):
    return float(REF[op](*args))


_AS = ("src/probability.rs normal_cdf (and advanced_probability.rs normal_cdf, used by "
       "normal_interval) use the Abramowitz-Stegun 7.1.26 erf, |error| <= 1.5e-7 absolute, computed as "
       "0.5 (1 + sign (1 - poly(t) e^(-x^2))): in the lower tail 1 - (1 - P) cancels, so the relative "
       "error grows (2.8e-6 at -1.96, 5e-5 at -3, 1.6e-3 at -5, 1.8e-2 at -8) and the result is 0 "
       "below z ~ -8.5. normal_sf / lognormal_cdf use libm erfc and are exact; the fix is "
       "0.5 erfc(-z / sqrt 2)")
_LGAMMA_T = ("t_pdf / t_cdf / t_ppf with large df: t_pdf takes lgamma((df+1)/2) - lgamma(df/2) and t_cdf "
             "calls beta_inc(df/2, 1/2, .) whose front factor is lgamma(a+b) - lgamma(a) - lgamma(b) "
             "(the v2.2 Stirling form only applies when BOTH a, b >= 1000; b = 1/2 here). Each lgamma is "
             "~df/2 ln(df/2), so the difference loses ~log10(df) digits: 3.9e-10 at df = 1e6, 5.6e-7 at "
             "1e10, garbage at 1e15 (df + 1 == df at 1e16+)")
_OVERFLOW = ("the pmf is formed as a product of separately computed factors (comb(n, k) as a float "
             "running product, lambda^k, k!), so an intermediate overflows to inf although the pmf is "
             "representable; the fix is to sum logarithms (lgamma / log1p)")

# Found by this file, fixed in v2.3 (src/fixes_stats_v2.rs, src/dist_v2.rs, src/special_functions.rs)
# and now checked by verify/themes/stats_fixes.py. Kept as the record.
FIXED_IN_V2_3 = [
    # --- normal_cdf: A-S approximation (KNOWN_ISSUES.md), measured relative error
    ("prob.normal_cdf", [0, 0, 1], 0.5000000005, 0.5, "rel 1.0e-9 at the centre: " + _AS),
    ("prob.normal_cdf", [1.96, 0, 1], 0.9750021738917761, _r("prob.normal_cdf", 1.96, 0, 1), "rel 7.1e-8: " + _AS),
    ("prob.normal_cdf", [-1.96, 0, 1], 0.024997826108223875, _r("prob.normal_cdf", -1.96, 0, 1),
     "rel 2.8e-6 (normal_sf(1.96) is exact): " + _AS),
    ("prob.normal_cdf", [-3, 0, 1], 0.0013499672813147567, _r("prob.normal_cdf", -3, 0, 1), "rel 5.1e-5: " + _AS),
    ("prob.normal_cdf", [-5, 0, 1], 2.8710501326356663e-07, _r("prob.normal_cdf", -5, 0, 1), "rel 1.6e-3: " + _AS),
    ("prob.normal_cdf", [-8, 0, 1], 6.106226635438361e-16, _r("prob.normal_cdf", -8, 0, 1), "rel 1.8e-2: " + _AS),
    ("prob.normal_cdf", [-10, 0, 1], 0.0, _r("prob.normal_cdf", -10, 0, 1), "returns 0 for 7.6e-24: " + _AS),
    ("prob.normal_cdf", [-38, 0, 1], 0.0, _r("prob.normal_cdf", -38, 0, 1), "returns 0 for 2.9e-316: " + _AS),
    ("prob.normal_cdf", [1e-9, 0, 1], 0.5000000008989445, _r("prob.normal_cdf", 1e-9, 0, 1), "rel 1.0e-9: " + _AS),
    ("prob.normal_interval", [-1.96, 1.96, 0, 1], 0.9500043477835522, _r("prob.normal_interval", -1.96, 1.96, 0, 1),
     "rel 1.5e-7: " + _AS),
    ("prob.normal_interval", [3, 4, 0, 1], 0.0013182812452504633, _r("prob.normal_interval", 3, 4, 0, 1),
     "rel 4.1e-5 (difference of two A-S values near 1): " + _AS),
    ("prob.normal_interval", [10, 20, 0, 1], 0.0, _r("prob.normal_interval", 10, 20, 0, 1),
     "0 for 7.6e-24: both cdf values round to 1; an sf difference would keep it. " + _AS),
    ("prob.normal_interval", [0, 1e-9, 0, 1], 3.989444330443348e-10, _r("prob.normal_interval", 0, 1e-9, 0, 1),
     "rel 5.4e-6: " + _AS),
    # --- Student t
    ("prob.t_cdf", [-1e-8, 4], 0.5, _r("prob.t_cdf", -1e-8, 4),
     "rel 7.5e-9: t_cdf passes z = df / (df + x^2), which rounds to 1 for |x| < sqrt(df eps); "
     "beta_inc(df/2, 1/2, 1) = 1 and the x-dependence is lost. Small |x| needs I_(x^2/(df+x^2))(1/2, df/2)"),
    ("prob.t_sf", [1e-8, 4], 0.5, _r("prob.t_sf", 1e-8, 4), "t_sf(x) = t_cdf(-x): same cause as t_cdf(-1e-8, 4)"),
    ("prob.t_pdf", [0, 1e6], 0.3989421808193203, _r("prob.t_pdf", 0, 1e6), "rel 3.8e-10: " + _LGAMMA_T),
    ("prob.t_pdf", [0, 1e10], 0.39894205845758396, _r("prob.t_pdf", 0, 1e10), "rel 5.6e-7: " + _LGAMMA_T),
    ("prob.t_pdf", [1, 1e15], 4.968586271885514, _r("prob.t_pdf", 1, 1e15), "20x too large (> 1/sqrt(2 pi)): " + _LGAMMA_T),
    ("prob.t_cdf", [1.5, 1e6], 0.9331926410466711, _r("prob.t_cdf", 1.5, 1e6), "rel 1.8e-10: " + _LGAMMA_T),
    ("prob.t_cdf", [-1.5, 1e10], 0.06680743421317559, _r("prob.t_cdf", -1.5, 1e10), "rel 3.5e-6: " + _LGAMMA_T),
    ("prob.t_ppf", [0.1, 1e6], -1.2815524112491556, _r("prob.t_ppf", 0.1, 1e6), "rel 6.9e-10: inverts the inaccurate t_cdf; " + _LGAMMA_T),
    ("prob.t_ppf", [1e-100, 1], "DOMAIN", -1 / (math.pi * 1e-100),
     "grow_upper_down starts at 4 and doubles at most BRACKET_GROWTH = 200 times (hi <= 4 * 2^200 = "
     "6.4e60); the Cauchy quantile -1/(pi p) = -3.2e99 is outside, so the bracket fails -> NaN -> DOMAIN"),
    # --- quantiles near 0 and the normal quantile at the bottom of the range
    ("prob.chi2_ppf", [1e-30, 1], 7.822994705226729e-60, _r("prob.chi2_ppf", 1e-30, 1),
     "5x too large: bisection from [0, hi] with hi = k + 10 sqrt(2k) + 10 = 25 and QUANTILE_ITERS = 200 "
     "halvings cannot resolve below 25 * 2^-200 = 1.6e-59; the true quantile (pi/2) p^2 = 1.6e-60 is "
     "smaller, so any p < ~1e-29 (df = 1) returns ~7.8e-60. Bisect on log x, or invert the series"),
    ("prob.normal_ppf", [5e-324, 0, 1], "DOMAIN", _r("prob.normal_ppf", 5e-324, 0, 1),
     "the Halley step multiplies by exp(x^2 / 2) = exp(744.4), which overflows to inf -> NaN -> DOMAIN; "
     "p = 1e-310 still works"),
    # --- 1 - (something rounded near 1): relative accuracy lost for small results
    ("prob.exponential_cdf", [1e-10, 1], 1.000000082740371e-10, _r("prob.exponential_cdf", 1e-10, 1),
     "rel 8.3e-8: 1.0 - exp(-rate x) in src/probability.rs; -expm1(-rate x) is exact (weibull_cdf already uses it)"),
    ("prob.exponential_cdf", [1e-300, 1], 0.0, 1e-300, "returns 0: same 1 - exp cancellation"),
    ("prob.geometric_cdf", [1, 1e-10], 1.000000082740371e-10, 1e-10,
     "rel 8.3e-8 (cdf(1) = p exactly): 1 - (1-p)^k with 1 - p rounded; -expm1(k log1p(-p)) is exact"),
    ("prob.geometric_pmf", [1000000000, 1e-9], 3.6787945175972336e-10, _r("prob.geometric_pmf", 1000000000, 1e-9),
     "rel 2.8e-8: (1.0 - p).powf(k - 1) amplifies the rounding of 1 - p by k - 1 = 1e9; use exp((k-1) log1p(-p))"),
    ("prob.binary_entropy", [1e-10], 3.4661976109059578e-09, _r("prob.binary_entropy", 1e-10),
     "rel 3.4e-9: (1-p) log2(1-p) with 1 - p rounded (should be log1p(-p) / ln 2)"),
    ("prob.binary_entropy", [1e-20], 6.643856189774724e-19, _r("prob.binary_entropy", 1e-20),
     "rel 2.1e-2: 1 - 1e-20 == 1, so the (1-p) log2(1-p) = -p / ln 2 term (1.4e-20) is dropped"),
    ("prob.binary_cross_entropy", [0, 1e-20], -0.0, 1e-20,
     "returns -0.0: -(1-y) ln(1-p) with 1 - p == 1; needs log1p(-p)"),
    ("prob.binary_cross_entropy", [0, 1e-10], 1.000000082790371e-10, _r("prob.binary_cross_entropy", 0, 1e-10),
     "rel 8.3e-8: ln(1.0 - p) instead of log1p(-p)"),
    ("prob.kl_bernoulli", [0, 1e-20], 0.0, 1e-20,
     "returns 0: kl_term(1-p, 1-q) = 1 ln(1 / (1 - q)) with 1 - q == 1; needs -log1p(-q)"),
    ("prob.kl_bernoulli", [0, 1e-10], 1.000000082690371e-10, _r("prob.kl_bernoulli", 0, 1e-10),
     "rel 8.3e-8: same 1 - q rounding"),
    ("prob.kl_bernoulli", [0.3, 0.3000001], 2.3763538835788762e-14, _r("prob.kl_bernoulli", 0.3, 0.3000001),
     "rel 1.9e-3 (the problem's condition number here is ~1e9, i.e. 7e-10 allowed): p ln(p/q) + "
     "(1-p) ln((1-p)/(1-q)) adds two terms of ~3e-8 that cancel to 2.4e-14; each ln of a ratio near 1 "
     "carries 1e-16 absolute. Needs log1p((p-q)/q)-style terms or the series in (p - q). 3.9e-12 at "
     "|p - q| = 1.9e-3"),
    ("prob.js_bernoulli", [0.3, 0.3000001], 5.891318127583992e-15, _r("prob.js_bernoulli", 0.3, 0.3000001),
     "rel 1.0e-2: the same cancellation in the four a ln(a/m) terms (3.2e-11 at |p - q| = 1.9e-3)"),
    # --- intermediate overflow of representable pmfs
    ("prob.binomial_pmf", [2000, 1000, 0.5], "NONFINITE", _r("prob.binomial_pmf", 2000, 1000, 0.5),
     "C(2000, 1000) = 2e600 overflows in comb(): " + _OVERFLOW),
    ("prob.binomial_cdf", [2000, 1000, 0.5], "NONFINITE", float(_binom_cdf(2000, 1000, 0.5)),
     "n <= 100000 is admitted but comb(n, i) overflows for n > 1029: " + _OVERFLOW),
    ("prob.poisson_pmf", [100, 170], "NONFINITE", _r("prob.poisson_pmf", 100, 170),
     "100^170 = 1e340 overflows before the division by 170!: " + _OVERFLOW),
    ("prob.poisson_pmf", [700, 150], "NONFINITE", _r("prob.poisson_pmf", 700, 150), "700^150 overflows: " + _OVERFLOW),
    ("prob.poisson_pmf", [800, 170], "NONFINITE", _r("prob.poisson_pmf", 800, 170),
     "e^-800 underflows to 0 and 800^170 overflows to inf, 0 * inf = NaN: " + _OVERFLOW),
    ("prob.poisson_cdf", [800, 170], 1.0, _r("prob.poisson_cdf", 800, 170),
     "returns 1.0 for 2.2e-161: each term is 0 * inf = NaN, the sum is NaN, and s.min(1.0) in "
     "poisson_cdf returns 1.0 because f64::min ignores NaN. " + _OVERFLOW),
    ("prob.poisson_cdf", [100, 170], 1.0, _r("prob.poisson_cdf", 100, 170),
     "returns 1.0 for 1 - 7.1e-11: terms overflow to inf and s.min(1.0) clamps inf to 1 silently"),
    ("prob.hypergeometric_pmf", [2000, 1000, 1000, 500], "NONFINITE", _r("prob.hypergeometric_pmf", 2000, 1000, 1000, 500),
     "comb() in advanced_probability.rs returns inf for C(2000, 1000); inf / inf = NaN: " + _OVERFLOW),
    ("prob.negative_binomial_pmf", [2000, 1000, 0.5], "NONFINITE", _r("prob.negative_binomial_pmf", 2000, 1000, 0.5),
     "C(1999, 999) overflows, times 0.5^2000 = 0 (underflow) -> NaN: " + _OVERFLOW),
    # --- other overflow / degenerate handling
    ("prob.normalize_weights", [[1e308, 1e308]], [0.0, 0.0], [0.5, 0.5],
     "the sum overflows to inf and each weight / inf = 0: the result does not sum to 1 and no error is "
     "raised (divide by the max first)"),
    ("prob.uniform_mean", [1e308, 1.7e308], "NONFINITE", 1.35e308,
     "(a + b) / 2 overflows; a + (b - a) / 2 or a / 2 + b / 2 is representable"),
    ("prob.weibull_pdf", [3, 1000, 1], "DOMAIN", 0.0,
     "(x/l)^(k-1) = 3^999 = inf times exp(-(3^1000)) = 0 gives NaN -> DOMAIN; the density is 0 (e^-1e477)"),
    ("prob.gamma_pdf", [1e6, 1e6, 1], 0.0003989422468833316, _r("prob.gamma_pdf", 1e6, 1e6, 1),
     "rel 6.8e-10: (k-1) ln(x/t) - x/t - lgamma(k) cancels terms of 1.3e7 (no Stirling form as in v2.2 gamma_prefix)"),
    ("prob.chi2_pdf", [1e6, 1e6], 0.0002820947446848882, _r("prob.chi2_pdf", 1e6, 1e6),
     "rel 2.6e-10: same lgamma cancellation as gamma_pdf"),
]

# v2.3 lifted the frozen size limits (n <= 100,000 for binomial_cdf, k <= 170
# for Poisson): Loader's algorithm and the incomplete beta / gamma functions
# have none. Values from mpmath at 40 digits.
CASES += [
    ("prob.binomial_cdf", [100001, 5, 0.5], 0.0, 0),                        # true value 4.2e-30081 underflows
    # exp of a deviance of ~520: eps * 520 relative is the floor for any method in f64
    ("prob.poisson_pmf", [3, 171], 1.5526479925451472e-229, 2e-13 * 1.5526479925451472e-229),
    ("prob.poisson_cdf", [3, 171], 1.0, 0),
]
