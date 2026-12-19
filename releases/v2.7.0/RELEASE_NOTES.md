# Yekaterina v2.7.0 — Release Notes

Theme **v2.7 Electrical**. Every electrical operation is now checked against
an independent reference, its defects are fixed, and the engine gains AC
circuit, transient, wire-gauge, preferred-value and PCB helpers.

## Highlights

- **Verified.** All visible `elec`, `eng` electrical and `xfmr` winding
  operations are value-checked. 15 defects fixed: parallel resistances and
  dividers no longer overflow (1e200 || 1e200), Coulomb's law works at
  r = 1e-170, negative resistances and distances are refused, and the
  Rogowski and Dowell winding factors no longer cancel for thin windings.
- **New:** `elec.series_rlc_impedance`, `elec.parallel_impedance` (complex),
  `elec.ac_power`, `elec.three_phase_power`, `elec.rc_transient`,
  `elec.rl_transient`, `elec.rlc_damping`, `elec.awg_diameter`,
  `elec.mm2_to_awg`, `elec.e_series_nearest` (E6-E192),
  `elec.pcb_trace_width` (IPC-2221).
- The source integrity record is now verified in CI.
- 1,552 -> **1,563** operations; still **3 MCP tools**, schema unchanged.

## Examples

```text
elec.series_rlc_impedance(10, 0.1, 1e-5, 50)
    -> {"real": 10, "imag": -286.89, "magnitude": 287.07, "phase": -1.5360}
elec.three_phase_power(400, 10, 0.8)
    -> {"real": 5542.6, "reactive": 4156.9, "apparent": 6928.2}
elec.e_series_nearest(4650, "E12")             -> 4700
elec.pcb_trace_width(1, 10, 1, "external")    -> {"width_mm": 0.300, ...}
```

## Verification

All CI gates on the release commit, including the new reference files,
golden 527/527, the frozen full audit, every theme file and the v1.5 CAD
verifiers.

Details: `docs/THEME_PHYSICS.md` in the source repository.

## License

Apache License 2.0.
