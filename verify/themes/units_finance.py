"""Theme v2.11 Units, percentages and finance - unit.* (24 visible ops), pct.* (9 ops), fin.* (29 ops).

Declared in src/registry.rs (pct.of .. pct.apply, fin.simple_interest .. fin.real_rate, unit.length ..
unit.illuminance; argument names there, no V15_SIGNATURES overlay) plus four unit ops declared in
src/registry_v15.rs (unit.mm_to_inch_fraction, unit.inch_fraction_to_mm, unit.deg_to_dms,
unit.dms_to_deg - yk.find shows them, so they are covered); summaries in V15_SUMMARIES. None of these
ops is in V15_HIDDEN (the hidden data.*_to_* and time.*_to_* conversions are aliases OF unit.data /
unit.time and are not covered). Implemented in src/practical.rs (the 58 registry.rs ops) and
src/cad_std_v15.rs (the four v1.5 ops). No v1.5 guard (src/guards_v15.rs) and no fixes_* layer touches
these families.

References, never copied from the engine. Units: exact factors from their definitions (NIST SP 811
Appendix B / SI Brochure 9th ed.): international inch 0.0254 m, foot 0.3048, yard 0.9144, mile
1609.344, pound 0.45359237 kg, ounce = lb/16, standard gravity 9.80665, pound-force = lb g_n =
4.4482216152605 N, US gallon 231 in^3 = 3.785411784 L, international acre 43560 ft^2, knot 1852/3600
m/s, mechanical horsepower 550 ft lbf/s, psi = lbf/in^2 = 6894.757293168361... Pa, atm 101325 Pa,
calorie = THERMOCHEMICAL 4.184 J (the engine's choice; the IT calorie 4.1868 J is not offered), footcandle
= lm/ft^2, temperature offsets 273.15 and 32 with 9/5 exact - all as fractions.Fraction, the input taken
as its exact binary value, correctly rounded once. pct.*: exact Fraction arithmetic. fin.*: mpmath at 50
digits on the exact binary inputs, from the spreadsheet definitions (Excel / LibreOffice SLN, SYD, DDB,
EFFECT, NOMINAL, PV/FV/PMT with type 0); IRR from mpmath polyroots of sum c_t x^t, x = 1/(1+r)
(findroot on a scanned bracket for series longer than 25 flows with one sign change); deg/dms and
inch fractions by Fraction from the documented rules.

Conventions found in the code:
- unit.* (except temp): value x f_from / f_to with one factor table per op; unit names are matched
  ASCII-case-insensitively ("KM", "Mi", "oz"), no trimming, no synonyms ("meter", "degree" are UNIT); a
  unit of another table is UNIT. Names: length m km cm mm in ft yd mi; mass kg g mg lb oz; data B KB MB
  GB TB (SI, 1000^k) KiB MiB GiB TiB (1024^k) bit; time s ms us ns min h day week (no month / year);
  area m2 km2 cm2 mm2 ft2 acre ha; volume m3 L mL cm3 ft3 gal_us; speed mps kmh mph knot fps; angle rad
  deg turn (deg = fl(pi)/180, turn = fl(2 pi)); frequency Hz kHz MHz GHz; pressure Pa kPa MPa bar atm psi;
  energy J kJ MJ Wh kWh cal kcal; power W kW MW hp (mechanical, not metric PS); force N kN MN dyn lbf kgf;
  torque Nm kNm lbft lbin; density kgm3 gcm3 gL lbft3 lbin3; flow m3s m3h Ls Lmin gpm (US) cfm;
  acceleration mps2 g ftps2 gal (Galileo); charge C mC uC Ah mAh; illuminance lux phot footcandle nox.
  Every factor except psi is the correctly rounded exact definition (checked at import against the
  Fraction tables); psi is truncated (KNOWN_DEFECT).
- unit.temp: only the letters C, F, K in either case; conversion goes through Celsius ((x - 32) 5/9,
  x - 273.15). DOMAIN only for a negative kelvin input or output; below-absolute-zero Celsius /
  Fahrenheit values convert silently (KNOWN_DEFECT). -273.15 C -> 0 K exactly.
- unit.mm_to_inch_fraction(mm, max_denominator): denominator a power of two 2..1024 (16.0 accepted;
  3, 10, 2048, 16.5 DOMAIN); result {text, inches, error_mm} with text W-N/D" reduced to lowest terms
  (1/2", 1", 1-3/16"), negative values prefixed "-" (never "-0"), error_mm = inches x 25.4 - mm; nearest
  multiple of 1/den with an exact half rounded away from zero - the engine's mm / 25.4 x den product
  lands on the tie for the decimal inputs tried (0.79375 mm at den 16 -> 1/16"), so ties are referenced
  on the decimal value as written. More than 1e12 units is DOMAIN.
- unit.inch_fraction_to_mm(text): W, N/D, W-N/D, W N/D, decimals, an optional leading "-" and trailing
  '"', 'in' or 'inch'; evaluated as inches x 254 / 10 (exact for binary fractions: 1-3/16" = 30.1625).
  Unparseable text, D <= 0, a negative component inside the text -> DOMAIN; "1e400" / "inf" NONFINITE.
- unit.deg_to_dms(deg): {negative, degrees, minutes, seconds, text}; seconds rounded to 1e-6 arc-second
  (micro-arc-seconds rounded half away from zero, so 0.9999999999 carries to 1 deg 0' 0"); the sign is a
  separate flag so -0 deg 30' is expressible; text is d deg m' s" with Rust's f64 Display for s. |deg| above
  ~2.5e6 (9e15 micro-arc-seconds) is DOMAIN.
- unit.dms_to_deg(d, m, s): |m| < 60 and |s| < 60 else DOMAIN; d may be fractional or > 360; the result
  is -(|d| + |m|/60 + |s|/3600) if ANY component is negative (including d = -0.0), so (10, -30, 0) gives
  -10.5 - the documented rule.
- pct.*: of = v p / 100; change = (new - old) / old x 100 (signed, divided by old not |old|: -100 -> -50
  is -50 %), DIV0 for old = 0; diff = |a - b| / ((|a| + |b|) / 2) x 100, DIV0 for a = b = 0; increase /
  decrease = v (1 +- p/100), any p (decrease by > 100 % goes negative); ratio = part / whole x 100, DIV0
  for whole = 0; reverse = final / (1 + p/100), the inverse of increase, DIV0 for p = -100; point_change =
  b - a (percentage points); apply compounds successive changes in order ([10, -10] on 100 -> 99), EMPTY
  for [], LIMIT above 100,000 elements. fin.roi is pct.change, fin.discount is pct.decrease (properties).
- fin.* rates are PERCENT per period ("rate_percent") except loan_* / amort_* whose rate is ANNUAL percent
  with MONTHLY payments, r = annual / 1200. All results are POSITIVE amounts (no Excel cash-flow sign
  convention): loan_payment(200000, 6, 360) = 1199.10 where Excel PMT gives -1199.10; annuity_pv /
  annuity_fv are ordinary annuities (payments at period END, Excel type 0; no type-1 variant exists);
  r = 0 is handled as the limit (p / n, pmt n). simple_interest and compound return the FINAL AMOUNT
  (principal included), not the interest. compound(p, r, n, t) = p (1 + r/(100 n))^(n t) with any real
  n > 0, t; present_value / future_value take any real n (negative n allowed). No continuous-compounding
  op, no XNPV / XIRR, no day-count convention exists in these families (nothing to test for them).
- fin.npv(rate, flows): the FIRST flow is at t = 0 and NOT discounted (registry summary: "first cash flow
  at t=0") - numpy_financial.npv, NOT Excel NPV (which discounts the first value one period; Excel NPV =
  this / (1 + r)). fin.irr(flows): first flow at t = 0, bisection on r in [-99.99 %, 1000 %] with 200 steps;
  no sign change of NPV over the bracket -> NO_CONVERGE (also for a root outside it, e.g. [-1, 100] =
  9900 %), fewer than 2 flows DOMAIN; both share EMPTY / LIMIT (100,000) / TYPE for the array.
- fin.loan_payment reads months with as_u64 (JSON non-negative integer only: 12.0, -12, 12.5 are TYPE);
  loan_total_interest / loan_balance / amort_* read every count with count() (whole-number doubles
  accepted, fractions / negatives / > 1e9 DOMAIN). amort_* periods are 1-indexed; interest = opening balance
  x r, principal = payment - interest. loan_balance(p, a, n, n) = 0 (closed form p q - pmt (q-1)/r).
- Depreciation: depreciation_straight = (cost - salvage) / life (any real life > 0, Excel SLN);
  depreciation_declining = Excel DDB with factor 2 and no switch to straight line, each charge clamped to
  book - salvage and >= 0, integer life and period only; depreciation_syd = Excel SYD. salvage > cost is
  DOMAIN in all three.
- effective_rate = (1 + i/n)^n - 1, nominal_rate = n ((1 + e)^(1/n) - 1) (Excel EFFECT / NOMINAL, any real
  n > 0); cagr = (end/begin)^(1/years) - 1 (begin > 0, end >= 0, years > 0); real_rate is the exact
  Fisher relation (1 + n)/(1 + i) - 1, not n - i; rule72 = 72 / r (not 69.3 / r or ln 2); bond_price =
  coupon annuity at face x coupon_rate per period plus discounted face (rates per period, no frequency
  argument); payback_period: flows are periods 1..n, linear interpolation inside the crossing period,
  NO_CONVERGE if never recovered; break_even_units = fixed / (price - variable), DOMAIN for a margin <= 0
  (a negative fixed cost is accepted and gives negative units, as the formula does).

Error contract: arity first (ARG), then each argument's type in order (TYPE for string / bool / null /
array where a number is expected and for a non-string unit name), then UNIT for unknown units, then
DOMAIN / DIV0 / EMPTY / LIMIT / NO_CONVERGE; NONFINITE when the double result is not finite.

Tolerances (judgement): unit conversions 4 ulps (two factor roundings, two operations; the engine is
within 1 ulp everywhere); temperature absolute 6 ulps of the largest term (cancellation inherent to the
offsets); pct.* 4 ulps (engine within 1). For ops that raise the ROUNDED double 1 + r to a power n
(compound, PV, FV, PMT, annuities, bond, effective / nominal rate, cagr) the tolerance concedes (|n| + 16)
ulps of the RESULT - the amplification of the half-ulp rounding of the base, which is what every
spreadsheet does - but NOT the further amplification by q / (q - 1) when (1+r)^n - 1 cancels at small n r:
those cases are KNOWN_DEFECTS (fix: expm1 / log1p). Differences of large terms that are part of the
definition (loan_total_interest = n pmt - p, the outstanding balance, its interest) get (n + 16) ulps of
the largest term p (1+r)^n. NPV: (t + 6) ulps of each |discounted term|, summed. IRR: the bisection stops
where the float NPV changes sign, so |dr| <= NPV noise / |NPV'(r)| plus 8 ulps. Integer / string / object
results exact except deg_to_dms seconds (1e-9) and inch_fraction error_mm (4 ulps of mm).

KNOWN_DEFECTS (end of file, not run; their arguments are removed from CASES / ERRORS): truncated psi
factor; case-insensitive unit matching reads milli as mega (mW, mPa, mJ, mHz, mN), Mg as mg and kb / Mb /
b (bits) as bytes; intermediate overflow in unit conversion (x f before / t), pct.of, pct.change, fin.roi,
pct.diff, fin.margin, depreciation_straight; unit.temp below absolute zero accepted unless a kelvin end;
fin.irr NONFINITE for any series of ~78+ flows (1e-4^t underflow at the bracket end: a 30-year monthly
mortgage has no IRR), NO_CONVERGE with two roots in the bracket, -99.99 % for all-zero flows; fin.npv NaN
for zero flows beyond t = 1074 at negative rates; (1+r)^n - 1 cancellation in loan_payment (a one-month
loan is 146 ulps off), loan_total_interest (55 % wrong at a tiny rate), amort_principal, loan_balance,
annuity_pv / fv, bond_price, effective_rate (1794 ulps for daily compounding), nominal_rate, compound /
future_value at huge n, cagr, real_rate; (1+r)^n overflow in loan_payment / monthly_payment for long
terms; sibling inconsistencies (loan_payment without the 1 + r > 0 check and with as_u64 months;
compound without a base > 0 check while present_value / future_value have one).
"""
from __future__ import annotations

