# CURRENT_STATE.md

> Development snapshot for Yekaterina v1.5, as of 2026-12-10.

## Current milestone

**M0 — foundation for open v1.5 development.**

v1.4.0 Free is the published stable release. v1.5 is developed openly on public `dev/*` branches of this repository under the Apache License 2.0. The earlier plan to move post-v1.4 development to a private commercial line was dropped on 2026-12-10.

| Item | State |
|---|---|
| Published stable | **v1.4.0 Free** (2026-09-15) |
| Development branch | **`dev/v1.5`** (branched from `dev/v1.4` at `d227177`) |
| Package metadata | `1.4.0` (unchanged until the first v1.5 operation lands) |
| MCP initialize identity | `1.0.0` (hash-pinned, see `CLAUDE.md`) |
| Operations | **1,429** |
| MCP tools | **3** — `yk.compute`, `yk.find`, `yk.spec` |
| Golden gate | **527/527** |
| Frozen v1.2 full audit | **1,410/1,410** |
| Benchmark baseline | `bench_results/v1.4.0-frozen/` |
| Rust toolchain | 2024 / pinned 1.98.0 |
| License | Apache-2.0 |

## Layering

- `src/registry.rs` / `src/engine.rs` — frozen v1.2 baseline, 1,410 operations.
- `src/registry_v13.rs` / `src/engine_v13.rs` — frozen v1.3 aggregate layer, 1,425 operations.
- `src/registry_v14.rs` / `src/engine_v14.rs` — v1.4 aggregate layer, 1,429 operations.
- `src/math_v14.rs` — v1.4-only math implementation.

## v1.5 plan

Strengthen what exists before adding more. In order:

1. **M0 — foundation.** Open-source license alignment, this state document, `dev/v1.5`, v1.4 benchmark baseline.
2. **M1 — accuracy and discovery.** Only 489 of 1,429 operations have value-checked Golden cases; the full audit checks execution and return shape, not values. 320 operations in `src/registry.rs` declare their arguments only as `args...`. Add an independent reference generator, grow Golden coverage starting with high-frequency families, and measure `yk.find` discovery success.
3. **M2 — installation.** `--version`, `selftest` and per-host `install` commands, a one-line installer, and version-free install docs.
4. **M3 — first new operations (v1.5.0).** Calendar dates; hashes and encodings.
5. **M4 — second new operations (v1.6.0).** Strings, semantic versions, table aggregation; macOS and Linux builds.

## Known constraint for M1

`src/registry.rs` is pinned by `SOURCE_INTEGRITY_V12.txt` and checked by `scripts/static_audit_v14.py`. The 320 `args...` signatures therefore cannot be filled in place without unfreezing the v1.2 layer. M1 must choose between a v1.5 signature overlay consulted by `yk.spec` and a deliberate, recorded unfreeze.

## Release gate

Every change must keep `.github/workflows/ci.yml` green: static audits, locked tests, clippy and release build, runtime verifiers, Golden, the strict full audit and benchmark invariants.

Operation count is not a release success metric.
