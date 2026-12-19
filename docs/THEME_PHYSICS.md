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

## v2.8 Thermodynamics, fluids and chemistry

Reference files: `verify/themes/thermofluids.py` (thermo, fluid, chem; 386
values, 691 errors), `verify/themes/thermofluids_v28.py` (the new operations,
written without reading their code, with an independent transcription of the
atomic weights), `thermofluids_fixes.py`, `thermofluids_v28_fixes.py`.

### Conventions

- Temperatures in physical laws are kelvin; absolute zero is accepted where T
  multiplies and refused where it divides. Pressure in Pa, volume in m^3;
  molar mass in kg/mol in `fluid` and g/mol in `chem`. pKw = 14 at 25 C.
- Stefan-Boltzmann and Wien constants are the exact SI 2019 values (the
  frozen 10-digit truncations were replaced in v2.8).
- Pipe friction is the Darcy factor: laminar 64/Re below Re = 2300,
  Colebrook-White from 2300 ("transitional" below 4000). Heat exchangers by
  effectiveness-NTU, counterflow or parallel flow.
- Formulas: element symbols, counts, () and [], one hydrate separator "*" or
  "·" (CuSO4*5H2O); "." is not a separator, and a leading multiplier is only
  allowed on the hydrate part. CIAAW abridged standard atomic weights (2021
  values; conventional values for interval elements); elements without a
  standard weight are DOMAIN. `chem.balance_check` compares exact sums of the
  given coefficients: use integer or dyadic coefficients.

### Defects found and fixed (13 frozen + 8 new)

- Truncated sigma and Wien b; T^4 - Ts^4 as inf - inf; L^2 underflow in the
  Fourier number; Celsius <-> Rankine overflow.
- Negative magnitudes accepted where siblings refuse them (orifice head,
  Stokes radius, flow area, wall thickness, mass, dilution c1 / v1).
- New `thermo.hx_ntu` (counterflow) rounded its log argument next to 1.

### Added operations (10)

`fluid.darcy_friction`, `fluid.swamee_jain`, `fluid.pipe_pressure_drop`,
`thermo.lmtd`, `thermo.hx_effectiveness`, `thermo.hx_ntu`, `chem.molar_mass`,
`chem.ph_weak_acid`, `chem.ph_weak_base`, `chem.balance_check`.

*Not yet:* unit-explicit ideal gas and phase-change helpers.

### Discovery

22 held-out requests (`full_audit/discovery_v28_thermofluids_holdout.json`),
written before measuring: top-1 68.2 %, top-5 72.7 %; gated. The new
pipe-flow summaries now draw "Reynolds number of flow in a pipe" away from
`fluid.reynolds`; recorded, not tuned against the held-out set.

## v2.9 Waves, optics, astronomy and geodesy

Reference files: `verify/themes/waves_optics.py` (wave, optics; 407 values,
495 errors), `verify/themes/astro_geodesy.py` (astro, geod; 452 values, 582
errors), `verify/themes/geodesy_v29.py` (the new operations, written without
reading their code), `waves_geodesy_fixes.py`.

### Conventions

- Lenses and mirrors: Gaussian real-is-positive, 1/f = 1/do + 1/di,
  m = -di/do. Sound Doppler classical with "toward" positive for observer and
  source; light Doppler with the radial velocity positive when receding
  (`optics.doppler_light_approx`, `optics.doppler_relativistic`).
- Airy and Rayleigh use the declared textbook coefficient 1.22 (the exact
  first Airy zero is 1.21967; kept as a convention, 2.7e-4 relative).
- Speed of sound in air is the linearization 331.3 + 0.606 T_C.
- Geodesy: degrees; spherical operations on R = 6371008.8 m; longitudes in
  [-180, 180); bearings in [0, 360); DMS carries its sign on the first
  non-zero element. Normal gravity is the 1980 series. Ellipsoidal
  operations (v2.9) on WGS84; UTM with k0 = 0.9996 and the Norway / Svalbard
  zones.
- `astro.kepler_period` takes (central_mass_kg, radius_m), as `yk.spec` has
  always advertised; before v2.9 the code read (radius, mass).

### Defects found and fixed (84)

- Range (37): decibel and absorbance ratios, SPL to pressure, string and pipe
  fundamentals, inverse-square intensities, acoustic and Fresnel coefficients
  at extreme impedances, gravitational force, escape velocity, flux, density,
  equilibrium temperature, orbital and Hohmann times, magnitudes.
- Accuracy: solid angle (2 pi (1 - cos x) cancelled to 0 at 1e-8), thin lens
  and mirror near focus, critical and grating angles near 90 degrees,
  haversine near the antipode, destination latitude near the poles,
  Mercator at the equator, Hohmann burns, rocket delta-v near mass ratio 1,
  synodic period; exact WGS84 b and Stefan-Boltzmann constant.
- Contracts: exact longitude normalization (2^60 was off by 180 degrees),
  DMS signs (-0.5 degrees became -0.0, 30, 0 and back +0.5), antimeridian
  wrap in the equirectangular distance, positive bearings no longer shifted,
  `astro.kepler_period` argument order, and negative magnitudes, temperatures
  below absolute zero, harmonic 0, |v| >= c and total internal reflection
  refused where siblings already refused them.

### Added operations (10)

`geod.vincenty_inverse`, `geod.vincenty_direct` (WGS84; the inverse reports
NO_CONVERGE for nearly antipodal points), `geod.latlon_to_utm`,
`geod.utm_to_latlon` (Krueger series to n^6), `geod.ellipsoid_radii`,
`optics.doppler_relativistic`, `optics.thick_lens_focal`,
`astro.kepler_equation`, `astro.true_anomaly`, `astro.orbital_elements`.

Checked by `geodesy_v29.py` against an independent mpmath geodesic (Bessel's
auxiliary sphere, cross-checked by integrating the geodesic equations) and an
order-12 Krueger series: distances within 0.035 mm, UTM within 7.2e-9 m.
Its findings in Kepler's equation near e = 1 and in the true anomaly at
2 pi k were fixed before release.

Limitations kept and documented: Vincenty azimuths of lines shorter than
about 4 m lose accuracy as about 7e-10 m / length (degrees off at
micrometres; distances stay exact); `geod.utm_to_latlon` refuses results
outside the UTM latitude band [-80.5, 84.5] (UTS is not implemented).

*Not yet:* Karney's geodesic algorithm (robust at the antipode) and MGRS.

### Discovery

22 held-out requests (`full_audit/discovery_v29_waves_holdout.json`), written
before measuring: top-1 77.3 %, top-5 95.5 %; gated.
