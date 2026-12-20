# v1.5 CAD standards: ISO 286 limits and fits

> 2026-12-11, CAD month week 2. Implementation: `src/cad_std_v15.rs`.
> Verification: `scripts/verify_v15_cad_std.py` against
> `full_audit/iso286_2_reference.json`.

## Operations

| Operation | Returns |
|---|---|
| `cad.it_tolerance(nominal_mm, it_grade)` | ITn in micrometres, IT1..IT18, sizes up to 3,150 mm (IT14..IT18 not up to 1 mm) |
| `cad.shaft_limits(nominal_mm, "g6")` | `[es, ei]` in micrometres |
| `cad.hole_limits(nominal_mm, "H7")` | `[ES, EI]` in micrometres |
| `cad.fit(nominal_mm, "H7", "g6")` | both limit pairs, `max_clearance_um`, `min_clearance_um` (negative is interference) and `fit`: clearance, transition or interference |

Supported letters:

- **Shafts:** a, b, c (1 to 500 mm), d, e, f, g, h (to 3,150 mm), js, and k, m, n, p, r, s (to 3,150 mm).
- **Holes:** D, E, F, G, H and JS (to 3,150 mm), and K, M, N, P, R, S (to 500 mm).

Grades follow the IT table. A size step runs from "above" its lower limit up to and including its upper limit, so 30 mm uses the 18–30 step.

## Sources

ISO 286-1:1988 and ISO 286-2:1988, through their identical Indian adoption IS 919 (Part 1) and (Part 2):1993, published by Public.Resource.Org:

- [IS 919 Part 1](https://law.resource.org/pub/in/bis/S01/is.919.1.1993.pdf): table 1 (IT values) and table 2 (fundamental deviations of shafts) are transcribed into `src/cad_std_v15.rs`.
- [IS 919 Part 2](https://law.resource.org/pub/in/bis/S01/is.919.2.1993.pdf): the limit-deviation tables for 59 common classes up to 500 mm were transcribed separately into `full_audit/iso286_2_reference.json`. Three readers worked from the page images, independently of the implementation.

## Rules applied

- **Shafts:**
  - a to h take `es` from table 2, and `ei = es - IT`.
  - k, m, n, p, r, s take `ei` from table 2 (k only for IT4 to IT7, otherwise 0), and `es = ei + IT`.
  - js is `±IT/2`.
- **Holes** (ISO 286-1 clause 9):
  - A to H: `EI = -es` of the same shaft letter.
  - K, M, N up to IT8 and P, R, S up to IT7: `ES = -ei + Δ`, where `Δ = ITn - IT(n-1)` (Δ = 0 up to 3 mm).
  - Above those grades: `ES = -ei`.
  - N above IT8 for sizes over 3 mm: `ES = 0`.
  - Special case: M6 for 250–315 mm has `ES = -9`.
- **js/JS:** exact halves, as the ISO 286-2 tables print them (js7 for 18–30 mm is ±10.5). ISO 286-1 table 2 note 2 permits rounding an odd IT7..IT11 down to even, but that is optional and the tables do not apply it.

## Verification

- **Transcription:** all 840 rows of the transcription, checked at the middle and the upper end of each size step (1,680 checks), agree with the engine except the two differences below.
- **Formulas:**
  - IT5..IT11 agree with the tolerance-factor formulas within rounding: `i = 0.45·D^(1/3) + 0.001·D` up to 500 mm, and `I = 0.004·D + 2.1` above.
  - The shaft deviations d, e, f, g and n agree with their formulas within rounding.
  - The first step (up to 3 mm) does not follow the formulas in the printed standard and is covered by the transcription only.
- **Decade rule:** the IT table follows it, each grade ten times the one five below, from IT7 to IT18. IT6 to IT11 also follows it except at 3–6 mm, where the standard prints IT6 = 8 and IT11 = 75.

### Known differences from the scanned tables

| Class, size | Scan | Engine | Reason |
|---|---|---|---|
| E8, 80–120 mm | +125 / +72 | +126 / +72 | E7, E9 and E10 in the same row, and D8 in the same table, equal EI + IT exactly. 72 + IT8 54 = 126, so 125 is treated as a print error in this copy. |
| G7, 315–400 mm | blank / +18 | +75 / +18 | The upper value is blank in the scan. |

## Other week-2 operations

- `cad.tolerance_stack(dims)` takes `[nominal, upper, lower]` or `[nominal, upper, lower, ±1]` per dimension. It returns the nominal result, the worst-case `[max, min]` and the root-sum-square `[max, min]` around the mean.
- `unit.mm_to_inch_fraction(mm, max_denominator)` gives the nearest fraction with a power-of-two denominator, the inch value and the error in millimetres. An exact half rounds away from zero. `unit.inch_fraction_to_mm` reads `1-3/16"`, `1 3/16 in`, `3/4` or `2`.
- `unit.deg_to_dms` and `unit.dms_to_deg` convert between decimal degrees and degrees, minutes and seconds. The sign is reported separately, so −0°30′ can be written.
