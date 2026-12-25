# Theme v2.20: Thermodynamics 2

Vapour pressure, moist air and gas by mass: ten operations in `src/thermo2_v2.rs`.

| Operation | Arguments | Result |
|---|---|---|
| `thermo.ideal_gas_mass` | pressure Pa, volume m3, temperature K, molar mass g/mol | kg |
| `thermo.clausius_clapeyron` | p1, T1 K, T2 K, latent heat J/mol | vapour pressure at T2 in the unit of p1 |
| `thermo.antoine_pressure`, `thermo.antoine_temperature` | A, B, C, temperature or pressure | log10 form, in the units of the coefficients |
| `thermo.saturation_vapor_pressure` | temperature C, `"water"` (default, -45 to 60) or `"ice"` (-65 to 0) | Pa |
| `thermo.dew_point` | temperature C, relative humidity % | C |
| `thermo.relative_humidity` | temperature C, dew point C | % |
| `thermo.humidity_ratio` | temperature C, relative humidity %, pressure Pa (default 101325) | kg water per kg dry air |
| `thermo.moist_air_density` | the same | kg/m3 |
| `thermo.wet_bulb` | the same | C |

## Conventions

- Saturation is the Magnus form of the WMO Guide (WMO-No. 8, Annex 4.B): 611.2 Pa
  exp(17.62 t / (243.12 + t)) over water, 22.46 and 272.62 over ice.
- Relative humidity is over liquid water at every temperature, as meteorology uses it.
- The wet bulb solves the psychrometer equation of the same guide, 6.53e-4 (1 + 0.000944 tw) p
  (t - tw), for a ventilated psychrometer with a wet (not iced) bulb, also below 0 C.
- The enhancement factor of moist air (0.4 % at sea level) is left out, so results differ by that
  much from tables that include it.
- Molar masses: dry air 28.966, water 18.015268 g/mol. R is the exact SI value.
- Antoine coefficients are arguments: published sets differ in units, logarithm and range, so none
  is built in. Density of an ideal gas is the older `fluid.ideal_gas_density` (molar mass in kg/mol).

## Verification

`verify/themes/thermo2.py`: 562 values, 225 errors and 11 laws at 50 digits, written from a contract
by an author who did not read the implementation; inverses by root finding, not by the closed form.
The constants were compared with the WMO Guide. It found two mistakes before release: a humidity of
5e-324 % (NONFINITE) and the wet bulb in a near vacuum (13 C off).

## Discovery

33 requests written before the operations existed, measured once: 81.8 % top-1, 97.0 % top-5. The
theme then had an eleventh operation, a duplicate of `fluid.ideal_gas_density`; it was dropped and
its three requests now expect the older operation: 81.8 % and 100 %.

## Speed

**Speed gate: not passed.** One full run against v2.15.0 (`bench/GATE_PROTOCOL_V215.md`): median
-1.6 %, 4 of 48 decidable cases over +2 %: `batch.scalar_10` +4.5 %, `protocol.tools_list` +4.2 %,
`dependent.chain_64` +2.5 %, `batch.scalar_100` +2.2 %. v2.19 was not measured on its own; it is
part of that run. v2.21 shortened the way of a request through the program and passed.
