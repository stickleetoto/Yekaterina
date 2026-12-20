# v1.5 CAD mechanical design aids: sheet metal, ISO metric threads, sections

> 2026-12-11, CAD month week 3. Implementation: `src/cad_mech_v15.rs`.
> Verification: `scripts/verify_v15_cad_mech.py` against
> `full_audit/iso_thread_reference.json`.

## Operations

| Operation | Returns |
|---|---|
| `cad.bend_allowance(thickness, inside_radius, bend_angle_rad, k_factor)` | neutral-axis arc length `theta (r + k t)` |
| `cad.bend_deduction(thickness, inside_radius, bend_angle_rad, k_factor)` | `2 (r + t) tan(theta / 2) - BA`; `DOMAIN` at 180 degrees |
| `cad.sheet_flat_length(outside_flanges, bend_angles_rad, thickness, inside_radius, k_factor)` | sum of flanges minus one bend deduction per bend |
| `cad.k_factor(thickness, inside_radius, bend_angle_rad, bend_allowance)` | `(BA / theta - r) / t`, from a measured test bend |
| `cad.metric_thread("M10x1.25")` | object: `designation`, `nominal_mm`, `pitch_mm`, `coarse`, `basic_height_mm`, `pitch_diameter_mm`, `minor_diameter_mm`, `root_diameter_mm`, `tap_drill_mm`, `tensile_stress_area_mm2` |
| `cad.clearance_hole(thread_diameter, "medium")` | ISO 273 hole diameter in mm |
| `cad.bolt_torque(preload_n, nominal_mm, nut_factor)` | `K F d` in N m |
| `geo.polygon_section(outer, holes)` | object: `area`, `centroid`, `ix`, `iy`, `ixy`, `ip`, `i1`, `i2`, `principal_angle_rad`, `sx`, `sy`, `rx`, `ry` |
| `geo.rect_section(width, height)` | object: `area`, `ix`, `iy`, `ip`, `sx`, `sy`, `rx`, `ry` |
| `geo.circle_section(outer_diameter, inner_diameter)` | same fields; `inner_diameter` 0 for a solid bar |
| `geo.i_section(width, depth, flange_thickness, web_thickness)` | same fields for a doubly symmetric I section |

## Conventions

- **Bend angle** is the angle the sheet is bent through, in radians like every
  other angle in Yekaterina: 0 is flat, pi/2 a right-angle bend, pi a hem.
  `bend_allowance` accepts up to pi; `bend_deduction` and `sheet_flat_length`
  need less than pi because the outside setback is infinite at a hem.
- **K-factor** must lie in [0, 1] (the neutral axis inside the material);
  typical values are 0.3 to 0.5.
- **Flange lengths** for `sheet_flat_length` are outside dimensions, measured
  to the intersections of the outside mould lines, as drawings usually give
  them. There must be exactly one more flange than bends, and every bend uses
  the same thickness, radius and K-factor.
- **Sections:** axes are x horizontal, y vertical; `ix` is the second moment
  about the horizontal centroidal axis. `ip = ix + iy` is the polar moment,
  which equals the torsion constant only for round sections. `sx` and `sy`
  are elastic section moduli to the farthest fibre. `i1 >= i2` are the
  principal moments and `principal_angle_rad` is the direction of the `i1`
  axis from x.
- **Polygons** may be wound either way; holes are subtracted whatever their
  winding. Holes are not checked to lie inside the outline, and outlines are
  not checked for self-intersection. A closing point equal to the first is
  ignored. Zero area gives `DOMAIN`.

## ISO metric threads

**Designations:** `M10`, `M10x1.25`, `m 10 X 1,25` and `M10×1.25` are
accepted. Without a pitch the coarse pitch is used, so `M15` (no coarse pitch)
is `DOMAIN`. With a pitch, the combination must be in ISO 261:1998 table 2,
which includes the bracketed M30x3 and M33x3 and the special cases M14x1.25
(spark plugs) and M35x1.5 (bearing lock nuts). The output designation drops a
coarse pitch: `M10x1.5` becomes `M10`.

**Dimensions** are the basic profile of ISO 68-1 / ISO 724:

| Quantity | Formula |
|---|---|
| fundamental triangle height H | `sqrt(3) / 2 P` |
| pitch diameter d2 = D2 | `d - 3 sqrt(3) / 8 P` (= d - 0.6495 P) |
| minor diameter d1 = D1 | `d - 5 sqrt(3) / 8 P` (= d - 1.0825 P) |
| root diameter d3 | `d1 - H / 6` (= d - 1.2269 P) |
| tensile stress area As | `pi / 4 ((d2 + d3) / 2)^2` (ISO 898-1 8.2) |
| tap drill | `d - P` (workshop rule, not an ISO value) |

Values are basic sizes without tolerance classes (6g/6H) and are not rounded;
ISO 724 prints them to three decimals and ISO 898-1 to three significant
figures.

**Clearance holes** are ISO 273:1979 for thread diameters 1 to 150 mm. Series
`fine`, `medium` and `coarse` (also `close`, `normal`, `loose`). ISO 273
suggests H12, H13 and H14 respectively if a tolerance is needed.

**Bolt torque** is the short form `T = K F d` with nut factor K (about 0.2
for dry steel, 0.15 to 0.18 lubricated). It is an estimate; friction scatter
makes preload from torque uncertain by about +/-25 %.

## Sources and verification

The tables were transcribed from scans of the identical Indian adoptions,
published by Public.Resource.Org:

| ISO | Adoption | Used for |
|---|---|---|
| ISO 261:1998 table 2 | IS 4218 (Part 2):2001 | diameter/pitch combinations, coarse pitches |
| ISO 724:1993 | IS 4218 (Part 3):1999 | pitch and minor diameter reference rows M11..M40 |
| ISO 898-1:1999 tables 6 and 8 | IS 1367 (Part 3):2002 | stress area reference, M3..M39 coarse and 16 fine |
| ISO 273:1979 | IS 1821:1987 | clearance holes |

`full_audit/iso_thread_reference.json` was typed separately from the Rust
tables. `scripts/verify_v15_cad_mech.py` checks that:

1. the Rust ISO 261 (106 diameters) and ISO 273 (51 diameters) tables equal it;
2. the ISO 261 pairs for M11..M40 equal the pairs ISO 724 prints, a second
   standard listing the same combinations;
3. all 352 ISO 261 combinations are accepted and 2,298 other diameter/pitch
   pairs refused;
4. the 69 ISO 724 rows match to three decimals and the 36 ISO 898-1 stress
   areas to three significant figures;
5. all 153 clearance holes match;
6. sheet metal matches plain arithmetic, and sections match closed forms
   (a rectangle and an I section drawn as polygons, a tube as a 720-sided
   polygon with a hole, principal moments of a rotated rectangle).

ISO 261, 724 and 273 have later editions (ISO 724:2023, ISO 898-1:2013); the
diameter/pitch plan, basic profile and stress-area formula did not change.
