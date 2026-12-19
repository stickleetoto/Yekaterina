"""Theme: thermodynamics, fluids and chemistry (thermo.* 40, fluid.* 35,
chem.* 26 visible ops).

Declared in src/registry.rs (thermo.heat .. thermo.fourier_number,
fluid.density .. fluid.compressibility, chem.beer_lambert .. chem.volume_percent);
argument meanings from V15_SUMMARIES in src/registry_v15.rs (V15_SIGNATURES has
no overlay for these families). Implemented in src/thermodynamics.rs,
src/fluids.rs and src/chemistry.rs; the only extra layer is the v1.5
non-negative guard table in src/guards_v15.rs, which runs BEFORE arity and
type checks. Six chem ops are hidden duplicates (V15_HIDDEN) and are not
covered: chem.ideal_gas_pressure/_volume/_moles/_temperature
(-> thermo.ideal_gas_*), chem.density (-> fluid.density),
chem.specific_gravity (-> fluid.specific_gravity).

References, never copied from the engine: every formula is evaluated with
mpmath at 50 digits on the exact binary value of each input (M below), so each
expected double is the correctly rounded true value of the physical
definition. Tolerances are a few ulps (rel 1e-15) for pure products and
quotients; sums with cancellation (Bernoulli, temperature offsets, 1 + a dT,
1 - Tc/Th, calorimetric mixing, pH + pOH = 14) get an ABSOLUTE tolerance of
a few ulps of the largest term, which is the best a double evaluation can do.

Constants (SI 2019, exact defining constants h, c, k, N_A):
- R = N_A k = 8.31446261815324 J/(mol K) EXACT. thermo.*, fluid.ideal_gas_density
  and chem.osmotic_pressure all use 8.31446261815324 - correct.
- N_A = 6.02214076e23 /mol EXACT (chem.particles_from_moles / moles_from_particles).
- sigma = 2 pi^5 k^4 / (15 h^3 c^2) = 5.670374419184429...e-8 W m^-2 K^-4. The
  engine uses the CODATA 2018 quoted 10-digit 5.670374419e-8 (rel -3.3e-11).
- Wien b = h c / (k x5), x5 = 5 (1 - e^-x5) = 4.965114231744276..., so
  b = 2.897771955185172...e-3 m K. The engine uses 2.897771955e-3
  (rel -6.4e-11). Both truncations are KNOWN_DEFECTS (low severity); the four
  radiation ops are checked at rel 1e-10 here.
- pKw = 14 exactly (chem.ph_from_poh / poh_from_ph), declared "at 25 C"
  (IUPAC value at 25 C is 13.995; the textbook 14 is a declared convention).

Units / conventions found:
- Temperatures that enter a physical law are KELVIN (radiation, stefan_flux,
  wien_peak, carnot_*, ideal gas, isothermal_work, entropy_isothermal,
  fluid.ideal_gas_density, chem.osmotic_pressure); nothing converts from C.
  delta_t arguments are differences (K or C alike) and may be negative;
  mix_temperature is affine-invariant (any scale).
- Negative kelvin is DOMAIN everywhere a kelvin temperature is taken.
  Absolute zero: ACCEPTED where T multiplies (ideal_gas_pressure/volume give 0,
  stefan_flux/blackbody give 0, radiation, carnot cold side 0 -> efficiency 1,
  osmotic_pressure 0); DOMAIN where T divides (ideal_gas_moles,
  entropy_isothermal, wien_peak, fluid.ideal_gas_density, carnot hot side) and
  for isothermal_work (T must be > 0 even though it multiplies).
- Pressure in Pa, volume in m^3, amount in mol, molar mass in kg/mol for
  fluid.ideal_gas_density but g/mol for chem.* (mass in grams); molarity in
  mol/L for chem.molarity / moles_from_molarity / normality, but
  chem.osmotic_pressure documents molarity in mol/m^3 so Pi is in Pa (passing
  mol/L yields kPa) - code and summary agree.
- Temperature scale conversions: C -> K is C + 273.15, R = F + 459.67,
  R = (C + 273.15) * 9/5, C = R * 5/9 - 273.15; below absolute zero is DOMAIN
  (-273.15 C, -459.67 F, 0 R, 0 K are accepted and map to exactly 0).
- No regime classification exists: fluid.reynolds returns the number only
  (no laminar/turbulent boundary 2000/2300 in any op); fluid.darcy_* take the
  Darcy friction factor as INPUT. No Colebrook, LMTD, Moody or molar-mass /
  chemical-formula op exists in these families, so formula strings
  ("H2O", "CuSO4*5H2O", "CuSO4.5H2O") are simply TYPE. Here the Colebrook
  factor is solved with mpmath only to feed realistic f into the darcy ops,
  and molar masses come from IUPAC CIAAW 2021 abridged standard atomic
  weights (H 1.008, C 12.011, N 14.007, O 15.999, Na 22.990, S 32.06,
  Cl 35.45, K 39.098, Ca 40.078, Cr 51.996, Cu 63.546) used as INPUTS.
- Signed quantities accepted: velocity (flow_rate, reynolds, dynamic_pressure,
  bernoulli), heat, delta_t, pH (any real, 10^-pH), latent heat L in
  thermo.latent_heat (but mass_from_latent needs L > 0).
- Error codes: wrong arity ARG, non-number (string, bool, null) TYPE, domain
  DOMAIN, division by an exact zero DIV0 only in thermo.specific_heat (dT = 0),
  thermo.mix_temperature (m1 c1 + m2 c2 = 0) and fluid.area (v = 0); an
  overflowed result NONFINITE (finite check on the output; inf never reaches
  JSON). Guarded positions of src/guards_v15.rs (fluid.flow_rate[0],
  fluid.density[0], fluid.specific_gravity[0], fluid.dynamic_pressure[0],
  fluid.reynolds[0,2]) give DOMAIN for a negative number even when the arity
  is wrong (guard runs first).

Unguarded negative physical magnitudes (accepted, formula applied): lengths,
areas, volumes, densities, viscosities and moduli in thermo.linear/area/
volume_expansion, final_length/volume, thermal_stress, mix_temperature masses,
fluid.specific_weight, hydrostatic_pressure, buoyant_force, mass_flow,
dynamic_viscosity, bernoulli density, stokes_drag, pump_power, weber,
power_hydraulic, chem.dilution_c2/v2 (c1, v1), chem.moles_from_mass (mass).
Only the clearest inconsistencies are KNOWN_DEFECTS; the rest is recorded
here as the observed contract and not pinned in CASES.

FIXED_IN_V2_8 (end of file; fixed in v2.8): truncated sigma and Wien b; fourier_number DOMAIN
for a valid tiny L (L*L underflow); celsius/rankine conversions overflowing in
an intermediate product; radiation NaN for equal huge temperatures;
orifice_flow accepting g < 0 and h < 0 together (sqrt of their product) and
returning NONFINITE (NaN) instead of DOMAIN for h < 0, where
torricelli_velocity is DOMAIN; terminal_velocity_stokes hiding a negative
radius through r^2; fluid.area returning a negative area; thermal_resistance
accepting a negative thickness that conduction refuses; moles_from_mass
accepting a negative mass that mass_from_moles refuses.
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

import mpmath

mpmath.mp.dps = 50
mp = mpmath.mpf


def M(x):
    """Exact value of a double / int / Fraction as an mpmath number."""
    q = Fr(x)
    return mp(q.numerator) / q.denominator


# --- exact SI constants ----------------------------------------------------
H_PLANCK = M(Fr("6.62607015e-34"))
C_LIGHT = M(299792458)
K_B = M(Fr("1.380649e-23"))
N_A = M(Fr("6.02214076e23"))
assert Fr("6.02214076e23") * Fr("1.380649e-23") == Fr("8.31446261815324")
R_GAS = M(Fr("8.31446261815324"))                   # N_A k, exact
SIGMA = 2 * mpmath.pi ** 5 * K_B ** 4 / (15 * H_PLANCK ** 3 * C_LIGHT ** 2)
X5 = mpmath.findroot(lambda x: x - 5 * (1 - mpmath.exp(-x)), 4.965)
WIEN_B = H_PLANCK * C_LIGHT / (K_B * X5)
PI = mpmath.pi
EPS = 2.220446049250313e-16

# IUPAC CIAAW 2021 abridged standard atomic weights (inputs only)
AW = {"H": Fr("1.008"), "C": Fr("12.011"), "N": Fr("14.007"), "O": Fr("15.999"),
      "Na": Fr("22.990"), "S": Fr("32.06"), "Cl": Fr("35.45"), "K": Fr("39.098"),
      "Ca": Fr("40.078"), "Cr": Fr("51.996"), "Cu": Fr("63.546")}


def mm(*parts):
    """Molar mass (g/mol) as an exact Fraction from (element, count) pairs."""
    return sum((AW[e] * n for e, n in parts), Fr(0))


MM_H2 = mm(("H", 2))
MM_O2 = mm(("O", 2))
MM_H2O = mm(("H", 2), ("O", 1))                     # 18.015
MM_NACL = mm(("Na", 1), ("Cl", 1))                  # 58.44
MM_H2SO4 = mm(("H", 2), ("S", 1), ("O", 4))         # 98.072
MM_CACO3 = mm(("Ca", 1), ("C", 1), ("O", 3))        # 100.086
MM_HCL = mm(("H", 1), ("Cl", 1))                    # 36.458
MM_K2CR2O7 = mm(("K", 2), ("Cr", 2), ("O", 7))      # 294.181
MM_CUSO4_5H2O = mm(("Cu", 1), ("S", 1), ("O", 4)) + 5 * MM_H2O   # 249.677
assert MM_H2O == Fr("18.015") and MM_CUSO4_5H2O == Fr("249.677")


def colebrook(re, rel_rough):
    """Darcy friction factor from Colebrook-White, solved to 50 digits."""
    re, e = mp(re), mp(rel_rough)
    g = lambda x: x + 2 * mpmath.log10(e / mp("3.7") + mp("2.51") * x / re)   # x = 1/sqrt(f)
    x = mpmath.findroot(g, 7)
    return 1 / x ** 2


F_TURB = float(colebrook(1e5, 1e-4))     # ~0.0185, smooth-ish steel pipe
F_LAM = 64 / 2000                        # laminar f = 64/Re at Re = 2000


def rel(x, r=1e-15):
    return r * abs(x)


CASES = []
ERRORS = []


def add(op, args, f, tol=None):
    """Append a case: expected = f(*exact args) rounded once to a double."""
    want = f(*[M(a) for a in args])
    want = float(want)
    if tol is None:
        tol = rel(want)
    elif callable(tol):
        tol = tol(*[float(a) for a in args])
    CASES.append((op, args, want, tol))


def arity_type(op, n):
    """ARG for one too few / one too many, TYPE for a string, bool and null."""
    good = [1.0] * n
    ERRORS.append((op, good[:-1], "ARG"))
    ERRORS.append((op, good + [1.0], "ARG"))
    for bad in ("1", True, None):
        ERRORS.append((op, [bad] + good[1:], "TYPE"))


# ===========================================================================
# thermo.*  (src/thermodynamics.rs)
# ===========================================================================
T = "thermo."
ARITY = {}

def thermo(name, n, f, rows, tol=None):
    ARITY[T + name] = n
    for args in rows:
        add(T + name, args, f, tol)


thermo("heat", 3, lambda m, c, d: m * c * d,
       [[2, 4184, 10], [0.5, 897, -20], [0, 4184, 5], [1e3, 1e2, 1e-3], [0.25, 385, 0.1]])
thermo("specific_heat", 3, lambda q, m, d: q / (m * d),
       [[83680, 2, 10], [-8970, 0.5, -20], [1, 3, 7], [100, 0.1, 0.3]])
thermo("heat_capacity", 2, lambda m, c: m * c, [[2, 4184], [0.25, 385], [0, 1], [0.1, 0.3]])
thermo("delta_t", 3, lambda q, m, c: q / (m * c),
       [[83680, 2, 4184], [-1000, 0.3, 897], [1, 1, 3], [0, 1, 1]])
thermo("latent_heat", 2, lambda m, L: m * L, [[2, 334000], [0.1, 2.26e6], [0, 1], [0.3, -334000]])
thermo("mass_from_latent", 2, lambda q, L: q / L, [[668000, 334000], [1e6, 2.26e6], [1, 3], [0, 5]])
thermo("conduction", 4, lambda k, a, d, x: k * a * d / x,
       [[0.8, 10, 25, 0.2], [205, 0.01, 100, 0.5], [0.04, 3, -15, 0.1], [0, 1, 1, 1]])
thermo("thermal_resistance", 3, lambda x, k, a: x / (k * a),
       [[0.2, 0.8, 10], [0.05, 0.04, 2], [1, 3, 7], [0, 1, 1]])
thermo("convection", 3, lambda h, a, d: h * a * d, [[25, 2, 40], [10, 0.5, -30], [1e3, 1e-3, 0.7]])

RAD = 1e-10   # engine sigma / b are 10-digit truncations (KNOWN_DEFECTS)
thermo("radiation", 4, lambda e, a, t, s: e * SIGMA * a * (t ** 4 - s ** 4),
       [[0.9, 2, 400, 300], [1, 1, 300, 300], [0.5, 0.1, 273.15, 1000], [0, 1, 500, 0], [1, 1, 0, 0],
        [0.95, 1.5, 1200, 0]],
       tol=lambda e, a, t, s: RAD * abs(e * 5.67e-8 * a * (t ** 4 - s ** 4)) + 1e-15 * e * 5.68e-8 * a * (t ** 4 + s ** 4))
thermo("stefan_flux", 2, lambda e, t: e * SIGMA * t ** 4, [[1, 5778], [0.9, 300], [0.5, 0], [1, 1]],
       tol=lambda e, t: RAD * e * 5.68e-8 * t ** 4)
thermo("wien_peak", 1, lambda t: WIEN_B / t, [[5778], [300], [2.725], [1e6]], tol=lambda t: RAD * 2.9e-3 / t)
thermo("blackbody_power", 2, lambda a, t: SIGMA * a * t ** 4, [[1, 5778], [2, 300], [0, 1000], [0.01, 1]],
       tol=lambda a, t: RAD * 5.68e-8 * a * t ** 4)

thermo("carnot_efficiency", 2, lambda h, c: 1 - c / h,
       [[500, 300], [373.15, 273.15], [300, 0], [300, 300], [1000, 999]],
       tol=lambda h, c: 2 * EPS * (1 + c / h))
thermo("carnot_cop_refrigerator", 2, lambda h, c: c / (h - c),
       [[300, 250], [308.15, 268.15], [1000, 1], [300, 0]],
       tol=lambda h, c: 4 * EPS * (c / (h - c)) * (1 + h / (h - c)))
thermo("carnot_cop_heatpump", 2, lambda h, c: h / (h - c),
       [[300, 250], [293.15, 273.15], [1000, 1], [300, 0]],
       tol=lambda h, c: 4 * EPS * (h / (h - c)) * (1 + h / (h - c)))

thermo("ideal_gas_pressure", 3, lambda n, t, v: n * R_GAS * t / v,
       [[1, 273.15, 0.022413969545014137], [2, 300, 0.05], [0, 300, 1], [1, 0, 1], [1e-3, 77, 1e-6]])
thermo("ideal_gas_volume", 3, lambda n, t, p: n * R_GAS * t / p,
       [[1, 273.15, 101325], [1, 273.15, 100000], [0.5, 350, 2e5], [3, 0, 1e5]])
thermo("ideal_gas_moles", 3, lambda p, v, t: p * v / (R_GAS * t),
       [[101325, 0.0224, 273.15], [2e5, 0.01, 300], [0, 1, 300], [101325, 0.022413969545014137, 273.15]])
thermo("ideal_gas_temp", 3, lambda p, v, n: p * v / (n * R_GAS),
       [[101325, 0.022413969545014137, 1], [1e5, 1, 40], [0, 1, 1], [2e5, 0.01, 0.8]])
thermo("isothermal_work", 4, lambda n, t, a, b: n * R_GAS * t * mpmath.log(b / a),
       [[1, 300, 1, 2], [2, 273.15, 0.02, 0.01], [1, 300, 1, 1], [0.5, 400, 1e-3, 1e-2]],
       tol=lambda n, t, a, b: 1e-15 * abs(n * 8.3145 * t * math.log(b / a)) + 2 * EPS * n * 8.3145 * t)
thermo("entropy_isothermal", 2, lambda q, t: q / t, [[1000, 300], [-500, 273.15], [0, 1], [1, 3]])
thermo("entropy_ideal_gas_volume", 3, lambda n, a, b: n * R_GAS * mpmath.log(b / a),
       [[1, 1, 2], [2, 0.05, 0.01], [1, 3, 3], [0.1, 1, 10]],
       tol=lambda n, a, b: 1e-15 * abs(n * 8.3145 * math.log(b / a)) + 2 * EPS * n * 8.3145)
thermo("linear_expansion", 3, lambda a, L, d: a * L * d, [[1.2e-5, 10, 50], [2.3e-5, 2, -40], [0, 5, 100]])
thermo("area_expansion", 3, lambda a, A, d: 2 * a * A * d, [[1.2e-5, 4, 50], [2.3e-5, 0.5, -30], [1e-6, 1, 1]])
thermo("volume_expansion", 3, lambda b, V, d: b * V * d, [[2.07e-4, 1, 20], [3.6e-5, 0.002, -10], [1e-3, 1e3, 0]])
thermo("final_length", 3, lambda L, a, d: L * (1 + a * d),
       [[10, 1.2e-5, 50], [2, 2.3e-5, -40], [1, 0, 100], [0.3, 1e-5, 7]],
       tol=lambda L, a, d: 2 * EPS * abs(L) * (1 + abs(a * d)))
thermo("final_volume", 3, lambda V, b, d: V * (1 + b * d),
       [[1, 2.07e-4, 20], [0.002, 3.6e-5, -10], [5, 1e-3, 0], [0.7, 1e-4, 3]],
       tol=lambda V, b, d: 2 * EPS * abs(V) * (1 + abs(b * d)))
thermo("thermal_stress", 3, lambda E, a, d: E * a * d, [[200e9, 1.2e-5, 50], [70e9, 2.3e-5, -30], [1, 1, 0]])
thermo("mix_temperature", 6, lambda m1, c1, t1, m2, c2, t2: (m1 * c1 * t1 + m2 * c2 * t2) / (m1 * c1 + m2 * c2),
       [[1, 4184, 80, 2, 4184, 20], [0.5, 897, 200, 1, 4184, 20], [1, 1, 10, 0, 5, 99],
        [2, 385, 373.15, 1, 4184, 293.15], [1, 1, -10, 1, 1, 10]],
       tol=lambda m1, c1, t1, m2, c2, t2: 4 * EPS * (abs(m1 * c1 * t1) + abs(m2 * c2 * t2)) / (m1 * c1 + m2 * c2))
thermo("heat_flux", 2, lambda q, a: q / a, [[500, 2], [-30, 0.1], [0, 1], [1, 3]])
thermo("u_value", 1, lambda r: 1 / r, [[0.25], [4], [3], [1e-300]])

OFS = lambda off, k=1: (lambda x: 2 * EPS * (abs(x) * k + off) + 2 * EPS * abs(x * k - off))
thermo("fahrenheit_to_rankine", 1, lambda f: f + M(Fr("459.67")), [[32], [-459.67], [212], [98.6], [1e6]],
       tol=OFS(459.67))
thermo("rankine_to_fahrenheit", 1, lambda r: r - M(Fr("459.67")), [[491.67], [0], [671.67], [1e6]],
       tol=OFS(459.67))
thermo("celsius_to_rankine", 1, lambda c: (c + M(Fr("273.15"))) * 9 / 5, [[0], [100], [-273.15], [25], [1e6]],
       tol=lambda c: 4 * EPS * 1.8 * (abs(c) + 273.15))
thermo("rankine_to_celsius", 1, lambda r: r * 5 / 9 - M(Fr("273.15")), [[491.67], [0], [671.67], [1e6]],
       tol=lambda r: 4 * EPS * (abs(r) * 5 / 9 + 273.15))
thermo("kelvin_to_celsius", 1, lambda k: k - M(Fr("273.15")), [[273.15], [0], [300], [373.15], [1e6]],
       tol=OFS(273.15))
thermo("celsius_to_kelvin", 1, lambda c: c + M(Fr("273.15")), [[0], [-273.15], [25], [1e6], [-40]],
       tol=OFS(273.15))
thermo("thermal_diffusivity", 3, lambda k, r, c: k / (r * c), [[0.6, 1000, 4184], [205, 2700, 897], [0, 1, 1]])
thermo("fourier_number", 3, lambda a, t, L: a * t / L ** 2,
       [[1.43e-7, 600, 0.01], [8.4e-5, 60, 0.05], [0, 5, 1], [1e-5, 3600, 0.3]])

# thermo errors ---------------------------------------------------------------
for op, n in ARITY.items():
    arity_type(op, n)
ERRORS += [
    (T + "heat", [-1, 4184, 10], "DOMAIN"), (T + "heat", [1, -1, 10], "DOMAIN"),
    (T + "heat", [1e200, 1e200, 1e10], "NONFINITE"),
    (T + "specific_heat", [1, 0, 1], "DOMAIN"), (T + "specific_heat", [1, -1, 1], "DOMAIN"),
    (T + "specific_heat", [1, 1, 0], "DIV0"),
    (T + "heat_capacity", [-1, 1], "DOMAIN"), (T + "heat_capacity", [1, -1], "DOMAIN"),
    (T + "delta_t", [1, 0, 1], "DOMAIN"), (T + "delta_t", [1, 1, 0], "DOMAIN"), (T + "delta_t", [1, 1, -2], "DOMAIN"),
    (T + "latent_heat", [-1, 334000], "DOMAIN"),
    (T + "mass_from_latent", [1, 0], "DOMAIN"), (T + "mass_from_latent", [1, -334000], "DOMAIN"),
    (T + "conduction", [-1, 1, 1, 1], "DOMAIN"), (T + "conduction", [1, -1, 1, 1], "DOMAIN"),
    (T + "conduction", [1, 1, 1, 0], "DOMAIN"), (T + "conduction", [1, 1, 1, -0.1], "DOMAIN"),
    (T + "thermal_resistance", [1, 0, 1], "DOMAIN"), (T + "thermal_resistance", [1, 1, 0], "DOMAIN"),
    (T + "convection", [-1, 1, 1], "DOMAIN"), (T + "convection", [1, -1, 1], "DOMAIN"),
    (T + "radiation", [1.1, 1, 300, 200], "DOMAIN"), (T + "radiation", [-0.1, 1, 300, 200], "DOMAIN"),
    (T + "radiation", [0.5, -1, 300, 200], "DOMAIN"), (T + "radiation", [0.5, 1, -1, 0], "DOMAIN"),
    (T + "radiation", [0.5, 1, 300, -1], "DOMAIN"),
    (T + "stefan_flux", [1.01, 300], "DOMAIN"), (T + "stefan_flux", [1, -1], "DOMAIN"),
    (T + "stefan_flux", [1, 1e80], "NONFINITE"),
    (T + "wien_peak", [0], "DOMAIN"), (T + "wien_peak", [-5], "DOMAIN"),
    (T + "carnot_efficiency", [300, 400], "DOMAIN"), (T + "carnot_efficiency", [300, -1], "DOMAIN"),
    (T + "carnot_efficiency", [0, 0], "DOMAIN"), (T + "carnot_efficiency", [-1, -2], "DOMAIN"),
    (T + "carnot_cop_refrigerator", [300, 300], "DOMAIN"), (T + "carnot_cop_refrigerator", [300, 400], "DOMAIN"),
    (T + "carnot_cop_refrigerator", [300, -1], "DOMAIN"),
    (T + "carnot_cop_heatpump", [300, 300], "DOMAIN"), (T + "carnot_cop_heatpump", [300, 400], "DOMAIN"),
    (T + "carnot_cop_heatpump", [300, -1], "DOMAIN"),
    (T + "ideal_gas_pressure", [1, -1, 1], "DOMAIN"), (T + "ideal_gas_pressure", [-1, 300, 1], "DOMAIN"),
    (T + "ideal_gas_pressure", [1, 300, 0], "DOMAIN"),
    (T + "ideal_gas_volume", [1, 300, 0], "DOMAIN"), (T + "ideal_gas_volume", [1, -5, 1e5], "DOMAIN"),
    (T + "ideal_gas_moles", [1, 1, 0], "DOMAIN"), (T + "ideal_gas_moles", [1, 1, -1], "DOMAIN"),
    (T + "ideal_gas_moles", [-1, 1, 300], "DOMAIN"), (T + "ideal_gas_moles", [1, -1, 300], "DOMAIN"),
    (T + "ideal_gas_temp", [1, 1, 0], "DOMAIN"), (T + "ideal_gas_temp", [-1, 1, 1], "DOMAIN"),
    (T + "isothermal_work", [1, 0, 1, 2], "DOMAIN"), (T + "isothermal_work", [1, 300, 0, 1], "DOMAIN"),
    (T + "isothermal_work", [1, 300, 1, 0], "DOMAIN"), (T + "isothermal_work", [-1, 300, 1, 2], "DOMAIN"),
    (T + "entropy_isothermal", [1, 0], "DOMAIN"), (T + "entropy_isothermal", [1, -273], "DOMAIN"),
    (T + "entropy_ideal_gas_volume", [1, 0, 1], "DOMAIN"), (T + "entropy_ideal_gas_volume", [1, 1, -1], "DOMAIN"),
    (T + "entropy_ideal_gas_volume", [-1, 1, 2], "DOMAIN"),
    (T + "thermal_stress", [1e200, 1e200, 1e10], "NONFINITE"),
    (T + "mix_temperature", [1, 1, 1, -1, 1, 2], "DIV0"), (T + "mix_temperature", [0, 1, 1, 0, 1, 1], "DIV0"),
    (T + "blackbody_power", [-1, 1], "DOMAIN"), (T + "blackbody_power", [1, -1], "DOMAIN"),
    (T + "blackbody_power", [1, 1e80], "NONFINITE"),
    (T + "heat_flux", [1, 0], "DOMAIN"), (T + "heat_flux", [1, -1], "DOMAIN"),
    (T + "u_value", [0], "DOMAIN"), (T + "u_value", [-1], "DOMAIN"), (T + "u_value", [1e-310], "NONFINITE"),
    (T + "fahrenheit_to_rankine", [-459.68], "DOMAIN"), (T + "rankine_to_fahrenheit", [-1e-9], "DOMAIN"),
    (T + "celsius_to_rankine", [-273.16], "DOMAIN"), (T + "rankine_to_celsius", [-0.1], "DOMAIN"),
    (T + "kelvin_to_celsius", [-1e-9], "DOMAIN"), (T + "celsius_to_kelvin", [-273.16], "DOMAIN"),
    (T + "celsius_to_rankine", [1e308], "NONFINITE"),       # true 1.8e308 > DBL_MAX
    (T + "thermal_diffusivity", [-1, 1, 1], "DOMAIN"), (T + "thermal_diffusivity", [1, 0, 1], "DOMAIN"),
    (T + "thermal_diffusivity", [1, 1, 0], "DOMAIN"),
    (T + "fourier_number", [-1, 1, 1], "DOMAIN"), (T + "fourier_number", [1, -1, 1], "DOMAIN"),
    (T + "fourier_number", [1, 1, 0], "DOMAIN"),
    (T + "nonexistent", [1], "OP"),
]

# ===========================================================================
# fluid.*  (src/fluids.rs)
# ===========================================================================
Fl = "fluid."
G0 = 9.80665


def fluid(name, n, f, rows, tol=None):
    ARITY[Fl + name] = n
    for args in rows:
        add(Fl + name, args, f, tol)


fluid("density", 2, lambda m, v: m / v, [[1000, 1], [0.5, 2e-4], [0, 1], [7.85, 0.001]])
fluid("specific_weight", 2, lambda r, g: r * g, [[1000, G0], [1.225, 9.81], [0, 9.8]])
fluid("pressure_head", 3, lambda p, r, g: p / (r * g), [[101325, 1000, G0], [2e5, 850, 9.81], [0, 1000, 9.81]])
fluid("hydrostatic_pressure", 3, lambda r, g, h: r * g * h,
      [[1000, G0, 10], [1025, 9.81, 4000], [13595.1, G0, 0.76], [1000, 9.81, 0]])
fluid("buoyant_force", 3, lambda r, g, v: r * g * v, [[1000, 9.81, 0.002], [1.225, 9.81, 1000], [0, 9.81, 1]])
fluid("flow_rate", 2, lambda a, v: a * v, [[0.0314, 2], [1e-4, 0.5], [2, -3], [0, 5]])
fluid("velocity", 2, lambda q, a: q / a, [[0.0628, 0.0314], [1e-3, 1e-4], [-1, 2], [0, 1]])
fluid("area", 2, lambda q, v: q / v, [[0.0628, 2], [1e-3, 10], [0, 5]])
fluid("mass_flow", 2, lambda r, q: r * q, [[1000, 0.01], [1.2, 3], [0, 1]])
fluid("reynolds", 4, lambda r, v, L, mu: r * v * L / mu,
      [[998.2, 1.5, 0.05, 1.002e-3], [1.204, 10, 1, 1.825e-5], [1000, 0, 1, 1e-3], [1000, -2, 0.1, 1e-3]])
fluid("kinematic_viscosity", 2, lambda mu, r: mu / r, [[1.002e-3, 998.2], [1.825e-5, 1.204], [0, 1]])
fluid("dynamic_viscosity", 2, lambda nu, r: nu * r, [[1.004e-6, 998.2], [1.516e-5, 1.204], [0, 1]])
fluid("dynamic_pressure", 2, lambda r, v: r * v * v / 2, [[1.225, 50], [1000, 3], [1000, -3], [0, 10]])
fluid("bernoulli_pressure2", 7,
      lambda p, r, v1, v2, g, z1, z2: p + r * (v1 ** 2 - v2 ** 2) / 2 + r * g * (z1 - z2),
      [[2e5, 1000, 2, 4, 9.81, 0, 5], [101325, 1.225, 10, 30, 9.81, 0, 0], [1e5, 1000, 3, 3, 9.81, 2, 2],
       [3e5, 998.2, 1.5, 6, G0, 10, 0]],
      tol=lambda p, r, v1, v2, g, z1, z2: 4 * EPS * (abs(p) + r * (v1 * v1 + v2 * v2) / 2 + r * g * (abs(z1) + abs(z2))))
fluid("torricelli_velocity", 2, lambda g, h: mpmath.sqrt(2 * g * h), [[9.81, 5], [G0, 0.5], [9.81, 0], [0, 5]])
fluid("continuity_velocity2", 3, lambda a1, v1, a2: a1 * v1 / a2,
      [[0.01, 2, 0.005], [0.0314, 1.5, 0.00785], [1, 0, 3], [1, -2, 3]])
fluid("pipe_area", 1, lambda d: PI * d * d / 4, [[0.1], [0.0254], [0], [2]])
fluid("hydraulic_diameter_rect", 2, lambda w, h: 2 * w * h / (w + h), [[0.2, 0.1], [1, 1], [0.5, 0], [3, 7]])
fluid("darcy_loss", 5, lambda f, L, D, v, g: f * L / D * v * v / (2 * g),
      [[F_TURB, 100, 0.1, 2, 9.81], [F_LAM, 10, 0.02, 0.1, G0], [0.02, 50, 0.05, 0, 9.81]])
fluid("darcy_pressure_drop", 5, lambda f, L, D, r, v: f * L / D * r * v * v / 2,
      [[F_TURB, 100, 0.1, 998.2, 2], [F_LAM, 10, 0.02, 1000, 0.1], [0.02, 1, 1, 1000, -2]])
fluid("power_hydraulic", 2, lambda p, q: p * q, [[2e5, 0.01], [1e6, 1e-4], [0, 5]])
fluid("pump_power", 5, lambda r, g, q, h, e: r * g * q * h / e,
      [[1000, 9.81, 0.05, 30, 0.75], [998.2, G0, 0.01, 10, 1], [850, 9.81, 0, 20, 0.6]])
fluid("weber", 4, lambda r, v, L, s: r * v * v * L / s,
      [[1000, 2, 1e-3, 0.0728], [1.225, 30, 0.002, 0.0728], [1000, 0, 1, 0.07]])
fluid("froude", 3, lambda v, g, L: v / mpmath.sqrt(g * L), [[2, 9.81, 1], [5, G0, 3.5], [0, 9.81, 1]])
fluid("mach", 2, lambda v, c: v / c, [[340.29, 340.29], [250, 343], [0, 343], [686, 343]])
fluid("capillary_rise", 5, lambda s, th, r, g, a: 2 * s * mpmath.cos(th) / (r * g * a),
      [[0.0728, 0, 1000, 9.81, 1e-3], [0.0728, 0.35, 998.2, 9.81, 5e-4], [0.485, 2.443, 13534, 9.81, 1e-3]])
CASES.append((Fl + "capillary_rise", [0.07, math.pi / 2, 1000, 9.81, 1e-3],
               float(2 * M(0.07) * mpmath.cos(M(math.pi / 2)) / (M(1000) * M(9.81) * M(1e-3))), 1e-30))
fluid("stokes_drag", 3, lambda mu, r, v: 6 * PI * mu * r * v,
      [[1.002e-3, 1e-4, 0.01], [1.81e-5, 5e-6, 0.2], [1e-3, 1e-3, 0]])
fluid("terminal_velocity_stokes", 5, lambda r, rp, rf, g, mu: 2 * r * r * (rp - rf) * g / (9 * mu),
      [[1e-4, 2650, 1000, 9.81, 1.002e-3], [5e-6, 1000, 1.225, 9.81, 1.81e-5], [1e-4, 800, 1000, 9.81, 1e-3],
       [1e-4, 1000, 1000, 9.81, 1e-3]])
fluid("poiseuille_flow", 4, lambda dp, r, mu, L: PI * r ** 4 * dp / (8 * mu * L),
      [[1000, 0.001, 1e-3, 1], [100, 0.005, 3.5e-3, 0.1], [0, 0.01, 1e-3, 1]])
fluid("poiseuille_resistance", 3, lambda mu, L, r: 8 * mu * L / (PI * r ** 4),
      [[1e-3, 1, 0.001], [3.5e-3, 0.1, 0.005], [0, 1, 1]])
fluid("ideal_gas_density", 3, lambda p, m, t: p * m / (R_GAS * t),
      [[101325, 0.0289647, 288.15], [1e5, 0.032, 300], [0, 0.028, 300], [101325, 0.004002602, 273.15]])
fluid("bulk_velocity", 3, lambda md, r, a: md / (r * a), [[10, 1000, 0.01], [0.5, 1.2, 0.2], [0, 1000, 1]])
fluid("orifice_flow", 4, lambda cd, a, g, h: cd * a * mpmath.sqrt(2 * g * h),
      [[0.61, 0.002, 9.81, 3], [0.98, 1e-4, G0, 0.5], [0.6, 0.01, 9.81, 0]])
fluid("specific_gravity", 2, lambda r, ref: r / ref, [[13595.1, 999.97], [850, 1000], [0, 1000]])
fluid("compressibility", 1, lambda k: 1 / k, [[2.2e9], [1.42e5], [1], [3]])

for op in [o for o in ARITY if o.startswith(Fl)]:
    arity_type(op, ARITY[op])
ERRORS += [
    (Fl + "density", [-1, 1], "DOMAIN"), (Fl + "density", [1, 0], "DOMAIN"), (Fl + "density", [1, -1], "DOMAIN"),
    (Fl + "specific_weight", [1e200, 1e200], "NONFINITE"),
    (Fl + "pressure_head", [1, 0, 9.81], "DOMAIN"), (Fl + "pressure_head", [1, 1000, 0], "DOMAIN"),
    (Fl + "hydrostatic_pressure", [1e300, 1e10, 1], "NONFINITE"),
    (Fl + "flow_rate", [-2, 3], "DOMAIN"),
    (Fl + "flow_rate", [-2], "DOMAIN"),                     # v1.5 guard runs before the arity check
    (Fl + "velocity", [1, 0], "DOMAIN"), (Fl + "velocity", [1, -1], "DOMAIN"),
    (Fl + "area", [1, 0], "DIV0"),
    (Fl + "reynolds", [-1, 1, 1, 1], "DOMAIN"), (Fl + "reynolds", [1, 1, -1, 1], "DOMAIN"),
    (Fl + "reynolds", [1, 1, 1, 0], "DOMAIN"),
    (Fl + "kinematic_viscosity", [1, 0], "DOMAIN"),
    (Fl + "dynamic_pressure", [-1, 2], "DOMAIN"), (Fl + "dynamic_pressure", [1, 1e200], "NONFINITE"),
    (Fl + "torricelli_velocity", [-9.81, 1], "DOMAIN"), (Fl + "torricelli_velocity", [9.81, -1], "DOMAIN"),
    (Fl + "torricelli_velocity", [-9.81, -1], "DOMAIN"),
    (Fl + "continuity_velocity2", [1, 1, 0], "DOMAIN"),
    (Fl + "pipe_area", [-0.1], "DOMAIN"), (Fl + "pipe_area", [1e200], "NONFINITE"),
    (Fl + "hydraulic_diameter_rect", [0, 0], "DOMAIN"), (Fl + "hydraulic_diameter_rect", [-1, 2], "DOMAIN"),
    (Fl + "darcy_loss", [0.02, 1, 0, 1, 9.81], "DOMAIN"), (Fl + "darcy_loss", [0.02, 1, 1, 1, 0], "DOMAIN"),
    (Fl + "darcy_pressure_drop", [0.02, 1, 0, 1000, 1], "DOMAIN"),
    (Fl + "pump_power", [1000, 9.81, 1, 1, 0], "DOMAIN"), (Fl + "pump_power", [1000, 9.81, 1, 1, -0.5], "DOMAIN"),
    (Fl + "weber", [1, 1, 1, 0], "DOMAIN"),
    (Fl + "froude", [1, 0, 1], "DOMAIN"), (Fl + "froude", [1, 9.81, 0], "DOMAIN"),
    (Fl + "mach", [1, 0], "DOMAIN"),
    (Fl + "capillary_rise", [0.07, 0, 0, 9.81, 1e-3], "DOMAIN"), (Fl + "capillary_rise", [0.07, 0, 1000, 0, 1e-3], "DOMAIN"),
    (Fl + "capillary_rise", [0.07, 0, 1000, 9.81, 0], "DOMAIN"),
    (Fl + "stokes_drag", [1e200, 1e200, 1e200], "NONFINITE"),
    (Fl + "terminal_velocity_stokes", [1e-4, 2650, 1000, 9.81, 0], "DOMAIN"),
    (Fl + "poiseuille_flow", [1, 1, 0, 1], "DOMAIN"), (Fl + "poiseuille_flow", [1, 1, 1, 0], "DOMAIN"),
    (Fl + "poiseuille_flow", [1, 1e80, 1, 1], "NONFINITE"),     # true pi*1e320/8 overflows too
    (Fl + "poiseuille_resistance", [1, 1, 0], "DOMAIN"),
    (Fl + "ideal_gas_density", [1e5, 0.029, 0], "DOMAIN"), (Fl + "ideal_gas_density", [1e5, 0.029, -1], "DOMAIN"),
    (Fl + "bulk_velocity", [1, 0, 1], "DOMAIN"), (Fl + "bulk_velocity", [1, 1, 0], "DOMAIN"),
    (Fl + "specific_gravity", [-1, 1000], "DOMAIN"), (Fl + "specific_gravity", [1, 0], "DOMAIN"),
    (Fl + "compressibility", [0], "DOMAIN"), (Fl + "compressibility", [-1], "DOMAIN"),
]

# ===========================================================================
# chem.*  (src/chemistry.rs)
# ===========================================================================
Ch = "chem."
F14 = M(14)


def chem(name, n, f, rows, tol=None):
    ARITY[Ch + name] = n
    for args in rows:
        add(Ch + name, args, f, tol)


fl = float
chem("beer_lambert", 3, lambda e, l, c: e * l * c, [[6220, 1, 1e-4], [1.5e4, 0.5, 2e-5], [0, 1, 1]])
chem("boiling_point_elevation", 3, lambda i, k, m: i * k * m, [[1, 0.512, 1], [2, 0.512, 0.5], [3, 2.53, 0.2], [0, 1, 1]])
chem("freezing_point_depression", 3, lambda i, k, m: i * k * m, [[1, 1.86, 1], [2, 1.86, 0.25], [3, 20.0, 0.1]])
chem("dilution_c2", 3, lambda c1, v1, v2: c1 * v1 / v2, [[2, 0.05, 0.25], [12, 0.010, 1], [1, 1, 3]])
chem("dilution_v2", 3, lambda c1, v1, c2: c1 * v1 / c2, [[2, 0.05, 0.4], [12, 10, 0.1], [1, 1, 3]])
chem("equivalent_weight", 2, lambda m, n: m / n,
     [[fl(MM_H2SO4), 2], [fl(MM_CACO3), 2], [fl(MM_HCL), 1], [fl(MM_K2CR2O7), 6]])
chem("h_from_ph", 1, lambda p: mpmath.power(10, -p), [[7], [0], [2.5], [14], [-1], [12.3]])
CASES.append((Ch + "h_from_ph", [320], float(mpmath.power(10, -320)), 1e-323))   # subnormal
chem("henderson_hasselbalch", 3, lambda pk, b, a: pk + mpmath.log10(b / a),
     [[4.76, 0.1, 0.1], [4.76, 0.2, 0.1], [9.25, 0.05, 0.5], [7.2, 1, 10]],
     tol=lambda pk, b, a: 4 * EPS * (abs(pk) + abs(math.log10(b / a))) + 2 * EPS)
chem("mass_from_moles", 2, lambda n, m: n * m, [[2, fl(MM_H2O)], [0.5, fl(MM_NACL)], [0, 100], [1e-3, fl(MM_CUSO4_5H2O)]])
chem("mass_percent", 2, lambda p, t: p / t * 100, [[5, 100], [58.44, 158.44], [0, 1], [1, 3]])
chem("molality", 2, lambda n, kg: n / kg, [[0.5, 0.25], [1, 1], [0, 2], [0.3, 0.7]])
chem("molarity", 2, lambda n, L: n / L, [[0.5, 0.25], [1e-3, 0.1], [0, 1]])
chem("moles_from_mass", 2, lambda m, mmass: m / mmass,
     [[36.03, fl(MM_H2O)], [5.844, fl(MM_NACL)], [0, 18], [249.677, fl(MM_CUSO4_5H2O)]])
chem("moles_from_molarity", 2, lambda c, L: c * L, [[0.1, 0.25], [2, 1.5], [0, 3], [1, 0]])
chem("moles_from_particles", 1, lambda p: p / N_A, [[6.02214076e23], [1.204428152e24], [0], [1]])
chem("normality", 2, lambda c, n: c * n, [[0.1, 2], [1, 3], [0.5, 0]])
chem("oh_from_poh", 1, lambda p: mpmath.power(10, -p), [[7], [1], [4.25], [14]])
chem("osmotic_pressure", 3, lambda c, t, i: i * c * R_GAS * t, [[100, 298.15, 1], [150, 310.15, 2], [0, 300, 1]])
chem("particles_from_moles", 1, lambda n: n * N_A, [[1], [2.5], [0], [1e-23]])
chem("ph_from_h", 1, lambda h: -mpmath.log10(h), [[1e-7], [1], [0.01], [3.2e-4], [10]])
chem("ph_from_poh", 1, lambda p: F14 - p, [[7], [2.5], [14], [-1], [3.3]], tol=lambda p: 2 * EPS * (14 + abs(p)))
chem("poh_from_oh", 1, lambda h: -mpmath.log10(h), [[1e-7], [0.01], [2.5e-3]])
chem("poh_from_ph", 1, lambda p: F14 - p, [[7], [3], [14], [15], [8.1]], tol=lambda p: 2 * EPS * (14 + abs(p)))
chem("ppb", 2, lambda p, t: p / t * 10 ** 9, [[5e-6, 1], [2, 1e9], [0, 1], [1, 3]])
chem("ppm", 2, lambda p, t: p / t * 10 ** 6, [[0.005, 1000], [1, 1e6], [0, 5], [3, 7]])
chem("volume_percent", 2, lambda p, t: p / t * 100, [[40, 100], [12.5, 750], [0, 1]])

for op in [o for o in ARITY if o.startswith(Ch)]:
    arity_type(op, ARITY[op])
ERRORS += [
    (Ch + "moles_from_mass", [10, 0], "DOMAIN"), (Ch + "moles_from_mass", [10, -18], "DOMAIN"),
    # no formula parser: a chemical formula in place of a molar mass is TYPE
    (Ch + "moles_from_mass", [10, "H2O"], "TYPE"), (Ch + "moles_from_mass", [10, "CuSO4*5H2O"], "TYPE"),
    (Ch + "moles_from_mass", [10, "CuSO4\u00b75H2O"], "TYPE"), (Ch + "mass_from_moles", [1, "Xx2"], "TYPE"),
    (Ch + "mass_from_moles", [-1, 18], "DOMAIN"), (Ch + "mass_from_moles", [1, 0], "DOMAIN"),
    (Ch + "particles_from_moles", [-1], "DOMAIN"), (Ch + "particles_from_moles", [1e300], "NONFINITE"),
    (Ch + "moles_from_particles", [-1], "DOMAIN"),
    (Ch + "molarity", [1, 0], "DOMAIN"), (Ch + "molarity", [-1, 1], "DOMAIN"),
    (Ch + "moles_from_molarity", [-1, 1], "DOMAIN"), (Ch + "moles_from_molarity", [1, -1], "DOMAIN"),
    (Ch + "molality", [1, 0], "DOMAIN"), (Ch + "molality", [-1, 1], "DOMAIN"),
    (Ch + "dilution_c2", [1, 1, 0], "DOMAIN"), (Ch + "dilution_v2", [1, 1, 0], "DOMAIN"),
    (Ch + "dilution_v2", [1, 1, -2], "DOMAIN"),
    (Ch + "ph_from_h", [0], "DOMAIN"), (Ch + "ph_from_h", [-1e-7], "DOMAIN"),
    (Ch + "poh_from_oh", [0], "DOMAIN"), (Ch + "poh_from_oh", [-1], "DOMAIN"),
    (Ch + "h_from_ph", [-400], "NONFINITE"), (Ch + "oh_from_poh", [-309], "NONFINITE"),
    (Ch + "henderson_hasselbalch", [4.76, 0, 1], "DOMAIN"), (Ch + "henderson_hasselbalch", [4.76, 1, 0], "DOMAIN"),
    (Ch + "henderson_hasselbalch", [4.76, 1, -1], "DOMAIN"),
    (Ch + "beer_lambert", [-1, 1, 1], "DOMAIN"), (Ch + "beer_lambert", [1, -1, 1], "DOMAIN"),
    (Ch + "beer_lambert", [1, 1, -1], "DOMAIN"),
    (Ch + "osmotic_pressure", [1, -1, 1], "DOMAIN"), (Ch + "osmotic_pressure", [-1, 300, 1], "DOMAIN"),
    (Ch + "osmotic_pressure", [1, 300, -1], "DOMAIN"),
    (Ch + "boiling_point_elevation", [-1, 1, 1], "DOMAIN"), (Ch + "freezing_point_depression", [1, 1, -1], "DOMAIN"),
    (Ch + "equivalent_weight", [98, 0], "DOMAIN"), (Ch + "equivalent_weight", [0, 2], "DOMAIN"),
    (Ch + "normality", [-1, 2], "DOMAIN"), (Ch + "normality", [1, -2], "DOMAIN"),
    (Ch + "mass_percent", [1, 0], "DOMAIN"), (Ch + "mass_percent", [-1, 10], "DOMAIN"),
    (Ch + "volume_percent", [1, 0], "DOMAIN"), (Ch + "ppm", [-1, 10], "DOMAIN"), (Ch + "ppb", [1, -1], "DOMAIN"),
    (Ch + "ppb", [1e300, 1e-10], "NONFINITE"),
]

# ===========================================================================
# PROPERTIES
# ===========================================================================


def _v(run, op, args, sink, tag):
    kind, v = run(op, args)
    if kind != "ok":
        sink.append(f"{tag}: {op}{args} -> {kind} {v}")
        return None
    return v


def _close(a, b, r=1e-13, ab=0.0):
    return abs(a - b) <= r * max(abs(a), abs(b)) + ab


def prop_ideal_gas_round_trip(run):
    """P(n,T,V) -> V(n,T,P) -> n(P,V,T) -> T(P,V,n); fluid density = n M / V."""
    rng, bad = random.Random(101), []
    for _ in range(25):
        n, t, v = rng.uniform(1e-3, 50), rng.uniform(1, 2000), 10 ** rng.uniform(-6, 2)
        p = _v(run, "thermo.ideal_gas_pressure", [n, t, v], bad, "P")
        if p is None:
            continue
        for op, args, want in (("thermo.ideal_gas_volume", [n, t, p], v), ("thermo.ideal_gas_moles", [p, v, t], n),
                               ("thermo.ideal_gas_temp", [p, v, n], t)):
            got = _v(run, op, args, bad, "rt")
            if got is not None and not _close(got, want):
                bad.append(f"{op}{args} = {got}, want {want}")
        molar = rng.uniform(0.002, 0.2)
        rho = _v(run, "fluid.ideal_gas_density", [p, molar, t], bad, "rho")
        if rho is not None and not _close(rho, n * molar / v):
            bad.append(f"ideal_gas_density({p},{molar},{t}) = {rho}, want n M / V = {n * molar / v}")
        # osmotic pressure is the ideal-gas law with c = n/V (mol/m^3)
        osm = _v(run, "chem.osmotic_pressure", [n / v, t, 1], bad, "osm")
        if osm is not None and not _close(osm, p, 1e-13):
            bad.append(f"osmotic_pressure({n / v},{t},1) = {osm} != ideal gas P {p}")
    # scaling: P linear in n and T, inverse in V (exact factors of 2 commute)
    p1 = _v(run, "thermo.ideal_gas_pressure", [1.5, 300, 0.02], bad, "s")
    p2 = _v(run, "thermo.ideal_gas_pressure", [3.0, 300, 0.02], bad, "s")
    p3 = _v(run, "thermo.ideal_gas_pressure", [1.5, 300, 0.04], bad, "s")
    if None not in (p1, p2, p3) and not (p2 == 2 * p1 and p3 == p1 / 2):
        bad.append(f"ideal gas scaling broken: {p1}, {p2}, {p3}")
    return bad


def prop_calorimetry(run):
    """heat / specific_heat / delta_t / heat_capacity / latent round trips; mixing conserves energy."""
    rng, bad = random.Random(202), []
    for _ in range(25):
        m, c, d = rng.uniform(0.01, 100), rng.uniform(100, 5000), rng.uniform(-200, 200)
        q = _v(run, "thermo.heat", [m, c, d], bad, "Q")
        if q is None:
            continue
        for op, args, want in (("thermo.specific_heat", [q, m, d], c), ("thermo.delta_t", [q, m, c], d)):
            got = _v(run, op, args, bad, "inv")
            if got is not None and not _close(got, want):
                bad.append(f"{op}{args} = {got}, want {want}")
        cap = _v(run, "thermo.heat_capacity", [m, c], bad, "C")
        if cap is not None and not _close(cap * d, q):
            bad.append(f"heat_capacity * dT = {cap * d} != heat {q}")
        L = rng.uniform(1e4, 3e6)
        ql = _v(run, "thermo.latent_heat", [m, L], bad, "L")
        ml = ql is not None and _v(run, "thermo.mass_from_latent", [ql, L], bad, "mL")
        if ml is not None and ml is not False and not _close(ml, m):
            bad.append(f"mass_from_latent(latent_heat({m},{L})) = {ml}")
        m2, c2 = rng.uniform(0.01, 100), rng.uniform(100, 5000)
        t1, t2 = rng.uniform(-50, 400), rng.uniform(-50, 400)
        tf = _v(run, "thermo.mix_temperature", [m, c, t1, m2, c2, t2], bad, "mix")
        if tf is None:
            continue
        if not (min(t1, t2) - 1e-12 <= tf <= max(t1, t2) + 1e-12):
            bad.append(f"mix_temperature {tf} outside [{t1}, {t2}]")
        if abs(m * c * (tf - t1) + m2 * c2 * (tf - t2)) > 1e-12 * (m * c + m2 * c2) * (abs(t1) + abs(t2) + 1):
            bad.append(f"mixing does not conserve energy for {m},{c},{t1},{m2},{c2},{t2}")
        sw = _v(run, "thermo.mix_temperature", [m2, c2, t2, m, c, t1], bad, "mix")
        if sw is not None and not _close(sw, tf, 1e-14, 1e-13):
            bad.append(f"mix_temperature not symmetric: {tf} vs {sw}")
        # affine invariance: kelvin vs celsius inputs differ by exactly 273.15
        tk = _v(run, "thermo.mix_temperature", [m, c, t1 + 273.15, m2, c2, t2 + 273.15], bad, "mixK")
        if tk is not None and abs((tk - 273.15) - tf) > 1e-12 * 700:
            bad.append(f"mix_temperature not affine: {tk} - 273.15 != {tf}")
    return bad


def prop_heat_transfer(run):
    """conduction = dT / R; U R = 1; flux = rate / area; radiation identities; diffusivity / Fourier scaling."""
    rng, bad = random.Random(303), []
    for _ in range(20):
        k, a, d, x = rng.uniform(0.01, 400), rng.uniform(0.01, 50), rng.uniform(-100, 100), rng.uniform(1e-3, 1)
        q = _v(run, "thermo.conduction", [k, a, d, x], bad, "q")
        r = _v(run, "thermo.thermal_resistance", [x, k, a], bad, "R")
        if None in (q, r):
            continue
        if not _close(q, d / r):
            bad.append(f"conduction {q} != dT / R = {d / r}")
        u = _v(run, "thermo.u_value", [r], bad, "U")
        if u is not None and not _close(u * r, 1.0):
            bad.append(f"u_value({r}) * R = {u * r}")
        fl_ = _v(run, "thermo.heat_flux", [q, a], bad, "flux")
        if fl_ is not None and not _close(fl_ * a, q):
            bad.append(f"heat_flux * area = {fl_ * a} != {q}")
        e, t = rng.uniform(0, 1), rng.uniform(0, 3000)
        sf = _v(run, "thermo.stefan_flux", [e, t], bad, "sf")
        rd = _v(run, "thermo.radiation", [e, a, t, 0], bad, "rad")
        bb = _v(run, "thermo.blackbody_power", [a, t], bad, "bb")
        if None not in (sf, rd, bb):
            if not _close(rd, sf * a):
                bad.append(f"radiation(e,A,T,0) {rd} != stefan_flux * A {sf * a}")
            if not _close(rd, e * bb, 1e-13, 1e-300):
                bad.append(f"radiation(e,A,T,0) {rd} != e * blackbody_power {e * bb}")
        t2 = rng.uniform(0, 3000)
        r1 = _v(run, "thermo.radiation", [e, a, t, t2], bad, "r1")
        r2 = _v(run, "thermo.radiation", [e, a, t2, t], bad, "r2")
        if None not in (r1, r2) and r1 != -r2:
            bad.append(f"radiation not antisymmetric: {r1} vs {r2}")
        # Wien x Planck peak: b / T, so T * peak is constant
        w = _v(run, "thermo.wien_peak", [t + 1], bad, "w")
        if w is not None and not _close(w * (t + 1), float(WIEN_B), RAD):   # exact b, rel 1e-10 (KNOWN_DEFECTS)
            bad.append(f"wien_peak({t + 1}) * T = {w * (t + 1)}")
        al = _v(run, "thermo.thermal_diffusivity", [k, 1000.0, 4.0], bad, "al")
        f1 = al is not None and _v(run, "thermo.fourier_number", [al, 60.0, x], bad, "fo")
        f2 = al is not None and _v(run, "thermo.fourier_number", [al, 60.0, 2 * x], bad, "fo")
        if f1 not in (None, False) and f2 not in (None, False) and not _close(f1, 4 * f2):
            bad.append(f"Fourier number not ~ 1/L^2: {f1} vs 4 * {f2}")
    # monotone: stefan flux increasing in T
    prev = -1.0
    for t in (0, 1, 10, 100, 300, 1000, 5778, 1e4, 1e6):
        v = _v(run, "thermo.stefan_flux", [1, t], bad, "mono")
        if v is not None:
            if v <= prev:
                bad.append(f"stefan_flux not increasing at T = {t}")
            prev = v
    return bad


def prop_carnot(run):
    """COP_hp - COP_ref = 1, eta = 1 / COP_hp, eta decreasing in Tc, increasing in Th."""
    rng, bad = random.Random(404), []
    for _ in range(25):
        th = rng.uniform(1, 3000)
        tc = rng.uniform(0, th * 0.999)
        eta = _v(run, "thermo.carnot_efficiency", [th, tc], bad, "eta")
        ref = _v(run, "thermo.carnot_cop_refrigerator", [th, tc], bad, "ref")
        hp = _v(run, "thermo.carnot_cop_heatpump", [th, tc], bad, "hp")
        if None in (eta, ref, hp):
            continue
        if abs(hp - ref - 1) > 1e-13 * hp:
            bad.append(f"COP_hp - COP_ref = {hp - ref} for ({th}, {tc})")
        if not _close(eta * hp, 1.0, 1e-12):
            bad.append(f"eta * COP_hp = {eta * hp} for ({th}, {tc})")
        if not 0 <= eta <= 1:
            bad.append(f"eta = {eta} outside [0, 1]")
    prev = 2.0
    for tc in (0, 10, 100, 200, 290, 299.9, 300):
        e = _v(run, "thermo.carnot_efficiency", [300, tc], bad, "mono")
        if e is not None:
            if e >= prev:
                bad.append(f"carnot_efficiency(300, {tc}) not decreasing")
            prev = e
    return bad


def prop_temperature_scales(run):
    """C->K->C, F->R->F, C->R->C round trips; C->R equals F->R of the same temperature; ordering."""
    rng, bad = random.Random(505), []
    for _ in range(30):
        c = rng.uniform(-273.15, 5000)
        k = _v(run, "thermo.celsius_to_kelvin", [c], bad, "k")
        cc = k is not None and _v(run, "thermo.kelvin_to_celsius", [k], bad, "c")
        if cc not in (None, False) and abs(cc - c) > 4 * EPS * (abs(c) + 273.15):
            bad.append(f"K->C round trip {c} -> {cc}")
        r = _v(run, "thermo.celsius_to_rankine", [c], bad, "r")
        cr = r is not None and _v(run, "thermo.rankine_to_celsius", [r], bad, "cr")
        if cr not in (None, False) and abs(cr - c) > 8 * EPS * (abs(c) + 273.15):
            bad.append(f"R->C round trip {c} -> {cr}")
        f = c * 9 / 5 + 32
        rf = _v(run, "thermo.fahrenheit_to_rankine", [f], bad, "rf")
        if None not in (r, rf) and abs(r - rf) > 8 * EPS * (abs(f) + 459.67):
            bad.append(f"C->R {r} != F->R {rf} for {c} C")
        ff = rf is not None and _v(run, "thermo.rankine_to_fahrenheit", [rf], bad, "ff")
        if ff not in (None, False) and abs(ff - f) > 4 * EPS * (abs(f) + 459.67):
            bad.append(f"F->R->F round trip {f} -> {ff}")
        if k is not None and r is not None and abs(r - 1.8 * k) > 8 * EPS * r + 1e-12:
            bad.append(f"R = 1.8 K violated: {r} vs {k}")
    # absolute zero maps to 0 on both absolute scales
    for op, x in (("thermo.celsius_to_kelvin", -273.15), ("thermo.celsius_to_rankine", -273.15),
                  ("thermo.fahrenheit_to_rankine", -459.67)):
        got = _v(run, op, [x], bad, "zero")
        if got is not None and got != 0:
            bad.append(f"{op}({x}) = {got}, want 0")
    return bad


def prop_expansion_and_gas_work(run):
    """final = initial + change; area = 2 x linear; W = T dS; work antisymmetric in (V1, V2)."""
    rng, bad = random.Random(606), []
    for _ in range(20):
        a, L, d = rng.uniform(1e-6, 3e-5), rng.uniform(0.01, 100), rng.uniform(-300, 300)
        dl = _v(run, "thermo.linear_expansion", [a, L, d], bad, "dl")
        fl_ = _v(run, "thermo.final_length", [L, a, d], bad, "fl")
        if None not in (dl, fl_) and abs(fl_ - (L + dl)) > 4 * EPS * L:
            bad.append(f"final_length {fl_} != L + dL {L + dl}")
        da = _v(run, "thermo.area_expansion", [a, L, d], bad, "da")
        if None not in (dl, da) and not _close(da, 2 * dl):
            bad.append(f"area_expansion {da} != 2 * linear {2 * dl}")
        dv = _v(run, "thermo.volume_expansion", [3 * a, L, d], bad, "dv")
        fv = _v(run, "thermo.final_volume", [L, 3 * a, d], bad, "fv")
        if None not in (dv, fv) and abs(fv - (L + dv)) > 4 * EPS * L:
            bad.append(f"final_volume {fv} != V + dV {L + dv}")
        n, t, v1, v2 = rng.uniform(0.01, 10), rng.uniform(1, 1000), 10 ** rng.uniform(-4, 1), 10 ** rng.uniform(-4, 1)
        w = _v(run, "thermo.isothermal_work", [n, t, v1, v2], bad, "w")
        wr = _v(run, "thermo.isothermal_work", [n, t, v2, v1], bad, "wr")
        ds = _v(run, "thermo.entropy_ideal_gas_volume", [n, v1, v2], bad, "ds")
        if None in (w, wr, ds):
            continue
        scale = n * 8.3145 * t * (abs(math.log(v2 / v1)) + 1e-300)
        if abs(w + wr) > 1e-14 * scale + 4 * EPS * n * 8.3145 * t:
            bad.append(f"isothermal_work not antisymmetric: {w} vs {wr}")
        if abs(w - t * ds) > 1e-14 * scale + 4 * EPS * n * 8.3145 * t:
            bad.append(f"isothermal_work {w} != T * dS {t * ds}")
        # isothermal: Q = W, so entropy_isothermal(W, T) = dS
        si = _v(run, "thermo.entropy_isothermal", [w, t], bad, "si")
        if si is not None and abs(si - ds) > 1e-14 * abs(ds) + 4 * EPS * n * 8.3145:
            bad.append(f"entropy_isothermal(W, T) {si} != n R ln(V2/V1) {ds}")
    return bad


def prop_flow_continuity(run):
    """Q = A v round trips, continuity A1 v1 = A2 v2, mass flow / bulk velocity, pipe area."""
    rng, bad = random.Random(707), []
    for _ in range(20):
        d1, d2, v1 = rng.uniform(0.01, 1), rng.uniform(0.01, 1), rng.uniform(0.01, 10)
        a1 = _v(run, "fluid.pipe_area", [d1], bad, "a1")
        a2 = _v(run, "fluid.pipe_area", [d2], bad, "a2")
        if None in (a1, a2):
            continue
        q = _v(run, "fluid.flow_rate", [a1, v1], bad, "q")
        v = q is not None and _v(run, "fluid.velocity", [q, a1], bad, "v")
        ar = q is not None and _v(run, "fluid.area", [q, v1], bad, "a")
        if v not in (None, False) and not _close(v, v1):
            bad.append(f"velocity(flow_rate) {v} != {v1}")
        if ar not in (None, False) and not _close(ar, a1):
            bad.append(f"area(flow_rate) {ar} != {a1}")
        v2 = _v(run, "fluid.continuity_velocity2", [a1, v1, a2], bad, "v2")
        if v2 is not None and not _close(a2 * v2, a1 * v1):
            bad.append(f"continuity A2 v2 {a2 * v2} != A1 v1 {a1 * v1}")
        if v2 is not None and not _close(v2, v1 * (d1 / d2) ** 2, 1e-13):
            bad.append(f"continuity v2 {v2} != v1 (d1/d2)^2")
        rho = rng.uniform(0.5, 2000)
        md = q is not None and _v(run, "fluid.mass_flow", [rho, q], bad, "md")
        bv = md not in (None, False) and _v(run, "fluid.bulk_velocity", [md, rho, a1], bad, "bv")
        if bv not in (None, False) and not _close(bv, v1):
            bad.append(f"bulk_velocity(mass_flow) {bv} != {v1}")
        w, h = rng.uniform(0.01, 2), rng.uniform(0.01, 2)
        dh = _v(run, "fluid.hydraulic_diameter_rect", [w, h], bad, "dh")
        if dh is not None and not (min(w, h) <= dh * (1 + 1e-15) and dh <= 2 * min(w, h) * (1 + 1e-15)):
            bad.append(f"hydraulic diameter {dh} outside [min, 2 min] for {w} x {h}")
        sq = _v(run, "fluid.hydraulic_diameter_rect", [w, w], bad, "sq")
        if sq is not None and not _close(sq, w, 1e-15):
            bad.append(f"square duct Dh {sq} != side {w}")
    return bad


def prop_bernoulli_hydrostatics(run):
    """Bernoulli conserves total head; reduces to hydrostatics and dynamic pressure; head round trip."""
    rng, bad = random.Random(808), []
    for _ in range(25):
        p1, rho, g = rng.uniform(1e4, 1e6), rng.uniform(0.5, 1500), rng.uniform(1, 25)
        v1, v2, z1, z2 = rng.uniform(0, 20), rng.uniform(0, 20), rng.uniform(-10, 10), rng.uniform(-10, 10)
        p2 = _v(run, "fluid.bernoulli_pressure2", [p1, rho, v1, v2, g, z1, z2], bad, "p2")
        if p2 is None:
            continue
        e1 = p1 + rho * v1 * v1 / 2 + rho * g * z1
        e2 = p2 + rho * v2 * v2 / 2 + rho * g * z2
        scale = p1 + rho * (v1 * v1 + v2 * v2) + rho * g * (abs(z1) + abs(z2))
        if abs(e1 - e2) > 1e-14 * scale:
            bad.append(f"Bernoulli total pressure not conserved: {e1} vs {e2}")
        back = _v(run, "fluid.bernoulli_pressure2", [p2, rho, v2, v1, g, z2, z1], bad, "back")
        if back is not None and abs(back - p1) > 1e-14 * scale:
            bad.append(f"Bernoulli reverse {back} != p1 {p1}")
        h = abs(z1)
        hs = _v(run, "fluid.hydrostatic_pressure", [rho, g, h], bad, "hs")
        pb = _v(run, "fluid.bernoulli_pressure2", [p1, rho, 0, 0, g, h, 0], bad, "pb")
        if None not in (hs, pb) and abs(pb - (p1 + hs)) > 1e-14 * (p1 + hs):
            bad.append(f"Bernoulli static {pb} != p1 + rho g h {p1 + hs}")
        ph = hs is not None and h > 0 and _v(run, "fluid.pressure_head", [hs, rho, g], bad, "ph")
        if ph not in (None, False) and not _close(ph, h):
            bad.append(f"pressure_head(hydrostatic) {ph} != {h}")
        qd = _v(run, "fluid.dynamic_pressure", [rho, v2], bad, "qd")
        pd = _v(run, "fluid.bernoulli_pressure2", [p1, rho, v2, 0, g, 0, 0], bad, "pd")
        if None not in (qd, pd) and abs(pd - (p1 + qd)) > 1e-14 * (p1 + qd):
            bad.append(f"stagnation pressure {pd} != p + q {p1 + qd}")
        sw = _v(run, "fluid.specific_weight", [rho, g], bad, "sw")
        bf = _v(run, "fluid.buoyant_force", [rho, g, 2.0], bad, "bf")
        if None not in (sw, bf) and bf != 2 * sw:
            bad.append(f"buoyant force {bf} != 2 m^3 * specific weight {sw}")
    return bad


def prop_pipe_flow(run):
    """Darcy loss x rho g = pressure drop; laminar Hagen-Poiseuille equals Darcy with f = 64/Re;
    Q R = dP; pump power at eta = 1 is hydraulic power; Colebrook f decreases with Re."""
    rng, bad = random.Random(909), []
    for _ in range(15):
        f, L, D, v, rho, g = rng.uniform(0.008, 0.08), rng.uniform(1, 1000), rng.uniform(0.005, 1), \
            rng.uniform(0.01, 5), rng.uniform(1, 1500), rng.uniform(1, 25)
        hl = _v(run, "fluid.darcy_loss", [f, L, D, v, g], bad, "hl")
        dp = _v(run, "fluid.darcy_pressure_drop", [f, L, D, rho, v], bad, "dp")
        if None not in (hl, dp) and not _close(rho * g * hl, dp):
            bad.append(f"rho g h_f {rho * g * hl} != dP {dp}")
        # laminar check
        dpl, r, mu, Lp = rng.uniform(1, 1e4), rng.uniform(1e-4, 1e-2), rng.uniform(1e-4, 1), rng.uniform(0.1, 10)
        q = _v(run, "fluid.poiseuille_flow", [dpl, r, mu, Lp], bad, "q")
        res = _v(run, "fluid.poiseuille_resistance", [mu, Lp, r], bad, "R")
        if None in (q, res):
            continue
        if not _close(q * res, dpl, 1e-13):
            bad.append(f"Poiseuille Q R {q * res} != dP {dpl}")
        area = _v(run, "fluid.pipe_area", [2 * r], bad, "A")
        vel = area is not None and _v(run, "fluid.velocity", [q, area], bad, "vel")
        re = vel not in (None, False) and _v(run, "fluid.reynolds", [rho, vel, 2 * r, mu], bad, "Re")
        if re in (None, False) or re <= 0:
            continue
        dd = _v(run, "fluid.darcy_pressure_drop", [64 / re, Lp, 2 * r, rho, vel], bad, "dd")
        if dd is not None and not _close(dd, dpl, 1e-12):
            bad.append(f"Darcy with f = 64/Re gives {dd}, Poiseuille dP {dpl}")
        # pump power
        Q, H, eta = rng.uniform(1e-4, 1), rng.uniform(0.1, 100), rng.uniform(0.3, 1)
        pp1 = _v(run, "fluid.pump_power", [rho, g, Q, H, 1], bad, "pp1")
        hs = _v(run, "fluid.hydrostatic_pressure", [rho, g, H], bad, "hs")
        ph = hs is not None and _v(run, "fluid.power_hydraulic", [hs, Q], bad, "ph")
        if None not in (pp1,) and ph not in (None, False) and not _close(pp1, ph):
            bad.append(f"pump_power(eta=1) {pp1} != hydraulic power {ph}")
        ppe = _v(run, "fluid.pump_power", [rho, g, Q, H, eta], bad, "ppe")
        if None not in (pp1, ppe) and not _close(ppe * eta, pp1):
            bad.append(f"pump_power not ~ 1/eta: {ppe} * {eta} != {pp1}")
    # Colebrook friction factor (reference side) decreases with Re; darcy loss follows
    prev = None
    for re in (4e3, 1e4, 3e4, 1e5, 3e5, 1e6, 1e7):
        f = float(colebrook(re, 1e-4))
        hl = _v(run, "fluid.darcy_loss", [f, 100, 0.1, 2, 9.81], bad, "cb")
        if hl is not None:
            if prev is not None and hl >= prev:
                bad.append(f"darcy loss with Colebrook f not decreasing at Re = {re}")
            prev = hl
    return bad


def prop_dimensionless_and_particles(run):
    """Re = v L / nu; nu <-> mu round trip; scaling of Re, We, Fr, Ma; Stokes drag balances net weight;
    torricelli / orifice consistency; capillary rise ~ 1/r."""
    rng, bad = random.Random(1010), []
    for _ in range(20):
        rho, v, L, mu = rng.uniform(0.5, 2000), rng.uniform(0.01, 50), rng.uniform(1e-3, 10), rng.uniform(1e-5, 1)
        re = _v(run, "fluid.reynolds", [rho, v, L, mu], bad, "re")
        nu = _v(run, "fluid.kinematic_viscosity", [mu, rho], bad, "nu")
        if None in (re, nu):
            continue
        if not _close(re, v * L / nu):
            bad.append(f"Re {re} != v L / nu {v * L / nu}")
        mu2 = _v(run, "fluid.dynamic_viscosity", [nu, rho], bad, "mu")
        if mu2 is not None and not _close(mu2, mu):
            bad.append(f"dynamic_viscosity(kinematic) {mu2} != {mu}")
        re2 = _v(run, "fluid.reynolds", [rho, 2 * v, L, mu], bad, "re2")
        if re2 is not None and re2 != 2 * re:
            bad.append("Re not linear in v")
        s = rng.uniform(0.01, 0.5)
        we = _v(run, "fluid.weber", [rho, v, L, s], bad, "we")
        we2 = _v(run, "fluid.weber", [rho, 2 * v, L, s], bad, "we2")
        if None not in (we, we2) and not _close(we2, 4 * we, 1e-15):
            bad.append("We not ~ v^2")
        g = rng.uniform(1, 25)
        fr = _v(run, "fluid.froude", [v, g, L], bad, "fr")
        fr4 = _v(run, "fluid.froude", [v, g, 4 * L], bad, "fr4")
        if None not in (fr, fr4) and not _close(fr, 2 * fr4, 1e-15):
            bad.append("Fr not ~ L^-1/2")
        ma = _v(run, "fluid.mach", [v, 343.0], bad, "ma")
        if ma is not None and not _close(ma * 343.0, v, 1e-15):
            bad.append("Ma * c != v")
        # Stokes: drag at terminal velocity balances (rho_p - rho_f) g V
        r, rp, rf = 10 ** rng.uniform(-7, -4), rng.uniform(1100, 8000), rng.uniform(0.5, 1000)
        vt = _v(run, "fluid.terminal_velocity_stokes", [r, rp, rf, g, mu], bad, "vt")
        fd = vt is not None and _v(run, "fluid.stokes_drag", [mu, r, vt], bad, "fd")
        net = 4 / 3 * math.pi * r ** 3 * (rp - rf) * g
        if fd not in (None, False) and not _close(fd, net, 1e-13):
            bad.append(f"Stokes drag at terminal velocity {fd} != net weight {net}")
        h, cd, A = rng.uniform(0, 50), rng.uniform(0.5, 1), rng.uniform(1e-4, 1)
        vt2 = _v(run, "fluid.torricelli_velocity", [g, h], bad, "tv")
        of = _v(run, "fluid.orifice_flow", [cd, A, g, h], bad, "of")
        if None not in (vt2, of) and not _close(of, cd * A * vt2, 1e-15):
            bad.append(f"orifice_flow {of} != Cd A sqrt(2gh) {cd * A * vt2}")
        c1 = _v(run, "fluid.capillary_rise", [0.07, 0.3, 1000, g, r], bad, "c1")
        c2 = _v(run, "fluid.capillary_rise", [0.07, 0.3, 1000, g, 2 * r], bad, "c2")
        if None not in (c1, c2) and not _close(c1, 2 * c2, 1e-15):
            bad.append("capillary rise not ~ 1/r")
        sg = _v(run, "fluid.specific_gravity", [rho, 1000.0], bad, "sg")
        dn = _v(run, "fluid.density", [rho * 3, 3.0], bad, "dn")
        if None not in (sg, dn) and not _close(sg * 1000, dn, 1e-15):
            bad.append("specific_gravity * 1000 != density")
        k = rng.uniform(1e5, 1e10)
        cp = _v(run, "fluid.compressibility", [k], bad, "cp")
        if cp is not None and not _close(cp * k, 1.0, 1e-15):
            bad.append("compressibility * K != 1")
    return bad


def prop_chemistry(run):
    """mass <-> moles <-> particles round trips; dilution conserves C V; pH + pOH = 14; buffer at 1:1;
    percent / ppm / ppb scaling; normality = M n; stoichiometric mass conservation (2 H2 + O2 -> 2 H2O)."""
    rng, bad = random.Random(1111), []
    for _ in range(25):
        n, molar = rng.uniform(1e-4, 100), rng.uniform(1, 500)
        m = _v(run, "chem.mass_from_moles", [n, molar], bad, "m")
        n2 = m is not None and _v(run, "chem.moles_from_mass", [m, molar], bad, "n")
        if n2 not in (None, False) and not _close(n2, n):
            bad.append(f"moles_from_mass(mass_from_moles) {n2} != {n}")
        p = _v(run, "chem.particles_from_moles", [n], bad, "p")
        n3 = p is not None and _v(run, "chem.moles_from_particles", [p], bad, "np")
        if n3 not in (None, False) and not _close(n3, n):
            bad.append(f"particles round trip {n3} != {n}")
        c1, v1, v2 = rng.uniform(1e-3, 18), rng.uniform(1e-3, 1), rng.uniform(1e-3, 10)
        c2 = _v(run, "chem.dilution_c2", [c1, v1, v2], bad, "c2")
        vb = c2 is not None and _v(run, "chem.dilution_v2", [c1, v1, c2], bad, "v2")
        if c2 is not None and not _close(c2 * v2, c1 * v1):
            bad.append(f"dilution C2 V2 {c2 * v2} != C1 V1 {c1 * v1}")
        if vb not in (None, False) and not _close(vb, v2):
            bad.append(f"dilution_v2(dilution_c2) {vb} != {v2}")
        L = rng.uniform(0.01, 5)
        cm = _v(run, "chem.molarity", [n, L], bad, "M")
        nb = cm is not None and _v(run, "chem.moles_from_molarity", [cm, L], bad, "nM")
        if nb not in (None, False) and not _close(nb, n):
            bad.append(f"moles_from_molarity(molarity) {nb} != {n}")
        ph = rng.uniform(-1, 15)
        h = _v(run, "chem.h_from_ph", [ph], bad, "h")
        ph2 = h is not None and _v(run, "chem.ph_from_h", [h], bad, "ph")
        if ph2 not in (None, False) and abs(ph2 - ph) > 1e-14 * (abs(ph) + 1):
            bad.append(f"ph_from_h(h_from_ph({ph})) = {ph2}")
        poh = _v(run, "chem.poh_from_ph", [ph], bad, "poh")
        if poh is not None and abs(poh + ph - 14) > 4 * EPS * 16:
            bad.append(f"pH + pOH = {poh + ph}")
        oh = poh is not None and _v(run, "chem.oh_from_poh", [poh], bad, "oh")
        if h is not None and oh not in (None, False) and abs(h * oh / 1e-14 - 1) > 1e-12:
            bad.append(f"[H+][OH-] = {h * oh} != Kw = 1e-14")
        pk = rng.uniform(1, 13)
        hh = _v(run, "chem.henderson_hasselbalch", [pk, c1, c1], bad, "hh")
        if hh is not None and hh != pk:
            bad.append(f"Henderson-Hasselbalch at [A-] = [HA] is {hh}, want pKa {pk}")
        hh10 = _v(run, "chem.henderson_hasselbalch", [pk, 10 * c1, c1], bad, "hh10")
        if hh10 is not None and abs(hh10 - pk - 1) > 4 * EPS * (pk + 1):
            bad.append(f"Henderson-Hasselbalch 10:1 is {hh10}, want pKa + 1")
        part, tot = rng.uniform(0, 10), rng.uniform(10, 100)
        pc = _v(run, "chem.mass_percent", [part, tot], bad, "pc")
        pm = _v(run, "chem.ppm", [part, tot], bad, "ppm")
        pb = _v(run, "chem.ppb", [part, tot], bad, "ppb")
        vp = _v(run, "chem.volume_percent", [part, tot], bad, "vp")
        if None not in (pc, pm, pb, vp):
            if not _close(pm, pc * 1e4, 1e-15) or not _close(pb, pm * 1e3, 1e-15) or pc != vp:
                bad.append(f"percent/ppm/ppb inconsistent: {pc}, {pm}, {pb}, {vp}")
        nf = rng.choice([1, 2, 3])
        nn = _v(run, "chem.normality", [cm or 1.0, nf], bad, "N")
        if nn is not None and cm is not None and not _close(nn, cm * nf, 1e-15):
            bad.append("normality != M n")
        ew = _v(run, "chem.equivalent_weight", [molar, nf], bad, "ew")
        if ew is not None and not _close(ew * nf, molar, 1e-15):
            bad.append("equivalent_weight * n != molar mass")
        i, k, mo = rng.choice([1, 2, 3]), rng.uniform(0.5, 40), rng.uniform(0, 3)
        bp = _v(run, "chem.boiling_point_elevation", [i, k, mo], bad, "bp")
        fp = _v(run, "chem.freezing_point_depression", [i, k, mo], bad, "fp")
        if None not in (bp, fp) and bp != fp:
            bad.append("colligative formulas differ for the same i K m")
    # stoichiometry: 2 H2 + O2 -> 2 H2O conserves mass (IUPAC 2021 weights)
    for grams_h2 in (4.032, 1.0, 100.0):
        nh2 = _v(run, "chem.moles_from_mass", [grams_h2, float(MM_H2)], bad, "st")
        if nh2 is None:
            continue
        mo2 = _v(run, "chem.mass_from_moles", [nh2 / 2, float(MM_O2)], bad, "st")
        mw = _v(run, "chem.mass_from_moles", [nh2, float(MM_H2O)], bad, "st")
        if None not in (mo2, mw) and not _close(mw, grams_h2 + mo2, 1e-14):
            bad.append(f"2 H2 + O2 -> 2 H2O: {grams_h2} + {mo2} != {mw}")
    # monotone: pH decreases as [H+] grows
    prev = math.inf
    for h in (1e-14, 1e-10, 1e-7, 1e-3, 0.5, 1, 10):
        v = _v(run, "chem.ph_from_h", [h], bad, "mono")
        if v is not None:
            if v >= prev:
                bad.append(f"ph_from_h not decreasing at {h}")
            prev = v
    return bad


PROPERTIES = [prop_ideal_gas_round_trip, prop_calorimetry, prop_heat_transfer, prop_carnot,
              prop_temperature_scales, prop_expansion_and_gas_work, prop_flow_continuity,
              prop_bernoulli_hydrostatics, prop_pipe_flow, prop_dimensionless_and_particles, prop_chemistry]

# ===========================================================================
# KNOWN_DEFECTS: (op, args, (kind, engine value), correct value, explanation)
# A correct value of ("err", code) means the engine should have refused.
# Not run by verify_themes.py.
# ===========================================================================
DOMAIN = ("err", "DOMAIN")
# Found by this file, fixed in v2.8 and now checked by verify/themes/thermofluids_fixes.py.
# Kept as the record.
FIXED_IN_V2_8 = [
    # --- constant precision (low severity) ---------------------------------
    ("thermo.wien_peak", [5000], ("ok", 5.79554391e-07), float(WIEN_B / 5000),
     "thermodynamics.rs uses b = 2.897771955e-3 (CODATA 10-digit quote); exact SI value "
     "h c / (k x5) = 2.897771955185172e-3, rel error -6.4e-11"),
    ("thermo.stefan_flux", [1, 5778], ("ok", 63200699.73478983), float(SIGMA * M(5778) ** 4),
     "const SIGMA = 5.670374419e-8 truncates 2 pi^5 k^4 / (15 h^3 c^2) = 5.670374419184429e-8 "
     "(rel -3.3e-11); same error in radiation and blackbody_power"),
    # --- intermediate underflow / overflow --------------------------------------
    ("thermo.fourier_number", [1e-300, 1, 1e-170], ("err", "DOMAIN"), float(M(1e-300) / M(1e-170) ** 2),
     "positive(v[2]*v[2]) tests L^2, which underflows to 0 for L < ~1.5e-162, so a valid positive "
     "length is DOMAIN; test L > 0 and divide twice (alpha t / L / L)"),
    ("thermo.celsius_to_rankine", [9e307], ("err", "NONFINITE"), float((M(9e307) + M(Fr("273.15"))) * 9 / 5),
     "(x + 273.15) * 9.0 / 5.0 overflows in the * 9 step; * 1.8 (or / 5 first) keeps it finite"),
    ("thermo.rankine_to_celsius", [1.7e308], ("err", "NONFINITE"), float(M(1.7e308) * 5 / 9 - M(Fr("273.15"))),
     "x * 5.0 / 9.0 overflows in the * 5 step"),
    ("thermo.radiation", [1, 1, 1e80, 1e80], ("err", "NONFINITE"), 0.0,
     "T.powi(4) - Ts.powi(4) is inf - inf = NaN for equal huge temperatures; true net exchange is 0 "
     "(factor (T^2 - Ts^2)(T^2 + Ts^2) or scale before raising to 4)"),
    # --- missing / inconsistent domain guards ---------------------------------
    ("fluid.orifice_flow", [0.6, 1, -9.81, -2], ("ok", 3.758510343207798), DOMAIN,
     "fluids.rs takes sqrt(2*g*h) unguarded: g < 0 and h < 0 multiply to a positive radicand; "
     "fluid.torricelli_velocity (same sqrt(2 g h)) rejects either negative with DOMAIN"),
    ("fluid.orifice_flow", [0.6, 1, 9.81, -2], ("err", "NONFINITE"), DOMAIN,
     "negative head gives sqrt of a negative = NaN, reported as NONFINITE instead of DOMAIN "
     "(torricelli_velocity gives DOMAIN)"),
    ("fluid.terminal_velocity_stokes", [-1e-4, 2650, 1000, 9.81, 1.002e-3], ("ok", 0.03589820359281438), DOMAIN,
     "radius is unguarded and enters as v[0]*v[0], so a negative radius silently returns the "
     "same velocity as +1e-4"),
    ("fluid.area", [2, -1], ("ok", -2.0), DOMAIN,
     "area = Q / nonzero(v): opposite signs of Q and v give a negative cross-sectional area; "
     "fluid.velocity requires area > 0, so the round trip area -> velocity fails with DOMAIN"),
    ("thermo.thermal_resistance", [-0.1, 1, 1], ("ok", -0.1), DOMAIN,
     "thickness v[0] is unguarded (negative R = d / (k A)); thermo.conduction refuses the same "
     "thickness with positive(v[3])"),
    ("chem.moles_from_mass", [-10, 18.015], ("ok", -0.5550929780738274), DOMAIN,
     "chemistry.rs checks only positive(mm); the inverse chem.mass_from_moles has nonneg(n) and "
     "molarity / molality have nonneg(n), so a negative mass is the one unguarded amount"),
    ("chem.dilution_v2", [-1, 1, 0.5], ("ok", -2.0), DOMAIN,
     "dilution_c2 / dilution_v2 guard only the divisor; a negative concentration or volume c1 / v1 "
     "returns a negative volume / concentration"),
]
