# Yekaterina

**Pure computation. Minimal tokens. Verified evolution.**

Yekaterina is a deterministic compute engine for LLM agents over MCP. It keeps the model-facing interface small while exposing a large verified operation registry behind exactly three tools.

## Stable release

**Yekaterina v3.0.0** has one table of operations and one engine in place of the layers of v1 and v2: the same 1,691 operations with the same answers, faster in batches and search. `yk.find` understands plain English, `yekaterina install` sets up Claude Desktop, Claude Code and Codex.

| Metric | v3.0.0 |
|---|---:|
| Operations | **1,691** (1,429 + 57 CAD + 205 v2) |
| MCP tools | **3** |
| MCP schema footprint | **412 tokens / 1,725 bytes** |
| Value-checked operations | **1,578 / 1,578** (gated per family; see `scripts/value_coverage.py`) |
| Golden regression corpus | **527/527** |
| Frozen v1.2 Full Capability Audit | **1,410/1,410** |
| Discovery from a sentence, general held-out set (69 requests, v1.5 operations) | **73.9 %** top-1, **91.3 %** top-5 (v1.5.0: 13.0 %) |
| Discovery, the 20 theme held-out sets since v2.1 (670 requests) | **81.6 %** top-1, **96.4 %** top-5 |
| CAD discovery, held-out requests | **84.2 %** top-1, **100 %** top-5 |
| Default workers | **1** |
| Package version | **3.0.0** |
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

See [v3.0.0 release notes](releases/v3.0.0/RELEASE_NOTES.md), [v2.23.0 release notes](releases/v2.23.0/RELEASE_NOTES.md), [v2.22.0 release notes](releases/v2.22.0/RELEASE_NOTES.md), [v2.21.1 release notes](releases/v2.21.1/RELEASE_NOTES.md), [v2.21.0 release notes](releases/v2.21.0/RELEASE_NOTES.md), [v2.20.0 release notes](releases/v2.20.0/RELEASE_NOTES.md), [v2.19.0 release notes](releases/v2.19.0/RELEASE_NOTES.md), [v2.18.0 release notes](releases/v2.18.0/RELEASE_NOTES.md), [v2.17.0 release notes](releases/v2.17.0/RELEASE_NOTES.md), [v2.16.0 release notes](releases/v2.16.0/RELEASE_NOTES.md), [v2.15.0 release notes](releases/v2.15.0/RELEASE_NOTES.md), [v2.14.0 release notes](releases/v2.14.0/RELEASE_NOTES.md), [v2.13.0 release notes](releases/v2.13.0/RELEASE_NOTES.md), [v2.12.0 release notes](releases/v2.12.0/RELEASE_NOTES.md), [v2.11.0 release notes](releases/v2.11.0/RELEASE_NOTES.md), [v2.10.0 release notes](releases/v2.10.0/RELEASE_NOTES.md), [v2.9.0 release notes](releases/v2.9.0/RELEASE_NOTES.md), [v2.8.0 release notes](releases/v2.8.0/RELEASE_NOTES.md), [v2.7.0 release notes](releases/v2.7.0/RELEASE_NOTES.md), [v2.6.0 release notes](releases/v2.6.0/RELEASE_NOTES.md), [v2.5.0 release notes](releases/v2.5.0/RELEASE_NOTES.md), [v2.4.1 release notes](releases/v2.4.1/RELEASE_NOTES.md), [v2.4.0 release notes](releases/v2.4.0/RELEASE_NOTES.md), [v2.3.0 release notes](releases/v2.3.0/RELEASE_NOTES.md), [v2.2.0 release notes](releases/v2.2.0/RELEASE_NOTES.md), [v2.1.1 release notes](releases/v2.1.1/RELEASE_NOTES.md), [v2.1.0 release notes](releases/v2.1.0/RELEASE_NOTES.md), [v2.0.0 release notes](releases/v2.0.0/RELEASE_NOTES.md), [v1.5.1 release notes](releases/v1.5.1/RELEASE_NOTES.md) and [v1.5.0 release notes](releases/v1.5.0/RELEASE_NOTES.md).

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

Programs for Windows x64, Linux x64 and macOS arm64 are on
[GitHub Releases](https://github.com/stickleetoto/Yekaterina/releases/latest), each with a
SHA-256 file. Verify the checksum, extract the archive where the program should stay, then:

```text
yekaterina install     add it to Claude Desktop, Claude Code and Codex, where found
yekaterina doctor      check the program and the entries
```

`install --dry-run` shows the change first; `install --print` shows the entry for any other
MCP host. Details: [docs/THEME_INSTALL.md](docs/THEME_INSTALL.md).

## Compatibility

v1.5 keeps every v1.4 canonical operation ID and its behaviour, except that 18 operations now return `DOMAIN` for a negative value of a quantity that cannot be negative. The MCP `initialize` version remains compatibility-gated at `1.0.0`; product versions are not exposed as an MCP protocol-surface change.

## License

Yekaterina source and official binaries are licensed under the [Apache License 2.0](LICENSE).

The release notes for v1.0.0 through v1.4.0 refer to the Yekaterina Freeware License v1.0, under which those binaries were first distributed. They are kept unchanged as historical records.

Third-party components retain their respective licenses.

## Security

Yekaterina compute operations do not expose arbitrary shell execution, arbitrary network access, or arbitrary filesystem access as compute operations. Formula evaluation and workload execution use bounded internal guards.

For vulnerability reporting, see [SECURITY.md](https://github.com/stickleetoto/Yekaterina/blob/main/SECURITY.md) on `main`.
