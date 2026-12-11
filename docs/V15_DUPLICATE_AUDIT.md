# v1.5 duplicate-operation audit

> 2026-12-10, on the v1.5 source with the CAD layer (1,446 operations).
> Result: 113 operations are hidden from `yk.find` and 18 get a non-negative
> input guard; nothing is removed.

## Decision

Operations that give the same result as another operation for the same concept
are hidden from `yk.find` in v1.x. They still resolve, execute and answer
`yk.spec`, so existing callers keep working (`docs/V14_FREE_COMPATIBILITY_CONTRACT.md`).
`yk.find` shows the canonical operation in their place; a query that is the
hidden operation's full opcode still finds it. Removal is a v2.0 decision, with
an old-to-new name table.

The hidden list is `full_audit/hidden_v15.json` (canonical, extra arguments and
a fixture per entry), generated into `V15_HIDDEN` in `src/registry_v15.rs` and
checked by `scripts/static_audit_v15.py` and `scripts/verify_v15_hidden.py`.

## Method

1. **First pass** (`scripts/duplicate_scan_v15.py`): operations whose working
   fixtures have the same JSON shape run on a shared set of inputs (each
   fixture plus integer-preserving variants). Operations that agree on every
   input, succeed at least three times and do not return one constant form a
   class. 1,399 operations, 120 classes, 456 operations.
2. **Confirmation** (`scripts/duplicate_confirm_v15.py`): candidate pairs, that
   is same-suffix pairs inside a class plus same-concept pairs with different
   names, run on 40 random inputs with negative, large and fractional values.
3. **Split**: pairs that disagreed were rerun on 60 inputs and positive-only
   inputs to separate "same formula, different input validation" from "really
   different".
4. **Conversions**: each `time.X_to_Y` and `data.X_to_Y` operation compared with
   `unit.time` / `unit.data` on four values.

The first pass alone is not evidence. `math.mul` matched about 50 named formulas
(`phys.force`, `eng.power_vi`, ...); those names carry the meaning a model
searches for and are not duplicates. Weak inputs also made `math.floor` match
`math.trunc` (positive values only) and `mat.is_diagonal` match
`mat.is_upper_triangular` (diagonal matrices only).

## Hidden: same concept, same result (65)

| Canonical | Hidden |
|---|---|
| `elec.*` | `eng.power_vi`, `eng.impedance_rc`, `eng.impedance_rl`, `eng.conductance`, `eng.reactance_capacitive` (→ `elec.xc`), `eng.power_ir` (→ `elec.power_i2r`), `eng.ohm_current`, `eng.ohm_resistance`, `eng.ohm_voltage` (→ `elec.current`, `elec.resistance`, `elec.voltage`) |
| `signal.db10`, `signal.db20`, `signal.from_db10` | `elec.db_power_ratio`, `info.snr_linear_to_db`, `elec.db_voltage_ratio`, `info.snr_db_to_linear` |
| `mech.*` | `phys.force`, `phys.impulse`, `phys.momentum`, `phys.acceleration`, `phys.power`, `phys.pressure`, `phys.kinetic_energy`, `phys.spring_energy`, `phys.centripetal_accel`, `phys.centripetal_force`, `eng.gear_ratio`, `eng.mechanical_advantage`, `eng.strain`, `eng.stress`, `eng.young_modulus`, `eng.efficiency`, `phys.efficiency` |
| `fluid.*` | `phys.density`, `wave.mach` |
| `astro.*` | `phys.escape_velocity`, `phys.orbital_period`, `phys.orbital_velocity`, `phys.grav_force` (→ `astro.gravitational_force`) |
| `wave.*` | `phys.wave_speed`, `phys.frequency_from_period`, `phys.period_from_frequency`, `time.hz_to_period`, `time.period_to_hz` |
| `thermo.*` | `astro.wien_peak`, `eng.ideal_gas_pressure`, `chem.ideal_gas_pressure`, `eng.ideal_gas_volume`, `chem.ideal_gas_volume`, `chem.ideal_gas_moles`, `chem.ideal_gas_temperature` |
| `stat.*` | `signal.variance`, `signal.std`, `signal.rms`, `signal.peak_to_peak` (→ `stat.range`), `signal.cumulative` (→ `stat.cumsum`), `signal.dc_remove` (→ `stat.center`), `reg.correlation`, `num.root_mean_square_error` (→ `stat.rmse`) |
| other | `alg.lucas` → `disc.lucas`, `disc.npr` → `alg.permutation_exact`, `disc.sum_n` → `disc.triangular`, `info.parity_even` / `info.parity_odd` → `data.parity_*`, `data.hamming_weight` → `bit.popcount`, `num.lerp` → `math.lerp`, `prob.inv_logit` → `prob.sigmoid`, `predicate.polygon_bbox` → `curve.bbox` |

## Hidden: covered by `unit.*` (34)

`data.bits_to_bytes`, `data.bytes_to_bits`, `data.bytes_to_{kb,mb,gb,tb,kib,mib,gib,tib}`,
`data.{kb,mb,gb,tb,kib,mib,gib,tib}_to_bytes` → `unit.data(value, from, to)`;
`time.{seconds,minutes,hours,days,weeks,ms,us}_to_*` (16) → `unit.time(value, from, to)`.

Not covered and kept: `time.hz_to_rpm`, `time.rpm_to_hz` and the six
`time.per_*_to_per_*` rate conversions.

