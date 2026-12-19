"""Theme v2.3 Statistics - hypothesis tests (test.*, 60 ops) and regression (reg.*, 30 ops).

Declared in src/registry.rs. Implemented in three modules, asked in this order
by engine::dispatch_module: src/multiplicity.rs (p_adjust_*, fdr_threshold,
pairwise_*, effect sizes, 2x2 ratios), src/inference.rs (p_*, *_test, rank and
variance tests, exact tests, intervals, sizing, reg.multiple .. reg.theil_sen),
src/advanced_stats.rs (the ten v1.0 test.* statistics and the thirteen v1.0
reg.* line-fit ops). `reg.correlation` is an alias of stat.correlation and not
in scope here.

References, never copied from the engine:
- exact rational arithmetic (fractions.Fraction) for every statistic that is a
  rational function of the data: means, variances, t / F / chi-square
  statistics before the square root, least-squares coefficients (normal
  equations solved exactly), sums of squares, eta / omega squared, ratios;
- mpmath (60 digits) for tail probabilities: t, normal, chi-square and F
  survival functions from the regularised incomplete beta / gamma functions,
  so extreme p-values (1e-23 .. 1e-300) are checked to relative accuracy;
- scipy.stats 1.17 and statsmodels for the composite tests (Mann-Whitney,
  Wilcoxon, Levene, Bartlett, Fisher, binomial, Kendall, Theil-Sen, WLS, OLS
  information criteria, multiple-testing corrections, Wilson interval).

Conventions found in the implementation:
- every `*_test` object and test.pairwise_* report a TWO-sided p
  (2 * t_sf(|t|, df)); test.p_t / test.p_z take tails 1 or 2, and tails = 1 is
  the UPPER tail P(T >= t) (for t < 0 it is 1 - sf(|t|), i.e. > 0.5);
  test.p_chi2 / test.p_f are upper tails. Tails must be the JSON integer 1 or 2
  (2.0 is DOMAIN).
- variances are sample variances (ddof = 1) everywhere; Glass delta uses the
  SECOND sample (control) sd; Hedges g uses 1 - 3 / (4 (n1 + n2) - 9).
- Mann-Whitney u = min(U1, U2), u1 = U of the first sample, z = (u - mu + 0.5)
  / sigma (tie corrected), p two-sided normal. Wilcoxon drops zero differences
  (zero_method 'wilcox'), w = min(W+, W-), same continuity form.
- reg.aic / reg.bic count k predictors + 1 intercept parameters, not the
  variance (statsmodels convention, 2 (k + 1) - 2 llf); llf is the Gaussian
  log likelihood at sigma^2 = SSE / n.
- reg.mae / mse / rmse / sse / residuals are statistics of the residuals of
  the least-squares line of y on x (mse = rmse^2 = SSE / n, not / (n - 2));
  reg.standard_error is sqrt(SSE / (n - 2)). The alias `mae` runs reg.mae.
- reg.linear_r2 of a constant y is 1 (a horizontal line fits it exactly).
- Error codes: advanced_stats uses EMPTY (fewer than 2 values), SHAPE (length
  mismatch / empty pair), DOMAIN (zero spread, constant x), DIV0 (zero
  denominator variance / weights); inference and multiplicity use SHAPE (too
  few values), DEGENERATE (zero variance, empty margins), DOMAIN (parameter
  ranges), SINGULAR (exactly singular normal equations), LIMIT.

Defects found (see KNOWN_DEFECTS at the end): Kendall tau-b counts joint ties
in its denominator, Mann-Whitney / Wilcoxon continuity correction overshoots
when the statistic equals its mean, the asymptotic KS series is truncated for
small sqrt(n) D, reg.polynomial / reg.multiple form unscaled normal
equations (large offsets -> SINGULAR, near-collinear designs -> arbitrary
coefficients instead of SINGULAR), residuals are formed uncentred (x = 1e9 + i:
slope and intercept exact, SSE and every standard error off by ~5e-7), and
t / F tails lose ~1e-9 relative accuracy at df ~ 1e5..1e6 (lgamma cancellation).
Extreme p-values themselves keep relative accuracy (p_z(10) = 1.5e-23,
p_chi2(200, 2) = e^-100, two-sample p ~ 1e-70 all to 1e-10 relative).
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

import mpmath
import numpy as np
from scipy import stats
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.proportion import proportion_confint
from statsmodels.stats.stattools import durbin_watson

mpmath.mp.dps = 60

# --------------------------------------------------------------------------
# exact helpers
# --------------------------------------------------------------------------


def F(x):
    """Exact rational of a decimal literal (as typed), not of its binary double."""
    return Fr(str(x)) if isinstance(x, float) else Fr(x)


def FB(x):
    """Exact rational of the binary double the engine actually receives."""
    return Fr(x)


def fmean(x):
    return sum(map(FB, x), Fr(0)) / len(x)


def fvar(x):
    m = fmean(x)
    return sum((FB(v) - m) ** 2 for v in x) / (len(x) - 1)


def fss(x):
    m = fmean(x)
    return sum((FB(v) - m) ** 2 for v in x)


def sqrt_fr(q):
    return float(mpmath.sqrt(mpmath.mpf(q.numerator) / q.denominator))


def ratio_sqrt(num, den2):
    """num / sqrt(den2) for Fractions, to full precision."""
    return float(mpmath.mpf(num.numerator) / num.denominator
                 / mpmath.sqrt(mpmath.mpf(den2.numerator) / den2.denominator))


def mpf(q):
    return mpmath.mpf(q.numerator) / q.denominator if isinstance(q, Fr) else mpmath.mpf(q)


# tail probabilities (60-digit mpmath)

def t_sf(t, df):
    t, df = mpf(t), mpf(df)
    half = mpmath.betainc(df / 2, mpmath.mpf(1) / 2, 0, df / (df + t * t), regularized=True) / 2
    return half if t >= 0 else 1 - half


def norm_sf(z):
    return mpmath.erfc(mpf(z) / mpmath.sqrt(2)) / 2


def chi2_sf(x, df):
    return mpmath.gammainc(mpf(df) / 2, mpf(x) / 2, mpmath.inf, regularized=True)


def f_sf(f, d1, d2):
    f, d1, d2 = mpf(f), mpf(d1), mpf(d2)
    return mpmath.betainc(d2 / 2, d1 / 2, 0, d2 / (d2 + d1 * f), regularized=True)


def p2(t, df):
    return float(2 * t_sf(abs(mpf(t)), df))


def rel(x, r):
    return r * abs(x)


# --------------------------------------------------------------------------
# data
# --------------------------------------------------------------------------

A = [5.1, 4.9, 6.2, 5.8, 6.0, 5.5, 5.3, 6.1]
B = [4.1, 4.5, 3.9, 5.0, 4.4, 4.8]            # unequal size
C = [7.2, 6.8, 7.9, 7.5, 6.9]
S2a, S2b = [1.0, 3.0], [2.0, 7.0]              # smallest legal samples
T1 = [1, 2, 2, 3, 3, 3, 4]                     # ties
T2 = [2, 3, 3, 4, 5, 5, 6, 7]
WIDE1 = [100 + 0.5 * math.sin(i) for i in range(30)]   # far apart -> tiny p
WIDE2 = [90 + 0.5 * math.cos(i) for i in range(30)]
P1 = [12.1, 11.4, 13.0, 12.7, 11.9, 12.5, 13.3]       # paired
P2 = [11.6, 11.5, 12.2, 12.0, 11.7, 12.6, 12.4]

CASES = []
ERRORS = []

# --------------------------------------------------------------------------
# v1.0 statistics (advanced_stats.rs)
# --------------------------------------------------------------------------


def chi_gof(o, e):
    return float(sum((FB(a) - FB(b)) ** 2 / FB(b) for a, b in zip(o, e)))


CASES += [
    ("test.chi_square_gof", [[10, 20, 30], [20, 20, 20]], 10.0, 0.0),
    ("test.chi_square_gof", [[5, 5], [5, 5]], 0.0, 0.0),
    ("test.chi_square_gof", [[16, 18, 16, 14, 12, 12], [14.666, 14.666, 14.666, 14.666, 14.666, 14.668]],
     chi_gof([16, 18, 16, 14, 12, 12], [14.666] * 5 + [14.668]), 1e-14),
    # sums need not agree: the statistic is the plain definition
    ("test.chi_square_gof", [[3, 0, 7.5], [2, 1, 6]], chi_gof([3, 0, 7.5], [2, 1, 6]), 1e-15),
]
ERRORS += [
    ("test.chi_square_gof", [[1, 2], [1, 0]], "DOMAIN"),
    ("test.chi_square_gof", [[1, 2], [1, -1]], "DOMAIN"),
    ("test.chi_square_gof", [[1, 2, 3], [1, 2]], "SHAPE"),
    ("test.chi_square_gof", [[], []], "SHAPE"),
    ("test.chi_square_gof", [[1, 2]], "ARG"),
]


def chi_ind(t):
    return float(stats.chi2_contingency(np.array(t, float), correction=False).statistic)


for tab in ([[10, 20], [30, 40]], [[12, 5, 9], [7, 15, 4]], [[1, 2, 3], [4, 5, 6], [7, 8, 10]], [[5, 5], [5, 5]]):
    CASES.append(("test.chi_square_independence", [tab], chi_ind(tab), 1e-12 * max(1, chi_ind(tab))))
ERRORS += [
    ("test.chi_square_independence", [[[1, 2]]], "SHAPE"),
    ("test.chi_square_independence", [[[1, 2], [3]]], "SHAPE"),
    ("test.chi_square_independence", [[[1], [3]]], "SHAPE"),
    ("test.chi_square_independence", [[[1, -2], [3, 4]]], "DOMAIN"),
    ("test.chi_square_independence", [[[0, 2], [0, 4]]], "DOMAIN"),   # empty column -> expected 0
    ("test.chi_square_independence", [[[0, 0], [0, 0]]], "DOMAIN"),
]


def cohen_d_ref(a, b):
    sp2 = ((len(a) - 1) * fvar(a) + (len(b) - 1) * fvar(b)) / (len(a) + len(b) - 2)
    return ratio_sqrt(fmean(a) - fmean(b), sp2)


for a, b in ((A, B), (B, C), (S2a, S2b), (T1, T2)):
    v = cohen_d_ref(a, b)
    CASES.append(("test.cohen_d", [a, b], v, rel(v, 1e-13)))
ERRORS += [
    ("test.cohen_d", [[1, 1], [2, 2]], "DOMAIN"),
    ("test.cohen_d", [[1], [2, 3]], "EMPTY"),
    ("test.cohen_d", [[1, 2]], "ARG"),
]

for a, b in ((A, B), (C, B), (S2a, S2b), (T2, T1)):
    v = float(fvar(a) / fvar(b))
    CASES.append(("test.f_variance_ratio", [a, b], v, rel(v, 1e-13)))
ERRORS += [
    ("test.f_variance_ratio", [[1, 2], [3, 3]], "DIV0"),
    ("test.f_variance_ratio", [[1, 2], [3]], "EMPTY"),
]

for a, b in ((A, B), (B, A), (S2a, S2b), ([1e9 + 1, 1e9 + 3], [1e9, 1e9 + 2])):
    v = float(fmean(a) - fmean(b))
    CASES.append(("test.mean_diff", [a, b], v, max(rel(v, 1e-13), 1e-15)))
ERRORS += [("test.mean_diff", [[1], [2, 3]], "EMPTY"), ("test.mean_diff", [[1, 2]], "ARG")]


def prop_z(ph, p0, n):
    return ratio_sqrt(F(ph) - F(p0), F(p0) * (1 - F(p0)) / F(n))


for args in ([0.56, 0.5, 100], [0.3, 0.5, 400], [0.5, 0.5, 10], [1.0, 0.9, 50], [0.0, 0.01, 1000]):
    v = prop_z(*args)
    CASES.append(("test.proportion_z", args, v, max(rel(v, 1e-13), 1e-15)))
ERRORS += [
    ("test.proportion_z", [0.5, 0.0, 10], "DOMAIN"),   # zero null standard error
    ("test.proportion_z", [0.5, 1.0, 10], "DOMAIN"),
    ("test.proportion_z", [1.2, 0.5, 10], "DOMAIN"),
    ("test.proportion_z", [0.5, 0.5, 0], "DOMAIN"),
    ("test.proportion_z", [0.5, 0.5], "ARG"),
]


def t1_ref(x, mu):
    return ratio_sqrt(fmean(x) - F(mu), fvar(x) / len(x))


for x, mu in ((A, 5.0), (B, 4.5), (S2a, 0.0), (T1, 3.0), (WIDE1, 0.0)):
    v = t1_ref(x, mu)
    CASES.append(("test.t_one_sample", [x, mu], v, max(rel(v, 1e-12), 1e-14)))
    sp = float(stats.ttest_1samp(x, mu).statistic)  # cross-check reference against scipy
    assert abs(sp - v) <= 1e-9 * max(1, abs(v)), (x, mu, sp, v)
ERRORS += [
    ("test.t_one_sample", [[2, 2, 2], 1], "DOMAIN"),
    ("test.t_one_sample", [[2], 1], "EMPTY"),
    ("test.t_one_sample", [[1, 2]], "ARG"),
]


def t2_ref(a, b):
    sp2 = ((len(a) - 1) * fvar(a) + (len(b) - 1) * fvar(b)) / (len(a) + len(b) - 2)
    return ratio_sqrt(fmean(a) - fmean(b), sp2 * (Fr(1, len(a)) + Fr(1, len(b))))


def tw_ref(a, b):
    return ratio_sqrt(fmean(a) - fmean(b), fvar(a) / len(a) + fvar(b) / len(b))


def welch_df(a, b):
    va, vb = fvar(a) / len(a), fvar(b) / len(b)
    return float((va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1)))


for a, b in ((A, B), (B, C), (S2a, S2b), (T1, T2), (WIDE1, WIDE2)):
    v = t2_ref(a, b)
    CASES.append(("test.t_two_equal", [a, b], v, rel(v, 1e-12)))
    w = tw_ref(a, b)
    CASES.append(("test.t_welch", [a, b], w, rel(w, 1e-12)))
    assert abs(stats.ttest_ind(a, b).statistic - v) <= 1e-9 * abs(v)
    assert abs(stats.ttest_ind(a, b, equal_var=False).statistic - w) <= 1e-9 * abs(w)
ERRORS += [
    ("test.t_two_equal", [[1, 1], [1, 1]], "DOMAIN"),
    ("test.t_two_equal", [[1, 2], [1]], "EMPTY"),
    ("test.t_welch", [[3, 3], [1, 1]], "DOMAIN"),
    ("test.t_welch", [[1, 2], [1]], "EMPTY"),
    ("test.t_welch", [[1, 2]], "ARG"),
]

for args in ([105.0, 100.0, 15.0, 36], [98.2, 100.0, 15.0, 9], [100.0, 100.0, 1.0, 1], [3.5, 3.0, 0.2, 2.5]):
    m, mu, s, n = map(F, args)
    v = ratio_sqrt(m - mu, s * s / n)
    CASES.append(("test.z_one_sample", args, v, max(rel(v, 1e-14), 1e-15)))
ERRORS += [
    ("test.z_one_sample", [1, 0, 0, 10], "DOMAIN"),
    ("test.z_one_sample", [1, 0, -1, 10], "DOMAIN"),
    ("test.z_one_sample", [1, 0, 1, 0], "DOMAIN"),
    ("test.z_one_sample", [1, 0, 1], "ARG"),
]

# --------------------------------------------------------------------------
# p-values from statistics (inference.rs)
# --------------------------------------------------------------------------

for t, df, tails in ([2.5, 7, 2], [2.5, 7, 1], [-3.0, 5, 1], [-3.0, 5, 2], [0.0, 3, 2], [0.0, 3, 1],
                     [1.0, 0.5, 2], [40.0, 30, 2], [7.5, 200, 1], [1.3, 500, 2]):
    s = t_sf(abs(t), df)
    want = float(2 * s) if tails == 2 else float(t_sf(t, df))
    CASES.append(("test.p_t", [t, df, tails], want, rel(want, 1e-11)))
ERRORS += [
    ("test.p_t", [1, 3, 3], "DOMAIN"),
    ("test.p_t", [1, 3, 0], "DOMAIN"),
    ("test.p_t", [1, 0, 2], "DOMAIN"),
    ("test.p_t", [1, -2, 2], "DOMAIN"),
    ("test.p_t", [1, 3], "ARG"),
    ("test.p_t", ["1", 3, 2], "TYPE"),
]

for z, tails in ([1.959963984540054, 2], [-1.5, 1], [1.5, 1], [10.0, 2], [37.0, 1], [-37.0, 2], [0.0, 2]):
    s = norm_sf(abs(z))
    want = float(2 * s) if tails == 2 else float(norm_sf(z))
    CASES.append(("test.p_z", [z, tails], want, rel(want, 1e-12)))
# 40 sigma: true value 3.7e-350 is below the smallest subnormal; 0 is the correct double
CASES.append(("test.p_z", [40.0, 1], 0.0, 0.0))
ERRORS += [("test.p_z", [1.0, 5], "DOMAIN"), ("test.p_z", [1.0], "ARG")]

for x, df in ([3.841458820694124, 1], [0.0, 3], [200.0, 2], [12.5, 7.5], [1000.0, 50], [0.01, 10]):
    want = float(chi2_sf(x, df))
    CASES.append(("test.p_chi2", [x, df], want, rel(want, 1e-11)))
assert float(chi2_sf(200, 2)) == math.exp(-100)  # closed form for df = 2
ERRORS += [("test.p_chi2", [-1, 2], "DOMAIN"), ("test.p_chi2", [1, 0], "DOMAIN"), ("test.p_chi2", [1], "ARG")]

for f, d1, d2 in ([3.2, 2, 27], [0.0, 3, 10], [500.0, 3, 20], [0.5, 10, 4], [1.0, 1, 1], [4.0, 1, 300]):
    want = float(f_sf(f, d1, d2))
    CASES.append(("test.p_f", [f, d1, d2], want, rel(want, 1e-11)))
ERRORS += [("test.p_f", [-1, 2, 3], "DOMAIN"), ("test.p_f", [1, 0, 3], "DOMAIN"),
           ("test.p_f", [1, 2, 0], "DOMAIN"), ("test.p_f", [1, 2], "ARG")]

# --------------------------------------------------------------------------
# complete t tests
# --------------------------------------------------------------------------


def paired_ref(a, b):
    d = [FB(x) - FB(y) for x, y in zip(a, b)]
    m = sum(d, Fr(0)) / len(d)
    v = sum((x - m) ** 2 for x in d) / (len(d) - 1)
    return ratio_sqrt(m, v / len(d)), len(d) - 1


for a, b in ((P1, P2), ([1, 2, 3, 4], [1.5, 2.1, 3.9, 4.0]), ([10, 20], [9, 17]), (WIDE1, WIDE2)):
    t, df = paired_ref(a, b)
    CASES.append(("test.t_paired", [a, b], t, rel(t, 1e-12)))
    CASES.append(("test.t_paired_test", [a, b], {"t": t, "df": float(df)}, rel(t, 1e-12)))
    p = p2(t, df)
    CASES.append(("test.t_paired_test", [a, b], {"p": p}, rel(p, 1e-10)))
    assert abs(stats.ttest_rel(a, b).statistic - t) <= 1e-9 * abs(t)
ERRORS += [
    ("test.t_paired", [[1, 2, 3], [1, 2]], "SHAPE"),
    ("test.t_paired", [[1, 2, 3], [0, 1, 2]], "DEGENERATE"),   # constant differences
    ("test.t_paired", [[1], [2]], "SHAPE"),
    ("test.t_paired_test", [[1, 2, 3], [0, 1, 2]], "DEGENERATE"),
    ("test.t_paired_test", [[1, 2]], "ARG"),
]

for x, mu in ((A, 5.0), (B, 4.5), (S2a, 0.0), (T1, 2.5), (WIDE1, 0.0), ([3.0, 3.0, 3.0001], 3.0)):
    t = t1_ref(x, mu)
    df = len(x) - 1
    # [3, 3, 3.0001]: t = 1 exactly for any spread, but the deviations are 3e-5 of the data, so a
    # float mean carries ~1e-11 relative error into t (conditioning, not a defect)
    tt = rel(t, 1e-10 if x[0] == 3.0 else 1e-12)
    CASES.append(("test.t_one_sample_test", [x, mu], {"t": t, "df": float(df)}, tt))
    p = p2(t, df)
    CASES.append(("test.t_one_sample_test", [x, mu], {"p": p}, rel(p, 1e-10)))
ERRORS += [
    ("test.t_one_sample_test", [[2, 2, 2], 1], "DEGENERATE"),
    ("test.t_one_sample_test", [[2], 1], "SHAPE"),
    ("test.t_one_sample_test", [[1, 2], "x"], "TYPE"),
]

for a, b in ((A, B), (B, C), (S2a, S2b), (T1, T2), (WIDE1, WIDE2)):
    t = t2_ref(a, b)
    df = len(a) + len(b) - 2
    CASES.append(("test.t_two_equal_test", [a, b], {"t": t, "df": float(df)}, rel(t, 1e-12)))
    p = p2(t, df)
    CASES.append(("test.t_two_equal_test", [a, b], {"p": p}, rel(p, 1e-10)))
    tw, dfw = tw_ref(a, b), welch_df(a, b)
    CASES.append(("test.t_welch_test", [a, b], {"t": tw}, rel(tw, 1e-12)))
    CASES.append(("test.t_welch_test", [a, b], {"df": dfw}, rel(dfw, 1e-12)))
    pw = p2(tw, dfw)
    CASES.append(("test.t_welch_test", [a, b], {"p": pw}, rel(pw, 1e-10)))
    sp = stats.ttest_ind(a, b, equal_var=False)
    assert abs(sp.pvalue - pw) <= 1e-8 * pw + 1e-300
# WIDE1 vs WIDE2: p ~ 1e-70; checks that the tail keeps relative accuracy
assert p2(t2_ref(WIDE1, WIDE2), 58) < 1e-50
ERRORS += [
    ("test.t_two_equal_test", [[1, 1], [1, 1]], "DEGENERATE"),
    ("test.t_two_equal_test", [[1, 2], [1]], "SHAPE"),
    ("test.t_welch_test", [[1, 1], [2, 2]], "DEGENERATE"),
    ("test.t_welch_test", [[1, 2], [3]], "SHAPE"),
]

# --------------------------------------------------------------------------
# ANOVA, rank and variance tests
# --------------------------------------------------------------------------


def anova_ref(groups):
    n = sum(len(g) for g in groups)
    k = len(groups)
    grand = sum(sum(map(FB, g), Fr(0)) for g in groups) / n
    ssb = sum(len(g) * (fmean(g) - grand) ** 2 for g in groups)
    ssw = sum(fss(g) for g in groups)
    f = (ssb / (k - 1)) / (ssw / (n - k))
    return float(f), k - 1, n - k, float(f_sf(f, k - 1, n - k))


G3 = [A, B, C]
for groups in (G3, [S2a, S2b], [T1, T2, [1, 1, 2]], [[1, 2, 3], [1, 2, 3]], [WIDE1, WIDE2]):
    f, d1, d2, p = anova_ref(groups)
    CASES.append(("test.anova_one_way", [groups], {"f": f, "df1": float(d1), "df2": float(d2)}, max(rel(f, 1e-12), 1e-15)))
    CASES.append(("test.anova_one_way", [groups], {"p": p}, rel(p, 1e-10)))
    sp = stats.f_oneway(*groups)
    assert abs(sp.statistic - f) <= 1e-9 * max(1, f)
ERRORS += [
    ("test.anova_one_way", [[[1, 2, 3]]], "SHAPE"),
    ("test.anova_one_way", [[[1, 2, 3], [4]]], "SHAPE"),
    ("test.anova_one_way", [[[1, 1], [2, 2]]], "DEGENERATE"),
    ("test.anova_one_way", [[1, 2]], "TYPE"),
]


def mwu_ref(a, b):
    n1, n2 = len(a), len(b)
    allv = list(a) + list(b)
    ranks = stats.rankdata(allv)
    r1 = Fr(sum(Fr(r).limit_denominator(2) for r in ranks[:n1]))
    u1 = r1 - Fr(n1 * (n1 + 1), 2)
    u = min(u1, n1 * n2 - u1)
    _, counts = np.unique(allv, return_counts=True)
    tie = sum(int(c) ** 3 - int(c) for c in counts)
    n = n1 + n2
    s2 = Fr(n1 * n2, 12) * ((n + 1) - Fr(tie, n * (n - 1)))
    z = ratio_sqrt(u - Fr(n1 * n2, 2) + Fr(1, 2), s2)
    p = float(stats.mannwhitneyu(a, b, method="asymptotic", use_continuity=True).pvalue)
    return float(u), float(u1), z, p


for a, b in ((A, B), (B, C), (T1, T2), ([1, 2, 3], [4, 5, 6, 7, 8, 9]), (WIDE1, WIDE2)):
    u, u1, z, p = mwu_ref(a, b)
    CASES.append(("test.mann_whitney_u", [a, b], {"u": u, "u1": u1}, 0.0))
    CASES.append(("test.mann_whitney_u", [a, b], {"z": z}, rel(z, 1e-13)))
    CASES.append(("test.mann_whitney_u", [a, b], {"p": p}, rel(p, 1e-9)))
# U1 = U2: statistics are right, the p is the defect below
CASES.append(("test.mann_whitney_u", [[1, 2, 3, 4], [1, 2, 3, 4]], {"u": 8.0, "u1": 8.0}, 0.0))
ERRORS += [
    ("test.mann_whitney_u", [[1], [2, 3]], "SHAPE"),
    ("test.mann_whitney_u", [[1, 1], [1, 1]], "DEGENERATE"),   # all tied: zero variance
    ("test.mann_whitney_u", [[1, 2]], "ARG"),
]


def wilcoxon_ref(a, b):
    r = stats.wilcoxon(a, b, method="approx", correction=True, zero_method="wilcox")
    return float(r.statistic), float(r.zstatistic), float(r.pvalue)


for a, b in ((P1, P2), ([1, 2, 3, 4, 5, 6, 7, 8], [2, 2, 1, 6, 1, 1, 0, 2]),
             ([5, 5, 5, 5, 5], [1, 2, 3, 6, 9]), (WIDE1, WIDE2)):
    w, z, p = wilcoxon_ref(a, b)
    CASES.append(("test.wilcoxon_signed_rank", [a, b], {"w": w}, 0.0))
    CASES.append(("test.wilcoxon_signed_rank", [a, b], {"z": z}, rel(z, 1e-12)))
    CASES.append(("test.wilcoxon_signed_rank", [a, b], {"p": p}, rel(p, 1e-9)))
ERRORS += [
    ("test.wilcoxon_signed_rank", [[1, 2, 3], [1, 2]], "SHAPE"),
    ("test.wilcoxon_signed_rank", [[1, 2, 3], [1, 2, 4]], "SHAPE"),   # one nonzero difference
    ("test.wilcoxon_signed_rank", [[1], [2]], "SHAPE"),
]

for groups in (G3, [T1, T2], [S2a, [1, 2, 4], [0, 4, 5]], [[1, 2, 3, 4], [2, 4, 6, 8], [5, 5, 6, 6]]):
    r = stats.levene(*[np.array(g, float) for g in groups], center="median")
    f = float(r.statistic)
    CASES.append(("test.levene", [groups], {"f": f, "df1": float(len(groups) - 1),
                  "df2": float(sum(map(len, groups)) - len(groups))}, max(rel(f, 1e-11), 1e-14)))
    CASES.append(("test.levene", [groups], {"p": float(r.pvalue)}, rel(float(r.pvalue), 1e-9)))
ERRORS += [
    ("test.levene", [[[1, 2, 3]]], "SHAPE"),
    ("test.levene", [[[1, 2], [3, 4]]], "DEGENERATE"),   # |x - median| constant in every group
]


def bartlett_ref(groups):
    k = len(groups)
    n = sum(len(g) for g in groups)
    vs = [mpf(fvar(g)) for g in groups]
    pooled = sum((len(g) - 1) * v for g, v in zip(groups, vs)) / (n - k)
    num = (n - k) * mpmath.log(pooled) - sum((len(g) - 1) * mpmath.log(v) for g, v in zip(groups, vs))
    den = 1 + (sum(mpmath.mpf(1) / (len(g) - 1) for g in groups) - mpmath.mpf(1) / (n - k)) / (3 * (k - 1))
    chi = num / den
    return float(chi), float(chi2_sf(chi, k - 1))


for groups in (G3, [T1, T2], [S2a, S2b], [[1, 2, 3, 4], [10, 20, 30, 40], [5, 6, 7, 9]]):
    chi, p = bartlett_ref(groups)
    CASES.append(("test.bartlett", [groups], {"chi2": chi, "df": float(len(groups) - 1)}, rel(chi, 1e-11)))
    CASES.append(("test.bartlett", [groups], {"p": p}, rel(p, 1e-9)))
    assert abs(stats.bartlett(*[np.array(g, float) for g in groups]).statistic - chi) <= 1e-9 * chi
ERRORS += [
    ("test.bartlett", [[[1, 2], [3, 3]]], "DEGENERATE"),
    ("test.bartlett", [[[1, 2]]], "SHAPE"),
    ("test.bartlett", [[[1, 2], [3]]], "SHAPE"),
]


def ks_ref(x, mu, sigma):
    xs = sorted(x)
    n = len(xs)
    d = 0.0
    for i, v in enumerate(xs):
        c = float(1 - norm_sf((mpf(v) - mu) / sigma))
        d = max(d, abs((i + 1) / n - c), abs(c - i / n))
    return d, float(stats.kstwobign.sf(math.sqrt(n) * d))


NORMAL20 = [-1.2, 0.3, 0.8, -0.4, 1.9, -0.1, 0.05, 0.6, -2.1, 1.1, 0.2, -0.7, 0.45, -1.5, 0.9, 0.15, -0.3, 1.4, -0.9, 0.0]
for x, mu, sg in ((NORMAL20, 0.0, 1.0), (NORMAL20, 0.5, 2.0), ([0, 0.1], 0.0, 1.0), ([3.1, 2.9, 3.4, 2.5, 3.0], 3.0, 0.3),
                  ([10 + i for i in range(12)], 0.0, 1.0)):
    d, p = ks_ref(x, mu, sg)
    CASES.append(("test.ks_normal", [x, mu, sg], {"d": d}, 1e-14))
    CASES.append(("test.ks_normal", [x, mu, sg], {"p": p}, max(rel(p, 1e-9), 1e-15)))
    if p > 1e-9:
        # cross-check of the reference itself; standardised data, because the
        # args= form of kstest changed between scipy releases
        z = [(v - mu) / sg for v in x]
        assert abs(stats.kstest(z, "norm", method="asymp").statistic - d) <= 1e-12
ERRORS += [
    ("test.ks_normal", [[1, 2], 0, 0], "DOMAIN"),
    ("test.ks_normal", [[1], 0, 1], "SHAPE"),
    ("test.ks_normal", [[1, 2], 0], "ARG"),
]

for r, n in ([0.8, 10], [-0.3, 50], [0.0, 5], [0.999, 30], [0.5, 3]):
    df = n - 2
    t = mpf(F(r)) * mpmath.sqrt(df / (1 - mpf(F(r)) ** 2))
    want = float(2 * t_sf(abs(t), df))
    CASES.append(("test.correlation_p", [r, n], want, rel(want, 1e-10)))
CASES += [("test.correlation_p", [1.0, 5], 0.0, 0.0), ("test.correlation_p", [-1.0, 5], 0.0, 0.0)]
ERRORS += [
    ("test.correlation_p", [1.1, 10], "DOMAIN"),
    ("test.correlation_p", [0.5, 2], "SHAPE"),
    ("test.correlation_p", [0.5, 10.5], "DOMAIN"),
    ("test.correlation_p", [0.5, -3], "DOMAIN"),
]

# --------------------------------------------------------------------------
# 2x2 and exact tests
# --------------------------------------------------------------------------

for tab in ([12, 5, 7, 15], [3, 1, 1, 3], [100, 80, 60, 120], [10, 10, 10, 11], [0, 5, 5, 0]):
    a, b, c, d = map(Fr, tab)
    n = a + b + c + d
    num = max(abs(a * d - b * c) - n / 2, Fr(0))
    chi = n * num * num / ((a + b) * (c + d) * (a + c) * (b + d))
    sp = stats.chi2_contingency(np.array([[tab[0], tab[1]], [tab[2], tab[3]]]), correction=True).statistic
    assert abs(sp - float(chi)) <= 1e-9 * max(1, float(chi))
    CASES.append(("test.chi_square_yates", tab, {"chi2": float(chi), "df": 1.0}, rel(float(chi), 1e-13)))
    p = float(chi2_sf(chi, 1))
    CASES.append(("test.chi_square_yates", tab, {"p": p}, rel(p, 1e-10)))
ERRORS += [
    ("test.chi_square_yates", [0, 0, 3, 4], "DEGENERATE"),
    ("test.chi_square_yates", [1, -1, 3, 4], "DOMAIN"),
    ("test.chi_square_yates", [1, 2, 3], "ARG"),
]


def fisher_exact_ref(a, b, c, d):
    """Two-sided by summing every table with probability <= observed (relative 1e-7 slack)."""
    r1, c1, n = a + b, a + c, a + b + c + d
    den = math.comb(n, c1)
    pmf = lambda k: Fr(math.comb(r1, k) * math.comb(n - r1, c1 - k), den)
    obs = pmf(a)
    lo, hi = max(0, c1 - (n - r1)), min(r1, c1)
    return float(sum(pmf(k) for k in range(lo, hi + 1) if pmf(k) <= obs * Fr(10000001, 10000000)))


for tab in ([8, 2, 1, 5], [3, 1, 1, 3], [0, 10, 10, 0], [5, 5, 5, 5], [1, 9, 11, 3], [0, 0, 3, 4], [50, 2, 1, 60]):
    want = min(fisher_exact_ref(*tab), 1.0)
    assert abs(stats.fisher_exact([[tab[0], tab[1]], [tab[2], tab[3]]]).pvalue - want) <= 1e-12 * want + 1e-300
    CASES.append(("test.fisher_exact", tab, want, rel(want, 1e-10)))
ERRORS += [
    ("test.fisher_exact", [0, 0, 0, 0], "DEGENERATE"),
    ("test.fisher_exact", [1.5, 2, 3, 4], "DOMAIN"),
    ("test.fisher_exact", [1, 2, -3, 4], "DOMAIN"),
]


def binom_ref(k, n, p0):
    p0 = F(p0)
    pmf = lambda i: math.comb(n, i) * p0 ** i * (1 - p0) ** (n - i)
    obs = pmf(k)
    return float(sum(pmf(i) for i in range(n + 1) if pmf(i) <= obs * Fr(10000001, 10000000)))


for k, n, p0 in ([7, 20, 0.5], [3, 10, 0.1], [0, 30, 0.2], [10, 10, 0.5], [12, 40, 0.3], [95, 100, 0.5]):
    want = min(binom_ref(k, n, p0), 1.0)
    assert abs(stats.binomtest(k, n, p0).pvalue - want) <= 1e-10 * want
    CASES.append(("test.binomial_test", [k, n, p0], want, rel(want, 1e-10)))
CASES += [
    ("test.binomial_test", [0, 10, 0.0], 1.0, 0.0),
    ("test.binomial_test", [1, 10, 0.0], 0.0, 0.0),
    ("test.binomial_test", [10, 10, 1.0], 1.0, 0.0),
    ("test.binomial_test", [9, 10, 1.0], 0.0, 0.0),
]
ERRORS += [
    ("test.binomial_test", [11, 10, 0.5], "DOMAIN"),
    ("test.binomial_test", [0, 0, 0.5], "DOMAIN"),
    ("test.binomial_test", [2.5, 10, 0.5], "DOMAIN"),
    ("test.binomial_test", [2, 10, 1.5], "DOMAIN"),
]

for b, c in ([12, 5], [5, 12], [3, 3], [40, 10], [1, 0]):
    num = max(abs(b - c) - 1, 0)
    chi = Fr(num * num, b + c)
    p = float(chi2_sf(chi, 1))
    CASES.append(("test.mcnemar", [b, c], {"chi2": float(chi), "df": 1.0}, rel(float(chi), 1e-14)))
    CASES.append(("test.mcnemar", [b, c], {"p": p}, rel(p, 1e-10)))
ERRORS += [("test.mcnemar", [0, 0], "DEGENERATE"), ("test.mcnemar", [-1, 3], "DOMAIN"), ("test.mcnemar", [1], "ARG")]

# --------------------------------------------------------------------------
# confidence intervals, sample size, power
# --------------------------------------------------------------------------

for x, conf in ((A, 0.95), (B, 0.99), (S2a, 0.9), (WIDE1, 0.5)):
    m = float(fmean(x))
    half = float(stats.t.ppf(0.5 + conf / 2, len(x) - 1)) * sqrt_fr(fvar(x) / len(x))
    CASES.append(("test.ci_mean", [x, conf], [m - half, m + half], 1e-12 * max(1, abs(m))))
CASES.append(("test.ci_mean", [[4, 4, 4], 0.95], [4.0, 4.0], 0.0))   # zero spread: zero width
ERRORS += [("test.ci_mean", [A, 1.0], "DOMAIN"), ("test.ci_mean", [A, 0.0], "DOMAIN"), ("test.ci_mean", [[1], 0.9], "SHAPE")]

for a, b, conf in ((A, B, 0.95), (B, C, 0.9), (S2a, S2b, 0.99), (T1, T2, 0.8)):
    d = float(fmean(a) - fmean(b))
    se = sqrt_fr(fvar(a) / len(a) + fvar(b) / len(b))
    half = float(stats.t.ppf(0.5 + conf / 2, welch_df(a, b))) * se
    CASES.append(("test.ci_mean_diff", [a, b, conf], [d - half, d + half], 1e-11 * max(1, abs(d))))
ERRORS += [("test.ci_mean_diff", [[1, 1], [2, 2], 0.95], "DEGENERATE"), ("test.ci_mean_diff", [A, B, 1.5], "DOMAIN"),
           ("test.ci_mean_diff", [A, B], "ARG")]

for k, n, conf in ([7, 20, 0.95], [0, 10, 0.95], [10, 10, 0.9], [1, 1000, 0.99], [50, 100, 0.5]):
    lo, hi = proportion_confint(k, n, alpha=1 - conf, method="wilson")
    CASES.append(("test.ci_proportion", [k, n, conf], [float(lo), float(hi)], 1e-12))
ERRORS += [("test.ci_proportion", [3, 2, 0.95], "DOMAIN"), ("test.ci_proportion", [0, 0, 0.95], "DOMAIN"),
           ("test.ci_proportion", [1, 10, 1.0], "DOMAIN")]

for x, conf in ((A, 0.95), (B, 0.9), (S2a, 0.99), (T2, 0.8)):
    df = len(x) - 1
    s2 = float(fvar(x))
    lo = df * s2 / float(stats.chi2.isf((1 - conf) / 2, df))
    hi = df * s2 / float(stats.chi2.ppf((1 - conf) / 2, df))
    CASES.append(("test.ci_variance", [x, conf], [lo, hi], 1e-10 * hi))
ERRORS += [("test.ci_variance", [[1], 0.95], "SHAPE"), ("test.ci_variance", [A, 0.0], "DOMAIN")]


def nz(p):
    return float(stats.norm.ppf(p))


for eff, sd, alpha, power in ([0.5, 1.0, 0.05, 0.8], [2.0, 10.0, 0.01, 0.9], [-1.5, 3.0, 0.05, 0.95], [0.1, 1.0, 0.1, 0.5]):
    raw = ((nz(1 - alpha / 2) + nz(power)) * sd / eff) ** 2
    assert abs(raw - round(raw)) > 1e-6
    CASES.append(("test.sample_size_mean", [eff, sd, alpha, power], float(math.ceil(raw)), 0.0))
ERRORS += [("test.sample_size_mean", [0, 1, 0.05, 0.8], "DOMAIN"), ("test.sample_size_mean", [1, 0, 0.05, 0.8], "DOMAIN"),
           ("test.sample_size_mean", [1, 1, 0.0, 0.8], "DOMAIN"), ("test.sample_size_mean", [1, 1, 0.05, 1.0], "DOMAIN")]

for p1, p2_, alpha, power in ([0.6, 0.5, 0.05, 0.8], [0.1, 0.2, 0.05, 0.9], [0.95, 0.5, 0.01, 0.8], [0.3, 0.32, 0.05, 0.8]):
    pbar = (p1 + p2_) / 2
    num = nz(1 - alpha / 2) * math.sqrt(2 * pbar * (1 - pbar)) + nz(power) * math.sqrt(p1 * (1 - p1) + p2_ * (1 - p2_))
    raw = (num / (p1 - p2_)) ** 2
    assert abs(raw - round(raw)) > 1e-6
    CASES.append(("test.sample_size_proportion", [p1, p2_, alpha, power], float(math.ceil(raw)), 0.0))
ERRORS += [("test.sample_size_proportion", [0.5, 0.5, 0.05, 0.8], "DOMAIN"),
           ("test.sample_size_proportion", [1.5, 0.5, 0.05, 0.8], "DOMAIN")]

for n, eff, alpha in ([30, 0.5, 0.05], [10, 0.2, 0.01], [2, 1.0, 0.05], [100, 0.0, 0.05], [50, -0.4, 0.1]):
    crit = float(stats.t.isf(alpha / 2, n - 1))
    ncp = eff * math.sqrt(n)
    want = float(stats.norm.sf(crit - ncp) + stats.norm.sf(crit + ncp))
    CASES.append(("test.power_t", [n, eff, alpha], want, rel(want, 1e-11)))
ERRORS += [("test.power_t", [1, 0.5, 0.05], "SHAPE"), ("test.power_t", [10, 0.5, 1.0], "DOMAIN"),
           ("test.power_t", [10.5, 0.5, 0.05], "DOMAIN")]

# --------------------------------------------------------------------------
# multiplicity (multiplicity.rs) - statsmodels multipletests
# --------------------------------------------------------------------------

PSETS = [
    [0.01, 0.04, 0.03, 0.2, 0.5],
    [0.001, 0.008, 0.039, 0.041, 0.2, 0.7],
    [0.02, 0.02, 0.02, 0.02],
    [1e-20, 0.5],
    [0.9],
    [0.3, 0.0, 1.0, 0.04],
]
SM = {"bonferroni": "bonferroni", "sidak": "sidak", "holm": "holm", "hochberg": "simes-hochberg",
      "bh": "fdr_bh", "by": "fdr_by"}
for name, method in SM.items():
    for ps in PSETS:
        with np.errstate(all="ignore"):
            want = [float(v) for v in multipletests(ps, method=method)[1]]
        CASES.append((f"test.p_adjust_{name}", [ps], want, 1e-15 * 4))
# Sidak keeps relative accuracy at tiny p: 1 - (1 - 1e-20)^2 = 2e-20 - 1e-40
CASES.append(("test.p_adjust_sidak", [[1e-20, 0.5]], [2e-20, 0.75], 1e-35))
for name in SM:
    ERRORS += [(f"test.p_adjust_{name}", [[]], "EMPTY"), (f"test.p_adjust_{name}", [[0.1, 1.2]], "DOMAIN"),
               (f"test.p_adjust_{name}", [[0.1, -0.01]], "DOMAIN")]
ERRORS += [("test.p_adjust_bh", [0.1], "TYPE"), ("test.p_adjust_holm", [[0.1], [0.2]], "ARG")]


def fdr_thr(ps, q):
    s = sorted(ps)
    m = len(s)
    thr = 0.0
    for i, v in enumerate(s):
        if F(v) <= Fr(i + 1) * F(q) / m:
            thr = v
    return thr


for ps, q in (([0.01, 0.04, 0.03, 0.2, 0.5], 0.05), ([0.001, 0.008, 0.039, 0.041, 0.2, 0.7], 0.05),
              ([0.9, 0.95], 0.05), ([0.04, 0.01, 0.03], 0.1), ([0.0, 0.3], 0.01)):
    CASES.append(("test.fdr_threshold", [ps, q], fdr_thr(ps, q), 0.0))
ERRORS += [("test.fdr_threshold", [[0.01], 1.0], "DOMAIN"), ("test.fdr_threshold", [[0.01], 0.0], "DOMAIN"),
           ("test.fdr_threshold", [[], 0.05], "EMPTY")]


def pairwise_ref(groups, welch):
    k = len(groups)
    n = sum(map(len, groups))
    msw = sum(fss(g) for g in groups) / (n - k)
    out = []
    for i in range(k):
        for j in range(i + 1, k):
            a, b = groups[i], groups[j]
            diff = fmean(a) - fmean(b)
            if welch:
                se2, df = fvar(a) / len(a) + fvar(b) / len(b), welch_df(a, b)
            else:
                se2, df = msw * (Fr(1, len(a)) + Fr(1, len(b))), float(n - k)
            t = ratio_sqrt(diff, se2)
            out.append({"i": i, "j": j, "diff": float(diff), "t": t, "df": df, "p": p2(t, df)})
    return out


for groups in (G3, [S2a, S2b], [T1, T2, [0, 1, 1, 2]]):
    for op, welch in (("test.pairwise_t", False), ("test.pairwise_welch", True)):
        CASES.append((op, [groups], pairwise_ref(groups, welch), 1e-11))
ERRORS += [("test.pairwise_t", [[[1, 2, 3]]], "SHAPE"), ("test.pairwise_t", [[[1, 1], [2, 2]]], "DEGENERATE"),
           ("test.pairwise_welch", [[[1, 1], [2, 2]]], "DEGENERATE"), ("test.pairwise_welch", [[[1, 2], [3]]], "SHAPE")]

# --------------------------------------------------------------------------
# effect sizes
# --------------------------------------------------------------------------

for a, b in ((A, B), (B, C), (S2a, S2b), (T1, T2)):
    d = cohen_d_ref(a, b)
    n = len(a) + len(b)
    g = d * (1 - 3 / (4 * n - 9))
    CASES.append(("test.hedges_g", [a, b], g, rel(g, 1e-13)))
    gd = ratio_sqrt(fmean(a) - fmean(b), fvar(b))
    CASES.append(("test.glass_delta", [a, b], gd, rel(gd, 1e-13)))
ERRORS += [("test.hedges_g", [[1, 1], [2, 2]], "DEGENERATE"), ("test.hedges_g", [[1], [2, 3]], "SHAPE"),
           ("test.glass_delta", [[1, 2], [3, 3]], "DEGENERATE"), ("test.glass_delta", [[1, 2], [3]], "SHAPE")]


def explained(groups):
    k, n = len(groups), sum(map(len, groups))
    grand = sum(sum(map(FB, g), Fr(0)) for g in groups) / n
    ssb = sum(len(g) * (fmean(g) - grand) ** 2 for g in groups)
    ssw = sum(fss(g) for g in groups)
    sst = ssb + ssw
    msw = ssw / (n - k)
    eta = ssb / sst
    return float(eta), float((ssb - (k - 1) * msw) / (sst + msw)), sqrt_fr(eta / (1 - eta))


for groups in (G3, [S2a, S2b], [T1, T2], [[1, 2, 3], [1, 2, 3]], [[1, 2, 3], [2, 3, 4], [1, 3, 2]]):
    eta, omega, cf = explained(groups)
    CASES += [("test.eta_squared", [groups], eta, 1e-14), ("test.omega_squared", [groups], omega, 1e-14),
              ("test.cohen_f", [groups], cf, 1e-14)]
ERRORS += [("test.eta_squared", [[[1, 1], [1, 1]]], "DEGENERATE"), ("test.omega_squared", [[[1, 2]]], "SHAPE"),
           ("test.cohen_f", [[[1, 1], [2, 2]]], "DEGENERATE"),   # eta = 1
           ("test.cohen_f", [[[1, 2], [3]]], "SHAPE")]

for tab in ([[10, 20], [30, 40]], [[12, 5, 9], [7, 15, 4]], [[1, 2, 3], [4, 5, 6], [7, 8, 10]], [[5, 0], [0, 5]]):
    t = np.array(tab, int)
    want = float(stats.contingency.association(t, method="cramer", correction=False))
    CASES.append(("test.cramers_v", [tab], want, 1e-13))
ERRORS += [("test.cramers_v", [[[1, 2]]], "SHAPE"), ("test.cramers_v", [[[0, 2], [0, 4]]], "DEGENERATE"),
           ("test.cramers_v", [[[1, -2], [3, 4]]], "DOMAIN")]

for tab in ([10, 20, 30, 40], [12, 5, 7, 15], [5, 0, 0, 5], [0, 5, 5, 0], [3, 3, 3, 3]):
    a, b, c, d = map(Fr, tab)
    want = ratio_sqrt(a * d - b * c, (a + b) * (c + d) * (a + c) * (b + d))
    CASES.append(("test.phi_coefficient", tab, want, 1e-15))
ERRORS += [("test.phi_coefficient", [0, 0, 1, 2], "DEGENERATE"), ("test.phi_coefficient", [1, 2, 3, -4], "DOMAIN")]


def cohen_w_ref(o, e):
    so, se = sum(map(F, o)), sum(map(F, e))
    return sqrt_fr(sum((F(x) / so - F(y) / se) ** 2 / (F(y) / se) for x, y in zip(o, e)))


for o, e in (([10, 20, 30], [20, 20, 20]), ([0.2, 0.3, 0.5], [0.25, 0.25, 0.5]), ([5, 5], [50, 50]), ([30, 10], [1, 3])):
    CASES.append(("test.cohen_w", [o, e], cohen_w_ref(o, e), 1e-15))
ERRORS += [("test.cohen_w", [[1, 2], [1, 0]], "DEGENERATE"), ("test.cohen_w", [[0, 0], [1, 1]], "DEGENERATE"),
           ("test.cohen_w", [[1, 2], [1]], "SHAPE"), ("test.cohen_w", [[1, -2], [1, 1]], "DOMAIN")]

for p1, p2_ in ([0.6, 0.5], [0.5, 0.6], [1.0, 0.0], [0.25, 0.25], [0.01, 0.2]):
    want = float(2 * mpmath.asin(mpmath.sqrt(mpf(F(p1)))) - 2 * mpmath.asin(mpmath.sqrt(mpf(F(p2_)))))
    CASES.append(("test.cohen_h", [p1, p2_], want, 1e-15))
ERRORS += [("test.cohen_h", [1.1, 0.5], "DOMAIN"), ("test.cohen_h", [0.5], "ARG")]


def rank_biserial_ref(a, b):
    _, u1, _, _ = mwu_ref(a, b)
    return 2 * u1 / (len(a) * len(b)) - 1


def cliffs_ref(a, b):
    g = sum(1 for x in a for y in b if x > y)
    l_ = sum(1 for x in a for y in b if x < y)
    return float(Fr(g - l_, len(a) * len(b)))


for a, b in ((A, B), (B, C), (T1, T2), ([1, 2], [1, 2]), ([5, 6, 7], [1, 2])):
    CASES.append(("test.rank_biserial", [a, b], rank_biserial_ref(a, b), 1e-15))
    CASES.append(("test.cliffs_delta", [a, b], cliffs_ref(a, b), 1e-15))
ERRORS += [("test.rank_biserial", [[1], [2, 3]], "SHAPE"), ("test.cliffs_delta", [[1, 2], [3]], "SHAPE")]


def ratio_ci_ref(tab, conf, odds):
    a, b, c, d = map(float, tab)
    z = float(stats.norm.ppf(0.5 + conf / 2))
    if odds:
        pt, se = math.log(a * d / (b * c)), math.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    else:
        pt, se = math.log((a / (a + b)) / (c / (c + d))), math.sqrt(1 / a - 1 / (a + b) + 1 / c - 1 / (c + d))
    return [math.exp(pt - z * se), math.exp(pt + z * se)]


for tab, conf in (([12, 5, 7, 15], 0.95), ([30, 70, 10, 90], 0.9), ([1, 1, 1, 1], 0.95), ([200, 3, 150, 9], 0.99)):
    lo, hi = ratio_ci_ref(tab, conf, True)
    CASES.append(("test.odds_ratio_ci", tab + [conf], [lo, hi], 1e-12 * hi))
    lo, hi = ratio_ci_ref(tab, conf, False)
    r = stats.contingency.relative_risk(tab[0], tab[0] + tab[1], tab[2], tab[2] + tab[3])
    ci = r.confidence_interval(conf)
    assert abs(ci.low - lo) <= 1e-9 * hi and abs(ci.high - hi) <= 1e-9 * hi
    CASES.append(("test.risk_ratio_ci", tab + [conf], [lo, hi], 1e-12 * hi))
    a, b, c, d = map(Fr, tab)
    CASES.append(("test.risk_ratio", tab, float((a / (a + b)) / (c / (c + d))), 1e-15 * 10))
CASES.append(("test.risk_ratio", [0, 5, 3, 4], 0.0, 0.0))
ERRORS += [
    ("test.odds_ratio_ci", [0, 5, 3, 4, 0.95], "DEGENERATE"),
    ("test.odds_ratio_ci", [1, 5, 3, 4, 1.0], "DOMAIN"),
    ("test.odds_ratio_ci", [1, 5, 3, 4], "ARG"),
    ("test.risk_ratio_ci", [1, 5, 3, 0, 0.95], "DEGENERATE"),
    ("test.risk_ratio", [1, 5, 0, 4], "DEGENERATE"),
    ("test.risk_ratio", [0, 0, 1, 4], "DEGENERATE"),
    ("test.risk_ratio", [1, -5, 1, 4], "DOMAIN"),
]

# --------------------------------------------------------------------------
# regression: v1.0 line fit (advanced_stats.rs), exact rational references
# --------------------------------------------------------------------------


def line_fit(x, y):
    X, Y = [FB(v) for v in x], [FB(v) for v in y]
    n = len(X)
    mx, my = sum(X) / n, sum(Y) / n
    sxx = sum((a - mx) ** 2 for a in X)
    sxy = sum((a - mx) * (b - my) for a, b in zip(X, Y))
    syy = sum((b - my) ** 2 for b in Y)
    slope = sxy / sxx
    icpt = my - slope * mx
    res = [b - (slope * a + icpt) for a, b in zip(X, Y)]
    sse = sum(e * e for e in res)
    r2 = Fr(1) if syy == 0 else sxy * sxy / (sxx * syy)
    return {"slope": slope, "intercept": icpt, "r2": r2, "res": res, "sse": sse, "n": n, "sxx": sxx, "mx": mx}


RX = [1, 2, 3, 4, 5, 6]
RY = [2.1, 3.9, 6.2, 7.8, 10.1, 12.2]
LINES = [
    (RX, RY),
    ([1, 2, 3, 4], [2, 4, 5, 8]),                          # the KNOWN_ISSUES example
    ([0.5, 1.5, 4.0, 2.5, 3.0], [1.0, -2.0, 0.5, 3.0, 2.0]),
    ([1, 2, 3], [5, 5, 5]),                                 # constant y: r2 = 1
    ([1e9, 1e9 + 1, 1e9 + 2, 1e9 + 3], [1, 3.5, 5, 7.25]),  # large offset
    ([-3, -1, 0, 2, 7], [9, 1, 0, 4, 49]),                  # curved
]
for x, y in LINES:
    L = line_fit(x, y)
    s, i, r2 = float(L["slope"]), float(L["intercept"]), float(L["r2"])
    n = L["n"]
    ts, ti = max(rel(s, 1e-12), 1e-12), max(rel(i, 1e-12), 1e-12)
    CASES += [
        ("reg.linear_slope", [x, y], s, ts),
        ("reg.linear_intercept", [x, y], i, ti),
        ("reg.linear_r2", [x, y], r2, 1e-12),
        ("reg.linear", [x, y], {"slope": s, "intercept": i, "r2": r2}, max(ts, ti)),
    ]
    sse = L["sse"]
    abs_tol = 1e-12 * max(1, max(abs(float(v)) for v in y))
    if x[0] >= 1e9:
        continue   # residual statistics at a 1e9 offset: KNOWN_DEFECTS
    CASES += [
        ("reg.residuals", [x, y], [float(e) for e in L["res"]], abs_tol),
        ("reg.sse", [x, y], float(sse), max(rel(float(sse), 1e-10), abs_tol ** 2 * n)),
        ("reg.mse", [x, y], float(sse / n), max(rel(float(sse / n), 1e-10), abs_tol ** 2)),
        ("reg.rmse", [x, y], sqrt_fr(sse / n), max(rel(sqrt_fr(sse / n), 1e-10), abs_tol)),
        ("reg.mae", [x, y], float(sum(abs(e) for e in L["res"]) / n), max(1e-12, abs_tol)),
        ("reg.standard_error", [x, y], sqrt_fr(sse / (n - 2)), max(rel(sqrt_fr(sse / (n - 2)), 1e-10), abs_tol)),
    ]
# Since v2.3 the alias means the error between two lists (stat.mae): mean |a - p| = 2.25.
# Before, it ran reg.mae (the mean |residual| of a fitted line, 0.35).
CASES.append(("mae", [[1, 2, 3, 4], [2, 4, 5, 8]], 2.25, 0))
CASES.append(("reg.mae", [[1, 2, 3, 4], [2, 4, 5, 8]], 0.35, 1e-15))
ERRORS += [
    ("reg.linear_slope", [[2, 2, 2], [1, 2, 3]], "DOMAIN"),     # constant x
    ("reg.linear", [[1, 2, 3], [1, 2]], "SHAPE"),
    ("reg.linear_intercept", [[], []], "SHAPE"),
    ("reg.linear_r2", [[1, 2]], "ARG"),
    ("reg.residuals", [[5, 5], [1, 2]], "DOMAIN"),
    ("reg.sse", [[1, 2, 3], [1, 2]], "SHAPE"),
    ("reg.mse", [[3, 3, 3], [1, 2, 3]], "DOMAIN"),
    ("reg.rmse", [[1, "a"], [1, 2]], "TYPE"),
    ("reg.mae", [[1, 1], [1, 2]], "DOMAIN"),
    ("reg.standard_error", [[1, 2], [3, 4]], "EMPTY"),        # needs 3 points
    ("reg.standard_error", [[1, 1, 1], [3, 4, 5]], "DOMAIN"),
]

for x, y in (([1, 2, 3], [2, 4, 6.5]), ([-1, 0.5, 2, 4], [1, 1, 1, 1]), ([0, 3], [7, 2]), ([1e9, 2e9], [3, 5])):
    X, Y = [FB(v) for v in x], [FB(v) for v in y]
    want = float(sum(a * b for a, b in zip(X, Y)) / sum(a * a for a in X))
    CASES.append(("reg.origin_slope", [x, y], want, rel(want, 1e-14)))
ERRORS += [("reg.origin_slope", [[0, 0], [1, 2]], "DOMAIN"), ("reg.origin_slope", [[1], [1, 2]], "SHAPE")]

CASES += [
    ("reg.predict", [2, 3, 5], 13.0, 0.0),
    ("reg.predict", [0.5, -1, [0, 2, 4]], [-1.0, 0.0, 1.0], 0.0),
    ("reg.predict", [-1.5, 1e9, 2], 1e9 - 3, 0.0),
    ("reg.predict", [2.0, -1999999999.0, 1e9 + 1], 3.0, 0.0),
    ("reg.predict", [1, 1, []], [], 0.0),
]
ERRORS += [("reg.predict", [1, 2], "ARG"), ("reg.predict", ["1", 2, 3], "TYPE"), ("reg.predict", [1, 2, [1, "a"]], "TYPE")]


def wls_ref(x, y, w):
    X, Y, W = [FB(v) for v in x], [FB(v) for v in y], [FB(v) for v in w]
    sw = sum(W)
    mx = sum(a * b for a, b in zip(X, W)) / sw
    my = sum(a * b for a, b in zip(Y, W)) / sw
    sxx = sum(c * (a - mx) ** 2 for a, c in zip(X, W))
    sxy = sum(c * (a - mx) * (b - my) for a, b, c in zip(X, Y, W))
    s = sxy / sxx
    return float(s), float(my - s * mx)


for x, y, w in ((RX, RY, [1, 2, 1, 2, 1, 2]), ([1, 2, 3, 4], [2, 4, 5, 8], [1, 1, 1, 1]),
                ([0, 1, 2, 3, 4], [1, 3, 2, 5, 4], [0.1, 0.5, 2.0, 0.0, 3.0]), ([1e9, 1e9 + 1, 1e9 + 2], [1, 2, 4], [1, 2, 3])):
    s, i = wls_ref(x, y, w)
    fit = sm.WLS(np.array(y, float), sm.add_constant(np.array(x, float) - x[0]), weights=np.array(w, float)).fit()
    assert abs(fit.params[1] - s) <= 1e-8 * max(1, abs(s))
    ti = max(rel(i, 1e-12), 1e-12)
    CASES.append(("reg.weighted_linear", [x, y, w], {"slope": s, "intercept": i}, max(ti, rel(s, 1e-12))))
ERRORS += [
    ("reg.weighted_linear", [[1, 2, 3], [1, 2, 4], [0, 0, 0]], "DIV0"),
    ("reg.weighted_linear", [[1, 2, 3], [1, 2, 4], [1, 0, 0]], "DOMAIN"),   # one point carries all the weight
    ("reg.weighted_linear", [[1, 2, 3], [1, 2, 4], [1, -1, 1]], "DOMAIN"),
    ("reg.weighted_linear", [[1, 2, 3], [1, 2, 4], [1, 1]], "SHAPE"),
    ("reg.weighted_linear", [[1, 2, 3], [1, 2, 4]], "ARG"),
]

# --------------------------------------------------------------------------
# regression inference (inference.rs)
# --------------------------------------------------------------------------


def lstsq_exact(design, y):
    """Normal equations solved in exact rationals (the least-squares definition)."""
    D = [[FB(v) for v in r] for r in design]
    Y = [FB(v) for v in y]
    k = len(D[0])
    M = [[sum(r[i] * r[j] for r in D) for j in range(k)] + [sum(r[i] * t for r, t in zip(D, Y))] for i in range(k)]
    for c in range(k):
        p = next(r for r in range(c, k) if M[r][c] != 0)
        M[c], M[p] = M[p], M[c]
        for r in range(k):
            if r != c and M[r][c] != 0:
                f = M[r][c] / M[c][c]
                M[r] = [a - f * b for a, b in zip(M[r], M[c])]
    return [M[i][k] / M[i][i] for i in range(k)]


def multiple_ref(X, y):
    design = [[1] + list(r) for r in X]
    coef = lstsq_exact(design, y)
    Y = [FB(v) for v in y]
    yhat = [sum(FB(a) * b for a, b in zip(r, coef)) for r in design]
    my = sum(Y) / len(Y)
    sst = sum((v - my) ** 2 for v in Y)
    sse = sum((a - b) ** 2 for a, b in zip(Y, yhat))
    n, k = len(y), len(X[0])
    r2 = 1 - sse / sst
    return {"intercept": float(coef[0]), "coefficients": [float(c) for c in coef[1:]], "r2": float(r2),
            "adjusted_r2": float(1 - (1 - r2) * Fr(n - 1, n - k - 1)), "sse": float(sse),
            "n": float(n), "predictors": float(k)}


MX = [[1, 2.0], [2, 1.5], [3, 3.5], [4, 2.0], [5, 4.5], [6, 3.0], [7, 5.5]]
MY = [3.1, 3.9, 7.2, 6.8, 10.1, 9.0, 13.2]
for X, y, tol in ((MX, MY, 1e-11), ([[1], [2], [3]], [1, 2, 4], 1e-13),
                  ([[0, 0, 1], [1, 0, 0], [0, 1, 0], [1, 1, 1], [2, 1, 0], [0, 2, 1]], [1, 2, 3, 4.5, 6, 2], 1e-11),
                  ([[1, 1], [2, 4], [3, 9], [4, 16]], [2, 5, 10, 17], 1e-10)):          # exact fit y = 1 + x^2
    want = multiple_ref(X, y)
    fit = sm.OLS(np.array(y, float), sm.add_constant(np.array(X, float))).fit()
    assert abs(fit.rsquared - want["r2"]) <= 1e-8
    CASES.append(("reg.multiple", [X, y], want, tol))
ERRORS += [
    ("reg.multiple", [[[1, 2], [2, 4], [3, 6], [4, 8]], [1, 2, 3, 5]], "SINGULAR"),   # exactly collinear
    ("reg.multiple", [[[1], [2]], [1, 2]], "SHAPE"),                                  # n <= k + 1
    ("reg.multiple", [[[1, 2], [2]], [1, 2]], "SHAPE"),
    ("reg.multiple", [[[1], [2], [3]], [1, 2]], "SHAPE"),
    ("reg.multiple", [[[1], [2], [3]], [5, 5, 5]], "DEGENERATE"),                      # constant y: r2 undefined
    ("reg.multiple", [[], []], "EMPTY"),
]


def ols_line(x, y):
    L = line_fit(x, y)
    n = L["n"]
    s2 = L["sse"] / (n - 2)
    se2 = s2 / L["sxx"]
    ise2 = s2 * (Fr(1, n) + L["mx"] ** 2 / L["sxx"])
    return L, s2, se2, ise2


REG_SETS = [
    (RX, RY),
    ([0.5, 1.5, 4.0, 2.5, 3.0], [1.0, -2.0, 0.5, 3.0, 2.0]),
    ([1, 2, 3], [1, 3, 2]),
    (list(range(1, 41)), [2 * i + (0.3 if i % 2 else -0.3) for i in range(1, 41)]),   # tiny slope p
]
for x, y in REG_SETS:
    L, s2, se2, ise2 = ols_line(x, y)
    n = L["n"]
    slope = L["slope"]
    se = sqrt_fr(se2)
    t = ratio_sqrt(slope, se2)
    lr = stats.linregress(x, y)
    assert abs(lr.stderr - se) <= 1e-7 * se
    CASES.append(("reg.slope_se", [x, y], se, rel(se, 1e-10)))
    ise = sqrt_fr(ise2)
    CASES.append(("reg.intercept_se", [x, y], ise, rel(ise, 1e-10)))
    CASES.append(("reg.slope_t", [x, y], t, rel(t, 1e-10)))
    p = p2(t, n - 2)
    CASES.append(("reg.slope_p", [x, y], p, rel(p, 1e-9)))
    for conf in (0.95, 0.8):
        half = float(stats.t.ppf(0.5 + conf / 2, n - 2)) * se
        CASES.append(("reg.slope_ci", [x, y, conf], [float(slope) - half, float(slope) + half], 1e-10 * max(1, abs(float(slope)))))
    fstat = float(slope * slope / se2)
    CASES.append(("reg.f_test", [x, y], {"f": fstat, "df1": 1.0, "df2": float(n - 2)}, rel(fstat, 1e-10)))
    CASES.append(("reg.f_test", [x, y], {"p": float(f_sf(slope * slope / se2, 1, n - 2))}, rel(p, 1e-9)))
for op in ("reg.slope_se", "reg.intercept_se", "reg.slope_t", "reg.slope_p", "reg.f_test"):
    ERRORS += [(op, [[1, 2], [1, 2]], "SHAPE"), (op, [[3, 3, 3], [1, 2, 3]], "DEGENERATE"),
               (op, [[1, 2, 3], [1, 2]], "SHAPE")]
ERRORS += [("reg.slope_t", [[1, 2, 3], [2, 4, 6]], "DEGENERATE"),   # perfect fit: se = 0
           ("reg.slope_p", [[1, 2, 3], [2, 4, 6]], "DEGENERATE"),
           ("reg.f_test", [[1, 2, 3], [2, 4, 6]], "DEGENERATE"),
           ("reg.slope_ci", [RX, RY, 1.0], "DOMAIN"), ("reg.slope_ci", [RX, RY], "ARG")]
CASES.append(("reg.slope_se", [[1, 2, 3], [2, 4, 6]], 0.0, 0.0))   # perfect fit: zero standard error


def ic_ref(y, yhat, k):
    """statsmodels' llf / aic / bic for an OLS fit with k predictors + intercept."""
    n = len(y)
    sse = float(sum((FB(a) - FB(b)) ** 2 for a, b in zip(y, yhat)))
    llf = -n / 2 * (math.log(2 * math.pi * sse / n) + 1)
    return 2 * (k + 1) - 2 * llf, (k + 1) * math.log(n) - 2 * llf


