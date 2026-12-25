"""Products and quotients at the edges of the double range (theme v2.16).

The 39 operations below multiply or divide three or more factors. Until v2.15 a
partial product could leave the double range although the answer did not, and the
engine answered NONFINITE, 0 or a value that had lost most of its digits. The
expected values are exact rational arithmetic (fractions.Fraction) on the
definitions written here from the operations' documented formulas; pi and the gas
constant (exact in the 2019 SI: 1.380649e-23 * 6.02214076e23) enter as rationals.

Tolerance: 8 ulp for a normal result; a subnormal result may differ by 2 units of
the smallest subnormal. A result beyond the largest double is NONFINITE.
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

PI = Fr("3.14159265358979323846264338327950288419716939937510")
R = Fr("8.31446261815324")

# operation: (exact value, exponent of each argument in it)
FORMULAS = {}


def _add(ops, f, powers):
    for op in ops.split():
        FORMULAS[op] = (f, powers)


_add("geo.box_volume eng.thermal_energy phys.potential_energy chem.beer_lambert chem.boiling_point_elevation "
     "chem.freezing_point_depression thermo.heat thermo.convection thermo.linear_expansion thermo.volume_expansion "
     "thermo.thermal_stress mech.output_torque fluid.hydrostatic_pressure fluid.buoyant_force optics.beer_lambert",
     lambda a, b, c: a * b * c, (1, 1, 1))
_add("thermo.area_expansion", lambda a, b, c: 2 * a * b * c, (1, 1, 1))
_add("fluid.stokes_drag", lambda mu, r, v: 6 * PI * mu * r * v, (1, 1, 1))
_add("chem.osmotic_pressure", lambda m, t, i: i * m * R * t, (1, 1, 1))
_add("eng.hydraulic_power", lambda a, b, c, d: a * b * c * d, (1, 1, 1, 1))
_add("thermo.conduction fluid.reynolds", lambda a, b, c, d: a * b * c / d, (1, 1, 1, -1))
_add("fluid.pump_power", lambda a, b, c, d, eta: a * b * c * d / eta, (1, 1, 1, 1, -1))
_add("thermo.specific_heat thermo.delta_t thermo.thermal_resistance thermo.thermal_diffusivity fluid.pressure_head "
     "fluid.bulk_velocity", lambda a, b, c: a / (b * c), (1, -1, -1))
_add("chem.dilution_c2 chem.dilution_v2 fluid.continuity_velocity2 elec.resistivity elec.resistance_from_resistivity "
     "elec.transformer_current elec.transformer_voltage", lambda a, b, c: a * b / c, (1, 1, -1))
_add("thermo.ideal_gas_pressure thermo.ideal_gas_volume", lambda n, t, x: n * R * t / x, (1, 1, -1))
_add("thermo.ideal_gas_moles thermo.ideal_gas_temp fluid.ideal_gas_density", lambda a, b, c: a * b / (R * c), (1, 1, -1))
# V2 = V1 N2 / N1: the turns of the first winding divide
FORMULAS["elec.transformer_voltage"] = (lambda v1, n1, n2: v1 * n2 / n1, (1, -1, 1))

LARGEST = Fr(2) ** 1024 - Fr(2) ** 970
CASES, ERRORS = [], []


def _case(op, args):
    exact = FORMULAS[op][0](*(Fr(a) for a in args))
    if abs(exact) >= LARGEST:
        ERRORS.append((op, args, "NONFINITE"))
        return
    want = exact.numerator / exact.denominator
    CASES.append((op, args, want, 8 * math.ulp(want) if abs(want) > 1e-300 else 2 * 5e-324 + 8 * math.ulp(want)))


_rng = random.Random(20261226)
for _op, (_f, _p) in FORMULAS.items():
    _n = len(_p)
    for _k in range(24):
        # exponents that cancel in the result: random walks of up to 1e+-300
        _e = [_rng.uniform(-300, 300) for _ in range(_n - 1)]
        _goal = _rng.uniform(-290, 290)
        _last = (_goal - sum(p * e for p, e in zip(_p, _e))) * _p[-1]
        if not -307 < _last < 307:
            continue
        _case(_op, [round(_rng.uniform(1, 9), 6) * 10.0 ** e for e in _e + [_last]])
    _case(_op, [round(_rng.uniform(1, 9), 3) for _ in range(_n)])                      # ordinary size
    _case(_op, [1e200 if p > 0 else 1e-200 for p in _p])                               # too large: NONFINITE
    _case(_op, [1e-200 if p > 0 else 1e200 for p in _p])                               # too small: 0

PROPERTIES = []