## Same formula, different input validation (26 pairs): resolved 2026-12-11

Equal on every positive input; one side rejected input the other accepted.
Rule: an argument for a quantity that cannot be negative (area, mass,
density, resistance, capacitance, inductance, frequency, length, spring
constant, elapsed time, file size) gives `DOMAIN` when negative. Signed
quantities (velocity, voltage, displacement) stay accepted. Zero keeps its
existing behaviour.

The looser implementations sit in frozen v1.2 modules, so `src/guards_v15.rs`
applies the rule before dispatch (`full_audit/guards_v15.json`, checked by
`scripts/verify_v15_guards.py`).

| Looser operation, now guarded | Guarded arguments | Strict partner | Also hidden |
|---|---|---|---|
| `fluid.flow_rate` | area | `eng.flow_rate` | `eng.flow_rate` → `fluid.flow_rate` |
| `elec.rc_tau` | resistance, capacitance | `eng.rc_tau` | `eng.rc_tau` → `elec.rc_tau` |
| `elec.rl_tau` | inductance | `eng.rl_tau` | `eng.rl_tau` → `elec.rl_tau` |
| `phys.density`, `fluid.density` | mass | `chem.density` | `chem.density` → `fluid.density` |
| `fluid.specific_gravity` | density | `chem.specific_gravity` | `chem.specific_gravity` → `fluid.specific_gravity` |
| `fluid.dynamic_pressure` | density | `eng.dynamic_pressure` | `eng.dynamic_pressure` → `fluid.dynamic_pressure` |
| `elec.voltage_divider` | r1, r2 | `eng.voltage_divider` | `eng.voltage_divider` → `elec.voltage_divider` |
| `mech.projectile_range` | launch speed | `phys.projectile_range` | `phys.projectile_range` → `mech.projectile_range` |
| `fluid.reynolds` | density, length | `eng.reynolds` | `eng.reynolds` → `fluid.reynolds` |
| `elec.xl` | frequency, inductance | `eng.reactance_inductive` | `eng.reactance_inductive` → `elec.xl` |
| `elec.capacitor_energy` | capacitance | `eng.energy_capacitor` | `eng.energy_capacitor` → `elec.capacitor_energy` |
| `elec.inductor_energy` | inductance | `eng.energy_inductor` | `eng.energy_inductor` → `elec.inductor_energy` |
| `mech.spring_force` | spring constant | `phys.hooke_force` | `phys.hooke_force` → `mech.spring_force` |
| `data.compression_savings` | compressed size | `info.savings_percent` | `info.savings_percent` → `data.compression_savings` |
| `optics.beer_lambert` | absorptivity, concentration, length | `chem.beer_lambert` | no: the argument order differs |
| `eng.power_vr` | resistance | `elec.power_v2r` | no: zero resistance is `DIV0` here, `DOMAIN` there |
| `mech.velocity` | elapsed time | (`fluid.velocity` is a different concept) | no |

That is 18 guarded operations and 14 more hidden duplicates (113 in total).
`scripts/verify_v15_hidden.py` now also negates each fixture argument in turn,
so a hidden operation and its canonical must agree on negative input too.

Kept as they are, both sides correct for their own domain:

| Pair | Why both stay |
|---|---|
| `alg.ceil_div` / `data.ceil_div` | signed integer division versus unsigned byte counts |
| `alg.stirling2` / `disc.stirling2` | same values; only the size limit differs |
| `info.xor_checksum` / `data.xor_checksum` | same values; only the error code for out-of-range bytes differs |
| `eng.resistance_series`, `eng.capacitance_parallel` / `vec.sum` | component sums reject negative parts; a plain sum does not |
| `prob.chi2_sf` / `test.p_chi2`, `prob.f_sf` / `test.p_f` | a survival function at a negative point is 1; a negative test statistic is invalid |

## Not duplicates (kept)

| Pair | Difference |
|---|---|
| `math.floor` / `math.trunc` | differ for negative values |
| `curve.signed_area` / `curve.area` | signed versus absolute |
| `int.pow` / `dec.pow` | exact integer versus decimal approximation |
| `signal.dft` / `signal.fft`, `signal.idft` / `signal.ifft` | FFT needs a power-of-two length; last-digit rounding differs |
| `mat.inverse` / `linalg.pinv` | pseudo-inverse also covers non-square matrices |
| `mat.solve` / `linalg.solve` | separate error contracts (`docs/V14_CORE_GAP_AUDIT.md`) |
| `test.t_two_equal` / `test.t_welch` | different tests |
| `num.derivative_expr` / `num.richardson_derivative`, `ode.heun` / `ode.midpoint`, `dec.round` / `dec.round_even` | different methods; agreed only on the test inputs |
| `vec.add` / `cplx.add` and other `vec`/`cplx` pairs, `pct.change` / `fin.roi`, `pct.decrease` / `fin.discount`, `vec.distance` / `geo.distance2d`, `math.log2` / `info.max_entropy` | same arithmetic, different concept |
| `num.backward_diff` / `num.forward_diff` | identical values by construction (a forward difference list is the backward one shifted); kept as named |

## Limits

- Operations that differ only by argument order were not searched for.
- `optimize.golden_section` / `optimize.line_search1d` and
  `series.power_eval` / `series.taylor_eval` agreed on every input but were left
  visible until their implementations are compared.
- Control and stateful operations (`udo.*`, `expr.eval`) were not scanned.
