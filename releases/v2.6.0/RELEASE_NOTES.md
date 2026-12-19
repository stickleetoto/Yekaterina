# Yekaterina v2.6.0 — Release Notes

Theme **v2.6 Mechanics and materials**. Every mechanical operation is now
checked against an independent reference, range defects are fixed, and the
engine gains beams, plane stress, buckling, springs and fatigue.

## Highlights

- **Verified.** All 63 visible `mech`, `phys` and `eng` operations are
  value-checked (mpmath at 50 digits on the exact inputs). 17 defects fixed:
  answers that are ordinary doubles no longer overflow or underflow on the way
  (a spring period with m/k = 1e-600, v*v/r with v = r = 1e200, the parallel
  resistance of [5e-324]). Ordinary results are unchanged.
- **New:** `mech.beam_max` and `mech.beam_deflection_at` (simply supported
  and cantilever, point or uniform load), `mech.mohr_circle`,
  `mech.stress_transform`, `mech.euler_buckling`, `mech.johnson_buckling`,
  `mech.helical_spring_rate`, `mech.wahl_factor`, `mech.spring_shear_stress`,
  `mech.fatigue_safety_factor` (Goodman, Soderberg, Gerber).
- The new operations were checked by a reference written without reading
  their code; the 88 extreme-magnitude disagreements it found were fixed
  before release.
- 1,542 -> **1,552** operations; still **3 MCP tools**, schema unchanged.

## Examples

```text
mech.beam_max("simply_center_point", 1000, 2, 200e9, 1e-6)
    -> {"deflection": 8.333e-4, "moment": 500, "shear": 500}
mech.mohr_circle(80, -40, 30)
    -> {"sigma1": 87.08, "sigma2": -47.08, "tau_max": 67.08, "center": 20, "theta_p": 0.2318}
mech.johnson_buckling(250e6, 200e9, 1e-3, 0.01, 0.5, 1)
    -> {"critical_load": 230210.7, "regime": "johnson", "slenderness": 50, ...}
mech.fatigue_safety_factor(100, 150, 200, 400, "gerber")  -> 1.4272
```

## Verification

All CI gates on the release commit, including four new reference files,
golden 527/527, the frozen full audit, every theme file and the v1.5 CAD
verifiers.

Details: `docs/THEME_PHYSICS.md` in the source repository.

## License

Apache License 2.0.
