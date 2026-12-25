# REPO_MAP.md

> Where things are. Locations and ownership only — no implementation detail.

## Top level

| Path | Responsibility |
|---|---|
| `src/` | The whole engine. Flat module list, no subdirectories. |
| `tests/` | Integration tests. Most use `#[path = "../src/x.rs"] mod x;` includes, not the library target. |
| `benches/micro.rs` | In-process micro suite (`harness = false`). |
| `bench/` | Python MCP benchmark harness (drives the real binary over stdio). |
| `golden/` | 527-case correctness oracle (`cases.json`, `run_golden.py`, `mcp_client.py`). |
| `full_audit/` | Per-opcode capability audit: every registered opcode must execute. |
| `scripts/` | Static audits, integrity generators, operation verifiers. |
| `docs/` | Design and release history. `V11_*` / `V12_*` are retained release-history docs; v1.3 finalization state is summarized in `CURRENT_STATE.md`. |
| `.github/workflows/ci.yml` | The authoritative release-finalization gate list. |
| `target/`, `*_results/` | Build and measurement output. Not analysed. |

Outside the crate, `../../` (`포폴/Yekaterina/`) holds archived source zips and
release bundles for earlier versions plus a `_scratch/` working directory. Those
are snapshots, not part of this tree.

## Entry points

| Entry point | File | Note |
|---|---|---|
| Process `main` | `src/main.rs` | Resolves worker count, then `Yekaterina::with_workers(n).serve(Stdio::start())`. |
| Transport | `src/stdio.rs` | Reads stdin on its own thread, one JSON-RPC message per line; answers lines that are not requests. |
| Library root | `src/lib.rs` | Aliases the frozen v1.2/v1.3/v1.4 registry layers and exposes `registry_v15` as the live `registry`, with `engine_v14` as the live `engine`. |
| MCP tools | `src/server.rs`, `#[tool_router] impl Yekaterina` | `yk.compute`, `yk.find`, `yk.spec`. |
| Historical operation dispatch | `src/engine.rs`, `execute` | Frozen v1.2 execution engine for the legacy surface. |
| Live operation dispatch | `src/engine_v15.rs` | Dispatches the v1.5 CAD operations to `cad_v15` and delegates everything else to `engine_v14` -> `engine_v13` -> the frozen v1.2 engine. |
| Historical opcode table | `src/registry.rs`, `OPERATIONS` | Frozen v1.2 catalog: 1,410 operations. |
| Live aggregate opcode table | `src/registry_v15.rs` | v1.4 aggregate (1,429 operations) with real argument names laid over the 320 `args...` entries. |

## Core modules

### `server` — `src/server.rs`
MCP handler and request orchestration. Owns mutable server state.
- Symbols include `Yekaterina`, `execute_any`, registry mutation helpers, batch execution, pipeline execution, argument resolution, rendering, and expression evaluation.
- MCP surface remains exactly three tools: `yk.compute`, `yk.find`, `yk.spec`.

### `registry_v15` — `src/registry_v15.rs`
The live registry for v1.5. Re-exports the v1.4 aggregate and replaces only `args` for the 320 operations the frozen v1.2 table declares as `args...`.
- Names come from `full_audit/signatures_v15.json` through `scripts/gen_signatures_v15.py`.
- `resolve` and `OPERATIONS` return the same operations as v1.4. `search` replaces the 113 hidden duplicates in `V15_HIDDEN` (from `full_audit/hidden_v15.json`) with their canonical operation; see `docs/V15_DUPLICATE_AUDIT.md`.
- Holds the 57 CAD operation specs. `search` finds them by curated phrases (`CAD_HINTS`, word order kept) and then by `find_v2`; measured by `scripts/measure_cad_discovery.py`, see `docs/V15_CAD_3D.md`.
- Gated by `scripts/static_audit_v15.py` and `scripts/verify_v15_signatures.py`.

### `search_v1` — `src/search_v1.rs`
- The search of the frozen v1.2 to v1.4 registries, answered from an index (v2.21.1). Same answers, held by a test.

### `find_v2` — `src/find_v2.rs`, `src/find_terms.tsv`
Ranking of `yk.find` for plain-English requests: weighted fields, one line of search terms per visible operation, formulas and unit pairs read from the request. See `docs/THEME_DISCOVERY.md`.

### `product_v2` — `src/product_v2.rs`
Products and quotients evaluated with separate exponents when a partial result could leave the double range; called by `fixes_physics_v2` and `engine_v15`.

### `registry_v13` — `src/registry_v13.rs`
The live aggregate read-only registry for v1.3.
- Preserves all 1,410 v1.2 operation names and ordering.
- Appends 15 registered transformer-native operations.
- Total live built-in/control operation count: **1,425**.

### `registry` historical source — `src/registry.rs`
Frozen v1.2 static opcode table and name-resolution implementation.
- Retained as an auditable baseline rather than rewritten during the v1.3 migration.
- Historical operation count: **1,410**.

