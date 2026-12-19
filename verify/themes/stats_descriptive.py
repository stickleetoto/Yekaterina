"""Theme v2.3 Statistics - descriptive statistics, the 60 visible stat.* operations.

Implementations: src/engine.rs (sum, mean, min, max, count, variance, std,
median), src/stats.rs (product .. cv, the v1 table) and src/advanced_stats.rs
(trimmed_mean .. standardize_sample). Argument order is the registry_v15
parameter table (e.g. stat.quantile(values, q_fraction),
stat.mae(actual, predicted)).

Every expected value is computed here, never copied from the engine:
- means, variances, covariances, moments, Gini, pooled statistics in exact
  rational arithmetic (fractions.Fraction) on the exact binary value of each
  input, square roots and powers with mpmath at 50 digits, rounded once;
- quantiles from numpy.quantile(method="linear"), ranks from
  scipy.stats.rankdata, Spearman from scipy.stats.spearmanr, trimmed /
  winsorized means from scipy.stats.trim_mean / scipy.stats.mstats.winsorize,
  MAD from scipy.stats.median_abs_deviation, entropy from scipy.stats.entropy,
  mode ties from statistics.multimode.

Conventions found in the implementation (checked against the matching reference):
- stat.variance / stat.std / stat.covariance / stat.zscore / stat.cv /
  stat.skewness / stat.kurtosis / stat.outlier_z: POPULATION (ddof = 0).
  stat.sample_variance / sample_std / sample_covariance / stderr /
  standardize_sample / pooled_variance: SAMPLE (ddof = 1); n < 2 is EMPTY.
- Every variance is two-pass (mean first, then sum of squared deviations), so
  data such as 1e9 + small offsets are handled; a naive E[x^2] - E[x]^2 would
  not be (prop_cancellation proves the test data would break that formula).
- stat.percentile(values, p in 0..100), stat.quantile(values, q in 0..1), q1,
  q3, iqr, quartiles, five_number, outlier_iqr: Hyndman-Fan type 7 =
  numpy method="linear" (the only method; no method argument exists).
  five_number is [min, Q1, median, Q3, max] with type-7 quartiles, not Tukey
  hinges.
- stat.median: middle value / mean of the two middle values.
- stat.skewness: biased population g1 = m3 / m2^1.5 (scipy skew bias=True).
  stat.kurtosis: biased EXCESS g2 = m4 / m2^2 - 3 (scipy kurtosis fisher=True,
  bias=True). Zero spread (sd == 0.0 exactly, incl. length 1) is DOMAIN.
- stat.mode: most frequent value, ties -> the smallest tied value.
- stat.mad: MEAN absolute deviation around the mean (raw).
  stat.median_abs_deviation: median |x - median|, raw, unscaled
  (scipy scale=1.0, not the 1.4826 normal-consistent scale).
- stat.ranks: average ranks for ties (scipy rankdata method="average"), 1-based.
  stat.spearman = Pearson on those ranks.
- stat.trimmed_mean(values, pct per tail, 0 <= pct < 50): drops
  k = floor(pct/100 * n) from each end (= scipy trim_mean).
  stat.winsorized_mean(values, pct per tail): replaces the k lowest by x[k] and
  the k highest by x[n-k-1], same k (= scipy mstats.winsorize limits).
- stat.entropy: Shannon entropy of the value frequencies in BITS (base 2).
  stat.gini_impurity: 1 - sum p_i^2. stat.gini_coefficient: population Gini
  sum|xi-xj| / (2 n^2 mean), negatives DOMAIN, all-zero -> 0.
- stat.outlier_z(values, threshold = 3): |x - mean| / pop sd > threshold
  (strict); zero spread -> []. With the population sd no point of a list of
  n <= 10 can ever exceed 3 (Samuelson bound (n-1)/sqrt(n)); checked.
  stat.outlier_iqr: strict Tukey fences Q1 - 1.5 IQR, Q3 + 1.5 IQR; both
  outlier ops keep input order.
- stat.autocorr(values, lag >= 1 integer): Pearson correlation of x[:-lag]
  with x[lag:] (each slice with its own mean), NOT the classical ACF
  estimator with the overall mean and denominator; lag must be a JSON integer.
- stat.lag(values, k): drops the first k values (x[k:]); k > n is DOMAIN.
- stat.residuals = actual - predicted; stat.mape is in PERCENT, actual 0 is
  DIV0; mae/mse/rmse/sse are the plain (1/n) means / sum.
- stat.weighted_mean: sum(x w) / sum(w); negative weights accepted, sum 0 DIV0.
- stat.hmean: a zero value is DIV0 (statistics.harmonic_mean would return 0);
  negative values are NOT rejected (KNOWN_DEFECTS).
- stat.sum of [] is 0 (the engine returns -0.0, equal to 0), stat.product of
  [] is 1, stat.cumsum of [] is [].
- stat.ecdf(values, x) = #{v <= x} / n. stat.frequency returns [value, count]
  pairs in the order of the f64 bit pattern (ascending for non-negative
  values, negatives after positives in descending order); only the multiset
  is checked.
- Equality for mode / unique_count / frequency / entropy / gini_impurity /
  ranks is the f64 bit pattern, so 0.0 and -0.0 differ (KNOWN_DEFECTS).

Defects found (KNOWN_DEFECTS, not in CASES): naive summation and unscaled
squares overflow / underflow for representable results; non-finite list
elements are serialized as JSON null instead of an error; the zero-spread
guard is an exact sd == 0.0 test after an inexact mean, so constant
non-dyadic data give skewness -1, z-scores -1, ...; hmean accepts negative
values and loses tiny ones; -0.0 is a distinct category.
"""
from __future__ import annotations

import math
import random
import statistics
from collections import Counter
from fractions import Fraction

import mpmath
import numpy as np
from scipy import stats as sps

mpmath.mp.dps = 50
EPS = 2.0 ** -52
F = Fraction


# --------------------------------------------------------------------------- references

def ex(xs):
    return [F(x) for x in xs]


def emean(xs) -> Fraction:
    return sum(ex(xs), F(0)) / len(xs)


def evar(xs, ddof: int = 0) -> Fraction:
    m = emean(xs)
    return sum(((F(x) - m) ** 2 for x in xs), F(0)) / (len(xs) - ddof)


def ecov(xs, ys, ddof: int = 0) -> Fraction:
    mx, my = emean(xs), emean(ys)
    return sum(((F(a) - mx) * (F(b) - my) for a, b in zip(xs, ys)), F(0)) / (len(xs) - ddof)


def mp(q: Fraction):
    return mpmath.mpf(q.numerator) / q.denominator


def sqrtf(q: Fraction) -> float:
    return float(mpmath.sqrt(mp(q)))


def ref_std(xs, ddof=0) -> float:
    return sqrtf(evar(xs, ddof))


def ref_corr(xs, ys) -> float:
    return float(mp(ecov(xs, ys)) / mpmath.sqrt(mp(evar(xs)) * mp(evar(ys))))


def ref_skew(xs) -> float:
    m = emean(xs)
    m2 = sum(((F(x) - m) ** 2 for x in xs), F(0)) / len(xs)
    m3 = sum(((F(x) - m) ** 3 for x in xs), F(0)) / len(xs)
    return float(mp(m3) / mp(m2) ** 1.5)


