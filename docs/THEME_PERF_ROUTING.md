# v2.15: Fix-layer routing (performance, no new operations)

> Code: `src/engine_v15.rs` (dispatch above the frozen v1.4 engine),
> `src/fixes_physics_v2.rs` and `src/fixes_data_v2.rs` (hidden-alias step).
> Tools: `bench/ab_gate.py` (paired A/B gate per case), `scripts/identity_ab.py`
> (byte-identical results between two binaries).
> Roadmap: O6. Gate: paired A/B against v2.5.0 within +/-2 % on every bench case,
> results byte-identical on golden, full audit and every theme file.

## What cost the time

`engine_v15::execute_unguarded` tried every module in a fixed order until one
claimed the opcode: the seven `fixes_*_v2` layers, `cad_std_v2` (v2.13), the four
CAD modules, the six v2 math modules, then a family match for the theme
modules (routed since v2.10), then `engine_v14`. Rust compiles a `&str` match
to sequential compares, so an opcode no layer claims (`math.add`, every frozen
operation) paid about 400 compares, three `split('.')` and five `starts_with`
per call. v2.5.0 had the four early fix layers, the CAD and the v2 modules;
v2.6 - v2.12 added the physics, data and signal fix layers and the theme match:
the drift.

Two more costs sat in the hidden-alias step. `fixes_physics_v2` and
`fixes_data_v2` admit data and time opcodes because a hidden alias such as
`time.seconds_to_minutes` may be an alias of an operation they fix; both copied
the arguments, appended the alias's extra ones and matched the canonical opcode
against all their fixes even when the canonical operation is a `unit.*` one,
which neither ever fixes.

## Who claims what

Probing every registered operation with ten argument lists and scanning every
match arm and prefix test gives the families each module can claim; no module
claims an opcode of another family and no catch-all arm returns a result.

| families | modules, in order |
|---|---|
| math, base | fixes_v2, math_v2 |
| alg | fixes_v2, math_v2, numtheory_v2, numeric_v2 |
| int | fixes_v2, numtheory_v2 (`int.mod_*`, `int.crt`: both claim; fixes_v2 answers) |
| disc, dec | fixes_v2 |
| num, cplx | fixes_numeric_v2, numeric_v2 |
| series, optimize | fixes_numeric_v2 |
| stat, prob, test | fixes_stats_v2, stats_v2 |
| reg, info | fixes_stats_v2 |
| mat | fixes_linalg_v2, rotation_v2 |
| linalg, frame | fixes_linalg_v2 |
| phys, eng, wave, xfmr | fixes_physics_v2 |
| mech / elec / fluid thermo chem / geod optics astro | fixes_physics_v2, then the family's theme module |
| unit | fixes_physics_v2 (aliases), cad_std_v15 |
| time | fixes_physics_v2 (aliases), fixes_data_v2 |
| data | fixes_physics_v2 (aliases), fixes_data_v2, data_v2 |
| net, color | fixes_data_v2, data_v2 |
| signal / control | fixes_signal_v2, signal_v2 / signal_v2 |
| geo | cad_v15, cad_mech_v15, cad_3d_v15, geometry_v2 |
| cad | cad_std_v2, cad_std_v15, cad_mech_v15 (cad_std_v2 wraps the ISO 286 operations) |
| frac / rot / predicate | math_v2 / rotation_v2 / geometry_v2 |
| anything else | engine_v14 |

A hidden alias is routed by its own family, exactly as the family checks inside
the physics and data layers did; those layers still resolve it to its
canonical operation themselves.

## Variants measured

In process, with all variants compiled into one binary and interleaved
(median of 41 paired rounds, busy machine; direction only):

| variant | `math.add` dispatch vs v2.12 chain |
|---|---|
| V1: only the fix layers behind a family match | -13 to -17 % |
| V2: one family match for every module (kept) | -33 to -35 % |
| `engine_v14` called directly (floor) | -44 % |
| the v2.5.0 chain with today's modules | -17 % |

V3 (kept): the physics and data layers check the canonical operation's family
before copying an alias's arguments, and the physics layer no longer matches
data, time and unit opcodes against physics fixes. A `time.*` alias of a
`unit.*` operation dispatches 58 % faster; other operations are unchanged.
Separate "reuse the family" and "static per-opcode table" variants were not
needed: V2 computes the family once and is within about 35 ns of the floor.
A function-pointer table is ruled out by `static_audit_v15.py`, which looks for
the literal `module::execute(spec.opcode, args)` calls.

Formal paired MCP A/B (`bench/GATE_PROTOCOL_V215.md`; 2026-12-26, mains power, CPU 2 to
9.5 % before each comparison):

| Run | Comparison | Median | Decidable | Slower than 2 % |
|---|---|---|---|---|
| 1 | v2.5.0 -> v2.15 | -1.3 % | 48 of 56 | `bigarg.sum1000_x16` +4.0 % |
| 1 | v2.14.0 -> v2.15 | -1.4 % | 48 | `bigarg.sum1000_x16` +5.6 %, `rescan.cumsum100_x400` +2.7 % |
| 1 | before -> after routing | -4.0 % | 48 | none |
| **2** | **v2.5.0 -> v2.15** | **-6.4 %** | **47 of 56** | **none: the gate passes** |
| 2 | v2.14.0 -> v2.15 | -7.3 % | 47 | none |
| 2 | before -> after routing | -6.7 % | 47 | none |