import math
import random
from decimal import Decimal
from fractions import Fraction as Fr

import mpmath

mpmath.mp.dps = 50

U = 2.0 ** -52          # one ulp of 1.0
mp = mpmath.mpf


def M(x):
    """Exact value of a double / int / Fraction as an mpmath number."""
    q = Fr(x)
    return mp(q.numerator) / q.denominator


def F(x):
    return Fr(x)        # exact binary value of a double / int


CASES = []
ERRORS = []


def add(op, args, want, tol=0.0):
    CASES.append((op, args, want, tol))


def addq(op, args, q, ulps=4):
    """Exact (Fraction / mpmath) reference, correctly rounded; tolerance `ulps` ulps of the result."""
    w = float(q)
    add(op, args, w, ulps * U * abs(w))


def arity_type(op, good):
    """ARG for one too few / one too many; TYPE for string, bool, null in each numeric position."""
    ERRORS.append((op, good[:-1], "ARG"))
    ERRORS.append((op, good + [1], "ARG"))
    for i, v in enumerate(good):
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            for bad in ("1", True, None):
                ERRORS.append((op, good[:i] + [bad] + good[i + 1:], "TYPE"))


# ==========================================================================
# unit.* - linear conversion tables (exact definitions, NIST SP 811 App. B /
# SI Brochure 9th ed.; international yard and pound agreement 1959)
# ==========================================================================
IN = Fr(254, 10000)              # international inch, exact
FT = 12 * IN                     # 0.3048 m
YD = 3 * FT                      # 0.9144 m
MI = 1760 * YD                   # 1609.344 m
LB = Fr(45359237, 10 ** 8)       # avoirdupois pound, exact
OZ = LB / 16                     # 0.028349523125 kg
GN = Fr(980665, 100000)          # standard gravity, exact (CGPM 1901)
LBF = LB * GN                    # pound-force 4.4482216152605 N, exact
GAL = 231 * IN ** 3              # US liquid gallon 3.785411784 L, exact
LITRE = Fr(1, 1000)
CAL_TH = Fr(4184, 1000)          # thermochemical calorie (the engine's); IT calorie is 4.1868 J

UNITS = {
    "unit.length": {"m": 1, "km": 1000, "cm": Fr(1, 100), "mm": Fr(1, 1000), "in": IN, "ft": FT, "yd": YD, "mi": MI},
    "unit.mass": {"kg": 1, "g": Fr(1, 1000), "mg": Fr(1, 10 ** 6), "lb": LB, "oz": OZ},
    "unit.data": {"B": 1, "KB": 10 ** 3, "MB": 10 ** 6, "GB": 10 ** 9, "TB": 10 ** 12, "KiB": 2 ** 10,
                  "MiB": 2 ** 20, "GiB": 2 ** 30, "TiB": 2 ** 40, "bit": Fr(1, 8)},
    "unit.time": {"s": 1, "ms": Fr(1, 10 ** 3), "us": Fr(1, 10 ** 6), "ns": Fr(1, 10 ** 9), "min": 60, "h": 3600,
                  "day": 86400, "week": 604800},
    "unit.area": {"m2": 1, "km2": 10 ** 6, "cm2": Fr(1, 10 ** 4), "mm2": Fr(1, 10 ** 6), "ft2": FT ** 2,
                  "acre": 43560 * FT ** 2, "ha": 10 ** 4},
    "unit.volume": {"m3": 1, "L": LITRE, "mL": LITRE / 1000, "cm3": Fr(1, 10 ** 6), "ft3": FT ** 3, "gal_us": GAL},
    "unit.speed": {"mps": 1, "kmh": Fr(1000, 3600), "mph": MI / 3600, "knot": Fr(1852, 3600), "fps": FT},
    "unit.frequency": {"Hz": 1, "kHz": 10 ** 3, "MHz": 10 ** 6, "GHz": 10 ** 9},
    "unit.pressure": {"Pa": 1, "kPa": 10 ** 3, "MPa": 10 ** 6, "bar": 10 ** 5, "atm": 101325, "psi": LBF / IN ** 2},
    "unit.energy": {"J": 1, "kJ": 10 ** 3, "MJ": 10 ** 6, "Wh": 3600, "kWh": 3600000, "cal": CAL_TH,
                    "kcal": 1000 * CAL_TH},
    "unit.power": {"W": 1, "kW": 10 ** 3, "MW": 10 ** 6, "hp": 550 * FT * LBF},
    "unit.force": {"N": 1, "kN": 10 ** 3, "MN": 10 ** 6, "dyn": Fr(1, 10 ** 5), "lbf": LBF, "kgf": GN},
    "unit.torque": {"Nm": 1, "kNm": 10 ** 3, "lbft": LBF * FT, "lbin": LBF * IN},
    "unit.density": {"kgm3": 1, "gcm3": 1000, "gL": 1, "lbft3": LB / FT ** 3, "lbin3": LB / IN ** 3},
    "unit.flow": {"m3s": 1, "m3h": Fr(1, 3600), "Ls": LITRE, "Lmin": LITRE / 60, "gpm": GAL / 60, "cfm": FT ** 3 / 60},
    "unit.acceleration": {"mps2": 1, "g": GN, "ftps2": FT, "gal": Fr(1, 100)},
    "unit.charge": {"C": 1, "mC": Fr(1, 10 ** 3), "uC": Fr(1, 10 ** 6), "Ah": 3600, "mAh": Fr(36, 10)},
    "unit.illuminance": {"lux": 1, "phot": 10 ** 4, "footcandle": 1 / FT ** 2, "nox": Fr(1, 1000)},
}
# Sanity of the exact definitions against the printed NIST SP 811 values.
assert MI == Fr(1609344, 1000) and LBF == Fr("4.4482216152605") and GAL == Fr("0.003785411784")
assert 43560 * FT ** 2 == Fr("4046.8564224") and FT ** 3 == Fr("0.028316846592")
assert abs(float(LBF / IN ** 2) - 6894.757293168361) < 1e-9 and abs(float(550 * FT * LBF) - 745.6998715822702) < 1e-9
PSI_ENGINE = 6894.757293168      # the engine's truncated psi factor (KNOWN_DEFECT), used only to skip psi in CASES

UNIT_TOL = 4    # ulps: x * f / t with f, t each one rounding of an exact factor, two operations

VALUES = [1, 2.5, -3.75, 1234.5678, 1e-9, 7e12]


def unit_cases(op, table):
    names = list(table)
    base = names[0]
    k = 0
    for u in names[1:]:
        if u == "psi":
            continue
        for a, b in ((u, base), (base, u)):
            x = VALUES[k % len(VALUES)]
            k += 1
            addq(op, [x, a, b], F(x) * Fr(table[a]) / Fr(table[b]), UNIT_TOL)
    # cross conversions between two non-base units and the identity
    non = [u for u in names[1:] if u != "psi"]
    for a, b in zip(non, non[1:] + non[:1]):
        x = VALUES[k % len(VALUES)]
        k += 1
        addq(op, [x, a, b], F(x) * Fr(table[a]) / Fr(table[b]), UNIT_TOL)
    add(op, [0, non[0], base], 0.0)
    addq(op, [42.5, base, base], F(42.5), 0)
    # unit names are case-insensitive (ASCII) where unambiguous; since v2.11 "b"
    # is the bit, so the data table keeps its base name's case
    addq(op, [3, non[-1].upper(), base if op == "unit.data" else base.lower()], 3 * Fr(table[non[-1]]) / Fr(table[base]), UNIT_TOL)
    # errors
    arity_type(op, [1, base, non[0]])
    for bad in (5, True, None, ["m"]):
        ERRORS.append((op, [1, bad, base], "TYPE"))
        ERRORS.append((op, [1, base, bad], "TYPE"))
    ERRORS.append((op, [1, "parsec", base], "UNIT"))
    ERRORS.append((op, [1, base, "furlong"], "UNIT"))
    ERRORS.append((op, [1, "", base], "UNIT"))
    ERRORS.append((op, [1, " " + base, base], "UNIT"))        # no trimming
    ERRORS.append((op, [], "ARG"))


for _op, _table in UNITS.items():
    unit_cases(_op, _table)

# Hand-checked textbook values (NIST SP 811 B.8 / everyday checks).
add("unit.length", [1, "mi", "km"], 1.609344, 2 * U * 1.6)
add("unit.length", [100, "yd", "m"], 91.44, 2 * U * 91.44)
add("unit.length", [12, "in", "ft"], 1.0, 2 * U)
add("unit.length", [5280, "ft", "mi"], 1.0, 2 * U)
add("unit.mass", [16, "oz", "lb"], 1.0, 2 * U)
add("unit.mass", [1, "kg", "lb"], float(1 / LB), 4 * U * 2.3)
add("unit.data", [1, "GiB", "MiB"], 1024.0)
add("unit.data", [1, "KB", "bit"], 8000.0)
add("unit.data", [1, "TiB", "TB"], 1.099511627776, 2 * U * 1.1)
add("unit.time", [1, "week", "h"], 168.0)
add("unit.time", [90, "min", "h"], 1.5)
add("unit.area", [1, "acre", "ft2"], 43560.0, 4 * U * 43560)
add("unit.area", [1, "km2", "ha"], 100.0)
add("unit.volume", [1, "gal_us", "L"], 3.785411784, 4 * U * 3.8)
add("unit.volume", [1, "ft3", "L"], 28.316846592, 4 * U * 28.3)
add("unit.speed", [100, "kmh", "mps"], float(Fr(1000, 36)), 4 * U * 28)
add("unit.speed", [1, "knot", "kmh"], 1.852, 4 * U * 1.852)
add("unit.speed", [60, "mph", "kmh"], 96.56064, 4 * U * 96.6)
add("unit.pressure", [1, "atm", "bar"], 1.01325, 4 * U)
add("unit.pressure", [1, "atm", "kPa"], 101.325, 4 * U * 101.3)
add("unit.energy", [1, "kWh", "MJ"], 3.6, 4 * U * 3.6)
add("unit.energy", [1, "kcal", "kJ"], 4.184, 4 * U * 4.184)
add("unit.energy", [1000, "cal", "kcal"], 1.0, 4 * U)
add("unit.power", [1, "hp", "W"], 745.6998715822702, 4 * U * 746)
add("unit.force", [1, "kgf", "N"], 9.80665, 2 * U * 9.8)
add("unit.force", [1, "lbf", "N"], 4.4482216152605, 2 * U * 4.4)
add("unit.force", [1, "N", "dyn"], 100000.0, 4 * U * 1e5)
add("unit.torque", [1, "lbft", "lbin"], 12.0, 4 * U * 12)
add("unit.density", [1, "gcm3", "kgm3"], 1000.0)
add("unit.density", [1, "gL", "kgm3"], 1.0)
add("unit.flow", [1, "gpm", "Lmin"], 3.785411784, 4 * U * 3.8)
add("unit.flow", [1, "m3h", "Ls"], float(Fr(10, 36)), 4 * U)
add("unit.acceleration", [1, "g", "ftps2"], float(GN / FT), 4 * U * 32.2)
add("unit.acceleration", [1, "g", "gal"], 980.665, 4 * U * 981)
add("unit.charge", [1, "Ah", "C"], 3600.0)
add("unit.charge", [2500, "mAh", "Ah"], 2.5, 4 * U * 2.5)
add("unit.illuminance", [1, "footcandle", "lux"], float(1 / FT ** 2), 2 * U * 10.8)
add("unit.illuminance", [1, "phot", "lux"], 10000.0)
# Overflow of the true result is NONFINITE (1e308 km = 1e311 m).
ERRORS.append(("unit.length", [1e308, "km", "m"], "NONFINITE"))
ERRORS.append(("unit.energy", [1e308, "kWh", "J"], "NONFINITE"))

