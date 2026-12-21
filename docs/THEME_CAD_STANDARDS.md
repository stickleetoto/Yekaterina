# Theme v2.13: CAD standards and mechanical design

> Implementation: `src/cad_std_v2.rs` (cad), `src/elec_v2.rs` (`elec.ampacity`),
> tables generated into `src/cad_tables_v2.rs` by `scripts/gen_cad_tables_v2.py` from
> `full_audit/standards/` (sources and transcription agreement in its README).

## Sources

All tables come from legally public official copies (Public.Resource.Org, Indian
Standards). Each was transcribed twice, independently, from the page images; the two
transcriptions agree on every value (`full_audit/standards/README.md`).

| Standard | Used for |
|---|---|
| IS 919 (Part 1):1993 = ISO 286-1:1988 | IT grades, fundamental deviations, delta |
| IS 919 (Part 2):1993 = ISO 286-2:1988 | independent check of every printed limit (3,927 rows) |
| IS 14962 (Part 1):2001 = ISO 965-1:1998 | thread fundamental deviations and tolerance grades |
| IS 4218 (Part 2):2001 = ISO 261:1998 | diameter/pitch combinations |
| IS 2048:1983 (amendments 1, 2) | parallel keys and keyways (no ISO equivalence claimed) |
| IS 5692:1988 (aligned with ISO 492:1986) | normal-class bearing mean diameter deviations |
| IS 2535 (Parts 1, 2):2004 = ISO 53:1998, ISO 54:1996 | basic rack, module series |
| IS 3961 (Part V):1968 | copper PVC cable current ratings and rating factors |

## Conventions

- Sizes and diameters in mm; deviations and tolerances in micrometres (`_um`) unless a
  field says otherwise; key and keyway dimensions in mm as IS 2048 prints them.
- A size step runs from "over its lower limit up to and including its upper limit".
  The first ISO 286 step is 0-3 mm (3 included, 0 excluded); the first bearing bore
  step includes 0.6 mm.
- Nothing is interpolated or extrapolated: a size, pitch, grade, ambient temperature or
  circuit count the source does not print is DOMAIN. A wrong JSON type is TYPE; a wrong
  argument count is ARG.

## Operations

### ISO 286 (extended coverage of existing operations)

`cad.it_tolerance`, `cad.shaft_limits`, `cad.hole_limits` and `cad.fit` keep every
v1.5 answer for a class the tables define, byte for byte. What v1.5 rejected (DOMAIN or
TYPE) is now answered from the full ISO 286-1 tables:

- holes A..H, CD, EF, FG (EI from table 3), J6/J7/J8, JS, K/M/N (up to IT8 with the
  printed delta, above IT8 the other column), P..ZC (above IT7 as printed; up to IT7
  plus delta up to 500 mm, ES = -ei above 500 mm as ISO 286-2 prints it);
- shafts a..h, cd, ef, fg (es), js, j5/j6/j7/j8, k (IT4..IT7 column, else the other),
  m..zc (ei);
- `cad.it_tolerance` grades 0..18 as numbers, or as strings "IT01", "IT0", "IT1".."IT18"
  or "01", "0", "1".."18" (IT01 and IT0 only up to 500 mm, where annex A prints them);
- footnotes: A, B, a, b and N above IT8 not up to 1 mm; IT14..IT18 not up to 1 mm;
  M6 from 250 to 315 mm has ES = -9. A cell the table leaves blank is DOMAIN; the delta
  columns cover IT3..IT8 only.

Errors: a well-formed size and grade or class whose value the tables leave undefined is
DOMAIN (IT01 at 600 mm, K9 at 60 mm); a malformed one keeps the v1.5 error.

Changed in v2.13: v1.5 also answered classes the printed tables leave undefined, and
those are now DOMAIN: K above IT8 over 3 mm (table 3 blank; ISO 286-2 footnote: not
defined), N above IT8 up to 1 mm (footnote 5), K, M, N at IT1 and IT2 over 3 mm, and P,
R, S at IT1 and IT2 at every size (they need a delta, and none is printed for IT1 or IT2;
up to 3 mm table 3 prints K, M, N as plain values, so K1..N2 stay defined there). Every
other v1.5 answer is unchanged.

### `cad.thread_limits(designation, class)`

- designation: `"M12"` (coarse pitch from ISO 261) or `"M12x1.25"` (`x`, `X` or `×`).
  A diameter without a printed coarse pitch needs an explicit pitch.
- class: `"6g"` or a pitch-diameter class followed by a crest class, `"5g6g"`;
  external positions e, f, g, h; internal G, H; both halves must use the same position
  (`"6g6H"` is DOMAIN).
- An explicit pitch is accepted whenever ISO 965-1 prints a Td2/TD2 row for it in the
  diameter's step, also for combinations ISO 261 does not list (M12x2): the tolerance
  system covers them; `cad.thread_pitches` says which combinations are standard.
- Basic profile (ISO 68-1, ISO 724): H = sqrt(3)/2 P, d2 = d - 3/4 H, d1 = d - 5/4 H.
- External: `es_um`, `major_diameter` [max, min] = d + es, d + es - Td;
  `pitch_diameter` [max, min] = d2 + es, d2 + es - Td2; `td_um`, `td2_um`.
  Td grades 4, 6, 8 (table 4), Td2 grades 3..9 (table 6).
