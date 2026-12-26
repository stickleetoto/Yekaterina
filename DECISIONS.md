# DECISIONS.md

> Only decisions whose reason is stated in the code or in `docs/`. Nothing here
> is inferred. Each entry cites where the reason is recorded.

## Operations are never enumerated in the MCP schema

**Decision:** exactly three tools; the 1,370-opcode table is reachable only
through `yk.find` and `yk.spec`.
**Reason:** `tools/list` never enumerated operations, so adding operations costs
the model nothing until it asks. The schema footprint stayed at 412 tokens /
1,725 bytes across 1,215 → 1,318 operations. — `CHANGELOG.md`, `docs/V12_OPERATIONS.md`
**Reconsider only if:** the token budget stops being the binding constraint.

## Safety is derived from the dispatcher, not from per-operation metadata

**Decision:** `safety::classify` reads `safety::control_op`, the same function
`server.rs` dispatches on. No prefix matching, no per-operation annotation.
**Reason:** `engine::execute` takes no `&self`, so anything routed there is pure
*by type*. Statefulness therefore requires a dispatcher arm, and a dispatcher arm
requires a `ControlOp` variant — a stateful operation someone forgot to classify
would simply not work rather than silently race. Classifier and dispatcher being
the same code means they cannot drift apart. Zero churn in `registry.rs`, so all
frozen audits keep working. — `src/safety.rs` module doc, `docs/V11_SAFETY_MODEL.md`
**Reconsider only if:** `engine::execute` ever needs a state parameter.

## Default is `Serialized` (fail-closed)

**Decision:** unregistered opcodes, user formulas, composites and pack operations
are all `Serialized`.
**Reason:** `Pure` must follow from a positive structural fact, never from
"nothing matched". A mutation test that deleted one `control_op` arm initially
*passed* the audit — the check searched all of `safety.rs` and the opcode still
appeared in `ControlOp::opcode()`. The check now parses the `control_op` body
specifically. — `src/safety.rs` module doc, `docs/V11_DEVELOPMENT_STATUS.md`

## The cost model scores compute and payload separately

**Decision:** `scheduler::Cost` carries two numbers; a run is distributed only
when compute is both absolutely large (`>= 50_000`) and large relative to payload
(`>= payload * 20`).
**Reason:** the first model scored `cost_class * argument_size` and was **ordered
wrongly** against the 1/2/4/8 worker sweep — 16× `signal.dft(256)` scored 131,592
and measured 0.40×, while 4× `stat.sum(10000)` scored 320,032 and measured 1.07×.
No threshold can separate those, because argument size conflates O(n²)
trigonometry on a small payload with trivial arithmetic whose time goes into
serial parsing. — `src/scheduler.rs` doc comment on `estimated_cost`,
`docs/V11_PARALLEL_MODEL.md`

## The scheduler may use prefix heuristics; `safety.rs` may not

**Decision:** the scheduler reads the cost column of the operation table, a
class given by family in v1; `safety.rs` reads neither it nor any prefix.
**Reason:** a wrong cost estimate can only pick a worse schedule, never a
different result. A wrong safety classification is a race.
— `src/safety.rs` module doc, `src/scheduler.rs` doc comment on `estimated_cost`

## `DEFAULT_WORKERS = 1`

**Decision:** parallelism is opt-in via `--workers N|auto` or `YEKATERINA_WORKERS`.
**Reason:** measured benefit is real but narrow — 1.75×–3.69× on two workloads,
every other workload neutral within ±2%. Compatibility and predictability come
first. `MAX_AUTO_WORKERS` is capped at 8 because each in-flight job may hold a
large intermediate `Value`, so worker count is also a memory multiplier.
— `src/main.rs`, `src/pool.rs`, `docs/V11_DEVELOPMENT_STATUS.md`

## Unparseable `--workers` is a hard error, not a fallback

**Decision:** exit code 2 with a message on stderr.
**Reason:** a client that asked for four workers and got one should be told.
Diagnostics go to stderr because stdout carries the MCP protocol.
— `src/main.rs`

