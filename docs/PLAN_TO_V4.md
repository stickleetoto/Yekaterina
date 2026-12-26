# Detailed plan, v2.16 to v4

> Written 2026-12-26. `docs/ROADMAP.md` says where the project stands and lists the
> versions; this file says what each one contains, how it is checked and when it is done.
> A version is planned here before it is built. Changes to a plan are made here first.

## What each major line is for

| Line | Question it answers | Done when |
|---|---|---|
| **v2** Verified core | Is every answer right? | every operation value-checked, found from a sentence, installable on three platforms |
| **v3** Complete toolbox | Is the operation there? | one engine; dates, text, tables, hashes, quantities, kinematics on the v2 quality bar |
| **v4** Provable answers | How do I know this answer is right? | results that carry an error bound, an exact form or a certificate a reader can check |

## Rules for every version

- **Surface:** three tools, 412 tokens, `initialize` 1.0.0. Nothing below changes them.
- **Correctness:** an independent reference (written without reading the new code) for
  every new operation, with values, boundaries and the error contract. Results of
  existing operations change only as named defect fixes.
- **Discovery:** a held-out request set written before it is measured, measured once,
  gated at the floor. Tuning uses separate tuning sets only.
- **Speed:** no decidable benchmark case more than 2 % slower than the previous release.
- **Sources:** tables and constants only from legally public documents, cited, and
  transcribed twice when transcribed by hand. No source, no operation.
- **Release:** small commits, CI green, `dev/v2` -> `main`, provenance pull request,
  published binary downloaded and checked.

Size: **S** up to 10 operations or one mechanism, **M** 10-20, **L** a structural change.

## Order, and why it changed

Correctness is ahead of reach: every operation is value-checked, but the theme held-out
sets find the right one first only 68.7 % of the time, and there is one platform and no
installer. Discovery (v2.16) and installation (v2.17, moved forward from v3.11) therefore
come before more operations.

---

# v2: closing the verified core

## v2.16 Discovery: the weak themes (M)

**Goal.** A request in plain words finds the operation in the themes where it does not.

| Part | Content |
|---|---|
| Tuning sets | requests written per theme for numerics, units, geometry, finance, expressions and user operations, thermofluids: at least 25 each, disjoint from every held-out set (checked by a script) |
| Changes allowed | summaries, aliases, synonyms and general ranking rules, each justified by a tuning miss |
| Fresh held-out sets | one new set per tuned theme, written by an agent that sees neither the tuning sets nor the changes; measured once |
| Defect carry-over | `thermo.convection`, `thermo.thermal_stress`: products whose partial product leaves the double range (31 recorded cases) |

**Gates.** No existing held-out gate drops. Report the old held-out sets and the fresh
ones separately; the target is 70 % top-1 on the fresh sets of the tuned themes. Missing
the target does not block the release; hiding it would.

## v2.17 Installation and platforms (M)

**Goal.** From download to a working MCP server in one command, on three systems.

| Part | Content |
|---|---|
| `yekaterina install [host]` | writes the MCP entry for Claude Desktop, Claude Code and Codex; shows the change, makes a backup, keeps every other entry, is idempotent; `--dry-run`, `--print` |
| `yekaterina uninstall [host]` | removes only its own entry |
| `yekaterina doctor` | binary, version, self-test, store location and writability, which hosts have an entry and whether it points at this binary |
| Release builds | Linux x64 (static), macOS arm64 and x64 beside Windows x64, each with a checksum and a self-test run on its own system |
| H1 | the theme references run on Windows and macOS in CI as well as Linux |

**Gates.** Configuration tests run only on temporary directories. A malformed or
unreadable configuration is reported and left untouched. Byte-exact restore from the
backup.

## v2.18 Finance 2 (M)

`fin.xnpv`, `fin.xirr` (dated cash flows, Actual/365 as spreadsheets define them),
`fin.day_count` (30/360 US, 30E/360, Actual/360, Actual/365F, Actual/Actual ISDA),
`fin.year_fraction`, `fin.annuity_due_pv`, `fin.annuity_due_fv`,
`fin.bond_ytm`, `fin.accrued_interest`, `fin.bond_duration`, `fin.bond_convexity`.

