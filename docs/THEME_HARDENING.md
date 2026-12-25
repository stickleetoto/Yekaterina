# Theme v2.21: Hardening

No new operation. The question was what the engine does with input nobody would send, and the answer
is now tested on every change.

## Property fuzz

`scripts/fuzz_operations.py` damages the valid requests of `verify/themes` (types, magnitudes,
lengths, strings) and requires of every reply: it comes within a second, holds exactly one of `r`
and `e`, uses a code of `docs/ERROR_CODES.md` and never `INTERNAL`, has no `null` in a result, and
is the same when asked again. CI sends 164,000 requests; while the theme was written about twelve million
were sent (eleven seeds). Stored operations (`udo.*`, `batch.*`) have their own references.

What it found, all fixed:

| Finding | Before | Now |
|---|---|---|
| About fifty operations whose value left the double range on the way (`geo.rect_section(1e300, 1e-300)`, `linalg.gram`, `reg.*`, `test.*`) | `null` inside a result | `NONFINITE` (`src/seal_v2.rs`) |
| F distribution, one degree of freedom above 1e10 | drifting, `f_cdf(2, 10, 1e18)` = -8.3e285 | right to 3e-11 (`src/dist_large_v2.rs`) |
| `prob.t_ppf(0.975, 1e15)` | 1.974 | 1.960 |
| chi-square and gamma above 1e11 | `DOMAIN`, up to 1.5 s | right to 2e-11, at once |
| `special.gamma_q` for small a and x (0.001, 0.0001) | 2e-9 off; up to 3.6 s in quantiles | right to 1e-13 |
| `disc.sum_n(2^64 - 1)` | 0 | the sum |
| `alg.factorial(100000)`, large binomials, permutations, `disc.bell(300)` | 0.2 to 1.7 s | 2 to 80 ms, same integers (`src/bigint_v2.rs`) |
| `disc.multiset`, `disc.weak_compositions` past 64 bits | `DOMAIN` | `LIMIT` |

A `null` that is an answer stays: the condition number of a singular matrix, the peak time of a
system without overshoot, the semi-major axis of a parabola, a zero in decibels, and the few others
listed in `src/seal_v2.rs`.

The integer operations were also compared with Python's integers at the ends of the 64-bit range
(34,334 requests): no further difference.

## Transport

- `src/stdio.rs` is the transport. A thread that does nothing else reads the lines and turns each
  into a message; a `tools/call` with the usual fields is read straight into it, without the copies
  that rmcp's reader of any message makes. Everything else goes through rmcp's reader, and a test
  compares the two. rmcp's own stream transport is no longer used: from 3.9 on it drops a line of
  more than 16 MB without a reply.
- v2.21.0 kept at most 64 messages read ahead, so it stopped reading when a client did not read: after
  some 350 requests both waited for ever. v2.21.1 has no such bound, as v2.15.0 had none, and
  `scripts/verify_transport.py` writes 20,000 requests before it reads. The release checks compared
  answers, never what happens when nobody takes them.
- v2.21.1 answers the v1.2 to v1.4 part of a search from an index (`src/search_v1.rs`). Those layers are
  frozen and read the text of every operation on every request, which was most of the time of `yk.find`.
  A test holds the index to the frozen functions on queries made from the text of every operation.
- `scripts/verify_transport.py` now also sends 100,000 nested lists, lines of 5 MB, bytes that are
  not UTF-8, control characters, JSON that is no request, 5,000 requests before reading a reply, and
  a last line without its newline. Each session must still answer the valid requests around them.

## Speed

Two full runs against v2.15.0 on 2026-12-26 (`bench/GATE_PROTOCOL_V215.md`), code changes between
them, both **passed**:

| Run | Build | Median, 56 cases | Decidable | Over +2 % |
|---|---|---|---|---|
| 1 | reader thread | -4.2 % | 54 | none |
| 2 | patched dependencies, `src/stdio.rs` (the released program) | -20.5 % | 54 | none |

CPU before A/A and A/B: 3.0 and 7.1 %, then 6.5 and 7.8 %. `yk.find` is 35 % faster. Undecidable in
run 2: `bigarg.sum10000_x4` (-33 %) and `single.stat_mean_100` (-17 %). It is the first version
since v2.15 to pass, and the five before it, v2.16 to v2.20, are published with it.

## Dependencies and documents

- The first run of the audit failed: serde_json 1.0.151 (RUSTSEC-2026-0650, a stack overflow on
  untrusted input, and two more), tokio 1.53.1 (RUSTSEC-2026-0386), rmcp 3.2.0 (three advisories in
  its HTTP parts, which are not compiled in), and withdrawn versions of serde and pin-project-lite.
  All are at patched versions now. rmcp needs chrono, which is no longer maintained
  (RUSTSEC-2026-0543); no advisory of a defect exists for it, and the audit reports it as a warning.
- `.github/workflows/audit.yml` checks the pinned crates against RustSec weekly and on every change
  of `Cargo.lock`. `SECURITY.md` states what the program may do and how to report.
- `docs/ERROR_CODES.md` lists every error code.
- Notes of the alpha releases and v1.0.0 are in `docs/history/`.

## Verification

`verify/themes/hardening_v221.py`: 319 values, 21 errors and 2 laws; the distributions by quadrature
of their densities at 30 and more digits, the integers against Python.

## Left out

- The test `concurrent_mutations_do_not_lose_updates` (F2 in the roadmap) did not fail in 156 runs,
  96 of them twelve at a time; it was left as it is.
- `prob.beta_cdf` and `special.beta_inc` with both parameters above about 1e11 still answer `DOMAIN`.
- Protecting `main` is a repository setting.
- `disc.digit_sum` of a string longer than a million digits answers `TYPE`, not `LIMIT`.
- Compiler warnings in the frozen files.