for X, y in ((MX, MY), ([[v] for v in RX], RY), ([[1], [2], [3], [4], [5]], [1.2, 1.9, 3.2, 3.8, 5.3])):
    fit = sm.OLS(np.array(y, float), sm.add_constant(np.array(X, float))).fit()
    k = len(X[0])
    yhat = [float(v) for v in fit.fittedvalues]
    aic, bic = ic_ref(y, yhat, k)
    assert abs(aic - fit.aic) <= 1e-9 * abs(aic) and abs(bic - fit.bic) <= 1e-9 * abs(bic)
    CASES += [("reg.aic", [y, yhat, k], aic, rel(aic, 1e-12) + 1e-12), ("reg.bic", [y, yhat, k], bic, rel(bic, 1e-12) + 1e-12)]
    Y = [FB(v) for v in y]
    my = sum(Y) / len(Y)
    r2 = 1 - sum((a - FB(b)) ** 2 for a, b in zip(Y, yhat)) / sum((v - my) ** 2 for v in Y)
    adj = float(1 - (1 - r2) * Fr(len(y) - 1, len(y) - k - 1))
    assert abs(adj - fit.rsquared_adj) <= 1e-9
    CASES.append(("reg.adjusted_r2", [y, yhat, k], adj, 1e-13))
CASES.append(("reg.adjusted_r2", [[1, 2, 3, 4], [1, 2, 3, 4], 2], 1.0, 0.0))
CASES.append(("reg.adjusted_r2", [[1, 2, 3, 4], [2.5, 2.5, 2.5, 2.5], 1], float(1 - Fr(3, 2)), 1e-15))   # r2 = 0 -> negative
ERRORS += [
    ("reg.aic", [[1, 2, 3], [1, 2, 3], 1], "DEGENERATE"),   # SSE = 0: log likelihood unbounded
    ("reg.bic", [[1, 2, 3], [1, 2], 1], "SHAPE"),
    ("reg.aic", [[1, 2, 3], [1, 2, 3.5], 1.5], "DOMAIN"),
    ("reg.adjusted_r2", [[1, 2, 3], [1, 2, 3], 2], "SHAPE"),   # n <= k + 1
    ("reg.adjusted_r2", [[2, 2, 2, 2], [1, 2, 3, 4], 1], "DEGENERATE"),
]

