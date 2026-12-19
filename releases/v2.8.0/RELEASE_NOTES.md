# Yekaterina v2.8.0 — Release Notes

Theme **v2.8 Thermodynamics, fluids and chemistry**. Every operation of the
three families is checked against an independent reference, its defects are
fixed, and the engine gains pipe-flow, heat-exchanger and formula-chemistry
tools.

## Highlights

- **Verified.** All 101 visible `thermo`, `fluid` and `chem` operations are
  value-checked. 13 defects fixed: the Stefan-Boltzmann and Wien constants are
  now the exact SI values, radiation between equal huge temperatures no
  longer returns inf - inf, and negative lengths, masses and heads that
  sibling operations refused are refused everywhere.
- **New:** `fluid.darcy_friction` (laminar or Colebrook, with the regime),
  `fluid.swamee_jain`, `fluid.pipe_pressure_drop` (Darcy-Weisbach),
  `thermo.lmtd`, `thermo.hx_effectiveness`, `thermo.hx_ntu`,
  `chem.molar_mass` (formulas with groups and hydrates), `chem.ph_weak_acid`
  and `chem.ph_weak_base` (exact, including water), `chem.balance_check`.
- The new operations were checked by a reference written without reading
  their code, including an independent transcription of the atomic weights.
- 1,563 -> **1,573** operations; still **3 MCP tools**, schema unchanged.

## Examples

```text
fluid.darcy_friction(1e5, 1e-4)        -> {"friction_factor": 0.018514, "regime": "turbulent"}
thermo.lmtd(60, 20)                     -> 36.4096
chem.molar_mass("CuSO4*5H2O")           -> {"molar_mass": 249.677, "elements": {...}}
chem.ph_weak_base(1.8e-5, 0.1)          -> 11.1247
chem.balance_check({"H2": 2, "O2": 1}, {"H2O": 2})  -> {"balanced": true, "imbalance": {}}
```

## Verification

All CI gates on the release commit, including the new reference files,
golden 527/527, the frozen full audit, every theme file and the v1.5 CAD
verifiers.

Details: `docs/THEME_PHYSICS.md` in the source repository.

## License

Apache License 2.0.