## OS threads, not tokio tasks

**Decision:** `src/pool.rs` creates real threads, parked on a condvar, created
once rather than per request; it is the only module allowed to do so.
**Reason:** compute here is CPU-bound and unyielding — `signal.dft` over 2,048
samples took 47 ms on the frozen baseline — and running that on a runtime worker
blocks the I/O driver and the response sink. Ad-hoc threading elsewhere is how
ordering bugs enter a codebase that currently has none, so the audit forbids it.
— `src/pool.rs` module doc

## `panic = "unwind"` in the release profile

**Decision:** left at the default despite `lto = "fat"` and `codegen-units = 1`.
**Reason:** the worker pool must contain a panicking job rather than aborting the
process. Jobs run under `catch_unwind`; the payload is carried back and resumed
on the request task, reproducing v1.0.0 behaviour exactly — the task dies, no
response is sent, the server survives. — `Cargo.toml`, `src/pool.rs` module doc

## `lto = "fat"` over `thin`

**Decision:** fat LTO.
**Reason:** measured — 4.8% faster (median, 2/7 cases slower) *and* 258 KB
smaller. Binary went 5,468,160 → 4,286,464 B, which is 536 KB below v1.0.0
despite the added library target. Build time 44 s → 124 s.
— `docs/V11_DEVELOPMENT_STATUS.md`

## The registry is copy-on-write behind an `Arc`

**Decision:** readers clone an `Arc` once; a composite runs entirely against that
snapshot. The snapshot is taken lazily at the dynamic lookup.
**Reason:** v1.0.0 took a fresh read lock per lookup, including once per composite
step, so a concurrent `udo.remove` or `udo.import` between two steps let a
composite observe two registry versions. Reachable in v1.0.0 — `rmcp` dispatches
every `tools/call` as an independent task — and hidden only by the serial request
pattern of stdio clients. Holding one read guard across the composite is not a
fix: tokio's `RwLock` is write-preferring, so a second read acquisition from the
same task while a writer waits would deadlock. Taking the snapshot eagerly cost a
lock acquisition per batch item and measured 5% slower on a 1,000-item batch.
— `src/server.rs` doc comment on `Yekaterina::user_ops`

## Persist before publishing, behind a store gate

**Decision:** `mutate_registry` clones, applies, calls `storage::save`, then swaps
the `Arc`. Ordering is enforced by a dedicated mutex, not the registry lock.
**Reason:** v1.0.0 mutated the live registry, wrote, and rolled back on failure —
holding the registry write lock across the fsync and leaving a window where
memory and disk disagreed. The new order reaches the same observable outcome with
the write lock held only for the swap. Concurrent read tail latency improved 6.4×
(p99 29.0 ms → 4.6 ms). — `src/server.rs`, `docs/V11_DEVELOPMENT_STATUS.md`

## Result order is structural, never recovered by sorting

**Decision:** wave results are written into slots keyed by input index.
**Reason:** so completion order is structurally unable to leak out.
— `src/scheduler.rs` module doc, `src/pool.rs` doc comment on `Job::index`

## Argument resolution borrows when it can

**Decision:** `resolve_args` returns `Cow::Borrowed` when no `$`-prefixed string
appears in the argument tree.
**Reason:** v1.0.0 rebuilt the tree unconditionally, so a single 10,000-element
array argument was deep-copied on every item even with no references present —
and `parse_step` had already copied it once before that. Measured 0.839× on
10,000-element arguments and 0.749× on pipeline-256; the substituting path is
neutral at 0.995×. — `src/server.rs` doc comment on `resolve_args`

## `ResultBudget` folds incrementally

**Decision:** each appended value is charged once instead of replaying the whole
result vector.
**Reason:** the v1.0.0 form was a fold recomputed from scratch per step, so
validation cost grew quadratically: 40× the items cost 77× the time against
roughly 2 µs of actual compute per item. The traversal order and saturation
behaviour of `measure_value` are frozen because they determine *which item index*
first crosses a limit. — `src/limits.rs` module doc