for e in ([0.5, -0.3, 0.2, -0.6, 0.4], [1, 1, 1, 1], [1, -1, 1, -1, 1, -1], [0.0, 2.0], list(np.sin(np.arange(20)) * 0.3)):
    E = [FB(v) for v in e]
    want = float(sum((b - a) ** 2 for a, b in zip(E, E[1:])) / sum(v * v for v in E))
    assert abs(durbin_watson(np.array(e, float)) - want) <= 1e-12 * max(1, want)
    CASES.append(("reg.durbin_watson", [[float(v) for v in e]], want, 1e-14))
ERRORS += [("reg.durbin_watson", [[0, 0]], "DEGENERATE"), ("reg.durbin_watson", [[1]], "SHAPE"),
           ("reg.durbin_watson", [[1, 2], [3]], "ARG")]

for x, y, deg, tol in (([0, 1, 2, 3, 4], [1, 3, 11, 31, 69], 3, 1e-9),           # exact cubic 1 + x + x^3
                       (RX, RY, 1, 1e-12), (RX, RY, 2, 1e-11),
                       ([0.1, 0.2, 0.3, 0.4, 0.5], [1, 4, 9, 16, 25], 2, 1e-8),
                       ([-2, -1, 0, 1, 2, 3], [5, 1.5, 0.2, 1.1, 4.8, 9.9], 0, 1e-14)):
    coef = [float(c) for c in reversed(lstsq_exact([[FB(v) ** p for p in range(deg + 1)] for v in x], y))]
    assert all(abs(a - b) <= 1e-6 * max(1, abs(b)) for a, b in zip(np.polyfit(x, y, deg), coef))
    CASES.append(("reg.polynomial", [x, y, deg], coef, tol * max(1, max(abs(c) for c in coef))))
