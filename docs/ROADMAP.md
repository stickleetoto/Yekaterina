# Yekaterina roadmap and optimization plan

> Written 2026-12-20 on `dev/v1.5` after v1.5.0 (CAD release) and the search
> work of PR #23-#26; extended 2026-12-21 after v2.11.0 with v2.12 - v2.20, a
> fuller v3 plan, the carry-over list and the release process. Navigation: `CURRENT_STATE.md` for what is true now,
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

## Release log

| Version | Date | Theme |
|---|---|---|
| v1.5.1 | 2026-12-20 | Search |
| v2.0.0 | 2026-12-20 | Platform |
| v2.1.0 | 2026-12-20 | Math |
| v2.1.1 | 2026-12-20 | Math: number theory, fractions, radix |
| v2.2.0 | 2026-12-20 | Numerical methods |
| v2.3.0 | 2026-12-20 | Statistics and probability |
| v2.4.0 | 2026-12-20 | Linear algebra and vectors |
| v2.4.1 | 2026-12-20 | Linear algebra: matrix exponential, rotations |
| v2.5.0 | 2026-12-20 | CAD geometry |
| v2.6.0 | 2026-12-20 | Mechanics and materials |
| v2.7.0 | 2026-12-20 | Electrical |
| v2.8.0 | 2026-12-20 | Thermodynamics, fluids and chemistry |
| v2.9.0 | 2026-12-20 | Waves, optics, astronomy and geodesy |
| v2.10.0 | 2026-12-20 | Data, networks, colour and time |
| v2.11.0 | 2026-12-20 | Units, percentages and finance |
| v2.12.0 | 2026-12-21 | Signals and control |
| v2.13.0 | 2026-12-21 | CAD standards and mechanical design |
| v2.14.0 | 2026-12-21 | Expressions and stateful operations |
| v2.15.0 | RELEASE_DATE | Performance: fix-layer routing |

## Where it stands (2026-12-21, after v2.11.0)

| Area | Measure | Now |
|---|---|---|
| Operations | registered | 1,613 (1,429 + 57 CAD + 127 v2) |
| Correctness | visible operations value-checked (`value_coverage.py`) | 1,500 of 1,500 = 100 % after v2.15 (v2.0: 726 of 1,373) |
| Correctness | defects found and fixed by the theme references | 584 across v2.1 - v2.11 |
| Discovery, general held-out | sentence / keyword top-1 | 73.9 % / 78.3 % (v1.5.0: 13.0 % / 65.2 %) |
| Discovery, theme held-out sets | top-1 (v2.1 - v2.11) | math 74.0, numeric 47.7, stats 76.1, linalg 72.2, geometry 54.5, mechanics 72.7, electrical 81.8, thermofluids 68.2, waves/geodesy 77.3, data 77.3, finance 59.1 % |
| Speed | per call, paired A/B vs the previous release | each release within +/-2 %; the drift since v2.6 (O6, +4 to +9 % on `batch.scalar_10000`) removed by v2.15 fix-layer routing: TODO(quiet-window run) vs v2.5.0 |
| Speed | `yk.find` per MCP call | about 2.2 ms |
| Distribution | platforms / installer | Windows x64 ZIP only, manual MCP config |
| Repository | branches | `main` carries the source since PR #57; `dev/v2` is the development line |

Operations still without a value reference: `signal` 23 of 39, `udo` 7 of 7
(stateful user-defined operations), `expr` 1 of 1, and a few in `chem`,
`optics`, `thermo`.

### Carry-over: what the theme documents left for later

| From | Item | Planned in |
|---|---|---|
| v2.6 Mechanics | material property table (sourced values, transcribed twice) | v2.13 found no legally public official source (MIL-HDBK-5J only as a third-party copy); open, needs a source |
| v2.7 Electrical | ampacity tables and via current (sourced tables) | ampacity shipped in v2.13 (IS 3961 Part V); via current open: IPC-2221/2152 are not public |
| v2.13 CAD standards | O-ring housing dimensions (ISO 3601-2) | open: no legally public copy or adoption found |
| v2.8 Thermofluids | unit-explicit ideal gas, phase change | v2.19 |
| v2.9 Geodesy | Karney geodesics (antipode-robust), MGRS / UPS | v2.18 |
| v2.10 Data | LCh colour, ISO week dates, Julian day numbers, time zones | v2.10 colour items in v2.18, dates in v3.1 |
| v2.11 Finance | XIRR / XNPV, day-count conventions, annuity due | v2.17 |
| v2.11 Finance | unit-conversion discovery at 59 % | v2.16 |
| v2.14 Expressions | expr / udo discovery from sentences at 58 % | v2.16 |
| v2.15 (`gaps_v215.py`) | `thermo.convection` and `thermo.thermal_stress` lose products whose partial product leaves the double range (31 recorded cases; scaled multiplication in `fixes_physics_v2.rs`) | v2.16 (decided 2026-12-23: v2.15 keeps its results identical to v2.14.0) |
| v2.6 - v2.10 | per-call cost drift of the fix layers | v2.15 (done) |
| v2.8 (CI) | results that depend on the platform's libm (hx_ntu on Linux) | v2.20 |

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
- D1. `--version` and `selftest` in the binary (v2.0).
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

