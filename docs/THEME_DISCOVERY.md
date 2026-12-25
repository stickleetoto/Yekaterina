# Theme v2.16: Discovery

`yk.find` finds the operation from a request in plain English.

## The problem

Until v2.15 a request was matched against each operation's name, aliases, argument names
and one-line summary. The summaries use textbook words; people do not. "How much do I need
to set aside now to have 20,000 in six years" shares no useful word with `fin.present_value`.
On the tuning set written for this theme the operation came first for 21.5 % of the
requests, and for 70 % of the requests the answer was an empty list: a word the engine did
not know counted fully against every operation.

## What changed (`src/find_v2.rs`, `src/find_terms.tsv`)

1. **Search terms.** `find_terms.tsv` holds one line per visible operation with about ten
   phrases people would use for it: everyday wording, other names, situations, units. The
   authors saw operation names, arguments and summaries, and no test request of any kind.
   About 20 phrases were added later from misses on the tuning set.
2. **Ranking.** BM25 over weighted fields (name 3.5, alias and summary 2, phrases 0.9,
   arguments 0.7), plus the share of the request covered and the best single phrase. Words
   no operation uses are ignored. A light stemmer is applied to both sides.
3. **Reading the request.** A formula (`x^3 - 2x - 5`) is taken out of the text; a request
   that is only a formula is one for `expr.eval`. Two different units of one quantity make
   it a conversion. `%` is read as "percent". A unit after a number counts little.
4. **Fewer results.** Results scoring below half of the best are left out. An answer is
   3.5 operations long on average when 5 are asked for.

Exact names, the curated CAD phrases and the whole-query search come first, as before, so
short requests keep their order. The v1.5 word matchers are removed.

The index is built on the first search (about 30 ms, 8 ms before); start-up is unchanged.
A search then takes about 0.2 ms less than in v2.15. The executable grows by 0.6 MB.

## Rules followed

- The held-out set (`full_audit/discovery_v2_16_holdout.json`, 150 requests) was written by
  a separate agent and committed before any change to the search. The author of the changes
  has not read it. It was measured once, after the last change.
- Tuning used `discovery_v2_16_tuning.json` (205 requests), `discovery_v15_general.json`
  and `cad_discovery_v15.json`. `scripts/check_discovery_sets.py` (in CI) refuses a tuning
  request that is too close to a held-out one; five were removed before tuning began.
- The older held-out sets were looked at as pass or fail while tuning. Their figures were
  taken once, for this table.

## Results

| Set | Requests | Top-1 v2.14 -> v2.16 | Top-5 |
|---|---|---|---|
| **held-out, v2.16 (fresh)** | 150 | 4.0 -> **74.7 %** | 5.3 -> **92.0 %** |
| tuning, v2.16 | 205 | 21.5 -> 83.4 % | 24.4 -> 98.5 % |

The fresh set by theme (25 requests each, so one request is 4 points):

| Theme | Top-1 | Top-5 |
|---|---|---|
| geometry | 84 % | 96 % |
| thermofluids | 84 % | 100 % |
| finance | 76 % | 100 % |
| numerics | 72 % | 88 % |
| units | 68 % | 84 % |
| expressions and user operations | 64 % | 84 % |

The target was 70 % top-1. The set as a whole reaches it; **units and expressions / user
operations do not**. Sentences reach 70.2 %, keyword phrases 88.9 %.

The fresh set starts far lower than the older held-out sets did because its author saw no
summaries, so its wording shares fewer words with them.

Older held-out sets (all floors in CI were raised to the new level; none dropped):

| Set | Requests | Top-1 | Top-5 |
|---|---|---|---|
| CAD v1.5 | 57 | 84.2 -> 84.2 % | 98.2 -> 100 % |
| general v1.5 | 138 | 76.1 -> 79.7 % | 94.9 -> 100 % |
| v2 math | 50 | 74.0 -> 86.0 % | 86.0 -> 98.0 % |
| v2.1.1 | 24 | 54.2 -> 75.0 % | 70.8 -> 91.7 % |
| v2.2 numerics | 44 | 47.7 -> 84.1 % | 79.5 -> 95.5 % |
| v2.3 statistics | 46 | 76.1 -> 93.5 % | 80.4 -> 97.8 % |
| v2.4 linear algebra | 36 | 72.2 -> 83.3 % | 86.1 -> 97.2 % |
| v2.4.1 | 10 | 50.0 -> 70.0 % | 80.0 -> 90.0 % |
| v2.5 geometry | 22 | 54.5 -> 72.7 % | 68.2 -> 100 % |
| v2.6 mechanics | 22 | 72.7 -> 86.4 % | 77.3 -> 100 % |
| v2.7 electrical | 22 | 81.8 -> 100 % | 86.4 -> 100 % |
| v2.8 thermofluids | 22 | 68.2 -> 86.4 % | 72.7 -> 100 % |
| v2.9 waves | 22 | 77.3 -> 95.5 % | 95.5 -> 100 % |
| v2.10 data | 22 | 77.3 -> 100 % | 81.8 -> 100 % |
| v2.11 finance | 22 | 59.1 -> 90.9 % | 59.1 -> 100 % |
| v2.12 signals | 22 | 81.8 -> 86.4 % | 90.9 -> 100 % |
| v2.13 CAD standards | 18 | 83.3 -> 94.4 % | 94.4 -> 100 % |
| v2.14 expressions | 14 | 64.3 -> 85.7 % | 64.3 -> 100 % |

**v2.18:** with ten more operations and the plain-before-special rule (`docs/THEME_FINANCE2.md`)
the fresh set is at 74.0 % / 92.0 %; every floor holds.

## Limits

- English only. Korean requests are planned for v3.12.
- Siblings that differ only in what they return (`fin.loan_payment`, `fin.loan_balance`)
  are often both listed, not always in the right order.
- A request with no words in common with any phrase still finds nothing; unrelated requests
  that share a word get an answer although none fits.

## Adding an operation

Add its line to `src/find_terms.tsv` (sorted by opcode): six to eleven phrases in the
asker's words. A unit test fails when an operation has no line. Do not look at a held-out
set while writing them.

## Also in v2.16: products at the edges of the double range

`thermo.convection` and `thermo.thermal_stress` were known to lose `a * b * c` when `a * b`
left the double range (31 recorded cases). A search for the same shape in every family
found 39 operations. `src/product_v2.rs` multiplies the same factors in the same order with
their exponents kept apart, and only when a partial product could leave the range; every
other result is the frozen one. `verify/themes/products_v216.py` checks them against exact
rational arithmetic (729 values).

## Speed gate: not passed

Full paired run against v2.15.0 on 2026-12-26 (settings of `bench/GATE_PROTOCOL_V215.md`,
CPU 8.7 % and 9.4 % before A/A and A/B): median +0.6 % over 56 cases, `yk.find` 31.7 % faster,
12 cases undecidable. **Seven decidable cases were more than 2 % slower:**
`single.optimize_argmin_100k` +3.7 %, `heavy.fft512_x16` +3.4 %, `cheap.scalar_32` +3.1 %,
`batch.scalar_100` +2.7 %, `single.dec_mul_exact` +2.5 %, `single.int_pow_exact` +2.3 %,
`iopath.cumsum_50000` +2.1 %.

No code these cases run was changed in v2.16, and a Windows maintenance process
(CompatTelRunner) was seen using 60 % of a core right after the run; neither proves that
the differences are noise. The run was not repeated: results are not re-run to obtain a
better verdict. v2.16 was therefore not published on its own. v2.21, which contains it, passed the gate
(`docs/THEME_HARDENING.md`).