## The advertised MCP version stays `1.0.0` and is now gated

**Decision:** the crate is 1.2.0; `#[tool_handler(version = "1.0.0")]` is
unchanged, and the whole block — name, version, instructions — is hash-pinned.
**Reason:** the release objective was "without changing what the LLM sees", and
`initialize` output is exactly what the LLM sees. The gate exists because nothing
covered that literal before: the instructions string sits in the same annotation
and could have been reworded with nothing noticing. Verified by mutation —
bumping the version, rewording the instructions, and renaming the server were
each caught. — `docs/V11_DEVELOPMENT_STATUS.md`
**Reconsider only if:** the owner decides `initialize` should report the crate
version; it is a one-line change plus the pinned hash, and it changes observable
output.

## Exact families reject inexact results

**Decision:** `dec.sqrt` was dropped; `dec.pow` refuses a negative exponent.
**Reason:** a square root is irrational and the family's contract is that every
result is exact. `math.sqrt` already covers the approximate case.
— `docs/V12_OPERATIONS.md`

## `int.*` extends `alg.*` rather than duplicating it

**Decision:** `int.mod_pow`, `int.mod_inverse` and friends were added even though
`alg.*` has same-named operations.
**Reason:** reading the implementations showed every `alg.*` version is capped at
`u64`, `i64` or `u128` and returns `LIMIT` or `TYPE` above that; the `int.*`
versions have no ceiling. A test does modular exponentiation with a 128-bit
modulus that `alg.mod_pow` cannot accept. — `docs/V12_OPERATIONS.md`

## Duplicate names are removed, not shipped

**Decision:** eight of 112 drafted operations were dropped as duplicates
(`pct.error`, `geo.sphere_volume`, `geo.sphere_area`, `geo.circle_arc`,
`vec.project`, `vec.mean` / `min` / `max`).
**Reason:** a second name for an existing operation makes `yk.find` worse, not
better — it splits results for one concept across two entries and gives the model
a choice that does not matter. Reuse across families is allowed only when the
*type* differs (`vec.lerp` vs `math.lerp`). — `docs/V12_OPERATIONS.md`

## `fin.irr` uses bisection, not Newton

**Decision:** fixed bracket, fixed iteration count.
**Reason:** it is then a pure function of its input on every platform. Newton
would converge faster but would make the result depend on the starting guess and
the floating-point path — not a trade worth making in an engine whose contract is
byte-identical output. — `docs/V12_OPERATIONS.md`

## Tail probabilities come from survival functions

**Decision:** `src/inference.rs` uses `*_sf` throughout rather than `1 - cdf`.
**Reason:** a p-value is a tail probability, and that is exactly where the
subtraction throws away the digits that matter. — `src/inference.rs` module doc

## `inference` is asked before `stats` and `advanced_stats`

**Decision:** dispatch order for the `stat` / `reg` / `test` prefixes.
**Reason:** `advanced_stats` claims those whole prefixes and would answer `OP` for
anything it does not itself implement, swallowing every operation added later.
`inference` matches an explicit list, so going first cannot shadow an existing
operation. — `src/engine.rs:119`

## The crate gained a library target for v1.1

**Decision:** `src/lib.rs` exists; `benches/micro.rs` links against it. The
v1.0.0 test corpus deliberately keeps its `#[path]` includes.
**Reason:** v1.0.0 was binary-only, so tests had to textually include sources and
the engine could not be benchmarked in-process at all. Leaving the old tests on
`#[path]` keeps them proving what they proved before. — `src/lib.rs` module doc

## Clippy warnings in frozen numerical modules are left alone

**Decision:** ~120 pre-existing style lints (116 of them
`suspicious_else_formatting`) are not fixed.
**Reason:** editing frozen numerical code for style is exactly the churn the
release forbids. Zero warnings are allowed in any new module.
— `docs/V11_DEVELOPMENT_STATUS.md`

## Fixtures for new operations are explicit, not inferred