def ref_kurt(xs) -> float:
    m = emean(xs)
    m2 = sum(((F(x) - m) ** 2 for x in xs), F(0)) / len(xs)
    m4 = sum(((F(x) - m) ** 4 for x in xs), F(0)) / len(xs)
    return float(m4 / m2 ** 2 - 3)


def ref_z(xs, ddof=0):
    m, sd = mp(emean(xs)), mpmath.sqrt(mp(evar(xs, ddof)))
    return [float((mpmath.mpf(x) - m) / sd) for x in xs]


def npq(xs, q) -> float:
    return float(np.quantile(np.array(xs, dtype=float), q, method="linear"))


def ref_mode(xs) -> float:
    return float(min(statistics.multimode(xs)))


def ref_gmean(xs) -> float:
    return float(mpmath.exp(mpmath.fsum(mpmath.log(mpmath.mpf(x)) for x in xs) / len(xs)))


def ref_hmean(xs) -> float:
    return float(len(xs) / sum((1 / F(x) for x in xs), F(0)))


def ref_gini(xs) -> float:
    q = ex(xs)
    s = sum(q, F(0))
    if s == 0:
        return 0.0
    return float(sum((abs(a - b) for a in q for b in q), F(0)) / (2 * len(q) * s))


def ref_entropy(xs) -> float:
    return float(sps.entropy(list(Counter(xs).values()), base=2))


def ref_gini_imp(xs) -> float:
    n = len(xs)
    return float(1 - sum((F(c, n) ** 2 for c in Counter(xs).values()), F(0)))


def ref_winsor(xs, pct) -> float:
    w = sps.mstats.winsorize(np.array(xs, dtype=float), limits=(pct / 100, pct / 100))
    return float(emean([float(v) for v in np.asarray(w)]))


def ref_outlier_z(xs, t=3.0):
    m, sd = mp(emean(xs)), mpmath.sqrt(mp(evar(xs)))
    if sd == 0:
        return []
    return [float(x) for x in xs if abs((mpmath.mpf(x) - m) / sd) > t]


def ref_outlier_iqr(xs):
    q1, q3 = npq(xs, 0.25), npq(xs, 0.75)
    i = q3 - q1
    return [float(x) for x in xs if x < q1 - 1.5 * i or x > q3 + 1.5 * i]


def ref_autocorr(xs, k) -> float:
    return ref_corr(xs[:-k], xs[k:])


def fl(q) -> float:
    return float(q)


def rel(x, r=1e-14, floor=0.0) -> float:
    return max(floor, r * abs(x))


def sum_tol(xs) -> float:
    """Forward error bound of recursive summation, (n-1) eps sum|x|."""
    return max(1, len(xs) - 1) * EPS * sum(abs(x) for x in xs)


def mean_tol(xs) -> float:
    return sum_tol(xs) / len(xs) + EPS * abs(fl(emean(xs)))


def scale(xs) -> float:
    return max(abs(x) for x in xs)


# --------------------------------------------------------------------------- data

A = [2, 4, 4, 4, 5, 5, 7, 9]                       # pop var 4, pop sd 2, sample var 32/7
B = [1.5, -2.25, 3.0, 0.125, 10.0, -7.5, 4.75]     # dyadic, mixed signs
C = [1e9 + 4, 1e9 + 7, 1e9 + 13, 1e9 + 16]         # cancellation: var 22.5, sample var 30
TINY = [1e-150, 2e-150, 3e-150, 4e-150, 6e-150]    # squares ~1e-300, still normal
HUGE = [1e150, 3e150, -2e150]                      # squares ~1e300, still finite
DEC = [0.1, 0.2, 0.3, 0.7]                         # non-dyadic decimals
ONE = [7.25]
TWO = [1, 4]
ACT = [3, -0.5, 2, 7]
PRED = [2.5, 0, 2, 8]
X7 = [1, 2, 3, 4, 5, 6, 7]

CASES: list = []


def add(op, args, want, tol=0.0):
    CASES.append((op, args, want, tol))


# --- engine.rs basics
for xs in (A, B, HUGE, DEC, TINY):
    add("stat.sum", [xs], fl(sum(ex(xs), F(0))), sum_tol(xs))
add("stat.sum", [[]], 0.0)
add("stat.sum", [C], fl(sum(ex(C), F(0))), 0.0)                       # exact: 4e9 + 40
for xs in (A, B, C, ONE, TINY, HUGE, DEC):
    add("stat.mean", [xs], fl(emean(xs)), mean_tol(xs))
for xs in (A, B, ONE, HUGE, TINY):
    add("stat.min", [xs], float(min(xs)))
    add("stat.max", [xs], float(max(xs)))
add("stat.count", [[]], 0)
add("stat.count", [A], 8)
add("stat.count", [["a", 1, None, [1, 2], {"k": 1}]], 5)              # any JSON array
add("stat.count", [[[1, 2], [3]]], 2)

for xs in (A, B, C, ONE, TWO, TINY, HUGE, DEC):
    v = evar(xs)
    add("stat.variance", [xs], fl(v), rel(fl(v), 1e-14, 1e-300 if xs is TINY else 0.0))
    add("stat.std", [xs], sqrtf(v), rel(sqrtf(v), 1e-14))
for xs in (A, B, C, ONE, [3, 1], DEC):
    add("stat.median", [xs], fl(F(statistics.median(ex(xs)))), 0.0)

# --- stats.rs
add("stat.product", [[1, 2, 3, 4]], 24.0)
add("stat.product", [[]], 1.0)
add("stat.product", [[0.5, -4, 1e300]], -2e300)
add("stat.product", [[1.1, 1.1, 1.1]], fl(F(1.1) ** 3), rel(1.331, 3 * EPS))
for xs in (A, B, ONE, C):
    add("stat.range", [xs], fl(F(max(xs)) - F(min(xs))))
for xs, p in ((A, 0), (A, 25), (A, 50), (A, 90), (A, 100), (B, 33.3), (B, 12.5), (ONE, 42), (C, 60)):
    add("stat.percentile", [xs, p], npq(xs, p / 100), rel(scale(xs), 4 * EPS))
for xs in (A, B, C, ONE):
    q1, q3 = npq(xs, 0.25), npq(xs, 0.75)
    add("stat.q1", [xs], q1, rel(scale(xs), 4 * EPS))
    add("stat.q3", [xs], q3, rel(scale(xs), 4 * EPS))
    add("stat.iqr", [xs], q3 - q1, rel(scale(xs), 8 * EPS))
for xs in ([1, 2, 2, 3], [3, 1, 3, 1, 2], ONE, [-1, -1, 5, 5], [1.5, 2.5], A):
    add("stat.mode", [xs], ref_mode(xs))
for xs in ([1, 2, 4, 8], [1e300, 1e-300], [2, 8], [1e300, 1e300, 1e300], [0.1, 0.2, 0.3]):
    want = ref_gmean(xs)
    lnmax = max(abs(math.log(x)) for x in xs)
    add("stat.geomean", [xs], want, 4 * EPS * (1 + lnmax) * abs(want))
for xs in ([1, 2, 4], [40, 60], ONE, [0.5, 0.25], [1e300, 1e-300 * 1e10]):
    want = ref_hmean(xs)
    add("stat.hmean", [xs], want, rel(want, 1e-14))
for xs in ([3, 4], [1, 1, 1, 1], [-2, 2], TINY, HUGE):
    want = sqrtf(sum((F(x) ** 2 for x in xs), F(0)) / len(xs))
    add("stat.rms", [xs], want, rel(want, 1e-14))