### G. Release process (since 2026-12-20)
- G1. One theme branch (`feat/vX.Y-name`) per release, small commits pushed as
  they go; reference files written by a separate agent that does not read the
  new code; PR to `dev/v2` merged when CI passes; the branch is deleted.
- G2. `dev/v2` is merged into `main` by an ordinary PR; a release is a PR that
  adds only `releases/vX.Y.Z/SOURCE_PROVENANCE.txt` on `main`, which triggers
  `promote`. Assets and selftest are verified on the published release.
- G3. `SOURCE_INTEGRITY_V12.txt` is checked in CI (`static_audit_v15.py`);
  line endings stay as committed.

### H. Cross-platform determinism
- H1. CI runs on Linux, releases are built on Windows; a value that depends on
  the platform's `log1p` / `exp` / `pow` must not reach a gate by luck. Add a
  CI job that runs the theme files on Windows too (v2.20).
- H2. Prefer formulations whose error does not depend on the last bits of a
  library function (the v2.8 `hx_ntu` fix).

## Quality bar (every theme release)

A theme is released only when all of these hold; otherwise it waits.

| Gate | What it means |
|---|---|
| Q1 Values | Every visible operation of the theme is checked against an independent reference written from the definition (Python `math`/`fractions`/`decimal`, scipy, or a different algorithm), at typical inputs **and** at edges: zero, negative, very large, very small, boundary of the domain. |
| Q2 Errors | Each operation's error contract is tested: wrong arity `ARG`, wrong type `TYPE`, non-finite `NONFINITE`, impossible input `DOMAIN`, limits `LIMIT`. No panics; no silent `NaN`/`inf` results. |
| Q3 Properties | Where a law exists, a property check over many random inputs: inverses round-trip, identities hold, symmetric operations agree, units convert back. |
| Q4 Defects | Every defect found is fixed in the newest layer with the old and new value in a test, or recorded in `KNOWN_ISSUES.md` with a reason. |
| Q5 Discovery | A held-out request set for the theme written before any tuning; top-1 and top-5 recorded and gated; no earlier gate drops. |
| Q6 Speed | Paired A/B against the previous release: no slowdown outside +/-2 %; `yk.find` and cold start measured. |
| Q7 Docs | A theme document (`docs/THEME_<name>.md`): what is covered, conventions and units, references used, known limits. |
| Q8 Release | All CI gates on the exact release commit, release notes, and the `promote` workflow on `main` builds, smoke-tests, checks and publishes; assets verified remotely. |

## Release plan (decided 2026-12-20)

Each major version has at least ten minor versions, one **theme** each.
Patch versions (x.y.1) only fix defects. Within a theme the order is: measure
(coverage, discovery) -> write references -> fix or record defects -> add the
missing common operations -> discovery -> docs -> release.

