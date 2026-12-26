# CURRENT_STATE.md

> Snapshot for Yekaterina v2.23, as of 2026-12-26.

## Current milestone

**v2.23.0 released** (theme: Hashes and encodings, `docs/THEME_HASHES.md`). Development line `dev/v2`; next theme v3.0 One engine (`docs/ROADMAP.md`).

v1.5.0 (2026-12-14) was the first release under the Apache License 2.0. Development has been open on this repository since; the earlier plan to move post-v1.4 development to a private commercial line was dropped on 2026-12-10.

| Item | State |
|---|---|
| Published stable | **v2.23.0** (2026-12-26); previous v2.21.1 (2026-12-26); v2.22 was not published on its own |
| Development branch | **`dev/v2`**; theme work on short `feat/*` branches, deleted once merged |
| `main` | carries the full source since 2026-12-20 (PR #57 merged `dev/v2` into the former distribution-only `main`); a release adds `releases/vX.Y.Z/SOURCE_PROVENANCE.txt` on `main`, which triggers the promote workflow |
| Package metadata | `2.23.0` |
| MCP initialize identity | `1.0.0` (hash-pinned, see `CLAUDE.md`) |
| Operations | **1,691** (1,429 + 57 CAD + 205 v2) |
| MCP tools | **3** — `yk.compute`, `yk.find`, `yk.spec` |
| Golden gate | **527/527** |
| Frozen v1.2 full audit | **1,410/1,410** |
| Benchmark baseline | `bench_results/v1.5.0-frozen/` (previous `bench_results/v1.4.0-frozen/`) |
| Operation table | `src/operations.rs`: one row per operation, the only place that says what it is and which module computes it (`docs/THEME_ENGINE.md`) |
| Engine | `src/engine.rs`: sign check, corrections of the row, its module, check of the result |
| Rust toolchain | 2024 / pinned 1.98.0 |
| License | Apache-2.0 |

## Layering

- `src/operations.rs` (table), `src/registry.rs` (lookup), `src/engine.rs` (dispatch), `src/find.rs` (search). One of each since v3.0.
- `src/fixes_*_v2.rs` correct v1 operations; the row of the operation names them.
- `src/legacy/`: the registries and engines of v1.2 (1,410 operations), v1.3 (1,425) and v1.4 (1,429), frozen, compiled for tests only.

## v1.5 plan

Strengthen what exists before adding more. In order:

1. **M0 — foundation.** Open-source license alignment, this state document, `dev/v1.5`, v1.4 benchmark baseline.
2. **M1 — accuracy and discovery.** Only 489 of 1,429 operations have value-checked Golden cases; the full audit checks execution and return shape, not values. 320 operations of v1.2 declare their arguments only as `args...`. Add an independent reference generator, grow Golden coverage starting with high-frequency families, and measure `yk.find` discovery success.
3. **CAD month (2026-12-11 to mid-January 2027; general-purpose work is the long-term goal).** Pure geometry is `geo.*`; standards-table calculations will be `cad.*` in the same binary, separable into a pack later.
   - First slice (done): 17 operations, intersections, construction, DXF bulge arcs, point transforms, hole patterns.
   - Week 1 (done): 12 operations, arc-span intersections, arc from three points, arc endpoints and distance, chamfer, polygon and polyline offsets, bulge polyline length and area, segment distances.
   - Week 2 (done): 9 operations, ISO 286 IT grades, shaft and hole limits and fits, tolerance stack-up, inch fractions, degrees-minutes-seconds (`docs/V15_CAD_STANDARDS.md`).
   - Week 3 (done): 11 operations, sheet-metal bend allowance, deduction, flat length and K-factor, ISO metric threads, clearance holes, bolt torque, section properties of polygons and standard shapes (`docs/V15_CAD_MECHANICAL.md`).
   - Week 4: 3D basics (done: 8 operations, planes, 3D segment distance, axis rotation, mesh mass properties) and CAD discovery measurement (done: `yk.find` word matcher, 114 tuning and 57 held-out requests, `docs/V15_CAD_3D.md`); v1.5.0 released 2026-12-14 with the CAD work only (`RELEASE_CHECKLIST_V15.md`).
4. **M2 — installation (next version; moved out of v1.5.0 on 2026-12-14).** `--version`, `selftest` and per-host `install` commands, a one-line installer, and version-free install docs.
5. **M3 — first new operations (next version; moved out of v1.5.0 on 2026-12-14).** Calendar dates; hashes and encodings.
6. **M4 — second new operations.** Strings, semantic versions, table aggregation; macOS and Linux builds.

## M1 progress

- **Argument names: done.** The 320 `args...` operations of v1.2 have real names. `yk.spec` reports them, `scripts/verify_v15_signatures.py` checks all 320 against the running binary.
- **Discovery measurement: done** (2026-12-16). 197 sampled operations outside the CAD layer, a sentence and a keyword request each, split into tuning and held-out sets: sentences top-1 8.6 % / 13.0 %, keywords 63.3 % / 65.2 %. CI gates at this baseline. See `docs/V15_DISCOVERY_MEASUREMENT.md`.
- **Word matching for all operations: done** (2026-12-16). Held-out sentences top-1 13.0 % -> 52.2 %, keywords 65.2 % -> 75.4 %; CAD unchanged.
- **Summaries for stub operations: done** (2026-12-16). 683 visible operations; held-out sentences top-1 52.2 % -> 63.8 %, keywords 75.4 % -> 78.3 % (13.0 % / 65.2 % on v1.5.0).
- **Terse summaries: done** (2026-12-16). 300 more operations, 983 in total; held-out sentences top-1 73.9 % (13.0 % on v1.5.0), keywords 78.3 % (65.2 %). A CAD/general ranking change was reverted because it cost one CAD held-out request.
- Next: release the search work as v1.5.1; then one ranking for CAD and general operations, an independent reference generator and Golden growth.
- **Duplicate audit: done.** 113 operations that equal a canonical operation are hidden from `yk.find` (still executable). The 26 pairs that validated input differently are resolved: 18 operations gained a non-negative input guard (the `.nonneg` column of `src/operations.rs`), 7 pairs are correct as they are. See `docs/V15_DUPLICATE_AUDIT.md`.
- Optional trailing arguments (`phys.projectile_*` gravity, `mat.is_*` tolerance, `num.secant`/`num.false_position` tolerance and iteration limit, `num.logspace` base, `alg.poly_integral` constant, `stat.outlier_z` threshold, `num.second_derivative_expr` step) are not yet visible in `yk.spec`; the table names the commonly used arity.
- `scripts/static_audit_v12.py` already fails on the v1.4.0 source (integrity drift in `Cargo.toml`, `Cargo.lock`, `src/lib.rs`, `src/safety.rs` and four docs) and is not part of CI; CI uses `scripts/static_audit_v15.py`.

## Release gate

Every change must keep `.github/workflows/ci.yml` green: static audits, locked tests, clippy and release build, runtime verifiers, Golden, the strict full audit and benchmark invariants.

Operation count is not a release success metric.