for xs in (A, B, ONE, C, DEC):
    m = emean(xs)
    want = fl(sum((abs(F(x) - m) for x in xs), F(0)) / len(xs))
    add("stat.mad", [xs], want, rel(want, 1e-14, 1e-15 * scale(xs) * EPS))
for xs in (A, B, C, TWO, TINY, DEC):
    v = evar(xs, 1)
    add("stat.sample_variance", [xs], fl(v), rel(fl(v), 1e-14))
    add("stat.sample_std", [xs], sqrtf(v), rel(sqrtf(v), 1e-14))
    add("stat.stderr", [xs], float(mpmath.sqrt(mp(v) / len(xs))), rel(sqrtf(v), 1e-14))
for x, y in (([1, 2, 3], [2, 4, 6]), ([1], [5]), (C, [1, 2, 3, 4]), (X7, B), (DEC, [4, 3, 2, 1])):
    c0 = fl(ecov(x, y))
    add("stat.covariance", [x, y], c0, rel(c0, 1e-14, 1e-15))
    if len(x) > 1:
        c1 = fl(ecov(x, y, 1))
        add("stat.sample_covariance", [x, y], c1, rel(c1, 1e-14, 1e-15))
add("stat.sample_covariance", [[1, 2], [3, 5]], 1.0)
for x, y in (([1, 2, 3], [2, 4, 6]), ([1, 2, 3], [3, 2, 1]), (X7, B), (C, [1, 2, 3, 4]), (A, [3, 1, 4, 1, 5, 9, 2, 6])):
    add("stat.correlation", [x, y], ref_corr(x, y), 4e-16 * len(x) + 1e-15)
for xs in (A, B, C, TWO, HUGE):
    add("stat.zscore", [xs], ref_z(xs), 1e-14)
for xs in (A, TWO, C, B):
    lo, hi = F(min(xs)), F(max(xs))
    add("stat.minmax", [xs], [fl((F(x) - lo) / (hi - lo)) for x in xs], 2 * EPS)
add("stat.cumsum", [[1, 2, 3]], [1.0, 3.0, 6.0])
add("stat.cumsum", [[]], [])
add("stat.cumsum", [[1e308, -1e308, 5]], [1e308, 0.0, 5.0])
add("stat.cumsum", [DEC], [fl(sum(ex(DEC[:i + 1]), F(0))) for i in range(len(DEC))], 4 * EPS)
for x, w in (([1, 2, 3], [3, 2, 1]), ([5, 10], [0, 1]), ([2, 4], [-1, 3]), ([1e9 + 1, 1e9 + 3], [1, 1]), (DEC, [0.5, 0.25, 0.125, 0.125])):
    want = fl(sum((F(a) * F(b) for a, b in zip(x, w)), F(0)) / sum(ex(w), F(0)))
    add("stat.weighted_mean", [x, w], want, rel(want, 1e-15))
for xs in (A, B, [1, 2, 3], [1, 1, 1, 4], C):
    s = ref_skew(xs)
    add("stat.skewness", [xs], s, 1e-14 * max(1, abs(s)) if xs is not C else 1e-9)
    k = ref_kurt(xs)
    add("stat.kurtosis", [xs], k, 1e-14 * max(1, abs(k)) if xs is not C else 1e-9)
for xs in (A, [-1, -2, -3], C, B):
    want = float(mpmath.sqrt(mp(evar(xs))) / abs(mp(emean(xs))))
    add("stat.cv", [xs], want, rel(want, 1e-14))

# --- advanced_stats.rs
for xs, k in ((X7[:5], 1), ([1, 3, 2, 4, 3, 5], 1), ([1, -1, 1, -1, 1], 1), ([2, 7, 1, 8, 2, 8, 1, 8], 2), (B, 3)):
    want = ref_autocorr(xs, k)
    add("stat.autocorr", [xs, k], want, 1e-14)
for xs in (A, C, ONE, DEC):
    m = emean(xs)
    add("stat.center", [xs], [fl(F(x) - m) for x in xs], rel(scale(xs), 2 * EPS, 1e-300))
for xs, x in ((A, 4), (A, 1.9), (A, 9), (A, 4.5), (B, 0), (B, -100)):
    add("stat.ecdf", [xs, x], fl(F(sum(1 for v in xs if v <= x), len(xs))))
for xs in ([1, 1, 2, 2], [1, 2, 3, 4], [5, 5, 5], [1, 1, 1, 2], A):
    add("stat.entropy", [xs], ref_entropy(xs), 1e-15)
for xs in (A, B, ONE, C):
    add("stat.five_number", [xs], [float(min(xs)), npq(xs, .25), npq(xs, .5), npq(xs, .75), float(max(xs))],
        rel(scale(xs), 4 * EPS))
    add("stat.quartiles", [xs], [npq(xs, .25), npq(xs, .5), npq(xs, .75)], rel(scale(xs), 4 * EPS))
add("stat.frequency", [[2, 1, 2]], [[1.0, 1], [2.0, 2]])
add("stat.frequency", [[3.5]], [[3.5, 1]])
add("stat.frequency", [[5, 4, 4, 6, 4]], [[4.0, 3], [5.0, 1], [6.0, 1]])
for xs in ([1, 1, 1, 1], [0, 0, 0, 1], [1, 2, 3, 4, 5], [0, 0], DEC, A):
    add("stat.gini_coefficient", [xs], ref_gini(xs), 1e-15)
for xs in ([1, 1, 2, 2], [1, 2, 3], [4, 4], [1, 1, 1, 2], A):
    add("stat.gini_impurity", [xs], ref_gini_imp(xs), 1e-15)
add("stat.lag", [[1, 2, 3], 1], [2.0, 3.0])
add("stat.lag", [[1, 2, 3], 0], [1.0, 2.0, 3.0])
add("stat.lag", [[1, 2, 3], 3], [])
for a, p in ((ACT, PRED), ([1, 2], [1, 2]), (C, [x + 1 for x in C]), (DEC, [0.15, 0.15, 0.35, 0.5])):
    d = [F(x) - F(y) for x, y in zip(a, p)]
    n = len(d)
    sse = sum((e * e for e in d), F(0))
    add("stat.residuals", [a, p], [fl(e) for e in d])
    add("stat.mae", [a, p], fl(sum((abs(e) for e in d), F(0)) / n), 1e-15 * max(1, scale(a)) * EPS + 4 * EPS)
    add("stat.sse", [a, p], fl(sse), rel(fl(sse), 1e-14, 1e-300))
    add("stat.mse", [a, p], fl(sse / n), rel(fl(sse / n), 1e-14, 1e-300))
    add("stat.rmse", [a, p], sqrtf(sse / n), rel(sqrtf(sse / n), 1e-14, 1e-300))
    if 0 not in a:
        mape = float(sum((abs(e / F(x)) for e, x in zip(d, a)), F(0)) * 100 / n)
        add("stat.mape", [a, p], mape, rel(mape, 1e-14, 1e-300))
for xs in (A, B, [1, 2, 3, 4, 100], C, ONE):
    want = float(sps.median_abs_deviation(np.array(xs, dtype=float), scale=1.0))
    add("stat.median_abs_deviation", [xs], want, rel(scale(xs), 2 * EPS))
for xs in (A, [1, 2, 3, 4, 100], [1, 2, 3], [100, 1, 2, 3, 4, -50], B + [1000.0]):
    add("stat.outlier_iqr", [xs], ref_outlier_iqr(xs))