### v1.5.x - finish the CAD line
| Version | Theme | Deliverables |
|---|---|---|
| v1.5.1 | Search | Word matching for all operations, 983 summaries (PR #23-#26); first-query and per-query search cost measured and reduced |

### v2 - verified core (one domain per minor)

**v2.0 Platform.** `yekaterina --version` and `yekaterina selftest` (runs a
fixed set of operations and checks their values, exit code for CI and users);
one generic `promote` workflow on `main` for every release; coverage report
script (value-checked operations per family) gated in CI so coverage cannot
fall; error-contract test harness used by every later theme.

**v2.1 Math** (`math`, `alg`, `disc`, `int`, `dec`, `bit`, `base`).
Q1-Q3 for all; exact-integer edge cases past 2^53 and 2^64; rounding modes
documented and checked against `decimal`; additions where missing: integer
square root, modular arithmetic set (modular add/mul/sqrt), Euler totient /
Carmichael check, rational arithmetic on exact fractions, continued fractions,
base conversion with fractional parts.
*Shipped in v2.1.0:* Q1-Q3 for all 174 operations, 13 defects fixed,
exact fractions and continued fractions (`frac.*`), inverse hyperbolics,
`log1p`/`expm1`, `nth_root`, prime sieve and n-th prime. Integer square root
(`int.sqrt`) and the totient (`alg.totient`) already existed. *Shipped in
v2.1.1:* modular add/sub/mul/sqrt on big integers, general CRT, Carmichael
function, base conversion with fractional parts, fraction power/compare and
continued-fraction convergents, and fast u64 primality and factoring.

**v2.2 Numerical methods** (`num`, `series`, `special`, `optimize`, `ode`,
`cplx`). Accuracy tables against mpmath for special functions; convergence
and iteration-limit contracts; complex branch cuts documented and tested;
additions: Brent root finding, adaptive Gauss-Kronrod integration, polynomial
roots (companion matrix), complex polynomial evaluation.
*Shipped in v2.2.0:* all six families value-checked (141 operations), 52
defects fixed (special-function accuracy, silent iteration caps, null in
lists, complex scaling), requests that never answered (panics, undecodable
lines) now answer, the four additions (polynomial roots by Aberth-Ehrlich
instead of the companion matrix) and an expression language with functions
for them (`docs/THEME_NUMERIC.md`).

**v2.3 Statistics and probability** (`stat`, `prob`, `test`, `reg`, `info`).
Fix `prob.normal_cdf` accuracy (exact `erfc`); decide and fix the `mae` alias
(the error between two lists is what users mean); scipy parity for every
distribution (pdf/cdf/sf/ppf); quantile methods named (type 7 default);
additions: weighted mean/variance, bootstrap confidence interval with a fixed
seed, Spearman and Kendall correlation if missing, Shapiro-Wilk reference.
*Shipped in v2.3.0:* all five families value-checked (263 operations), 86
defects fixed, normal_cdf by erfc, the error aliases decided (stat.*), named
quantile methods, weighted variance, seeded bootstrap, Shapiro-Wilk, nine
distribution tails and quantiles (`docs/THEME_STATS.md`). Spearman and
Kendall already existed (Kendall's tau-b fixed).

**v2.4 Linear algebra and vectors** (`mat`, `linalg`, `vec`, `frame`).
numpy parity with tolerances scaled by condition number; singular and
near-singular contracts; additions: QR, Cholesky, LU with pivots exposed,
least-squares solve, matrix exponential (Pade), 3D rotation helpers
(quaternion <-> matrix <-> Euler) with conventions stated.
*Shipped in v2.4.0:* all four families value-checked (111 operations), 62
defects fixed (one-sided Jacobi SVD, relative singularity thresholds, scaled
vector operations, CGS2 QR), conventions recorded (`docs/THEME_LINALG.md`).
QR, Cholesky, LU with pivots and least squares already existed. *Shipped in
v2.4.1:* matrix exponential and rotation helpers (quaternions, Euler angles
in all 24 scipy sequences).

**v2.5 CAD geometry** (`geo`, `curve`, `predicate`, the v1.5 CAD layer).
Robust predicates (orientation, incircle) with exact fallback; polygon boolean
area checks; additions: polygon centroid/area with holes for any input,
point-in-polygon with boundary policy, arc length/area helpers, B-spline and
Bezier evaluation, DXF entity helpers (ellipse, spline control points).
*Shipped in v2.5.0:* exact predicates (orient2d, incircle, point in polygon
with boundary report), hidden absolute tolerances removed from curve and
predicate operations (18 defects), Bezier and B-spline points, polygons with
holes (`docs/THEME_GEOMETRY.md`). *Not yet:* polygon booleans and DXF ellipse /
spline helpers.

*Order changed 2026-12-20:* CAD standards (previously v2.6) moved to v2.13. Its
deliverables are tables transcribed from the standards and need the standard
texts for a second, independent transcription; the verification-first themes
for the families with the least value coverage (mechanics, electrical,
thermofluids, waves and geodesy) come first.

**v2.6 Mechanics and materials** (`mech`, `phys`, `eng` mechanical). Beam
formulas (simply supported, cantilever: deflection, moment, shear) with sign
conventions; stress transformation and Mohr circle; buckling (Euler,
Johnson); springs (helical spring rate, stress with Wahl factor); fatigue
(Goodman, Soderberg); material property table with sources.
*Shipped in v2.6.0:* the mech/phys/eng families value-checked, 17 range
defects fixed, beams, Mohr circle and stress transformation, Euler and Johnson
buckling, helical springs with the Wahl factor, Goodman / Soderberg / Gerber
(`docs/THEME_PHYSICS.md`). *Not yet:* the material property table.

**v2.7 Electrical** (`elec`, `eng` electrical, `xfmr`). Series/parallel
networks, AC impedance with complex numbers, power factor and three-phase
power, RC/RL/RLC transients and resonance, wire gauge (AWG <-> mm2) and
ampacity tables with sources, E-series preferred values (E6-E192), PCB trace
width (IPC-2221) and via current.
*Shipped in v2.7.0:* elec/eng/xfmr value-checked, 15 defects fixed, series
RLC and parallel complex impedance, AC and three-phase power, RC/RL
transients, RLC damping, AWG, E6-E192, IPC-2221 trace width
(`docs/THEME_PHYSICS.md`). *Not yet:* ampacity tables and via current.

**v2.8 Thermodynamics, fluids and chemistry** (`thermo`, `fluid`, `chem`).
Unit-explicit ideal gas and phase-change; pipe flow (Darcy-Weisbach with
Colebrook / Swamee-Jain), pump power, Reynolds regimes; heat exchanger LMTD
and effectiveness-NTU; chemistry: molar mass from a formula string,
stoichiometry balance check, pH of weak acids/bases, dilution.
*Shipped in v2.8.0:* thermo/fluid/chem value-checked, 13 defects fixed,
Colebrook / Swamee-Jain / Darcy-Weisbach, LMTD and effectiveness-NTU, molar
mass from formulas, exact weak acid / base pH, balance check
(`docs/THEME_PHYSICS.md`). *Not yet:* unit-explicit ideal gas and phase change.

**v2.9 Waves, optics, astronomy and geodesy** (`wave`, `optics`, `astro`,
`geod`). Fix `geod.deg_to_dms` sign; WGS84 geodesics (Vincenty or Karney)
against GeographicLib values; UTM conversion; lens and mirror sign
conventions stated; Doppler (relativistic and classical) named; orbital
elements helpers.
*Shipped in v2.9.0:* wave/optics/astro/geod value-checked, 84 defects fixed
(DMS sign included), Vincenty geodesics (checked against an independent
mpmath geodesic, GeographicLib not available offline), UTM, relativistic
Doppler, thick lens, Kepler's equation, orbital elements
(`docs/THEME_PHYSICS.md`). *Not yet:* Karney's geodesics (antipode-robust).

**v2.10 Data, networks, colour and time** (`data`, `net`, `color`, `time`).
IPv6 parity with IPv4 helpers, CIDR split/merge, checksum and CRC catalogue
with standard test vectors ("123456789"), colour spaces against
CIE/sRGB references (Lab, LCh, OKLab, delta-E 2000), data-size and rate
conversions with SI vs IEC prefixes.
*Shipped in v2.10.0:* data/net/bit/color/time value-checked, 36 defects fixed,
CRC catalogue with check values, Internet checksum, Luhn, IPv6 CIDR
normalize / supernet / split / merge, Lab, OKLab, CIEDE2000
(`docs/THEME_DATA.md`). *Not yet:* LCh, ISO weeks, Julian days, time zones.

**v2.11 Units, percentages and finance** (`unit`, `pct`, `fin`). Unit tables
checked against NIST SP 811 values; finance against spreadsheet definitions
(NPV, IRR, XIRR, PMT, amortization schedule, day-count conventions).
*Shipped in v2.11.0:* unit/pct/fin value-checked, 63 defects fixed (unit name
case, psi, compounding, loans, annuities, bonds, IRR) (`docs/THEME_FINANCE.md`).
*Not yet:* XIRR / XNPV and day-count conventions (no such operations yet);
unit-conversion discovery is weak (59 %).

**v2.12 Signals and control** (`signal` and new operations). FFT parity with
numpy, window functions, filters (biquad coefficients for low/high/band-pass,
FIR design by windowing), step and frequency response of first/second-order
systems, PID discrete update.
*Shipped in v2.12.0:* all 39 signal operations value-checked, 30 defects
fixed, biquad / FIR design, IIR filtering, frequency response, Kaiser window,
step responses, second-order metrics, PID step, Bode
(`docs/THEME_SIGNALS.md`).

**v2.13 CAD standards and mechanical design** (`cad.*`). ISO 286 extended to
all hole classes up to 3,150 mm with the ISO 286-2 reference; ISO metric
fine-thread tolerance classes (6g/6H limits); keys and keyways (ISO 773/DIN
6885), O-ring grooves (ISO 3601), bearing fits, gear geometry (module, pitch
diameter, centre distance); each table transcribed and double-checked like ISO
286. Carry-over: the material property table (v2.6) and ampacity / via current
tables (v2.7), each with a cited source.
*Shipped in v2.13.0:* ISO 286 for every defined class to 3,150 mm, ISO 965-1
thread limits, ISO 261 pitches, IS 2048 keys, ISO 492 bearings and fits, gear
geometry and ISO 54 modules, IS 3961 cable ratings (`docs/THEME_CAD_STANDARDS.md`).
O-ring housings, material properties and PCB via current carried over: no legally
public source was found.

**v2.14 Expressions and stateful operations** (`expr`, `udo`, pipelines).
Value and contract references for `expr.eval` (precedence, the `-2^2`
convention, functions, limits) and the 7 `udo` operations (define, call,
list, delete, limits, persistence across restarts, concurrency); pipeline
limits (`MAX_PIPE`) and error propagation. Brings value coverage to every
visible operation except signals.
*Shipped in v2.14.0:* expr, udo and pipeline references with a store state check,
four defects fixed (intermediate overflow, composite depth, TYPE, no-op writes);
coverage 1,490 of 1,500 (`docs/THEME_EXPR_UDO.md`).

**v2.15 Performance: fix-layer routing** (no new operations). Route the
`fixes_*_v2` layers by opcode family as `engine_v15` already does for theme
modules; remove the per-call drift measured since v2.6. Gate: paired A/B
against v2.5.0 within +/-2 % on every bench case, including
`batch.scalar_10000_chunked`; results byte-identical on golden, full audit
and every theme file.

**v2.16 Discovery: tuning set for the weak themes.** A tuning request set
(separate from every held-out set) for units (59 %), numerical methods
(47.7 %) and geometry (54.5 %); better summaries and aliases only where the
tuning set shows a miss; then a fresh held-out set per theme measured once.
Gate: no held-out gate drops; target top-1 >= 70 % on the three themes.

**v2.17 Finance 2** (`fin`). XNPV and XIRR on dated cash flows (Actual/365, as
spreadsheets), day-count conventions (30/360 US and European, Actual/360,
Actual/365 fixed, Actual/Actual ISDA) with ISDA examples, annuity due (payment
at period start), bond yield to maturity and accrued interest; references
from the spreadsheet definitions and the ISDA document.

**v2.18 Geodesy 2 and colour 2** (`geod`, `color`). Karney's geodesic
algorithm (no NO_CONVERGE at the antipode) checked against the published
GeodTest lines when available, MGRS and UPS for the polar caps, LCh and
CIELUV, ΔE CMC; all against independent references.

**v2.19 Thermodynamics 2** (`thermo`, `fluid`). Unit-explicit ideal gas (any
consistent units through `unit.*`), latent heat and Clausius-Clapeyron,
Antoine vapour pressure with cited constants, psychrometrics (humidity
ratio, dew point by the Magnus form with its stated range).

**v2.20 Hardening.** A property fuzz over every visible operation (random
arguments of every JSON type and magnitude: no panic, no NaN or infinity in
a success, every error code documented), the Windows theme-file CI job
(H1), and the long-standing timing-sensitive server test (F2). Closes v2.

### v3 - new capability

v3 starts when v2.20 closes. Every v3 theme follows the same quality bar; the
"builds on" column names what it reuses, so a theme does not start before
its base is verified.

| Version | Theme | Deliverables | Builds on |
|---|---|---|---|
| v3.0 | Engine | One flattened registry and dispatcher behind the same opcodes; every previous result byte-identical on golden, full audit and all theme files; the frozen v1.4 search rebuilt behind an equivalence test (O2b); per-call cost lower than v2 in a paired A/B | v2.15 routing, v2.20 fuzz |
| v3.1 | Dates and durations | Calendar arithmetic, ISO 8601 parse/format, weekdays, ISO weeks, Julian day numbers, business days, durations, fixed-offset time zones; checked against Python `datetime` | `time` (v2.10) |
| v3.2 | Hashes and encodings | SHA-1/2/3, BLAKE2/3, HMAC, the CRC catalogue extended; base16/32/64/58, URL and percent encoding, UTF-8/16 code points; standard test vectors | `data.crc` (v2.10) |
| v3.3 | Strings and text | Length in bytes / code points / graphemes, case folding, normalization (NFC/NFKC), edit distance, slug, word counts; Unicode test data | - |
| v3.4 | Identifiers and versions | Semantic version parse / compare / range, UUID v4/v7 parse and validate, ISBN / IBAN checks | Luhn (v2.10) |
| v3.5 | Tables and aggregation | Group-by, pivot, joins on small JSON tables, descriptive statistics per column, CSV parse with limits | `stat` (v2.3) |
| v3.6 | CAD 3D | Mesh repair checks, volume of revolution, swept areas, 4x4 transforms, AABB and OBB, STL ASCII parse with limits | v2.5 predicates, v2.4.1 rotations |
| v3.7 | Units-aware quantities | Values with units through `yk.compute`, dimensional-analysis errors, conversions checked against NIST | v2.11 unit names |
| v3.8 | Engineering economics | Depreciation methods, break-even, life-cycle cost, inflation and real rates | v2.11, v2.17 finance |
| v3.9 | Electronics design pack | Dividers to E-series, LED resistor, op-amp gain, filters from components, PCB impedance (microstrip, stripline) with formula sources | v2.7, v2.12 |
| v3.10 | Robotics and kinematics | 2D/3D forward kinematics, DH parameters, 2-link inverse kinematics, differential-drive odometry | v2.4.1 rotations |
| v3.11 | Distribution | `yekaterina install` for Claude Desktop, Claude Code and Codex with backup; macOS and Linux builds in the release workflow | v2.20 H1 |
| v3.12 | Discovery 2 | One ranking for all operations, refreshed held-out sets per theme, Korean queries measured | v2.16 |

### Milestones

| Milestone | Reached when | Target |
|---|---|---|
| M-v2 complete | v2.20 released | every visible operation value-checked; no open correctness item in KNOWN_ISSUES except recorded conventions |
| M-speed | v2.15 released | per call within +/-2 % of v2.5.0 on every bench case |
| M-discovery | v2.16 released | theme held-out top-1 >= 70 % everywhere |
| M-v3 engine | v3.0 released | one registry, byte-identical results, faster than v2 |
| M-install | v3.11 released | one-command install on three hosts, three platforms |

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
| O6 | Every `yk.compute` since v2.6 | the `fixes_*_v2` layers each match the opcode before the frozen engine; theme modules were routed by family in v2.10, the fix layers are not | `batch.scalar_10000_chunked` and `cheap.*`, paired against v2.5.0 (v2.15) |

### Results so far

| # | Before | After | Change |
|---|---|---|---|
| O1 | first `yk.find` in a fresh process 11.7 ms (word index 6.5 ms of it) | 9.7 ms | stop words and synonyms in hash sets, plural endings removed in place (2 rounds x 10 processes, alternating) |
| O2 | CAD phrases split into words on every query | split once | no measurable change per query (3 us of 1.06 ms); kept because it is free |
| O2b | per `yk.find` in process 1.06 ms, of which the frozen v1.4 search is 0.94 ms (its fallback re-tokenizes all 1,429 summaries for every multi-word query) | deferred | the frozen search cannot change in place; a faster equivalent belongs to v3.0, where search is rebuilt behind an equivalence test |
| O6 | every module above `engine_v14` matched against every opcode (about 400 string compares for `math.add`); `batch.scalar_10000_chunked` +4 to +9 % vs v2.5.0 | one family match calls only the modules that own the family; in process `math.add` dispatch about a third cheaper; vs v2.5.0 TODO(quiet-window run) | v2.15, `docs/THEME_PERF_ROUTING.md`; results byte-identical (`scripts/identity_ab.py`) |

## How a theme is worked (2026-12-21)

1. Branch `feat/vX.Y-name` from `dev/v2`; measure coverage and discovery.
2. A separate agent writes the reference file from the definitions; it may
   read the frozen code for conventions but not the theme's new code.
3. Fix each defect in its own commit (family by family), push as you go;
   the reference's findings move to `FIXED_IN_VX_Y` and a `*_fixes.py` file.
4. New operations in small commits, then an independent reference for them.
5. A held-out discovery set written and committed before it is measured once;
   floors rounded down and gated.
6. Theme document, KNOWN_ISSUES, version bump (`scripts`), local CI, paired A/B
   against the previous release.
7. PR to `dev/v2`, merge on green CI, PR `dev/v2` -> `main`, then the release
   PR with only the provenance file; verify the published assets.
