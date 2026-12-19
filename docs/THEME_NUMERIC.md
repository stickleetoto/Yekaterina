# Theme v2.2: Numerical methods

> 2026-12-20. Families `num`, `series`, `special`, `optimize`, `ode`, `cplx`,
> and transport robustness. Reference files: `verify/themes/numeric_*.py`.
> Fixes: `src/fixes_numeric_v2.rs`, `src/special_functions.rs`,
> `src/engine_v15.rs`, `src/main.rs`. Added operations: `src/numeric_v2.rs`,
> expression language `src/expr_v2.rs`.

## Coverage

Every visible operation of the six families is value-checked: `num` 37/37,
`series` 16/16, `special` 21/21, `optimize` 16/16, `ode` 15/15, `cplx` 36/36
(value coverage 822 -> 887 of 1,404).

| File | Value cases | Error cases | Properties | Reference |
|---|---|---|---|---|
| `numeric_calculus.py` (num, series) | 293 | 216 | 12 | exact rationals for the rules, mpmath, numpy; convergence orders |
| `numeric_special.py` (special) | 263 | 43 | 8 | mpmath at 50 digits, per-function accuracy table |
| `numeric_solvers.py` (optimize, ode) | 185 | 86 | 5 | analytic solutions, bit-exact re-implementations |
| `numeric_complex.py` (cplx) | 240 | 39 | 13 | cmath and mpmath, C99 branch cuts with signed zeros |
| `numeric_fixes.py` | 46 | 6 | 2 | the defects below, as cases |
| `numeric_v22.py` (added operations) | 31 | 31 | 5 | mpmath findroot, quad, polyroots |

## Defects found and fixed

**Requests that never answered.** A panic in any operation ended its job
without a reply, and a request line the transport could not decode (malformed
JSON, or a number outside f64 such as `1e400`) was dropped; in both cases the
client waited for its timeout. Every operation now runs under
`catch_unwind` (a panic is the error `INTERNAL`), and `main.rs` filters stdin
line by line: a line that is not JSON gets a JSON-RPC parse error `-32700`
with the request id when it is plainly written. `scripts/verify_transport.py`
checks this in CI. The one panic the references found,
`series.chebyshev_eval` with no coefficients, is now `ARG`.

**Special functions** (accuracy against mpmath):

| Function | Before | After |
|---|---|---|
| `digamma`, `trigamma` | ~1e-10 for x < 100 (series truncated); `digamma` at its root -1.5e-10 instead of -9.2e-17 | about 1e-15; root exact via a Taylor series |
| `gamma_p`, `gamma_q` | iteration cap of 300 reached silently: `gamma_p(1e4, 1e4)` 0.49994 (true 0.50133), `gamma_p(1e6, 1e6)` 0.118 (true 0.50013) | 3e-15 at a = 1e4, 3e-14 at 1e6; an unconverged loop is `DOMAIN`, never a truncated value |
| `gamma_q(0.001, 1)` | 12 digits lost to 1 - P | 1.5e-15 |
| `beta(1e-5, 1e5)` | 6.8e-11 | 1e-15 |
| `beta_inc(1e4, 1e4, 0.5)`, `(1e6, 1e6, 0.5)` | 0.5000000000141, 0.4999996 | 1.1e-14, 2.6e-13 |
| `lambert_w0`, `lambert_wm1` within 1e-7 of -1/e | snapped to -1, off by up to 1e-7 | branch-point series, 2e-16 |

`gamma_p`, `gamma_q` and `beta_inc` are also the chi-square, t, F and gamma
distributions, so their p-values improve with them. Results that converged
before are unchanged: the loops stop where they did.

**Numerical operations:**

- Lists that carried `null` for an overflowed element (`num.forward_diff`,
  `backward_diff`, `central_diff`, `cumulative_trapezoid`, `linspace`,
  `logspace`, `geomspace`, `cplx.to_polar`, `to_polar_deg`) now give the
  finite value or `NONFINITE`. `geomspace` ends exactly at its endpoints.
- Intermediate overflow: `num.inv_lerp`, `map_range`, `interpolate_linear`
  gave 0 instead of 0.5 for a range of 2e308; `derivative3`, `derivative5`.