ERRORS += [
    ("reg.polynomial", [[1, 2, 3], [1, 2, 3], 2], "SHAPE"),   # n <= degree + 1
    ("reg.polynomial", [list(range(20)), list(range(20)), 13], "LIMIT"),
    ("reg.polynomial", [[1, 2, 3, 4], [1, 2, 3], 1], "SHAPE"),
    ("reg.polynomial", [[1, 2, 3, 4], [1, 2, 3, 4], 1.5], "DOMAIN"),
    ("reg.polynomial", [[2, 2, 2, 2], [1, 2, 3, 4], 1], "SINGULAR"),
]

for x, y in ((RX, RY), ([1, 2, 3, 4, 5], [5, 4, 3, 2, 1]), (T1, [3, 1, 4, 1, 5, 9, 2]), ([1, 2, 2, 3], [1, 3, 2, 2])):
    want = float(stats.kendalltau(x, y).statistic)
    CASES.append(("reg.kendall_tau", [x, y], want, 1e-14))
ERRORS += [("reg.kendall_tau", [[1, 1, 1], [1, 2, 3]], "DEGENERATE"), ("reg.kendall_tau", [[1, 2, 3], [1, 2]], "SHAPE")]

for x, y in (([0, 1, 2, 3], [3 * math.exp(0.5 * v) for v in [0, 1, 2, 3]]), (RX, RY), ([-1, 0, 1, 2], [0.5, 1.1, 1.9, 4.2])):
    lr = stats.linregress(x, np.log(y))
    CASES.append(("reg.exponential", [x, y], {"a": math.exp(lr.intercept), "b": lr.slope}, 1e-12 * max(1, math.exp(lr.intercept))))
