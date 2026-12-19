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

## Release plan (decided 2026-12-20)

Each major version has at least ten minor versions, and each minor version is
one **theme**. A theme release is done only when it meets the theme gate:

1. every visible operation of the theme is value-checked against an
   independent reference written from the definition;
2. confirmed defects of the theme are fixed in the newest layer, each with
   the old and the new value in a test, or recorded with a reason;
3. the theme's discovery is measured (tuning and held-out requests) and gated;
4. a paired A/B against the previous release shows no slowdown outside noise;
5. all CI gates pass on the exact release commit, and the release is built
   and published by the `promote` workflow on `main`.

Patch versions (x.y.1) only fix defects.

### v1.5.x - finish the CAD line
| Version | Theme |
|---|---|
| v1.5.1 | Search: word matching for all operations, 983 summaries (PR #23-#26) |

### v2 - verified core (one domain per minor)
| Version | Theme | Families |
|---|---|---|
| v2.0 | Platform | `--version`, `selftest`, generic release workflow, roadmap gates in CI |
| v2.1 | Math | `math`, `alg`, `disc`, `int`, `dec`, `bit`, `base` |
| v2.2 | Numerical methods | `num`, `series`, `special`, `optimize`, `ode`, `cplx` |
| v2.3 | Statistics and probability | `stat`, `prob`, `test`, `reg`, `info` |
| v2.4 | Linear algebra and vectors | `mat`, `linalg`, `vec`, `frame` |
| v2.5 | CAD geometry | `geo`, `curve`, `predicate` and the 2D/3D CAD layer |
| v2.6 | CAD standards and mechanical design | `cad.*`, sheet metal, threads, sections |
| v2.7 | Mechanics and materials | `mech`, `phys`, `eng` (mechanical) |
| v2.8 | Electrical | `elec`, `eng` (electrical), `xfmr` |
| v2.9 | Thermodynamics, fluids and chemistry | `thermo`, `fluid`, `chem` |
| v2.10 | Waves, optics, astronomy and geodesy | `wave`, `optics`, `astro`, `geod` |
| v2.11 | Data, networks, colour, time and units | `data`, `net`, `color`, `time`, `unit`, `pct`, `fin` |

### v3 - new capability
| Version | Theme |
|---|---|
| v3.0 | Engine: one flattened layer behind the same opcodes |
| v3.1 | Dates and durations |
| v3.2 | Hashes and encodings |
| v3.3 | Strings and text |
| v3.4 | Semantic versions and identifiers |
| v3.5 | Tables and aggregation |
| v3.6 | CAD 3D: mesh operations and transforms |
| v3.7 | Units-aware quantities |
| v3.8 | Engineering economics and finance |
| v3.9 | Distribution: install command, macOS and Linux builds |
| v3.10 | Discovery 2: one ranking for all operations, refreshed held-out sets |

Order inside a theme: measure (coverage, discovery), write independent
references, fix or record defects, improve discovery, release. A theme may add
operations when a common request in that domain has none.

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

Branch per theme, small commits, pushed as they go, merged when CI passes and
released when the theme gate is met: v1.5.1, then v2.0 and as many v2 themes
as meet the gate by 10:00. A theme that does not meet the gate is not
released.