**Decision:** every new operation carries a fixture in
`full_audit/fixtures_v12.json` rather than relying on the runner's 192-candidate
inference sweep.
**Reason:** discovery becomes a lookup instead of a search, and the fixture
doubles as the documented example. Kept out of `overrides_alpha12.json` because
that file's own gate requires it to hold exactly the 85 deep-family operations.
— `docs/V12_OPERATIONS.md`

## `Cargo.lock` is validated, not regenerated, in CI

**Decision:** no `cargo generate-lockfile` step before the `--locked` builds.
**Reason:** regenerating first made every later `--locked` step check the freshly
generated file instead, defeating the reproducibility guarantee the exact version
pins exist to provide. — `.github/workflows/ci.yml`

## Serialized means "a worker cannot run it", not "it has state"

**Decision:** `safety::classify` returns `Serialized` for every operation with a
dispatcher arm, including the stateless `expr.eval`. No exception.
**Reason:** v1.1 classified `expr.eval` as `Pure` because it reads only its
arguments. That is true and irrelevant: a worker runs a job through
`engine::execute`, which has no `expr.eval` arm, so a distributed batch returned
`NYI` at more than one worker. The classification carries reachability, not
purity. — `src/safety.rs`, `docs/V11_SAFETY_MODEL.md`

## Tail probabilities are computed, never subtracted

**Decision:** every distribution ships a survival function beside its CDF, and
quantiles solve the CDF on the lower half and the survival function on the upper
half.
**Reason:** `1 - prob.normal_cdf(10,0,1)` is exactly `0.0` where the true tail is
`7.6e-24`, and solving `cdf(x) = 1 - 1e-8` discards eight digits before the
search starts. The first quantile implementation did form `1 - p` and was caught
by the scipy comparison. — `docs/V12_STATISTICS.md`

## Iterative numerics use fixed iteration counts

**Decision:** the incomplete gamma and beta, every quantile, and `fin.irr` run a
fixed number of steps rather than iterating to a convergence test.
**Reason:** the engine's contract is byte-identical output. A loop whose trip
count depends on the input can differ between platforms. The caps are far above
what convergence needs, so they bound the loop rather than truncate it.
— `src/special_functions.rs`, `src/advanced_probability.rs`

## Statistical references are external and independent

**Decision:** `scripts/verify_statistics.py` checks against scipy, numpy and
mpmath, and CI installs them.
**Reason:** a reimplementation of the same algorithm is not a check on it. Where
scipy and mpmath disagree — three points in the deep tail — mpmath at 50 digits
is the reference and the disagreement is reported rather than absorbed.
— `docs/V12_STATISTICS.md`

## `inference::execute` is asked before `advanced_stats::execute`

**Decision:** the `stat`/`reg`/`test` dispatcher arm tries `inference` first.
**Reason:** `advanced_stats::execute` claims the whole `test.` and `reg.`
prefixes with `op.starts_with` and answers `OP` for anything it does not
implement, which swallowed all 27 new `test.*` operations. `inference` matches an
explicit list, so going first cannot shadow an operation that already worked.
— `src/engine.rs`

## v1.5+ is developed openly under Apache-2.0

**Decision:** Yekaterina source and official binaries are licensed under the
Apache License 2.0, and v1.5+ is developed on public `dev/*` branches of this
repository. The planned private commercial v1.5+ line is dropped (2026-12-10).
**Reason:** the v1.4 source was already public under Apache-2.0 on `dev/v1.4`
while `main` still described a proprietary freeware binary license; the owner
chose to resolve the conflict by going fully open source. — `CURRENT_STATE.md`,
`docs/V14_FREE_COMPATIBILITY_CONTRACT.md` ("Boundary to v1.5+"), `README.md` ("License")
**Reconsider only if:** the owner decides to change the license again.

## Argument names are an overlay, not an edit of the frozen table

