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

### Graded matrices are still called singular (theme v2.4)

diag(1e100, 1e-100) and similar: one power-of-two scale cannot bring every
entry near 1, so the frozen pivot tests (now relative to the largest entry)
still reject them. Recorded in `docs/THEME_LINALG.md`.

### `thermo.convection` and `thermo.thermal_stress` lose extreme products (found by `gaps_v215.py`)

Both form (a b) c. When the partial product a b leaves the double range the answer
is NONFINITE (`[1e200, 1e200, 1e-200]`, exact result 1e200) or a silent 0.0
(`[1e-200, 1e-200, 1e300]`, exact result 1e-100), although the exact product is an
ordinary double; near the subnormal range the result is off by up to 1.1e-5
relative. It needs |a b| above 1.8e308 or below 2.2e-308, so engineering magnitudes
are not affected. 31 cases are recorded as KNOWN_DEFECTS in
`verify/themes/gaps_v215.py`. Not fixed in v2.15, whose results are byte-identical
to v2.14.0; the fix (scaled multiplication in `fixes_physics_v2.rs`) is planned for
v2.16 (`docs/ROADMAP.md`, carry-over).

### `expr.eval` answers ARG for a non-string `e` (theme v2.14)

`expr.eval` with `e` as a number, null or a list answers ARG where the rule for a wrong
JSON type is TYPE (user operations answer TYPE since v2.14). The check is in
`src/server.rs`, a frozen v1.2 artifact; the v3 dispatcher is the place to fix it.

### Several processes on one UDO store lose definitions (theme v2.14)

Unsupported, as documented: three processes defining 20 operations each on one
`YEKATERINA_HOME` all answered success, and 20 of the 60 survived a reload. Run one
server per home. A lock file would make the misuse visible (v3).

## Resolved since the last snapshot

### Per-call cost drift since v2.6 (O6) — fixed in v2.15
Every `yk.compute` matched the opcode against each `fixes_*_v2` layer, the
CAD modules and the v2 math modules in turn (about 400 string compares for an
operation no layer claims, such as `math.add`), and the physics and data fix
layers copied the arguments of `time.*` / `data.*` aliases of `unit.*`
operations they can never fix. `engine_v15` now calls each module only for
the opcode families it owns, in the earlier order (`docs/THEME_PERF_ROUTING.md`).
Results are byte-identical (`scripts/identity_ab.py`). Paired against v2.5.0
on a quiet machine (`bench/ab_gate.py`, 2026-12-26): median 6.4 % faster over 56 cases,
`batch.scalar_10000_chunked` -11.8 %, `cheap.*` -2.4 to -6.3 %, no decidable case slower.

### Expressions and user operations (theme v2.14) — fixed

Non-finite intermediate values in expressions, composite chains deeper than 32,
wrong-typed `op` / `expr` / `pipe` fields and snapshot writes by no-op mutations
(`docs/THEME_EXPR_UDO.md`).


### SVD, singularity thresholds and vector overflow (theme v2.4) — fixed

62 defects; old and new values in `docs/THEME_LINALG.md`.

### `prob.normal_cdf` accuracy and the `mae` alias (theme v2.3) — fixed

`prob.normal_cdf` uses erfc (it was accurate to about 1e-7 and 0 below -8.3
sd); the aliases `mae`, `mse`, `rmse`, `sse`, `residuals` run `stat.*`, the
error between two lists. 86 statistics and probability defects fixed with
them (`docs/THEME_STATS.md`).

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

### The source integrity record was not checked in CI — fixed in v2.7
`static_audit_v12.py` verified `SOURCE_INTEGRITY_V12.txt` but CI does not run
it, so the release commits of v2.2 to v2.5 bumped `Cargo.toml` and `README.md`
without regenerating the record. `static_audit_v15.py` (run by CI) now checks
every pinned file.

### Hidden aliases missed physics fixes — fixed in v2.9
`fixes_physics_v2` matched canonical opcodes only, so from v2.6 to v2.8 a
hidden alias of a fixed operation (for example `phys.wave_speed`) could still
return the pre-fix answer at extreme inputs. Aliases now resolve to their
canonical operation first (hashed lookup, so the per-call cost stays inside
the +/-2 % gate).

## Known limitations

- **Conventions kept on purpose (themes v2.6 - v2.10):** the Coulomb constant
  is the CODATA 2018 value 8.9875517923e9; Airy and Rayleigh use the textbook
  coefficient 1.22 (exact first zero 1.21967); speed of sound in air is the
  linearization 331.3 + 0.606 T; pKw = 14; the YIQ matrix pair is the
  published 3-decimal one (not mutually inverse).
- **Geodesy limits (v2.9):** Vincenty azimuths of lines shorter than about
  4 m lose accuracy (about 7e-10 m / length; distances stay exact); the
  inverse reports NO_CONVERGE for nearly antipodal points (Karney's algorithm
  is not implemented); `geod.utm_to_latlon` refuses results outside the UTM
  band [-80.5, 84.5].
- **Paired speed runs on this machine (v2.15):** the development laptop
  (i7-13620H) mixes performance and efficiency cores; one server process can
  spend a whole run on slower cores, which made two builds look 5-7 % apart
  on a case that runs no operation. Use `bench/ab_gate.py --sessions 5
  --affinity 0-11 --priority above` and an A/A run first; single-request
  cases (about 0.07 ms) still vary by several percent between A/A runs.
- **IPv6 coverage (v2.10):** `net.cidr_normalize`, `net.supernet`,
  `net.cidr_split` and `net.cidr_merge` take IPv6; the other `net` helpers are
  IPv4-only, as their argument names say.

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
