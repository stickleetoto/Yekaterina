# v2.15 speed gate: protocol (fixed before the measurement)

Written 2026-12-21, before the quiet-window run. The run follows it exactly; any
deviation is reported next to the result.

## Binaries

- `v2.5.0`: the published release binary.
- `v2.14.0`: the published release binary (the last release before routing).
- `pre`: the v2.14.0 source built locally, `post`: the v2.15 candidate built locally
  (same compiler and machine, so the pair isolates the routing change).
- `v2.15`: the candidate built from the release commit (= `post`).

## Environment

- No agent, build, test or benchmark running; CPU idle checked first (under 10 % over
  10 s). Mains power, no other foreground work.
- Same settings for every comparison: `bench/ab_gate.py --rounds 25 --sessions 5
  --affinity 0-11 --priority above` (logical CPUs 0-11 are the performance cores of
  the i7-13620H), threshold 0.02, one-sided (a case fails when B/A > 1.02; being faster
  is not a failure).

## Order and repetitions

1. A/A: `v2.15` against itself. Measures the environment.
2. `v2.5.0` -> `v2.15` (the roadmap gate).
3. `v2.14.0` -> `v2.15` (previous release).
4. `pre` -> `post` (routing alone).

Each comparison runs exactly once. Results are not re-run to obtain a better verdict.
A new full run (all four, A/A first) is allowed only after a code change, and every run
is reported.

## Decision rule

- A case is decidable when its A/A ratio is within 1 +/- 0.02. Cases outside are
  reported as undecidable and are not used for the verdict (the environment's own
  variation would exceed the tolerance).
- The gate passes when every decidable case of comparison 2 has B/A <= 1.02, and no case
  is missing or errored. Comparisons 3 and 4 are reported in full; a decidable case
  slower than 1.02 there is investigated before release.
- Cold start (`cold_ab2`-style interleaved launches) and discovery are reported, not
  gated here; the CI gates still apply.