# --- unit.angle: rad, deg = pi/180, turn = 2 pi -------------------------------------------------
ANG = {"rad": mp(1), "deg": mpmath.pi / 180, "turn": 2 * mpmath.pi}
for x, a, b in [(180, "deg", "rad"), (1, "rad", "deg"), (90, "deg", "turn"), (0.25, "turn", "deg"), (1, "turn", "rad"),
                (math.pi, "rad", "deg"), (-45, "deg", "rad"), (1e-6, "deg", "rad"), (720, "deg", "turn"),
                (2.5, "rad", "turn"), (3, "RAD", "Deg"), (0, "deg", "rad"), (-0.5, "turn", "rad")]:
    addq("unit.angle", [x, a, b], M(x) * ANG[a.lower()] / ANG[b.lower()], UNIT_TOL)
add("unit.angle", [360, "deg", "turn"], 1.0, 4 * U)
arity_type("unit.angle", [1, "deg", "rad"])
ERRORS += [("unit.angle", [1, "grad", "rad"], "UNIT"), ("unit.angle", [1, "deg", "gon"], "UNIT"),
           ("unit.angle", [1, "degree", "rad"], "UNIT"), ("unit.angle", [1, 1, "rad"], "TYPE"),
           ("unit.angle", [1, "deg", None], "TYPE")]

# --- unit.temp: C F K, exact offsets (273.15, 32, 9/5) -------------------------------------------
K0 = Fr(27315, 100)


def to_c(x, u):
    return {"C": x, "F": (x - 32) * Fr(5, 9), "K": x - K0}[u]


def from_c(c, u):
    return {"C": c, "F": c * Fr(9, 5) + 32, "K": c + K0}[u]


def temp_tol(x):
    """Engine: one or two affine steps through Celsius; absolute tolerance a few ulps of the
    largest term (|x| scaled by 9/5 plus the 273.15 / 32 offsets) - cancellation is inherent."""
    return 6 * U * (2 * abs(x) + 273.15 * 2 + 32 * 2)


for x, a, b in [(100, "C", "F"), (212, "F", "C"), (0, "C", "K"), (-40, "C", "F"), (-40, "F", "C"),
                (98.6, "F", "C"), (300, "K", "C"), (300, "K", "F"), (32, "F", "K"), (-273.15, "C", "K"),
                (0, "K", "F"), (0, "K", "C"), (373.15, "K", "C"), (1e6, "C", "K"), (25, "c", "f"),
                (77, "f", "k"), (310.15, "k", "c"), (20, "C", "C"), (451, "F", "F"), (5778, "K", "K")]:
    q = from_c(to_c(F(x), a.upper()), b.upper())
    add("unit.temp", [x, a, b], float(q), temp_tol(x))
arity_type("unit.temp", [1, "C", "F"])
ERRORS += [
    ("unit.temp", [-1, "K", "C"], "DOMAIN"),          # negative kelvin input
    ("unit.temp", [-300, "C", "K"], "DOMAIN"),        # result below absolute zero in kelvin
    ("unit.temp", [-500, "F", "K"], "DOMAIN"),
    ("unit.temp", [-0.5, "k", "k"], "DOMAIN"),
    ("unit.temp", [1, "degC", "F"], "UNIT"),          # only the letters C F K (either case)
    ("unit.temp", [1, "C", "R"], "UNIT"),             # no Rankine / Reaumur
    ("unit.temp", [1, "celsius", "F"], "UNIT"),
    ("unit.temp", [1, "C", "°F"], "UNIT"),
    ("unit.temp", [1, 5, "F"], "TYPE"),
    ("unit.temp", [1, "C", False], "TYPE"),
    ("unit.temp", [1e308, "C", "F"], "NONFINITE"),    # 1.8e308 F overflows
]

# --- unit.mm_to_inch_fraction / inch_fraction_to_mm (src/cad_std_v15.rs) -------------------------


def half_away(q):
    """Round a non-negative Fraction to the nearest integer, an exact half away from zero."""
    n = math.floor(q)
    return n + 1 if q - n >= Fr(1, 2) else n


def inch_fraction_ref(mm, den, decimal_input=False):
    """Nearest multiple of 1/den inch. The rounding is decided on the DECIMAL value of the mm
    argument as written (decimal_input) for the documented exact-half cases, else on the
    binary value of the double; the two agree away from ties."""
    x = Fr(repr(mm)) if decimal_input else F(mm)
    inches = x / Fr(254, 10)
    units = half_away(abs(inches) * den)
    whole, rest = divmod(units, den)
    g = math.gcd(rest, den) or 1
    num, d = rest // g, den // g
    sign = "-" if inches < 0 and units > 0 else ""
    if num == 0:
        text = f'{sign}{whole}"'
    elif whole == 0:
        text = f'{sign}{num}/{d}"'
    else:
        text = f'{sign}{whole}-{num}/{d}"'
    value = Fr(units, den) * (-1 if sign else 1)
    return text, value, value * Fr(254, 10) - F(mm)


for mm_, den in [(30.1625, 16), (12.7, 64), (25.4, 8), (10, 16), (10, 1024), (100, 32), (3.175, 2), (-30.1625, 16),
                 (0.1, 16), (-0.1, 2), (0, 8), (254, 4), (6.35, 4), (19.05, 16), (1e-3, 1024), (123456.789, 64),
                 (0.79375, 16), (0.1984375, 64), (1.190625, 32), (-0.79375, 16), (16.0, 16)]:
    tie = mm_ in (0.79375, 0.1984375, 1.190625, -0.79375)
    text, value, err = inch_fraction_ref(mm_, den, decimal_input=tie)
    add("unit.mm_to_inch_fraction", [mm_, den],
        {"text": text, "inches": float(value), "error_mm": float(err)},
        4 * U * max(abs(mm_), 1e-300))
arity_type("unit.mm_to_inch_fraction", [10, 16])
ERRORS += [("unit.mm_to_inch_fraction", [10, d], "DOMAIN") for d in (1, 10, 3, 2048, 0, -16, 16.5, 4096)]
ERRORS += [("unit.mm_to_inch_fraction", [1e300, 1024], "DOMAIN"),       # > 1e12 units
           ("unit.mm_to_inch_fraction", ["10", 16], "TYPE")]


def inch_text_ref(t):
    """Reference parser written from the documented forms: [-]W, [-]N/D, [-]W-N/D, [-]W N/D, decimals,
    with an optional trailing '"', 'in' or 'inch'."""
    s = t.strip()
    for suf in ('"', "inch", "in"):
        if s.endswith(suf):
            s = s[: -len(suf)].strip()
            break
    neg = s.startswith("-")
    s = s[1:].strip() if neg else s
    if "/" in s and (" " in s.strip() or "-" in s):
        w, f = s.replace("-", " ", 1).split(" ", 1)
        n, d = f.split("/")
        v = Fr(w) + Fr(n.strip()) / Fr(d.strip())
    elif "/" in s:
        n, d = s.split("/")
        v = Fr(n.strip()) / Fr(d.strip())
    else:
        v = Fr(s)
    v = v * Fr(254, 10)
    return -v if neg else v


for t in ['1-3/16"', "1 3/16 in", "3/4", "2", '1.5"', "-1/2", "0", "7/8 inch", '12-15/32"', "0.001", "1/3",
          "100", "- 3/8", "5/16in", " 2-1/2 ", "1e3"]:
    addq("unit.inch_fraction_to_mm", [t], inch_text_ref(t), 2)
add("unit.inch_fraction_to_mm", ['1-3/16"'], 30.1625, 0)          # exact by the 254/10 evaluation order
add("unit.inch_fraction_to_mm", ["1"], 25.4, 0)
ERRORS += [("unit.inch_fraction_to_mm", [], "ARG"), ("unit.inch_fraction_to_mm", ["1", "2"], "ARG"),
           ("unit.inch_fraction_to_mm", [1.5], "TYPE"), ("unit.inch_fraction_to_mm", [None], "TYPE"),
           ("unit.inch_fraction_to_mm", [True], "TYPE"),
           ("unit.inch_fraction_to_mm", ["3/0"], "DOMAIN"), ("unit.inch_fraction_to_mm", ["abc"], "DOMAIN"),
           ("unit.inch_fraction_to_mm", [""], "DOMAIN"), ("unit.inch_fraction_to_mm", ["1-/2"], "DOMAIN"),
           ("unit.inch_fraction_to_mm", ["-3/-4"], "DOMAIN"), ("unit.inch_fraction_to_mm", ["2 mm"], "DOMAIN"),
           ("unit.inch_fraction_to_mm", ["1e400"], "NONFINITE"), ("unit.inch_fraction_to_mm", ["inf"], "NONFINITE")]

# --- unit.deg_to_dms / dms_to_deg ---------------------------------------------------------------


def rust_f64(x):
    """Rust's Display for f64: shortest round-trip digits, never scientific notation, no '.0'."""
    if x == int(x):
        return str(int(x))
    return format(Decimal(repr(x)), "f")


def dms_ref(deg):
    micro = half_away(abs(F(deg)) * 3600000000)
    d, m = micro // 3600000000, (micro // 60000000) % 60
    s = float(Fr(micro % 60000000, 1000000))
    neg = deg < 0 and micro > 0
    text = ("-" if neg else "") + f"{d}\u00b0{m}'{rust_f64(s)}\""
    return {"negative": neg, "degrees": d, "minutes": m, "seconds": s, "text": text}


for deg in [30.5, 12.3456789, -0.5, 0, 45.2625, 359.99999, -122.4194, 0.000001, 90, 1e-7, 51.477928, -33.865143,
            180.25, 1234.5]:
    add("unit.deg_to_dms", [deg], dms_ref(deg), 1e-9)
add("unit.deg_to_dms", [-0.5], {"negative": True, "degrees": 0, "minutes": 30, "seconds": 0.0, "text": "-0\u00b030'0\""})
add("unit.deg_to_dms", [10.5125], {"degrees": 10, "minutes": 30, "seconds": 45.0}, 1e-9)
add("unit.deg_to_dms", [0.9999999999], {"degrees": 1, "minutes": 0, "seconds": 0.0}, 0)     # carries after rounding
ERRORS += [("unit.deg_to_dms", [], "ARG"), ("unit.deg_to_dms", [1, 2], "ARG"), ("unit.deg_to_dms", ["1"], "TYPE"),
           ("unit.deg_to_dms", [None], "TYPE"), ("unit.deg_to_dms", [False], "TYPE"),
           ("unit.deg_to_dms", [1e7], "DOMAIN")]       # > 9e15 micro-arcseconds

for d, m, s in [(30, 30, 0), (12, 20, 44.44404), (0, 30, 0), (-0.0, 30, 0), (-122, 25, 9.84), (0, 0, 0.0036),
                (10, -30, 0), (51, 28, 40.5408), (359, 59, 59.999999), (45.5, 15, 0), (0, 0, -1), (1000, 0, 0)]:
    q = abs(F(d)) + abs(F(m)) / 60 + abs(F(s)) / 3600
    neg = d < 0 or m < 0 or s < 0 or (d == 0 and math.copysign(1, d) < 0)
    addq("unit.dms_to_deg", [d, m, s], -q if neg else q, 4)
ERRORS += [("unit.dms_to_deg", [1, 60, 0], "DOMAIN"), ("unit.dms_to_deg", [1, 0, 60], "DOMAIN"),
           ("unit.dms_to_deg", [1, -60, 0], "DOMAIN"), ("unit.dms_to_deg", [1, 0, 75.5], "DOMAIN")]
arity_type("unit.dms_to_deg", [1, 2, 3])

# ==========================================================================
# pct.* - exact Fraction arithmetic
# ==========================================================================
P = 4      # ulps for a product / quotient chain of three roundings


def pq(op, args, q, ulps=P):
    addq(op, args, q, ulps)


for v, p in [(200, 15), (80, 12.5), (-50, 10), (1234.56, 0.1), (100, 250), (0, 30), (1e300, 50), (3, -20)]:
    pq("pct.of", [v, p], F(v) * F(p) / 100)