for x, y in (([1, 2, 4, 8], [2 * v ** 1.5 for v in [1, 2, 4, 8]]), (RX, RY), ([0.5, 1, 3, 10], [4, 2.2, 0.7, 0.2])):
    lr = stats.linregress(np.log(x), np.log(y))
    CASES.append(("reg.power", [x, y], {"a": math.exp(lr.intercept), "b": lr.slope}, 1e-12 * max(1, math.exp(lr.intercept))))
for x, y in (([1, math.e, math.e ** 2, math.e ** 3], [1, 3, 5, 7]), (RX, RY), ([0.1, 1, 10, 100], [-3, 0.2, 2.1, 5])):
    lr = stats.linregress(np.log(x), y)
    CASES.append(("reg.logarithmic", [x, y], {"a": lr.intercept, "b": lr.slope}, 1e-12 * max(1, abs(lr.intercept))))
ERRORS += [
    ("reg.exponential", [[1, 2, 3], [1, 0, 2]], "DOMAIN"),
    ("reg.power", [[1, -2, 3], [1, 1, 2]], "DOMAIN"),
    ("reg.power", [[1, 2, 3], [1, -1, 2]], "DOMAIN"),
    ("reg.logarithmic", [[0, 2, 3], [1, 1, 2]], "DOMAIN"),
    ("reg.exponential", [[1, 2], [1, 2]], "SHAPE"),               # needs 3 points
    ("reg.logarithmic", [[2, 2, 2], [1, 2, 3]], "DEGENERATE"),
]