### `cad_v15` — `src/cad_v15.rs`
29 2D CAD geometry operations under `geo.*`: intersections, construction, arcs, chamfer and offsets, DXF bulge arcs and polylines, point transforms, hole patterns and distances. Gated by `scripts/static_audit_v15.py` and `scripts/verify_v15_cad_runtime.py`; manifest `full_audit/opcodes_v15_cad.json`, fixtures `full_audit/fixtures_v15_cad.json`.

### `cad_std_v15` — `src/cad_std_v15.rs`
ISO 286 limits and fits (tables transcribed from ISO 286-1), tolerance stack-up, inch fractions and degrees-minutes-seconds. Sources, rules and known differences: `docs/V15_CAD_STANDARDS.md`; reference data `full_audit/iso286_2_reference.json`; gate `scripts/verify_v15_cad_std.py`.

### `cad_mech_v15` — `src/cad_mech_v15.rs`
Sheet-metal bends, ISO metric threads (ISO 261 combinations, ISO 724 dimensions, ISO 898-1 stress area), ISO 273 clearance holes, bolt torque, and section properties of polygons with holes and standard shapes. Sources and conventions: `docs/V15_CAD_MECHANICAL.md`; reference data `full_audit/iso_thread_reference.json`; gate `scripts/verify_v15_cad_mech.py`.

### `cad_3d_v15` — `src/cad_3d_v15.rs`
3D planes (`[nx, ny, nz, d]`), 3D segment distance, rotation about an arbitrary axis, and triangle-mesh area, watertight check, volume, centroid and inertia tensor. Docs `docs/V15_CAD_3D.md`; gate `scripts/verify_v15_cad_3d.py`.

### `engine_v15` — `src/engine_v15.rs`
Live dispatcher: a panic guard (a panic answers `INTERNAL`), the `guards_v15` input check, then one match on the opcode's family that calls only the modules owning that family, in a fixed order (see "v2 layer" below), then the frozen `engine_v14`. A test keeps the unrouted chain and requires every registered operation to answer identically. Design and measurements: `docs/THEME_PERF_ROUTING.md`.

### `guards_v15` — `src/guards_v15.rs`
Non-negative input guards for 18 operations whose frozen implementations accepted physically impossible negative input. Table generated from `full_audit/guards_v15.json`.

### `engine_v13` — `src/engine_v13.rs`
Live aggregate dispatcher.
- Routes `xfmr.*` operations to the transformer-native implementation.
- Delegates legacy operations to the frozen v1.2 engine.

### `engine` historical source — `src/engine.rs`
Frozen v1.2 stateless dispatcher for the legacy operation surface.
- Tries precision execution, then family dispatch, then the inline base math/stat set.
- Retained unchanged as migration evidence.

### `safety` — `src/safety.rs`
Execution-safety classification. Never exposed over MCP.
- Classifies pure and serialized/control execution behavior.

### `scheduler` — `src/scheduler.rs`
Batch planning only; executes nothing.
- Handles concurrent versus ordered placement and cost estimation.

### `pool` — `src/pool.rs`
The worker-pool implementation and the only audit-approved location for OS-thread creation.

### `limits` — `src/limits.rs`
Request/result size accounting and result-budget enforcement.

### `user_ops` — `src/user_ops.rs`
User-defined operations: formulas, composites, packs, snapshots, import/export, and validation.

### `storage` — `src/storage.rs`
Generation-numbered JSON snapshots of the user registry.

### `formula` — `src/formula.rs`
Safe arithmetic expression parser/evaluator used by expression execution and several numerical/solver families.

### `model` — `src/model.rs`
MCP schema surface (`ComputeParams`, `FindParams`, `SpecParams`). The model-facing request schema remains compatibility-frozen.

### `precision` — `src/precision.rs`
Exact arithmetic (`int.*`, `dec.*`, `base.*`) over the precision dependencies and consulted before ordinary family dispatch.

## Operation modules

The legacy engine dispatches by opcode family prefix. v1.3 additionally exposes the transformer-native `xfmr.*` surface through the aggregate shim.

| Prefix | Module(s), in fallback order |
|---|---|
| `math` | `extra_math`, then the inline `match` in the historical engine |
| `stat`, `reg`, `test` | `inference` → `stats` → `advanced_stats` |
| `prob` | `probability` → `advanced_probability` |
| `num` | `numerical` → `advanced_numerical` |
| `mat` | `matrix` → `advanced_matrix` |
| `signal` | `signal` → `advanced_signal` |
| `int`, `dec`, `base` | `precision` (resolved before family dispatch) |
| `bit`, `base` | `radix` |
| `vec` | `vector` |
| `linalg` | `deep_linalg` |
| `geo` | `geometry` |
| `pct`, `fin`, `unit` | `practical` |
| `alg` | `algebra` |
| `cplx` | `complex_math` |
| `special` | `special_functions` |
| `optimize` | `optimization` |
| `ode`, `series`, `curve`, `frame`, `predicate` | same-named module |
| `verify` | `verification` |
| `data` | `data_ops` |
| `disc` | `discrete` |
| `info` | `information` |
| `phys`, `eng`, `mech`, `fluid`, `elec`, `optics`, `wave` | `physics`, `engineering`, `mechanics`, `fluids`, `electrical`, `optics`, `waves` |
| `thermo`, `chem`, `net`, `color`, `astro`, `time`, `geod` | `thermodynamics`, `chemistry`, `networking`, `color`, `astronomy`, `time_ops`, `geodesy` |
| `xfmr` | v1.3 transformer-native modules `transformer_candidate`, `transformer_winding` through `engine_v13` |
| `test` (multiple comparisons) | `multiplicity` |
| v1.4 additions | `math_v14` (operations), `registry_v14` (aggregate registry and `yk.find` ranking), through `engine_v14` |