**Decision:** the 320 `args...` signatures in `src/registry.rs` are named in
`src/registry_v15.rs`, which lays `args` over the v1.4 aggregate and changes
nothing else. `src/registry.rs` stays byte-identical (2026-12-10).
**Reason:** `src/registry.rs` is pinned by `SOURCE_INTEGRITY_V12.txt` and the
frozen-layer audits; `yk.spec` reports only opcode, argument names and return
type, so unnamed arguments left models guessing order and units. An overlay
fixes what models see without touching audited code or `yk.find` ranking. —
`src/registry_v15.rs` module doc, `scripts/static_audit_v15.py`
**Reconsider only if:** the v1.2 layer is deliberately unfrozen.
**Superseded in v3.0:** one table, `src/operations.rs`; see the last entry.

## CAD geometry joins Core as `geo.*`, in radians

**Decision:** the 17 v1.5 CAD operations (intersections, construction, DXF
bulge arcs, point transforms, hole patterns) are Core operations named `geo.*`,
take points as `[x, y]` and angles in radians counter-clockwise, and return
point lists where zero, one or two points are possible (2026-12-10).
**Reason:** they are general 2D geometry rather than one industry's rules, and
the existing `geo.*`, `frame.*` and `geo.circle_sector_area` already use `[x, y]`
points and radians. Tolerance tables, fits and sheet-metal rules stay pack
candidates per `ROADMAP.md` ("Rare functions become extensions"). —
`src/cad_v15.rs` module doc, `CURRENT_STATE.md`
**Reconsider only if:** degree-based variants prove necessary in practice.

## Duplicates are hidden from `yk.find`, not removed, in v1.x

**Decision:** the 99 operations that give the same result as a canonical
operation for the same concept stay registered and executable but are replaced
by their canonical operation in `yk.find` results (2026-12-10). A query that is
the hidden operation's full opcode still finds it. Removal waits for v2.0.
**Reason:** the compatibility contract keeps existing canonical IDs stable, and
duplicate hits cost the model tokens and choice. Hiding changes only discovery.
Pairs that share a formula but validate input differently are not hidden,
because choosing one is a correctness decision. — `docs/V15_DUPLICATE_AUDIT.md`,
`docs/V14_FREE_COMPATIBILITY_CONTRACT.md`
**Reconsider only if:** a hidden operation turns out to differ from its
canonical on real inputs (`scripts/verify_v15_hidden.py` would fail).

## Physically non-negative inputs are guarded, not patched in frozen modules

**Decision:** an argument for a quantity that cannot be negative (area, mass,
density, resistance, capacitance, inductance, frequency, length, spring
constant, elapsed time, size) gives `DOMAIN` when negative, for the 18
operations that previously returned a number (2026-12-11). Signed quantities
stay accepted; zero keeps its existing behaviour. The check runs in
`src/engine.rs` before dispatch (the `.nonneg` column of the table; until v2.23 `src/guards_v15.rs`).
**Reason:** for each of these an operation of the same concept already
returned `DOMAIN`, so the two disagreed and one gave a physically meaningless
answer. The looser code lives in frozen v1.2 modules, so the rule is layered
in front of them, like the argument-name overlay. A correctness fix is allowed
by the compatibility contract. — `docs/V15_DUPLICATE_AUDIT.md`
**Reconsider only if:** a guarded operation is meant to accept signed input in
some documented use.

## ISO 286 data comes from the standard, verified by a second transcription

**Decision:** `src/cad_std_v15.rs` holds ISO 286-1 tables 1 and 2 as printed
and derives hole deviations by the clause 9 rules (2026-12-11). A separate
transcription of the ISO 286-2 limit-deviation tables
(`full_audit/iso286_2_reference.json`) gates the result in CI. js/JS use exact
halves as ISO 286-2 prints them. Where the scanned copy disagrees with the
rule and its own neighbouring values (E8, 80-120 mm), the rule wins and the
difference is recorded.
**Reason:** LLMs misremember fit tables, which is why the operation exists; a
wrong value here is worse than none. Two independent readings of two parts of
the standard catch transcription and rule errors (the check found the M6
250-315 mm special case and the js rounding choice). — `docs/V15_CAD_STANDARDS.md`
**Reconsider only if:** an official ISO 286-2:2010 table shows a value that
differs from both.