- `series.geometric_sum` near r = 1 lost 10 digits; `series.aitken`'s
  singularity test was absolute.
- `optimize.gradient_descent1d` (and `newton`, `gradient_descent2d`,
  `bfgs2d`, which share the absolute step) reported `converged: true` for a
  diverged iterate once x + 1e-5 == x; now `NO_CONVERGE`.

**Complex numbers:** Smith's division (`div`, `recip`, `tan`, `tanh` no
longer underflow, overflow or lose 1e-5 near 1e-160), a square root without
cancellation or overflow, `ln` by log1p near |z| = 1, `normalize` with
scaling, `pow_int` for large negative powers, 0^p, and degree operations
reduced modulo 360 by quadrant (exact at right angles; 1e20 degrees was
wrong in every digit). Branch cuts follow C99 / Python `cmath`, including
signed zeros, as before.

## Added operations (5)

- `num.root_brent({e, v}, lo, hi, tol?, max_iter?)`: Brent-Dekker root on a
  bracket; within tol + 4 eps |x| (default tol 1e-12). `BRACKET` without a sign
  change, `NO_CONVERGE` past `max_iter` (default 200, at most 10,000).
- `num.integrate_adaptive({e, v}, a, b, tol?, max_intervals?)`: globally
  adaptive Gauss-Kronrod 7/15 (QUADPACK constants); limits may be `"inf"` /
  `"-inf"`; returns `{value, error, intervals, evaluations}`; stops when the
  error estimate is at most max(tol, tol |value|) (default 1e-10), else
  `NO_CONVERGE`. Integrable endpoint singularities (1/sqrt x) work.
- `alg.poly_roots(coefficients)` and `cplx.poly_roots`: all roots by the
  Aberth-Ehrlich iteration (the roadmap named the companion matrix; Aberth
  is simpler at equal accuracy here and is checked against mpmath
  `polyroots` and by Newton residuals up to degree 40). Highest degree first;
  real coefficients give exact conjugate pairs. Simple roots are accurate to
  a few ulp; a root of multiplicity m to about eps^(1/m) (the double root of
  x^2 - 2x + 1 comes out as 1 +/- 9.7e-9 i), as for any floating-point method.
- `cplx.poly_eval(coefficients, z)`: Horner with complex coefficients.

## The v2 expression language

The new solvers take expressions in `src/expr_v2.rs`: the frozen grammar
(numbers, variables, `+ - * / ^`, parentheses) plus functions (`sin cos tan
asin acos atan sinh cosh tanh asinh acosh atanh exp ln log10 log2 sqrt cbrt abs
floor ceil sign`, `atan2 hypot pow log(x, base) min max`) and constants `pi`,
`e` (a variable of the same name wins). The expression is compiled once.
`^` binds tighter than unary minus, as in mathematics: `-x^2` is `-(x^2)`.

The frozen expression operations (`expr.eval`, `num.integrate`, `num.bisect`,
`ode.*`, ...) keep the frozen grammar, which has no functions and reads
`-2^2` as 4 (`KNOWN_ISSUES.md`).

## Contracts recorded, not changed

- Iteration limits: `optimize.golden_section` and `line_search1d` return
  `converged: false` at `max_iter`; the other solvers return `NO_CONVERGE`.
- Overflow in `special.*` is `DOMAIN`, not `NONFINITE`.
- `cplx.ln(0)` is `DOMAIN` (C99 gives -inf, which JSON cannot carry).

## Discovery

44 held-out requests written before the theme
(`full_audit/discovery_v22_numeric_holdout.json`), measured once: top-1 47.7 %,
top-5 77.3 % (sentences 40.5 %, keywords 85.7 %). Gated at this level; the
sentence side is the weakest measured so far.

## Speed

The first version of the stdin filter routed the service's output through a
pipe, a reader task and a channel: +12.9 % per call against v2.1.1 in the
paired A/B. Output now goes straight to stdout through a line-buffered
writer shared with the parse-error replies; paired A/B against v2.1.1:
median ratio 0.9997, no difference outside +/-2 %; cold start ratio 0.978.
