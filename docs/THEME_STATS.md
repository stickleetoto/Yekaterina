# Theme v2.3: Statistics and probability

> 2026-12-20. Families `stat`, `prob`, `test`, `reg`, `info`. Reference files:
> `verify/themes/stats_*.py`. Fixes: `src/fixes_stats_v2.rs`, `src/dist_v2.rs`,
> `src/special_functions.rs`, `src/registry_v15.rs` (aliases). Added
> operations: `src/stats_v2.rs`.

## Coverage

Every visible operation of the five families is value-checked: `stat` 63/63,
`prob` 85/85, `test` 61/61, `reg` 30/30, `info` 25/25 (value coverage 887 ->
981 of 1,417).

| File | Value cases | Error cases | Properties | Reference |
|---|---|---|---|---|
| `stats_descriptive.py` (stat) | 300 | 111 | 10 | exact Fractions, numpy, scipy |
| `stats_probability.py` (prob) | 473 | 147 | 6 | mpmath at 50 digits, accuracy table per function |
| `stats_inference.py` (test, reg) | 518 | 243 | 6 | scipy.stats, statsmodels, exact Fractions |
| `stats_information.py` (info) | 184 | 90 | 4 | exact Fractions, log2 |
| `stats_v23.py` (added operations) | 377 | 38 | 4 | numpy.quantile, scipy, mpmath, a re-implemented bootstrap |
| `stats_fixes.py` | 78 | 4 | 1 | the defects below, as cases |

## Decisions

- **`prob.normal_cdf` uses erfc** (it used the Abramowitz-Stegun erf, ~1e-7
  absolute, and `normal_cdf(-10)` was 0; true 7.6e-24).
- **The aliases `mae`, `mse`, `rmse`, `sse`, `residuals` mean the error
  between two lists** (`stat.*`). They ran the residual statistics of a
  fitted line (`reg.*`), registered first: `mae([1,2,3,4],[2,4,5,8])` was
  0.35, the list error is 2.25. `reg.*` keep their full names.
- **Limits lifted**: Poisson k <= 170 and binomial_cdf n <= 100,000 were
  artefacts of summing factorials; Loader's algorithm and the incomplete
  gamma / beta functions have none.

## Defects found and fixed (86)

**Descriptive statistics (21).** Extreme data are scaled by an exact power of
two before the frozen operation runs and the result is scaled back by its
degree, so `std([1e200, -1e200])` (was NONFINITE), `zscore` (was [0, -0]),
`std` of 1e-200 data (was 0), quartiles of [-1e308, 1e308] (were nulls),
`mean([1e308, 1e308])` and 15 more operations are right. Constant data have
no spread (skewness of [0.1, 0.1, 0.1] was -1). `stat.sum` and `stat.mean`
are compensated (`sum([1e16, 1, -1e16])` was 0). `hmean` rejects negative
values (`hmean([1, -2])` was 4). -0.0 and 0.0 are one value in counts, ranks
and modes.

**Inference, regression, information (14).** Kendall tau-b counted pairs tied
in both variables (0.7303 for scipy's 0.8944); Mann-Whitney and Wilcoxon
continuity corrections crossed zero (identical samples gave p 0.88); the
Kolmogorov series was cut at 100 terms (p 0.867 for 1.0); polynomial and
multiple regression far from zero were SINGULAR, and a column 3x another
gave arbitrary coefficients (now a Householder QR rank test); residual
statistics far from zero lost 7 digits; t and F with large degrees of freedom
lost up to 9 digits; binary entropy, BSC and Shannon capacity lost digits at
the edges.

**Probability (51, with `normal_cdf`).** Loader's algorithm for the binomial,
Poisson, negative binomial, hypergeometric and gamma densities (overflow at
binomial(2000, 1000), Poisson beyond k = 170; `poisson_cdf(800, 170)` was
1.0, true 2.2e-161); Student t by tail-appropriate incomplete beta forms with
1 - x passed exactly (`t_pdf(1, 1e15)` was 4.97, true 0.242; `t_cdf(-1e-8,
4)` was 0.5); quantiles without bracket caps (`t_ppf(1e-100, 1)` was DOMAIN,
`chi2_ppf(1e-30, 1)` 5x off, `normal_ppf(5e-324)` DOMAIN); expm1 / log1p forms
(`exponential_cdf(1e-300)` was 0); KL and JS divergence of close Bernoullis
by an exact second-order form (were 0.2 % and 1 % off).

## Added operations (13)

- `stat.quantile_method(values, q, method)`: the nine Hyndman-Fan sample
  quantiles under numpy's names (`inverted_cdf`, `averaged_inverted_cdf`,
  `closest_observation`, `interpolated_inverted_cdf`, `hazen`, `weibull`,
  `linear` = type 7, the default, `median_unbiased`, `normal_unbiased`),
  identical to numpy.quantile.
- `stat.weighted_variance(values, weights, kind)`: `population`,
  `frequency` (sum w - 1) or `reliability` (sum w - sum w^2 / sum w).
- `stat.bootstrap_ci(values, statistic, confidence, resamples, seed)`:
  percentile interval of the mean, median, sample std or variance from a
  SplitMix64 stream: identical on every platform for a seed.
- `test.shapiro_wilk(values)`: Royston's AS R94, 3 <= n <= 5000; W and p
  agree with scipy to about 1e-6 (f64 normal scores instead of 7-digit ones).
- `prob.gamma_sf`, `gamma_ppf`, `beta_sf`, `beta_ppf`, `exponential_ppf`,
  `lognormal_ppf`, `weibull_ppf`, `poisson_sf`, `binomial_sf`: survival
  functions from the complementary special function (never 1 - cdf);
  quantiles by bracketing and bisection to the last bit, on the survival
  function above p = 1/2.

## Accuracy, stated

Most distribution functions are within a few ulp of mpmath
(`stats_probability.py` lists the worst error per function). Where an
input's own conditioning or f64 sets the floor, the reference files say so:
`p_t(1.3, 1e6)` 7e-12 and `p_f(4, 1, 1e5)` 1.3e-13 (1 - x formed inside the
frozen t and F tests), a Poisson pmf with a deviance of ~500 about 1e-13,
`normal_cdf` in the far tail ~1e-14 (libm erfc).

## Discovery

46 held-out requests written before the theme
(`full_audit/discovery_v23_stats_holdout.json`), including requests for the
operations it adds: top-1 76.1 %, top-5 80.4 % (sentences 70.3 %, keywords
100 %). Gated at this level.
