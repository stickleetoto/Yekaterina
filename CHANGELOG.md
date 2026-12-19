# Changelog

## v2.4.1 — Matrix exponential and rotations (2026-12-20)

- `mat.expm` (scaling and squaring with the [13/13] Pade approximant, as scipy.linalg.expm).
- Rotation helpers with stated conventions: quaternions `[w, x, y, z]`, Euler angles in all 12 axis orders, extrinsic (lowercase) and intrinsic (uppercase) as scipy, checked against scipy's Rotation for every sequence. 1,530 -> 1,536 operations; MCP surface unchanged.

## v2.4.0 — Linear algebra and vectors (2026-12-20)

- Every linear-algebra operation (111) value-checked with tolerances scaled by the condition number; 62 defects fixed.
- SVD by one-sided Jacobi on A (was the eigenvalues of A^T A): correct rank, nullity, pseudoinverse, condition number, least squares and PCA for singular and ill-conditioned matrices.
- Relative singularity thresholds (small well-conditioned matrices were SINGULAR or of determinant 0); vectors and frames without overflow, underflow or null results; QR orthogonal to working precision.

## v2.3.0 — Statistics and probability (2026-12-20)

- Every statistics operation (263) value-checked against scipy, statsmodels, mpmath or exact references; 86 defects fixed.
- `mae`, `mse`, `rmse`, `sse`, `residuals` now mean the error between two lists (`stat.*`); `prob.normal_cdf` uses erfc (was accurate to ~1e-7).
- Discrete distributions by Loader's algorithm (no overflow, no k <= 170 limit), accurate Student t at extreme arguments, quantiles without bracket caps, extreme and constant data handled in descriptive statistics.
- Added `stat.quantile_method`, `stat.weighted_variance`, `stat.bootstrap_ci`, `test.shapiro_wilk` and nine distribution survival / quantile functions. 1,517 -> 1,530 operations; MCP surface unchanged.

## v2.2.0 — Numerical methods (2026-12-20)

- Every request is answered: a panicking operation returns `INTERNAL`, a line that is not JSON (or a number outside f64) gets JSON-RPC `-32700`; both used to get no reply.
- Special functions accurate to about 1e-15: digamma/trigamma (were ~1e-10 off), gamma_p/gamma_q/beta_inc (silent iteration cap; also the chi-square, t, F, gamma distributions), beta, Lambert W near -1/e.
- 36 more numerical fixes: no `null` inside results, no intermediate overflow, optimizers no longer report convergence for a diverged iterate, scaled complex arithmetic.
- Added `num.root_brent`, `num.integrate_adaptive` (infinite limits, error estimate), `alg.poly_roots`, `cplx.poly_roots`, `cplx.poly_eval`, with an expression language that has functions. 1,512 -> 1,517 operations; MCP surface unchanged.

## v2.1.1 — Math: number theory, fractions, radix (2026-12-20)

- Prime operations (`alg.is_prime`, `prime_factors`, `totient`, ...) on numbers near 2^64: 3-5 s -> under 2 ms (Miller-Rabin, Pollard rho), same results.
- `int.*` and `dec.*` reject '_' inside numbers ("1__0" was read as 10).
- 10 operations added: `int.mod_add/sub/mul/sqrt`, `int.crt`, `alg.carmichael`, `frac.pow`, `frac.cmp`, `frac.from_continued_fraction`, `base.convert_fraction`. 1,502 -> 1,512 operations; MCP surface unchanged.

## v2.1.0 — Math (2026-12-20)

- Every math operation (174, eight families) value-checked against independent references: 814 value cases, 469 error cases, 40 properties.
- Thirteen defects fixed, among them a hang on `alg.floor_div(-2^63, -1)`, figurate numbers wrapping near 2^64, `math.round(2.675, 2)` = 2.68, exponent notation from `dec.*`; JSON float arguments now read exactly.
- 16 operations added: inverse hyperbolics, `log1p`, `expm1`, `nth_root`, prime sieve, n-th prime, exact fractions `frac.*`. 1,486 -> 1,502 operations; MCP surface unchanged.

## v2.0.0 — Platform (2026-12-20)

- Opens the verified-core line: each v2 minor version value-checks one domain against independent references.
- `yekaterina selftest` (24 operations checked against values from their definitions), `--version`, `--help`.
- Value-check coverage measured and gated per family: 726 of 1,373 visible operations today.
- No operation added, removed or renamed; no result changed; MCP surface unchanged.

## v1.5.1 — Search release (2026-12-20)

