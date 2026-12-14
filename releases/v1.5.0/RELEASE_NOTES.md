# Yekaterina v1.5.0 — Release Notes

Yekaterina v1.5.0 is the CAD release, and the first release under the Apache License 2.0, developed in the open on `dev/v1.5`.

It adds 57 CAD operations for engineering drawing and mechanical design work, makes them findable from ordinary requests, and keeps the model-facing surface at exactly three MCP tools.

## Highlights

- **1,486** operations (1,429 + 57 CAD).
- Exactly **3 MCP tools**: `yk.compute`, `yk.find`, `yk.spec`; schema footprint unchanged at **412 tokens / 1,725 bytes**.
- Standards tables (ISO 286, 261, 273, 724, 898-1) transcribed from the standards and checked in CI against a second, separate transcription.
- `yk.find` finds CAD operations from natural phrasing: **84.2 %** top-1 and **98.2 %** top-5 on 57 held-out requests.
- `yk.spec` reports real argument names for 320 operations that previously showed only `args...`.

## CAD operations

Points are `[x, y]` or `[x, y, z]`; angles are radians, counter-clockwise.

**2D geometry (29)**: line, segment, circle and arc intersections; circle and arc through three points; tangent points; fillet and chamfer; closest points and distances; DXF bulge arcs and LWPOLYLINE length and area; polygon and polyline offsets; rotate, scale, mirror and translate; bolt circles, grids and convex hulls.

**Standards and drafting (9)**:

```text
cad.it_tolerance(25, 7)               -> 21          (ISO 286 IT7, micrometres)
cad.fit(25, "H7", "g6")               -> limits, max/min clearance, "clearance"
cad.tolerance_stack(...)              -> worst-case and RSS limits
unit.mm_to_inch_fraction(30.1625, 16) -> 1-3/16"
unit.deg_to_dms(12.5042)              -> 12°30'15.12"
```

**Mechanical design aids (11)**: sheet-metal bend allowance, bend deduction, flat length and K-factor; ISO metric threads (`cad.metric_thread("M10x1.25")`: pitch, pitch/minor/root diameters, tap drill, tensile stress area; refuses pitches ISO 261 does not list); ISO 273 clearance holes; bolt torque; section properties of polygons with holes and of rectangle, round/tube and I sections.

**3D basics (8)**: planes through three points, point-plane distance and projection, line-plane and plane-plane intersections, 3D segment distance, rotation about any axis, and triangle-mesh properties (area, watertight check, volume, centroid, inertia tensor).

Details and conventions: `docs/V15_CAD_STANDARDS.md`, `docs/V15_CAD_MECHANICAL.md`, `docs/V15_CAD_3D.md` in the source repository.

## Discovery

`yk.find` now ranks CAD operations by weighted word overlap after the curated phrases and after the general search, so "where do these two lines cross" or "moment of inertia of a hollow pipe" find the right operation. General results keep their place and order.

| Query set | top-1 | top-5 |
|---|---|---|
| 114 tuning requests (before) | 51.8 % | 52.6 % |
| 114 tuning requests (after) | 100 % | 100 % |
| 57 held-out requests, written before tuning | **84.2 %** | **98.2 %** |

`yk.find` also no longer lists 113 duplicate operations; it shows their canonical operation instead. The duplicates still execute and answer `yk.spec`.

## Behaviour changes

- 18 operations now return `DOMAIN` for a negative value of a quantity that cannot be negative (for example `fluid.flow_rate` with a negative area), matching the operation of the same concept that already did. Previously they returned a number.
- No opcode was removed or renamed. Existing results are unchanged apart from the 18 guarded inputs above.
- Zero limits and angles print as `0`, not `-0.0` (`cad.hole_limits` for H holes, `cad.fit`, symmetric `geo.polygon_section`).

## Performance

Per-call speed matches v1.4.0: a paired A/B benchmark against v1.4.0 on the same machine shows no difference outside +/-2 %. (An intermediate v1.5 build was 16 % slower on large batches because every engine layer looked the operation up again; names are now answered from a table built once.)

## Verification

```text
static_audit_v15                              46/46 PASS
cargo test --locked --all-targets              PASS
cargo clippy --locked --all-targets            PASS
Golden regression                              527/527
frozen v1.2 Full Capability Audit              1,410/1,410 --strict
v1.5 argument names                            320/320
ISO 286-2 reference rows                       1,680 checks
ISO 261/273/724/898-1 checks                   2,650 designations, 69 + 36 + 153 rows
3D checks                                      planes, segments, rotations, meshes
CAD discovery gates                            tuning 100 %, held-out 84.2 % / 98.2 %
benchmark invariants                           PASS
```

The Windows release pipeline builds from the exact recorded source commit, runs the MCP demo and the stable-package smoke test, produces a Windows x64 ZIP, verifies its SHA-256 checksum, and publishes the GitHub Release.

## Compatibility

- The MCP `initialize` version stays at `1.0.0`: the protocol surface did not change.
- All v1.4 canonical operation IDs remain and behave as before, apart from the 18 guarded negative inputs.

## License

Apache License 2.0. Third-party components keep their own licenses; see `THIRD_PARTY_COMPONENTS.md` in the archive.