- Internal: `ei_um`, `minor_diameter` [max, min] = D1 + EI + TD1, D1 + EI;
  `pitch_diameter` [max, min] = D2 + EI + TD2, D2 + EI; `major_diameter_min` = D + EI.
  TD1 and TD2 grades 4..8 (tables 3, 5).
- Td2 and TD2 come from the row of the major-diameter step containing d (over lower, up
  to and including upper) with the same pitch; no such row, or a blank grade, is DOMAIN.
- Also returns `pitch` and `basic` {major, pitch_diameter, minor}.

### `cad.thread_pitches(diameter)`

Printed ISO 261 nominal diameters only: `choice` (1, 2, 3), `coarse` (null where only
fine pitches are printed), `fine`, `avoid` (pitches printed in parentheses).

### `cad.parallel_key(shaft_diameter)`, `cad.keyway_limits(shaft_diameter, fit)`

IS 2048 row whose shaft step contains the diameter (over lower up to and including
upper, 6 to 500 mm). `parallel_key`: `b`, `h`, `b_tolerance`, `h_tolerance`,
`chamfer`, `length_range`, `shaft_depth_t1`, `t1_tolerance`, `hub_depth_t2`,
`t2_tolerance`, `keyway_radius` (tolerances [upper, lower] in mm).
`keyway_limits`: fit `running`/`free` (shaft H9, hub D10), `light_drive`/`normal`
(N9, JS9), `force`/`close` (P9, P9); returns `b`, `shaft_keyway_width` and
`hub_keyway_width` [max, min] in mm (b plus the printed deviations, rounded to 0.1 µm),
and `classes`.

### `cad.bearing_tolerance(diameter, ring)`, `cad.bearing_fit(diameter, class)`

Normal tolerance class; the first step of each table includes its lower limit (0.6 mm
bore, 2.5 mm outside diameter). ring `inner` (or `bore`) or `outer` (or `outside`):
`deviation_um` [high, low] of the mean diameter. `bearing_fit`: a lower-case ISO 286
class is a shaft in the inner ring bore, an upper-case class a housing bore around the
outer ring; returns `ring_um`, `shaft_um` or `housing_um`, `max_clearance_um`,
`min_clearance_um` (negative is interference) and `fit`, as `cad.fit` does.

### `cad.gear_geometry(module, teeth, [pressure_angle = 20], [profile_shift = 0])`

ISO 21771 external spur gear on the ISO 53 profile A rack (addendum 1.0 m, dedendum
1.25 m). teeth: whole number 1..100,000; pressure angle (0, 45] degrees; shift [-5, 5].
Returns pitch, base, tip and root diameters, addendum (m (1 + x)), dedendum
(m (1.25 - x)), whole depth, circular and base pitch, tooth thickness
(m (pi/2 + 2 x tan a)) and `undercut` (z < 2 (1 - x) / sin^2 a). An addendum <= 0
(x <= -1, tip inside the pitch circle), a dedendum <= 0 (x >= 1.25, root outside it) or a
root diameter <= 0 is DOMAIN.

### `cad.gear_center_distance(module, z1, z2, [pressure_angle], [x1], [x2])`

inv a_w = inv a + 2 (x1 + x2) tan a / (z1 + z2); a = a0 cos a / cos a_w with
a0 = m (z1 + z2) / 2. Returns both distances, `working_pressure_angle` (degrees) and
`center_distance_modification` ((a - a0) / m). inv a_w <= 0 is DOMAIN.

### `cad.gear_module(module)`

`standard`, `series` ("I", "II" or null), `avoid` (6.5, printed in parentheses),
`nearest` and `nearest_series_I` (ties go to the larger module; 6.5 counts as a
candidate for `nearest`). ISO 54 covers 1 to 50 mm; values outside give the nearest end
with `standard` false.

### `elec.ampacity(conductor_area, arrangement, [ambient_c = 40], [protection], [circuits = 1])`

conductor_area: the nominal cross-sectional area in mm2. IS 3961 (Part V):1968, copper
PVC cables, 70 C conductor, single circuits at 40 C in
the tables. arrangement: single-core `conduit_2`, `conduit_3`, `clipped_2`,
`clipped_3`, `flat`, `trefoil`; `twin_conduit`, `twin_clipped`, `twin_defined`;
`multi_conduit`, `multi_clipped`, `multi_defined`; `flexible_cord` (table 5).
1-50 mm2 tables assume coarse protection, 70-400 mm2 close; asking for the other class
applies the table 8 a) factor (close 1.23 on the coarse tables, coarse 0.81 on the
close tables). Ambient 25..65 C in steps of 5 (table 8 b), by protection class);
circuits 2, 3, 4, 5, 6, 8, 10, 12, 14, 16, 18, 20 (table 8 c); 16 or more do not apply
to single-core three-phase arrangements (`conduit_3`, `clipped_3`, `trefoil`; `flat`
covers both and is allowed). `protection` may be null to keep the table's own class when
`circuits` is given. Flexible cords take no protection or grouping
argument. Returns `rating_a` (the product), `base_a`, `table`, `protection`, `factors`
and `standard`. The source notes that the ratings derive from the 1966 IEE Wiring
Regulations; it is reproduced as published, not as a current code.

## Not in v2.13

- O-ring housing dimensions: no legally public copy of ISO 3601-2 or an adoption was
  found; the only candidate (IS 9975-3, withdrawn) is a retyped copy with misprints.
- Material property table and PCB via/trace current tables: no official public source
  that covers them was found (MIL-HDBK-5J only as a third-party copy; IPC-2221 is not
  public). Carried over (ROADMAP v2.16 or later).