for xs, t in (([1] * 10 + [100], None), ([1, 2, 3, 4, 100], 1.5), ([1, 2, 3], None), ([5, 5, 5], None), (B + [500.0], 2)):
    add("stat.outlier_z", [xs] if t is None else [xs, t], ref_outlier_z(xs, 3.0 if t is None else t))
for a, b in (([1, 2], [3, 4, 5]), ([10], [20]), (B, A), (C, [1e9])):
    want = fl(emean(list(a) + list(b)))
    add("stat.pooled_mean", [a, b], want, mean_tol(list(a) + list(b)))
for a, b in (([1, 2, 3], [4, 6]), (A, B), (C, [1, 2]), (DEC, TWO)):
    na, nb = len(a), len(b)
    want = fl(((na - 1) * evar(a, 1) + (nb - 1) * evar(b, 1)) / (na + nb - 2))
    add("stat.pooled_variance", [a, b], want, rel(want, 1e-14))
for xs, q in ((A, 0.5), (A, 0.25), (B, 0.1), (A, 1), (A, 0), (ONE, 0.3), (DEC, 0.9)):
    add("stat.quantile", [xs, q], npq(xs, q), rel(scale(xs), 4 * EPS))
for xs in ([10, 20, 20, 30], [3, 1, 2], [5, 5, 5], B, A):
    add("stat.ranks", [xs], [float(r) for r in sps.rankdata(xs, method="average")])
for x, y in (([1, 2, 3, 4], [1, 4, 9, 16]), ([1, 2, 3], [3, 2, 1]), ([1, 2, 2, 3], [1, 3, 2, 4]), (X7, B), (A, [3, 1, 4, 1, 5, 9, 2, 6])):
    add("stat.spearman", [x, y], float(sps.spearmanr(x, y).statistic), 1e-14)
for xs in (A, TWO, C, B):
    add("stat.standardize_sample", [xs], ref_z(xs, 1), 1e-14)
for xs, p in ((A, 10), (A, 25), ([1, 2, 3, 4, 100], 20), (B, 30), (A, 0), ([1, 2, 3], 49.9)):
    want = float(sps.trim_mean(np.array(xs, dtype=float), p / 100))
    add("stat.trimmed_mean", [xs, p], want, rel(want, 1e-14, 1e-15))
for xs in (A, ONE, [1, 1.0, 2], B, [0.1, 0.1, 0.2]):
    add("stat.unique_count", [xs], len(set(xs)))
for xs, p in (([1, 2, 3, 4, 100], 20), (A, 25), (A, 0), (A, 10), (B, 30), ([1, 2, 3], 49.9)):
    want = ref_winsor(xs, p)
    add("stat.winsorized_mean", [xs, p], want, rel(want, 1e-14, 1e-15))


# --------------------------------------------------------------------------- errors

ERRORS = [
    ("stat.sum", [], "ARG"), ("stat.sum", [[1, "a"]], "TYPE"), ("stat.sum", [5], "TYPE"),
    ("stat.sum", [[1e308, 1e308]], "NONFINITE"),                      # 2e308 is not representable
    ("stat.mean", [[]], "EMPTY"), ("stat.mean", [[0] * 100_001], "LIMIT"),
    ("stat.min", [[]], "EMPTY"), ("stat.max", [[]], "EMPTY"),
    ("stat.count", [5], "TYPE"), ("stat.count", [], "ARG"),
    ("stat.variance", [[]], "EMPTY"), ("stat.variance", [[1e200, -1e200]], "NONFINITE"),  # 1e400
    ("stat.std", [[]], "EMPTY"), ("stat.median", [[]], "EMPTY"),
    ("stat.product", [[1e200, 1e200]], "NONFINITE"),
    ("stat.range", [[]], "EMPTY"), ("stat.range", [[-1e308, 1e308]], "NONFINITE"),
    ("stat.percentile", [[1, 2, 3]], "ARG"), ("stat.percentile", [[], 50], "EMPTY"),
    ("stat.percentile", [[1, 2, 3], 101], "DOMAIN"), ("stat.percentile", [[1, 2, 3], -1], "DOMAIN"),
    ("stat.percentile", [[1, 2, 3], "50"], "TYPE"),
    ("stat.q1", [[]], "EMPTY"), ("stat.q3", [[]], "EMPTY"), ("stat.iqr", [[]], "EMPTY"),
    ("stat.mode", [[]], "EMPTY"),
    ("stat.geomean", [[1, 0, 2]], "DOMAIN"), ("stat.geomean", [[1, -2]], "DOMAIN"), ("stat.geomean", [[]], "EMPTY"),
    ("stat.hmean", [[1, 0]], "DIV0"), ("stat.hmean", [[]], "EMPTY"), ("stat.hmean", [[1, -1]], "DOMAIN"),  # negative values: DOMAIN since v2.3 (was NONFINITE)
    ("stat.rms", [[]], "EMPTY"), ("stat.mad", [[]], "EMPTY"),
    ("stat.sample_variance", [[5]], "EMPTY"), ("stat.sample_variance", [[]], "EMPTY"),
    ("stat.sample_std", [[5]], "EMPTY"), ("stat.stderr", [[5]], "EMPTY"),
    ("stat.covariance", [[1, 2], [1]], "SHAPE"), ("stat.covariance", [[], []], "SHAPE"), ("stat.covariance", [[1, 2]], "ARG"),
    ("stat.correlation", [[1, 1, 1], [1, 2, 3]], "DOMAIN"), ("stat.correlation", [[1, 2], [1, 2, 3]], "SHAPE"),
    ("stat.zscore", [[3, 3, 3]], "DOMAIN"), ("stat.zscore", [[5]], "DOMAIN"), ("stat.zscore", [[]], "EMPTY"),
    ("stat.minmax", [[2, 2]], "DOMAIN"), ("stat.minmax", [[]], "EMPTY"),
    ("stat.cumsum", [[1e308, 1e308]], "NONFINITE"),
    ("stat.weighted_mean", [[1, 2], [1, -1]], "DIV0"), ("stat.weighted_mean", [[1, 2], [1]], "SHAPE"),
    ("stat.skewness", [[2, 2]], "DOMAIN"), ("stat.skewness", [[5]], "DOMAIN"), ("stat.skewness", [[]], "EMPTY"),
    ("stat.kurtosis", [[4, 4, 4]], "DOMAIN"), ("stat.kurtosis", [[5]], "DOMAIN"),
    ("stat.cv", [[-1, 1]], "DIV0"), ("stat.cv", [[]], "EMPTY"),
    ("stat.autocorr", [[1, 2, 3], 0], "DOMAIN"), ("stat.autocorr", [[1, 2, 3], 3], "DOMAIN"),
    ("stat.autocorr", [[1, 2, 3, 4], 1.0], "TYPE"), ("stat.autocorr", [[1, 2, 3], -1], "TYPE"),
    ("stat.autocorr", [[1, 1, 1, 1], 1], "DOMAIN"), ("stat.autocorr", [[1, 2, 3]], "ARG"),
    ("stat.center", [[]], "EMPTY"),
    ("stat.ecdf", [[], 1], "EMPTY"), ("stat.ecdf", [[1, 2]], "ARG"), ("stat.ecdf", [[1, 2], "a"], "TYPE"),
    ("stat.entropy", [[]], "EMPTY"), ("stat.five_number", [[]], "EMPTY"), ("stat.quartiles", [[]], "EMPTY"),
    ("stat.frequency", [[]], "EMPTY"), ("stat.gini_impurity", [[]], "EMPTY"),
    ("stat.gini_coefficient", [[1, -1]], "DOMAIN"), ("stat.gini_coefficient", [[]], "EMPTY"),
    ("stat.lag", [[1, 2], 3], "DOMAIN"), ("stat.lag", [[1, 2], -1], "TYPE"), ("stat.lag", [[1, 2], 0.5], "TYPE"),
    ("stat.mae", [[1, 2], [1]], "SHAPE"), ("stat.mse", [[], []], "SHAPE"), ("stat.rmse", [[1]], "ARG"),
    ("stat.sse", [[1, 2], [1, 2, 3]], "SHAPE"), ("stat.mape", [[0, 1], [1, 1]], "DIV0"),
    ("stat.mse", [[1e200], [-1e200]], "NONFINITE"),
    ("stat.residuals", [[1, 2], [1]], "SHAPE"),
    ("stat.median_abs_deviation", [[]], "EMPTY"),
    ("stat.outlier_iqr", [[]], "EMPTY"),
    ("stat.outlier_z", [[1, 2, 3], 0], "DOMAIN"), ("stat.outlier_z", [[1, 2, 3], -1], "DOMAIN"),
    ("stat.outlier_z", [[]], "EMPTY"), ("stat.outlier_z", [[1, 2], 3, 4], "ARG"), ("stat.outlier_z", [], "ARG"),
    ("stat.pooled_mean", [[], [1]], "EMPTY"), ("stat.pooled_mean", [[1]], "ARG"),
    ("stat.pooled_variance", [[1], [1, 2]], "EMPTY"),
    ("stat.quantile", [[1, 2], 1.5], "DOMAIN"), ("stat.quantile", [[1, 2], -0.1], "DOMAIN"),
    ("stat.quantile", [[], 0.5], "EMPTY"),
    ("stat.ranks", [[]], "EMPTY"),
    ("stat.sample_covariance", [[1], [2]], "EMPTY"), ("stat.sample_covariance", [[1, 2], [2]], "SHAPE"),
    ("stat.spearman", [[1, 2, 3], [5, 5, 5]], "DOMAIN"), ("stat.spearman", [[1], [1, 2]], "SHAPE"),
    ("stat.standardize_sample", [[5]], "EMPTY"), ("stat.standardize_sample", [[3, 3]], "DOMAIN"),
    ("stat.trimmed_mean", [[1, 2, 3], 50], "DOMAIN"), ("stat.trimmed_mean", [[1, 2, 3], -1], "DOMAIN"),
    ("stat.trimmed_mean", [[], 10], "EMPTY"),
    ("stat.winsorized_mean", [[1, 2, 3], 50], "DOMAIN"), ("stat.winsorized_mean", [[], 10], "EMPTY"),
    ("stat.unique_count", [[]], "EMPTY"),
]