- `yk.find` finds operations from ordinary sentences: held-out top-1 13.0 % -> 73.9 % (top-5 15.9 % -> 91.3 %); keywords 65.2 % -> 78.3 % (top-5 98.6 %). CAD discovery and every earlier result unchanged.
- Word matching over all operations and 983 new descriptive summaries written from the implementations.
- No operation added, removed or renamed; no result changed. Per-call speed equal to v1.5.0; `yk.find` faster after the first query in a process.
- Releases are now published by one `promote` workflow for every version.

## v1.5.0 — CAD release (2026-12-14)

- First release under the Apache License 2.0, built from `dev/v1.5` of this repository.
- Expanded the operation set from **1,429 to 1,486** with **57 CAD operations**: 2D geometry, ISO 286 limits and fits, sheet metal, ISO metric threads and clearance holes, section properties, and 3D planes, segments, rotation and triangle meshes.
- `yk.find` finds CAD operations from ordinary phrasing: 84.2 % top-1 and 98.2 % top-5 on 57 held-out requests; general results keep their order.
- `yk.spec` reports real argument names for 320 operations that showed `args...`; `yk.find` no longer lists 113 duplicate operations.
- 18 operations return `DOMAIN` for a negative value of a quantity that cannot be negative.
- Preserved exactly **3** MCP tools, the **412 tokens / 1,725 bytes** schema and the MCP `initialize` version **1.0.0**.
- Golden **527/527**, frozen v1.2 Full Capability Audit **1,410/1,410** `--strict`; per-call speed matches v1.4.0 in a paired A/B benchmark.

## v1.3.0 — Transformer-native stable expansion

- Promoted the verified v1.3.0 source line from `stickleetoto/Yekaterina-Dev` at `6955d707c63efccdcf721e8369462cea9ee8d965`.
- Expanded the registered built-in/control operation set from **1,410 to 1,425**.
- Added **15 native `xfmr.*` operations** covering transformer material/interpolation/thermal/basic geometry, winding-field/leakage/AC-loss calculations, and deterministic candidate evaluation/ranking.
- Preserved exactly **3** exposed MCP tools: `yk.compute`, `yk.find`, `yk.spec`.
- Preserved the MCP schema footprint at **412 tokens / 1,725 bytes** and the compatibility-gated MCP `initialize` version at **1.0.0**.
- Preserved every v1.2 canonical operation and its ordering through a frozen 1,410-operation legacy registry/engine baseline.
- Golden correctness regression: **527/527** retained.
- Frozen v1.2 Full Capability Audit: **1,410/1,410** under `--strict` retained.
- Added real-process transformer runtime verification for the promoted 15-operation surface.
- Finalization gates passed on the promoted source commit: v1.3 static audit, aggregate manifest, locked Rust tests, Clippy, release build, MCP demo, transformer runtime verification, v1.2 independent reference verifiers, Golden regression, frozen full audit, and benchmark invariants.
- Default worker count remains **1** and parallel batch execution remains opt-in.

## v1.2.0 — Stable operation expansion

- Promoted the verified `v1.2.0-rc1` source line from `stickleetoto/Yekaterina-Dev` at `9019194af02f7b9cbe72c5a232e753e236a84b4f`.
- Expanded the registered built-in/control operation set from **1,215 to 1,410**.
- Kept exactly **3** exposed MCP tools: `yk.compute`, `yk.find`, `yk.spec`.
- Kept the MCP schema footprint at **412 tokens / 1,725 bytes**.
- Added exact/applied arithmetic, statistical inference, multiplicity/post-hoc/effect-size, and risk-measure families.
- Included the v1.1 ordered parallel batch infrastructure while keeping the default worker count at 1.
- Fixed the v1.1 `expr.eval` worker-classification defect.
- Golden correctness: **527/527**.
- Full Capability Audit: **1,410/1,410** under `--strict`.
- Rust test executions: **386 / 0 failures**; `cargo clippy --locked --all-targets` PASS.
- Independent v1.2 verifiers: 164 operation assertions, 961 statistics reference checks, and 577 multiplicity/effect-size assertions.
- MCP showcase demo: `DEMO PASS`.
- Mutation gates: **6/6** caught.
- MCP `initialize` advertised version remains **1.0.0** deliberately for client compatibility.

## v1.0.0 — Frozen V1 baseline

- Promoted the fully verified alpha.12-hotfix9 runtime to V1.
- 1,215 registered built-in/control opcodes.
- Exactly 3 exposed MCP tools: `yk.compute`, `yk.find`, `yk.spec`.
- 527/527 MCP Golden correctness cases.
- 1,215/1,215 live `yk.spec` coverage.
- 1,215/1,215 live MCP execution fixture coverage.
- 1,215/1,215 clean replay / return-type contract coverage.
- Self-regression hard gate: PASS; verdict: CURRENT WINS.
