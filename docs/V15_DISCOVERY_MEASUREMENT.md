# v1.5 discovery measurement: operations outside the CAD layer

> 2026-12-16, M1. Query sets: `full_audit/discovery_v15_general.json` (tuning)
> and `full_audit/discovery_v15_general_holdout.json` (held out). Runner:
> `scripts/measure_cad_discovery.py --queries <file>`.

Yekaterina is used through `yk.find`: an agent that cannot find an operation
cannot use it. The CAD layer was measured and improved in week 4
(`docs/V15_CAD_3D.md`); this measures the other 1,429 operations as they are in
v1.5.0, before any change.

## Method

- **Sample.** The 1,316 visible v1.4 operations (113 hidden duplicates
  excluded), grouped by family (`alg`, `stat`, `elec`, ... 46 families). About
  15 % of each family, at least 2, drawn at random with seed 20261216: 197
  operations. Two thirds of each family's draw go to the tuning set (128
  operations), one third to the held-out set (69).
- **Requests.** Two per operation: a sentence as a user would phrase it ("how
  many primes are below 1000") and a short keyword query as an agent might
  type it ("prime counting"). Written from each operation's summary and
  arguments, before measuring.
- **Scoring.** `yk.find` with limit 5; top-1 is the intended operation first,
  top-5 anywhere in the five. Operations that `docs/V15_DUPLICATE_AUDIT.md`
  records as giving the same values while both stay visible accept either
  opcode (4 tuning rows); no alternative was added after seeing results.
- **Held out.** The held-out set is measured, never inspected for failures,
  and never used to tune `yk.find`; its numbers are the ones to quote after a
  change.

## Baseline (v1.5.0, `369e1c7`)

| Set | Style | top-1 | top-5 |
|---|---|---|---|
| Tuning, 128 operations | sentence | 8.6 % | 8.6 % |
| | keyword | 63.3 % | 74.2 % |
| | all 256 requests | 35.9 % | 41.4 % |
| Held-out, 69 operations | sentence | 13.0 % | 15.9 % |
| | keyword | 65.2 % | 73.9 % |
| | all 138 requests | 39.1 % | 44.9 % |
| For comparison: CAD held-out (after week 4) | sentence | 84.2 % | 98.2 % |

A sentence finds the right operation about one time in ten; a keyword about
two times in three. Of the 128 tuning sentences, 113 returned nothing at all.

Both general sets are CI gates at these levels (`floor_top1`, `floor_top5`):
discovery must not get worse, and the floors rise when it improves.

## Why requests fail (tuning set only)

Keyword misses on the tuning set (47 of 128):

| Cause | Count | Example |
|---|---|---|
| No result; the summary is only the opcode words | 19 | "chinese remainder theorem" -> `alg.crt_pair` (summary "alg crt pair") |
| Found, not first | 14 | "capacitance" -> `eng.capacitance_parallel`, `eng.capacitance_series`, then `elec.capacitance` |
| No result although the summary is real | 10 | "runge kutta" -> `ode.rk4` ("fixed-step classical RK4 ODE solve") |
| Only other operations | 4 | "autocorrelation" -> `reg.durbin_watson`, not `stat.autocorr` |

Sentences fail for a simpler reason: the general search matches the whole
query as one substring of an opcode, alias or summary, so any extra word
("how many", "of a list") loses the match. CAD operations escaped this in week
4 through the word matcher, which only covers CAD.

Underlying facts, for the whole registry:

- **791 of 1,429 summaries (55 %) are only the opcode words** ("elec
  resistance", "alg crt pair"). They carry no synonym, formula name or unit
  that a request would use.
- The general search has no word-level matching, plural folding or synonyms
  outside the 50-odd v1.4 semantic phrases.
- Some ranking failures are true ambiguity ("capacitance", "checksum",
  "bernoulli" all name several operations); those need better ordering, not
  better matching.

## Step 1: word matching for all operations (2026-12-16)

`yk.find` now ends with a word matcher over every visible operation (hidden
duplicates excluded): the CAD matcher's weighting (each query word weighted by
how few operations use it, at least half the weighted query covered), word
folding and "x to y" direction, plus:

- a letter followed by a digit starts a new word (`midpoint2d` -> `midpoint`,
  `2d`), so names with digits are reachable;
- a converter named `y_to_x` is demoted for an "x to y" request;
- remaining ties go to v1.5 CAD operations, then registry order.

Order of results: exact name, CAD phrases, the whole-query search (unchanged),
CAD word matches weighted over the CAD layer (exactly as in v1.5.0), then the
word matches over all operations. A first version ranked CAD and other
operations together: CAD held-out top-1 fell from 84.2 % to 80.7 %, so CAD
keeps its own pass. Every result the v1.5.0 build listed keeps its place on 32
general probe queries; only CAD results after the general ones were reordered
(section summaries now say "moments of inertia").

| Set | Style | Baseline top-1 / top-5 | After step 1 |
|---|---|---|---|
| Tuning (128 ops) | sentence | 8.6 % / 8.6 % | 54.7 % / 62.5 % |
| | keyword | 63.3 % / 74.2 % | 70.3 % / 82.0 % |
| **Held-out (69 ops)** | **sentence** | **13.0 % / 15.9 %** | **52.2 % / 63.8 %** |
| | **keyword** | **65.2 % / 73.9 %** | **75.4 % / 88.4 %** |
| CAD tuning / held-out | — | 100 % / 84.2 % | unchanged |

The held-out set was not inspected for failures. Floors were raised to the new
levels.

The word index and the CAD matcher's documents are built once; `yk.find` takes
2.20 ms per MCP call against 2.58 ms for v1.5.0 (same machine, alternating
runs), because the v1.5.0 CAD matcher rebuilt its documents on every query.

## Step 2: summaries for the stub operations (2026-12-16)

683 visible operations (the other 108 of the 791 stubs are hidden duplicates)
got a summary written from their implementation: what is computed, from which
inputs, in which units, the named law or method and spelled-out
abbreviations ("Tsiolkovsky rocket equation: delta-v = exhaust velocity *
ln(initial mass / final mass)"). Six writers worked in parallel by family and
had no access to the measurement sets; each read the code for every operation.
The summaries live in `full_audit/summaries_v15.json` and are laid over the
frozen tables by `V15_SUMMARIES` in `src/registry_v15.rs` (generated, checked
by the static audit). Only the word matcher reads them; the whole-query search
keeps the frozen text, so every earlier result keeps its place (checked again
on the 32 probe queries).

| Set | Style | After step 1 | After step 2 |
|---|---|---|---|
| Tuning (128 ops) | sentence | 54.7 % / 62.5 % | 71.1 % / 82.8 % |
| | keyword | 70.3 % / 82.0 % | 75.0 % / 90.6 % |
| **Held-out (69 ops)** | **sentence** | **52.2 % / 63.8 %** | **63.8 % / 81.2 %** |
| | **keyword** | **75.4 % / 88.4 %** | **78.3 % / 97.1 %** |
| CAD tuning / held-out | — | 100 % / 84.2 % | unchanged |

From v1.5.0 to here, held-out sentences went from 13.0 % to 63.8 % top-1 and
keywords from 65.2 % to 78.3 %.

## Step 3: terse summaries, and a ranking change that was reverted (2026-12-16)

The 300 visible operations whose summary has at most three words ("2D
midpoint", "floor", "epsilon equality") got summaries written the same way,
keeping every word of the frozen summary (checked by script: none lost).
983 operations now have a v1.5 summary.

| Set | Style | After step 2 | After step 3 |
|---|---|---|---|
| Tuning (128 ops) | sentence | 71.1 % / 82.8 % | 75.0 % / 90.6 % |
| | keyword | 75.0 % / 90.6 % | 76.6 % / 92.2 % |
| **Held-out (69 ops)** | **sentence** | **63.8 % / 81.2 %** | **73.9 % / 91.3 %** |
| | **keyword** | **78.3 % / 97.1 %** | **78.3 % / 98.6 %** |
| CAD tuning / held-out | — | 100 % / 84.2 % | unchanged |

From v1.5.0 to here, held-out sentences went from 13.0 % to 73.9 % top-1
(15.9 % to 91.3 % top-5) and keywords from 65.2 % to 78.3 % (73.9 % to 98.6 %).

**Reverted.** The CAD pass runs before the general one, so a CAD operation
matching part of a query can outrank a general one matching all of it
("midpoint of two 2d points" lists `geo.mirror_points` before
`geo.midpoint2d`). Letting a clearly better general match (by 0.2, then 0.3
of the weighted query; 0.3 is the strictest margin that still fixes the
midpoint query) go ahead of a CAD match fixed that query but dropped the CAD
held-out rate from 84.2 % to 82.5 % (one request) with either margin. The
floors are not lowered to pass, so the change was reverted; the limitation
stays.

## Next

1. One ranking for CAD and general operations that keeps the CAD held-out
   rate, measured on both held-out sets.
2. Ambiguous families ("capacitance", "checksum").