# --------------------------------------------------------------------------- properties

def _ok(run, op, args, out):
    kind, v = run(op, args)
    if kind != "ok":
        out.append(f"{op}{str(args)[:80]} -> error {v}")
        return None
    return v


def _close(out, label, got, want, tol):
    if got is None:
        return
    if isinstance(want, list):
        if not isinstance(got, list) or len(got) != len(want):
            out.append(f"{label}: got {got!r}, want {want!r}")
            return
        for i, (g, w) in enumerate(zip(got, want)):
            if not isinstance(g, (int, float)) or abs(g - w) > tol:
                out.append(f"{label}[{i}]: got {g!r}, want {w!r} (tol {tol})")
                return
    elif not isinstance(got, (int, float)) or abs(got - want) > tol:
        out.append(f"{label}: got {got!r}, want {want!r} (tol {tol})")


def _datasets(seed, k=6):
    rng = random.Random(seed)
    sets = []
    for i in range(k):
        n = rng.randint(3, 40)
        if i % 3 == 0:
            xs = [rng.uniform(-100, 100) for _ in range(n)]
        elif i % 3 == 1:
            xs = [rng.gauss(5, 2) for _ in range(n)]
        else:
            xs = [float(rng.randint(0, 9)) for _ in range(n)]
        sets.append(xs)
    return sets


def prop_moments_exact(run):
    """mean, (sample) variance / std, stderr, mad, rms, cv, skewness, kurtosis on random data vs exact rationals."""
    out = []
    for xs in _datasets(2301, 8):
        n = len(xs)
        v0, v1 = evar(xs), evar(xs, 1)
        m = emean(xs)
        checks = [
            ("stat.mean", fl(m), mean_tol(xs)),
            ("stat.variance", fl(v0), rel(fl(v0), 1e-13)),
            ("stat.std", sqrtf(v0), rel(sqrtf(v0), 1e-13)),
            ("stat.sample_variance", fl(v1), rel(fl(v1), 1e-13)),
            ("stat.sample_std", sqrtf(v1), rel(sqrtf(v1), 1e-13)),
            ("stat.stderr", float(mpmath.sqrt(mp(v1) / n)), rel(sqrtf(v1), 1e-13)),
            ("stat.mad", fl(sum((abs(F(x) - m) for x in xs), F(0)) / n), 1e-13 * scale(xs)),
            ("stat.rms", sqrtf(sum((F(x) ** 2 for x in xs), F(0)) / n), 1e-13 * scale(xs)),
        ]
        if v0 != 0:
            checks += [("stat.skewness", ref_skew(xs), 1e-12), ("stat.kurtosis", ref_kurt(xs), 1e-12)]
        for op, want, tol in checks:
            _close(out, f"{op} n={n}", _ok(run, op, [xs], out), want, tol)
    return out


def prop_cancellation(run):
    """Data 1e9 + u: two-pass variance stays accurate; a naive E[x^2]-E[x]^2 would not (checked on the same data)."""
    out = []
    rng = random.Random(2302)
    for n in (10, 50):
        xs = [1e9 + rng.random() for _ in range(n)]
        v0, v1 = evar(xs), evar(xs, 1)
        naive = sum(x * x for x in xs) / n - (sum(xs) / n) ** 2
        if abs(naive - fl(v0)) < 0.01 * fl(v0):
            out.append("test data does not discriminate the naive one-pass variance")
        _close(out, f"variance 1e9+u n={n}", _ok(run, "stat.variance", [xs], out), fl(v0), rel(fl(v0), 1e-9))
        _close(out, f"sample_variance 1e9+u n={n}", _ok(run, "stat.sample_variance", [xs], out), fl(v1), rel(fl(v1), 1e-9))
        _close(out, f"std 1e9+u n={n}", _ok(run, "stat.std", [xs], out), sqrtf(v0), rel(sqrtf(v0), 1e-9))
        _close(out, f"zscore 1e9+u n={n}", _ok(run, "stat.zscore", [xs], out), ref_z(xs), 1e-6)
        ys = [rng.random() for _ in range(n)]
        c = fl(ecov(xs, ys))
        _close(out, f"covariance 1e9+u n={n}", _ok(run, "stat.covariance", [xs, ys], out), c, 1e-9 * sqrtf(v0 * evar(ys)))
        _close(out, f"correlation 1e9+u n={n}", _ok(run, "stat.correlation", [xs, ys], out), ref_corr(xs, ys), 1e-8)
    # Shift invariance with an exactly representable shift (the shifted sums are exact integers).
    # The rounded mean is off by up to ulp(shift)/2; variance depends on that error only to second
    # order, but skewness, kurtosis and mean-absolute-deviation to FIRST order (relative ~ ulp/sd),
    # an error any algorithm working on the rounded mean has. Hence: 1e12 shift for the variance
    # family at 1e-12, a 2^20 shift (ulp 2.3e-10) for the first-order statistics at 1e-10.
    base = [float(rng.randint(0, 1000)) for _ in range(30)]
    for shift, ops, tol in ((1e12, ("stat.variance", "stat.sample_variance", "stat.std", "stat.sample_std"), 1e-12),
                            (2.0 ** 20, ("stat.skewness", "stat.kurtosis", "stat.mad"), 1e-10)):
        shifted = [x + shift for x in base]
        for op in ops:
            a, b = _ok(run, op, [base], out), _ok(run, op, [shifted], out)
            if a is not None and b is not None and abs(a - b) > tol * max(1, abs(a)):
                out.append(f"{op} not shift invariant (shift {shift}): {a!r} vs {b!r}")
    return out


