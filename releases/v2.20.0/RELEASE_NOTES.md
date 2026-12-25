# Yekaterina v2.20.0 - Release Notes

> Not published on its own; released as part of v2.21.0.

Theme **v2.20 Thermodynamics 2**: ten new operations, 1,646 in all.

- **Vapour pressure:** `thermo.antoine_pressure`, `thermo.antoine_temperature`,
  `thermo.clausius_clapeyron`, and `thermo.saturation_vapor_pressure` over water or ice.
- **Moist air:** `thermo.dew_point`, `thermo.relative_humidity`, `thermo.humidity_ratio`,
  `thermo.wet_bulb`, `thermo.moist_air_density`, by the formulas of the WMO Guide (WMO-No. 8).
- **Gas by mass:** `thermo.ideal_gas_mass`.

Every new operation is checked against an independent reference (562 values, 225 error cases,
11 laws). This version contains v2.16 (plain-English search), v2.17 (installation, Linux and
macOS), v2.18 (finance 2) and v2.19 (geodesy 2, colour 2); see their release notes.