**Run 1 failed the gate.** The failing case spends its time reading the request, and the
transport filter parsed every line into memory only to drop it. The code changed (F5
below), so the protocol allowed a complete second run. The undecidable cases of run 2
(A/A outside 2 %) are `bigarg.sum1000_x16`, `dependent.half_64`, `iopath.cumsum_1000`,
`pipeline.chain_10`, `single.dec_mul_exact`, `single.expr_eval`, `single.int_pow_exact`,
`single.stat_mean_100` and `stateful.udo_formula_define`; against v2.5.0 they measured
between -10.4 % and +0.4 %. In run 2 the largest gains are `single.optimize_argmin_100k`
-53.7 %, `single.ode_rk4_10k` -13.7 % and `batch.scalar_10000_chunked` -11.8 %. Early busy-machine runs (direction only): v2.12
was +3.7 % on `batch.scalar_10000_chunked` and the routed build +0.1 %.

## Per-operation costs the gate found (F1-F5)

The first gate runs against v2.5.0 failed on cases routing cannot explain. A
diagnostic chain over the published releases (`ab_gate --only`, 11 rounds x 3
sessions, each release against the previous one; diagnostic only) located them:

| Case | Step that slowed it | Cause | Fix |
|---|---|---|---|
| `heavy.fft512_x8/x16/x32`, `single.signal_fft_2048` | v2.12: +10 to +25 % | `fixes_signal_v2::transform` ran the whole frozen transform only to learn whether it errs, discarded the value and recomputed; twiddles were rebuilt on every call | F1, F2 |
| `heavy.mixed_skew_16` (dft) | v2.12: +12 % | same; for the O(n^2) dft the discarded frozen run was most of the time | F1 |
| `single.ode_rk4_10k`, `single.optimize_argmin_100k`, `heavy.optimize_gd2d_x32` | v2.14: +2 to +7 % (argmin also +4 % at v2.10 and v2.13, most likely code layout around the evaluator loop) | the v2.14 overflow check on every intermediate value, in solver loops that evaluate one expression up to 100,000 times | F3 |
| `protocol.spec` | none steady | linear scans of the grown CAD and v2 spec tables (a fraction of a microsecond) | F4 |
| `single.stat_mean_100`, `protocol.floor_arg_error`, `batch.scalar_100`, `cheap.scalar_4`, `dependent.chain_64` | none steady in any release | noise of a run that broke the CPU-idle condition | none |

- **F1** (`src/fixes_signal_v2.rs`): the frozen transforms' validation is reproduced
  without computing anything, in the same order (ARG, TYPE, LIMIT, the first bad entry,
  the length rule); a unit test compares it with the frozen engine on every error shape
  and on the lengths around every limit.
- **F2**: twiddle tables for every power of two up to 4,096, built once per direction
  (`OnceLock`, 256 KB at most); cached and fresh tables and FFTs are bit-identical
  (tested for every cached length and both directions).
- **F3** (`src/formula.rs`, solver path `Env::eval` only): the expression is compiled
  once into postfix steps and run per call, in the parser's own evaluation order and with
  the overflow check on the same values; anything that fails to parse keeps the per-call
  path. `expr.eval` and user formulas are unchanged. `tests/formula_bit_identity.rs` is
  unchanged and passes; a seeded differential test runs 12,000 random expressions with
  three bindings each through both paths.
- **F4** (`src/registry_v15.rs`): hashed lookups in the CAD and v2 spec tables, first
  entry kept for a repeated name.

- **F5** (`src/json_check.rs`, after formal run 1): the transport filter checks a request
  line with the same parser but keeps nothing, instead of building a `Value` that was
  dropped before the service parsed the line again. Tests compare it with the `Value`
  parse on every JSON shape, around the depth limit and on 20,000 damaged requests.

F1-F4: results byte-identical to the build before them (`scripts/identity_ab.py`,
194,208 requests and 12 self-served properties, 0 differences). No accuracy was traded.

## How identity was checked

`engine::tests::routing_answers_every_operation_as_the_unrouted_chain` keeps a
copy of the unrouted v2.14 chain and compares it with the routed dispatch for
every registered operation under ten argument lists; dropping a family from a
route fails it. `fixes_claim_physics_families_only` and
`fixes_claim_their_four_families_only` pin the facts V3 relies on.

`scripts/identity_ab.py A B` builds one request corpus and compares every raw
JSON-RPC response line of the two binaries: the golden cases, every candidate
argument list the full audit would try for every operation, every CASES,
ERRORS and PROPERTIES request of `verify/themes`, hidden aliases with their
canonical calls, arity / type / sign / overflow / underscore / spelling probes,
`yk.spec` for every operation and a udo sequence. Theme properties that start
their own servers (v2.14 udo and pipeline) run once on each binary and their
whole transcripts are compared. Every server runs on a temporary
`YEKATERINA_HOME`. The v2.14 head (a5811d0) against the routed build on it:
194,208 requests (golden 527, full-audit candidates 41,948, theme CASES and
ERRORS 36,760, recorded PROPERTIES 58,510, hidden aliases 226, probes 54,606,
`yk.spec` 1,613, udo 18) and 12 self-served properties (448 exchanges):
0 differences. `scripts/verify_udo_state_v214.py --skip-limits` (restarts,
concurrency, store failure) passes 45/45 on the routed build. The harness does
see real changes: v2.5.0 against v2.12.0 gives 14,862 differences.

## Measuring on the development laptop

The i7-13620H mixes performance and efficiency cores. Without pinning, one
server process could stay on slow cores for a whole run: a case that runs no
operation came out 7 % slower in 22 of 25 rounds between two builds. `ab_gate.py
--sessions` restarts both servers several times, `--affinity` pins client and
servers to the same CPUs, `--priority` raises them. Run an A/A first and do not
use a run whose A/A spread exceeds the gate.
