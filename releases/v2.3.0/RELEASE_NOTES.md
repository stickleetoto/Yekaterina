# Yekaterina v2.3.0 — Release Notes

Theme **v2.3 Statistics and probability**. Every `stat`, `prob`, `test`,
`reg` and `info` operation is now checked against scipy, statsmodels, mpmath
or exact rational references; 86 defects found that way are fixed; and the
engine gains named quantile methods, weighted variance, a reproducible
bootstrap interval, the Shapiro-Wilk test and more distribution quantiles.

## Highlights

- **Accurate tails.** `prob.normal_cdf` used a 7-digit erf approximation and
  returned 0 below -8.3 standard deviations; it now uses erfc like
  `normal_sf`. Student t keeps its accuracy at tiny |t| and at very large
  degrees of freedom (`t_pdf(1, 1e15)` was 4.97, the true value is 0.242).
- **Discrete distributions without overflow.** Binomial, Poisson, negative
  binomial, hypergeometric and gamma densities use Loader's saddle-point
  algorithm (as R does): binomial(2000, 1000, 0.5) no longer overflows,
  `poisson_cdf(800, 170)` is 2.2e-161 instead of 1.0, and the old k <= 170 and
  n <= 100,000 limits are gone.
- **Extreme and awkward data.** Standard deviation, z-scores, quantiles and
  15 more descriptive statistics are right for values near 1e±300; constant
  data have no spread (skewness of [0.1, 0.1, 0.1] was -1); sums are
  compensated; regression far from zero no longer cancels or reports
  SINGULAR; collinear predictors are detected.
- **`mae` means the error between two lists.** The aliases `mae`, `mse`,
  `rmse`, `sse` and `residuals` now run `stat.*`; they used to run the
  residual statistics of a fitted line (`reg.*`, still available by name).
- **New:** `stat.quantile_method` (numpy's nine methods), `stat.weighted_variance`,
  `stat.bootstrap_ci` (seeded, identical on every platform),
  `test.shapiro_wilk`, and `prob.gamma_sf`, `gamma_ppf`, `beta_sf`,
  `beta_ppf`, `exponential_ppf`, `lognormal_ppf`, `weibull_ppf`, `poisson_sf`,
  `binomial_sf`.
- 1,517 -> **1,530** operations; still **3 MCP tools**, schema unchanged.

## Behaviour changes

| Call | Before | Now |
|---|---|---|
| `mae([1,2,3,4], [2,4,5,8])` | 0.35 (`reg.mae`) | 2.25 (`stat.mae`) |
| `prob.normal_cdf(-10, 0, 1)` | 0 | 7.62e-24 |
| `prob.poisson_cdf(800, 170)` | 1.0 | 2.15e-161 |
| `prob.poisson_pmf(3, 171)` | LIMIT | 1.55e-229 |
| `stat.skewness([0.1, 0.1, 0.1])` | -1 | DOMAIN |
| `stat.hmean([1, -2])` | 4 | DOMAIN |
| `reg.kendall_tau([1,1,2,3], [1,1,2,2])` | 0.7303 | 0.8944 |

## Examples

```text
stat.quantile_method([7, 1, 10, 3, 5, 2, 9, 4, 8, 6], 0.3, "hazen")  -> 3.5
stat.bootstrap_ci([2.1, 3.4, 1.9, 5.6, 4.4], "mean", 0.9, 1000, 7)    -> {"low": ..., "high": ..., "seed": 7, ...}
test.shapiro_wilk([148, 154, 158, 160, 161, 162, 166, 170, 182, 195, 236, 140])
                                                                      -> {"w": 0.8328, "p": 0.0226}
prob.binomial_pmf(2000, 1000, 0.5)                                    -> 0.017839011145854
```

## Verification

All CI gates on the release commit, including five new reference files
(`verify/themes/stats_*.py`: 1,930 value cases, 633 error cases, 31
properties), the statistics and multiplicity verifiers against scipy and
statsmodels, golden 527/527, the frozen full audit, `selftest`, the
transport check, value-coverage floors (981 of 1,417) and seven discovery
gates (statistics held-out top-1 76.1 %, top-5 80.4 %). Paired A/B against
v2.2.0 on the standard workload.

Details: `docs/THEME_STATS.md` in the source repository.

## License

Apache License 2.0.