def prop_scale_laws(run):
    """var(cx) = c^2 var(x) (c a power of 2, exact), std scales by |c|, skew odd / kurtosis even under c<0, corr affine-invariant."""
    out = []
    for xs in _datasets(2303, 4):
        ys = [x * 0.5 + 3 for x in reversed(xs)]
        for c in (4.0, -0.25):
            cx = [c * x for x in xs]
            va, vb = _ok(run, "stat.variance", [xs], out), _ok(run, "stat.variance", [cx], out)
            if va is not None and vb is not None and abs(vb - c * c * va) > 1e-13 * c * c * va:
                out.append(f"variance scale c={c}: {vb!r} vs {c * c * va!r}")
            sa, sb = _ok(run, "stat.std", [xs], out), _ok(run, "stat.std", [cx], out)
            if sa is not None and sb is not None and abs(sb - abs(c) * sa) > 1e-13 * abs(c) * sa:
                out.append(f"std scale c={c}: {sb!r} vs {abs(c) * sa!r}")
            if evar(xs) != 0:
                ka, kb = _ok(run, "stat.skewness", [xs], out), _ok(run, "stat.skewness", [cx], out)
                if ka is not None and kb is not None and abs(kb - math.copysign(1, c) * ka) > 1e-12:
                    out.append(f"skewness sign law c={c}: {kb!r} vs {ka!r}")
                ka, kb = _ok(run, "stat.kurtosis", [xs], out), _ok(run, "stat.kurtosis", [cx], out)
                if ka is not None and kb is not None and abs(kb - ka) > 1e-12:
                    out.append(f"kurtosis scale c={c}: {kb!r} vs {ka!r}")
        if evar(xs) != 0:
            r1 = _ok(run, "stat.correlation", [xs, ys], out)
            r2 = _ok(run, "stat.correlation", [[2 * x - 7 for x in xs], ys], out)
            if r1 is not None and r2 is not None and abs(r1 - r2) > 1e-13:
                out.append(f"correlation not affine invariant: {r1!r} vs {r2!r}")
            _close(out, "correlation vs exact", r1, ref_corr(xs, ys), 1e-13)
    return out


def prop_quantiles(run):
    """quantile = numpy linear (type 7), monotone in q; percentile(100q), median, q1, q3, iqr, quartiles, five_number agree."""
    out = []
    for xs in _datasets(2304, 3):
        tol = 4 * EPS * scale(xs)
        prev = -math.inf
        for i in range(21):
            q = i / 20
            v = _ok(run, "stat.quantile", [xs, q], out)
            _close(out, f"quantile q={q}", v, npq(xs, q), tol)
            if v is not None:
                if v < prev:
                    out.append(f"quantile not monotone at q={q}")
                prev = v
            p = _ok(run, "stat.percentile", [xs, 100 * q], out)
            _close(out, f"percentile p={100 * q}", p, npq(xs, q), tol)
        q1, q2, q3 = npq(xs, .25), npq(xs, .5), npq(xs, .75)
        _close(out, "median", _ok(run, "stat.median", [xs], out), q2, tol)
        _close(out, "q1", _ok(run, "stat.q1", [xs], out), q1, tol)
        _close(out, "q3", _ok(run, "stat.q3", [xs], out), q3, tol)
        _close(out, "iqr", _ok(run, "stat.iqr", [xs], out), q3 - q1, 2 * tol)
        _close(out, "quartiles", _ok(run, "stat.quartiles", [xs], out), [q1, q2, q3], tol)
        _close(out, "five_number", _ok(run, "stat.five_number", [xs], out), [min(xs), q1, q2, q3, max(xs)], tol)
        mad = float(sps.median_abs_deviation(np.array(xs), scale=1.0))
        _close(out, "median_abs_deviation", _ok(run, "stat.median_abs_deviation", [xs], out), mad, tol)
    return out


def prop_standardize(run):
    """zscore: mean 0, pop std 1; standardize_sample: mean 0, sample std 1; center: mean 0; minmax: min 0, max 1."""
    out = []
    for xs in _datasets(2305, 6):
        if len(set(xs)) < 2:
            continue
        n = len(xs)
        z = _ok(run, "stat.zscore", [xs], out)
        if z is not None:
            _close(out, "zscore", z, ref_z(xs), 1e-13)
            if abs(math.fsum(z) / n) > 1e-14 or abs(statistics.pstdev(z) - 1) > 1e-13:
                out.append(f"zscore mean/std not 0/1 (n={n})")
        s = _ok(run, "stat.standardize_sample", [xs], out)
        if s is not None:
            _close(out, "standardize_sample", s, ref_z(xs, 1), 1e-13)
            if abs(math.fsum(s) / n) > 1e-14 or abs(statistics.stdev(s) - 1) > 1e-13:
                out.append(f"standardize_sample mean/std not 0/1 (n={n})")
        c = _ok(run, "stat.center", [xs], out)
        if c is not None and abs(math.fsum(c)) > n * 4 * EPS * scale(xs):
            out.append(f"center does not sum to 0: {math.fsum(c)!r}")
        mm = _ok(run, "stat.minmax", [xs], out)
        if mm is not None and (min(mm) != 0.0 or max(mm) != 1.0 or mm.index(0.0) != xs.index(min(xs))):
            out.append(f"minmax not in [0,1] with min/max positions kept: {mm[:5]!r}")
    return out


def prop_ranks_spearman(run):
    """ranks = scipy average ranks (sum n(n+1)/2); spearman = scipy and invariant under monotone maps."""
    out = []
    rng = random.Random(2306)
    for _ in range(5):
        n = rng.randint(4, 15)
        x = [float(rng.randint(0, 5)) for _ in range(n)]
        y = [float(rng.randint(-3, 3)) for _ in range(n)]
        r = _ok(run, "stat.ranks", [x], out)
        _close(out, "ranks", r, [float(v) for v in sps.rankdata(x)], 0.0)
        if r is not None and sum(r) != n * (n + 1) / 2:
            out.append("ranks do not sum to n(n+1)/2")
        if len(set(x)) > 1 and len(set(y)) > 1:
            s = _ok(run, "stat.spearman", [x, y], out)
            _close(out, "spearman", s, float(sps.spearmanr(x, y).statistic), 1e-14)
            s2 = _ok(run, "stat.spearman", [[math.exp(v) for v in x], [v ** 3 for v in y]], out)
            if s is not None and s2 is not None and abs(s - s2) > 1e-14:
                out.append(f"spearman not invariant under monotone maps: {s!r} vs {s2!r}")
    return out


