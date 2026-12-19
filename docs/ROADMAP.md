# Yekaterina roadmap and optimization plan

> Written 2026-12-20 on `dev/v1.5` after v1.5.0 (CAD release) and the search
> work of PR #23-#26. Navigation: `CURRENT_STATE.md` for what is true now,
> `KNOWN_ISSUES.md` for defects, `DECISIONS.md` for why. This file says where
> the project goes next and how progress is measured.

## Principles (unchanged)

1. **Three MCP tools**, a 412-token schema and MCP `initialize` 1.0.0. Capability
   grows behind `yk.find`, `yk.spec`, `yk.compute`.
2. **A wrong value is worse than none.** Every operation should be value-checked
   against an independent reference, not only executed.
3. **Discovery is measured**, on tuning and held-out request sets, and gated.
4. **Frozen layers stay frozen.** Fixes and additions go in a new layer with a
   test that shows exactly what changed.
5. **Open source, one line.** Apache-2.0, public repository, no paid packs.

## Where it stands (2026-12-20)

| Area | Measure | Now |
|---|---|---|
| Operations | registered | 1,486 (57 CAD) |
| Correctness | visible operations value-checked by golden or a verifier | about 669 of 1,316 |
| Discovery, general held-out | sentence / keyword top-1 | 73.9 % / 78.3 % (v1.5.0: 13.0 % / 65.2 %) |
| Discovery, CAD held-out | top-1 | 84.2 % |
| Speed | per call vs v1.4.0, paired A/B | within +/-2 % |
| Speed | `yk.find` per MCP call | about 2.2 ms |
| Distribution | platforms / installer | Windows x64 ZIP only, manual MCP config |

Weakest value coverage by family: `elec` 4/38, `wave` 4/34, `geod`, `thermo`,
`mech` 5/40, `fluid`, `optics` 5/35, `time` 3/22, `phys` 3/13, `eng` 1/10,
`data` 5/21, `cplx` 10/34.

## Long-term tracks

### A. Correctness
- A1. Value-check every visible operation against an independent reference
  written from the definition (not from the Rust). Target: 1,316 / 1,316.
  Order: the weakest families above first.
- A2. Fix confirmed defects in the v1.5 layer, each with the old and new value
  in a test: `geod.deg_to_dms` sign, `prob.normal_cdf` accuracy.
- A3. Decide the `mae` alias collision (behaviour change; needs a decision).
- A4. Optional trailing arguments visible in `yk.spec`.

### B. Discovery
- B1. One ranking for CAD and general operations that keeps the CAD held-out
  rate (a first attempt cost one request and was reverted).
- B2. Ambiguous families ("capacitance", "checksum"): ranking by family intent.
- B3. Keep both held-out sets unseen; add a fresh held-out set before each
  release so tuning never meets its own test.

### C. Performance (see the optimization plan below)

### D. Distribution (M2)
- D1. `--version` and `selftest` in the binary.
- D2. Per-host `install` (Claude Desktop, Claude Code, Codex) that writes the
  MCP entry with a backup.
- D3. macOS and Linux release builds.

### E. Capabilities (M3, M4)
- E1. Calendar dates and durations; hashes and encodings (v1.6).
- E2. Strings, semantic versions, table aggregation (v1.7).

### F. Maintenance
- F1. The layer stack (v1.2 -> v1.5) resolves names in every layer; a v2
  should flatten it behind the same opcodes.
- F2. `server::tests::concurrent_mutations_do_not_lose_updates` is timing
  sensitive.
- F3. `docs/DLC.md` on `main` describes paid packs; remove it.

## Release plan

| Version | Content |
|---|---|
| v1.5.1 | Search work (#23-#26), A2 defect fixes, A1 progress, D1 |
| v1.6.0 | E1 dates, hashes, encodings; D2 install; B1 ranking |
| v1.7.0 | E2 strings, semver, tables; D3 macOS and Linux |
| v2.0.0 | F1 flattened layers, same opcodes and MCP surface |

Every release: version bump, release notes, paired A/B against the previous
release, a fresh held-out discovery set, and the `promote-vX` workflow on
`main`. Publishing is a separate, explicit decision.

## Optimization plan

Rules: measure before and after on the same machine with alternating runs
(`bench/paired_ab.py`, or the same pattern for MCP calls); keep a change only
if it wins outside noise and changes no result; record the numbers.

| # | Target | Hypothesis | Measure |
|---|---|---|---|
| O1 | First `yk.find` after start | building the word index (about 1,400 documents) is paid by the first query | time of first vs later `yk.find` in a fresh process |
| O2 | Every `yk.find` | the CAD phrase table (about 230 phrases) is tokenized again on every query | `yk.find` latency, paired |
| O3 | Every `yk.compute` | the remaining layer overhead after the name table | `bench/paired_ab.py` vs v1.4.0 source |
| O4 | Cold start | process start to `initialize` | 40 alternating pairs |
| O5 | Release binary size | 5.2 MB | file size |

## Tonight (2026-12-20, 02:00-10:00)

Work branch `work/2026-12-20`, one small commit per step, pushed as it goes:

1. This plan.
2. Optimization O1-O2 with measurements.
3. A2: fix `geod.deg_to_dms` and `prob.normal_cdf` in the v1.5 layer.
4. A1: value checks for the weakest families, one family per commit.
5. D1: `--version` and `selftest`.
6. v1.5.1 identity and notes (not published).
7. State, changelog, progress record.