for old, new in [(50, 75), (200, 150), (80, 80), (-100, -50), (4, 5.5), (0.1, 0.3), (1, 1e6), (-10, 10)]:
    pq("pct.change", [old, new], (F(new) - F(old)) / F(old) * 100)
for a, b in [(10, 15), (15, 10), (0, 5), (-10, 10), (100, 100), (3.3, 3.2), (1e-3, 2e-3)]:
    pq("pct.diff", [a, b], abs(F(a) - F(b)) / ((abs(F(a)) + abs(F(b))) / 2) * 100)
for v, p in [(200, 15), (100, 0), (100, -100), (50, 200), (19.99, 7.25), (-40, 10), (1e6, 0.001)]:
    add("pct.increase", [v, p], float(F(v) * (1 + F(p) / 100)), P * U * (abs(v) * (1 + abs(p) / 100)))
for v, p in [(200, 15), (100, 0), (100, 100), (50, 150), (19.99, 7.25), (-40, 10), (1e6, 0.001)]:
    add("pct.decrease", [v, p], float(F(v) * (1 - F(p) / 100)), P * U * (abs(v) * (1 + abs(p) / 100)))
for part, whole in [(45, 180), (1, 3), (200, 100), (-5, 20), (0, 7), (7.5, -2.5)]:
    pq("pct.ratio", [part, whole], F(part) / F(whole) * 100)
for fin_, p in [(230, 15), (99, -10), (50, 0), (300, 200), (50, -150), (1.1, 10)]:
    pq("pct.reverse", [fin_, p], F(fin_) / (1 + F(p) / 100))
for a, b in [(3.5, 4.25), (10, 5), (0, 0), (-2, 3), (99.9, 100), (0.1, 0.3)]:
    add("pct.point_change", [a, b], float(F(b) - F(a)), U * max(abs(a), abs(b)))


def pct_apply_ref(v, cs):
    q = F(v)
    for c in cs:
        q *= 1 + F(c) / 100
    return q


for v, cs in [(100, [10, -10]), (100, [-10, 10]), (100, [50]), (1000, [5, 5, 5]), (100, [-100, 50]), (80, [0]),
              (100, [12.5, -20, 3.3, 7]), (1, [1] * 100)]:
    pq("pct.apply", [v, cs], pct_apply_ref(v, cs), 2 * len(cs) + 4)

for op in ("pct.of", "pct.change", "pct.diff", "pct.increase", "pct.decrease", "pct.ratio", "pct.reverse",
           "pct.point_change"):
    arity_type(op, [10, 20])
ERRORS += [("pct.change", [0, 5], "DIV0"), ("pct.change", [0, 0], "DIV0"), ("pct.diff", [0, 0], "DIV0"),
           ("pct.ratio", [5, 0], "DIV0"), ("pct.ratio", [0, 0], "DIV0"), ("pct.reverse", [50, -100], "DIV0"),
           ("pct.of", [1e308, 1000], "NONFINITE"), ("pct.increase", [1e308, 100], "NONFINITE"),
           ("pct.ratio", [1e308, 1e-10], "NONFINITE")]
ERRORS += [("pct.apply", [100], "ARG"), ("pct.apply", [100, [1], 2], "ARG"), ("pct.apply", [100, []], "EMPTY"),
           ("pct.apply", [100, 10], "TYPE"), ("pct.apply", ["100", [10]], "TYPE"),
           ("pct.apply", [100, [10, "5"]], "TYPE"), ("pct.apply", [100, [None]], "TYPE"),
           ("pct.apply", [None, [1]], "TYPE"), ("pct.apply", [100, [True]], "TYPE"),
           ("pct.apply", [1, [0.5] * 100001], "LIMIT"), ("pct.apply", [1e300, [1e10] * 2], "NONFINITE")]

# ==========================================================================
# fin.* - mpmath at 50 digits on the exact binary inputs
# ==========================================================================


def R(pct):
    """A percent argument as an exact rate."""
    return M(pct) / 100


def rel(v, ulps):
    return ulps * U * abs(float(v))


def pw_tol(v, n, extra=8):
    """(1+r)^n evaluated from the ROUNDED double 1+r (as the engine, and Excel, do): the base carries
    up to half an ulp of 1, which the power amplifies n-fold. Tolerance (|n| + extra) ulps of the result.
    Cases where a better formulation (expm1 / log1p) would avoid that amplification and the engine is
    off by more are KNOWN_DEFECTS, not tolerances."""
    return (abs(float(n)) + extra) * U * abs(float(v))


def fin(op, args, ref, tol):
    v = ref
    add(op, args, float(v), tol(v) if callable(tol) else tol)


# --- simple, compound, PV, FV -------------------------------------------------------------------
for p, r, t in [(1000, 5, 3), (1000, 0, 10), (1000, -5, 2), (2500, 3.5, 0.5), (0, 5, 5), (1000, 5, 0), (-200, 4, 2.5),
                (1e6, 0.01, 365)]:
    q = F(p) * (1 + F(r) / 100 * F(t))
    add("fin.simple_interest", [p, r, t], float(q), 6 * U * abs(p) * (1 + abs(r * t) / 100))
for p, r, n, t in [(1000, 5, 12, 10), (1000, 5, 1, 10), (1000, 0, 12, 10), (1000, 5, 365, 1), (1000, -5, 4, 2),
                   (100, 5, 1, 0), (1000, 5, 0.5, 4), (5000, 7.25, 2, 30), (1000, 12, 12, 1), (1, 100, 1, 1)]:
    v = M(p) * (1 + R(r) / M(n)) ** (M(n) * M(t))
    fin("fin.compound", [p, r, n, t], v, lambda v, n=n, t=t: pw_tol(v, n * t))
for fv, r, n in [(1000, 5, 10), (1000, 0, 10), (1000, -5, 3), (1000, 5, 0), (1000, 5, 2.5), (1000, 5, -2),
                 (1e6, 1, 1000), (500, 250, 4), (-750, 8, 7)]:
    v = M(fv) / (1 + R(r)) ** M(n)
    fin("fin.present_value", [fv, r, n], v, lambda v, n=n: pw_tol(v, n))
for pv, r, n in [(1000, 5, 10), (1000, 0, 10), (1000, -5, 3), (1000, 5, 0), (1000, 5, 2.5), (1000, 5, -2),
                 (1, 1, 1000), (1000, -100, 3), (-750, 8, 7)]:
    v = M(pv) * (1 + R(r)) ** M(n)
    fin("fin.future_value", [pv, r, n], v, lambda v, n=n: pw_tol(v, n))

arity_type("fin.simple_interest", [1000, 5, 3])
arity_type("fin.compound", [1000, 5, 12, 10])
arity_type("fin.present_value", [1000, 5, 10])
arity_type("fin.future_value", [1000, 5, 10])
ERRORS += [("fin.compound", [1000, 5, 0, 10], "DOMAIN"), ("fin.compound", [1000, 5, -12, 10], "DOMAIN"),
           ("fin.present_value", [1000, -100, 5], "DOMAIN"), ("fin.present_value", [1000, -150, 5], "DOMAIN"),
           ("fin.future_value", [1000, -101, 5], "DOMAIN"),
           ("fin.future_value", [1000, 100, 2000], "NONFINITE"), ("fin.present_value", [1e300, -99, 200], "NONFINITE"),
           ("fin.compound", [1000, -500, 1, 0.5], "DOMAIN")]     # base 1 + r/n <= 0: DOMAIN since v2.11 (was NaN, NONFINITE)

# --- loan payment, balance, totals, amortisation (monthly, r = annual / 1200) ----------------------


def pmt_ref(p, annual, n):
    r = R(annual) / 12
    if r == 0:
        return M(p) / n
    return M(p) * r / (1 - (1 + r) ** (-n))


def bal_ref(p, annual, n, k):
    r = R(annual) / 12
    if r == 0:
        return M(p) * (1 - mp(k) / n)
    return M(p) * ((1 + r) ** n - (1 + r) ** k) / ((1 + r) ** n - 1)


def loan_tol(p, annual, n, extra=16):
    """Closed forms evaluated with the rounded base 1+r: (n + extra) ulps of the largest term p (1+r)^n."""
    r = float(R(annual)) / 12
    return (n + extra) * U * abs(p) * max(1.0, (1 + abs(r)) ** n)


LOANS = [(200000, 6, 360), (10000, 0, 12), (1000, 12, 12), (5000, -1, 24), (100000, 4.5, 1), (25000, 3.9, 60),
         (300000, 7.125, 180), (1, 24, 6), (-1000, 6, 12)]
