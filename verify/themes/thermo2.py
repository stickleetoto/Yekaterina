"""Theme v2.20 Thermodynamics 2 - ideal gas, vapour pressure curves, humid air, psychrometer (10 ops).

Written from CONTRACT.md alone, before the engine code was seen; nothing here comes from the engine.

References. mpmath at 50 digits on the exact binary value of every argument; decimal constants (R, molar
masses, Magnus and psychrometer coefficients) are exact decimals, not doubles. Direct formulas are written
once here. The inverses are solved, not rearranged: dew_point is the root of ln es(td) = ln(rh/100) + ln es(t),
antoine_temperature the root of a - b/s = log10 p over s = c + T > 0, wet_bulb the root of the psychrometer
equation, all by Newton steps kept inside a sign change that is checked again at the end. The closed forms
are only compared with those roots at import.

Constants. WMO-No. 8, Volume I, Chapter 4, Annex 4.B (text of the 2018 edition): (4.B.1) 6.112 exp[17.62 t /
(243.12 + t)] hPa for -45..60 C, (4.B.3) 6.112 exp[22.46 t / (272.62 + t)] hPa for -65..0 C, (4.B.8) 6.53e-4
(1 + 0.000944 tw) p (t - tw) for the Assmann psychrometer over water: the contract agrees with all of them. The
Guide uses 5.75e-4 without the tw term for an ice bulb (4.B.9) and multiplies by the enhancement factor f(p)
(4.B.5); the contract leaves both out on purpose. Examples: water rows of the NIST Chemistry WebBook (bar, K),
ethanol and water rows in mmHg and C, 1.225 kg/m3 of the 1976 Standard Atmosphere, the CODATA molar volume,
acetone (textbook exercise), 13.7 C wet bulb at 20 C and 50 % (Stull 2011, empirical fit).

Tolerances (contract): relative 1e-12 for direct formulas; 1e-12 + 4e-16 |ln of the factor| for
clausius_clapeyron and antoine_pressure; dew_point 1e-11 C + 1e-12 relative; wet_bulb 1e-10 C.

A result that fits a double is expected even when a product inside the formula, taken in the written order,
does not (groups marked RANGE); the contract gives NONFINITE only for the result.

Left out on purpose because the contract does not decide them or no double arithmetic can meet the tolerance:
results that underflow (0, a subnormal or NONFINITE), null for an optional argument, humidity_ratio with p less
than 1 % above e, antoine_temperature where a is close to log10 p or the result is close to 0 (asserted by
`antoine_t_noise`), p equal to e (except t = 0 at 100 %, where e is the constant 611.2 itself, taken as the double), and every request that breaks two rules at once.
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

import mpmath

mpmath.mp.dps = 50
mp = mpmath.mpf

DIRECT = 1e-12          # relative accuracy of direct formulas
PER_ARG = 4e-16         # extra relative accuracy per unit of an exponential's argument
WET = 1e-10             # C

CASES = []
ERRORS = []


def M(x):
    """Exact value of a double / int / Fraction / decimal string as an mpmath number."""
    q = Fr(x)
    return mp(q.numerator) / q.denominator


R = M("8.31446261815324")
MA, MW = M("28.966"), M("18.015268")
EPS = MW / MA
T0 = M("273.15")
P0 = 101325
LN10 = mpmath.log(10)


def add(op, args, want, tol=0.0):
    CASES.append((op, args, want, tol))


def direct(op, args, value, rel=DIRECT):
    w = float(value)
    assert math.isfinite(w) and (w == 0 or abs(w) > 1e-300), (op, args, w)
    add(op, args, w, rel * abs(w))
    return w


def near(x, y, rel):
    return abs(x - y) <= rel * abs(y)


def solve(f, df, lo, hi):
    """Root of an increasing f with f(lo) < 0 <= f(hi): Newton, or halving when a step leaves the bracket."""
    lo, hi = mp(lo), mp(hi)
    if f(hi) == 0:
        return hi
    assert f(lo) < 0 < f(hi)
    x, last = (lo + hi) / 2, hi - lo
    for _ in range(600):
        v = f(x)
        if v == 0:
            return x
        if v < 0:
            lo = x
        else:
            hi = x
        step = -v / df(x)
        y = x + step
        if not lo < y < hi or abs(step) > last / 2:
            y = (lo + hi) / 2
        last, x = abs(y - x), y
        if last <= mp(10) ** -42 * max(1, abs(x)):
            break
    d = mp(10) ** -36 * max(1, abs(x))
    assert f(x - d) < 0 < f(x + d)
    return x


# ==========================================================================
# Ideal gas
# ==========================================================================


def gas_mass(p, v, t, m):
    return M(p) * M(v) * M(m) / (R * M(t)) / 1000


assert near(gas_mass(101325, 0.02241396954, 273.15, 1000), 1, 1e-9)              # CODATA molar volume: one mole
assert near(gas_mass(101325, 1, 288.15, 28.9644), mp("1.225"), 3e-5)            # Standard Atmosphere (its own R is 1.7e-5 lower)
for _args in [
        (101325, 0.02241396954, 273.15, 1000), (101325, 1, 288.15, 28.9644), (101325, 1, 273.15, 28.966),
        (100000, 0.0227109546, 273.15, 28.0134), (101325, 0.001, 293.15, 4.002602), (2e7, 0.05, 300, 31.998),
        (0, 1, 300, 29), (101325, 0, 300, 29), (0, 0, 300, 29), (1, 1, 1, 1), (101325, 1, 1e-9, 29), (101325, 1, 1e9, 29),
        (5, 3, 0.5, 1e-6), (1e-150, 1e-100, 300, 18), (1e150, 1e140, 300, 18), (1e300, 1e-300, 300, 18), (1e-5, 1e25, 2.7, 1.00784)]:
    direct("thermo.ideal_gas_mass", list(_args), gas_mass(*_args))
# RANGE: a product or quotient on the way leaves the double range, the result does not
for _args in [(1e200, 1e200, 1e150, 1e-50), (1e-200, 1e-200, 1e-150, 1e50), (1e308, 100, 1e5, 29), (1e200, 1e-200, 1e200, 1e150)]:
    direct("thermo.ideal_gas_mass", list(_args), gas_mass(*_args))

_rng = random.Random(22001)


def sig(x, n=6):
    return float(f"{x:.{n}g}")


for _i in range(14):
    _args = [sig(10 ** _rng.uniform(0, 8)), sig(10 ** _rng.uniform(-6, 4)), sig(_rng.uniform(50, 2000)), sig(_rng.uniform(2, 300))]
    direct("thermo.ideal_gas_mass", _args, gas_mass(*_args))

# ==========================================================================
# Clausius-Clapeyron and Antoine
# ==========================================================================


def cc_arg(t1, t2, latent):
    return M(latent) / R * (1 / M(t1) - 1 / M(t2))


def case_cc(p1, t1, t2, latent):
    x = cc_arg(t1, t2, latent)
    return direct("thermo.clausius_clapeyron", [p1, t1, t2, latent], M(p1) * mpmath.exp(x) if p1 else 0, DIRECT + PER_ARG * float(abs(x)))


assert near(case_cc(760, 329.65, 298.15, 31300), 227.1, 3e-3)                   # acetone: 227.1 mmHg at 25 C
assert near(case_cc(101325, 373.15, 363.15, 40660), 70500, 0.01)                # water at 90 C: about 70 kPa
for _args in [
        (101325, 373.15, 298.15, 40660), (1, 373.15, 393.15, 40660), (1, 353.25, 345, 30800), (611.2, 273.15, 263.15, 51059),
        (101325, 300, 300, 40660), (101325, 300, 350, 0), (101325, 300, 350, -40660), (101325, 350, 300, -40660), (0, 300, 350, 40660),
        (0, 350, 300, 1e6), (3.5, 300, 300, 1e300), (3.5, 300, 300, -1e308), (1, 300, 1e6, 40660), (1, 1e6, 300, 40660),
        (1, 4.2, 2.1, 83), (1e-290, 300, 400, 40660), (1e300, 300, 200, 40660), (1, 300, 600, 3.4e6), (1, 600, 300, 3.4e6),
        (1, 1e-3, 1.5e-3, 5), (2, 1e200, 3e200, 40660), (2, 300, 350, 1e-300), (2, 300, 350, -1e-12),
        # close temperatures and a large latent heat: 1/t2 - 1/t1 as written loses the digits, (t2 - t1)/(t1 t2) does not
        (1, 300, 300.0001, 1e10), (1, 300.0001, 300, 1e10), (1, 300, math.nextafter(300, 301), 1e16), (7, 1000, 1000.0000001, -2e13),
        (101325, 373.15, 373.1500001, 40660)]:
    case_cc(*_args)
# RANGE: the exponential alone overflows or underflows, or two temperatures multiply out of range
for _args in [(1e-300, 300, 600, 4e6), (1e300, 600, 300, 4e6), (0, 300, 600, 1e7), (2.5, 1e-200, 1e-200, 40660), (2.5, 1e-200, 2e-200, 1e-198)]:
    case_cc(*_args)
for _i in range(16):
    _t = sig(_rng.uniform(150, 700))
    case_cc(sig(10 ** _rng.uniform(-2, 6)), _t, sig(_t * _rng.uniform(0.6, 1.6)), sig(_rng.uniform(5e3, 1.5e5)))

ANTOINE = {                                     # a, b, c, lowest and highest temperature of the fit
    "water NIST 273-303 K, bar": (5.40221, 1838.675, -31.737, 273, 303),
    "water NIST 304-333 K, bar": (5.20389, 1733.926, -39.485, 304, 333),
    "water NIST 334-363 K, bar": (5.0768, 1659.793, -45.854, 334, 363),
    "water NIST 344-373 K, bar": (5.08354, 1663.125, -45.622, 344, 373),
    "water NIST 293-343 K, bar": (6.20963, 2354.731, 7.559, 293, 343),
    "water NIST 255.9-373 K, bar": (4.6543, 1435.264, -64.848, 255.9, 373),
    "water mmHg, C": (8.07131, 1730.63, 233.426, 1, 100),
    "water mmHg, C, above boiling": (8.14019, 1810.94, 244.485, 99, 374),
    "ethanol mmHg, C": (8.20417, 1642.89, 230.3, -57, 80),
    "ethanol mmHg, C, above boiling": (7.68117, 1332.04, 199.2, 77, 243),
}


def antoine_x(a, b, c, t):
    s = M(c) + M(t)
    assert s > 0
    return M(a) - M(b) / s


def antoine_p(a, b, c, t):
    return mpmath.exp(LN10 * antoine_x(a, b, c, t))


def case_ap(a, b, c, t):
    x = antoine_x(a, b, c, t)
    assert abs(a) < 500 and abs(x) < 309        # no cancellation of huge terms: the tolerance follows the result
    return direct("thermo.antoine_pressure", [a, b, c, t], mpmath.exp(LN10 * x), DIRECT + PER_ARG * float(abs(x) * LN10))


def antoine_t(a, b, c, p):
    """T = s - c where a - b/s = log10 p, s > 0; solved over u = ln s."""
    lp = mpmath.log10(M(p))
    sg = 1 if b > 0 else -1                     # a - b exp(-u) rises with u for b > 0, falls for b < 0
    aa, bb = M(a), M(b)
    assert (aa - lp) * bb > 0
    u = solve(lambda u: sg * (aa - lp - bb * mpmath.exp(-u)), lambda u: abs(bb) * mpmath.exp(-u), -1500, 1500)
    s = mpmath.exp(u)
    assert abs(s * (aa - lp) / bb - 1) < mp(10) ** -30          # closed form
    return s - M(c), s, lp


def antoine_t_noise(a, b, c, t, s, lp):
    """Relative error of the result that rounding of log10 p, the subtraction and the quotient to doubles can cause."""
    u = mp(2) ** -53
    return float(u * (abs(s) * (3 + (2 * abs(lp) + abs(M(a))) / abs(M(a) - lp)) + abs(M(c))) / abs(t))


def case_at(a, b, c, p, quiet=False):
    t, s, lp = antoine_t(a, b, c, p)
    if antoine_t_noise(a, b, c, t, s, lp) > DIRECT / 2:
        assert quiet, (a, b, c, p)
        return None
    return direct("thermo.antoine_temperature", [a, b, c, p], t)


assert near(case_ap(8.20417, 1642.89, 230.3, 78.32), 760, 1e-3) and near(case_ap(7.68117, 1332.04, 199.2, 78.32), 761, 1e-3)
assert near(case_ap(8.07131, 1730.63, 233.426, 100), 760, 1e-3)
assert near(case_at(8.07131, 1730.63, 233.426, 760), 100, 1e-3) and near(case_at(8.20417, 1642.89, 230.3, 760), 78.32, 1e-3)
for _a, _b, _c, _lo, _hi in ANTOINE.values():
    for _t in (_lo, sig((_lo + _hi) / 2 + 0.37), _hi):
        case_at(_a, _b, _c, sig(case_ap(_a, _b, _c, _t)), quiet=True)
for _args in [
        (0, 0, 0, 1), (2, 0, 5, 1), (2, 0, -5, 1e6), (2, 3, 0, 1), (-2, -3, 0, 1), (2, -3, 1, 1), (308.25, 0, 0, 1), (-299, 0, 0, 1),
        (300, 1, 0, 1), (0, 280, 0, 1), (0, -300, 0, 1), (5, 1e-14, -45.622, math.nextafter(45.622, 46)), (5, 1000, 1e300, 1e300),
        (5, 1e300, 0, 1e298), (5, 1e-300, 0, 1e-300), (8.07131, 1730.63, 233.426, 1e15), (8.07131, 1730.63, 233.426, -226),
        (8.07131, 1730.63, 0.0, 293.15), (5.40221, 1838.675, -31.737, 32.737 + 6)]:
    case_ap(*_args)
for _args in [
        (8.07131, 1730.63, 233.426, 1), (8.07131, 1730.63, 233.426, 1e-300), (8.07131, 1730.63, 233.426, 5e-324), (8.07131, 1730.63, 233.426, 1e8),
        (8.07131, -1730.63, 233.426, 1e300), (8.07131, -1730.63, 233.426, 1e9), (0, 5, 0, 0.1), (0, -5, 0, 10), (0, -5, 3, 1.7e308),
        (3, 10, 0, 1), (3, -10, 0, 2000.5), (-3, -10, 0, 1), (-3, 10, 2, 1e-5), (5, 1e300, 0, 1), (5, 1e-290, 0, 10), (5, 1000, 1e10, 1),
        (1e300, 1e300, -5, 1), (1e-9, 1e-9, 0, 1), (4.6543, 1435.264, -64.848, 1.01325), (5.40221, 1838.675, -31.737, 0.006112)]:
    case_at(*_args)
add("thermo.antoine_temperature", [2, 200, 100, 1], 0.0)                         # every step is exact
for _i in range(12):
    _a, _b, _c = sig(_rng.uniform(3, 12)), sig(_rng.uniform(200, 4000)), sig(_rng.uniform(-80, 260))
    case_ap(_a, _b, _c, sig(_rng.uniform(100, 500) - _c))
    case_at(_a, _b, _c, sig(10 ** _rng.uniform(-6, _a - 1)), quiet=True)

# ==========================================================================
# Saturation, dew point, relative humidity
# ==========================================================================
W1, W2, I1, I2, E0 = M("17.62"), M("243.12"), M("22.46"), M("272.62"), M("611.2")


def ln_sat(t, over="water"):
    """ln(es / 611.2 Pa); t exact (mpf)."""
    a, b = (W1, W2) if over == "water" else (I1, I2)
    return a * t / (b + t)


def sat(t, over="water"):
    return E0 * mpmath.exp(ln_sat(t, over))


# The WebBook curve for water and the Magnus form, two unrelated fits, agree within the 0.6 % the Guide states.
for _t in (1, 10, 20, 29):
    assert near(sat(mp(_t)), 1e5 * antoine_p(5.40221, 1838.675, -31.737, _t + 273.15), 0.006)
for _t in (-45, -44.999999, -40, -30.5, -20, -10, -1, -1e-9, 0, 1e-300, 1e-9, 0.01, 1, 5, 10, 15, 20, 25, 30, 37, 45.5, 50, 59.999999, 60):
    direct("thermo.saturation_vapor_pressure", [_t] if len(CASES) % 2 else [_t, "water"], sat(M(_t)))
direct("thermo.saturation_vapor_pressure", [20], sat(mp(20)))
direct("thermo.saturation_vapor_pressure", [20, "water"], sat(mp(20)))
for _t in (-65, -64.999999, -55.5, -45, -40, -30, -20, -10, -5, -1, -0.01, -1e-9, 0):
    direct("thermo.saturation_vapor_pressure", [_t, "ice"], sat(M(_t), "ice"))

SAT_NEAR = (99, 99.99, 99.9999999, 99.9999999999, math.nextafter(100, 0))


def dew(t, rh):
    if rh == 100:
        return M(t)
    target = mpmath.log(M(rh) / 100) + ln_sat(M(t))
    td = solve(lambda x: ln_sat(x) - target, lambda x: W1 * W2 / (W2 + x) ** 2, -W2 + mp(10) ** -6, M(t))
    assert abs(td - W2 * target / (W1 - target)) < mp(10) ** -30                 # closed form
    return td


def case_dew(t, rh):
    w = float(dew(t, rh))
    add("thermo.dew_point", [t, rh], w, 1e-11 + 1e-12 * abs(w))
    return w


assert abs(case_dew(20, 50) - 9.3) < 0.05 and abs(case_dew(25, 60) - 16.7) < 0.05
for _t in (-45, -20.5, 0, 0.1, 20, 37.7, 60):
    for _rh in (100, 1e-300, 1e-12, 0.01, 5, 73.2) + SAT_NEAR[2:3]:
        case_dew(_t, _rh)
for _t in (-10, 21.3, 55):
    for _rh in SAT_NEAR:
        case_dew(_t, _rh)
case_dew(20, 5e-324)                            # rh > 0 is the only lower limit; rh / 100 alone rounds to 0
case_dew(1e-9, 99.9999999)
case_dew(9.254294282076, 100)
case_dew(9.6, 53.2)
case_dew(5.0, 70.05)                            # dew point close to 0 C
for _i in range(12):
    case_dew(sig(_rng.uniform(-45, 60)), sig(_rng.uniform(1, 100)))


def rel_hum(t, td):
    return 100 * sat(M(td)) / sat(M(t))


for _t, _td in [
        (20, 9.3), (20, 20), (0, 0), (-45, -45), (60, 60), (60, -45), (0, -45), (-44.9, -45), (60, 0), (1, 0), (1e-9, 0), (0, -1e-9),
        (25, 16.7), (30, 29.999999999), (30, math.nextafter(30, 0)), (-20, -20.0000001), (-10, -30), (35, 24.5), (59.9, 59.8), (12.5, -3.25),
        (0, -5e-324), (40, 1e-300)]:
    direct("thermo.relative_humidity", [_t, _td], rel_hum(_t, _td))
for _i in range(12):
    _t = sig(_rng.uniform(-40, 60))
    _td = sig(_rng.uniform(-45, _t))
    direct("thermo.relative_humidity", [_t, _td], rel_hum(_t, _td))

# ==========================================================================
# Humid air
# ==========================================================================


def vap(t, rh):
    return M(rh) / 100 * sat(M(t))


def hum_ratio(t, rh, p=P0):
    e = vap(t, rh)
    assert M(p) > e and (e == 0 or M(p) / e > mp("1.0099"))
    return EPS * e / (M(p) - e)


def moist(t, rh, p=P0):
    e = vap(t, rh)
    assert M(p) > e
    return ((M(p) - e) * MA + e * MW) / 1000 / (R * (M(t) + T0))


assert near(EPS, mp("0.621945"), 1e-6)                                          # ASHRAE Fundamentals
assert near(moist(0, 0), mp("1.2929"), 1e-3) and near(moist(20, 0), mp("1.2041"), 1e-3)
AIR = [
    (20, 50), (20, 0), (20, 100), (0, 0), (0, 100), (-45, 0), (-45, 100), (60, 0), (60, 100), (25, 60), (35, 90), (-20, 80), (15, 1e-12),
    (30, 99.9999999), (20, 50, 101325), (20, 50, 100000), (20, 50, 84500), (10, 40, 1.5e7), (-45, 100, 22000), (60, 100, 101325.5),
    (0, 100, 1000), (0, 50, 310), (20, 50, 1e10), (0, 0, 1), (20, 0, 1e-200), (20, 1e-290, 1000), (55, 1e-5, 1)]
for _args in AIR:
    direct("thermo.humidity_ratio", list(_args), hum_ratio(*_args))
    direct("thermo.moist_air_density", list(_args), moist(*_args))
for _t, _rh in [(20, 50), (60, 100), (-45, 100), (0, 30)]:                       # p slightly above e
    _e = float(vap(_t, _rh))
    direct("thermo.humidity_ratio", [_t, _rh, sig(_e * 1.0105, 9)], hum_ratio(_t, _rh, sig(_e * 1.0105, 9)))
    direct("thermo.moist_air_density", [_t, _rh, _e * 1.0000001], moist(_t, _rh, _e * 1.0000001))
direct("thermo.moist_air_density", [20, 50, 1e308], moist(20, 50, 1e308))        # RANGE: p x 28.966 overflows
direct("thermo.moist_air_density", [-45, 0, 1.7e308], moist(-45, 0, 1.7e308))
for _i in range(12):
    _args = [sig(_rng.uniform(-45, 60)), sig(_rng.uniform(0, 100)), sig(_rng.uniform(30000, 110000))]
    direct("thermo.humidity_ratio", _args, hum_ratio(*_args))
    direct("thermo.moist_air_density", _args, moist(*_args))

# --- wet bulb ----------------------------------------------------------------------------------------
PSY, PSY_T = M("6.53e-4"), M("0.000944")


def wet_residual(tw, t, e, p):
    return sat(tw) - PSY * (1 + PSY_T * tw) * p * (t - tw) - e


def wet_slope(tw, t, p):
    return sat(tw) * W1 * W2 / (W2 + tw) ** 2 + PSY * p * (1 + 2 * PSY_T * tw - PSY_T * t)


def wet(t, rh, p=P0):
    tt, pp, e = M(t), M(p), vap(t, rh)
    assert pp > 0 and pp >= e
    if rh == 100:
        return tt
    # the slope is positive on the whole interval: 1 + 2 k tw - k t > 1 - 0.460 - 0.057 for tw > -243.12, t <= 60
    return solve(lambda x: wet_residual(x, tt, e, pp), lambda x: wet_slope(x, tt, pp), -W2 + mp(10) ** -6, tt)


def case_wet(*args):
    w = float(wet(*args))
    add("thermo.wet_bulb", list(args), w, WET)
    return w


assert abs(case_wet(20, 50) - 13.7) < 0.2                                       # Stull 2011: 13.7 C; fit error up to 1 C
for _t in (-45, -20.5, -5, 0, 5.5, 20, 40, 60):
    for _rh in (0, 1e-9, 12.5, 50, 88, 99.9999999, 100):
        if (_t, _rh) != (20, 50):
            case_wet(_t, _rh)
for _args in [
        (20, 50, 101325), (20, 50, 70000), (20, 50, 108000), (35, 20, 84500), (-10, 70, 50000), (20, 50, 1200), (60, 100, 101325),
        (60, 100, 20000), (0, 99, 611.2), (20, 0, 1000), (20, 0, 1), (20, 0, 1e-6), (20, 0, 1e-200),
        (60, 0, 1e-300), (-45, 0, 1e-3), (20, 50, 1e7), (20, 50, 1e12), (20, 50, 1e300), (-45, 0, 1e300), (20, 1e-300, 101325),
        (20, 1e-300, 1e-290), (45, 0.001, 0.5), (30, math.nextafter(100, 0)), (30, 99.9999999999, 90000), (60, 99.9999999, 1e6), (1e-9, 60)]:
    case_wet(*_args)
add("thermo.wet_bulb", [0, 100, 611.2], 0.0, WET)                               # p = e is allowed
for _i in range(20):
    case_wet(sig(_rng.uniform(-45, 60)), sig(_rng.uniform(0, 100)), sig(_rng.uniform(30000, 110000)))

# ==========================================================================
# ERRORS
# ==========================================================================
GOOD = {                                        # the longest valid request, and how many arguments are required
    "thermo.ideal_gas_mass": ([101325, 1, 300, 29], 4),
    "thermo.clausius_clapeyron": ([101325, 373.15, 350, 40660], 4),
    "thermo.antoine_pressure": ([8.07131, 1730.63, 233.426, 50], 4),
    "thermo.antoine_temperature": ([8.07131, 1730.63, 233.426, 500], 4),
    "thermo.saturation_vapor_pressure": ([-10, "ice"], 1),
    "thermo.dew_point": ([20, 50], 2),
    "thermo.relative_humidity": ([20, 10], 2),
    "thermo.humidity_ratio": ([20, 50, 101325], 2),
    "thermo.moist_air_density": ([20, 50, 101325], 2),
    "thermo.wet_bulb": ([20, 50, 101325], 2),
}


def bad(op, pos, value, code):
    args = list(GOOD[op][0])
    args[pos] = value
    ERRORS.append((op, args, code))


_k = 0
for _op, (_good, _need) in GOOD.items():
    ERRORS += [(_op, [], "ARG"), (_op, _good[:_need - 1], "ARG"), (_op, _good + [1], "ARG")]
    for _i, _v in enumerate(_good):
        _pool = [5, True, ["ice"]] if isinstance(_v, str) else [True, "5", [5], None]
        for _j in range(2):
            _x = _pool[(_k + _j) % len(_pool)]
            if _x is None and _i >= _need:      # null for an optional argument is not decided by the contract
                _x = "x"
            bad(_op, _i, _x, "TYPE")
        _k += 1

for _i in (2, 3):
    for _v in (0, -1, -1e-300):
        bad("thermo.ideal_gas_mass", _i, _v, "DOMAIN")
bad("thermo.ideal_gas_mass", 0, -1, "DOMAIN")
bad("thermo.ideal_gas_mass", 1, -1e-9, "DOMAIN")
bad("thermo.clausius_clapeyron", 0, -1, "DOMAIN")
for _i in (1, 2):
    for _v in (0, -300, -1e-9):
        bad("thermo.clausius_clapeyron", _i, _v, "DOMAIN")
ERRORS += [("thermo.antoine_pressure", _a, "DOMAIN") for _a in (
    [8, 1700, 233, -233], [8, 1700, 233, -234], [8, 1700, -45.622, 45.622], [8, 1700, -45.622, math.nextafter(45.622, 0)],
    [8, -1700, 0, 0], [8, 0, 0, -1], [8, 0, 5, -5])]
ERRORS += [("thermo.antoine_temperature", _a, "DOMAIN") for _a in (
    [8, 1700, 233, 0], [8, 1700, 233, -5], [8, 1700, 233, -1e-300],
    [2, 1700, 233, 100], [0, 1700, 233, 1], [0, -1700, 233, 1],                 # a = log10 p
    [8, 0, 233, 100], [2, 1700, 233, 1000], [-1, 1700, 233, 1], [8, -1700, 233, 100], [-3, 5, 0, 0.01])]
for _v in (-45.0000001, math.nextafter(-45, -46), 60.0000001, math.nextafter(60, 61), -273.15, 100, 1e300, -243.12, -300):
    ERRORS.append(("thermo.saturation_vapor_pressure", [_v], "DOMAIN"))
for _v in (-46, 61):
    ERRORS.append(("thermo.saturation_vapor_pressure", [_v, "water"], "DOMAIN"))
for _v in (-65.0000001, math.nextafter(-65, -66), 1e-9, 5, 20, -272.62, -300):
    ERRORS.append(("thermo.saturation_vapor_pressure", [_v, "ice"], "DOMAIN"))
for _v in ("Water", "ICE", "", "ice ", "steam", "liquid"):
    ERRORS.append(("thermo.saturation_vapor_pressure", [-10, _v], "NAME"))
for _op in ("thermo.dew_point", "thermo.humidity_ratio", "thermo.moist_air_density", "thermo.wet_bulb"):
    for _v in (-45.0000001, -60, 60.0000001, 75):
        ERRORS.append((_op, [_v, 50], "DOMAIN"))
    for _v in (-1, -1e-300, 100.0000001, math.nextafter(100, 101), 150):
        ERRORS.append((_op, [20, _v], "DOMAIN"))
ERRORS.append(("thermo.dew_point", [20, 0], "DOMAIN"))
for _args in ([20, 20.0000001], [20, 25], [20, math.nextafter(20, 21)], [20, -45.0000001], [20, -60], [60.0000001, 20], [75, 20], [0, 1e-300]):
    ERRORS.append(("thermo.relative_humidity", _args, "DOMAIN"))
for _op in ("thermo.humidity_ratio", "thermo.moist_air_density", "thermo.wet_bulb"):
    ERRORS += [(_op, [20, 0, 0], "DOMAIN"), (_op, [20, 0, -1], "DOMAIN"), (_op, [20, 50, 1000], "DOMAIN"), (_op, [60, 100, 19000], "DOMAIN"),
               (_op, [0, 100, 611.1], "DOMAIN"), (_op, [20, 50, -101325], "DOMAIN")]
for _op in ("thermo.humidity_ratio", "thermo.moist_air_density"):               # p = e = 611.2 Pa exactly; wet_bulb allows it
    ERRORS.append((_op, [0, 100, 611.2], "DOMAIN"))
assert 1000 < vap(20, 50) and 19000 < vap(60, 100) < 20000
ERRORS += [
    ("thermo.ideal_gas_mass", [1e300, 1e300, 300, 29], "NONFINITE"), ("thermo.ideal_gas_mass", [1e5, 1e5, 1e-305, 29], "NONFINITE"),
    ("thermo.ideal_gas_mass", [1e200, 1, 300, 1e200], "NONFINITE"),
    ("thermo.clausius_clapeyron", [1, 300, 600, 1e9], "NONFINITE"), ("thermo.clausius_clapeyron", [1, 600, 300, -1e9], "NONFINITE"),
    ("thermo.clausius_clapeyron", [1e308, 300, 350, 40660], "NONFINITE"), ("thermo.antoine_pressure", [309, 0, 1, 1], "NONFINITE"),
    ("thermo.antoine_pressure", [308.3, 0, 1, 1], "NONFINITE"), ("thermo.antoine_pressure", [8, -1e6, 0, 1], "NONFINITE"),
    ("thermo.antoine_temperature", [0.1, 1e308, 0, 1], "NONFINITE"), ("thermo.antoine_temperature", [1, 1e308, -1.7e308, 1], "NONFINITE"),
]

# ==========================================================================
# PROPERTIES (fixed seeds)
# ==========================================================================


def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else ("ERR", v)


def _num(*xs):
    return all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in xs)


def _close(a, b, rel, a_tol=0.0):
    return _num(a, b) and abs(a - b) <= rel * max(abs(a), abs(b)) + a_tol


def _air(rng):
    return rng.uniform(-45, 60), rng.choice([rng.uniform(1, 100), rng.uniform(0.01, 5), 100 - 10 ** rng.uniform(-9, 0)]), rng.uniform(25000, 120000)


def prop_dew_point_and_relative_humidity(run):
    """relative_humidity(t, dew_point(t, rh)) = rh, and dew_point(t, relative_humidity(t, td)) = td."""
    rng, out = random.Random(22011), []
    for _ in range(80):
        t, rh, _ = _air(rng)
        td = _ok(run, "thermo.dew_point", [t, rh])
        if not _num(td) or td > t + 2e-10:
            out.append(f"dew_point {t} {rh}: {td}")
        elif -45 <= td <= t:
            back = _ok(run, "thermo.relative_humidity", [t, td])
            if not _close(back, rh, 0.11 * (1e-11 + 1e-12 * abs(td)) + 2e-12):   # d ln es / dt is at most 0.110 above -45 C
                out.append(f"rh(t, dew_point({t}, {rh}) = {td}) = {back}")
        d = rng.uniform(-45, t)
        h = _ok(run, "thermo.relative_humidity", [t, d])
        back = _ok(run, "thermo.dew_point", [t, h]) if _num(h) and h <= 100 else d if _close(h, 100, 1e-12) else h
        if not _close(back, d, 1e-12, 5e-11):   # d t / d ln es is at most 21.5 C below 60 C
            out.append(f"dew_point({t}, rh = {h}) = {back}, not {d}")
    return out


def prop_dew_point_equal_vapour_pressure(run):
    """The saturation pressure at the dew point is rh/100 of that at the air temperature (engine's own values)."""
    rng, out = random.Random(22012), []
    for _ in range(50):
        t = rng.uniform(-20, 60)
        rh = rng.uniform(20, 100)
        td = _ok(run, "thermo.dew_point", [t, rh])
        a = _ok(run, "thermo.saturation_vapor_pressure", [t])
        b = _ok(run, "thermo.saturation_vapor_pressure", [td, "water"]) if _num(td) else td
        if not _num(a, b) or not _close(b, rh / 100 * a, 1e-11):
            out.append(f"es(dew_point({t}, {rh}) = {td}) = {b}, es = {a}")
    return out


def prop_ice_below_water(run):
    """es over ice is below es over water under 0 C, equal at 0 C; both rise with temperature."""
    out = []
    for over, lo, hi in (("water", -45, 60), ("ice", -65, 0)):
        v = [_ok(run, "thermo.saturation_vapor_pressure", [lo + (hi - lo) * i / 60, over]) for i in range(61)]
        if not _num(*v) or any(y <= x for x, y in zip(v, v[1:])):
            out.append(f"not increasing over {over}: {v}")
    for i in range(46):
        w, c = (_ok(run, "thermo.saturation_vapor_pressure", [-i, s]) for s in ("water", "ice"))
        if not _num(w, c) or (c >= w if i else not _close(w, c, 2e-12)):
            out.append(f"{-i} C: water {w}, ice {c}")
    return out


def prop_antoine_round_trip(run):
    """antoine_temperature(antoine_pressure(T)) = T for published coefficients."""
    rng, out = random.Random(22013), []
    for name, (a, b, c, lo, hi) in ANTOINE.items():
        for _ in range(8):
            t = rng.uniform(lo, hi)
            p = _ok(run, "thermo.antoine_pressure", [a, b, c, t])
            back = _ok(run, "thermo.antoine_temperature", [a, b, c, p]) if _num(p) else p
            s = c + t                           # dT = s^2 / b dlog10 p
            if not _close(back, t, 2e-12, 2e-12 * s * s / b + 3e-15 * s * (1 + a * s / b)):
                out.append(f"{name}: T {t} -> p {p} -> {back}")
    return out


def prop_clausius_clapeyron_laws(run):
    """Reversible, transitive, proportional to p1, and the same curve as Antoine with c = 0, b = L / (R ln 10)."""
    rng, out = random.Random(22014), []
    for _ in range(50):
        p, latent = 10 ** rng.uniform(0, 6), rng.uniform(-2e4, 9e4)
        t1, t2, t3 = (rng.uniform(200, 600) for _ in range(3))
        q = _ok(run, "thermo.clausius_clapeyron", [p, t1, t2, latent])
        if not _num(q):
            out.append(f"clausius {p} {t1} {t2} {latent}: {q}")
            continue
        b = latent / (8.31446261815324 * math.log(10))
        for name, x, y in (
                ("back", _ok(run, "thermo.clausius_clapeyron", [q, t2, t1, latent]), p),
                ("via t3", _ok(run, "thermo.clausius_clapeyron", [q, t2, t3, latent]), _ok(run, "thermo.clausius_clapeyron", [p, t1, t3, latent])),
                ("scaled", _ok(run, "thermo.clausius_clapeyron", [8 * p, t1, t2, latent]), 8 * q),
                ("sign of L", _ok(run, "thermo.clausius_clapeyron", [p, t2, t1, -latent]), q),
                ("antoine", _ok(run, "thermo.antoine_pressure", [math.log10(p) + b / t1, b, 0, t2]), q)):
            if not _close(x, y, 5e-12):
                out.append(f"clausius {name} {p} {t1} {t2} {t3} {latent}: {x} != {y}")
    return out


def prop_ideal_gas_laws(run):
    """mass is proportional to V, halves when T doubles, and p and M can change places."""
    rng, out = random.Random(22015), []
    for _ in range(50):
        p, v, t, m = 10 ** rng.uniform(0, 8), 10 ** rng.uniform(-6, 4), rng.uniform(20, 3000), rng.uniform(1, 400)
        k, d = _ok(run, "thermo.ideal_gas_mass", [p, v, t, m]), _ok(run, "thermo.ideal_gas_mass", [p, 1, t, m])
        k2, d2 = _ok(run, "thermo.ideal_gas_mass", [p, v, 2 * t, m]), _ok(run, "thermo.ideal_gas_mass", [m, 1, t, p])
        if not _num(k, d, k2, d2) or not (_close(k, d * v, 3e-12) and _close(k, 2 * k2, 2e-12) and _close(d, d2, 2e-12)):
            out.append(f"ideal gas {p} {v} {t} {m}: {k} {d} {k2} {d2}")
    return out


def prop_moist_air_is_a_mixture(run):
    """Density = dry air at p - e plus vapour at e (Dalton); the vapour / dry air ratio is humidity_ratio."""
    rng, out = random.Random(22016), []
    for _ in range(50):
        t, rh, p = _air(rng)
        es = _ok(run, "thermo.saturation_vapor_pressure", [t])
        w, rho = _ok(run, "thermo.humidity_ratio", [t, rh, p]), _ok(run, "thermo.moist_air_density", [t, rh, p])
        if not _num(es, w, rho):
            out.append(f"air {t} {rh} {p}: {es} {w} {rho}")
            continue
        e = rh / 100 * es
        dry = _ok(run, "thermo.ideal_gas_mass", [p - e, 1, t + 273.15, 28.966])
        wet_part = _ok(run, "thermo.ideal_gas_mass", [e, 1, t + 273.15, 18.015268])
        if not _num(dry, wet_part) or not _close(dry + wet_part, rho, 4e-12) or not _close(wet_part / dry, w, 5e-12):
            out.append(f"air {t} {rh} {p}: dry {dry} vapour {wet_part}, density {rho}, ratio {w}")
        less = _ok(run, "thermo.moist_air_density", [t, rh / 2, p])
        if not _num(less) or e / p > 1e-9 and less <= rho:
            out.append(f"drier air must be denser: {t} {rh} {p}: {less} <= {rho}")
    return out


def prop_wet_bulb_between(run):
    """dew point <= wet bulb <= air temperature, strictly between when the air is not nearly saturated."""
    rng, out = random.Random(22017), []
    for _ in range(80):
        t, rh, p = _air(rng)
        w, d = _ok(run, "thermo.wet_bulb", [t, rh, p]), _ok(run, "thermo.dew_point", [t, rh])
        if not _num(w, d) or not d - 2e-10 <= w <= t + 1e-10 or rh < 99 and not d < w < t:
            out.append(f"{t} C {rh} % {p} Pa: dew point {d}, wet bulb {w}")
    return out


def prop_wet_bulb_solves_equation(run):
    """The exact residual of the psychrometer equation at the returned value is within slope x 1e-10 C of 0."""
    rng, out = random.Random(22018), []
    for i in range(80):
        t, rh, p = _air(rng)
        if i % 4 == 0:
            rh, p = rh / 100, 10 ** rng.uniform(3, 9)
        w = _ok(run, "thermo.wet_bulb", [t, rh, p])
        if not _num(w) or not -243 < w < 61:
            out.append(f"wet_bulb {t} {rh} {p}: {w}")
            continue
        with mpmath.workdps(40):
            r, s = wet_residual(M(w), M(t), vap(t, rh), M(p)), wet_slope(M(w), M(t), M(p))
            if abs(r / s) > 1.01 * WET:
                out.append(f"wet_bulb {t} {rh} {p}: {w} is off by {float(r / s)} C")
    return out


def prop_wet_bulb_monotonic(run):
    """The wet bulb rises with humidity, with temperature and with pressure."""
    rng, out = random.Random(22019), []
    for _ in range(30):
        t, rh, p = rng.uniform(-45, 55), rng.uniform(1, 90), rng.uniform(25000, 110000)
        v = [_ok(run, "thermo.wet_bulb", a) for a in ([t, rh, p], [t, rh + 5, p], [t + 1, rh, p], [t, rh, 1.2 * p])]
        if not _num(*v) or not v[0] < min(v[1:]):
            out.append(f"wet_bulb {t} {rh} {p}: {v}")
    return out


def prop_defaults(run):
    """Leaving out the pressure means 101325 Pa, leaving out the surface means water."""
    rng, out = random.Random(22020), []
    for _ in range(15):
        t, rh, _ = _air(rng)
        for op, short, full in (("thermo.humidity_ratio", [t, rh], [t, rh, 101325]), ("thermo.moist_air_density", [t, rh], [t, rh, 101325]),
                                ("thermo.wet_bulb", [t, rh], [t, rh, 101325]), ("thermo.saturation_vapor_pressure", [t], [t, "water"])):
            a, b = _ok(run, op, short), _ok(run, op, full)
            if not _num(a, b) or a != b:
                out.append(f"{op} {short}: {a} != {b}")
    return out


PROPERTIES = [prop_dew_point_and_relative_humidity, prop_dew_point_equal_vapour_pressure, prop_ice_below_water, prop_antoine_round_trip,
              prop_clausius_clapeyron_laws, prop_ideal_gas_laws, prop_moist_air_is_a_mixture, prop_wet_bulb_between,
              prop_wet_bulb_solves_equation, prop_wet_bulb_monotonic, prop_defaults]