**Reference.** Exact rational day counts; mpmath for yields; the published definitions of
the conventions. **Contract points.** Dates as ISO strings, invalid dates are DATE; XIRR
picks the root nearest 10 % as `fin.irr` does and says NO_ROOT when there is none.

## v2.19 Geodesy 2 and colour 2 (M)

`geod.geodesic_inverse`, `geod.geodesic_direct` (Karney's series, no failure near the
antipode), `geod.mgrs_encode`, `geod.mgrs_decode`, `geod.ups_forward`, `geod.ups_inverse`;
`color.lab_to_lch`, `color.lch_to_lab`, `color.xyz_to_luv`, `color.luv_to_xyz`,
`color.delta_e_cmc`.

**Reference.** mpmath integration of the geodesic equations, not a port of the same
series; closure properties (direct after inverse) to a nanometre.

## v2.20 Thermodynamics 2 (S)

`thermo.ideal_gas_mass`, `thermo.latent_heat`, `thermo.clausius_clapeyron`,
`thermo.antoine_pressure`, `thermo.antoine_temperature` (coefficients are arguments, not a
built-in table), `thermo.dew_point_magnus`, `thermo.humidity_ratio`,
`thermo.relative_humidity`, `thermo.moist_air_density`, each with its stated range.

## v2.21 Hardening and close of v2 (L)

- Property fuzz over every operation: random arguments of every JSON type and magnitude.
  No panic, no NaN or infinity in a success, every error code documented, no reply slower
  than one second.
- The transport under malformed input (UTF-8, nesting, truncated lines, very long lines).
- The timing-sensitive server test (F2) made deterministic.
- Dependency audit in CI (RustSec), `SECURITY.md`, protected `main`.
- Documents of v1 and the alphas moved to `docs/history/`; clippy clean outside the
  frozen files.

---

# v3: the complete toolbox

## v3.0 One engine (L)

**Goal.** One registry and one dispatcher instead of the v1.2 -> v1.5 -> v2 stack.

- One table generates names, aliases, argument names, summaries, cost codes and dispatch.
- The table names, per operation, the correction that runs before the v1 code; the frozen
  registry and engine files retire to `src/legacy/` for the equivalence test only. (The
  correction files stay separate: `docs/THEME_ENGINE.md` says why.)
- `yk.find` rebuilt on one index (O2b): today 0.94 of 1.06 ms per query re-tokenizes
  summaries.
- `expr.eval` answers TYPE for a non-string expression.

**Gates.** Byte-identical replies on golden, full audit, every theme file, the identity
corpus (over 190,000 requests) and the hostile corpus, except the changes listed here.
Per-call cost and `yk.find` latency lower than v2.21, never higher in a decidable case.

## v3.1 Dates and durations (M): moved forward, done as v2.22

Built on 2026-12-26 without the v3.0 engine; the number v3.1 stays free. What was built:
`docs/THEME_DATES.md`. The plan was:

`date.parse`, `date.format`, `date.add`, `date.diff`, `date.weekday`, `date.iso_week`,
`date.from_iso_week`, `date.day_of_year`, `date.julian_day`, `date.from_julian_day`,
`date.is_leap`, `date.days_in_month`, `date.month_end`, `date.business_days`,
`date.add_business_days` (holidays are an argument), `date.easter`, `date.to_unix`,
`date.from_unix`, `date.duration_parse`, `date.duration_format`.
Proleptic Gregorian, years 1 to 9999, fixed offsets only: no time-zone database.
**Reference.** Python `datetime`, every day of 400 years.

## v3.2 Hashes and encodings (M)

Done as v2.23 on 2026-12-26 (`docs/THEME_HASHES.md`).

`hash.md5`, `hash.sha1`, `hash.sha256`, `hash.sha512`, `hash.sha3_256`, `hash.blake2b`,
`hash.hmac_sha256`, `hash.fnv1a`, `enc.base16`, `enc.base32`, `enc.base58`, `enc.base64`,
`enc.base64url`, `enc.percent` and their decoders. Input is UTF-8 text or hex bytes, never
a file. **Reference.** NIST and RFC test vectors, Python `hashlib`. **Said plainly:** for
checksums and identifiers, not for protecting secrets; MD5 and SHA-1 are marked broken.