def prop_robust_means(run):
    """trimmed_mean = scipy trim_mean, winsorized_mean = mean of scipy winsorize; 0% equals the mean; order-free."""
    out = []
    rng = random.Random(2307)
    for xs in _datasets(2307, 6):
        for p in (0, 5, 10, 20, 33, 45):
            t = float(sps.trim_mean(np.array(xs), p / 100))
            _close(out, f"trimmed_mean p={p}", _ok(run, "stat.trimmed_mean", [xs, p], out), t, rel(t, 1e-13, 1e-13))
            w = ref_winsor(xs, p)
            _close(out, f"winsorized_mean p={p}", _ok(run, "stat.winsorized_mean", [xs, p], out), w, rel(w, 1e-13, 1e-13))
        sh = xs[:]
        rng.shuffle(sh)
        for op, args, args2 in (("stat.median", [xs], [sh]), ("stat.quantile", [xs, 0.37], [sh, 0.37]),
                                ("stat.mode", [xs], [sh]), ("stat.unique_count", [xs], [sh]),
                                ("stat.entropy", [xs], [sh]), ("stat.gini_impurity", [xs], [sh])):
            a, b = _ok(run, op, args, out), _ok(run, op, args2, out)
            if a != b and not (isinstance(a, float) and isinstance(b, float) and abs(a - b) <= 1e-15):
                out.append(f"{op} not permutation invariant: {a!r} vs {b!r}")
    return out


def prop_categorical(run):
    """mode = smallest of statistics.multimode; frequency = Counter; unique_count, entropy (bits), gini impurity vs references."""
    out = []
    rng = random.Random(2308)
    for _ in range(6):
        xs = [float(rng.choice([1, 2, 3, 5, 8, 0.5])) for _ in range(rng.randint(1, 20))]
        _close(out, "mode", _ok(run, "stat.mode", [xs], out), ref_mode(xs), 0.0)
        fr = _ok(run, "stat.frequency", [xs], out)
        if fr is not None and sorted((v, c) for v, c in fr) != sorted(Counter(xs).items()):
            out.append(f"frequency {fr!r} != Counter {dict(Counter(xs))!r}")
        u = _ok(run, "stat.unique_count", [xs], out)
        if u is not None and u != len(set(xs)):
            out.append(f"unique_count {u} != {len(set(xs))}")
        _close(out, "entropy", _ok(run, "stat.entropy", [xs], out), ref_entropy(xs), 1e-14)
        _close(out, "gini_impurity", _ok(run, "stat.gini_impurity", [xs], out), ref_gini_imp(xs), 1e-15)
        ys = [abs(x) for x in xs]
        _close(out, "gini_coefficient", _ok(run, "stat.gini_coefficient", [ys], out), ref_gini(ys), 1e-14)
    # negatives: frequency ordering is the bit pattern, check as a multiset only
    xs = [-1.0, 1.0, -2.0, -1.0]
    fr = _ok(run, "stat.frequency", [xs], out)
    if fr is not None and sorted((v, c) for v, c in fr) != sorted(Counter(xs).items()):
        out.append(f"frequency with negatives {fr!r}")
    return out


def prop_outliers(run):
    """outlier_z/outlier_iqr vs references; Samuelson: n <= 10 never has |z| > 3 under the population sd."""
    out = []
    rng = random.Random(2309)
    for n in (3, 5, 10):
        xs = [0.0] * (n - 1) + [1e6]  # the most extreme possible configuration: |z| = (n-1)/sqrt(n) <= 2.85
        v = _ok(run, "stat.outlier_z", [xs], out)
        if v not in (None, []):
            out.append(f"outlier_z flagged {v!r} for n={n}, impossible under the population sd")
    for _ in range(5):
        xs = [rng.gauss(0, 1) for _ in range(rng.randint(15, 40))] + [rng.choice([-1, 1]) * rng.uniform(4, 12)]
        rng.shuffle(xs)
        for t in (2.0, 3.0):
            _close(out, f"outlier_z t={t}", _ok(run, "stat.outlier_z", [xs, t], out), ref_outlier_z(xs, t), 0.0)
        _close(out, "outlier_iqr", _ok(run, "stat.outlier_iqr", [xs], out), ref_outlier_iqr(xs), 0.0)
    return out


def prop_series_and_errors(run):
    """autocorr = corr(x[:-k], x[k:]); lag = x[k:]; cumsum[-1] = sum; ecdf counts; rmse^2 = mse, sse = n mse, mae <= rmse; pooled stats."""
    out = []
    rng = random.Random(2310)
    for _ in range(4):
        n = rng.randint(6, 25)
        xs = [rng.uniform(-10, 10) for _ in range(n)]
        ps = [x + rng.gauss(0, 1) for x in xs]
        for k in (1, 2, n - 3):
            _close(out, f"autocorr k={k}", _ok(run, "stat.autocorr", [xs, k], out), ref_autocorr(xs, k), 1e-13)
            _close(out, f"lag k={k}", _ok(run, "stat.lag", [xs, k], out), xs[k:], 0.0)
        cs = _ok(run, "stat.cumsum", [xs], out)
        if cs is not None:
            _close(out, "cumsum", cs, [fl(sum(ex(xs[:i + 1]), F(0))) for i in range(n)], sum_tol(xs))
            # Since v2.2 stat.sum is compensated (Neumaier) while cumsum is the
            # running sum, so they agree to the running sum's error bound.
            s = _ok(run, "stat.sum", [xs], out)
            if s is not None and abs(s - cs[-1]) > sum_tol(xs):
                out.append(f"cumsum[-1] {cs[-1]!r} far from sum {s!r}")
        at = rng.uniform(-10, 10)
        _close(out, "ecdf", _ok(run, "stat.ecdf", [xs, at], out), sum(1 for x in xs if x <= at) / n, 0.0)
        mse, rmse, sse, mae = (_ok(run, op, [xs, ps], out) for op in ("stat.mse", "stat.rmse", "stat.sse", "stat.mae"))
        if None not in (mse, rmse, sse, mae):
            if abs(rmse * rmse - mse) > 1e-14 * mse or abs(sse - n * mse) > 1e-13 * sse or mae > rmse * (1 + 1e-15):
                out.append(f"error-metric identities fail: mse={mse} rmse={rmse} sse={sse} mae={mae}")
        d = [F(a) - F(b) for a, b in zip(xs, ps)]
        _close(out, "mse", mse, fl(sum((e * e for e in d), F(0)) / n), 1e-13 * fl(sum((e * e for e in d), F(0)) / n))
        mape = 100 * float(sum((abs(e / F(a)) for e, a in zip(d, xs)), F(0)) / n)
        _close(out, "mape", _ok(run, "stat.mape", [xs, ps], out), mape, 1e-13 * mape)
        ys = [rng.uniform(0, 5) for _ in range(rng.randint(2, 9))]
        _close(out, "pooled_mean", _ok(run, "stat.pooled_mean", [xs, ys], out), fl(emean(xs + ys)), mean_tol(xs + ys))
        pv = fl(((n - 1) * evar(xs, 1) + (len(ys) - 1) * evar(ys, 1)) / (n + len(ys) - 2))
        _close(out, "pooled_variance", _ok(run, "stat.pooled_variance", [xs, ys], out), pv, 1e-13 * pv)
        _close(out, "sample_covariance", _ok(run, "stat.sample_covariance", [xs, ps], out), fl(ecov(xs, ps, 1)), 1e-12)
        w = [rng.uniform(0, 3) for _ in range(n)]
        wm = fl(sum((F(a) * F(b) for a, b in zip(xs, w)), F(0)) / sum(ex(w), F(0)))
        _close(out, "weighted_mean", _ok(run, "stat.weighted_mean", [xs, w], out), wm, 1e-13 * 10)
    return out