## Thread and clearance-hole tables come from the standards, checked across standards

**Decision:** `src/cad_mech_v15.rs` holds ISO 261:1998 table 2 (every
diameter/pitch combination, 1 to 300 mm) and ISO 273:1979 (1 to 150 mm) as
printed, and computes ISO 724 dimensions and the ISO 898-1 stress area from
their formulas (2026-12-11). `cad.metric_thread` refuses a pitch that ISO 261
does not list for the diameter. A separate transcription
(`full_audit/iso_thread_reference.json`) gates the tables, and the ISO 261
pairs for M11..M40 must equal the pairs the ISO 724 table prints.
**Reason:** as with ISO 286, a wrong thread or hole value is worse than none,
and refusing an unlisted pitch catches typos such as M10x2 before they reach a
drawing. Checking ISO 261 against ISO 724 compares two standards, not two
readings of one.
**Reconsider only if:** a user needs special (non-ISO 261) pitches; that would
be a separate operation, not a relaxation of this one.

## Bend angles are radians, measured as the angle bent through

**Decision:** sheet-metal operations take `bend_angle_rad`, 0 flat and pi/2 a
right angle, not the included angle and not degrees (2026-12-11).
**Reason:** every Yekaterina angle is radians, and the argument name says so;
the bent-through angle is what the bend-allowance formula uses, so no caller
has to convert between included and bent angles. — `docs/V15_CAD_MECHANICAL.md`
**Reconsider only if:** discovery measurement shows callers passing degrees.

## CAD discovery is measured on a held-out set, and the matcher is general

**Decision:** CAD operations in `yk.find` are ranked after the curated
phrases by weighted word overlap with each operation's opcode, aliases,
argument names, summary and phrases (2026-12-11), not by adding a phrase per
failing request. Discovery is measured on 114 requests used for tuning and 57
held-out requests written before tuning and never used for it; both are CI
floors. The matcher touches only CAD operations and runs after the general
search, so it never displaces a general result.
**Reason:** a phrase per failure scores 100 % on the set it was written for
and says nothing about the next request. The held-out number (84.2 % top-1
against 100 % on the tuning set) is the one to quote. Keeping the matcher to
CAD operations, after the general search, leaves every general result in its
place; a first version ranked CAD matches first and pushed general answers
down.
**Reconsider only if:** the same matcher is wanted for all operations; that
needs its own measurement set across the whole registry first.

## General word matching runs after the CAD pass, which keeps its own weights

**Decision:** `yk.find` adds a word matcher over all visible operations at the
end of the ranking, after the CAD word matcher, which keeps its CAD-only
weighting (2026-12-16).
**Reason:** ranking CAD and general operations in one pass changed the
weights and dropped the CAD held-out rate from 84.2 % to 80.7 %; a separate
pass keeps CAD results exactly as measured, and the general matcher only adds
what was not found. The general tuning rate differs by 0.4 points top-5
between the two orders. — `docs/V15_DISCOVERY_MEASUREMENT.md`
**Reconsider only if:** a single weighting scores at least as well on both
held-out sets.

## One operation table; the old layers judge it but do not run

**Decision:** `src/operations.rs` holds one row per operation with everything
about it, including the module that computes it and the modules that correct
it. The registries and engines of v1.2 to v1.4 moved to `src/legacy/`, unchanged
and hash-pinned, and are compiled for tests only (v3.0, 2026-12-26).
**Reason:** an operation was described in up to seven places and found through
five layers. The frozen files were kept in the program because audits compared
hashes, not because anything needed their code; as a reference in the tests they
still prove that no name, answer or search result changed.
The correction modules stay apart from the v1 modules they correct: moving
their text would change audited numerical code without changing an answer.
— `docs/THEME_ENGINE.md`
**Reconsider only if:** a v1 module is rewritten for another reason; its
corrections can then move into it.
