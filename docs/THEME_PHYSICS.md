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