# Loans whose payment the engine gets wrong by more than the tolerance through the cancellation in
# (1+r)^n - 1 when n r is small (KNOWN_DEFECTS): their payment / total interest / principal portion are
# pinned there, not here; their balance and interest portions are checked here.
CANCELLING = {(5000, -1, 24), (100000, 4.5, 1), (-1000, 6, 12)}
for p, a, n in LOANS:
    bad = (p, a, n) in CANCELLING
    if not bad:
        fin("fin.loan_payment", [p, a, n], pmt_ref(p, a, n), lambda v, n=n: pw_tol(v, n, 16))
        fin("fin.loan_total_interest", [p, a, n], pmt_ref(p, a, n) * n - M(p), loan_tol(p, a, n))
    for k in sorted({0, 1, n // 2, n - 1, n}):
        fin("fin.loan_balance", [p, a, n, k], bal_ref(p, a, n, k), loan_tol(p, a, n))
    for k in sorted({1, min(2, n), max(n // 2, 1), n}):
        interest = bal_ref(p, a, n, k - 1) * R(a) / 12
        fin("fin.amort_interest", [p, a, n, k], interest, loan_tol(p, a, n) * float(abs(R(a))) / 12)
        if not bad:
            fin("fin.amort_principal", [p, a, n, k], pmt_ref(p, a, n) - interest,
                pw_tol(pmt_ref(p, a, n), n, 16) + loan_tol(p, a, n) * float(abs(R(a))) / 12)
assert f"{float(pmt_ref(200000, 6, 360)):.2f}" == "1199.10"                 # the textbook 30-year example
add("fin.loan_balance", [100000, 6, 360, 360], 0.0, loan_tol(100000, 6, 360))

arity_type("fin.loan_payment", [1000, 5, 12])
for op in ("fin.loan_total_interest",):
    arity_type(op, [1000, 5, 12])
for op in ("fin.loan_balance", "fin.amort_interest", "fin.amort_principal"):
    arity_type(op, [1000, 5, 12, 3])
ERRORS += [
    ("fin.loan_payment", [1000, 5, 0], "DOMAIN"),
    ("fin.loan_payment", [1000, 5, -12], "TYPE"),          # months must be a JSON non-negative integer (as_u64)
    ("fin.loan_payment", [1000, 5, 12.5], "TYPE"),
    ("fin.loan_total_interest", [1000, 5, 0], "DOMAIN"),
    ("fin.loan_total_interest", [1000, 5, 12.5], "DOMAIN"),   # count(): fractions are DOMAIN, not TYPE
    ("fin.loan_total_interest", [1000, 5, -12], "DOMAIN"),
    ("fin.loan_total_interest", [1000, 5, 2e9], "DOMAIN"),    # > 1e9
    ("fin.loan_total_interest", [1000, -1200, 12], "DOMAIN"),  # 1 + r <= 0
    ("fin.loan_balance", [1000, 5, 12, 13], "DOMAIN"),
    ("fin.loan_balance", [1000, 5, 0, 0], "DOMAIN"),
    ("fin.loan_balance", [1000, 5, 12, 1.5], "DOMAIN"),
    ("fin.amort_interest", [1000, 5, 12, 0], "DOMAIN"),
    ("fin.amort_interest", [1000, 5, 12, 13], "DOMAIN"),
    ("fin.amort_principal", [1000, 5, 12, 0], "DOMAIN"),
    ("fin.amort_principal", [1000, 5, 0, 1], "DOMAIN"),
    ("fin.amort_principal", [1000, -1300, 12, 1], "DOMAIN"),
]

# --- ROI, CAGR, discount, margins, break-even, rule of 72, real rate ------------------------------
for a, b in [(1000, 1250), (1000, 800), (500, 500), (-100, 50), (3, 0), (0.5, 10.5)]:
    pq("fin.roi", [a, b], (F(b) - F(a)) / F(a) * 100)
for b, e, y in [(100, 200, 5), (100, 50, 2), (100, 100, 3), (1000, 1610.51, 5), (100, 0, 4), (1, 1e6, 10),
                (250, 300, 0.5)]:
    v = ((M(e) / M(b)) ** (1 / M(y)) - 1) * 100
    fin("fin.cagr", [b, e, y], v, lambda v, y=y: pw_tol(v, 1 / y, 16) if v else 0.0)
for price, pct in [(80, 25), (19.99, 10), (100, 0), (100, 100), (50, 150), (100, -10)]:
    add("fin.discount", [price, pct], float(F(price) * (1 - F(pct) / 100)), P * U * abs(price) * (1 + abs(pct) / 100))
for c, p in [(60, 100), (100, 100), (120, 100), (0, 50), (3.5, 9.99), (-10, 10)]:
    pq("fin.margin", [c, p], (F(p) - F(c)) / F(p) * 100)
for c, p in [(60, 100), (100, 100), (120, 100), (50, 0), (3.5, 9.99), (-10, 10)]:
    pq("fin.markup", [c, p], (F(p) - F(c)) / F(c) * 100)
for fx, pr, vc in [(10000, 50, 30), (0, 10, 5), (5000, 9.99, 4.5), (1e6, 100, 99.99), (-100, 10, 5)]:
    pq("fin.break_even_units", [fx, pr, vc], F(fx) / (F(pr) - F(vc)))
for r in [8, 6, 1, 72, 0.5, 100]:
    pq("fin.rule72", [r], Fr(72) / F(r), 1)
for n, i in [(5, 2), (2, 5), (3, 3), (0, 10), (10, 0), (-1, 2), (50, -50), (7.5, 3.25)]:
    v = ((1 + F(n) / 100) / (1 + F(i) / 100) - 1) * 100
    add("fin.real_rate", [n, i], float(v), 8 * U * abs(float(v)))
for op, good in [("fin.roi", [1000, 1250]), ("fin.cagr", [100, 200, 5]), ("fin.discount", [80, 25]),
                 ("fin.margin", [60, 100]), ("fin.markup", [60, 100]), ("fin.break_even_units", [10000, 50, 30]),
                 ("fin.rule72", [8]), ("fin.real_rate", [5, 2])]:
    arity_type(op, good)
ERRORS += [("fin.roi", [0, 100], "DIV0"), ("fin.margin", [50, 0], "DIV0"), ("fin.markup", [0, 50], "DIV0"),
           ("fin.cagr", [0, 100, 5], "DOMAIN"), ("fin.cagr", [-100, 100, 5], "DOMAIN"),
           ("fin.cagr", [100, -1, 5], "DOMAIN"), ("fin.cagr", [100, 200, 0], "DOMAIN"),
           ("fin.cagr", [100, 200, -1], "DOMAIN"),
           ("fin.break_even_units", [1000, 30, 30], "DOMAIN"), ("fin.break_even_units", [1000, 20, 30], "DOMAIN"),
           ("fin.rule72", [0], "DOMAIN"), ("fin.rule72", [-5], "DOMAIN"),
           ("fin.real_rate", [5, -100], "DOMAIN"), ("fin.real_rate", [5, -150], "DOMAIN")]

# --- NPV (first flow at t = 0, undiscounted) and IRR ---------------------------------------------


def npv_ref(rate_pct, flows):
    r = R(rate_pct)
    return mpmath.fsum(M(c) / (1 + r) ** t for t, c in enumerate(flows))


def npv_tol(rate_pct, flows):
    """Each term carries the rounding of 1+r raised to t plus a division and the summation:
    (t + 6) ulps of |term|, summed."""
    r = R(rate_pct)
    return float(sum((t + 6) * U * abs(M(c) / (1 + r) ** t) for t, c in enumerate(flows)))


for rate, flows in [(10, [-100, 60, 60]), (0, [-100, 30, 40, 50]), (-50, [-100, 20, 20]), (8, [-1000, 300, 400, 500]),
                    (5, [100]), (10, [-100, 110]), (12.5, [0, 0, 0, 1000]), (3, [-5000] + [600] * 10),
                    (150, [1, 1, 1, 1]), (-99, [1, -1])]:
    fin("fin.npv", [rate, flows], npv_ref(rate, flows), npv_tol(rate, flows))


def irr_ref(flows):
    """IRR in percent: the root of sum c_t x^t (x = 1/(1+r)) found by mpmath polyroots (a different method
    from the engine's bisection); requires exactly one root with r in (-99.99 %, 1000 %). Long series
    (> 25 flows) must have exactly one sign change (Descartes: a unique root x > 0) and are solved by
    mpmath.findroot (Anderson-Bjorck) on the NPV."""
    if len(flows) > 25:
        signs = [c > 0 for c in flows if c != 0]
        assert sum(a != b for a, b in zip(signs, signs[1:])) == 1, flows
        f = lambda r: mpmath.fsum(M(c) / (1 + r) ** t for t, c in enumerate(flows))
        grid = [mp(k) / 100 for k in range(-99, 1001)]
        prev, fprev = grid[0], f(grid[0])
        for r in grid[1:]:
            fr = f(r)
            if fprev * fr <= 0:
                break
            prev, fprev = r, fr
        root = mpmath.findroot(f, (prev, r), solver="illinois", verify=False)    # bracketed regula falsi
        assert prev <= root <= r and abs(f(root)) < mp(10) ** -30 * mpmath.fsum(abs(M(c)) for c in flows)
        return root * 100
    coeffs = [M(c) for c in reversed(flows)]           # highest power first
    while coeffs and coeffs[0] == 0:
        coeffs.pop(0)
    roots = mpmath.polyroots(coeffs, maxsteps=200, extraprec=200)
    rs = []
    for x in roots:
        if abs(mpmath.im(x)) < mp(10) ** -30 and mpmath.re(x) > 0:
            r = 1 / mpmath.re(x) - 1
            if mp("-0.9999") < r < 10:
                rs.append(r)
    assert len(rs) == 1, (flows, rs)
    return rs[0] * 100


def irr_tol(flows, irr_pct):
    """Bisection stops where the float NPV changes sign: |dr| <= noise / |NPV'(r)|, with the NPV noise
    bounded as in npv_tol; plus a few ulps of the percent value."""
    r = irr_pct / 100
    slope = abs(mpmath.fsum(-t * M(c) / (1 + r) ** (t + 1) for t, c in enumerate(flows)))
    noise = sum((t + 6) * U * abs(M(c) / (1 + r) ** t) for t, c in enumerate(flows))
    return float(100 * noise / slope) + 8 * U * abs(float(irr_pct))


for flows in [[-100, 110], [-1000, 300, 400, 500], [-100, 0, 121], [-100, 50, 50], [-100, 60, 60], [-100, 50, 40],
              [-5000, 600, 600, 600, 600, 600, 600, 600, 600, 600, 600], [-1, 10], [100, -110],
              [-1000, 0, 0, 0, 0, 2000], [-100, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1], [-100, 30, 40, -5, 60]]:
    v = irr_ref(flows)
    add("fin.irr", [flows], float(v), irr_tol(flows, v))

arity_type("fin.npv", [10, [-100, 60]])
ERRORS += [("fin.npv", [10, []], "EMPTY"), ("fin.npv", [10, 5], "TYPE"), ("fin.npv", [10, [1, "2"]], "TYPE"),
           ("fin.npv", [10, [1, None]], "TYPE"), ("fin.npv", [-100, [1, 2]], "DOMAIN"),
           ("fin.npv", [-120, [1, 2]], "DOMAIN"), ("fin.npv", [10, [0.5] * 100001], "LIMIT"),
           ("fin.irr", [], "ARG"), ("fin.irr", [[-1, 2], [3]], "ARG"), ("fin.irr", [[]], "EMPTY"),
           ("fin.irr", [[5]], "DOMAIN"), ("fin.irr", [5], "TYPE"), ("fin.irr", [["a", 1]], "TYPE"),
           ("fin.irr", [[True, 1]], "TYPE"), ("fin.irr", [None], "TYPE"),
           ("fin.irr", [[100, 100]], "NO_CONVERGE"),           # no sign change: no IRR
           ("fin.irr", [[-100, -10]], "NO_CONVERGE"),
           ("fin.irr", [[-1, 100]], "NO_CONVERGE")]             # root 9900 % lies outside the bracket (> 1000 %)

# --- annuities, perpetuity, bond -------------------------------------------------------------------
for pmt, r, n in [(100, 5, 10), (100, 0, 10), (100, 5, 0), (100, -5, 10), (1000, 0.5, 360), (100, 5, 2.5),
                  (-250, 8, 20), (100, 200, 3)]:
    rr = R(r)
    pv = M(pmt) * n if rr == 0 else M(pmt) * (1 - (1 + rr) ** (-M(n))) / rr
    fv = M(pmt) * n if rr == 0 else M(pmt) * ((1 + rr) ** M(n) - 1) / rr
    fin("fin.annuity_pv", [pmt, r, n], pv, lambda v, n=n: pw_tol(v, n, 16))
    fin("fin.annuity_fv", [pmt, r, n], fv, lambda v, n=n: pw_tol(v, n, 16))
assert f"{float(M(1000) * (1 - (1 + R(0.5)) ** -360) / R(0.5)):.2f}" == "166791.61"    # PV(0.5%,360,-1000)
for pmt, r in [(100, 5), (50, 0.25), (-10, 4), (1, 100), (0, 3)]:
    pq("fin.perpetuity_pv", [pmt, r], F(pmt) / (F(r) / 100))
for face, c, m, n in [(1000, 5, 6, 10), (1000, 5, 5, 10), (1000, 5, 4, 10), (1000, 0, 5, 10), (1000, 6, 0, 10),
                      (1000, 4, 3, 0), (100, 2.5, 3, 40), (1000, 5, -2, 5), (1000, 5, 6, 2.5)]:
    rm = R(m)
    cpn = M(face) * R(c)
    ann = cpn * n if rm == 0 else cpn * (1 - (1 + rm) ** (-M(n))) / rm
    v = ann + M(face) / (1 + rm) ** M(n)
    fin("fin.bond_price", [face, c, m, n], v, lambda v, n=n: pw_tol(v, n, 16))
add("fin.bond_price", [1000, 5, 5, 10], 1000.0, 1e-9)                    # par bond prices at par
arity_type("fin.annuity_pv", [100, 5, 10])
arity_type("fin.annuity_fv", [100, 5, 10])
arity_type("fin.perpetuity_pv", [100, 5])
arity_type("fin.bond_price", [1000, 5, 6, 10])
ERRORS += [("fin.annuity_pv", [100, 5, -1], "DOMAIN"), ("fin.annuity_pv", [100, -100, 5], "DOMAIN"),
           ("fin.annuity_fv", [100, 5, -1], "DOMAIN"), ("fin.annuity_fv", [100, -120, 5], "DOMAIN"),
           ("fin.perpetuity_pv", [100, 0], "DOMAIN"), ("fin.perpetuity_pv", [100, -5], "DOMAIN"),
           ("fin.bond_price", [1000, 5, 6, -1], "DOMAIN"), ("fin.bond_price", [1000, 5, -100, 5], "DOMAIN"),
           ("fin.annuity_fv", [100, 100, 2000], "NONFINITE")]

# --- depreciation (Excel SLN, DDB with factor 2, SYD) ---------------------------------------------


def ddb_ref(cost, salvage, life, period):
    book, charge = F(cost), Fr(0)
    rate = Fr(2, life)
    for _ in range(period):
        charge = max(min(book * rate, book - F(salvage)), Fr(0))
        book -= charge
    return charge


for c, s, l in [(10000, 1000, 5), (10000, 0, 4), (5000, 5000, 3), (12345.67, 345.67, 7), (1000, 100, 2.5),
                (-100, -200, 4)]:
    pq("fin.depreciation_straight", [c, s, l], (F(c) - F(s)) / F(l))
for c, s, l, p in [(10000, 1000, 5, 1), (10000, 1000, 5, 2), (10000, 1000, 5, 3), (10000, 1000, 5, 4),
                   (10000, 1000, 5, 5), (1000, 0, 1, 1), (10000, 9000, 5, 2), (2400, 300, 10, 10), (5000, 0, 3, 3)]:
    pq("fin.depreciation_declining", [c, s, l, p], ddb_ref(c, s, l, p), 2 * p + 4)
for c, s, l, p in [(10000, 1000, 5, 1), (10000, 1000, 5, 5), (30000, 7500, 10, 10), (5000, 0, 3, 2), (1000, 1000, 4, 1)]:
    pq("fin.depreciation_syd", [c, s, l, p], (F(c) - F(s)) * (l - p + 1) * 2 / (l * (l + 1)))
arity_type("fin.depreciation_straight", [10000, 1000, 5])
arity_type("fin.depreciation_declining", [10000, 1000, 5, 1])
arity_type("fin.depreciation_syd", [10000, 1000, 5, 1])
ERRORS += [("fin.depreciation_straight", [1000, 2000, 5], "DOMAIN"), ("fin.depreciation_straight", [1000, 0, 0], "DOMAIN"),
           ("fin.depreciation_straight", [1000, 0, -5], "DOMAIN"),
           ("fin.depreciation_declining", [1000, 0, 5, 6], "DOMAIN"), ("fin.depreciation_declining", [1000, 0, 5, 0], "DOMAIN"),
           ("fin.depreciation_declining", [1000, 0, 2.5, 1], "DOMAIN"), ("fin.depreciation_declining", [1000, 2000, 5, 1], "DOMAIN"),
           ("fin.depreciation_declining", [-1000, -2000, 5, 1], "DOMAIN"),
           ("fin.depreciation_syd", [1000, 0, 5, 6], "DOMAIN"), ("fin.depreciation_syd", [1000, 0, 0, 0], "DOMAIN"),
           ("fin.depreciation_syd", [1000, 2000, 5, 1], "DOMAIN"), ("fin.depreciation_syd", [1000, 0, 5, 1.5], "DOMAIN")]

# --- effective / nominal rate ----------------------------------------------------------------------
for i, n in [(12, 12), (5, 1), (6, 2), (10, 365), (0, 12), (-5, 4), (3.65, 0.5), (100, 1)]:
    v = ((1 + R(i) / M(n)) ** M(n) - 1) * 100
    fin("fin.effective_rate", [i, n], v, lambda v, n=n: pw_tol(v, n, 16))
for e, n in [(12.682503013196977, 12), (5, 1), (6.09, 2), (0, 12), (-5, 4), (10, 365), (100, 2)]:
    v = M(n) * ((1 + R(e)) ** (1 / M(n)) - 1) * 100
    fin("fin.nominal_rate", [e, n], v, lambda v, n=n: pw_tol(v, 1 / n, 16))
add("fin.effective_rate", [12, 12], 12.682503013196977, 1e-12)            # textbook 12.68 %
arity_type("fin.effective_rate", [12, 12])
arity_type("fin.nominal_rate", [12, 12])
ERRORS += [("fin.effective_rate", [12, 0], "DOMAIN"), ("fin.effective_rate", [12, -1], "DOMAIN"),
           ("fin.effective_rate", [-1200, 12], "DOMAIN"), ("fin.nominal_rate", [12, 0], "DOMAIN"),
           ("fin.nominal_rate", [-100, 12], "DOMAIN"), ("fin.nominal_rate", [-150, 12], "DOMAIN")]

# --- payback period (flows are periods 1..n, linear interpolation inside the crossing period) ------


def payback_ref(initial, flows):
    cum = Fr(0)
    for i, c in enumerate(flows):
        nxt = cum + F(c)
        if nxt >= F(initial):
            return i + (F(initial) - cum) / F(c)
        cum = nxt
    return None


for ini, flows in [(1000, [300, 400, 500]), (100, [50, 50]), (100, [100]), (100, [40, 40, 40]), (1000, [500, -200, 800]),
                   (250, [0, 100, 200]), (1, [0.25, 0.25, 0.25, 0.25]), (100, [150])]:
    pq("fin.payback_period", [ini, flows], payback_ref(ini, flows), 8)
arity_type("fin.payback_period", [100, [50, 60]])
ERRORS += [("fin.payback_period", [0, [50]], "DOMAIN"), ("fin.payback_period", [-100, [50]], "DOMAIN"),
           ("fin.payback_period", [100, []], "EMPTY"), ("fin.payback_period", [100, [10, 20]], "NO_CONVERGE"),
           ("fin.payback_period", [100, [-50, 120]], "NO_CONVERGE"), ("fin.payback_period", [100, 50], "TYPE"),
           ("fin.payback_period", [100, ["50"]], "TYPE")]

# ==========================================================================
# PROPERTIES (fixed seeds)
# ==========================================================================


def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else ("ERR", v)


def _close(a, b, r=8 * U, a_tol=0.0):
    return (isinstance(a, (int, float)) and isinstance(b, (int, float))
            and abs(a - b) <= r * max(abs(a), abs(b)) + a_tol)


def prop_unit_round_trip(run):
    """For every linear unit op and random (x, a, b, c): b->a after a->b returns x; a->b->c equals a->c
    (8 ulps); scaling: f(k x) = k f(x) for k = 2."""
    rng, out = random.Random(21101), []
    for op, table in UNITS.items():
        names = [u for u in table if u != "psi"]
        for _ in range(8):
            x = rng.uniform(-1e4, 1e4)
            a, b, c = rng.choice(names), rng.choice(names), rng.choice(names)
            y = _ok(run, op, [x, a, b])
            back = _ok(run, op, [y, b, a])
            if not _close(back, x):
                out.append(f"{op}: {x} {a}->{b}->{a} = {back}")
            z = _ok(run, op, [y, b, c])
            direct = _ok(run, op, [x, a, c])
            if not _close(z, direct, 12 * U):
                out.append(f"{op}: {a}->{b}->{c} {z} != {a}->{c} {direct}")
            if not isinstance(y, float) or _ok(run, op, [2 * x, a, b]) != 2 * y:
                out.append(f"{op}: not linear at {x} {a}->{b}")
    return out


def prop_temp_round_trip(run):
    """C->F->C, C->K->C, F->K->F return the input (absolute tolerance as temp_tol); C->F is affine with
    slope 9/5."""
    rng, out = random.Random(21102), []
    for _ in range(40):
        x = rng.uniform(-200, 2000)
        for a, b in (("C", "F"), ("C", "K"), ("F", "K"), ("K", "F")):
            if a == "K" and x < 0:
                continue
            y = _ok(run, "unit.temp", [x, a, b])
            back = _ok(run, "unit.temp", [y, b, a])
            if not _close(back, x, 0, 4 * temp_tol(x)):
                out.append(f"temp {x} {a}->{b}->{a} = {back}")
        f1, f2 = _ok(run, "unit.temp", [x, "C", "F"]), _ok(run, "unit.temp", [x + 10, "C", "F"])
        if not _close(f2 - f1, 18.0, 0, 4 * temp_tol(x)):
            out.append(f"temp slope at {x}: {f2 - f1}")
    return out


def prop_pct_inverses(run):
    """change(v, increase(v, p)) = p; reverse(increase(v, p), p) = v; ratio(of(v, p), v) = p;
    decrease(v, p) = increase(v, -p); apply(v, [p]) = increase(v, p); point_change(a, b) = -(b, a);
    diff is symmetric."""
    rng, out = random.Random(21103), []
    for _ in range(60):
        v = rng.uniform(-1e4, 1e4) or 1.0
        p = rng.uniform(-95, 300)
        up = _ok(run, "pct.increase", [v, p])
        if not _close(_ok(run, "pct.change", [v, up]), p, 0, 1e-11 * max(1, abs(p))):
            out.append(f"change(v, increase(v, {p})) at v={v}")
        if not _close(_ok(run, "pct.reverse", [up, p]), v, 1e-14):
            out.append(f"reverse(increase({v}, {p}), {p})")
        if not _close(_ok(run, "pct.ratio", [_ok(run, "pct.of", [v, p]), v]), p, 1e-14):
            out.append(f"ratio(of({v}, {p}), {v})")
        if _ok(run, "pct.decrease", [v, p]) != _ok(run, "pct.increase", [v, -p]):
            out.append(f"decrease({v},{p}) != increase({v},{-p})")
        if _ok(run, "pct.apply", [v, [p]]) != up:
            out.append(f"apply({v}, [{p}]) != increase")
        w = rng.uniform(-50, 50)
        if _ok(run, "pct.point_change", [p, w]) != -_ok(run, "pct.point_change", [w, p]):
            out.append(f"point_change antisymmetry {p} {w}")
        if _ok(run, "pct.diff", [v, w]) != _ok(run, "pct.diff", [w, v]):
            out.append(f"diff symmetry {v} {w}")
        if _ok(run, "fin.roi", [v, up]) != _ok(run, "pct.change", [v, up]):
            out.append(f"roi != pct.change at {v}")
        if _ok(run, "fin.discount", [v, p]) != _ok(run, "pct.decrease", [v, p]):
            out.append(f"discount != pct.decrease at {v}, {p}")
    return out


def prop_tvm_consistency(run):
    """present_value(future_value(x, r, n), r, n) = x; compound(p, r, 1, n) = future_value(p, r, n);
    annuity_fv = annuity_pv (1+r)^n; annuity_pv(loan_payment(p, a, n), a/12, n) = p; loan_total_interest =
    sum of amort_interest; amort_principal sums to p; balance(k) = balance(k-1) - principal(k);
    bond at coupon = market prices at par; effective/nominal inverse."""
    rng, out = random.Random(21104), []
    for _ in range(15):
        x = rng.uniform(100, 1e5)
        r = rng.uniform(-5, 15)
        n = rng.randint(1, 40)
        fv = _ok(run, "fin.future_value", [x, r, n])
        if not _close(_ok(run, "fin.present_value", [fv, r, n]), x, (2 * n + 16) * U):
            out.append(f"pv(fv({x},{r},{n}))")
        if not _close(_ok(run, "fin.compound", [x, r, 1, n]), fv, (2 * n + 16) * U):
            out.append(f"compound(.,1,.) != future_value at {x},{r},{n}")
        apv, afv = _ok(run, "fin.annuity_pv", [x, r, n]), _ok(run, "fin.annuity_fv", [x, r, n])
        if r != 0 and not _close(apv * (1 + r / 100) ** n, afv, (4 * n + 32) * U):
            out.append(f"annuity_fv != annuity_pv (1+r)^n at {r},{n}")
        c = round(rng.uniform(1, 10), 2)
        if not _close(_ok(run, "fin.bond_price", [1000, c, c, n]), 1000.0, (2 * n + 32) * U):
            out.append(f"par bond {c} {n}")
        m = rng.choice([1, 2, 4, 12, 365])
        eff = _ok(run, "fin.effective_rate", [abs(r), m])
        if not _close(_ok(run, "fin.nominal_rate", [eff, m]), abs(r), 1e-9):
            out.append(f"nominal(effective({abs(r)},{m}))")
    for _ in range(6):
        p = rng.uniform(1000, 5e5)
        a = rng.uniform(0.5, 12)
        n = rng.choice([12, 24, 36, 60, 120])
        pmt = _ok(run, "fin.loan_payment", [p, a, n])
        if not _close(_ok(run, "fin.annuity_pv", [pmt, a / 12, n]), p, (4 * n + 32) * U):
            out.append(f"annuity_pv(pmt) != principal at {p},{a},{n}")
        ints = [_ok(run, "fin.amort_interest", [p, a, n, k]) for k in range(1, n + 1)]
        prin = [_ok(run, "fin.amort_principal", [p, a, n, k]) for k in range(1, n + 1)]
        if not _close(math.fsum(ints), _ok(run, "fin.loan_total_interest", [p, a, n]), 1e-10):
            out.append(f"sum interest != total interest at {p},{a},{n}")
        if not _close(math.fsum(prin), p, 1e-11):
            out.append(f"sum principal != principal at {p},{a},{n}")
        for k in (1, n // 2, n):
            b0, b1 = _ok(run, "fin.loan_balance", [p, a, n, k - 1]), _ok(run, "fin.loan_balance", [p, a, n, k])
            if not _close(b0 - prin[k - 1], b1, 0, 1e-9 * p):
                out.append(f"balance step {k} at {p},{a},{n}")
            if not _close(ints[k - 1] + prin[k - 1], pmt, 1e-13):
                out.append(f"interest + principal != payment at period {k}")
    return out


def prop_npv_at_irr(run):
    """For conventional projects (one outflow then inflows): npv(irr(flows), flows) ~ 0 relative to
    the gross flows; npv is decreasing in the rate; npv(0, flows) = sum(flows)."""
    rng, out = random.Random(21105), []
    for _ in range(25):
        k = rng.randint(1, 12)
        inflow = [round(rng.uniform(0, 500), 2) for _ in range(k)]
        flows = [-round(rng.uniform(100, 2000), 2)] + inflow
        if sum(inflow) <= 0:
            continue
        irr = _ok(run, "fin.irr", [flows])
        if not isinstance(irr, float):      # the root lies in (-99.99 %, 1000 %) for these flows
            out.append(f"irr {flows} -> {irr}")
            continue
        v = _ok(run, "fin.npv", [irr, flows])
        gross = sum(abs(c) for c in flows)
        if not isinstance(v, float) or abs(v) > 1e-9 * gross:
            out.append(f"npv(irr) = {v} for {flows}")
        lo, hi = _ok(run, "fin.npv", [irr - 1, flows]), _ok(run, "fin.npv", [irr + 1, flows])
        if not (lo > 0 > hi):
            out.append(f"npv not decreasing through irr for {flows}")
        if not _close(_ok(run, "fin.npv", [0, flows]), math.fsum(flows), 0, 1e-12 * gross):
            out.append(f"npv(0) != sum for {flows}")
    return out


def prop_angles_and_inches(run):
    """deg_to_dms -> dms_to_deg round trip within the 1e-6 arc-second rounding; dms_to_deg agrees with
    unit.angle-free arithmetic d + m/60 + s/3600; mm_to_inch_fraction's text parses back (via
    inch_fraction_to_mm) to inches * 25.4 and |error_mm| <= 25.4 / (2 den)."""
    rng, out = random.Random(21106), []
    for _ in range(40):
        deg = rng.uniform(-400, 400)
        o = _ok(run, "unit.deg_to_dms", [deg])
        sgn = -1 if o["negative"] else 1
        back = _ok(run, "unit.dms_to_deg", [sgn * o["degrees"] if o["degrees"] else (-0.0 if sgn < 0 else 0),
                                            o["minutes"], o["seconds"]])
        if not _close(back, deg, 0, 0.5e-6 / 3600 + 1e-12):
            out.append(f"dms round trip {deg} -> {o} -> {back}")
        mm_ = rng.uniform(-500, 500)
        den = 2 ** rng.randint(1, 10)
        f = _ok(run, "unit.mm_to_inch_fraction", [mm_, den])
        if abs(f["error_mm"]) > 25.4 / (2 * den) * (1 + 1e-12):
            out.append(f"inch fraction error {mm_} {den}: {f}")
        mm_back = _ok(run, "unit.inch_fraction_to_mm", [f["text"]])
        if not _close(mm_back, f["inches"] * 25.4, 4 * U, 1e-300):
            out.append(f"inch text {f['text']} -> {mm_back}")
    return out


PROPERTIES = [prop_unit_round_trip, prop_temp_round_trip, prop_pct_inverses, prop_tvm_consistency, prop_npv_at_irr,
              prop_angles_and_inches]

# ===========================================================================
# KNOWN_DEFECTS: (op, args, (kind, engine value), correct value, explanation)
# A correct value of ("err", code) means the engine should have refused.
# Not run by verify_themes.py.
# ===========================================================================
DOMAIN_ERR = ("err", "DOMAIN")
NF = ("err", "NONFINITE")
_MORTGAGE = [-200000] + [1199.10] * 360
_LONG = [-1000] + [100] * 84
_PSI = LBF / IN ** 2


def _ann_pv(p, r, n):
    rr = R(r)
    return float(M(p) * (1 - (1 + rr) ** (-M(n))) / rr)


def _ann_fv(p, r, n):
    rr = R(r)
    return float(M(p) * ((1 + rr) ** M(n) - 1) / rr)


def _eff(i, n):
    return float(((1 + R(i) / M(n)) ** M(n) - 1) * 100)


def _nom(e, n):
    return float(M(n) * ((1 + R(e)) ** (1 / M(n)) - 1) * 100)


_CANCEL = ("cancellation: the closed form computes q = (1+r)^n with powf/powi from the ROUNDED double 1+r and then "
           "q - 1 (or 1 - q^-1); the rounding of 1+r (up to 1.1e-16 absolute) becomes a relative error of about "
           "eps / r in q - 1, i.e. it is amplified by q / (q - 1) ~ 1 / (n r) when n r is small. "
           "Fix: q - 1 = expm1(n * log1p(r)) (and 1 - q^-1 = -expm1(-n * log1p(r))).")

KNOWN_DEFECTS = [
    # --- unit factors ---------------------------------------------------------------------------------------
    ("unit.pressure", [1, "psi", "Pa"], ("ok", 6894.757293168), float(_PSI),
     "practical.rs PRESSURE: psi = 6894.757293168, a 13-significant-digit truncation of lbf / in^2 = "
     "0.45359237 * 9.80665 / 0.0254^2 = 6894.757293168361336722... Pa (exact; NIST SP 811 B.8 prints 6.894 757 E+03). "
     "rel -5.25e-14, 398 ulps. Every psi conversion inherits it (rel 5.2e-14). The other 60 factors of the "
     "unit tables are the correctly rounded exact definitions. Fix: 6894.757293168361."),
    ("unit.pressure", [100, "Pa", "psi"], ("ok", 0.014503773773021682), float(100 / _PSI),
     "As above, the inverse direction."),
    # --- case-insensitive unit names collide with SI prefixes ----------------------------------------------
    ("unit.power", [1, "mW", "W"], ("ok", 1000000.0), 0.001,
     "practical.rs convert matches unit keys with eq_ignore_ascii_case, so the milli prefix 'm' is read as mega "
     "'M': 1 mW -> 1e6 W, a factor 1e9 wrong, silently. A unit that is not in the table must be UNIT (or "
     "supported); case-folding is only safe when no two SI symbols differ by case (m/M, p/P, k/K-elvin...). "
     "Correct 0.001 W (or ('err', 'UNIT')). Fix: match case-sensitively and add explicit lower-case aliases."),
    ("unit.pressure", [1, "mPa", "Pa"], ("ok", 1000000.0), 0.001, "As above: mPa read as MPa."),
    ("unit.energy", [1, "mJ", "J"], ("ok", 1000000.0), 0.001, "As above: mJ read as MJ."),
    ("unit.frequency", [1, "mHz", "Hz"], ("ok", 1000000.0), 0.001, "As above: mHz read as MHz."),
    ("unit.force", [1, "mN", "N"], ("ok", 1000000.0), 0.001,
     "As above: mN read as MN. The source comment next to FORCE notes the hazard ('MN and mN') but only "
     "guards against two keys in one table, not against a user's mN."),
    ("unit.mass", [1, "Mg", "kg"], ("ok", 1e-06), 1000.0,
     "As above, the other way: megagram (Mg = tonne) read as milligram mg."),
    ("unit.data", [1, "kb", "B"], ("ok", 1000.0), 125.0,
     "As above: 'kb' (kilobit, IEEE 1541 / common usage: 1 kb = 1000 bit = 125 B) read as KB = 1000 bytes, "
     "8x too large. The table's bit unit is 'bit'."),
    ("unit.data", [1, "Mb", "MB"], ("ok", 1.0), 0.125, "As above: Mb (megabit) read as MB (megabyte)."),
    ("unit.data", [1, "b", "B"], ("ok", 1.0), 0.125, "As above: 'b' (bit, IEEE 1541) read as 'B' (byte)."),
    # --- intermediate overflow ------------------------------------------------------------------------------
    ("unit.length", [1e308, "km", "km"], NF, 1e308,
     "practical.rs convert: x * f / t overflows in x * f before the division; an identity conversion of a "
     "finite value fails. Fix: x * (f / t) (one rounding more) or scale by the larger of f, t first."),
    ("unit.length", [1e308, "mi", "km"], NF, float(F(1e308) * MI / 1000),
     "As above: 1e308 * 1609.344 overflows although the true 1.609344e308 km is finite."),
    ("pct.of", [1e308, 50], NF, 5e307,
     "practical.rs: a * p / 100 overflows in a * p; true 5e307. Fix: a * (p / 100) or a / 100 * p."),
    ("pct.change", [-1e308, 1e308], NF, -200.0,
     "practical.rs: (new - old) overflows before / old; true (2e308 / -1e308) x 100 = -200 %. "
     "Fix: new / old - 1 when |new - old| would overflow."),
    ("fin.roi", [-1e308, 1e308], NF, -200.0, "practical.rs: same expression as pct.change."),
    ("pct.diff", [1e308, -1e308], NF, 200.0,
     "practical.rs: |a| + |b| and a - b both overflow; inf / inf = NaN -> NONFINITE; true 200 %. "
     "Fix: halve before adding (|a|/2 + |b|/2, |a/2 - b/2|)."),
    ("fin.margin", [-1e308, 1e308], NF, 200.0, "practical.rs: (price - cost) overflows before / price."),
    ("fin.depreciation_straight", [1e308, -1e308, 4], NF, 5e307,
     "practical.rs: (cost - salvage) overflows before / life; true 5e307."),
    # --- unit.temp: absolute zero only checked at a kelvin end ---------------------------------------------
    ("unit.temp", [-500, "C", "F"], ("ok", -868.0), DOMAIN_ERR,
     "practical.rs temp: DOMAIN only when the input or output unit is K and the kelvin value is negative; "
     "-500 C (below -273.15 C) converts to F without complaint, while [-500, 'C', 'K'] is DOMAIN. "
     "Fix: check the Celsius intermediate c < -273.15."),
    ("unit.temp", [-1000, "F", "C"], ("ok", -573.3333333333334), DOMAIN_ERR, "As above: -1000 F < -459.67 F."),
    # --- IRR ------------------------------------------------------------------------------------------------
    ("fin.irr", [_MORTGAGE], NF, float(irr_ref(_MORTGAGE)),
     "practical.rs irr: the bracket end lo = -0.9999 gives (1+lo)^t = 1e-4^t, which underflows to 0 for "
     "t >= ~78, so NPV(lo) = cf / 0 = inf and the op returns NONFINITE for ANY series of 78+ flows - e.g. a "
     "30-year monthly mortgage (-200000, 360 x 1199.10; true IRR 0.49999932 %/month). Also [-1000, 84 x 100]. "
     "Fix: evaluate NPV in the discount factor v = 1/(1+r) by Horner, or bracket from a finite NPV, and treat "
     "inf at the left end as 'positive'."),
    ("fin.irr", [_LONG], NF, float(irr_ref(_LONG)), "As above, 85 flows."),
    ("fin.irr", [[-100, 230, -132]], ("err", "NO_CONVERGE"), 10.0,
     "practical.rs irr: NPV = -100 + 230 v - 132 v^2 has two roots, r = 10 % and r = 20 % (two sign changes), "
     "both inside the bracket; NPV has the same sign at both bracket ends, so the bisection reports "
     "NO_CONVERGE, whose comment says 'no root in the bracket' - false here. Excel / LibreOffice IRR return "
     "10 % (default guess 10 %). Correct: 10.0 (the root nearest the conventional guess; 20.0 is the other), "
     "or a distinct 'multiple roots' error. Fix: scan the bracket for sign changes before bisecting."),
    ("fin.irr", [[0, 0]], ("ok", -99.99), DOMAIN_ERR,
     "practical.rs irr: all-zero flows make every rate a root; flo * fhi = 0 passes the sign test and the "
     "bisection collapses to the bracket end, returning -99.99 % as if it were the IRR. Correct: an error "
     "(DOMAIN, or NO_CONVERGE as for flows without a sign change). Same for [[0, 0, 0, 0]]."),
    # --- NPV ------------------------------------------------------------------------------------------------
    ("fin.npv", [-50, [1] + [0] * 1100], NF, 1.0,
     "practical.rs npv_at: cf / (1+r)^t with (1+r)^t = 0.5^t underflowing to 0 for t > 1074 gives 0 / 0 = "
     "NaN for a zero flow (and inf for a non-zero one, whose true value does overflow). True NPV 1. Low "
     "severity. Fix: cf * (1+r)^-t, or skip zero flows."),
    # --- cancellation at small n r (expm1 / log1p) -------------------------------------------------------
    ("fin.loan_payment", [100000, 4.5, 1], ("ok", 100375.00000000212), float(pmt_ref(100000, 4.5, 1)),
     "practical.rs loan_payment p r q / (q - 1): " + _CANCEL + " A one-month loan must cost exactly "
     "p (1 + r) = 100375; the engine is 146 ulps (rel 2.1e-14) off. Realistic loans are affected too: "
     "[5000, -1, 24] and [-1000, 6, 12] are 164 and 120 ulps off; loan_total_interest / amort_principal inherit it."),
    ("fin.loan_payment", [5000, -1, 24], ("ok", 206.17012967630419), float(pmt_ref(5000, -1, 24)), "As above."),
    ("fin.loan_payment", [-1000, 6, 12], ("ok", -86.06642970708236), float(pmt_ref(-1000, 6, 12)), "As above."),
    ("fin.loan_payment", [100000, 0.000001, 360], ("ok", 277.77779659712473), float(pmt_ref(100000, 0.000001, 360)),
     "As above at a tiny rate: rel 8.3e-8."),
    ("fin.loan_total_interest", [100000, 4.5, 1], ("ok", 375.0000000021246), float(pmt_ref(100000, 4.5, 1) - 100000),
     "monthly_payment (practical.rs) has the same q - 1; n pmt - p then amplifies it: 375 is exact, the "
     "engine is off by 2.1e-9 (rel 5.7e-12)."),
    ("fin.loan_total_interest", [5000, -1, 24], ("ok", -51.91688776869978), float(pmt_ref(5000, -1, 24) * 24 - 5000),
     "As above (rel 2.2e-12)."),
    ("fin.loan_total_interest", [-1000, 6, 12], ("ok", -32.79715648498836), float(pmt_ref(-1000, 6, 12) * 12 + 1000),
     "As above (rel 6.2e-13)."),
    ("fin.loan_total_interest", [100000, 0.000001, 360], ("ok", 0.006774964902433567),
     float(pmt_ref(100000, 0.000001, 360) * 360 - 100000),
     "As above at a tiny rate: the engine's total interest is 55 % too small (0.00677 vs 0.01504)."),
    ("fin.amort_principal", [100000, 4.5, 1, 1], ("ok", 100000.00000000212), 100000.0,
     "pmt - interest inherits the payment error: the single payment's principal must be exactly 100000."),
    ("fin.amort_principal", [5000, -1, 24, 1], ("ok", 210.33679634297084),
     float(pmt_ref(5000, -1, 24) - 5000 * R(-1) / 12), "As above."),
    ("fin.amort_principal", [-1000, 6, 12, 1], ("ok", -81.06642970708236),
     float(pmt_ref(-1000, 6, 12) + 1000 * R(6) / 12), "As above."),
    ("fin.loan_balance", [100000, 1e-9, 360, 180], ("ok", 49999.99999999999), float(bal_ref(100000, 1e-9, 360, 180)),
     "practical.rs balance_after p q - pmt (q - 1) / r at a tiny rate: (q - 1) / r loses the interest "
     "entirely (rel 7.5e-11). Fix: p (q_n - q_k) / (q_n - 1) with expm1 / log1p."),
    ("fin.annuity_pv", [100, 1e-10, 10], ("ok", 1000.088900582341), _ann_pv(100, 1e-10, 10),
     "practical.rs annuity_pv pmt (1 - (1+r)^-n) / r: " + _CANCEL + " At r = 1e-12 per period the result is "
     "8.9e-5 relative off (true 999.9999999945, below the r = 0 limit 1000; the engine is above it)."),
    ("fin.annuity_fv", [100, 1e-10, 10], ("ok", 1000.088900582341), _ann_fv(100, 1e-10, 10),
     "practical.rs annuity_fv pmt ((1+r)^n - 1) / r: as above."),
    ("fin.annuity_pv", [100, 0.0001, 10], ("ok", 999.9944999394828), _ann_pv(100, 0.0001, 10),
     "As above at r = 1e-6 per period: rel 8.3e-11."),
    ("fin.annuity_fv", [100, 0.0001, 10], ("ok", 1000.0044999403102), _ann_fv(100, 0.0001, 10), "As above: rel 7.2e-11."),
    ("fin.bond_price", [1000, 5, 1e-10, 10], ("ok", 1500.0444502811697),
     float(M(50) * (1 - (1 + R(1e-10)) ** -10) / R(1e-10) + 1000 / (1 + R(1e-10)) ** 10),
     "practical.rs bond_price: the coupon annuity has the same (1 - (1+r)^-n) / r cancellation (rel 3e-5)."),
    ("fin.effective_rate", [10, 365], ("ok", 10.515578161623251), _eff(10, 365),
     "practical.rs effective_rate ((1 + i/n)^n - 1) x 100: " + _CANCEL + " Daily compounding of 10 % is "
     "1794 ulps (rel 3e-13) off; the tolerance here concedes n + 16 = 381 ulps for the rounded base."),
    ("fin.effective_rate", [-5, 4], ("ok", -4.9070288085937275), _eff(-5, 4),
     "As above: the true value is exactly -4.90702880859375 ((0.9875^4 - 1) x 100, a terminating decimal); "
     "the engine is 25 ulps off."),
    ("fin.effective_rate", [5, 1e9], ("ok", 5.1271100723838), _eff(5, 1e9),
     "As above near the continuous limit e^0.05 - 1: rel 8.5e-8."),
    ("fin.effective_rate", [1e-9, 12], ("ok", 1.000000082740371e-09), _eff(1e-9, 12), "As above: rel 8.3e-8."),
    ("fin.nominal_rate", [10, 365], ("ok", 9.532262476476205), _nom(10, 365),
     "practical.rs nominal_rate n ((1 + e)^(1/n) - 1) x 100: the root is within 1/2 ulp of 1, then - 1 "
     "cancels: 598 ulps off for daily compounding. Fix: n expm1(log1p(e) / n)."),
    ("fin.nominal_rate", [5, 1e9], ("ok", 4.879008308478205), _nom(5, 1e9),
     "As above near the continuous rate ln 1.05: rel 1.7e-6."),
    ("fin.nominal_rate", [1e-9, 12], ("ok", 1.000000082740371e-09), _nom(1e-9, 12), "As above: rel 8.3e-8."),
    ("fin.compound", [1000, 5, 1e9, 1], ("ok", 1051.2711007238381),
     float(1000 * (1 + R(5) / M(1e9)) ** M(1e9)),
     "practical.rs compound p (1 + r/n)^(n t): with the base rounded to a double the power amplifies its "
     "error n t-fold: rel 4.1e-9 at n = 1e9 (continuous-compounding approximation). Fix: "
     "p exp(n t log1p(r/n))."),
    ("fin.future_value", [1000, 1e-7, 1e9], ("ok", 2718.28205201156), float(1000 * (1 + R(1e-7)) ** M(1e9)),
     "practical.rs future_value pv (1+r)^n: as above, rel 8.3e-8. Fix: pv exp(n log1p(r))."),
    ("fin.cagr", [1, 1.0000001, 1000], ("ok", 1.000000082740371e-08),
     float(((M(1.0000001) / 1) ** (mp(1) / 1000) - 1) * 100),
     "practical.rs cagr ((end/begin)^(1/years) - 1) x 100: the root is within 1/2 ulp of 1, then - 1 "
     "cancels: rel 1.3e-7. Fix: expm1(log(end/begin) / years)."),
    ("fin.real_rate", [5, 2], ("ok", 2.941176470588247), float(((1 + Fr(5, 100)) / (1 + Fr(2, 100)) - 1) * 100),
     "practical.rs real_rate ((1 + n) / (1 + i) - 1) x 100: the quotient is rounded near 1, then - 1 "
     "cancels: 26 ulps for 5 % / 2 %. Fix: (n - i) / (1 + i) x 100 (exact Fisher, no cancellation)."),
    ("fin.real_rate", [2.0000001, 2], ("ok", 9.803922118578612e-08),
     float(((1 + F(2.0000001) / 100) / (1 + Fr(2, 100)) - 1) * 100), "As above: rel 5.8e-8."),
    # --- intermediate overflow of (1+r)^n ------------------------------------------------------------------
    ("fin.loan_payment", [1000, 12, 100000], NF, float(pmt_ref(1000, 12, 100000)),
     "practical.rs loan_payment p r q / (q - 1): q = 1.01^100000 overflows, inf / inf = NaN -> NONFINITE; "
     "the true payment tends to the perpetuity p r = 10 (annuity_pv of the same loan is fine). Fix: "
     "p r / (1 - q^-1). Same in monthly_payment (loan_total_interest, amort_*)."),
    ("fin.loan_total_interest", [1000, 12, 100000], NF, float(pmt_ref(1000, 12, 100000) * 100000 - 1000),
     "As above (monthly_payment)."),
    ("fin.amort_interest", [1000, 12, 100000, 1], NF, 10.0, "As above: the first month's interest is p r = 10."),
    # --- sibling inconsistencies ------------------------------------------------------------------------
    ("fin.loan_payment", [1000, -1200, 12], ("ok", 0.0), DOMAIN_ERR,
     "practical.rs loan_payment has no 1 + r > 0 check: a -1200 % annual rate (r = -1 per month) gives a "
     "payment of 0; its siblings loan_total_interest / loan_balance / amort_* (monthly_payment) refuse it with "
     "DOMAIN. [1000, -2400, 12] -> NONFINITE instead of DOMAIN."),
    ("fin.loan_payment", [1000, -2400, 12], NF, DOMAIN_ERR, "As above."),
    ("fin.loan_payment", [1000, 5, 12.0], ("err", "TYPE"), float(pmt_ref(1000, 5, 12)),
     "practical.rs loan_payment reads months with as_u64, so the whole-number double 12.0 (and -12, 12.5) is "
     "TYPE; loan_total_interest / loan_balance / amort_* use count(), which accepts 12.0 and gives DOMAIN for "
     "12.5 / -12. Fix: use count() here too."),
    ("fin.compound", [100, -300, 1, 3], ("ok", -800.0), DOMAIN_ERR,
     "practical.rs compound has no 1 + r/n > 0 check: a loss of more than 100 % per period gives a negative "
     "base, so integer exponents produce sign-alternating amounts (-800, then 400 for t = 2) and fractional "
     "ones NaN (NONFINITE). fin.present_value refuses 1 + r <= 0 and fin.future_value 1 + r < 0 with DOMAIN."),
    ("fin.compound", [100, -300, 1, 2], ("ok", 400.0), DOMAIN_ERR, "As above."),
]

# Cases pinned above are not repeated in CASES / ERRORS (they would fail by construction).
_KD = {(op, repr(a)) for op, a, *_ in KNOWN_DEFECTS}
CASES[:] = [c for c in CASES if (c[0], repr(c[1])) not in _KD]
ERRORS[:] = [e for e in ERRORS if (e[0], repr(e[1])) not in _KD]