for x, y in ((RX, RY), ([1, 2, 3, 4, 5, 6, 7], [1, 2, 3, 4, 5, 6, 100]), ([1, 1, 2, 3, 3], [2, 3, 5, 6, 9]),
             ([0, 1, 2, 3], [0, 1, 0, 1])):
    r = stats.theilslopes(y, x, method="separate")
    CASES.append(("reg.theil_sen", [x, y], {"slope": float(r.slope), "intercept": float(r.intercept)}, 1e-13))
ERRORS += [("reg.theil_sen", [[1, 1, 1], [1, 2, 3]], "DEGENERATE"), ("reg.theil_sen", [[1, 2, 3], [1, 2]], "SHAPE"),
           ("reg.theil_sen", [list(range(2001)), list(range(2001))], "LIMIT")]

# --------------------------------------------------------------------------
# properties
# --------------------------------------------------------------------------


def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else None


def prop_random_t_tests_match_scipy(run):
    """Random normal samples (sizes 2..40): every t statistic, Welch df and two-sided p agrees with scipy."""
    rng, out = random.Random(2301), []
    for _ in range(15):
        a = [round(rng.gauss(rng.uniform(-5, 5), rng.uniform(0.1, 3)), 6) for _ in range(rng.randint(2, 40))]
        b = [round(rng.gauss(rng.uniform(-5, 5), rng.uniform(0.1, 3)), 6) for _ in range(rng.randint(2, 40))]
        checks = [
            ("test.t_two_equal_test", stats.ttest_ind(a, b), None),
            ("test.t_welch_test", stats.ttest_ind(a, b, equal_var=False), welch_df(a, b)),
            ("test.t_one_sample_test", stats.ttest_1samp(a, 0.5), None),
        ]
        for op, ref, df in checks:
            args = [a, 0.5] if op == "test.t_one_sample_test" else [a, b]
            r = _ok(run, op, args)
            if r is None or abs(r["t"] - ref.statistic) > 1e-9 * max(1, abs(ref.statistic)) \
                    or abs(r["p"] - ref.pvalue) > 1e-8 * ref.pvalue + 1e-300 \
                    or (df is not None and abs(r["df"] - df) > 1e-9 * df):
                out.append(f"{op} {args}: {r} vs {ref}")
    return out