## v3.3 Strings and text (M)

`str.length` (bytes, code points, graphemes), `str.case`, `str.normalize`, `str.reverse`,
`str.distance` (Levenshtein, Damerau), `str.similarity` (Jaro-Winkler), `str.slug`,
`str.count`, `str.words`, `str.sort`, `str.diff`, `str.is_palindrome`.
**Reference.** Unicode's own test files at a named version.

## v3.4 Identifiers and versions (S)

`semver.parse`, `semver.compare`, `semver.satisfies`, `semver.bump`, `id.uuid_parse`,
`id.isbn_check`, `id.isbn_convert`, `id.iban_check`, `id.ean_check`, `id.vin_check`.
**Reference.** The semver.org examples and the check-digit definitions.

## v3.5 Tables (L)

`table.select`, `table.filter`, `table.sort`, `table.group`, `table.pivot`, `table.join`,
`table.window`, `table.describe`, `table.from_csv`, `table.to_csv`, with row and byte
limits. Conditions use the expression language. **Reference.** pandas on random tables,
differences in null handling documented.

## v3.6 Solid geometry (M)

`mesh.volume`, `mesh.repair_report`, `mesh.section`, `solid.revolve`, `solid.sweep_area`,
`solid.aabb`, `solid.obb`, `solid.transform`, `mesh.from_stl_ascii`, `mesh.convex_hull`.
**Reference.** Closed forms of primitives, exact rational arithmetic on integer meshes.

## v3.7 Quantities (L)

A value with a unit (`"3.5 kN"`) through `qty.eval`, `qty.convert`, `qty.check`: dimension
errors instead of wrong numbers. SI exact definitions, NIST SP 811 factors (public).
Temperature differences and temperatures are different kinds.

## v3.8 Engineering economics (S)

Depreciation (straight line, declining balance, sum of years, units of production),
break-even, payback, equivalent annual cost, life-cycle cost, real and nominal rates.

## v3.9 Electronics design (M)

E-series divider and feedback pairs, LED resistor, op-amp gain and bandwidth, RC/RL/LC
filters from components, regulator dissipation, microstrip and stripline impedance with
the formula's published source and range.

## v3.10 Kinematics (M)

Homogeneous transforms, Denavit-Hartenberg chains, forward kinematics, two- and three-link
inverse kinematics (all branches), Jacobian and singularity measure, differential-drive
and Ackermann odometry, trapezoidal and S-curve profiles.

## v3.11 Probability and simulation 2 (M)

More distributions with accurate tails, seeded sampling, order statistics, queueing
(M/M/1, M/M/c), reliability (series, parallel, k-out-of-n), Markov chains.

## v3.12 Discovery 2 and close of v3 (L)

One ranking for all operations, fresh held-out sets per theme, **Korean requests measured
and gated**, latency budget 1 ms per `yk.find`.

---

# v4: provable answers

v4 keeps the three tools and adds a second kind of result: not only the number but what
makes it trustworthy. An operation that offers a certificate has a checker that is simpler
than the solver and runs independently of it.

## v4.0 Contract 4 (L)

- The only release that may break names: hidden duplicates are removed, each with an
  entry in a published name map; a removed name answers MOVED with its successor.
- Expression grammar 2: `-2^2` is -4, functions and comparisons; v3 grammar stays
  available by name (`expr.eval3`).
- One error object: code, the argument it is about, one sentence.
- v3 receives correctness fixes for one year (`release/v3` branch).

## v4.1 Guaranteed intervals (L)

`ival.add` ... `ival.pow`, `ival.sqrt`, `ival.exp`, `ival.log`, `ival.sin`, `ival.eval`
(an enclosure of an expression over boxes), `ival.root` (interval Newton: proves a root is
there and unique). Outward rounding. **Gate.** The true value, computed at 200 digits, is
inside every enclosure on 10^6 random cases: one miss blocks the release.

## v4.2 Measurement uncertainty (M)

`unc.propagate` (first order, correlated inputs), `unc.monte_carlo` (seeded), `unc.budget`,
`unc.expanded`, `unc.combine_type_a`, `unc.welch_satterthwaite`. **Reference.** The worked
examples of the GUM (JCGM 100, published free of charge).

