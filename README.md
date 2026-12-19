# Yekaterina

**Pure computation. Minimal tokens. Verified evolution.**

Yekaterina is a deterministic compute engine for LLM agents over MCP. It keeps the model-facing interface small while exposing a large verified operation registry behind exactly three tools.

## Stable release

**Yekaterina v2.5.0** is the CAD-geometry theme of the verified-core line: geometric predicates decided exactly (no hidden absolute tolerances), distances and areas without overflow, and exact orientation / in-circle tests, Bezier and B-spline evaluation and polygons with holes added. v2.4.1 added the matrix exponential and rotation helpers to the linear-algebra theme (v2.4.0): every `mat`, `linalg`, `vec` and `frame` operation checked against exact, mpmath and numpy references with tolerances scaled by the condition number, and 62 defects fixed, among them an SVD built on A^T A (wrong ranks, pseudoinverses and condition numbers), absolute singularity thresholds and overflowing vector norms. v2.3.0 was the statistics theme: every `stat`, `prob`, `test`, `reg` and `info` operation checked against scipy, statsmodels, mpmath or exact references, 86 defects fixed (accurate normal tails, no overflow in discrete distributions, extreme data, large degrees of freedom), `mae` now means the error between two lists, and named quantile methods, weighted variance, a seeded bootstrap interval, Shapiro-Wilk and more distribution quantiles added. v2.2 was numerical methods, v2.1 math, v2.0 added `yekaterina selftest`. v2.0.0 added `yekaterina selftest`; v1.5.1 was the search release and v1.5.0 the CAD release.

| Metric | v2.5.0 |
|---|---:|
| Operations | **1,542** (1,429 + 57 CAD + 56 v2) |
| MCP tools | **3** |
| MCP schema footprint | **412 tokens / 1,725 bytes** |
| Value-checked operations | **1,039 / 1,429** (gated per family; all math, numerical, statistics, linear algebra and geometry) |
| Golden regression corpus | **527/527** |
| Frozen v1.2 Full Capability Audit | **1,410/1,410** |
| Discovery from a sentence, held-out requests | **73.9 %** top-1, **91.3 %** top-5 (v1.5.0: 13.0 %) |
| CAD discovery, held-out requests | **84.2 %** top-1, **98.2 %** top-5 |
| Default workers | **1** |
| Package version | **2.5.0** |
| MCP advertised version | **1.0.0** (compatibility-gated) |

The three MCP tools remain:

- `yk.find` — discover operations lazily
- `yk.spec` — inspect a selected operation
- `yk.compute` — execute single calls, batches, pipelines, and supported user operations

The design rule remains:

> Capability may grow without expanding the model-visible tool surface.

## What changed in v1.5

v1.5 adds **57 CAD operations** for engineering drawing and mechanical design:

- **2D geometry** — intersections of lines, segments, circles and arcs; circles and arcs through three points; fillets, chamfers, offsets; DXF bulge arcs and LWPOLYLINE length and area; transforms and hole patterns.
- **Standards** — ISO 286 limits and fits, tolerance stack-up, inch fractions, degrees-minutes-seconds.
- **Mechanical design** — sheet-metal bends and flat length, ISO metric threads and clearance holes, bolt torque, section properties.
- **3D basics** — planes, 3D segment distance, rotation about any axis, triangle-mesh volume, centroid and inertia.

Standards tables are transcribed from the standards and checked in CI against a second, separate transcription. `yk.find` now finds CAD operations from ordinary phrasing ("where do these two lines cross"), measured on requests held out from tuning. `yk.spec` reports real argument names for 320 operations that previously showed `args...`, and `yk.find` no longer lists 113 duplicate operations.

v1.5.1 adds word matching over all operations and 983 descriptive summaries, so `yk.find` finds general operations from ordinary sentences, with every earlier result in its place.

See [v2.5.0 release notes](releases/v2.5.0/RELEASE_NOTES.md), [v2.4.1 release notes](releases/v2.4.1/RELEASE_NOTES.md), [v2.4.0 release notes](releases/v2.4.0/RELEASE_NOTES.md), [v2.3.0 release notes](releases/v2.3.0/RELEASE_NOTES.md), [v2.2.0 release notes](releases/v2.2.0/RELEASE_NOTES.md), [v2.1.1 release notes](releases/v2.1.1/RELEASE_NOTES.md), [v2.1.0 release notes](releases/v2.1.0/RELEASE_NOTES.md), [v2.0.0 release notes](releases/v2.0.0/RELEASE_NOTES.md), [v1.5.1 release notes](releases/v1.5.1/RELEASE_NOTES.md) and [v1.5.0 release notes](releases/v1.5.0/RELEASE_NOTES.md).

## Development

This is the source branch. Start with `REPO_MAP.md`, `CURRENT_STATE.md` and `CHANGELOG.md`; contributor rules are in `CLAUDE.md`.

## Verification

The v1.5 source line is release-gated by:

```text
static_audit_v15                          46/46 PASS
cargo test --locked --all-targets          PASS
cargo clippy --locked --all-targets        PASS
cargo build --locked --release             PASS
MCP showcase demo                          PASS
v1.3 / v1.4 runtime verifiers              PASS
v1.5 argument names                        320/320
v1.5 CAD verifiers (runtime, ISO, 3D)      PASS
CAD discovery gates                        PASS
v1.2 independent reference verifiers       PASS
Golden regression                          527/527
frozen v1.2 Full Capability Audit          1,410/1,410 --strict
benchmark invariants                       PASS
```

The Windows release pipeline builds from the exact recorded source commit, runs the MCP demo and stable-package smoke test, produces a Windows x64 ZIP, verifies its SHA-256 checksum, and publishes the GitHub Release.

## Open-source development

Yekaterina is open source under the Apache License 2.0. Development happens in this public repository:

```text
main       distribution, release notes, documentation
dev/v2     v2.x release source and theme development
dev/v1.5   v1.5.x release source
dev/v1.4   v1.4.0 release source
dev/*      next feature development
```

There is no separate private implementation line.

## Download

Official binaries are distributed through **GitHub Releases**:

```text
Yekaterina_v1.5.1_windows-x64.zip
Yekaterina_v1.5.1_windows-x64.zip.sha256.txt
```

Verify the checksum, extract the archive, and point a stdio-capable MCP client at `yekaterina.exe`.

See [Installation](https://github.com/stickleetoto/Yekaterina/blob/main/docs/INSTALLATION.md) and [MCP Setup](https://github.com/stickleetoto/Yekaterina/blob/main/docs/MCP_SETUP.md) on `main`.

## Compatibility

v1.5 keeps every v1.4 canonical operation ID and its behaviour, except that 18 operations now return `DOMAIN` for a negative value of a quantity that cannot be negative. The MCP `initialize` version remains compatibility-gated at `1.0.0`; product versions are not exposed as an MCP protocol-surface change.

## License

Yekaterina source and official binaries are licensed under the [Apache License 2.0](LICENSE).

The release notes for v1.0.0 through v1.4.0 refer to the Yekaterina Freeware License v1.0, under which those binaries were first distributed. They are kept unchanged as historical records.

Third-party components retain their respective licenses.

## Security

Yekaterina compute operations do not expose arbitrary shell execution, arbitrary network access, or arbitrary filesystem access as compute operations. Formula evaluation and workload execution use bounded internal guards.

For vulnerability reporting, see [SECURITY.md](https://github.com/stickleetoto/Yekaterina/blob/main/SECURITY.md) on `main`.