def prop_tails_consistent(run):
    """p_t / p_z: two-sided = 2 * min(one-sided(s), one-sided(-s)); one-sided(s) + one-sided(-s) = 1."""
    rng, out = random.Random(2302), []
    for _ in range(25):
        s, df = rng.uniform(-6, 6), rng.uniform(0.5, 60)
        for op, args in (("test.p_t", lambda tl, v: [v, df, tl]), ("test.p_z", lambda tl, v: [v, tl])):
            up, dn, two = _ok(run, op, args(1, s)), _ok(run, op, args(1, -s)), _ok(run, op, args(2, s))
            if None in (up, dn, two) or abs(up + dn - 1) > 1e-14 or abs(two - 2 * min(up, dn)) > 1e-13 * max(two, 1e-300) + 1e-16:
                out.append(f"{op} s={s} df={df}: {up} {dn} {two}")
    return out


def prop_identities(run):
    """t^2 = F: pooled t vs two-group ANOVA, slope t vs reg.f_test; antisymmetry of two-sample statistics."""
    rng, out = random.Random(2303), []
    for _ in range(10):
        a = [round(rng.uniform(0, 10), 3) for _ in range(rng.randint(3, 12))]
        b = [round(rng.uniform(0, 10), 3) for _ in range(rng.randint(3, 12))]
        t = _ok(run, "test.t_two_equal_test", [a, b])
        f = _ok(run, "test.anova_one_way", [[a, b]])
        if abs(t["t"] ** 2 - f["f"]) > 1e-10 * f["f"] or abs(t["p"] - f["p"]) > 1e-9 * f["p"]:
            out.append(f"t^2 != F for {a} {b}: {t} {f}")
        x = sorted(rng.uniform(0, 10) for _ in range(len(a)))
        st, ft = _ok(run, "reg.slope_t", [x, a]), _ok(run, "reg.f_test", [x, a])
        if abs(st ** 2 - ft["f"]) > 1e-10 * ft["f"]:
            out.append(f"slope_t^2 != f_test F: {st} {ft}")
        for op in ("test.t_welch", "test.cohen_d", "test.mean_diff", "test.cliffs_delta", "test.rank_biserial", "test.hedges_g"):
            u, v = _ok(run, op, [a, b]), _ok(run, op, [b, a])
            if u is None or v is None or abs(u + v) > 1e-12 * max(1, abs(u)):
                out.append(f"{op} not antisymmetric: {u} {v}")
    return out


