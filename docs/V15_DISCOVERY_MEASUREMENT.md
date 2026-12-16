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

## What this suggests

In order of expected effect, to be checked against the held-out set:

1. Extend the word matcher to all operations, after the general results as
   for CAD, so nothing that is found today moves down.
2. Give the 791 stub operations real summaries with the words people use
   (formula and law names, units, synonyms), generated as a v1.5 overlay like
   the argument names, leaving the frozen tables untouched.
3. Then look at ranking within ambiguous families.