## v4.3 Arbitrary precision (M)

`big.eval`, `big.const`, `big.exp`, `big.log`, `big.trig`, `big.gamma`, `big.zeta`: N
correct digits (ceiling 10,000), each digit certified by an error bound.

## v4.4 Symbolic core (L)

`sym.simplify`, `sym.expand`, `sym.factor` (over the rationals), `sym.diff`,
`sym.integrate_rational`, `sym.solve_poly`, `sym.partial_fractions`, `sym.series`,
`sym.equal`. Polynomials and rational functions over Q, elementary functions for `diff`
and `series`. **Checker.** Every result is verified by exact evaluation at random points
and, for factorisation and integration, by expanding or differentiating back.

## v4.5 Exact linear algebra (M)

Rational solve, determinant, rank, inverse and nullspace; Hermite and Smith forms with
their transformation matrices; LLL. **Certificate.** The transformation matrices.

## v4.6 Optimisation with certificates (L)

`opt.lp` (primal and dual solution), `opt.milp` (small), `opt.qp`, `opt.assignment`,
`opt.knapsack`, `opt.transport`. **Certificate.** Dual feasibility and zero gap in exact
arithmetic; for infeasible problems a Farkas vector.

## v4.7 Graphs (M)

Shortest paths, spanning tree, maximum flow with minimum cut, matching with a vertex
cover, topological order or a cycle, components, bridges, planarity test for small graphs.
**Certificate.** Potentials, cuts, covers: each proves optimality.

## v4.8 Differential equations 2 (L)

Stiff solvers (Rosenbrock, BDF), events, dense output, boundary value problems, error
estimates checked against tight-tolerance references on the standard test problems.

## v4.9 `cert.*`: asking for the proof (M)

`cert.compute(op, args)` returns the value with an enclosure or certificate where one
exists and says NONE where it does not; `cert.check(certificate)` verifies one without
running the solver. **Gate.** Mutated certificates are rejected (every single-field
mutation of a corpus).

## v4.10 Reproducible work (M)

`run.record` / `run.replay` of a pipeline: inputs, operation versions and results with a
content hash; packs with a hash and a declared engine range. No signing keys in the
engine.

## v4.11 Everywhere (L)

A Rust crate with a stable interface, a WebAssembly build, a Python wheel and a C
interface over the same core; the same reference files run on each.

## v4.12 Close of v4 (L)

Every operation is in one of three published classes: exact, bounded (with its bound),
or approximate (with its measured error). A generated table lists them all.

---

## Dependencies

```text
v2.15 -> v2.16 discovery -> v2.17 install -> v2.18 finance -> v2.19 geodesy -> v2.20 thermo -> v2.21 hardening
v2.21 -> v3.0 engine -> v3.1 dates -> v3.5 tables
                     -> v3.2 hashes, v3.3 strings -> v3.4 identifiers
                     -> v3.7 quantities -> v3.8 economics, v3.9 electronics
                     -> v3.6 solids, v3.10 kinematics, v3.11 simulation -> v3.12
v3.12 -> v4.0 contract -> v4.1 intervals -> v4.2 uncertainty, v4.3 precision, v4.8 equations
                       -> v4.4 symbolic -> v4.5 exact algebra -> v4.6 optimisation, v4.7 graphs
                       -> v4.9 certificates -> v4.10 records -> v4.11 embedding -> v4.12
```

v2.18, v2.19 and v2.20 do not depend on each other and may change places.

## Risks

| Risk | Where | Answer |
|---|---|---|
| Tuning on held-out data | v2.16, v3.12 | disjointness checked by a script; fresh sets by an agent that has not seen the changes |
| Damaging a user's host configuration | v2.17 | backup, dry run, refuse what cannot be parsed, tests on temporary directories only |
| A rewrite that changes answers | v3.0 | identity corpus first, rewrite second; no feature in the same version |
| Reference and code sharing one mistake | all | a different method for the reference, not a port |
| Outward rounding wrong on one platform | v4.1 | software rounding by `next_up` / `next_down`, no rounding-mode switches |
| Scope | v4 | each version ships alone; a late one moves, it does not shrink its gates |
