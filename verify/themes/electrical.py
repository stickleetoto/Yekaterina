"""Theme v2.7 Electrical - circuit quantities (elec.*, 38 visible ops) and
transformer design (xfmr.*, 15 ops).

Declared in src/registry.rs (elec.voltage .. elec.battery_energy_wh, argument
names) with summaries overlaid by V15_SUMMARIES in src/registry_v15.rs, and in
src/registry_v13.rs (xfmr.*). Implemented in src/electrical.rs,
src/transformer.rs, src/transformer_winding.rs, src/transformer_candidate.rs;
the v1.5 negative-argument guards live in src/guards_v15.rs. The hidden
aliases elec.db_power_ratio / elec.db_voltage_ratio (-> signal.db10 / db20,
V15_HIDDEN) and the eng.* electrical aliases are not covered here.

References, never copied from the engine: Fraction arithmetic for every
rational quantity (Ohm's law, series/parallel networks, dividers, ideal
transformer ratios, thermal network, winding build, bilinear interpolation),
mpmath at 50 digits for pi, square roots, exponentials and hyperbolics
(reactance, resonance, |Z|, skin depth, Rogowski factor, leakage inductance,
Dowell factor), so each expected double is the correctly rounded true value.

Conventions found in the implementation (all SI, no unit conversion):
- ohm, farad, henry, siemens, coulomb, joule, watt, second; frequency is in
  HERTZ (xc = 1/(2 pi f C), xl = 2 pi f L, resonant_frequency returns f0 in Hz,
  not rad/s). battery_runtime_hours = Ah / A (hours), battery_energy_wh = V Ah.
- reactance is a MAGNITUDE: xc is positive (not -1/(wC)); impedance_rl and
  impedance_rc both return hypot(R, X), so the sign given to X (and to R) is
  ignored - |Z| only, no phase angle.
- sign is kept where it is physical: power_vi(V, I) < 0 when V and I have
  opposite signs (passive sign convention), coulomb_force < 0 is attraction,
  energy/charge/current follow the sign of their inputs; capacitor_energy and
  inductor_energy square V / I, power_i2r squares I and power_v2r squares V.
- no RMS/peak conversion anywhere: every formula is instantaneous / DC (P = VI
  is RMS*RMS only if the caller passes RMS values); magnetizing_current_bh
  returns the current matching the given B (peak B -> peak current).
- voltage_divider(vin, r1, r2) is the voltage across R2 (vin R2/(R1+R2));
  current_divider_r1(itotal, r1, r2) is the current through R1 (itotal
  R2/(R1+R2)). transformer_voltage = Vp Ns/Np, transformer_current = Ip Np/Ns,
  transformer_impedance = Zp (Ns/Np)^2 (referred to the secondary).
- resistivity(R, A, L) = R A / L, but resistance_from_resistivity(rho, L, A)
  = rho L / A: the area and length positions are swapped between the two.
- coulomb_force / electric_potential_point / electric_field_point use
  k = 8.9875517923e9 (CODATA 2018 1/(4 pi eps0) to 11 digits; reference here is
  1/(4 pi eps0) with eps0 = 8.8541878128e-12, rel. difference 4e-12).
- xfmr: mu0 = 4 pi 1e-7 (pre-2019 exact value; CODATA 2018 differs by 5.5e-10).
  skin_depth = sqrt(rho / (pi f mu0 mur)) in metres. bh curve is [[B_T, H_A/m],
  ...] with B strictly increasing; linear interpolation, no extrapolation
  (DOMAIN). core-loss grid rows follow frequency_axis, columns flux_axis;
  bilinear, no extrapolation. rogowski K = 1 - (1 - exp(-x))/x, x = pi h / w;
  effective height h/K; leakage L = mu0 pi N^2 (T1 D1/3 + Tg Dg + T2 D2/3) / (h/K);
  reactance 2 pi f L. Dowell F = x[(sinh2x+sin2x)/(cosh2x-cos2x)] +
  (2/3)(m^2-1) x (sinh x - sin x)/(cosh x + cos x), x = thickness/skin depth.
  harmonic_copper_loss = Rdc sum I_h^2 F_h with F_h >= 1 and I_h RMS.
  thermal_two_node: oil = amb + (Pw+Pc) Roa, winding = oil + Pw Rwo,
  core = oil + Pc Rco (degrees C; rises in K).
- candidate_evaluate: desirability is linear between 'bad' (0) and 'good' (1),
  clamped to [0, 1]; target: 1 - |v - t|/tolerance clamped; score is the
  weight-averaged desirability (1.0 when there are no objectives);
  candidate_rank sorts feasible first, then score descending, then index.

Error contract: wrong arity ARG; non-number or bool TYPE; a division by an
exact zero is DIV0 for current/resistance/current_from_charge/capacitance/
conductance, but DOMAIN where the code uses positive() (power_v2r, rl_tau, xc,
resonant_frequency, resistivity, current_density, electric_field, point-charge
ops, parallel_two R1+R2, dividers, transformer turns, battery current);
overflow of the result is NONFINITE. v1.5 guards (DOMAIN for a negative
value): rc_tau R and C, rl_tau L, voltage_divider R1 and R2, xl f and L,
capacitor_energy C, inductor_energy L. NOT guarded (negative accepted, formula
applied): series_two, power_i2r R, impedance_* R, conductance, resistivity,
transformer Ns, charge/energy inputs. xfmr integer arguments (turns,
max_turns_per_layer, layer_count, turns_reference) must be JSON integers: 2.0
or -5 is TYPE, 0 is DOMAIN.

Defects (KNOWN_DEFECTS at the end): intermediate overflow/underflow in
parallel_two, voltage_divider, transformer_voltage, resonant_frequency,
wire_area and the point-charge ops; sign guards that depend on the operand
order (parallel_two, current_divider_r1) or square the distance
(coulomb_force, electric_field_point); cancellation in rogowski_factor for
small h/w and in dowell_foil_ac_factor for 1e-3 <= x < ~1e-2, where the
latter returns NONFINITE for valid input.
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

import mpmath

mpmath.mp.dps = 50

PI = mpmath.pi
EPS0 = mpmath.mpf("8.8541878128e-12")          # CODATA 2018
K_REF = 1 / (4 * PI * EPS0)
MU0_REF = 4 * PI * mpmath.mpf("1e-7")


def M(x):
    """Exact value of the double (or rational) as an mpmath number."""
    if isinstance(x, mpmath.mpf):
        return x
    q = Fr(x)
    return mpmath.mpf(q.numerator) / q.denominator


def f(q):
    return float(q)


def rel(x, r=1e-15):
    return r * abs(x)


CASES = []
ERRORS = []


def add(op, args, want, r=1e-15):
    CASES.append((op, args, want, rel(want, r)))


# --------------------------------------------------------------------------
# Ohm's law, power, energy, charge (exact rationals)
# --------------------------------------------------------------------------

for i, r in ((2, 5), (0.1, 47), (-3, 4), (1e-3, 1e6), (0, 100), (1.5e-9, 2.2e5)):
    add("elec.voltage", [i, r], f(Fr(i) * Fr(r)))
for v, r in ((10, 5), (5, 2.2), (-12, 4), (1, 3), (230, 0.5)):
    add("elec.current", [v, r], f(Fr(v) / Fr(r)))
for v, i in ((10, 2), (3.3, 0.015), (5, -1), (1, 3), (0, 7)):
    add("elec.resistance", [v, i], f(Fr(v) / Fr(i)))
for v, i in ((230, 10), (5, 0.5), (-5, 2), (0.1, 0.1), (3.3, 0)):
    add("elec.power_vi", [v, i], f(Fr(v) * Fr(i)))
for i, r in ((2, 5), (-2, 5), (0.5, 100), (3, 0), (0.1, 0.1), (2, -5)):   # R < 0 unguarded: contract
    add("elec.power_i2r", [i, r], f(Fr(i) ** 2 * Fr(r)))
for v, r in ((10, 5), (-10, 5), (230, 52.9), (0, 7), (0.1, 3)):
    add("elec.power_v2r", [v, r], f(Fr(v) ** 2 / Fr(r)))
for p, s in ((100, 3600), (1.5, 2), (0, 10), (-50, 2), (0.1, 0.3)):
    add("elec.energy", [p, s], f(Fr(p) * Fr(s)))
for i, s in ((2, 3), (0.001, 1000), (1.5, 0.2), (-4, 0.5)):
    add("elec.charge", [i, s], f(Fr(i) * Fr(s)))
for q, s in ((6, 3), (1, 1000), (0.3, 0.2), (-1, 4)):
    add("elec.current_from_charge", [q, s], f(Fr(q) / Fr(s)))
for q, v in ((1e-6, 10), (0.01, 5), (3, 7), (1e-12, 1e-3)):
    add("elec.capacitance", [q, v], f(Fr(q) / Fr(v)))
for c, v in ((1e-6, 10), (2.2e-6, 5), (0.1, -3), (0, 9)):
    add("elec.charge_capacitor", [c, v], f(Fr(c) * Fr(v)))
for c, v in ((1e-6, 10), (2, 3), (1e-3, -4), (0, 100), (4.7e-3, 400)):
    add("elec.capacitor_energy", [c, v], f(Fr(c) * Fr(v) ** 2 / 2))
for l, i in ((0.5, 2), (1e-3, 10), (2, -3), (0, 5), (0.33, 0.7)):
    add("elec.inductor_energy", [l, i], f(Fr(l) * Fr(i) ** 2 / 2))

for op in ("elec.voltage", "elec.current", "elec.resistance", "elec.power_vi", "elec.power_i2r",
           "elec.power_v2r", "elec.energy", "elec.charge", "elec.current_from_charge",
           "elec.capacitance", "elec.charge_capacitor", "elec.capacitor_energy",
           "elec.inductor_energy"):
    ERRORS += [(op, [1], "ARG"), (op, [1, 2, 3], "ARG"), (op, [1, "2"], "TYPE"), (op, [True, 2], "TYPE")]
ERRORS += [
    ("elec.current", [5, 0], "DIV0"),                  # short circuit: infinite current
    ("elec.resistance", [5, 0], "DIV0"),
    ("elec.current_from_charge", [1, 0], "DIV0"),
    ("elec.capacitance", [1, 0], "DIV0"),
    ("elec.power_v2r", [5, 0], "DOMAIN"),              # positive(R)
    ("elec.power_v2r", [5, -2], "DOMAIN"),
    ("elec.voltage", [1e200, 1e200], "NONFINITE"),
    ("elec.current", [1e300, 1e-10], "NONFINITE"),
    ("elec.power_vi", [1e200, 1e200], "NONFINITE"),
    ("elec.capacitor_energy", [-1e-6, 5], "DOMAIN"),   # v1.5 guard on C
    ("elec.inductor_energy", [-0.1, 5], "DOMAIN"),     # v1.5 guard on L
    ("elec.capacitor_energy", [1e-10, 1e160], "NONFINITE"),
]

# --------------------------------------------------------------------------
# time constants, reactance, impedance, resonance
# --------------------------------------------------------------------------

for r, c in ((1000, 1e-6), (4700, 1e-4), (0, 1), (1e6, 2.2e-12), (10, 0.5)):
    add("elec.rc_tau", [r, c], f(Fr(r) * Fr(c)))
for l, r in ((0.1, 10), (1, 1000), (0, 5), (2.2e-3, 3.3)):
    add("elec.rl_tau", [l, r], f(Fr(l) / Fr(r)))
ERRORS += [
    ("elec.rc_tau", [-1, 1e-6], "DOMAIN"), ("elec.rc_tau", [1000, -1e-6], "DOMAIN"),
    ("elec.rl_tau", [-0.1, 10], "DOMAIN"), ("elec.rl_tau", [0.1, 0], "DOMAIN"),
    ("elec.rl_tau", [0.1, -10], "DOMAIN"), ("elec.rc_tau", [1e200, 1e200], "NONFINITE"),
    ("elec.rc_tau", [1], "ARG"), ("elec.rl_tau", ["0.1", 10], "TYPE"),
]

for fr, c in ((50, 1e-6), (1e3, 1e-6), (60, 100e-6), (1e6, 1e-12), (2.5, 3.3)):
    want = f(1 / (2 * PI * M(fr) * M(c)))
    add("elec.xc", [fr, c], want, 2e-15)
for fr, l in ((50, 0.1), (1e3, 1e-3), (0, 1), (60, 0), (1e9, 1e-9), (7, 0.3)):
    want = f(2 * PI * M(fr) * M(l))
    add("elec.xl", [fr, l], want, 2e-15)
ERRORS += [
    ("elec.xc", [0, 1e-6], "DOMAIN"),          # DC: open circuit, Xc -> infinity
    ("elec.xc", [50, 0], "DOMAIN"),
    ("elec.xc", [-50, 1e-6], "DOMAIN"), ("elec.xc", [50, -1e-6], "DOMAIN"),
    ("elec.xl", [-50, 0.1], "DOMAIN"), ("elec.xl", [50, -0.1], "DOMAIN"),   # v1.5 guards
    ("elec.xl", [1e200, 1e200], "NONFINITE"), ("elec.xc", [50], "ARG"),
]

for op in ("elec.impedance_rl", "elec.impedance_rc"):
    for r, x in ((3, 4), (5, 12), (0, 7), (8, 6), (1e200, 1e200), (1e-200, 3e-200), (3, -4), (-3, 4), (1.5, 0)):
        want = f(mpmath.sqrt(M(r) ** 2 + M(x) ** 2))
        add(op, [r, x], want, 2e-16)
    ERRORS += [(op, [3], "ARG"), (op, [3, "4"], "TYPE")]

for l, c in ((1e-3, 1e-6), (0.1, 1e-6), (1, 1), (10e-6, 100e-12), (0.5, 2e-3), (2, 8)):
    want = f(1 / (2 * PI * mpmath.sqrt(M(l) * M(c))))
    add("elec.resonant_frequency", [l, c], want, 2e-15)
ERRORS += [
    ("elec.resonant_frequency", [0, 1e-6], "DOMAIN"), ("elec.resonant_frequency", [1e-3, 0], "DOMAIN"),
    ("elec.resonant_frequency", [-1e-3, 1e-6], "DOMAIN"), ("elec.resonant_frequency", [1e-3], "ARG"),
]

# --------------------------------------------------------------------------
# conductance, resistivity, wire, fields
# --------------------------------------------------------------------------

for r in (2, 50, -4, 1e-300, 3, 0.1):
    add("elec.conductance", [r], f(1 / Fr(r)))
ERRORS += [("elec.conductance", [0], "DIV0"), ("elec.conductance", [1e-310], "NONFINITE"),
           ("elec.conductance", [], "ARG"), ("elec.conductance", ["2"], "TYPE")]

for r, a, l in ((0.0172, 1e-6, 1), (2, 3, 4), (1, 1e-6, 100), (0, 1, 1), (0.5, 2.5e-6, 0.3)):
    add("elec.resistivity", [r, a, l], f(Fr(r) * Fr(a) / Fr(l)), 2e-15)
for rho, l, a in ((1.72e-8, 100, 1.5e-6), (2, 3, 4), (2.82e-8, 1000, 50e-6), (1e-8, 0, 1)):
    add("elec.resistance_from_resistivity", [rho, l, a], f(Fr(rho) * Fr(l) / Fr(a)), 2e-15)
ERRORS += [("elec.resistivity", [1, 1, 0], "DOMAIN"), ("elec.resistivity", [1, 1, -2], "DOMAIN"),
           ("elec.resistance_from_resistivity", [1e-8, 1, 0], "DOMAIN"),
           ("elec.resistance_from_resistivity", [1e-8, 1, -1e-6], "DOMAIN"),
           ("elec.resistivity", [1, 1], "ARG")]

for d in (1e-3, 2, 0, 0.5, 1.628e-3, 1e150):
    add("elec.wire_area", [d], f(PI * M(d) ** 2 / 4), 2e-15)
ERRORS += [("elec.wire_area", [-1e-3], "DOMAIN"), ("elec.wire_area", [1e155], "NONFINITE"),
           ("elec.wire_area", [1, 2], "ARG")]

for i, a in ((10, 2e-6), (1, 4), (-2, 1), (0, 3)):
    add("elec.current_density", [i, a], f(Fr(i) / Fr(a)))
for v, d in ((100, 0.01), (9, 3), (-5, 2), (1, 1e-6)):
    add("elec.electric_field", [v, d], f(Fr(v) / Fr(d)))
ERRORS += [("elec.current_density", [1, 0], "DOMAIN"), ("elec.current_density", [1, -1], "DOMAIN"),
           ("elec.electric_field", [1, 0], "DOMAIN"), ("elec.electric_field", [1, -1], "DOMAIN")]

E = 1.602176634e-19       # elementary charge (exact SI 2019)
for q1, q2, r in ((1, 1, 1), (1e-6, -2e-6, 0.1), (E, E, 5.29177210903e-11), (3e-9, 4e-9, 0.25), (0, 1, 1)):
    add("elec.coulomb_force", [q1, q2, r], f(K_REF * M(q1) * M(q2) / M(r) ** 2), 2e-11)
for q, r in ((1e-9, 1), (-1e-9, 0.5), (E, 5.29177210903e-11), (2, 3)):
    add("elec.electric_potential_point", [q, r], f(K_REF * M(q) / M(r)), 2e-11)
for q, r in ((1e-9, 1), (1, 2), (-5e-6, 0.3), (E, 1e-10)):
    add("elec.electric_field_point", [q, r], f(K_REF * M(q) / M(r) ** 2), 2e-11)
ERRORS += [
    ("elec.coulomb_force", [1, 1, 0], "DOMAIN"), ("elec.electric_potential_point", [1, 0], "DOMAIN"),
    ("elec.electric_potential_point", [1, -2], "DOMAIN"), ("elec.electric_field_point", [1, 0], "DOMAIN"),
    ("elec.coulomb_force", [1, 1], "ARG"), ("elec.coulomb_force", [1, 1, "1"], "TYPE"),
]

# --------------------------------------------------------------------------
# networks, dividers, ideal transformer, battery
# --------------------------------------------------------------------------

for a, b in ((2, 2), (3, 6), (1, 1e6), (0, 5), (5, 0), (10, 1e300), (100, 220), (0.1, 0.2)):
    add("elec.parallel_two", [a, b], f(Fr(a) * Fr(b) / (Fr(a) + Fr(b))), 2e-15)
for a, b in ((1, 2), (0.1, 0.2), (0, 0), (1e6, 1), (-1, 2)):          # series: negative unguarded (contract)
    add("elec.series_two", [a, b], f(Fr(a) + Fr(b)))
ERRORS += [
    ("elec.parallel_two", [0, 0], "DOMAIN"),       # 0/0; the limit (two shorts) is 0 - engine refuses
    ("elec.parallel_two", [-3, 1], "DOMAIN"),      # R1 + R2 < 0 (see KNOWN_DEFECTS for [-1, 3])
    ("elec.series_two", [1e308, 1e308], "NONFINITE"),
    ("elec.parallel_two", [1], "ARG"), ("elec.series_two", [1, "2"], "TYPE"),
]

for vin, r1, r2 in ((12, 1000, 2000), (5, 0, 10), (5, 10, 0), (10, 1, 1), (3.3, 10e3, 20e3), (-9, 1, 2)):
    add("elec.voltage_divider", [vin, r1, r2], f(Fr(vin) * Fr(r2) / (Fr(r1) + Fr(r2))), 2e-15)
for it, r1, r2 in ((3, 1, 2), (1, 0, 5), (1, 5, 0), (10, 4, 6), (0.5, 330, 470)):
    add("elec.current_divider_r1", [it, r1, r2], f(Fr(it) * Fr(r2) / (Fr(r1) + Fr(r2))), 2e-15)
ERRORS += [
    ("elec.voltage_divider", [5, 0, 0], "DOMAIN"), ("elec.current_divider_r1", [1, 0, 0], "DOMAIN"),
    ("elec.voltage_divider", [5, -1, 10], "DOMAIN"), ("elec.voltage_divider", [5, 10, -1], "DOMAIN"),
    ("elec.voltage_divider", [5, 1], "ARG"), ("elec.current_divider_r1", [1, 2, "3"], "TYPE"),
]

for vp, np_, ns in ((240, 100, 10), (120, 1, 2), (230, 1000, 63), (11e3, 1500, 60), (240, 100, 0)):
    add("elec.transformer_voltage", [vp, np_, ns], f(Fr(vp) * Fr(ns) / Fr(np_)), 2e-15)
for ip, np_, ns in ((1, 100, 10), (5, 1, 2), (0.3, 1500, 60), (2, 3, 7)):
    add("elec.transformer_current", [ip, np_, ns], f(Fr(ip) * Fr(np_) / Fr(ns)), 2e-15)
for zp, np_, ns in ((100, 10, 1), (8, 1, 10), (50, 3, 7), (600, 2, 1)):
    add("elec.transformer_impedance", [zp, np_, ns], f(Fr(zp) * (Fr(ns) / Fr(np_)) ** 2), 3e-15)
ERRORS += [
    ("elec.transformer_voltage", [240, 0, 10], "DOMAIN"), ("elec.transformer_voltage", [240, -100, 10], "DOMAIN"),
    ("elec.transformer_current", [1, 100, 0], "DOMAIN"), ("elec.transformer_impedance", [100, 0, 1], "DOMAIN"),
    ("elec.transformer_voltage", [240, 100], "ARG"),
]

for ah, a in ((100, 5), (2.5, 0.5), (3, 7), (0, 1)):
    add("elec.battery_runtime_hours", [ah, a], f(Fr(ah) / Fr(a)))
for v, ah in ((12, 100), (3.7, 2.5), (48, 0.1), (0, 5)):
    add("elec.battery_energy_wh", [v, ah], f(Fr(v) * Fr(ah)))
ERRORS += [("elec.battery_runtime_hours", [100, 0], "DOMAIN"), ("elec.battery_runtime_hours", [100, -5], "DOMAIN"),
           ("elec.battery_energy_wh", [12], "ARG"), ("elec.battery_energy_wh", [12, None], "TYPE")]

# --------------------------------------------------------------------------
# xfmr: B-H curve, core loss grid
# --------------------------------------------------------------------------

BH = [[0, 0], [0.5, 50], [1.0, 120], [1.5, 400], [1.8, 2000]]


def interp(curve, x):
    x = Fr(x)
    for (x0, y0), (x1, y1) in zip(curve, curve[1:]):
        x0, y0, x1, y1 = map(Fr, (x0, y0, x1, y1))
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    raise ValueError


for b in (0.75, 1.5, 0, 1.65, 1.8, 0.1, 1.234):
    add("xfmr.bh_field_strength", [BH, b], f(interp(BH, b)), 2e-15)
for b, l, n in ((0.75, 2.0, 100), (1.65, 1.2, 250), (1.0, 0.5, 2.5), (0, 1, 1), (1.7, 3.3, 1200)):
    add("xfmr.magnetizing_current_bh", [BH, b, l, n], f(interp(BH, b) * Fr(l) / Fr(n)), 3e-15)
ERRORS += [
    ("xfmr.bh_field_strength", [BH, 1.9], "DOMAIN"), ("xfmr.bh_field_strength", [BH, -0.1], "DOMAIN"),
    ("xfmr.bh_field_strength", [[[0, 0], [0, 1]], 0], "DOMAIN"),
    ("xfmr.bh_field_strength", [[[1, 0], [0, 1]], 0.5], "DOMAIN"),
    ("xfmr.bh_field_strength", [[[0, 0]], 0], "ARG"),
    ("xfmr.bh_field_strength", [[[0, 0, 1], [1, 1, 1]], 0.5], "ARG"),
    ("xfmr.bh_field_strength", [[[0, 0], [1, "a"]], 0.5], "TYPE"),
    ("xfmr.bh_field_strength", ["curve", 0.5], "TYPE"),
    ("xfmr.bh_field_strength", [BH], "ARG"),
    ("xfmr.magnetizing_current_bh", [BH, 1.0, 0, 100], "DOMAIN"),
    ("xfmr.magnetizing_current_bh", [BH, 1.0, 1, 0], "DOMAIN"),
    ("xfmr.magnetizing_current_bh", [BH, 1.0, -1, 100], "DOMAIN"),
    ("xfmr.magnetizing_current_bh", [BH, 2.0, 1, 100], "DOMAIN"),
]

FAX = [50, 60, 400]
BAX = [1.0, 1.5, 1.7]
GRID = [[0.5, 1.1, 1.6], [0.65, 1.4, 2.0], [9.0, 21.0, 30.0]]


def bilinear(fa, ba, grid, x, y):
    def br(ax, v):
        v = Fr(v)
        for i in range(len(ax) - 1):
            a0, a1 = Fr(ax[i]), Fr(ax[i + 1])
            if a0 <= v <= a1:
                return i, (v - a0) / (a1 - a0)
        raise ValueError
    i, tx = br(fa, x)
    j, ty = br(ba, y)
    g = lambda a, b: Fr(grid[min(a, len(fa) - 1)][min(b, len(ba) - 1)])
    return ((1 - tx) * (1 - ty) * g(i, j) + tx * (1 - ty) * g(i + 1, j)
            + (1 - tx) * ty * g(i, j + 1) + tx * ty * g(i + 1, j + 1))


for fr, b in ((55, 1.25), (50, 1.0), (60, 1.7), (50, 1.6), (400, 1.5), (230, 1.6), (60, 1.2)):
    add("xfmr.core_loss_specific_interp", [FAX, BAX, GRID, fr, b], f(bilinear(FAX, BAX, GRID, fr, b)), 4e-15)
for fr, b, m in ((55, 1.25, 1200), (50, 1.0, 0), (400, 1.6, 2.5), (60, 1.7, 1)):
    add("xfmr.core_loss_from_grid", [FAX, BAX, GRID, fr, b, m], f(bilinear(FAX, BAX, GRID, fr, b) * Fr(m)), 5e-15)
for op, extra in (("xfmr.core_loss_specific_interp", []), ("xfmr.core_loss_from_grid", [10])):
    ERRORS += [
        (op, [FAX, BAX, GRID, 45, 1.2] + extra, "DOMAIN"),        # below frequency axis: no extrapolation
        (op, [FAX, BAX, GRID, 60, 1.8] + extra, "DOMAIN"),
        (op, [FAX, BAX, GRID, 0, 1.2] + extra, "DOMAIN"),
        (op, [FAX, BAX, GRID, 60, -0.1] + extra, "DOMAIN"),
        (op, [FAX, BAX, [[0.5, -1.1, 1.6], GRID[1], GRID[2]], 60, 1.2] + extra, "DOMAIN"),
        (op, [[60, 50, 400], BAX, GRID, 60, 1.2] + extra, "DOMAIN"),
        (op, [FAX, BAX, GRID[:2], 60, 1.2] + extra, "ARG"),
        (op, [FAX, BAX, [r[:2] for r in GRID], 60, 1.2] + extra, "ARG"),
        (op, [[50], BAX, [GRID[0]], 50, 1.2] + extra, "ARG"),
        (op, [FAX, BAX, GRID, 60] + extra, "ARG"),
        (op, ["x", BAX, GRID, 60, 1.2] + extra, "TYPE"),
    ]
ERRORS += [("xfmr.core_loss_from_grid", [FAX, BAX, GRID, 60, 1.2, -1], "DOMAIN")]

# --------------------------------------------------------------------------
# xfmr: winding build, skin depth, thermal network
# --------------------------------------------------------------------------


def wg(n, cap, rad, pitch, inter, margin):
    layers = -(-n // cap)
    return {"layers": layers, "last_layer_turns": n - (layers - 1) * cap,
            "radial_build_mm": f(layers * Fr(rad) + (layers - 1) * Fr(inter)),
            "axial_height_mm": f(min(cap, n) * Fr(pitch) + 2 * Fr(margin))}


for a in ((100, 30, 2.5, 2.2, 0.5, 10), (20, 30, 2.5, 2.2, 0.5, 10), (90, 30, 2.5, 2.2, 0.5, 10),
          (1, 1, 1.2, 1.3, 0, 0), (1000, 37, 3.1, 4.05, 0.25, 12.5)):
    CASES.append(("xfmr.winding_geometry", list(a), wg(*a), 1e-12))
ERRORS += [
    ("xfmr.winding_geometry", [100.0, 30, 2.5, 2.2, 0.5, 10], "TYPE"),    # JSON float, even integral
    ("xfmr.winding_geometry", [-5, 30, 2.5, 2.2, 0.5, 10], "TYPE"),
    ("xfmr.winding_geometry", [0, 30, 2.5, 2.2, 0.5, 10], "DOMAIN"),
    ("xfmr.winding_geometry", [100, 0, 2.5, 2.2, 0.5, 10], "DOMAIN"),
    ("xfmr.winding_geometry", [100, 30, 0, 2.2, 0.5, 10], "DOMAIN"),
    ("xfmr.winding_geometry", [100, 30, 2.5, 0, 0.5, 10], "DOMAIN"),
    ("xfmr.winding_geometry", [100, 30, 2.5, 2.2, -0.5, 10], "DOMAIN"),
    ("xfmr.winding_geometry", [100, 30, 2.5, 2.2, 0.5, -1], "DOMAIN"),
    ("xfmr.winding_geometry", [100, 30, 2.5, 2.2, 0.5], "ARG"),
]


def skin(fr, rho, mur):
    return mpmath.sqrt(M(rho) / (PI * M(fr) * MU0_REF * M(mur)))


for a in ((60, 1.724e-8, 1), (50, 1.68e-8, 1), (1e3, 2.82e-8, 1), (50, 1e-7, 1000), (1e6, 1.72e-8, 1),
          (20e3, 1.724e-8, 0.999994)):
    add("xfmr.skin_depth", list(a), f(skin(*a)), 2e-15)
ERRORS += [("xfmr.skin_depth", [0, 1.7e-8, 1], "DOMAIN"), ("xfmr.skin_depth", [60, 0, 1], "DOMAIN"),
           ("xfmr.skin_depth", [60, 1.7e-8, 0], "DOMAIN"), ("xfmr.skin_depth", [-60, 1.7e-8, 1], "DOMAIN"),
           ("xfmr.skin_depth", [60, 1.7e-8], "ARG"), ("xfmr.skin_depth", [60, "cu", 1], "TYPE")]


def thermal(pw, pc, rwo, rco, roa, amb):
    pw, pc, rwo, rco, roa, amb = map(Fr, (pw, pc, rwo, rco, roa, amb))
    oil_rise = (pw + pc) * roa
    oil = amb + oil_rise
    w, c = oil + pw * rwo, oil + pc * rco
    return {"oil_c": f(oil), "winding_c": f(w), "core_c": f(c), "oil_rise_k": f(oil_rise),
            "winding_rise_k": f(w - amb), "core_rise_k": f(c - amb)}


for a in ((1000, 500, 0.02, 0.03, 0.05, 25), (0, 0, 1, 1, 1, 40), (2500, 800, 0.011, 0.007, 0.013, -10),
          (120.5, 33.3, 0.2, 0.1, 0.15, 30), (1000, 0, 0, 0, 0.01, 0)):
    CASES.append(("xfmr.thermal_two_node", list(a), thermal(*a), 1e-12))
ERRORS += [("xfmr.thermal_two_node", [-1, 500, 0.02, 0.03, 0.05, 25], "DOMAIN"),
           ("xfmr.thermal_two_node", [1000, -1, 0.02, 0.03, 0.05, 25], "DOMAIN"),
           ("xfmr.thermal_two_node", [1000, 500, -0.02, 0.03, 0.05, 25], "DOMAIN"),
           ("xfmr.thermal_two_node", [1000, 500, 0.02, 0.03, -0.05, 25], "DOMAIN"),
           ("xfmr.thermal_two_node", [1000, 500, 0.02, 0.03, 0.05], "ARG"),
           ("xfmr.thermal_two_node", [1000, 500, 0.02, 0.03, 0.05, "25"], "TYPE"),
           ("xfmr.thermal_two_node", [1e308, 1e308, 1, 1, 1, 25], "NONFINITE")]

# --------------------------------------------------------------------------
# xfmr: Rogowski, leakage, Dowell, harmonic copper loss
# --------------------------------------------------------------------------


def rog(h, w):
    x = PI * M(h) / M(w)
    return 1 - (1 - mpmath.exp(-x)) / x


GEOM = [(1, 0.2), (1.2, 0.15), (0.5, 0.5), (2, 0.1), (0.8, 0.105), (0.3, 1.0)]
for h, w in GEOM:
    add("xfmr.rogowski_factor", [h, w], f(rog(h, w)), 2e-15)
    add("xfmr.effective_leakage_height", [h, w], f(M(h) / rog(h, w)), 3e-15)
for op in ("xfmr.rogowski_factor", "xfmr.effective_leakage_height"):
    ERRORS += [(op, [0, 0.2], "DOMAIN"), (op, [1, 0], "DOMAIN"), (op, [-1, 0.2], "DOMAIN"),
               (op, [1], "ARG"), (op, [1, "w"], "TYPE")]


def leak_l(n, h, t1, d1, tg, dg, t2, d2):
    heq = M(h) / rog(h, M(t1) + M(tg) + M(t2))
    atd = M(t1) * M(d1) / 3 + M(tg) * M(dg) + M(t2) * M(d2) / 3
    return MU0_REF * PI * n * n * atd / heq


LEAK = [
    [500, 0.8, 0.04, 0.35, 0.015, 0.40, 0.05, 0.47],
    [24, 1.2, 0.06, 0.5, 0.03, 0.6, 0.07, 0.72],
    [1, 0.5, 0.01, 0.1, 0, 0.12, 0.01, 0.14],            # zero main duct allowed
    [1000, 0.3, 0.02, 0.15, 0.008, 0.18, 0.025, 0.22],
]
for a in LEAK:
    add("xfmr.leakage_inductance_concentric", a, f(leak_l(*a)), 4e-15)
for fr in (50, 60, 400):
    for a in LEAK[:2] + LEAK[3:]:
        add("xfmr.leakage_reactance_concentric", [fr] + a, f(2 * PI * M(fr) * leak_l(*a)), 5e-15)
BADL = [
    ([500.0] + LEAK[0][1:], "TYPE"), ([0] + LEAK[0][1:], "DOMAIN"), ([500, 0] + LEAK[0][2:], "DOMAIN"),
    (LEAK[0][:4] + [-0.01] + LEAK[0][5:], "DOMAIN"), (LEAK[0][:5] + [0] + LEAK[0][6:], "DOMAIN"),
    (LEAK[0][:6] + [0] + LEAK[0][7:], "DOMAIN"), (LEAK[0][:7] + [0], "DOMAIN"), (LEAK[0][:7], "ARG"),
]
for a, code in BADL:
    ERRORS.append(("xfmr.leakage_inductance_concentric", a, code))
    if code != "ARG":
        ERRORS.append(("xfmr.leakage_reactance_concentric", [50] + a, code))
ERRORS += [("xfmr.leakage_reactance_concentric", [0] + LEAK[0], "DOMAIN"),
           ("xfmr.leakage_reactance_concentric", LEAK[0], "ARG")]


def dowell(x, m):
    x = M(x)
    skin_t = x * (mpmath.sinh(2 * x) + mpmath.sin(2 * x)) / (mpmath.cosh(2 * x) - mpmath.cos(2 * x))
    prox = mpmath.mpf(2) / 3 * (m * m - 1) * x * (mpmath.sinh(x) - mpmath.sin(x)) / (mpmath.cosh(x) + mpmath.cos(x))
    return skin_t + prox


for t, d, m in ((0.5e-3, 1e-3, 1), (1e-3, 1e-3, 1), (2e-3, 1e-3, 3), (5e-3, 1e-3, 2), (3e-3, 8.5e-3, 10),
                (1e-7, 1e-3, 4), (50e-3, 1e-3, 1), (100e-3, 1e-3, 6), (0.3, 1, 2), (39.9, 1, 3), (40.1, 1, 3)):
    want = dowell(Fr(t) / Fr(d), m)
    add("xfmr.dowell_foil_ac_factor", [t, d, m], f(want), 1e-14)
ERRORS += [("xfmr.dowell_foil_ac_factor", [1e-3, 1e-3, 0], "DOMAIN"),
           ("xfmr.dowell_foil_ac_factor", [1e-3, 1e-3, 2.0], "TYPE"),
           ("xfmr.dowell_foil_ac_factor", [0, 1e-3, 1], "DOMAIN"),
           ("xfmr.dowell_foil_ac_factor", [1e-3, 0, 1], "DOMAIN"),
           ("xfmr.dowell_foil_ac_factor", [1e-3, 1e-3], "ARG")]

for rdc, cur, fac in ((0.1, [10, 3, 1], [1, 1.5, 2.5]), (2, [5], [1]), (0, [10, 20], [1, 3]),
                      (0.0123, [400, 80, 57, 20], [1.05, 1.8, 3.2, 6.1]), (1, [0, 0], [1, 1])):
    want = f(sum(Fr(i) ** 2 * Fr(rdc) * Fr(k) for i, k in zip(cur, fac)))
    add("xfmr.harmonic_copper_loss", [rdc, cur, fac], want, 4e-15)
ERRORS += [("xfmr.harmonic_copper_loss", [0.1, [10, 3], [1, 0.9]], "DOMAIN"),
           ("xfmr.harmonic_copper_loss", [0.1, [10, -3], [1, 1]], "DOMAIN"),
           ("xfmr.harmonic_copper_loss", [-0.1, [10], [1]], "DOMAIN"),
           ("xfmr.harmonic_copper_loss", [0.1, [10, 3], [1]], "ARG"),
           ("xfmr.harmonic_copper_loss", [0.1, [], []], "EMPTY"),
           ("xfmr.harmonic_copper_loss", [0.1, 10, [1]], "TYPE"),
           ("xfmr.harmonic_copper_loss", [1e300, [1e10], [1]], "NONFINITE")]

# --------------------------------------------------------------------------
# xfmr: candidate evaluation and ranking (reference re-implementation of the
# stated rules: linear clamped desirability, weighted mean, feasible first)
# --------------------------------------------------------------------------


def clamp01(x):
    return min(max(x, Fr(0)), Fr(1))


def evaluate(metrics, constraints, objectives):
    cons, viol = [], []
    for c in constraints:
        v = metrics[c["metric"]]
        lo, hi = c.get("min"), c.get("max")
        ok = (lo is None or v >= lo) and (hi is None or v <= hi)
        row = {"metric": c["metric"], "value": float(v), "min": None if lo is None else float(lo),
               "max": None if hi is None else float(hi), "pass": ok}
        cons.append(row)
        if not ok:
            viol.append({k: row[k] for k in ("metric", "value", "min", "max")})
    objs, ws, tw = [], Fr(0), Fr(0)
    for o in objectives:
        v, w = Fr(metrics[o["metric"]]), Fr(o.get("weight", 1))
        if o["kind"] == "minimize":
            d = clamp01((Fr(o["bad"]) - v) / (Fr(o["bad"]) - Fr(o["good"])))
        elif o["kind"] == "maximize":
            d = clamp01((v - Fr(o["bad"])) / (Fr(o["good"]) - Fr(o["bad"])))
        else:
            d = clamp01(1 - abs(v - Fr(o["target"])) / Fr(o["tolerance"]))
        ws += d * w
        tw += w
        objs.append({"metric": o["metric"], "kind": o["kind"], "value": float(v), "weight": float(w),
                     "desirability": float(d)})
    score = 1.0 if not objectives else float(ws / tw)
    return {"pass": not viol, "score": score, "violations": viol, "constraints": cons, "objectives": objs}


CONS = [{"metric": "loss", "max": 1200.0}, {"metric": "eff", "min": 0.98, "max": 1.0},
        {"metric": "mass", "min": 100}]
OBJS = [{"metric": "loss", "kind": "minimize", "good": 900.0, "bad": 1500.0},
        {"metric": "eff", "kind": "maximize", "good": 0.995, "bad": 0.97, "weight": 2},
        {"metric": "z", "kind": "target", "target": 0.06, "tolerance": 0.01, "weight": 0.5}]
CANDS = [
    {"loss": 1000.0, "eff": 0.99, "mass": 150, "z": 0.062},
    {"loss": 1300.0, "eff": 0.995, "mass": 120, "z": 0.06},     # violates loss max
    {"loss": 850.0, "eff": 0.999, "mass": 200, "z": 0.075},     # clamps: d = 1, 1, 0
    {"loss": 1200.0, "eff": 0.98, "mass": 100, "z": 0.05},      # on every bound: passes
    {"loss": 1600.0, "eff": 0.96, "mass": 90, "z": 0.04},       # three violations, d = 0
    {"loss": 1000.0, "eff": 0.99, "mass": 150, "z": 0.062},     # tie with index 0
]
for m in CANDS[:5]:
    CASES.append(("xfmr.candidate_evaluate", [m, CONS, OBJS], evaluate(m, CONS, OBJS), 1e-15))
CASES += [
    ("xfmr.candidate_evaluate", [{"a": 3}, [], []], evaluate({"a": 3}, [], []), 0),          # no objectives: 1.0
    ("xfmr.candidate_evaluate", [{"a": 0.5}, [{"metric": "a", "min": 0.5, "max": 0.5}],
                                 [{"metric": "a", "kind": "target", "target": 0.25, "tolerance": 0.5}]],
     evaluate({"a": 0.5}, [{"metric": "a", "min": 0.5, "max": 0.5}],
              [{"metric": "a", "kind": "target", "target": 0.25, "tolerance": 0.5}]), 1e-16),
]


def rank(cands, cons, objs):
    reps = [(i, evaluate(m, cons, objs)) for i, m in enumerate(cands)]
    reps.sort(key=lambda t: (not t[1]["pass"], -t[1]["score"], t[0]))
    return {"ranking": [{"rank": k + 1, "index": i, "pass": r["pass"], "score": r["score"]}
                        for k, (i, r) in enumerate(reps)]}


CASES += [
    ("xfmr.candidate_rank", [CANDS, CONS, OBJS], rank(CANDS, CONS, OBJS), 1e-15),
    ("xfmr.candidate_rank", [CANDS[:3], [], OBJS[:1]], rank(CANDS[:3], [], OBJS[:1]), 1e-15),
    ("xfmr.candidate_rank", [[{"a": 1}, {"a": 2}, {"a": 2}], [{"metric": "a", "max": 1}],
                             [{"metric": "a", "kind": "maximize", "good": 2, "bad": 0}]],
     rank([{"a": 1}, {"a": 2}, {"a": 2}], [{"metric": "a", "max": 1}],
          [{"metric": "a", "kind": "maximize", "good": 2, "bad": 0}]), 1e-15),
]
for op, head in (("xfmr.candidate_evaluate", {"loss": 1000.0, "eff": 0.99, "mass": 150, "z": 0.06}),
                 ("xfmr.candidate_rank", [{"loss": 1000.0, "eff": 0.99, "mass": 150, "z": 0.06}])):
    ERRORS += [
        (op, [head, CONS, [{"metric": "loss", "kind": "minimize", "good": 1500, "bad": 900}]], "DOMAIN"),
        (op, [head, CONS, [{"metric": "eff", "kind": "maximize", "good": 0.9, "bad": 0.99}]], "DOMAIN"),
        (op, [head, CONS, [{"metric": "z", "kind": "target", "target": 0.06, "tolerance": 0}]], "DOMAIN"),
        (op, [head, CONS, [dict(OBJS[0], weight=0)]], "DOMAIN"),
        (op, [head, CONS, [dict(OBJS[0], kind="median")]], "ARG"),
        (op, [head, CONS, [{"metric": "nope", "kind": "minimize", "good": 1, "bad": 2}]], "ARG"),
        (op, [head, [{"metric": "loss"}], OBJS], "ARG"),
        (op, [head, [{"metric": "loss", "min": 2, "max": 1}], OBJS], "DOMAIN"),
        (op, [head, CONS], "ARG"),
        (op, [head, "c", OBJS], "TYPE"),
    ]
ERRORS += [
    ("xfmr.candidate_evaluate", [{}, CONS, OBJS], "EMPTY"),
    ("xfmr.candidate_evaluate", [{"loss": "1"}, [], []], "TYPE"),
    ("xfmr.candidate_evaluate", [[1], [], []], "TYPE"),
    ("xfmr.candidate_rank", [[], CONS, OBJS], "EMPTY"),
    ("xfmr.candidate_rank", [CANDS, CONS, []], "EMPTY"),   # rank needs objectives; evaluate does not
    ("xfmr.candidate_rank", [[{"a": 1}] * 257, [], [{"metric": "a", "kind": "maximize", "good": 2, "bad": 0}]],
     "LIMIT"),
]

# --------------------------------------------------------------------------
# properties
# --------------------------------------------------------------------------


def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else None


def _close(a, b, r=1e-14):
    return a is not None and b is not None and abs(a - b) <= r * max(abs(a), abs(b)) + 1e-300


def prop_series_parallel_networks(run):
    """n equal resistors: chained series_two = n R, chained parallel_two = R/n; both ops symmetric;
    a parallel pair is below the smaller resistor; series of R and parallel of conductances agree."""
    rng, out = random.Random(2701), []
    for _ in range(12):
        r, n = rng.choice([1, 10, 47, 220, 1e3, 4.7e3, 1e6]) * rng.uniform(0.5, 2), rng.randint(2, 8)
        s = p = r
        for _ in range(n - 1):
            s = _ok(run, "elec.series_two", [s, r])
            p = _ok(run, "elec.parallel_two", [p, r])
        if not _close(s, n * r) or not _close(p, r / n, 1e-14):
            out.append(f"n={n} R={r}: series {s} parallel {p}")
        a, b = rng.uniform(0.1, 1e4), rng.uniform(0.1, 1e4)
        pab, pba = _ok(run, "elec.parallel_two", [a, b]), _ok(run, "elec.parallel_two", [b, a])
        if pab != pba or _ok(run, "elec.series_two", [a, b]) != _ok(run, "elec.series_two", [b, a]):
            out.append(f"asymmetric for {a}, {b}")
        if not pab < min(a, b):
            out.append(f"parallel {pab} not below min({a}, {b})")
        g = _ok(run, "elec.conductance", [a]) + _ok(run, "elec.conductance", [b])
        if not _close(1 / g, pab, 1e-14):
            out.append(f"1/(G1+G2) {1 / g} != parallel {pab}")
    return out


def prop_dividers(run):
    """Voltage-divider ratios across R2 and R1 sum to 1 (KVL); the two branch currents of a current
    divider sum to the total (KCL); Vout/Vin equals R2/(R1+R2) and lies in [0, 1]."""
    rng, out = random.Random(2702), []
    for _ in range(15):
        v, r1, r2 = rng.uniform(-50, 50), rng.uniform(0, 1e5), rng.uniform(0, 1e5)
        a, b = _ok(run, "elec.voltage_divider", [v, r1, r2]), _ok(run, "elec.voltage_divider", [v, r2, r1])
        if not _close(a + b, v, 1e-14):
            out.append(f"vd({v}, {r1}, {r2}) + swapped = {a + b} != {v}")
        if not 0 <= a / v <= 1 or not _close(a / v, f(Fr(r2) / (Fr(r1) + Fr(r2))), 1e-14):
            out.append(f"ratio {a / v} for {r1}, {r2}")
        i = rng.uniform(0, 10)
        c1, c2 = _ok(run, "elec.current_divider_r1", [i, r1, r2]), _ok(run, "elec.current_divider_r1", [i, r2, r1])
        if not _close(c1 + c2, i, 1e-14):
            out.append(f"cd branches {c1} + {c2} != {i}")
        # both branches see the same voltage: I1 R1 = I2 R2
        if not _close(c1 * r1, c2 * r2, 1e-13):
            out.append(f"branch voltages differ: {c1 * r1} vs {c2 * r2}")
    return out


def prop_ohm_power(run):
    """V = I R round trip; P = VI = V^2/R = I^2 R; G V = I; energy = P t, charge = I t, Q/t = I."""
    rng, out = random.Random(2703), []
    for _ in range(15):
        v, r, t = rng.uniform(-400, 400), rng.uniform(0.01, 1e4), rng.uniform(0.1, 1e4)
        i = _ok(run, "elec.current", [v, r])
        if not _close(_ok(run, "elec.voltage", [i, r]), v) or not _close(_ok(run, "elec.resistance", [v, i]), r):
            out.append(f"Ohm round trip V={v} R={r}")
        p = [_ok(run, "elec.power_vi", [v, i]), _ok(run, "elec.power_v2r", [v, r]), _ok(run, "elec.power_i2r", [i, r])]
        if not (_close(p[0], p[1]) and _close(p[0], p[2])):
            out.append(f"power forms disagree {p}")
        if not _close(_ok(run, "elec.conductance", [r]) * v, i):
            out.append(f"G V != I for {v}, {r}")
        q = _ok(run, "elec.charge", [i, t])
        if not _close(_ok(run, "elec.current_from_charge", [q, t]), i):
            out.append(f"Q/t != I for {i}, {t}")
        if not _close(_ok(run, "elec.energy", [p[0], t]), p[0] * t):
            out.append("energy != P t")
    return out


def prop_transient_energy(run):
    """Energy conservation in first-order transients: a capacitor C charged to V discharging through R
    dissipates int (V/R)^2 e^(-2t/tau) R dt = (V^2/R) tau/2 = C V^2 / 2; an inductor with current I
    through R dissipates I^2 R tau/2 = L I^2 / 2. The charge delivered is (V/R) tau = C V. Numerical
    check: Simpson integration of P(t) over 40 tau also recovers the stored energy."""
    rng, out = random.Random(2704), []
    for _ in range(10):
        r, c, v = rng.uniform(1, 1e5), rng.uniform(1e-9, 1e-3), rng.uniform(-100, 100)
        tau = _ok(run, "elec.rc_tau", [r, c])
        p0 = _ok(run, "elec.power_i2r", [v / r, r])
        e = _ok(run, "elec.capacitor_energy", [c, v])
        if not _close(p0 * tau / 2, e, 1e-13):
            out.append(f"RC: P0 tau/2 = {p0 * tau / 2} != CV^2/2 = {e}")
        if not _close(_ok(run, "elec.charge", [v / r, tau]), _ok(run, "elec.charge_capacitor", [c, v]), 1e-13):
            out.append(f"RC: I0 tau != C V for {r}, {c}, {v}")
        n, h = 4000, 40 * tau / 4000
        integ = sum(p0 * math.exp(-2 * k * h / tau) * (1 if k in (0, n) else 4 if k % 2 else 2)
                    for k in range(n + 1)) * h / 3
        if not _close(integ, e, 1e-9):
            out.append(f"RC Simpson {integ} vs {e}")
        l, i = rng.uniform(1e-6, 10), rng.uniform(-20, 20)
        tl = _ok(run, "elec.rl_tau", [l, r])
        if not _close(_ok(run, "elec.power_i2r", [i, r]) * tl / 2, _ok(run, "elec.inductor_energy", [l, i]), 1e-13):
            out.append(f"RL energy for L={l} I={i} R={r}")
    return out


def prop_resonance(run):
    """At f0 = resonant_frequency(L, C): XL = XC; for every f, XL XC = L/C; |Z| of a series RLC at f0
    is R (X = XL - XC = 0); xl doubles when f doubles and xc halves."""
    rng, out = random.Random(2705), []
    for _ in range(15):
        l, c = 10 ** rng.uniform(-7, 0), 10 ** rng.uniform(-12, -3)
        f0 = _ok(run, "elec.resonant_frequency", [l, c])
        xl, xc = _ok(run, "elec.xl", [f0, l]), _ok(run, "elec.xc", [f0, c])
        if not _close(xl, xc, 1e-14):
            out.append(f"L={l} C={c}: XL {xl} != XC {xc} at f0 {f0}")
        fr = 10 ** rng.uniform(0, 6)
        if not _close(_ok(run, "elec.xl", [fr, l]) * _ok(run, "elec.xc", [fr, c]), l / c, 1e-14):
            out.append(f"XL XC != L/C at f={fr}")
        if not _close(_ok(run, "elec.xl", [2 * fr, l]), 2 * _ok(run, "elec.xl", [fr, l]), 1e-15) or \
                not _close(_ok(run, "elec.xc", [2 * fr, c]), _ok(run, "elec.xc", [fr, c]) / 2, 1e-15):
            out.append(f"reactance scaling at f={fr}")
        r = rng.uniform(1, 100)
        if _ok(run, "elec.impedance_rl", [r, xl - xc]) != abs(r) and not _close(
                _ok(run, "elec.impedance_rl", [r, xl - xc]), r, 1e-12):
            out.append(f"|Z| at resonance != R ({r})")
    return out


def prop_transformer_ideal(run):
    """Ideal transformer: Vs Is = Vp Ip (power conserved); Zs = Vs/Is for Zp = Vp/Ip; voltage there and
    back is the identity."""
    rng, out = random.Random(2706), []
    for _ in range(15):
        vp, ip = rng.uniform(1, 1e4), rng.uniform(0.01, 100)
        np_, ns = rng.randint(1, 3000), rng.randint(1, 3000)
        vs = _ok(run, "elec.transformer_voltage", [vp, np_, ns])
        is_ = _ok(run, "elec.transformer_current", [ip, np_, ns])
        if not _close(vs * is_, vp * ip, 1e-14):
            out.append(f"power not conserved: {vs * is_} vs {vp * ip}")
        zs = _ok(run, "elec.transformer_impedance", [vp / ip, np_, ns])
        if not _close(zs, vs / is_, 1e-14):
            out.append(f"Zs {zs} != Vs/Is {vs / is_}")
        if not _close(_ok(run, "elec.transformer_voltage", [vs, ns, np_]), vp, 1e-15):
            out.append("voltage round trip")
    return out


def prop_fields_and_wires(run):
    """F = q2 E(q1); E = V/r for a point charge; Coulomb force symmetric in q1, q2 and odd in each;
    resistivity and resistance_from_resistivity are inverse; J A = I; wire_area(2d) = 4 wire_area(d)."""
    rng, out = random.Random(2707), []
    for _ in range(12):
        q1, q2, r = rng.uniform(-1e-6, 1e-6), rng.uniform(-1e-6, 1e-6), rng.uniform(1e-3, 10)
        fc = _ok(run, "elec.coulomb_force", [q1, q2, r])
        if not _close(fc, q2 * _ok(run, "elec.electric_field_point", [q1, r]), 1e-14):
            out.append("F != q2 E")
        if fc != _ok(run, "elec.coulomb_force", [q2, q1, r]) and not _close(fc, _ok(run, "elec.coulomb_force", [q2, q1, r]), 1e-15):
            out.append("Coulomb not symmetric")
        if not _close(_ok(run, "elec.coulomb_force", [-q1, q2, r]), -fc, 1e-15):
            out.append("Coulomb not odd in q1")
        if not _close(_ok(run, "elec.electric_potential_point", [q1, r]) / r, _ok(run, "elec.electric_field_point", [q1, r]), 1e-14):
            out.append("V/r != E")
        rho, l, a = rng.uniform(1e-8, 1e-6), rng.uniform(0.1, 1e3), rng.uniform(1e-7, 1e-3)
        res = _ok(run, "elec.resistance_from_resistivity", [rho, l, a])
        if not _close(_ok(run, "elec.resistivity", [res, a, l]), rho, 1e-14):
            out.append(f"resistivity round trip {rho}")
        i = rng.uniform(-100, 100)
        if not _close(_ok(run, "elec.current_density", [i, a]) * a, i, 1e-14):
            out.append("J A != I")
        d = rng.uniform(1e-4, 1e-1)
        if not _close(_ok(run, "elec.wire_area", [2 * d]), 4 * _ok(run, "elec.wire_area", [d]), 1e-15):
            out.append("area not quadratic in d")
    return out


def prop_xfmr_consistency(run):
    """Leakage reactance = 2 pi f x leakage inductance; effective height = h / Rogowski K; K in (0, 1)
    and increasing in h/w; L ~ N^2; core_loss_from_grid = specific x mass; interpolation returns the
    grid / curve value at every node; Dowell F >= 1, increasing in layers and in x; thermal network:
    oil rise = (Pw + Pc) Roa and winding - oil = Pw Rwo; harmonic loss additive over harmonics."""
    rng, out = random.Random(2708), []
    for _ in range(8):
        n = rng.randint(1, 2000)
        g = [round(rng.uniform(0.2, 2), 3), round(rng.uniform(5e-3, 0.1), 4), round(rng.uniform(0.05, 1), 3),
             round(rng.uniform(0, 0.05), 4), round(rng.uniform(0.05, 1), 3), round(rng.uniform(5e-3, 0.1), 4),
             round(rng.uniform(0.05, 1.2), 3)]
        lk = _ok(run, "xfmr.leakage_inductance_concentric", [n] + g)
        fr = rng.choice([50, 60, 400, 1000])
        if not _close(_ok(run, "xfmr.leakage_reactance_concentric", [fr] + [n] + g), 2 * math.pi * fr * lk, 1e-14):
            out.append(f"X != 2 pi f L for N={n} {g}")
        l1 = _ok(run, "xfmr.leakage_inductance_concentric", [1] + g)
        if not _close(lk, l1 * n * n, 1e-13):
            out.append(f"L not ~ N^2 ({lk} vs {l1} N^2)")
        h, w = g[0], g[1] + g[3] + g[5]
        k = _ok(run, "xfmr.rogowski_factor", [h, w])
        if not 0 < k < 1 or not _close(_ok(run, "xfmr.effective_leakage_height", [h, w]), h / k, 1e-15):
            out.append(f"Rogowski K={k} or effective height for {h}, {w}")
        if not _ok(run, "xfmr.rogowski_factor", [h * 1.1, w]) > k:
            out.append("K not increasing in h")
    for i, fr in enumerate(FAX):
        for j, b in enumerate(BAX):
            if _ok(run, "xfmr.core_loss_specific_interp", [FAX, BAX, GRID, fr, b]) != GRID[i][j]:
                out.append(f"grid node ({fr}, {b}) not reproduced")
            m = rng.uniform(1, 5000)
            if not _close(_ok(run, "xfmr.core_loss_from_grid", [FAX, BAX, GRID, fr, b, m]), GRID[i][j] * m, 1e-15):
                out.append("core_loss_from_grid != specific x mass")
    for b, h in BH:
        if _ok(run, "xfmr.bh_field_strength", [BH, b]) != h:
            out.append(f"B-H node {b} not reproduced")
    for x in (0.05, 0.3, 1, 2, 5, 20):
        prev = 1.0
        for m in (1, 2, 4, 8):
            dv = _ok(run, "xfmr.dowell_foil_ac_factor", [x, 1, m])
            if dv is None or not dv >= prev:
                out.append(f"Dowell not >= 1 / increasing in m at x={x}, m={m}: {dv}")
            prev = dv if dv is not None else prev
    for _ in range(8):
        a = [rng.uniform(0, 5000), rng.uniform(0, 2000), rng.uniform(0, 0.05), rng.uniform(0, 0.05),
             rng.uniform(0, 0.05), rng.uniform(-30, 45)]
        t = _ok(run, "xfmr.thermal_two_node", a)
        if not _close(t["oil_rise_k"], (a[0] + a[1]) * a[4], 1e-14) or \
                not _close(t["winding_c"] - t["oil_c"], a[0] * a[2], 1e-9):
            out.append(f"thermal relations for {a}")
    for _ in range(6):
        k = rng.randint(1, 6)
        cur = [rng.uniform(0, 500) for _ in range(k)]
        fac = [rng.uniform(1, 10) for _ in range(k)]
        tot = _ok(run, "xfmr.harmonic_copper_loss", [0.01, cur, fac])
        parts = sum(_ok(run, "xfmr.harmonic_copper_loss", [0.01, [c], [q]]) for c, q in zip(cur, fac))
        if not _close(tot, parts, 1e-13):
            out.append("harmonic loss not additive")
    return out


def prop_candidate_rank(run):
    """Random candidate pools: ranks are 1..n, indices a permutation, feasible before infeasible,
    score non-increasing inside each group with index as tie-break, every entry's report equal to
    candidate_evaluate of that candidate."""
    rng, out = random.Random(2709), []
    for _ in range(5):
        cands = [{"loss": round(rng.uniform(800, 1600), 1), "eff": round(rng.uniform(0.96, 1.0), 4),
                  "mass": rng.randint(80, 250), "z": round(rng.uniform(0.04, 0.08), 3)} for _ in range(rng.randint(2, 12))]
        cands.append(dict(cands[0]))                    # guaranteed tie
        res = _ok(run, "xfmr.candidate_rank", [cands, CONS, OBJS])
        rk = res["ranking"]
        if [e["rank"] for e in rk] != list(range(1, len(cands) + 1)) or sorted(e["index"] for e in rk) != list(range(len(cands))):
            out.append("ranks/indices malformed")
        keys = [(not e["pass"], -e["score"], e["index"]) for e in rk]
        if keys != sorted(keys):
            out.append(f"order violates feasible/score/index: {keys}")
        for e in rk:
            ev = _ok(run, "xfmr.candidate_evaluate", [cands[e["index"]], CONS, OBJS])
            if ev != e["report"]:
                out.append(f"report for index {e['index']} differs from candidate_evaluate")
    return out


PROPERTIES = [prop_series_parallel_networks, prop_dividers, prop_ohm_power, prop_transient_energy,
              prop_resonance, prop_transformer_ideal, prop_fields_and_wires, prop_xfmr_consistency,
              prop_candidate_rank]

# --------------------------------------------------------------------------
# confirmed defects (not in CASES)
# --------------------------------------------------------------------------

# Found by this file, fixed in v2.7 and now checked by verify/themes/electrical_fixes.py.
# Kept as the record.
FIXED_IN_V2_7 = [
    ("elec.parallel_two", [1e200, 1e200], ("err", "NONFINITE"), 5e199,
     "electrical.rs: v[0]*v[1]/positive(v[0]+v[1]) overflows in the product although R1 R2/(R1+R2) "
     "<= min(R1, R2) is finite. Fix: 1/(1/R1 + 1/R2) or R1/(1 + R1/R2)."),
    ("elec.parallel_two", [1e-200, 1e-200], ("ok", 0.0), 5e-201,
     "electrical.rs: the product 1e-400 underflows to 0 before the division."),
    ("elec.parallel_two", [-1, 3], ("ok", -1.5), ("err", "DOMAIN"),
     "electrical.rs: positive(R1 + R2) rejects a negative resistor only when the sum is negative: "
     "[-3, 1] is DOMAIN but [-1, 3] returns -1.5. Either all negatives are DOMAIN (the v1.5 guard policy "
     "applied to elec.voltage_divider) or none; the current result depends on the magnitudes."),
    ("elec.current_divider_r1", [1, 3, -1], ("ok", -0.5), ("err", "DOMAIN"),
     "electrical.rs: same positive(R1 + R2) partial guard; its sibling elec.voltage_divider has the "
     "v1.5 non-negative guard on R1 and R2 (guards_v15.rs), current_divider_r1 is not in the table."),
    ("elec.voltage_divider", [1e10, 1e300, 1e300], ("err", "NONFINITE"), 5e9,
     "electrical.rs: vin*R2 is formed before dividing by R1 + R2. Fix: vin * (R2/(R1+R2))."),
    ("elec.transformer_voltage", [1e300, 1e10, 1e10], ("err", "NONFINITE"), 1e300,
     "electrical.rs: Vp*Ns overflows before /Np. Fix: Vp * (Ns/Np)."),
    ("elec.resonant_frequency", [1e-200, 1e-200], ("err", "NONFINITE"), f(1 / (2 * PI * mpmath.mpf("1e-200"))),
     "electrical.rs: (L*C).sqrt() underflows L C = 1e-400 to 0, giving 1/0. Fix: sqrt(L) sqrt(C)."),
    ("elec.resonant_frequency", [1e200, 1e200], ("ok", 0.0), f(1 / (2 * PI * mpmath.mpf("1e200"))),
     "electrical.rs: L*C overflows to inf, 1/inf = 0 is returned as a value instead of 1.59e-201."),
    ("elec.wire_area", [1e154], ("err", "NONFINITE"), f(PI * mpmath.mpf("1e308") / 4),
     "electrical.rs: PI*x*x overflows (3.14e308) before /4.0; the area 7.85e307 is finite. "
     "Fix: PI/4 * x * x or x * x * (PI/4)."),
    ("elec.coulomb_force", [1, 1, -1], ("ok", 8987551792.3), ("err", "DOMAIN"),
     "electrical.rs: positive(v[2]*v[2]) squares the distance before the check, so a negative "
     "distance is accepted; elec.electric_potential_point uses positive(r) and returns DOMAIN for "
     "r = -2. Same for elec.electric_field_point([1, -2]) -> 2.247e9."),
    ("elec.coulomb_force", [1e-200, 1e-200, 1e-170], ("err", "DOMAIN"),
     f(K_REF * mpmath.mpf("1e-400") / mpmath.mpf("1e-340")),
     "electrical.rs: r*r = 1e-340 underflows to 0 and positive(0) reports DOMAIN for a positive "
     "distance; the force 8.99e-51 N is representable."),
    ("xfmr.rogowski_factor", [1, 1e17], ("err", "NONFINITE"), f(rog(1, 1e17)),
     "transformer_winding.rs rogowski_factor: k = 1 + exp_m1(-x)/x cancels completely for x = pi h/w "
     "below ~1e-16 (exp_m1(-x)/x rounds to -1, k = 0 -> NONFINITE); the comment says exp_m1 keeps the "
     "result accurate for very small ratios, but only 1 - exp(-x) is accurate, not 1 - that/x."),
    ("xfmr.rogowski_factor", [1e-8, 1.0], ("ok", 1.570796315242262e-08), f(rog(1e-8, 1.0)),
     "same cancellation: relative error 3.1e-9 at h/w = 1e-8 (1.3e-11 at 1e-6). Fix: series "
     "x/2 - x^2/6 + x^3/24 for small x, or (x + expm1(-x))/x evaluated stably. Physically h/w << 1 "
     "is unusual for transformer windings, so the defect is numerical, not practical."),
    ("xfmr.dowell_foil_ac_factor", [1e-3, 1, 1], ("err", "NONFINITE"), f(dowell(Fr(1e-3), 1)),
     "transformer_winding.rs dowell_foil_ac_factor: the series branch is used only for x < 1e-3; for "
     "1e-3 <= x <~ 2e-3 the direct form x (sinh2x + sin2x)/(cosh2x - cos2x) divides by a difference "
     "cosh - cos ~ 4x^2 computed from two numbers near 1 (absolute error ~1e-16, relative ~1e-11), the "
     "result rounds below 1.0 and the factor >= 1 check reports NONFINITE for a valid input. Also "
     "[0.00137, 1, 1] and [0.00174, 1, 1] fail."),
    ("xfmr.dowell_foil_ac_factor", [0.00248, 1, 2], ("ok", 1.0000000000196205), f(dowell(Fr(0.00248), 2)),
     "same cancellation where the result is >= 1: absolute error 3.6e-12 (true excess over 1 is 1.6e-11, "
     "so F - 1 is 23% wrong); errors above 1e-13 persist up to x ~ 0.01. Fix: extend the series branch "
     "(more terms) to x < ~0.5, or rewrite with sinh/sin expansions free of cancellation."),
]
