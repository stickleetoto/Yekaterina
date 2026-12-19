# Themes v2.6 - v2.8: physics and engineering

> 2026-12-20. Verification-first themes for the families with the least value
> coverage. Fixes live in `src/fixes_physics_v2.rs` (frozen operations) and in
> the theme modules (new operations). The rule of every fix in
> `fixes_physics_v2`: the frozen formula runs first; only when it returns
> NONFINITE, or 0 for non-zero inputs, is the same quantity evaluated in an
> order that keeps intermediates in range, so every result the frozen code got
> right is unchanged. Sign and domain fixes make a family consistent with the
> sibling operations that already refused the same input.

## v2.6 Mechanics and materials

Reference files: `verify/themes/mechanics.py` (mech, phys, eng; 281 values,
428 errors), `verify/themes/mechanics_v26.py` (the new operations, written
from the definitions without reading their code; 468 values, 149 errors),
`mechanics_fixes.py`, `mechanics_v26_fixes.py`.

### Conventions

- SI and unit-free numerically; radians; rpm only where the name says so.
- Signs are kept (velocity, work, torque, stress with tension positive).
  `mech.spring_force` is the restoring force -k x; `eng.spring_constant` is
  F / x with F applied. `mech.efficiency` is a percent; `output_torque` takes a
  fraction. g0 = 9.80665 is the default of `phys.projectile_*`.
- Beams: prismatic, linear elastic; deflection, moment and shear carry the
  sign of the load, positive in the load direction; x from the left support or
  the fixed end. Plane stress: tension positive, theta counterclockwise.
  Buckling K: 1 pinned-pinned, 0.5 fixed-fixed, 0.699 fixed-pinned, 2
  fixed-free. Springs: C = D/d with D the mean diameter; stress with the Wahl
  factor. Fatigue: amplitudes sigma_a, sigma_m >= 0; Goodman and Gerber with
  Sut, Soderberg with Sy.

### Defects found and fixed (17 frozen + 88 new)

- Overflow and underflow of intermediates with an ordinary answer: spring and
  pendulum periods (sqrt(m/k) with m/k = 1e-600), centripetal acceleration and
  force, `eng.power_vr` (v*v/r), rpm conversions, rolling rpm, `kinematic_v2`,
  `current_divider_two`, parallel resistance and series capacitance
  ([5e-324] was 0).
- Network sums over more than 100,000 values were EMPTY; they are LIMIT.
- New beam operations formed load/(E I) as an intermediate (NONFINITE or 0 at
  extreme but valid magnitudes); the spring-stress Wahl factor lost 2.4e-10
  near C = 1. Fixed before release.

### Added operations (10)

`mech.beam_max`, `mech.beam_deflection_at` (simply supported and cantilever,
point and uniform load), `mech.mohr_circle`, `mech.stress_transform`,
`mech.euler_buckling`, `mech.johnson_buckling`, `mech.helical_spring_rate`,
`mech.wahl_factor`, `mech.spring_shear_stress`, `mech.fatigue_safety_factor`
(Goodman, Soderberg, Gerber in a cancellation-free form).

*Not yet:* a material property table (needs sourced values transcribed twice).

### Discovery

22 held-out requests (`full_audit/discovery_v26_mechanics_holdout.json`),
written before measuring: top-1 72.7 %, top-5 77.3 %; gated. Misses are the
duplicated mech/eng stress and spring-energy requests.

## v2.7 Electrical

Reference files: `verify/themes/electrical.py` (elec, eng electrical, xfmr;
284 values, 253 errors), `verify/themes/electrical_v27.py` (the new
operations, written from the definitions and standards without reading their
code), `electrical_fixes.py`.

### Conventions

- SI; complex numbers [re, im]; Z = R + jX with X = wL - 1/(wC); a positive
  phase is inductive. AC power: P = V I cos(phase), Q = V I sin(phase),
  S = V I; three-phase with line quantities, S = sqrt(3) V I, lagging pf.
- The Coulomb constant is the frozen 8.9875517923e9 (CODATA 2018; no longer
  exact since 2019), kept as a convention.
- Transients are steps at t = 0 ("charge"/"discharge", "rise"/"decay").
- AWG by ASTM B258 (0000 = -3); E-series by IEC 60063 (E192 has 920 where
  the rounding formula gives 919); PCB traces by IPC-2221 with 1 oz = 1.378 mil.

### Defects found and fixed (15)

- Range: `parallel_two` (1e200 || 1e200 was NONFINITE, 1e-200 || 1e-200
  was 0), the dividers, `transformer_voltage`, `resonant_frequency`,
  `wire_area`, Coulomb force and field at r = 1e-170 (r^2 underflowed to a
  DOMAIN error).
- Signs: a negative resistance in `parallel_two` and `current_divider_r1`
  and a negative distance in `coulomb_force` / `electric_field_point` were
  accepted (a positive sum or r^2 hid the sign); they are DOMAIN.
- Cancellation: `xfmr.rogowski_factor` for pi h / w < 1 (h/w = 1e-17 was
  NONFINITE) now by its series; `xfmr.dowell_foil_ac_factor` below x = 2 by the
  all-positive series of its four hyperbolic-trigonometric terms (x = 0.001
  was NONFINITE).

### Added operations (11)

`elec.series_rlc_impedance`, `elec.parallel_impedance`, `elec.ac_power`,
`elec.three_phase_power`, `elec.rc_transient`, `elec.rl_transient`,
`elec.rlc_damping`, `elec.awg_diameter`, `elec.mm2_to_awg`,
`elec.e_series_nearest`, `elec.pcb_trace_width`.

*Not yet:* ampacity tables (need sourced tables transcribed twice) and via
current.

### Discovery

22 held-out requests (`full_audit/discovery_v27_electrical_holdout.json`),
written before measuring: top-1 81.8 %, top-5 86.4 %; gated.