## v2 layer (themes v2.1 to v2.15)

Every v2 theme adds, above the frozen engine: a correction layer for defects its
reference found in frozen operations (`fixes_*_v2.rs`; the frozen files are not edited)
and a module of new operations. `engine_v15` calls, for the family of the opcode and in
this order, the correction layers, the CAD modules, the v2 operation modules and the
theme module; the first that claims the opcode answers. Operations are registered in
`registry_v15.rs` (`V2_OPERATIONS`) and listed per theme in `full_audit/opcodes_v2.json`;
each theme has a document `docs/THEME_*.md` and reference files in `verify/themes/`.

| Families | Correction layer | New operations | Theme document |
|---|---|---|---|
| `math`, `base`, `alg`, `int`, `disc`, `dec`, `frac` | `fixes_v2` | `math_v2`, `numtheory_v2` | `THEME_MATH.md` |
| `num`, `cplx`, `series`, `optimize` (and `alg` roots) | `fixes_numeric_v2` | `numeric_v2` (expression language `expr_v2`) | `THEME_NUMERIC.md` |
| `stat`, `prob`, `test`, `reg`, `info` | `fixes_stats_v2` (densities `dist_v2`) | `stats_v2` | `THEME_STATS.md` |
| `mat`, `linalg`, `frame`, `rot` | `fixes_linalg_v2` | `rotation_v2` | `THEME_LINALG.md` |
| `geo`, `predicate` | — | `geometry_v2` (after the v1.5 CAD modules) | `THEME_GEOMETRY.md` |
| `phys`, `eng`, `wave`, `xfmr`, `mech`, `elec`, `fluid`, `thermo`, `chem`, `geod`, `optics`, `astro`, `unit` | `fixes_physics_v2` (it also runs first for `data` and `time`, whose hidden aliases it resolves) | `mech_v2`, `elec_v2`, `thermo_v2`, `geo_v2` | `THEME_PHYSICS.md` |
| `data`, `net`, `color`, `time` | `fixes_data_v2` | `data_v2` | `THEME_DATA.md` |
| `pct`, `fin`, `unit` | fixed in place in `practical.rs` | — | `THEME_FINANCE.md` |
| `signal`, `control` | `fixes_signal_v2` | `signal_v2` | `THEME_SIGNALS.md` |
| `cad` | `cad_std_v2` wraps the v1.5 ISO 286 operations | `cad_std_v2` (tables: generated `cad_tables_v2.rs`, from `full_audit/standards/` by `scripts/gen_cad_tables_v2.py`) | `THEME_CAD_STANDARDS.md` |
| `expr`, `udo`, pipelines | fixed in `formula.rs`, `user_ops.rs`, `storage.rs` | — | `THEME_EXPR_UDO.md` |

`selftest.rs` holds the checks of `yekaterina selftest`. Development tools are listed in
`docs/DEV_SETUP.md`.

## Tests and gates

| Where | What it covers |
|---|---|
| `tests/` | Integration and operation-family regression tests. |
| `golden/` | **527/527** MCP-level correctness regression corpus. |
| `full_audit/` | Frozen v1.2 **1,410/1,410** full-capability evidence plus v1.3 transformer manifests/fixtures. |
| `scripts/static_audit_v13.py` | v1.3 aggregate static audit, including synchronized `Cargo.toml` / `Cargo.lock` package version at **1.3.0**. |
| aggregate operation manifest | **1,425 total / 15 `xfmr.*`** operations. |
| `scripts/verify_v13_transformer_runtime.py` | Real release-binary discovery/spec/execution verification for the promoted transformer surface. |
| `cargo test --locked --all-targets` | Complete Rust test gate. |
| `cargo clippy --locked --all-targets` | Complete lint gate. |
| release build | Locked release build gate. |
| benchmark invariants | Timing-independent schema/determinism/error-envelope checks. |
| `RELEASE_CHECKLIST_V13.md` | Final v1.3 acceptance and promotion procedure. |

## Repository roles

- `stickleetoto/Yekaterina-Dev` — v1.3 release finalization and subsequent development.
- `stickleetoto/Yekaterina` — promoted stable distribution and release evidence, currently on v1.2.0 until v1.3 promotion.

For the authoritative release-finalization snapshot, use `CURRENT_STATE.md`.
