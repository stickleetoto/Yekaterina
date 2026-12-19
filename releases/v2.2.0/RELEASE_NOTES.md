# Yekaterina v2.2.0 — Release Notes

Theme **v2.2 Numerical methods**. Every numerical operation is now checked
against mpmath or an exact reference, 52 defects found that way are fixed,
every request gets an answer, and the engine gains a root finder, adaptive
integration and polynomial roots with an expression language that has
functions.

## Highlights

- **Every request is answered.** A panicking operation used to end its job
  with no reply, and a request line the transport could not decode
  (malformed JSON, or a number outside f64 such as `1e400`) was dropped; the
  client waited for its timeout. Now the first returns the error `INTERNAL`
  and the second a JSON-RPC parse error `-32700` with the request id.
- **Special functions accurate to about 1e-15.** `digamma` and `trigamma` were
  off by ~1e-10; `gamma_p`, `gamma_q` and `beta_inc` stopped silently after
  300 iterations (`gamma_p(1e4, 1e4)` returned 0.49994 instead of 0.50133),
  which also fed the chi-square, t, F and gamma distributions; `beta`,
  `beta_inc` and Lambert W lost digits at extreme arguments.
- **No more `null` inside results**, no intermediate overflow in
  interpolation and differences, optimizers no longer report convergence for
  a diverged iterate, and complex arithmetic is scaled (Smith division,
  square root without cancellation, ln near |z| = 1).
- **New:** `num.root_brent`, `num.integrate_adaptive` (Gauss-Kronrod 7/15
  with error estimate; limits may be `"inf"`), `alg.poly_roots`,
  `cplx.poly_roots`, `cplx.poly_eval`. Their expressions accept `sin`, `exp`,
  `sqrt`, `log(x, b)`, `min`, `max`, `pi`, `e` ..., and `-x^2` means -(x^2).
- 1,512 -> **1,517** operations; still **3 MCP tools**, schema unchanged.

## Examples

```text
num.root_brent({"e": "cos(x) - x"}, 0, 1)            -> 0.7390851332151559   (within the default tol 1e-12)
num.integrate_adaptive({"e": "exp(-x^2)"}, "-inf", "inf")
                                                     -> {"value": 1.772453850905516, "error": 2.8e-12, "intervals": 16, "evaluations": 465}
alg.poly_roots([1, -6, 11, -6])                      -> [[1.0000000000000002, 0], [2, 0], [3, 0]]
special.digamma(1)                                   -> -0.5772156649015324   (was -0.5772156651431194)
special.gamma_p(10000, 10000)                        -> 0.5013298083399536    (was 0.4999430905781328)
cplx.recip([1e-170, 0])                              -> [1e170, 0]            (was DIV0)
num.linspace(-1e308, 1e308, 3)                       -> [-1e308, 0, 1e308]    (was [null, null, null])
```

## Behaviour changes

Fixes change results only where they were wrong; everything that was right
keeps its value (the frozen formula runs first, and iterative loops stop
where they stopped). Two contracts change on purpose:

- a request that never answered now answers (`INTERNAL`, `-32700`);
- `series.chebyshev_eval` with no coefficients is `ARG`.

The frozen expression operations (`expr.eval`, `num.integrate`, `ode.*` ...)
keep their grammar, which has no functions and reads `-2^2` as 4; see
`KNOWN_ISSUES.md`.

## Verification

All CI gates on the release commit, including six new reference files
(`verify/themes/numeric_*.py`: 1,058 value cases, 421 error cases, 45
properties; mpmath at 50 digits for special functions), the transport check,
`selftest` with 30 checks, golden 527/527, the frozen full audit, the
statistics verifier against scipy, value-coverage floors (887 of 1,404) and
six discovery gates (numeric held-out top-1 47.7 %, top-5 77.3 %). Paired A/B
against v2.1.1: no per-call difference outside +/-2 % (median ratio 0.9997);
cold start ratio 0.978.

Details: `docs/THEME_NUMERIC.md` in the source repository.

## License

Apache License 2.0.