def prop_adjustments_ordered(run):
    """Random p sets: raw <= BH <= Holm <= Bonferroni, BH <= BY, Hochberg <= Holm, Sidak <= Bonferroni,
    and fdr_threshold rejects exactly the set BH rejects."""
    rng, out = random.Random(2304), []
    for _ in range(20):
        p = [round(rng.random() ** 3, 8) for _ in range(rng.randint(1, 15))]
        adj = {m: _ok(run, f"test.p_adjust_{m}", [p]) for m in SM}
        e = 1e-15
        for i, raw in enumerate(p):
            if not (raw - e <= adj["bh"][i] <= adj["holm"][i] + e <= adj["bonferroni"][i] + 2 * e
                    and adj["bh"][i] <= adj["by"][i] + e and adj["hochberg"][i] <= adj["holm"][i] + e
                    and adj["sidak"][i] <= adj["bonferroni"][i] + e):
                out.append(f"order violated at {i} for {p}: {[adj[m][i] for m in SM]}")
        for q in (0.05, 0.2):
            thr = _ok(run, "test.fdr_threshold", [p, q])
            if any((v <= thr) != (adj["bh"][i] <= q + 1e-15) for i, v in enumerate(p)):
                out.append(f"fdr_threshold {thr} disagrees with BH at q={q} for {p}")
    return out


def prop_intervals(run):
    """CIs contain the point estimate, widen with confidence, and ci_mean matches the t-test inversion."""
    rng, out = random.Random(2305), []
    for _ in range(10):
        x = [round(rng.gauss(10, 2), 4) for _ in range(rng.randint(3, 25))]
        m = float(fmean(x))
        lo1, hi1 = _ok(run, "test.ci_mean", [x, 0.9])
        lo2, hi2 = _ok(run, "test.ci_mean", [x, 0.99])
        if not (lo2 < lo1 < m < hi1 < hi2):
            out.append(f"ci_mean nesting failed: {x}")
        p = _ok(run, "test.t_one_sample_test", [x, hi1])["p"]   # the boundary has p = 1 - conf
        if abs(p - 0.1) > 1e-9:
            out.append(f"ci_mean boundary p {p} != 0.1")
        k, n = rng.randint(0, 50), 50
        lo, hi = _ok(run, "test.ci_proportion", [k, n, 0.95])
        if not (0 <= lo <= k / n <= hi <= 1):
            out.append(f"ci_proportion {k}/{n}: {lo} {hi}")
    return out


def prop_regression_consistency(run):
    """Random lines: residuals sum to 0 and are orthogonal to x; mse = sse/n, rmse^2 = mse,
    standard_error^2 = sse/(n-2); reg.linear agrees with its components, reg.multiple and reg.polynomial(1);
    predict(slope, intercept, x) + residual = y."""
    rng, out = random.Random(2306), []
    for _ in range(10):
        n = rng.randint(3, 30)
        x = [round(rng.uniform(-50, 50), 3) for _ in range(n)]
        y = [round(1.7 * v - 4 + rng.gauss(0, 3), 3) for v in x]
        lin = _ok(run, "reg.linear", [x, y])
        res = _ok(run, "reg.residuals", [x, y])
        sse, mse, rmse, se = (_ok(run, op, [x, y]) for op in ("reg.sse", "reg.mse", "reg.rmse", "reg.standard_error"))
        scale = max(abs(v) for v in y)
        if abs(sum(res)) > 1e-10 * scale * n or abs(sum(a * b for a, b in zip(res, x))) > 1e-9 * scale * n * 50:
            out.append(f"residuals not orthogonal: {x} {y}")
        if abs(mse - sse / n) > 1e-12 * sse or abs(rmse ** 2 - mse) > 1e-12 * mse or abs(se ** 2 - sse / (n - 2)) > 1e-12 * sse:
            out.append(f"metric identities fail: {sse} {mse} {rmse} {se}")
        mult = _ok(run, "reg.multiple", [[[v] for v in x], y])
        poly = _ok(run, "reg.polynomial", [x, y, 1])
        if abs(mult["coefficients"][0] - lin["slope"]) > 1e-9 * max(1, abs(lin["slope"])) \
                or abs(poly[0] - lin["slope"]) > 1e-9 * max(1, abs(lin["slope"])) \
                or abs(mult["r2"] - lin["r2"]) > 1e-9:
            out.append(f"multiple / polynomial / linear disagree: {mult} {poly} {lin}")
        pred = _ok(run, "reg.predict", [lin["slope"], lin["intercept"], x])
        if any(abs(p + r - v) > 1e-9 * scale for p, r, v in zip(pred, res, y)):
            out.append("predict + residual != y")
        w = _ok(run, "reg.weighted_linear", [x, y, [1.0] * n])
        if abs(w["slope"] - lin["slope"]) > 1e-12 * max(1, abs(lin["slope"])):
            out.append(f"unit-weight WLS != OLS: {w} {lin}")
    return out


PROPERTIES = [prop_random_t_tests_match_scipy, prop_tails_consistent, prop_identities, prop_adjustments_ordered,
              prop_intervals, prop_regression_consistency]

# --------------------------------------------------------------------------
# confirmed defects (not in CASES)
# --------------------------------------------------------------------------

_KS_N = 2500
_KS_X = [float(stats.norm.ppf((i + 0.5) / _KS_N)) for i in range(_KS_N)]

# Found by this file, fixed in v2.3 (src/fixes_stats_v2.rs, src/dist_v2.rs, src/special_functions.rs)
# and now checked by verify/themes/stats_fixes.py. Kept as the record.
FIXED_IN_V2_3 = [
    ("reg.kendall_tau", [[1, 1, 2, 3], [1, 1, 2, 2]], ("ok", 0.7302967433402214), 0.8944271909999159,
     "inference.rs reg.kendall_tau: a pair tied in both x and y increments tx AND ty, and the denominator is "
     "sqrt((C+D+tx)(C+D+ty)); tau-b needs sqrt((n0-n1)(n0-n2)) = sqrt((C+D+ties_only_in_y)(C+D+ties_only_in_x)), "
     "so joint ties must be excluded from both factors (4/sqrt(30) instead of 4/sqrt(20); scipy.stats.kendalltau = 0.894)."),
    ("test.mann_whitney_u", [[1, 2, 3, 4], [1, 2, 3, 4]], ("ok", {"p": 0.8824201140755036, "z": 0.1479019945774904}),
     {"p": 1.0, "z": 0.0},
     "inference.rs mann_whitney: z = (u - mu + 0.5)/sigma with u = min(U1, U2) <= mu; when U1 = U2 = mu the "
     "continuity correction overshoots past 0 and p = 2*sf(0.5/sigma) < 1. The correction must be capped at |u - mu| "
     "(scipy: 0.5*sign(U - mu)), giving z = 0, p = 1."),
    ("test.wilcoxon_signed_rank", [[1, 2, 3, 4, 5], [2, 1, 4, 3, 5]], ("ok", {"p": 0.841480581121794, "z": 0.2}),
     {"p": 1.0, "z": 0.0},
     "inference.rs wilcoxon: same overshoot as Mann-Whitney: w = min(W+, W-) = n(n+1)/4 gives z = 0.5/sigma; "
     "scipy.stats.wilcoxon(method='approx', correction=True) gives z = 0, p = 1."),
    ("test.ks_normal", [_KS_X, 0.0, 1.0], ("ok", {"p": 0.867371332172721}), {"p": 1.0},
     "inference.rs ks_normal: the asymptotic Kolmogorov series 2*sum_{k=1..100} (-1)^(k-1) exp(-2 k^2 lambda^2) is "
     "truncated at 100 terms; for lambda = sqrt(n) D = 0.01 the terms have not decayed (exp(-2) at k = 100), so "
     "the alternating partial sum is wrong. kstwobign.sf(0.01) = 1.0. Small lambda (< ~0.04) needs the dual "
     "theta-function form sqrt(2 pi)/lambda sum exp(-(2k-1)^2 pi^2 / (8 lambda^2)) for the cdf."),
    ("test.p_t", [1.3, 1e6, 2], ("ok", 0.19360126850033577), float(2 * t_sf(1.3, 1e6)),
     "special_functions.rs beta_front: for min(a, b) < 1000 the log prefactor is lgamma(a+b) - lgamma(a) - lgamma(b) "
     "+ ...; with a = df/2 = 5e5, lgamma ~ 6e6 and the cancellation leaves ~1e-9 absolute error in the log, i.e. "
     "~1.6e-9 relative error in the p-value (scipy/mpmath agree to 1e-16). df <= 500 is accurate to 1e-11. "
     "Fix: compute ln B(a, b) - lgamma differences with a Stirling-tail / lgamma-ratio form when only one parameter is large."),
    ("test.p_f", [4.0, 1, 1e5], ("ok", 0.0455029634539162), float(f_sf(4.0, 1, 1e5)),
     "same cause as test.p_t at large df (beta_front lgamma cancellation, a = d2/2 = 5e4): relative error 7.9e-11."),
    ("reg.sse", [[1e9, 1e9 + 1, 1e9 + 2, 1e9 + 3], [1, 3.5, 5, 7.25]], ("ok", 0.16875008344652542), 0.16875,
     "advanced_stats.rs reg_metric (and reg_residuals, inference.rs simple_fit): residuals are formed as "
     "y - (slope*x + intercept) with slope*x ~ 2e9 and intercept ~ -2e9, so each residual carries ulp(2e9) ~ 2.4e-7 "
     "absolute error although slope (2.06) and intercept are themselves exact to 1e-16. SSE is off by 5e-7 relative; "
     "reg.mse/rmse/mae/residuals/standard_error inherit it. Fix: residual = (y - mean y) - slope*(x - mean x)."),
    ("reg.slope_se", [[1e9, 1e9 + 1, 1e9 + 2, 1e9 + 3, 1e9 + 4], [1, 3.5, 5, 7.25, 9.0]], ("ok", 0.08036373409106135),
     float(mpmath.sqrt(mpf(ols_line([1e9 + i for i in range(5)], [1, 3.5, 5, 7.25, 9.0])[2]))),
     "inference.rs simple_fit: same uncentred residual (b - (intercept + slope*a)) feeds s2, so slope_se is off by "
     "2.8e-7 relative; reg.intercept_se, slope_t, slope_p, slope_ci and f_test inherit it (f = 603.96808 vs 603.96774)."),
    ("reg.polynomial", [[1e9, 1e9 + 1, 1e9 + 2, 1e9 + 3], [1, 3, 5, 7], 1], ("err", "SINGULAR"), [2.0, -1999999999.0],
     "inference.rs least_squares: builds the raw normal equations X'X on the uncentred Vandermonde columns; with "
     "x ~ 1e9 the elimination pivot sum x^2 - (sum x)^2/n cancels to exactly 0 in double, so a perfectly "
     "conditioned line fit (reg.linear handles it) is refused as SINGULAR. Centre/scale x or use QR."),
    ("reg.multiple", [[[1e9], [1e9 + 1], [1e9 + 2], [1e9 + 3]], [1, 3, 5, 8]], ("err", "SINGULAR"),
     {"intercept": float(line_fit([1e9, 1e9 + 1, 1e9 + 2, 1e9 + 3], [1, 3, 5, 8])["intercept"]), "coefficients": [2.3]},
     "same cause as reg.polynomial: uncentred normal equations, pivot cancels to 0 for an offset of 1e9."),
    ("reg.multiple", [[[0.1, 0.3], [0.2, 0.6], [0.3, 0.9], [0.4, 1.2], [0.7, 2.1]], [1, 2, 3, 5, 4]],
     ("ok", {"coefficients": [-27.245283018867955, 10.811320754716988]}), ("err", "SINGULAR"),
     "inference.rs solve: the singularity test is an absolute |pivot| < 1e-300 on X'X; the second column is 3x the "
     "first up to binary rounding (cond(X) = 6e16, cond(X'X) ~ 4e33), so elimination returns arbitrary coefficients "
     "(the exact least-squares solution of these doubles is [3.05e16, -1.02e16]; any combination with 0.1*b1+0.3*b2 "
     "fixed fits equally well). The exactly collinear integer version returns SINGULAR; this one should too "
     "(relative pivot tolerance)."),
]
