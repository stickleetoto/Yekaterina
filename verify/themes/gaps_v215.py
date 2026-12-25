"""Theme v2.15 gaps: the ten visible operations that had no value reference.

chem.molality, chem.poh_from_oh, optics.grating_spacing, optics.illuminance,
optics.luminous_intensity, signal.window_bartlett, signal.window_blackman,
signal.window_hamming, thermo.convection, thermo.thermal_stress.

Independent of src/ (deliberately not read). The contract of each operation is
taken from yk.spec (argument names, order, result type), from the engine's
summary text (full_audit/summaries_v15.json; yk.find returns names only) and
from the standard definition. Every expected value is computed here, never
copied from the engine:

- quotients and products: exact rational arithmetic (fractions.Fraction on the
  exact binary value of every input), rounded ONCE to the nearest double
  (CPython's int / int true division is correctly rounded, subnormals
  included); cross-checked against mpmath at 60 digits at import;
- -log10 and the cosine windows: mpmath (50 digits, cospi on the exact rational
  angle), rounded once; the windows are cross-checked against numpy.hamming /
  numpy.blackman / numpy.bartlett at import (assert).

Definitions (SI):
- chem.molality(moles, solvent_kg) = moles / solvent_kg   [mol/kg]. Amount in
  mol and solvent mass in KILOGRAMS, as the argument names say (probe 2, 4 ->
  0.5: no gram conversion).
- chem.poh_from_oh(value) = -log10([OH-]), [OH-] in mol/L (pOH is defined on
  the numerical value of the concentration; activity = concentration).
- optics.grating_spacing(lines_per_m) = 1 / lines_per_m   [m]. Lines per METRE
  (probe 2 -> 0.5); 600 lines/mm is 6e5.
- optics.illuminance(lumens, area) = lumens / area   [lx = lm/m^2], uniform
  flux over the area.
- optics.luminous_intensity(lumens, solid_angle) = lumens / solid_angle
  [cd = lm/sr], uniform emission into the solid angle.
- thermo.convection(h, area, delta_t) = h * area * delta_t   [W], Newton's law
  of cooling; delta_t is a difference and may be negative (heat flows the
  other way).
- thermo.thermal_stress(young_modulus, alpha, delta_t) = E * alpha * delta_t
  [Pa], fully constrained rod, MAGNITUDE convention with the sign of delta_t
  (the summary's "sigma = E alpha dT"; the tension-positive convention of
  mechanics texts is -E alpha dT, see the report). alpha may be negative
  (negative-expansion materials).
- signal.window_hamming(n) [i] = 0.54 - 0.46 cos(2 pi i / (n - 1));
  signal.window_blackman(n)[i] = 0.42 - 0.5 cos(2 pi i / (n - 1)) + 0.08 cos(4 pi i / (n - 1));
  signal.window_bartlett(n)[i] = 1 - |2 i / (n - 1) - 1|;
  n = 1 gives [1]. These are the SYMMETRIC forms (denominator n - 1:
  numpy.hamming / blackman / bartlett), as the summaries say ("symmetric ...
  window of n points"), not the periodic DFT-even forms (denominator n).
  prop_windows_symmetric_form checks the shape against both.

Tolerances (absolute, as verify_themes.py compares), fixed from the number of
floating-point operations in the definition before the engine was measured:
- 0 where the exact result is a double (the IEEE operations of the definition
  are then exact): exact quotients and products, pOH of 10^k (k = 0 .. 22, the
  exactly representable powers of ten), n = 1 windows, Bartlett windows whose
  every element is a double (n - 1 a power of two).
- one division (molality, grating_spacing, illuminance, luminous_intensity):
  1 ulp of the result (IEEE division is correctly rounded: 0.5 ulp).
- two multiplications (convection, thermal_stress): 2 ulps of the result
  (0.5 ulp each, the first carried through the second).
- -log10 (one library call, <= 1 ulp for a good libm; the negation is exact):
  2 ulps of the result.
- Hamming / Blackman: per element 4 ulps of S = sum of the |terms| of the
  definition plus the propagated rounding of the angle theta = 2 pi i / (n - 1)
  (|a_k k theta sin(k theta)|): pi, one product and one quotient in theta, one
  cos per term, one product per term, one sum per term come to < 3 u S, u = 2^-53.
  The CASES hold a list to its largest element tolerance; prop_windows_elements
  holds every element to its own.
- Bartlett (inexact n): 2 ulps of 1 (4.4e-16): t = 2 i / (n - 1) <= 2 (0.5 ulp
  of 2), t - 1 and 1 - |.| (0.5 ulp of 1 each).
A value outside these is a KNOWN_DEFECT; nothing was widened to fit.

Errors asserted (documented in docs/THEME_SIGNALS.md, verify/themes/*.py
headers, or applied without exception): wrong argument count ARG; a non-number
argument (string, bool, null, list, object; for a window length also 2.5) TYPE;
DOMAIN for a non-positive divisor (solvent mass, lines per metre, area, solid
angle; -0.0 included), a non-positive concentration, a negative amount of
substance, a negative heat-transfer coefficient or area, window length 0; LIMIT
for a window longer than 100,000; NONFINITE when the exact result is beyond the
double range.

Measured (v2.15 binary, largest error / tolerance over the CASES): molality,
grating_spacing, illuminance, luminous_intensity, pOH 0 (every value is the
correctly rounded double); convection and thermal_stress 0 outside the defect
class below (1.0 for the one subnormal case 5e-324 * 0.5 * 3); Hamming and
Blackman 0.375 (element by element, lengths up to 50,000), Bartlett 0.25.

Observations (inside the tolerance, not defects):
- Hamming and Blackman are not exactly symmetric: 297 of the lengths 1 .. 300
  have mirrored elements that differ, by up to 5.6e-16 (Hamming) and 7.8e-16
  (Blackman); numpy's are exactly symmetric. Bartlett is exactly symmetric and
  bit-identical to numpy.bartlett for every length 1 .. 300.
- Blackman end points are -1.3877787807814457e-17, not 0 (0.42 - 0.5 + 0.08 in
  doubles), and the centre of an odd Blackman window is 0.9999999999999999, not
  1; numpy.blackman returns the same two numbers. A window that is non-negative
  by definition has two (tiny) negative elements for every n >= 2.
- The absolute error is <= 5.6e-16 everywhere, but the RELATIVE accuracy of the
  elements next to the end points is lost to the cancellation the definitions
  contain: Blackman(50000)[1] = 1.42e-9 is 2.4e-8 off, Bartlett(50000)[1] 4.5e-13
  (numpy has exactly the same errors).
- Sign of zero: pOH(1) = -0.0; a -0.0 numerator or factor gives -0.0
  (verify_themes.py compares 0.0 and -0.0 as equal).
- Error precedence where two rules apply: ARG, then TYPE, then DOMAIN.

Not asserted (the contract does not say; observed behaviour):
- negative lumens are ACCEPTED by illuminance and luminous_intensity (-1000 lm
  on 10 m^2 = -100 lx) while molality refuses negative moles; a negative Young's
  modulus is accepted by thermal_stress while convection refuses a negative h
  and a negative area; a solid angle above 4 pi sr is accepted.
- window length: -1 answers TYPE (signal.window_kaiser answers DOMAIN for a
  negative length since v2.12); 5.0 (an integral float) answers TYPE; 2^32 and
  2^64 - 1 answer LIMIT, 2^64 answers TYPE.
- the documented length LIMIT is 100,000, but the response cap (1 MB) refuses
  far shorter windows with OUT_LIMIT: the longest answered are 52,019 (Hamming),
  50,928 (Blackman), 51,896 (Bartlett); 100,000 itself can never be returned.
- a JSON number beyond the double range (1e400) is refused by the transport
  (JSON-RPC -32700 "numbers must fit in f64"), not by an engine error code; a
  JSON integer above 2^53 is rounded to the nearest double.

Defects until v2.15 (FIXED at the end, 31 entries, one cause; fixed in v2.16 and
asserted like every other case): thermo.convection and thermo.thermal_stress evaluate (a * b) * c, and
the partial product a * b leaves the double range for extreme arguments whose
exact product is an ordinary double: NONFINITE instead of the value (also for
delta_t = 0, where the result is exactly 0), or a silent 0.0 / a value that has
lost up to 1e-5 of relative accuracy when a * b underflows. The same arguments
in another order answer correctly. Ordinary engineering magnitudes were not
affected (it needs |a * b| > 1.8e308 or < 2.2e-308).
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

import numpy as np
from mpmath import mp

mp.dps = 50

CASES = []
ERRORS = []

MAX = 1.7976931348623157e308
MIN_SUB = 5e-324
OVERFLOW = Fr(2) ** 1024 - Fr(2) ** 970      # |x| >= this rounds to infinity (nearest-even)

CH_M, CH_P = "chem.molality", "chem.poh_from_oh"
OP_G, OP_E, OP_I = "optics.grating_spacing", "optics.illuminance", "optics.luminous_intensity"
TH_C, TH_S = "thermo.convection", "thermo.thermal_stress"
W_HAM, W_BLK, W_BAR = "signal.window_hamming", "signal.window_blackman", "signal.window_bartlett"


def M(x):
    """Exact value of a double / int as an mpmath number."""
    q = Fr(x)
    return mp.mpf(q.numerator) / q.denominator


def fl_q(q):
    """The exact rational rounded once to the nearest double; None when it overflows."""
    if abs(q) >= OVERFLOW:
        return None
    v = q.numerator / q.denominator          # correctly rounded, subnormals included
    with mp.workdps(60):                     # independent cross-check of the rounding
        m = float(mp.mpf(q.numerator) / q.denominator)
    assert abs(m - v) <= math.ulp(v), (q, v, m)
    return v


def rational_case(op, args, q, k):
    """A case whose exact value is the rational q: value (tolerance 0 when q is a double,
    else k ulps of the result) or NONFINITE when q is beyond the double range."""
    v = fl_q(q)
    if v is None:
        ERRORS.append((op, list(args), "NONFINITE"))
        return
    tol = 0.0 if Fr(v) == q else k * math.ulp(v)
    CASES.append((op, list(args), v, tol))


def quotient(op, a, b):
    rational_case(op, [a, b], Fr(a) / Fr(b), 1)


def product3(op, a, b, c):
    rational_case(op, [a, b, c], Fr(a) * Fr(b) * Fr(c), 2)


def guards(op, base):
    """ARG for wrong counts, TYPE for each slot given a non-number."""
    ERRORS.append((op, [], "ARG"))
    if len(base) > 1:
        ERRORS.append((op, base[:-1], "ARG"))
    ERRORS.append((op, base + [1.0], "ARG"))
    for i in range(len(base)):
        for bad in ("2", True, None, [2.0], {"x": 1.0}):
            ERRORS.append((op, base[:i] + [bad] + base[i + 1:], "TYPE"))


def loguniform(rng, lo, hi):
    return 10.0 ** rng.uniform(math.log10(lo), math.log10(hi))


# ------------------------------------------------------------ chem.molality ---
# m = n / m_solvent. Realistic: 0.5 mol NaCl per kg, 1 mol in 250 g, glucose 18.016 g
# (0.1 mol) in 100 g, sea water ~0.6 mol/kg, 18 mol H2SO4 in 100 g, water in itself 55.5.
for n_mol, kg in ((0.5, 1.0), (1.0, 0.5), (1.0, 0.25), (0.1, 0.2), (0.25, 0.75), (3.0, 1.2),
                  (6.02, 0.997), (0.1000022, 0.1), (0.6, 1.0), (18.0, 0.1), (1e-9, 1.0),
                  (55.508, 1.0), (2.0, 4.0), (0.0342, 0.0585), (1.5, 2.5), (7.0, 3.0),
                  (1, 4), (3, 2), (0, 4.0), (0.0, 1e-300), (0.0, 1e300),
                  # magnitudes
                  (1e300, 1e-5), (1e-300, 1e5), (1e308, 10.0), (1e-308, 1e10), (1e308, 1e308),
                  (1e-308, 1e-308), (1e200, 1e-100), (1e-200, 1e100), (MAX, 1.0), (MAX, MAX),
                  (MIN_SUB, 1.0), (MIN_SUB, 2.0), (MIN_SUB, 1.9), (MIN_SUB, MIN_SUB), (1e-320, 4.0),
                  (1e-308, 1e308), (1.0, MAX), (3.0, 1e308), (2.0, 1e308),
                  # overflow of the exact quotient -> NONFINITE
                  (1e308, 0.1), (2.0, 1e-308), (1e200, 1e-200), (1.0, MIN_SUB), (MAX, 0.9999999999999999)):
    quotient(CH_M, n_mol, kg)
_r = random.Random(21501)
for _ in range(40):
    quotient(CH_M, loguniform(_r, 1e-6, 60.0), loguniform(_r, 1e-3, 50.0))
guards(CH_M, [2.0, 4.0])
ERRORS.extend([(CH_M, [2.0, 0.0], "DOMAIN"), (CH_M, [2.0, 0], "DOMAIN"), (CH_M, [2.0, -0.0], "DOMAIN"),
               (CH_M, [2.0, -1.0], "DOMAIN"), (CH_M, [2.0, -1e-300], "DOMAIN"), (CH_M, [0.0, 0.0], "DOMAIN"),
               (CH_M, [2.0, -MIN_SUB], "DOMAIN"), (CH_M, [2.0, -MAX], "DOMAIN"),
               (CH_M, [-1.0, 4.0], "DOMAIN"), (CH_M, [-1e-300, 4.0], "DOMAIN"), (CH_M, [-MIN_SUB, 4.0], "DOMAIN"),
               (CH_M, [-2.0, -4.0], "DOMAIN")])


# --------------------------------------------------------- chem.poh_from_oh ---
def poh(x):
    xm = M(x)
    v = float(-mp.log10(xm))
    q = Fr(x)
    exact = q.denominator == 1 and q.numerator in POW10
    if exact:
        v = -float(POW10[q.numerator])
    CASES.append((CH_P, [x], v, 0.0 if exact else 2 * math.ulp(v)))


POW10 = {10 ** k: k for k in range(23)}      # 10^0 .. 10^22 are doubles; pOH is exactly -k
for k in range(23):
    assert Fr(float(10 ** k)) == 10 ** k
    poh(float(10 ** k))
poh(1)
poh(10)
# pure water 1e-7, 0.01 M NaOH, ammonia 1.8e-3 / 4.2e-3, pH 3.5 solution 3.2e-11, 12 M NaOH, ...
for x in (1e-7, 1e-14, 0.01, 0.1, 0.5, 2.0, 2.5e-3, 1.8e-3, 4.2e-3, 1.8e-5, 3.2e-11, 6.3e-8, 12.0, 19.4,
          1e-3, 1e-4, 1e-5, 1e-6, 1e-8, 1e-9, 1e-10, 1e-11, 1e-12, 1e-13,
          # near 1: the result is tiny and must keep its RELATIVE accuracy
          1.0000000000000002, 0.9999999999999999, 1.000001, 0.999999, 1.0000000001, 0.9999999999,
          1.0 + 2 ** -30, 1.0 - 2 ** -30, 1.5, 0.75, 3.1622776601683795, 0.31622776601683794,
          # magnitudes
          1e-300, 1e300, 1e-308, 1e308, MAX, 2.2250738585072014e-308, 1e-320, MIN_SUB, 1e-323,
          1e100, 1e-100, 1e23, 1.0000000000000001e23, 1e-23, 123456789.0, 4.9e-324 * 3):
    poh(x)
_r = random.Random(21502)
for _ in range(40):
    poh(10.0 ** _r.uniform(-14.0, 1.2))
guards(CH_P, [1e-7])
ERRORS.extend([(CH_P, [0.0], "DOMAIN"), (CH_P, [0], "DOMAIN"), (CH_P, [-0.0], "DOMAIN"),
               (CH_P, [-1.0], "DOMAIN"), (CH_P, [-1e-7], "DOMAIN"), (CH_P, [-1e-300], "DOMAIN"),
               (CH_P, [-MIN_SUB], "DOMAIN"), (CH_P, [-MAX], "DOMAIN")])


# ---------------------------------------------------- optics.grating_spacing ---
# d = 1 / N. 600, 300, 1200, 2400, 100, 1000, 500 lines/mm; 15000 lines/inch; a CD (1.6 um
# pitch: 625000 /m); a DVD (0.74 um: 1351351.35 /m); coarse rulings.
for n_lines in (6e5, 3e5, 1.2e6, 2.4e6, 1e5, 1e6, 5e5, 15000 / 0.0254, 625000.0, 1351351.3513513512,
                78740.15748031496, 1.8e6, 3.6e6, 1.0, 2.0, 4.0, 3.0, 0.5, 1024.0, 10, 600000,
                # magnitudes
                1e-300, 1e300, 1e308, 1e-308, MAX, 5.6e-309, 1e200, 1e-200, 2.2250738585072014e-308,
                8.98846567431158e307, 4.450147717014403e-308, 1e-307,
                # overflow of the exact reciprocal -> NONFINITE
                1e-320, MIN_SUB, 5.56e-309, 5.562684646268003e-309, 1e-309):
    rational_case(OP_G, [n_lines], 1 / Fr(n_lines), 1)
_r = random.Random(21503)
for _ in range(40):
    x = loguniform(_r, 1e4, 5e6)
    rational_case(OP_G, [x], 1 / Fr(x), 1)
guards(OP_G, [6e5])
ERRORS.extend([(OP_G, [0.0], "DOMAIN"), (OP_G, [0], "DOMAIN"), (OP_G, [-0.0], "DOMAIN"),
               (OP_G, [-1.0], "DOMAIN"), (OP_G, [-6e5], "DOMAIN"), (OP_G, [-1e-300], "DOMAIN"),
               (OP_G, [-MIN_SUB], "DOMAIN"), (OP_G, [-MAX], "DOMAIN")])


# -------------------------------------------------------- optics.illuminance ---
# E = Phi / A. 1000 lm on 10 m^2 (100 lx), an 800 lm bulb on 4 m^2, 12000 lm on 24 m^2 (500 lx
# office), 1 lm on 1 cm^2, moonlight 0.25 lx, sunlight 1e5 lx, a 3000 lm projector on 2.5 m^2.
for lm, area in ((1000.0, 10.0), (800.0, 4.0), (1600.0, 12.0), (450.0, 2.5), (3000.0, 20.0),
                 (12000.0, 24.0), (1e5, 1.0), (1.0, 1e-4), (0.25, 1.0), (3000.0, 2.5), (683.0, 0.3),
                 (1521.0, 7.3), (2.0, 4.0), (1, 3), (100, 7), (0.0, 4.0), (0, 1e-300),
                 (1e300, 1e-5), (1e-300, 1e5), (1e308, 10.0), (1e-308, 1e10), (1e308, 1e308),
                 (1e-308, 1e-308), (MAX, 1.0), (MAX, MAX), (MIN_SUB, 1.0), (MIN_SUB, 2.0),
                 (MIN_SUB, 1.9), (1e-320, 4.0), (1e-308, 1e308), (2.0, 1e308), (1e200, 1e-100),
                 (1e308, 0.1), (2.0, 1e-308), (1e200, 1e-200), (1.0, MIN_SUB)):
    quotient(OP_E, lm, area)
_r = random.Random(21504)
for _ in range(40):
    quotient(OP_E, loguniform(_r, 1.0, 1e5), loguniform(_r, 1e-4, 1e3))
guards(OP_E, [1000.0, 10.0])
ERRORS.extend([(OP_E, [2.0, 0.0], "DOMAIN"), (OP_E, [2.0, 0], "DOMAIN"), (OP_E, [2.0, -0.0], "DOMAIN"),
               (OP_E, [2.0, -1.0], "DOMAIN"), (OP_E, [2.0, -1e-300], "DOMAIN"), (OP_E, [0.0, 0.0], "DOMAIN"),
               (OP_E, [2.0, -MIN_SUB], "DOMAIN"), (OP_E, [2.0, -MAX], "DOMAIN")])


# ------------------------------------------------- optics.luminous_intensity ---
# I = Phi / Omega. Isotropic sources (4 pi sr), a hemisphere (2 pi), spots of 0.1 and 0.01 sr,
# a 1 sr cone, a laser-like 1e-6 sr beam.
FOUR_PI = 4 * math.pi
for lm, sr in ((1256.6370614359173, FOUR_PI), (800.0, FOUR_PI), (FOUR_PI, FOUR_PI), (1000.0, 2 * math.pi),
               (500.0, 0.1), (350.0, 0.01), (1.0, 1.0), (683.0, 1.0), (0.005, 1e-6), (1700.0, 6.0),
               (100.0, math.pi), (12.0, 0.75), (2.0, 4.0), (1, 3), (7, 2), (0.0, 4.0), (0, FOUR_PI),
               (1e300, 1e-5), (1e-300, 12.0), (1e308, 10.0), (1e-308, 12.5), (MAX, 1.0), (MAX, FOUR_PI),
               (MIN_SUB, 1.0), (MIN_SUB, 2.0), (MIN_SUB, 1.9), (1e-320, 4.0), (1e200, 1e-100),
               (1e308, 0.1), (2.0, 1e-308), (1e200, 1e-200), (1.0, MIN_SUB)):
    quotient(OP_I, lm, sr)
_r = random.Random(21505)
for _ in range(40):
    quotient(OP_I, loguniform(_r, 1.0, 1e5), loguniform(_r, 1e-6, FOUR_PI))
guards(OP_I, [800.0, FOUR_PI])
ERRORS.extend([(OP_I, [2.0, 0.0], "DOMAIN"), (OP_I, [2.0, 0], "DOMAIN"), (OP_I, [2.0, -0.0], "DOMAIN"),
               (OP_I, [2.0, -1.0], "DOMAIN"), (OP_I, [2.0, -1e-300], "DOMAIN"), (OP_I, [0.0, 0.0], "DOMAIN"),
               (OP_I, [2.0, -MIN_SUB], "DOMAIN"), (OP_I, [2.0, -MAX], "DOMAIN")])


# ---------------------------------------- thermo.convection / thermal_stress ---
# Arguments whose exact product is an ordinary double (or 0) although a partial product of two
# of them leaves the double range, in every position; and partial products that are subnormal.
RANGE_TRIPLES = [
    (1e200, 1e200, 1e-200), (1e200, 1e-200, 1e200), (1e-200, 1e200, 1e200),
    (1e-200, 1e-200, 1e300), (1e-200, 1e300, 1e-200), (1e300, 1e-200, 1e-200),
    (1e160, 1e160, 1e-160), (1e-170, 1e-170, 1e170), (1e170, 1e-170, 1e-170),
    (1e308, 10.0, 0.1), (1e308, 0.1, 10.0), (10.0, 1e308, 0.1), (0.1, 1e308, 10.0), (0.1, 10.0, 1e308),
    (1e200, 1e200, 0.0), (0.0, 1e200, 1e200), (1e200, 0.0, 1e200),
    (3e-200, 7e-150, 1e250), (1e-160, 1e-160, 1e100), (1e-300, 1e-10, 1e200), (1e-10, 1e-300, 1e200),
    (1e200, 1e-300, 1e-10), (MIN_SUB, 0.5, 1000.0), (MIN_SUB, 1000.0, 0.5), (MIN_SUB, 0.5, 3.0),
    (MIN_SUB, 1e200, 1e200), (MAX, 0.5, 2.0), (MAX, 2.0, 0.5), (2.0, MAX, 0.5),
    (1e-308, 1e308, 1e308), (1e308, 1e-308, 1e-308), (1e-308, 1e-308, 1e-308), (1e-200, 1e-200, 1e-200),
    (1e-162, 1e-162, 1.0), (MAX, 1.0, 1.0), (1.0, MAX, 1.0), (1.0, 1.0, MAX),
    # exact product beyond the double range -> NONFINITE
    (1e308, 4.0, 8.0), (2.0, 1e308, 8.0), (2.0, 4.0, 1e308), (1e200, 1e200, 1e10), (1e308, 1e308, 1e308),
    (MAX, 1.0000000000000002, 1.0), (1e103, 1e103, 1e103),
]

# q = h A dT. Free air h = 5..25, forced air 25..250, water 500..10000, boiling 1e4..1e5 W/(m^2 K).
for h, area, dt in ((25.0, 2.0, 30.0), (10.0, 1.5, 20.0), (5000.0, 0.05, 40.0), (7.9, 1.8, 13.0),
                    (100.0, 0.01, 75.0), (1e4, 0.002, 10.0), (250.5, 0.37, 88.25), (12.0, 0.6, 4.5),
                    (850.0, 0.125, 62.5), (3.3, 14.2, 21.7), (57000.0, 3.1e-4, 6.2), (2.0, 4.0, 8.0),
                    (25.0, 2.0, -30.0), (10.0, 1.5, -0.1), (7.9, 1.8, -13.0),          # cooler surface
                    (25.0, 2.0, 0.0), (0.0, 2.0, 30.0), (25.0, 0.0, 30.0), (0, 0, 0), (25, 2, 30),
                    (1e-320, 4.0, 8.0), (2.0, 4.0, 1e-308), (2.0, 4.0, -1e-300), (1e100, 1e100, 1e100),
                    (1e-100, 1e-100, 1e-100), (2.0, 4.0, -1e308), (2.0, 4.0, -MAX), (0.5, 2.0, -MAX)):
    product3(TH_C, h, area, dt)
for t in RANGE_TRIPLES:
    product3(TH_C, *t)
_r = random.Random(21506)
for _ in range(40):
    product3(TH_C, loguniform(_r, 2.0, 1e5), loguniform(_r, 1e-4, 50.0), _r.uniform(-150.0, 400.0))
guards(TH_C, [25.0, 2.0, 30.0])
ERRORS.extend([(TH_C, [-1.0, 2.0, 30.0], "DOMAIN"), (TH_C, [-1e-300, 2.0, 30.0], "DOMAIN"),
               (TH_C, [-MIN_SUB, 2.0, 30.0], "DOMAIN"), (TH_C, [-25.0, 2.0, -30.0], "DOMAIN"),
               (TH_C, [25.0, -2.0, 30.0], "DOMAIN"), (TH_C, [25.0, -1e-300, 30.0], "DOMAIN"),
               (TH_C, [25.0, -MIN_SUB, 30.0], "DOMAIN"), (TH_C, [-25.0, -2.0, 30.0], "DOMAIN"),
               (TH_C, [25.0, -2.0, 0.0], "DOMAIN"), (TH_C, [-25.0, 0.0, 30.0], "DOMAIN")])

# sigma = E alpha dT. Steel 200 GPa / 12e-6, aluminium 70 GPa / 23e-6, copper 117 GPa / 17e-6,
# concrete 30 GPa / 10e-6, glass 70 GPa / 9e-6, titanium 110 GPa / 8.6e-6, Invar 141 GPa / 1.2e-6,
# rail steel 210 GPa / 11.5e-6, PVC 3 GPa / 52e-6, ZrW2O8 88 GPa / -8.7e-6 (negative expansion).
for E, al, dt in ((200e9, 1.2e-5, 50.0), (70e9, 2.3e-5, -30.0), (117e9, 1.7e-5, 100.0), (30e9, 1e-5, 40.0),
                  (70e9, 9e-6, 80.0), (110e9, 8.6e-6, 200.0), (141e9, 1.2e-6, 100.0), (210e9, 1.15e-5, 35.0),
                  (3e9, 5.2e-5, 25.0), (88e9, -8.7e-6, 100.0), (88e9, -8.7e-6, -40.0), (200e9, 1.2e-5, -273.15),
                  (2.0, 4.0, 8.0), (200000000000, 0.000012, 50), (1, 1, 1),
                  (200e9, 1.2e-5, 0.0), (200e9, 0.0, 50.0), (0.0, 1.2e-5, 50.0), (0, 0, 0),
                  (200e9, 1.2e-5, 1e-300), (200e9, 1.2e-5, -1e300), (1e-320, 4.0, 8.0), (2.0, 4.0, 1e-308),
                  (1e100, 1e100, 1e100), (1e-100, 1e-100, 1e-100), (2.0, 4.0, -1e308), (2.0, -4.0, MAX),
                  (2.0, -4.0, -1e308), (0.5, -2.0, MAX)):
    product3(TH_S, E, al, dt)
for t in RANGE_TRIPLES:
    product3(TH_S, *t)
for a, b, c in ((1e200, -1e200, 1e-200), (1e-200, -1e-200, -1e300), (1e200, -1e200, 0.0)):
    product3(TH_S, a, b, c)
_r = random.Random(21507)
for _ in range(40):
    product3(TH_S, loguniform(_r, 1e9, 4.5e11), loguniform(_r, 5e-7, 2e-4), _r.uniform(-250.0, 600.0))
guards(TH_S, [200e9, 1.2e-5, 50.0])


# ------------------------------------------------------------------ windows ---
K_WIN = 4
HAMMING = (Fr(54, 100), Fr(46, 100))
BLACKMAN = (Fr(42, 100), Fr(50, 100), Fr(8, 100))


def cos_window(N, coef, periodic=False):
    """(values, per-element tolerances) of sum_k (-1)^k a_k cos(k theta_i), theta_i = 2 pi i / D,
    D = N - 1 (symmetric) or N (periodic)."""
    if N == 1:
        return [1.0], [0.0]
    D = N if periodic else N - 1
    a = [mp.mpf(c.numerator) / c.denominator for c in coef]
    vals, tols = [], []
    for i in range(N):
        x = mp.mpf(2 * i) / D                 # theta / pi, reduced exactly by cospi / sinpi
        theta = mp.pi * x
        w = a[0]
        S = a[0]
        for k in range(1, len(a)):
            c = mp.cospi(k * x)
            w += (-1) ** k * a[k] * c
            S += a[k] * abs(c) + a[k] * abs(k * theta * mp.sinpi(k * x))
        if abs(w) < mp.mpf(10) ** -20:        # 0.42 - 0.5 + 0.08 is exactly 0 (the end points); the
            w = mp.mpf(0)                     # smallest other element is 0.09 theta^2 > 1e-10 for n <= 1e5
        vals.append(float(w))
        tols.append(K_WIN * math.ulp(float(S)))
    return vals, tols


def bartlett(N, periodic=False):
    """(values, per-element tolerances) of 1 - |2 i / D - 1| in exact fractions."""
    if N == 1:
        return [1.0], [0.0]
    D = N if periodic else N - 1
    qs = [1 - abs(Fr(2 * i, D) - 1) for i in range(N)]
    vals = [q.numerator / q.denominator for q in qs]
    exact = all(Fr(v) == q for v, q in zip(vals, qs))
    return vals, [0.0 if exact else 2 * math.ulp(1.0)] * N


WINDOWS = {
    W_HAM: (lambda N, periodic=False: cos_window(N, HAMMING, periodic), np.hamming),
    W_BLK: (lambda N, periodic=False: cos_window(N, BLACKMAN, periodic), np.blackman),
    W_BAR: (bartlett, np.bartlett),
}
WINDOW_LENGTHS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 16, 17, 31, 32, 33, 50, 51, 64, 65, 100,
                  101, 127, 128, 129, 255, 256, 257, 1000, 1001, 1024, 1025, 4096, 10001, 50000)
WINDOW_REF = {}                              # (op, N) -> (values, tolerances)

for _op, (_ref, _np) in WINDOWS.items():
    for _N in WINDOW_LENGTHS:
        with mp.workdps(30):
            _v, _t = _ref(_N)
        assert _v == _v[::-1]                                   # the definition is symmetric
        assert float(np.max(np.abs(_np(_N) - np.array(_v)) - np.array(_t))) <= 0.0, (_op, _N)   # numpy cross-check
        WINDOW_REF[(_op, _N)] = (_v, _t)
        CASES.append((_op, [_N], _v, max(_t)))
    ERRORS.extend([(_op, [], "ARG"), (_op, [5, 1], "ARG"), (_op, [5, 5.0], "ARG"),
                   (_op, ["5"], "TYPE"), (_op, [True], "TYPE"), (_op, [None], "TYPE"), (_op, [[5]], "TYPE"),
                   (_op, [{"n": 5}], "TYPE"), (_op, [2.5], "TYPE"),
                   (_op, [0], "DOMAIN"),
                   (_op, [100001], "LIMIT"), (_op, [1000000], "LIMIT")])

# shapes that tell the two forms apart, from the definitions (exact where they are doubles)
assert bartlett(4)[0] == [0.0, 2 / 3, 2 / 3, 0.0] and bartlett(4, True)[0] == [0.0, 0.5, 1.0, 0.5]
assert bartlett(5)[0] == [0.0, 0.5, 1.0, 0.5, 0.0]
assert cos_window(3, HAMMING)[0][1] == 1.0 and abs(cos_window(2, HAMMING)[0][0] - 0.08) < 1e-16
assert cos_window(2, BLACKMAN)[0] == [0.0, 0.0] and cos_window(3, BLACKMAN)[0] == [0.0, 1.0, 0.0]


# ------------------------------------------------------------- properties ---
def _ok(run, op, args):
    kind, got = run(op, args)
    return got if kind == "ok" else None


def prop_windows_elements(run):
    """Every element of every window of length 1 .. 130 (and of the long CASES) to its own
    tolerance; right length; all values in [0, 1] to that tolerance."""
    fails = []
    for op, (ref, _) in WINDOWS.items():
        todo = [(N, None) for N in range(1, 131)] + [(N, WINDOW_REF[(op, N)]) for N in WINDOW_LENGTHS if N > 130]
        for N, known in todo:
            if known is None:
                with mp.workdps(30):
                    known = ref(N)
            want, tols = known
            got = _ok(run, op, [N])
            if got is None or len(got) != N:
                fails.append(f"{op}({N}): {got if got is None else len(got)}")
                continue
            bad = [i for i in range(N) if abs(got[i] - want[i]) > tols[i]]
            if bad:
                i = bad[0]
                fails.append(f"{op}({N}): {len(bad)} elements beyond their own tolerance, first [{i}] "
                             f"{got[i]!r} vs {want[i]!r} (abs {abs(got[i] - want[i]):.2e}, tol {tols[i]:.2e})")
            if any(not (-tols[i] <= got[i] <= 1 + tols[i]) for i in range(N)):
                fails.append(f"{op}({N}): value outside [0, 1]")
    return fails


def prop_windows_symmetric_form(run):
    """The window is the symmetric form (denominator n - 1), not the periodic one (denominator n):
    mirrored elements agree to the element tolerance, both end points carry the end value
    (0.08 / 0 / 0), the peak of an odd window is the centre, and the distance to the periodic
    definition is large (> 1e-3) while the distance to the symmetric one is within tolerance."""
    fails = []
    for op, (ref, _) in WINDOWS.items():
        for N in (3, 4, 5, 6, 8, 9, 16, 33, 64, 101, 500):
            with mp.workdps(30):
                sym, tols = ref(N)
                per, _ = ref(N, True)
            got = _ok(run, op, [N])
            if got is None or len(got) != N:
                fails.append(f"{op}({N}): {got}")
                continue
            if any(abs(got[i] - got[N - 1 - i]) > tols[i] for i in range(N)):
                fails.append(f"{op}({N}): mirrored elements differ beyond the element tolerance")
            if abs(got[0] - sym[0]) > tols[0] or abs(got[-1] - sym[0]) > tols[0]:
                fails.append(f"{op}({N}): end points {got[0]!r}, {got[-1]!r}, want {sym[0]!r}")
            if N % 2 == 1 and abs(got[N // 2] - 1.0) > tols[N // 2]:
                fails.append(f"{op}({N}): centre {got[N // 2]!r}")
            d_sym = max(abs(g - w) for g, w in zip(got, sym))
            d_per = max(abs(g - w) for g, w in zip(got, per))
            if d_sym > max(tols) or d_per < 1e-3:
                fails.append(f"{op}({N}): distance to symmetric {d_sym:.2e}, to periodic {d_per:.2e}")
    return fails


def prop_windows_monotone(run):
    """Each window rises to its centre and falls after it (to the element tolerance)."""
    fails = []
    for op, (ref, _) in WINDOWS.items():
        for N in (2, 3, 7, 10, 41, 96, 301):
            with mp.workdps(30):
                _, tols = ref(N)
            got = _ok(run, op, [N])
            if got is None:
                fails.append(f"{op}({N}): failed")
                continue
            half = (N + 1) // 2
            if any(got[i + 1] < got[i] - 2 * tols[i] for i in range(half - 1)):
                fails.append(f"{op}({N}): not rising to the centre")
            if any(got[i + 1] > got[i] + 2 * tols[i] for i in range(N // 2, N - 1)):
                fails.append(f"{op}({N}): not falling after the centre")
    return fails


def prop_ratio_power_of_two_scaling(run):
    """Scaling an argument of a quotient by 2^k scales the result by exactly 2^k or 2^-k
    (no rounding is involved while everything stays in the normal range)."""
    fails = []
    rng = random.Random(21510)
    for op in (CH_M, OP_E, OP_I):
        for _ in range(25):
            a, b = loguniform(rng, 1e-3, 1e3), loguniform(rng, 1e-3, 1e3)
            k, j = rng.randrange(-60, 61), rng.randrange(-60, 61)
            base = _ok(run, op, [a, b])
            scaled = _ok(run, op, [math.ldexp(a, k), math.ldexp(b, j)])
            if base is None or scaled is None or scaled != math.ldexp(base, k - j):
                fails.append(f"{op}: ({a}, {b}) -> {base}; x2^{k}, x2^{j} -> {scaled}")
    for _ in range(25):
        x = loguniform(rng, 1e3, 1e7)
        k = rng.randrange(-60, 61)
        base, scaled = _ok(run, OP_G, [x]), _ok(run, OP_G, [math.ldexp(x, k)])
        if base is None or scaled is None or scaled != math.ldexp(base, -k):
            fails.append(f"{OP_G}: {x} -> {base}; x2^{k} -> {scaled}")
    return fails


def prop_grating_involution(run):
    """1 / (1 / N) returns N to 1 ulp (two correctly rounded reciprocals)."""
    fails = []
    rng = random.Random(21511)
    for _ in range(40):
        x = loguniform(rng, 1e-3, 1e9)
        d = _ok(run, OP_G, [x])
        back = _ok(run, OP_G, [d]) if d is not None else None
        if back is None or abs(back - x) > math.ulp(x):
            fails.append(f"{x}: spacing {d}, back {back}")
    return fails


def prop_poh_laws(run):
    """pOH is strictly decreasing in [OH-]; pOH(x y) = pOH(x) + pOH(y) and pOH(10^k x) = pOH(x) - k
    to 2 ulps of each value involved (the sum is exact in real arithmetic)."""
    fails = []
    rng = random.Random(21512)
    xs = sorted(10.0 ** rng.uniform(-14.0, 1.0) for _ in range(60))
    ps = [_ok(run, CH_P, [x]) for x in xs]
    if any(p is None for p in ps):
        return ["pOH failed on a positive concentration"]
    if any(p1 <= p2 and x1 < x2 for x1, x2, p1, p2 in zip(xs, xs[1:], ps, ps[1:])):
        fails.append("not strictly decreasing")
    for _ in range(30):
        x, y = 10.0 ** rng.uniform(-7.0, 0.5), 10.0 ** rng.uniform(-7.0, 0.5)
        xy = float(Fr(x) * Fr(y))
        px, py, pxy = (_ok(run, CH_P, [v]) for v in (x, y, xy))
        # xy is rounded once: its pOH moves by at most 0.5 ulp(xy) / (xy ln 10) < 5e-17
        slack = 2 * (math.ulp(px) + math.ulp(py) + math.ulp(pxy)) + 5e-17
        if abs(pxy - (px + py)) > slack:
            fails.append(f"pOH({x} * {y}) = {pxy} vs {px} + {py}")
    for k in range(1, 15):
        x = 0.5 ** 7                                     # 10^k * 2^-7 is an exact double for k <= 22
        p, pk = _ok(run, CH_P, [x]), _ok(run, CH_P, [x * 10.0 ** k])
        if abs((p - pk) - k) > 2 * (math.ulp(p) + math.ulp(pk)):
            fails.append(f"pOH(2^-7) - pOH(10^{k} 2^-7) = {p - pk}")
    return fails


def prop_product_symmetries(run):
    """h A dT and E alpha dT: odd in dT (exactly), independent of the order of the factors to the
    2-ulp tolerance, and scaled exactly by powers of two."""
    fails = []
    rng = random.Random(21513)
    for _ in range(30):
        a, b, c = loguniform(rng, 1e-2, 1e4), loguniform(rng, 1e-3, 1e2), rng.uniform(1.0, 500.0)
        want = float(Fr(a) * Fr(b) * Fr(c))
        for op in (TH_C, TH_S):
            vals = [_ok(run, op, list(p)) for p in ((a, b, c), (b, a, c), (c, b, a), (a, c, b))]
            if any(v is None or abs(v - want) > 2 * math.ulp(want) for v in vals):
                fails.append(f"{op}: orders of ({a}, {b}, {c}) -> {vals}, exact {want}")
            neg = _ok(run, op, [a, b, -c])
            if neg is None or vals[0] is None or neg != -vals[0]:
                fails.append(f"{op}: ({a}, {b}, -{c}) -> {neg}, want {-vals[0] if vals[0] is not None else None}")
            k = rng.randrange(-40, 41)
            sc = _ok(run, op, [math.ldexp(a, k), b, math.ldexp(c, -2 * k)])
            if sc is None or vals[0] is None or sc != math.ldexp(vals[0], -k):
                fails.append(f"{op}: power-of-two scaling of ({a}, {b}, {c}) by {k}: {sc} vs {vals[0]}")
    return fails


PROPERTIES = [prop_windows_elements, prop_windows_symmetric_form, prop_windows_monotone,
              prop_ratio_power_of_two_scaling, prop_grating_involution, prop_poh_laws,
              prop_product_symmetries]


# --------------------------------------------------------- known defects ----
# (op, args, (kind, engine result), correct result, note). Not in CASES / ERRORS. The correct
# results are the expected values computed above; the engine results were observed on the
# v2.15 binary (target/release/yekaterina.exe); causes are inferred from behaviour only.
_NOTE_OVER = ("the product is evaluated left to right, (a * b) * c, and the partial product a * b leaves the "
              "double range although the exact product of the three arguments is an ordinary double: "
              "NONFINITE is reported for a finite, representable result (the contract maps only an "
              "overflowed RESULT to NONFINITE). The same arguments in another order answer correctly. "
              "Fix: multiply the factors in an order that keeps the partial product in range (largest by "
              "smallest magnitude first), or scale by powers of two (frexp) and rescale once.")
_NOTE_ZERO = ("a * b overflows to inf and inf * 0 is NaN: NONFINITE although the result is exactly 0 "
              "(delta_t = 0: no temperature difference, no heat flow / no stress). Same cause and fix.")
_NOTE_UNDER = ("the partial product a * b underflows to 0 (or to a subnormal that has lost its bits) before "
               "the large third factor is applied: a SILENT wrong value (0.0, or a relative error of 1e-5 .. "
               "3e-15) for a result that is an ordinary double. Same cause and fix as the overflow case.")

_ENGINE_WRONG = [   # (op, args, engine result)
    ('thermo.convection', [1e+200, 1e+200, 1e-200], ('err', 'NONFINITE')),
    ('thermo.convection', [1e-200, 1e-200, 1e+300], ('ok', 0.0)),
    ('thermo.convection', [1e+160, 1e+160, 1e-160], ('err', 'NONFINITE')),
    ('thermo.convection', [1e-170, 1e-170, 1e+170], ('ok', 0.0)),
    ('thermo.convection', [1e+308, 10.0, 0.1], ('err', 'NONFINITE')),
    ('thermo.convection', [10.0, 1e+308, 0.1], ('err', 'NONFINITE')),
    ('thermo.convection', [1e+200, 1e+200, 0.0], ('err', 'NONFINITE')),
    ('thermo.convection', [3e-200, 7e-150, 1e+250], ('ok', 0.0)),
    ('thermo.convection', [1e-160, 1e-160, 1e+100], ('ok', 9.999888671826831e-221)),
    ('thermo.convection', [1e-300, 1e-10, 1e+200], ('ok', 9.99999999999997e-111)),
    ('thermo.convection', [1e-10, 1e-300, 1e+200], ('ok', 9.99999999999997e-111)),
    ('thermo.convection', [5e-324, 0.5, 1000.0], ('ok', 0.0)),
    ('thermo.convection', [1.7976931348623157e+308, 2.0, 0.5], ('err', 'NONFINITE')),
    ('thermo.convection', [2.0, 1.7976931348623157e+308, 0.5], ('err', 'NONFINITE')),
    ('thermo.thermal_stress', [1e+200, 1e+200, 1e-200], ('err', 'NONFINITE')),
    ('thermo.thermal_stress', [1e-200, 1e-200, 1e+300], ('ok', 0.0)),
    ('thermo.thermal_stress', [1e+160, 1e+160, 1e-160], ('err', 'NONFINITE')),
    ('thermo.thermal_stress', [1e-170, 1e-170, 1e+170], ('ok', 0.0)),
    ('thermo.thermal_stress', [1e+308, 10.0, 0.1], ('err', 'NONFINITE')),
    ('thermo.thermal_stress', [10.0, 1e+308, 0.1], ('err', 'NONFINITE')),
    ('thermo.thermal_stress', [1e+200, 1e+200, 0.0], ('err', 'NONFINITE')),
    ('thermo.thermal_stress', [3e-200, 7e-150, 1e+250], ('ok', 0.0)),
    ('thermo.thermal_stress', [1e-160, 1e-160, 1e+100], ('ok', 9.999888671826831e-221)),
    ('thermo.thermal_stress', [1e-300, 1e-10, 1e+200], ('ok', 9.99999999999997e-111)),
    ('thermo.thermal_stress', [1e-10, 1e-300, 1e+200], ('ok', 9.99999999999997e-111)),
    ('thermo.thermal_stress', [5e-324, 0.5, 1000.0], ('ok', 0.0)),
    ('thermo.thermal_stress', [1.7976931348623157e+308, 2.0, 0.5], ('err', 'NONFINITE')),
    ('thermo.thermal_stress', [2.0, 1.7976931348623157e+308, 0.5], ('err', 'NONFINITE')),
    ('thermo.thermal_stress', [1e+200, -1e+200, 1e-200], ('err', 'NONFINITE')),
    ('thermo.thermal_stress', [1e-200, -1e-200, -1e+300], ('ok', 0.0)),
    ('thermo.thermal_stress', [1e+200, -1e+200, 0.0], ('err', 'NONFINITE')),
]

_notes = {}


def _note(op, args, eng):
    if eng[0] == "err":
        return _NOTE_ZERO if 0.0 in args else _NOTE_OVER
    return _NOTE_UNDER


_ALL_CASES, _ALL_ERRORS = CASES, ERRORS
_expected = {(op, repr(a)): want for op, a, want, _ in _ALL_CASES}
assert len(_expected) == len(_ALL_CASES)                       # one case per (op, args)
_err_code = {(op, repr(a)): code for op, a, code in _ALL_ERRORS}
assert len(_err_code) == len(_ALL_ERRORS) and not set(_expected) & set(_err_code)
_wrong = {(op, repr(a)) for op, a, _ in _ENGINE_WRONG}
assert _wrong <= set(_expected) | set(_err_code)
# Fixed in v2.16 (src/product_v2.rs): every case is asserted again, and the 31 are kept
# as a record of what the engine answered until v2.15.
CASES, ERRORS = _ALL_CASES, _ALL_ERRORS
KNOWN_DEFECTS = []
FIXED = [(op, a, eng,
                  _expected[(op, repr(a))] if (op, repr(a)) in _expected else ("err", _err_code[(op, repr(a))]),
                  _note(op, a, eng))
                 for op, a, eng in _ENGINE_WRONG]
