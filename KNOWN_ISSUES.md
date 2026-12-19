# KNOWN_ISSUES.md

> Only issues verifiable from the code, tests, comments or `docs/`. Each entry
> says how it was established. No speculation.

## Confirmed

### `yk.find` rarely finds a general operation from a sentence

Measured on a stratified sample of 197 operations outside the CAD layer
(`docs/V15_DISCOVERY_MEASUREMENT.md`). On v1.5.0 a sentence request found the
intended operation first 8.6 % (tuning) and 13.0 % (held-out) of the time.
The word matcher for all operations and v1.5 summaries for 983 operations
raised the held-out rate to 73.9 % (sentences) and 78.3 % (keywords). Remaining
cause: the CAD pass ranks a partial CAD match ahead of a complete general one
("midpoint of two 2d points" lists `geo.mirror_points` first); a fix cost one
CAD held-out request and was reverted. Gated in CI at the current level.

### `prob.normal_cdf` is accurate to about 1e-7 and disagrees with `prob.normal_sf`

`prob.normal_cdf` (and `prob.normal_interval`) use the Abramowitz-Stegun erf
approximation: at x = 1.96 it returns 0.9750021738917761 against
0.9750021048517796 (error 6.9e-8), while `1 - prob.normal_sf(1.96)` is exact to
1e-16 (`libm::erfc`). Found while writing summaries (2026-12-16); the frozen
v1.2 implementation is unchanged and the summary states the accuracy.

### The alias `mae` runs `reg.mae`, not `stat.mae`

Both declare the alias `mae`; `reg.mae` is registered first, so `mae` runs the
mean absolute residual of the least-squares line fitted to y on x
(`mae([1,2,3,4],[2,4,5,8])` = 0.35), not the mean absolute error between two
lists (`stat.mae` = 2.25). `reg.mse`, `reg.rmse` and `reg.sse` are likewise
residual statistics of the fitted line; their summaries say so. Changing the
alias would change behaviour and is left for a deliberate decision.

### `geod.deg_to_dms` loses the sign between -1 and 0 degrees

`geod.deg_to_dms(-0.5)` returns `[-0.0, 30.0, 0.0]`, which reads as +0°30'0",
and `geod.deg_to_dms(12.5042)` returns seconds `15.120000000003131`. The v1.5
`unit.deg_to_dms` returns a sign flag and rounded seconds (`-0°30'0"`,
`15.12`). Found while measuring discovery (2026-12-16); `yk.find` ranks the
v1.5 operation first on ties. The frozen v1.2 implementation is unchanged.

### Minor error codes in `disc.*` (found by theme v2.1)

`verify/themes/math_number_theory.py` records them: `disc.digit_sum` and
`disc.digital_root` answer `TYPE` instead of `LIMIT` for a string of more than
a million digits, and `disc.weak_compositions` and `disc.multiset` answer
`DOMAIN` instead of `LIMIT` when the result would overflow near 2^64. The
values are never wrong; only the error code differs from the contract.

### `alg.crt_pair` and `int.crt` overlap (found by theme v2.1.1)

`alg.crt_pair` (two congruences, u64) predates `int.crt` (any number of
congruences, big integers, moduli need not be coprime). `yk.find` often lists
`alg.crt_pair` first for "chinese remainder theorem"
(`full_audit/discovery_v211_holdout.json`). Both are correct where both apply.

### The frozen expression grammar reads `-2^2` as 4 and has no functions (found by theme v2.2)

`expr.eval`, `num.integrate`, `num.bisect`, `num.newton`, `ode.*`,
`optimize.*` and `series.*` parse expressions with `src/formula.rs`, where unary
minus binds tighter than `^` (`-x^2` is x^2, so `exp(-x^2)` style integrands
silently change sign) and there are no functions or constants. The v2.2
solvers use `src/expr_v2.rs`, which follows mathematical precedence and has
functions (`docs/THEME_NUMERIC.md`). Moving the frozen operations to it would
change results for expressions that use `-a^b`; deferred to a later theme with
a migration note.

### Iteration-limit contract differs between solvers (found by theme v2.2)

`optimize.golden_section` and `optimize.line_search1d` return
`converged: false` at `max_iter`; `brent`, `newton`, the gradient descents,
`nelder_mead2d`, `bfgs2d`, `bracket` and `ode.rk45` return `NO_CONVERGE`.
Pinned as is by `verify/themes/numeric_solvers.py`.

### Numeric discovery from sentences is weak (theme v2.2)

`full_audit/discovery_v22_numeric_holdout.json`: sentences top-1 40.5 %,
keywords 85.7 %. Gated at this level.

## Resolved since the last snapshot

### Requests that never answered, and 52 numerical defects (theme v2.2) — fixed

Panics and undecodable request lines now answer (`INTERNAL`, `-32700`);
special-function accuracy, silent iteration caps, null in lists and complex
scaling are fixed. Old and new values in `docs/THEME_NUMERIC.md`.


### Thirteen math defects (theme v2.1) and slow prime operations (v2.1.1) — fixed

Found by the reference files in `verify/themes/`; old and new values in
`docs/THEME_MATH.md`. Fixed in `src/fixes_v2.rs` and `src/numtheory_v2.rs`.