PROPERTIES = [prop_moments_exact, prop_cancellation, prop_scale_laws, prop_quantiles, prop_standardize,
              prop_ranks_spearman, prop_robust_means, prop_categorical, prop_outliers, prop_series_and_errors]


# --------------------------------------------------------------------------- known defects
# (op, args, engine_result, correct_result, explanation). Not run as CASES.
# engine_result "null" means the engine returned JSON null inside a number list.

_S = math.sqrt
# Found by this file, fixed in v2.3 (src/fixes_stats_v2.rs, src/dist_v2.rs, src/special_functions.rs)
# and now checked by verify/themes/stats_fixes.py. Kept as the record.
FIXED_IN_V2_3 = [
    # --- overflow of naive sums / unscaled squares for representable results
    ("stat.mean", [[1e308, 1e308]], "NONFINITE", 1e308,
     "engine.rs stat.mean sums first (xs.iter().sum() = inf) then divides; a scaled or running mean is finite."),
    ("stat.median", [[1e308, 1e308]], "NONFINITE", 1e308,
     "engine.rs stat.median averages the middle pair as (a + b) / 2.0, which overflows; a + (b - a)/2 or a/2 + b/2 does not."),
    ("stat.percentile", [[-1e308, 1e308], 50], "NONFINITE", 0.0,
     "stats.rs percentile interpolates xs[lo] + (xs[hi]-xs[lo])*t and xs[hi]-xs[lo] = inf; (1-t)*a + t*b is finite. "
     "Same helper in stat.q1 / q3 / iqr and advanced_stats percentile (stat.quantile)."),
    ("stat.quartiles", [[-1e308, 1e308]], "[null, null, null]", [-5e307, 0.0, 5e307],
     "advanced_stats percentile overflows as above and quartiles/five_number put the inf into json! without a "
     "finite check, so serde_json emits null; five_number gives [-1e308, null, null, null, 1e308]."),
    ("stat.median_abs_deviation", [[-1e308, 1e308]], "NONFINITE", 1e308,
     "advanced_stats median() averages (a + b)/2 -> inf; the median is 0 and every |x - 0| is 1e308."),
    ("stat.std", [[1e200, -1e200]], "NONFINITE", 1e200,
     "engine.rs variance_value squares deviations (1e400 = inf) and std is sqrt(variance); a scaled "
     "computation (divide by max|d| first) gives 1e200."),
    ("stat.rms", [[1e200, 1e200]], "NONFINITE", 1e200,
     "stats.rs rms sums x*x (inf); hypot-style scaling gives 1e200."),
    ("stat.zscore", [[1e200, -1e200]], [0.0, -0.0], [1.0, -1.0],
     "stats.rs zscore: var = inf, sd = inf, (x - m)/inf = 0 -> silently wrong values instead of an error."),
    ("stat.standardize_sample", [[1e308, -1e308]], [0.0, -0.0], [_S(0.5), -_S(0.5)],
     "advanced_stats sample_var overflows to inf (no finite check), sd = inf, every score becomes 0."),
    ("stat.correlation", [[1e200, -1e200, 0], [1, 2, 3]], -0.0, -_S(3) / 2,
     "stats.rs correlation: dx accumulates (1e200)^2 = inf, nume/(inf) -> -0.0, silently wrong."),
    ("stat.minmax", [[-1e308, 1e308]], "[0.0, null]", [0.0, 1.0],
     "stats.rs minmax_norm divides by hi - lo = inf and json! serialises the resulting non-finite value as null."),
    ("stat.center", [[1e308, 1e308]], "[null, null]", [0.0, 0.0],
     "advanced_stats center: mean overflows to inf and x - inf is emitted as null (no finite check)."),
    ("stat.residuals", [[1e308], [-1e308]], "[null]", "NONFINITE",
     "advanced_stats residuals: 2e308 overflows and json! emits null instead of the NONFINITE error."),
    # --- underflow of squares / reciprocals
    ("stat.std", [[1e-200, 2e-200, 3e-200, 4e-200]], 0.0, _S(1.25) * 1e-200,
     "squared deviations (~1e-400) underflow to 0; a scaled computation gives 1.118e-200. stat.zscore on the same "
     "data returns DOMAIN (sd == 0) although the data are not constant."),
    ("stat.cv", [[1e-320, 2e-320]], 0.0, 1 / 3,
     "stats.rs cv squares subnormal deviations (underflow to 0); the ratio sd/|mean| = 1/3 is scale free."),
    ("stat.hmean", [[5e-324]], 0.0, 5e-324,
     "stats.rs hmean computes 1/x = inf for subnormal x and n/inf = 0; the harmonic mean of one value is the value. "
     "Also hmean([1e-310, 1e-310]) = 0.0 instead of 1e-310."),
    # --- domain
    ("stat.hmean", [[1, -2]], 4.0, "DOMAIN",
     "stats.rs hmean only rejects 0; the harmonic mean is defined for positive data (statistics.harmonic_mean and "
     "scipy.stats.hmean reject negatives). 4 lies outside [min, max], which no mean can."),
    # --- exact zero-spread test after an inexact mean
    ("stat.skewness", [[0.1, 0.1, 0.1]], -1.0, "DOMAIN",
     "stats.rs moments tests sd == 0.0, but the float mean of [0.1]*3 is 0.10000000000000002, every deviation is "
     "-1.39e-17, sd is nonzero and the standardised values are all -1. Constant data must be detected exactly "
     "(min == max). Same data: stat.kurtosis -> -2.0, stat.zscore -> [-1, -1, -1], stat.standardize_sample -> "
     "[-0.8165]*3, stat.correlation([0.1]*3, [1,2,3]) -> 0.0, all should be DOMAIN."),
    # --- -0.0 treated as a category distinct from 0.0 (f64 bit-pattern keys)
    ("stat.unique_count", [[0.0, -0.0]], 2, 1,
     "advanced_stats key() is x.to_bits(); 0.0 == -0.0 numerically (Python set, numpy.unique give 1). "
     "stat.entropy([0.0, -0.0]) gives 1.0 bit instead of 0."),
    ("stat.ranks", [[0.0, -0.0]], [2.0, 1.0], [1.5, 1.5],
     "ties are detected by to_bits equality after a total_cmp sort, so equal values 0.0 and -0.0 get distinct ranks "
     "(scipy rankdata: [1.5, 1.5]); stat.spearman inherits it: spearman([0.0, -0.0, 1.0], [1, 2, 3]) = 0.5 instead of sqrt(3)/2."),
    ("stat.mode", [[0.0, -0.0, 5, 5]], 5.0, 0.0,
     "stats.rs mode counts by to_bits, so 0.0 and -0.0 count once each instead of 0 counting twice; with 0 and 5 tied at 2 the smallest, 0, is the mode."),
    # --- summation accuracy
    ("stat.sum", [[1e16, 1, -1e16]], 0.0, 1.0,
     "recursive left-to-right summation loses the 1 (1e16 + 1 rounds to 1e16); within the classical (n-1)eps*sum|x| "
     "bound but the correctly rounded sum (math.fsum) is 1. stat.mean gives 0 instead of 1/3 for the same reason."),
]
