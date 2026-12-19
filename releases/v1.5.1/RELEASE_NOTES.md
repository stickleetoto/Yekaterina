# Yekaterina v1.5.1 — Release Notes

Yekaterina v1.5.1 is the search release. Agents now find operations from
ordinary sentences, not only from exact names and keywords. No operation was
added, removed or renamed, and no result changed.

## Highlights

- `yk.find` finds general operations from a sentence: on requests held out
  from all tuning, the right operation comes first **73.9 %** of the time
  (v1.5.0: 13.0 %) and is in the first five **91.3 %** of the time (15.9 %).
- Short keyword requests: **78.3 %** first (65.2 %), **98.6 %** in the first
  five (73.9 %).
- CAD discovery unchanged (84.2 % held-out top-1); every result v1.5.0 listed
  keeps its place.
- 983 operations have a new, descriptive summary.
- Exactly **3 MCP tools**; schema footprint unchanged at **412 tokens / 1,725
  bytes**; MCP `initialize` stays 1.0.0.

## What changed

**Word matching for all operations.** After the exact name, the curated CAD
phrases and the whole-query search (all unchanged), `yk.find` ranks every
visible operation by weighted word overlap: plural endings folded, a short
synonym list, rarer words weigh more, names with digits split
(`midpoint2d`), and an "x to y" request prefers the `x_to_y` converter.

**983 new summaries.** 683 operations whose summary was only their opcode
words ("elec rc tau") and 300 with at most three words ("2D midpoint") have a
summary written from their implementation: what is computed, from which
inputs, in which units, the named law or method, spelled-out abbreviations.
Example: `astro.rocket_delta_v` - "Tsiolkovsky rocket equation: delta-v =
exhaust velocity * ln(initial mass / final mass) ...". The summaries were
written without access to the measurement sets.

**Measurement.** A stratified random sample of 197 operations (46 families),
each with a sentence and a keyword request, split into a tuning set and a
held-out set that was never inspected. Both, and the two CAD sets, are CI
gates.

## Speed

- `yk.compute`: per-call cost unchanged from v1.5.0 (paired A/B).
- `yk.find`: faster than v1.5.0 per call; the first search in a new process
  builds the word index once (about 10 ms).

## Known issues found during this work

Recorded in `KNOWN_ISSUES.md`, unchanged in this release (fixes are planned in
the v2 themes):

- `prob.normal_cdf` uses an erf approximation (error about 7e-8).
- The alias `mae` runs `reg.mae` (residual error of a fitted line), not
  `stat.mae`.
- `geod.deg_to_dms` loses the sign between -1 and 0 degrees.

## Verification

```text
static_audit_v15                              48/48 PASS
cargo test --locked --all-targets              PASS
cargo clippy --locked --all-targets            PASS
Golden regression                              527/527
frozen v1.2 Full Capability Audit              1,410/1,410 --strict
v1.5 argument names                            320/320
v1.5 CAD verifiers (runtime, ISO, 3D)          PASS
discovery gates (CAD and general, tuning and held-out)   PASS
benchmark invariants                           PASS
```

## License

Apache License 2.0. Third-party components keep their own licenses; see
`THIRD_PARTY_COMPONENTS.md` in the archive.