### `expr.eval` in a parallel wave returned `NYI` — fixed
The static finding was confirmed by execution before being acted on:
`[["signal.dft", <256 samples>], ["expr.eval", {"e":"1+1"}]]` returned `2.0` at
`--workers 1` and `{"e":"NYI"}` at `--workers 2` and `4`.

`safety::classify` now returns `Serialized` for every operation with a dispatcher
arm, with no exception. The unit test that asserted the opposite -- that
`expr.eval` was the one pure control operation -- pinned the bug rather than
catching it and was replaced by one asserting that no control operation is pure,
plus a second checking the real invariant directly. Two batch shapes containing a
control operation inside a distributed run were added to
`server::tests::batch_results_are_identical_at_every_worker_count`, which had
twelve shapes and none of that kind. Reintroducing the old classification makes
them fail with `shape "control op inside a distributed run" differs at
workers=2`, so the regression is pinned rather than assumed.
See `docs/V11_SAFETY_MODEL.md`.

### `advanced_stats` would have swallowed new `test.*` and `reg.*` operations — fixed
`advanced_stats::execute` claims both prefixes with `op.starts_with` and returns
`Some(Err("OP"))` for anything it does not implement, so `.or_else` never ran and
the first 27 operations added to `test.*` all returned `OP`.
`engine::dispatch_module` now asks `inference::execute` first; it matches an
explicit list, so it cannot shadow an operation that already worked.

### `SOURCE_INTEGRITY_V12.txt` was stale — regenerated
`scripts/gen_source_integrity_v12.py` was run once the batch settled;
`scripts/static_audit_v12.py` passes on this tree.

### Documentation lagged the tree — closed
`CHANGELOG.md` and `docs/` describe all 1,387 operations, and
`docs/V12_STATISTICS.md` covers the inference batch.

## Known limitations

- **Pipelines are sequential.** No parallelism, capped at `MAX_PIPE` 256 steps,
  and only the last value is returned unless `all` is set.
- **Parallelism helps a narrow class.** 1.75×/2.98×/3.69× at 2/4/8 workers on
  `integrate1000_x64`, 1.69×/2.72×/2.98× on `mixed_skew_16`; efficiency falls to
  37–46% at 8 workers. Every other measured workload is neutral within ±2%.
  `docs/V11_PARALLEL_MODEL.md`.
- **A panicking operation still kills the request.** The pool contains the panic
  so the worker thread survives, but the payload is resumed on the request task,
  which dies with no response sent — deliberately identical to v1.0.0.
  `src/pool.rs` module doc.
- **`MAX_AUTO_WORKERS` is 8**, deliberately conservative, because each in-flight
  job may hold a large intermediate `Value`.
- **Hard request/result ceilings**, returned as `LIMIT` / `OUT_LIMIT`:
  `MAX_BATCH` 1024, `MAX_PIPE` 256, `MAX_UDO_DEPTH` 32, `MAX_VALUE_NODES` 200,000,
  `MAX_STRING_BYTES` 1,000,000, `MAX_RESULT_NODES` 100,000, `MAX_RESULT_BYTES`
  1,000,000, `MAX_USER_OPS` 4096, `MAX_COMPOSITE_STEPS` 256, `MAX_PACK_OPS` 1024,
  `MAX_EXPR_LEN` 4096, `MAX_PARAMS` 32, `MAX_DEPTH` 64.
- **`alg.*` modular and combinatorial operations are capped** at `u64` / `i64` /
  `u128` and return `LIMIT` or `TYPE` above that. The uncapped path is `int.*`.
- **`storage::load` silently falls back.** A corrupt or unparseable newest
  snapshot is skipped in favour of an older generation, and an empty registry is
  returned if none loads. No error surfaces to the client.
- **Only 3 snapshot generations are kept** (`KEEP_SNAPSHOTS`).
- **~120 pre-existing clippy style warnings** in the frozen v1.0.0 numerical
  modules, 116 of them `suspicious_else_formatting`. `cargo clippy --locked
  --all-targets` still exits 0. New modules carry zero warnings.
- **The advertised MCP version is `1.0.0` while the crate is 1.2.0.** Intentional
  and gated, but it does mean `initialize` does not identify the build.
- **Tests are split across two linking styles.** The v1.0.0 corpus uses
  `#[path = "../src/x.rs"]` includes; only `benches/micro.rs` and newer code link
  the library target. A module included by `#[path]` is compiled twice.

## Intentionally deferred

- **Phase 8, pipeline parallelism** — deferred in
  `docs/V11_DEVELOPMENT_STATUS.md`: measured 1.66 µs/step, so the available gain
  is small against real correctness risk.
- **`DEFAULT_WORKERS = 1`** — raising it is a deliberate release decision, not a
  default to drift into (`src/main.rs`).
- **`OperationSource::Wasm`** — declared, `#[allow(dead_code)]`, no Wasm
  operation exists.
- **`udo.reset`** — named in `src/safety.rs:242` as a plausible future control
  operation, not added.
- **A second `pool` backend** — `Job` / `JobResult` are plain owned data
  specifically as the seam a process or remote backend would attach to, but no
  trait hierarchy is introduced because the audit forbids spawning a subprocess,
  so a second implementation cannot exist yet (`src/pool.rs` module doc).
- **`dec.sqrt`** — dropped on principle; `dec.pow` refuses negative exponents.
- **Style cleanup of the frozen numerical modules** — refused as churn.
