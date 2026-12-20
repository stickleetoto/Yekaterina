"""Theme v2.7 electrical: the eleven elec.* operations v2.7 adds.

Independent of src/elec_v2.rs (not read): every expected value is computed here
from the definition with mpmath at 50 digits on the exact binary value of each
input (decimal constants of the standards taken as exact decimals), then
rounded once to a double. Never engine output.

Definitions (SI, radians, complex numbers [re, im]):
- series_rlc_impedance(R, L, C, f): w = 2 pi f, Z = R + j(wL - 1/(wC)),
  magnitude |Z|, phase atan2(imag, real).
- parallel_impedance([[re, im], ...]) = 1 / sum(1/Z_k).
- ac_power(V, I, phi): real V I cos phi, reactive V I sin phi, apparent V I,
  power_factor cos phi.
- three_phase_power(V, I, pf): S = sqrt3 V I, real S pf, reactive S sqrt(1 - pf^2).
- rc_transient(V, R, C, t, mode): x = t/(RC); charge V(1 - e^-x) (evaluated as
  -V expm1(-x)), discharge V e^-x. rl_transient(I, R, L, t, mode): x = t R/L;
  rise / decay likewise.
- rlc_damping(R, L, C, topology): f0 = 1/(2 pi sqrt(LC)); series
  zeta = (R/2) sqrt(C/L), Q = sqrt(L/C)/R; parallel zeta = sqrt(L/C)/(2R),
  Q = R sqrt(C/L); regime from the exact real zeta (zeta^2 compared with 1 in
  rational arithmetic).
- awg_diameter(n): d = 0.127 * 92^((36 - n)/39) mm (ASTM B258), area pi d^2/4;
  mm2_to_awg(A) = 36 - 39 log_92(sqrt(4A/pi)/0.127).
- e_series_nearest(x, series): IEC 60063 E6/E12/E24 lists; E48/E96/E192 are
  round(100 * 10^(i/N)) with the one exception E192 i = 185: 920 (formula 919;
  E48/E96 contain no exception, checked against the published lists). Nearest
  in ratio |ln(x/v)| across decades, decided exactly; the expected double is
  the correctly rounded decimal (tolerance 0).
- pcb_trace_width(I, dT, oz, layer): IPC-2221 I = k dT^0.44 A^0.725 (A in mil^2),
  k = 0.048 external / 0.024 internal; width_mil = A/(1.378 oz),
  width_mm = 0.0254 width_mil, area_mil2 = A.

Tolerance: K = 8 ulps of the expected value. Where the definition is a sum whose
terms cancel the ulps are of the largest term: imag = wL - 1/(wC) (and the
magnitude/phase it feeds), the admittance sum of parallel_impedance (scale
|Z| * sum|Y_k| / |sum Y_k|, applied norm-wise to both components),
1 - pf^2 under the square root of three_phase reactive (scale S/(2 sqrt(1-pf^2))),
36 - 39 log_92(...) of mm2_to_awg. Where an exponential / power has an argument
that a double evaluation must round (x = t/RC, the exponents 1/0.725 and
(36-n)/39), the a-priori bound adds the argument's magnitude in ulps:
K + 2x for discharge/decay (0 extra when x is exactly representable whatever the
order), K + 2 for charge/rise, K + |ln(d/0.127)| (x2 for the area) for AWG,
K + |ln A| for the IPC trace. Realistic inputs keep these extras below ~10 ulps.

Errors: wrong count ARG, wrong JSON type TYPE, out of domain DOMAIN, overflowed
result NONFINITE, list > 100000 LIMIT, empty list EMPTY, complex not 2 numbers
SHAPE. awg_diameter takes a JSON integer: 10.5 is TYPE (the engine also answers
TYPE for 10.0, not asserted: see the module notes in the report).

Defects (KNOWN_DEFECTS at the end, not in CASES; 10 cases, 2 causes):
rl_transient forms R/L (or L/R) first, so when that ratio leaves the normal
range the answer is a wrong 0.0, I, or loses 3e-15 relative although
x = t R/L is ordinary (rc_transient with the same magnitudes is right);
e_series_nearest compares rounded logarithms, so one ulp below the geometric
mean of two neighbours it can pick the upper value. Everything else is within
3 ulps of the correctly rounded value where no cancellation or rounded
exponent argument is involved, and within the stated bounds otherwise (worst:
discharge 10 ulps at x = 10 from rounding RC, IPC trace 169 ulps at A ~ 1e-136
from rounding 1/0.725, both inside their a-priori bounds).

Spec ambiguities (asserted as the engine answers, or not asserted): a number
where a complex [re, im] is expected is TYPE (SHAPE is kept for arrays of the
wrong length); awg_diameter rejects JSON 10.0 as TYPE (not asserted); the
rlc_damping regime at a boundary that is not representable follows the
rounded zeta, not the exact one (AMBIGUOUS, not asserted).
"""
from __future__ import annotations

import math
import random
from decimal import Decimal
from fractions import Fraction as Fr

from mpmath import mp

mp.dps = 50

K = 8
PI = mp.pi


def M(x):
    """Exact value of the double (or rational / decimal string) as an mpmath number."""
    q = Fr(x)
    return mp.mpf(q.numerator) / q.denominator


def tol(want, scale=0.0, k=K):
    return k * math.ulp(max(abs(float(want)), abs(float(scale))))


CASES = []
ERRORS = []


def num(op, args, exact, scale=0, k=K):
    want = float(exact)
    assert math.isfinite(want) and (want == 0 or abs(want) >= 2.2250738585072014e-308), (op, args, want)
    CASES.append((op, list(args), want, tol(want, scale, k)))


def obj(op, args, parts, strings=None):
    """parts: {key: (exact, scale) or (exact, scale, k)}; one case per key."""
    for key, spec in parts.items():
        exact, scale = spec[0], spec[1]
        k = spec[2] if len(spec) > 2 else K
        want = float(exact)
        assert math.isfinite(want) and (want == 0 or abs(want) >= 2.2250738585072014e-308), (op, args, key, want)
        CASES.append((op, list(args), {key: want}, tol(want, scale, k)))
    for key, s in (strings or {}).items():
        CASES.append((op, list(args), {key: s}, 0))


def arity(op, base):
    ERRORS.append((op, base[:-1], "ARG"))
    ERRORS.append((op, base + [1.0], "ARG"))
    ERRORS.append((op, [], "ARG"))


def types(op, base, slots, bad="2"):
    for i in slots:
        ERRORS.append((op, base[:i] + [bad] + base[i + 1:], "TYPE"))


# ------------------------------------------------------- series RLC -------
def rlc_z(R, L, C, f):
    w = 2 * PI * f
    xl, xc = w * L, 1 / (w * C)
    im = xl - xc
    mag = mp.sqrt(R * R + im * im)
    big = max(xl, xc)
    ph = mp.atan2(im, R)
    return R, im, mag, ph, big


RLC_ARGS = [
    (10.0, 0.1, 1e-5, 50.0),              # 50 Hz mains: capacitive, X = 31.4 - 318.3
    (100.0, 0.5, 10e-6, 60.0),            # 60 Hz: 188.5 - 265.3
    (4.7, 1e-3, 100e-9, 15915.494309189535),   # at f0 = 1/(2 pi sqrt(LC)): imag cancels to ~1e-12 of wL
    (0.0, 10e-3, 1e-6, 1000.0),           # R = 0: phase -pi/2
    (1000.0, 0.0, 1e-6, 50.0),            # L = 0: pure RC
    (50.0, 0.2, 1e-3, 1e6),               # inductive, 1/(wC) negligible
    (330.0, 47e-3, 220e-9, 2000.0),
    (1e150, 1e-150, 1e150, 1.0),          # extreme magnitudes, all parts normal
    (1e200, 1e190, 1.0, 1e10),            # R^2 + X^2 = 4e401 overflows if formed directly
    (3e-200, 1e-200, 1e190, 1.0),         # R^2 + X^2 underflows if formed directly
    (1e-200, 1e-190, 1e10, 1e-10),
]
for args in RLC_ARGS:
    R, im, mag, ph, big = rlc_z(*[M(a) for a in args])
    obj("elec.series_rlc_impedance", args, {
        "real": (R, 0), "imag": (im, big),
        "magnitude": (mag, big * abs(im) / mag),
        "phase": (ph, R * big / (mag * mag)),
    })
arity("elec.series_rlc_impedance", [1.0, 1.0, 1.0, 1.0])
types("elec.series_rlc_impedance", [1.0, 1.0, 1.0, 1.0], range(4))
for a in ([-1, 1, 1, 1], [1, -1e-3, 1, 1], [1, 1, 0, 1], [1, 1, -1e-6, 1], [1, 1, 1, 0], [1, 1, 1, -50]):
    ERRORS.append(("elec.series_rlc_impedance", a, "DOMAIN"))
for a in ([1, 1e300, 1, 1e10], [1, 0, 1e-300, 1e-10], [1.5e308, 1, 1, 2.4e307]):
    ERRORS.append(("elec.series_rlc_impedance", a, "NONFINITE"))


# ------------------------------------------------- parallel impedance -----
def par_ref(zs):
    ys = [1 / mp.mpc(M(a), M(b)) for a, b in zs]
    y = sum(ys, mp.mpc(0))
    z = 1 / y
    scale = abs(z) * max(1, sum(abs(t) for t in ys) / abs(y))
    return z, scale


PAR_ARGS = [
    [[10, 0], [0, 10]],                                   # R || L: 5 + 5j
    [[100.0, 0.0], [220.0, 0.0], [470.0, 0.0]],           # resistors
    [[10.0, 31.41592653589793], [5.0, -100.0]],           # RL || RC
    [[50.0, 0.0]],                                        # single impedance
    [[0.1, 100.0], [0.0, -100.1]],                        # near-resonant tank: admittances cancel
    [[12.0, -5.0], [12.0, -5.0], [12.0, -5.0]],
    [[-1.0, 0.0], [2.0, 0.0]],                            # negative resistance allowed: -2
    [[3.3e3, 0.0], [1e-3, 2.0e3]],
    [[1e200, 1e200]],                                     # |Z|^2 = 2e400 overflows if formed directly
    [[1e-200, -1e-200], [1e-200, 1e-200]],                # result 1e-200 + 0j
    [[1e300, 1e300], [1e300, -1e300]],                    # result 1e300 + 0j
    [[1.5e308, 0.0], [1.5e308, 0.0]],                     # admittances subnormal (6.7e-309), result 7.5e307
    [[1e-300, 3e-300], [2e-300, -1e-300], [4e-300, 0.0]],
]
for zs in PAR_ARGS:
    z, sc = par_ref(zs)
    want = [float(z.real), float(z.imag)]
    CASES.append(("elec.parallel_impedance", [zs], want, tol(max(abs(w) for w in want), sc)))
arity("elec.parallel_impedance", [[[1.0, 0.0]]])
ERRORS += [
    ("elec.parallel_impedance", ["x"], "TYPE"),
    ("elec.parallel_impedance", [5.0], "TYPE"),
    ("elec.parallel_impedance", [[["a", 1]]], "TYPE"),
    ("elec.parallel_impedance", [[[1, None]]], "TYPE"),
    ("elec.parallel_impedance", [[1, 2]], "TYPE"),       # a number where a complex is expected (see report)
    ("elec.parallel_impedance", [[]], "EMPTY"),
    ("elec.parallel_impedance", [[[1]]], "SHAPE"),
    ("elec.parallel_impedance", [[[1, 2, 3]]], "SHAPE"),
    ("elec.parallel_impedance", [[[10, 0], []]], "SHAPE"),
    ("elec.parallel_impedance", [[[1.0, 0.0]] * 100001], "LIMIT"),
    ("elec.parallel_impedance", [[[0, 0]]], "DOMAIN"),
    ("elec.parallel_impedance", [[[0.0, 0.0], [1.0, 0.0]]], "DOMAIN"),
    ("elec.parallel_impedance", [[[0, 10], [0, -10]]], "DOMAIN"),       # ideal L || C at resonance
    ("elec.parallel_impedance", [[[3, 4], [-3, -4]]], "DOMAIN"),        # admittances sum to exactly 0
    ("elec.parallel_impedance", [[[1e300, 0], [-1.0000000000000002e300, 0]]], "NONFINITE"),  # true |Z| ~ 4.5e315
]


# ----------------------------------------------------------- AC power -----
AC_ARGS = [
    (230.0, 10.0, 0.5),
    (120.0, 5.0, -0.6435011087932844),    # capacitive, pf ~ 0.8
    (230.0, 13.0, 0.5548110329409783),    # acos(0.85)
    (400.0, 0.0, 1.0),
    (0.0, 5.0, 1.0),
    (240.0, 2.5, 0.0),
    (240.0, 2.5, math.pi / 2),            # real = 600 cos(pi/2 double) = 3.7e-14
    (100.0, 1.0, math.pi),
    (5.0, 2.0, 100.0),                    # large angle
    (1e150, 1e150, 0.3),
    (1e-150, 1e-150, -2.0),
]
for V, I, ph in AC_ARGS:
    v, i, p = M(V), M(I), M(ph)
    s = v * i
    obj("elec.ac_power", [V, I, ph], {"real": (s * mp.cos(p), 0), "reactive": (s * mp.sin(p), 0),
                                      "apparent": (s, 0), "power_factor": (mp.cos(p), 0)})
arity("elec.ac_power", [1.0, 1.0, 1.0])
types("elec.ac_power", [1.0, 1.0, 1.0], range(3))
ERRORS += [("elec.ac_power", [-230, 10, 0.5], "DOMAIN"), ("elec.ac_power", [230, -1e-3, 0.5], "DOMAIN"),
           ("elec.ac_power", [1e200, 1e200, 0.0], "NONFINITE")]

# -------------------------------------------------------- three phase -----
TP_ARGS = [(400.0, 10.0, 0.8), (400.0, 32.0, 0.85), (690.0, 100.0, 0.92), (208.0, 15.0, 1.0),
           (480.0, 50.0, 0.0), (11e3, 200.0, 0.95), (400.0, 10.0, 0.9999999),
           (1e150, 1e150, 0.5), (1e-150, 1e-150, 0.3)]
for V, I, pf in TP_ARGS:
    S = mp.sqrt(3) * M(V) * M(I)
    sq = mp.sqrt(1 - M(pf) ** 2)
    obj("elec.three_phase_power", [V, I, pf], {
        "real": (S * M(pf), 0), "reactive": (S * sq, S / (2 * sq) if sq else 0), "apparent": (S, 0)})
arity("elec.three_phase_power", [1.0, 1.0, 0.5])
types("elec.three_phase_power", [1.0, 1.0, 0.5], range(3))
ERRORS += [("elec.three_phase_power", a, "DOMAIN") for a in
           ([400, 10, -0.1], [400, 10, 1.0000000000000002], [400, 10, 2], [-400, 10, 0.8], [400, -10, 0.8])]
ERRORS += [("elec.three_phase_power", [1e200, 1e200, 0.5], "NONFINITE")]


# ---------------------------------------------------------- transients ----
def _x_exact(t, a, b, inv):
    """True when t/(a b) (inv False) or t b/a (inv True) is exact in doubles in any natural order."""
    ft, fa, fb = Fr(t), Fr(a), Fr(b)
    x = ft * fb / fa if inv else ft / (fa * fb)
    return float(x) == x


def transient_ref(A, a, b, t, rising, inv):
    x = M(t) * M(b) / M(a) if inv else M(t) / (M(a) * M(b))
    if rising:
        v = -M(A) * mp.expm1(-x)
        cond = x * mp.exp(-x) / -mp.expm1(-x) if x else 1
    else:
        v = M(A) * mp.exp(-x)
        cond = x
    k = K if _x_exact(t, a, b, inv) else K + 2 * math.ceil(float(cond))
    return v, k


RC_ARGS = [
    (5.0, 1000.0, 1e-6, 1e-3), (12.0, 10e3, 100e-6, 0.5), (5.0, 1000.0, 1e-6, 5e-3), (-3.3, 4.7e3, 22e-9, 1e-4),
    (9.0, 1e6, 1e-6, 10.0), (5.0, 1000.0, 1e-6, 0.0), (5.0, 1000.0, 1e-6, 1e-20), (1.0, 1.0, 1.0, 700.0),
    (230.0, 470.0, 2.2e-3, 3.1), (5.0, 1e200, 1e200, 1e300), (2.0, 1e-150, 1e-150, 1e-300),
    (2.0, 1e150, 1e-160, 3e-10), (1e-300, 1.0, 1.0, 0.5),
    (2.0, 1e300, 1e10, 1e300), (2.0, 1e300, 1e10, 1e290),            # RC = 1e310 overflows if formed
    (2.0, 1e-160, 1e-150, 3e-310), (2.0, 1e-160, 1e-150, 1e-309),    # RC = 1e-310 and t subnormal, x = 3, 10
]
for V, R, C, t in RC_ARGS:
    for mode, rising in (("charge", True), ("discharge", False)):
        v, k = transient_ref(V, R, C, t, rising, False)
        if v == 0 or abs(v) >= mp.mpf("2.2250738585072014e-308"):
            num("elec.rc_transient", [V, R, C, t, mode], v, 0, k)
RL_ARGS = [
    (2.0, 10.0, 0.1, 0.01), (0.5, 4.7, 47e-3, 0.03), (-1.5, 100.0, 1.0, 1e-3), (10.0, 1.0, 1e-3, 1e-9),
    (3.0, 1.0, 1.0, 0.0), (3.0, 1.0, 1.0, 700.0), (16.0, 0.8, 2.5, 7.0), (2.0, 1e-200, 1e200, 1e300),
    (2.0, 1e150, 1e-150, 1e-300), (1e-300, 2.0, 1.0, 0.25),
    (2.0, 1e-10, 1e300, 1e300), (2.0, 1e-10, 1e300, 1e299), (2.0, 1e-10, 1e300, 1e290),   # L/R = 1e310 overflows
    (2.0, 1e-10, 1e290, 1e290),                                                           # L/R = 1e300 does not
    (2.0, 1e160, 1e-150, 3e-310), (2.0, 1e160, 1e-150, 1e-309),      # L/R = 1e-310 and t subnormal
]
for I, R, L, t in RL_ARGS:
    for mode, rising in (("rise", True), ("decay", False)):
        v, k = transient_ref(I, L, R, t, rising, True)      # x = t R / L
        if v == 0 or abs(v) >= mp.mpf("2.2250738585072014e-308"):
            num("elec.rl_transient", [I, R, L, t, mode], v, 0, k)
for op, m in (("elec.rc_transient", "charge"), ("elec.rl_transient", "rise")):
    other = "discharge" if m == "charge" else "decay"
    base = [5.0, 1.0, 1.0, 1.0, m]
    arity(op, base)
    types(op, base, range(4))
    ERRORS.append((op, base[:4] + [1], "TYPE"))
    ERRORS += [(op, a, "DOMAIN") for a in (
        [5, 0, 1, 1, m], [5, -1, 1, 1, other], [5, 1, 0, 1, m], [5, 1, -1e-6, 1, other],
        [5, 1, 1, -1e-9, m], [5, 1, 1, -1, other], [5, 1, 1, 1, m.capitalize()], [5, 1, 1, 1, ""],
        [5, 1, 1, 1, "charge" if m == "rise" else "rise"])]


# -------------------------------------------------------- RLC damping -----
def damping_ref(R, L, C, topo):
    r, l, c = M(R), M(L), M(C)
    f0 = 1 / (2 * PI * mp.sqrt(l * c))
    if topo == "series":
        z, q = r / 2 * mp.sqrt(c / l), mp.sqrt(l / c) / r
        z2 = Fr(R) ** 2 * Fr(C) / (4 * Fr(L))
    else:
        z, q = mp.sqrt(l / c) / (2 * r), r * mp.sqrt(c / l)
        z2 = Fr(L) / (4 * Fr(R) ** 2 * Fr(C))
    reg = "underdamped" if z2 < 1 else "critically_damped" if z2 == 1 else "overdamped"
    return f0, z, q, reg


DAMP_ARGS = [
    (10.0, 0.1, 1e-6, "series"), (2000.0, 0.1, 1e-6, "series"), (2.0, 1.0, 1.0, "series"),
    (4.0, 4.0, 1.0, "series"), (1.0, 1.0, 1.0, "series"), (50.0, 1e-3, 1e-6, "series"),
    (1000.0, 10e-3, 1e-6, "parallel"), (0.5, 1.0, 1.0, "parallel"), (5.0, 1e-3, 100e-6, "parallel"),
    (1.0, 1e-3, 100e-6, "parallel"), (20.0, 1e-3, 100e-6, "series"),
    (1e-200, 1e-200, 1e200, "series"),       # C/L = 1e400 overflows if formed directly
    (1e150, 1e150, 1e150, "parallel"),
    (1e-100, 1e-200, 1e-200, "parallel"),    # LC = 1e-400 underflows if formed directly
    (1e100, 1e200, 1e200, "series"),         # LC = 1e400 overflows if formed directly
]
for R, L, C, topo in DAMP_ARGS:
    f0, z, q, reg = damping_ref(R, L, C, topo)
    obj("elec.rlc_damping", [R, L, C, topo], {"resonant_frequency": (f0, 0), "damping_ratio": (z, 0),
                                               "quality_factor": (q, 0)}, {"regime": reg})
base = [1.0, 1.0, 1.0, "series"]
arity("elec.rlc_damping", base)
types("elec.rlc_damping", base, range(3))
ERRORS.append(("elec.rlc_damping", base[:3] + [1], "TYPE"))
ERRORS += [("elec.rlc_damping", a, "DOMAIN") for a in (
    [0, 1, 1, "series"], [-1, 1, 1, "parallel"], [1, 0, 1, "series"], [1, -1, 1, "parallel"],
    [1, 1, 0, "series"], [1, 1, -1, "parallel"], [1, 1, 1, "Series"], [1, 1, 1, "delta"], [1, 1, 1, ""])]
ERRORS += [("elec.rlc_damping", [1e-300, 1e10, 1e-10, "series"], "NONFINITE"),     # Q = 1e310
           ("elec.rlc_damping", [1e-300, 1e10, 1e-10, "parallel"], "NONFINITE")]   # zeta = 5e309

# Regime of a boundary that is not exactly representable (documented, not asserted; see the report):
# R = nearest double to 2 sqrt(3), L = 3, C = 1, series. Exact zeta^2 = R^2/12 != 1.
_AMBIG_R = 3.4641016151377544
_AMBIG_Z2 = Fr(_AMBIG_R) ** 2 / 12
AMBIGUOUS = [("elec.rlc_damping", [_AMBIG_R, 3.0, 1.0, "series"],
              "exact zeta = 1 %+.3e, so the exact regime is %s; the engine answers damping_ratio 1.0 and "
              "critically_damped (its rounded zeta is exactly 1)" % (
                  float(mp.sqrt(M(_AMBIG_Z2)) - 1), "underdamped" if _AMBIG_Z2 < 1 else "overdamped"))]


# ------------------------------------------------------------- AWG --------
D0 = M(Fr("0.127"))
LN92 = mp.log(92)


def awg_ref(n):
    d = D0 * mp.power(92, mp.mpf(36 - n) / 39)
    return d, PI * d * d / 4, abs(mp.mpf(36 - n) / 39 * LN92)


for n in range(-3, 57):
    d, a, lg = awg_ref(n)
    extra = math.ceil(float(lg))
    obj("elec.awg_diameter", [n], {"diameter_mm": (d, 0, K + extra), "area_mm2": (a, 0, K + 2 * extra)})
arity("elec.awg_diameter", [10])
ERRORS += [("elec.awg_diameter", a, "TYPE") for a in (["10"], [10.5], [None], [[10]])]
ERRORS += [("elec.awg_diameter", [n], "DOMAIN") for n in (-4, 57, 100, -100)]


def awg_inv_ref(A):
    d = mp.sqrt(4 * M(A) / PI)
    t = 39 * mp.log(d / D0) / LN92
    return 36 - t, max(mp.mpf(36), abs(t))


for A in (5.26, 0.5, 1.5, 2.5, 4.0, 6.0, 10.0, 16.0, 35.0, 107.2193, 53.48, 1e-4, 0.012668, 1e-300, 1e300):
    n, sc = awg_inv_ref(A)
    num("elec.mm2_to_awg", [A], n, sc)
arity("elec.mm2_to_awg", [1.0])
ERRORS += [("elec.mm2_to_awg", ["5"], "TYPE"), ("elec.mm2_to_awg", [0], "DOMAIN"),
           ("elec.mm2_to_awg", [-2.5], "DOMAIN")]


# ---------------------------------------------------------- E series ------
E_BASE = {
    "E6": [10, 15, 22, 33, 47, 68],
    "E12": [10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82],
    "E24": [10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30, 33, 36, 39, 43, 47, 51, 56, 62, 68, 75, 82, 91],
}
for _N in (48, 96, 192):
    _vals = [int(mp.nint(100 * mp.power(10, mp.mpf(i) / _N))) for i in range(_N)]
    if _N == 192:
        assert _vals[185] == 919
        _vals[185] = 920        # IEC 60063 exception
    E_BASE[f"E{_N}"] = _vals
assert E_BASE["E96"] == E_BASE["E192"][::2] and E_BASE["E48"] == E_BASE["E192"][::4]


def e_candidates(x, series):
    """(mantissa, exponent) pairs m * 10^e bracketing x, as exact Fractions."""
    base = E_BASE[series]
    digits = len(str(base[0]))           # 2 or 3
    e = math.floor(math.log10(x)) - (digits - 1)
    out = []
    for ee in (e - 1, e, e + 1):
        for m in base:
            out.append((m, ee))
    return out


def e_nearest(x, series):
    X = M(x)
    best = None
    for m, e in e_candidates(x, series):
        v = mp.mpf(m) * mp.power(10, e)
        d = abs(mp.log(X / v))
        if best is None or d < best[0]:
            best = (d, m, e, v)
        elif d == best[0]:
            raise AssertionError(("tie", x, series))
    return float(Decimal(best[1]).scaleb(best[2])), best[0]


def e_boundaries(series, m1, e1, m2, e2):
    """Doubles just below / above the geometric mean of two adjacent preferred values."""
    g = float(mp.sqrt(mp.mpf(m1) * mp.power(10, e1) * mp.mpf(m2) * mp.power(10, e2)))
    lo, hi = g, g
    while M(lo) ** 2 >= mp.mpf(m1) * mp.power(10, e1) * mp.mpf(m2) * mp.power(10, e2):
        lo = math.nextafter(lo, 0)
    while M(hi) ** 2 <= mp.mpf(m1) * mp.power(10, e1) * mp.mpf(m2) * mp.power(10, e2):
        hi = math.nextafter(hi, math.inf)
    return lo, hi


E_ARGS = [
    (4650.0, "E12"), (9.6, "E6"), (0.0047, "E12"), (3320.0, "E96"), (3300.0, "E96"), (1000.0, "E24"),
    (5000.0, "E24"), (919.4, "E192"), (919.0, "E192"), (147000.0, "E48"), (0.33, "E6"), (2.2e-12, "E12"),
    (1e-300, "E24"), (5.5e300, "E12"), (1.7e308, "E6"), (1234.5, "E192"), (7.0, "E6"), (0.1, "E96"),
    (680e3, "E12"), (1.0, "E6"), (99.9, "E192"), (3.9e-9, "E24"), (12.6, "E48"), (0.995, "E192"),
]
for series, (m1, e1, m2, e2) in [("E12", (47, -1, 56, -1)), ("E12", (82, -1, 10, 0)), ("E6", (68, 2, 10, 3)),
                                 ("E192", (976, -2, 988, -2)), ("E192", (988, 0, 100, 1)),
                                 ("E192", (909, -2, 920, -2)), ("E192", (920, -2, 931, -2)),
                                 ("E24", (91, 3, 10, 4)), ("E48", (953, -9, 100, -8))]:
    lo, hi = e_boundaries(series, m1, e1, m2, e2)
    E_ARGS += [(lo, series), (hi, series)]
_rng = random.Random(60063)
for series in E_BASE:
    for _ in range(6):
        E_ARGS.append((10 ** _rng.uniform(-13, 7), series))
for x, series in E_ARGS:
    want, _ = e_nearest(x, series)
    CASES.append(("elec.e_series_nearest", [x, series], want, 0))
arity("elec.e_series_nearest", [100.0, "E12"])
ERRORS += [("elec.e_series_nearest", ["100", "E12"], "TYPE"), ("elec.e_series_nearest", [100, 12], "TYPE")]
ERRORS += [("elec.e_series_nearest", a, "DOMAIN") for a in (
    [0, "E12"], [-4700, "E12"], [100, "E3"], [100, "e12"], [100, "E24 "], [100, "E"], [100, ""], [100, "E384"])]
ERRORS += [("elec.e_series_nearest", [1.797e308, "E192"], "NONFINITE")]     # nearest is 1.80e308


# ------------------------------------------------------- IPC-2221 trace ---
K_EXT, K_INT = M(Fr("0.048")), M(Fr("0.024"))
P44, P725, C1378, MIL_MM = M(Fr("0.44")), M(Fr("0.725")), M(Fr("1.378")), M(Fr("0.0254"))


def trace_ref(I, dT, oz, layer):
    k = K_EXT if layer == "external" else K_INT
    A = (M(I) / (k * mp.power(M(dT), P44))) ** (1 / P725)
    w = A / (C1378 * M(oz))
    return A, w, w * MIL_MM, abs(mp.log(A))


TRACE_ARGS = [
    (1.0, 10.0, 1.0, "external"), (1.0, 10.0, 1.0, "internal"), (3.0, 20.0, 2.0, "external"),
    (0.5, 10.0, 0.5, "internal"), (10.0, 30.0, 1.0, "external"), (5.0, 10.0, 1.0, "external"),
    (0.1, 5.0, 1.0, "external"), (2.0, 45.0, 3.0, "internal"),
    (1e-100, 1.0, 1.0, "external"), (1e50, 1e10, 1e-50, "internal"), (1e-30, 1e-30, 1e30, "external"),
]
for args in TRACE_ARGS:
    A, w, mm, lg = trace_ref(*args)
    k = K + math.ceil(float(lg))
    obj("elec.pcb_trace_width", args, {"width_mil": (w, 0, k), "width_mm": (mm, 0, k), "area_mil2": (A, 0, k)})
base = [1.0, 10.0, 1.0, "external"]
arity("elec.pcb_trace_width", base)
types("elec.pcb_trace_width", base, range(3))
ERRORS.append(("elec.pcb_trace_width", base[:3] + [1], "TYPE"))
ERRORS += [("elec.pcb_trace_width", a, "DOMAIN") for a in (
    [0, 10, 1, "external"], [-1, 10, 1, "internal"], [1, 0, 1, "external"], [1, -5, 1, "internal"],
    [1, 10, 0, "external"], [1, 10, -1, "internal"], [1, 10, 1, "top"], [1, 10, 1, "External"], [1, 10, 1, ""])]
ERRORS += [("elec.pcb_trace_width", [1e300, 1e-300, 1.0, "external"], "NONFINITE")]


# ------------------------------------------------------------ properties ---
def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else None


def _close(a, b, scale, k=4 * K):
    return a is not None and b is not None and abs(a - b) <= k * math.ulp(abs(scale))


def prop_parallel_equal_and_order(run):
    """n equal Z in parallel is Z/n; the result does not depend on the order."""
    rng, fails = random.Random(27), []
    for _ in range(25):
        z = [rng.uniform(-500, 500), rng.uniform(-500, 500)]
        n = rng.randint(1, 9)
        v = _ok(run, "elec.parallel_impedance", [[z] * n])
        sc = math.hypot(*z) / n
        if v is None or not (_close(v[0], z[0] / n, sc) and _close(v[1], z[1] / n, sc)):
            fails.append(f"{n} x {z}: {v} vs Z/n")
        zs = [[rng.uniform(0, 1e3), rng.uniform(-1e3, 1e3)] for _ in range(rng.randint(2, 6))]
        a = _ok(run, "elec.parallel_impedance", [zs])
        sh = zs[:]
        rng.shuffle(sh)
        b = _ok(run, "elec.parallel_impedance", [sh])
        sc = math.hypot(*a) if a else 1.0
        if a is None or b is None or not (_close(a[0], b[0], sc) and _close(a[1], b[1], sc)):
            fails.append(f"order dependence {zs}: {a} vs {b}")
    return fails


def prop_power_triangle(run):
    """P^2 + Q^2 = S^2, pf = P/S; three_phase(V, I, pf) = sqrt3 * ac_power(V, I, acos pf) at line values."""
    rng, fails = random.Random(2730), []
    for _ in range(30):
        V, I, ph = rng.uniform(0, 1000), rng.uniform(0, 100), rng.uniform(-math.pi, math.pi)
        p = _ok(run, "elec.ac_power", [V, I, ph])
        if p is None or not _close(p["real"] ** 2 + p["reactive"] ** 2, p["apparent"] ** 2, p["apparent"] ** 2) \
                or not _close(p["power_factor"] * p["apparent"], p["real"], p["apparent"]):
            fails.append(f"ac_power{[V, I, ph]} = {p}")
        pf = rng.uniform(0, 1)
        t = _ok(run, "elec.three_phase_power", [V, I, pf])
        a = _ok(run, "elec.ac_power", [V, I, math.acos(pf)])
        r3 = math.sqrt(3)
        if t is None or a is None or not (_close(t["real"], r3 * a["real"], t["apparent"])
                                          and _close(t["reactive"], r3 * a["reactive"], t["apparent"])
                                          and _close(t["apparent"], r3 * a["apparent"], t["apparent"])):
            fails.append(f"three_phase{[V, I, pf]} = {t} vs sqrt3 * ac_power = {a}")
    return fails


def prop_transient_complements(run):
    """charge + discharge = V, rise + decay = I; t = 0 gives 0 / the full value; monotone in t."""
    rng, fails = random.Random(1e-6), []
    for _ in range(25):
        V, R, C, t = rng.uniform(-50, 50), rng.uniform(1, 1e6), rng.uniform(1e-9, 1e-3), rng.uniform(0, 5)
        c = _ok(run, "elec.rc_transient", [V, R, C, t, "charge"])
        d = _ok(run, "elec.rc_transient", [V, R, C, t, "discharge"])
        if c is None or d is None or not _close(c + d, V, V):
            fails.append(f"rc {[V, R, C, t]}: charge {c} + discharge {d} != {V}")
        I, L = rng.uniform(-10, 10), rng.uniform(1e-6, 1)
        r = _ok(run, "elec.rl_transient", [I, R, L, t * 1e-6, "rise"])
        e = _ok(run, "elec.rl_transient", [I, R, L, t * 1e-6, "decay"])
        if r is None or e is None or not _close(r + e, I, I):
            fails.append(f"rl {[I, R, L, t * 1e-6]}: rise {r} + decay {e} != {I}")
        z = [_ok(run, "elec.rc_transient", [V, R, C, 0.0, m]) for m in ("charge", "discharge")]
        if z != [0.0, V]:
            fails.append(f"rc t=0 {[V, R, C]}: {z}")
    prev = -1.0
    for t in (0.0, 1e-9, 1e-6, 1e-4, 1e-3, 2e-3, 5e-3, 1e-2, 0.1):
        c = _ok(run, "elec.rc_transient", [5.0, 1000.0, 1e-6, t, "charge"])
        if c is None or not c >= prev or c > 5.0:
            fails.append(f"rc charge not monotone at t={t}: {c} after {prev}")
        prev = c if c is not None else prev
    return fails


def prop_damping_boundary(run):
    """Series boundary R = 2 sqrt(L/C), parallel R = sqrt(L/C)/2 (exactly representable here) is
    critically damped and moving R by 1e-9 relative flips the regime; zeta Q = 1/2; f0 does not
    depend on R or topology."""
    fails = []
    for a, b in ((1, 1), (3, 2), (5, 4), (7, 16), (0.5, 0.125), (1e-3, 2.0 ** -20)):
        L, C = float(a) ** 2, float(b) ** 2
        rs, rp = 2 * a / b, a / b / 2
        for topo, R, lo_reg, hi_reg in (("series", rs, "underdamped", "overdamped"),
                                        ("parallel", rp, "overdamped", "underdamped")):
            mid = _ok(run, "elec.rlc_damping", [R, L, C, topo])
            lo = _ok(run, "elec.rlc_damping", [R * (1 - 1e-9), L, C, topo])
            hi = _ok(run, "elec.rlc_damping", [R * (1 + 1e-9), L, C, topo])
            if None in (mid, lo, hi) or mid["regime"] != "critically_damped" or mid["damping_ratio"] != 1.0 \
                    or lo["regime"] != lo_reg or hi["regime"] != hi_reg:
                fails.append(f"{topo} L={L} C={C} R={R}: {mid} / {lo} / {hi}")
                continue
            for d in (mid, lo, hi):
                if not _close(d["damping_ratio"] * d["quality_factor"], 0.5, 0.5):
                    fails.append(f"{topo} L={L} C={C}: zeta*Q = {d['damping_ratio'] * d['quality_factor']}")
            other = _ok(run, "elec.rlc_damping", [R * 7, L, C, "parallel" if topo == "series" else "series"])
            if other is None or other["resonant_frequency"] != mid["resonant_frequency"]:
                fails.append(f"f0 depends on R/topology at L={L} C={C}: {mid} vs {other}")
    return fails


def prop_rlc_resonance(run):
    """At f0 from rlc_damping the series impedance is real to the rounding of wL; |Z| = hypot, phase = atan2."""
    rng, fails = random.Random(159), []
    for _ in range(20):
        R, L, C = rng.uniform(0.1, 100), rng.uniform(1e-6, 1), rng.uniform(1e-12, 1e-3)
        f0 = _ok(run, "elec.rlc_damping", [R, L, C, "series"])["resonant_frequency"]
        z = _ok(run, "elec.series_rlc_impedance", [R, L, C, f0])
        wl = 2 * math.pi * f0 * L
        if z is None or abs(z["imag"]) > 64 * math.ulp(wl) or z["real"] != R:
            fails.append(f"at f0 {[R, L, C, f0]}: {z} (wL {wl})")
        f = rng.uniform(1, 1e6)
        z = _ok(run, "elec.series_rlc_impedance", [R, L, C, f])
        if z is None or not _close(z["magnitude"], math.hypot(z["real"], z["imag"]), z["magnitude"]) \
                or abs(z["phase"] - math.atan2(z["imag"], z["real"])) > 1e-15:
            fails.append(f"{[R, L, C, f]}: {z} not consistent")
    return fails


def prop_awg_roundtrip(run):
    """mm2_to_awg(awg_diameter(n).area) = n; the AWG 36 diameter is 0.127 mm exactly; +6 gauges halves d
    nearly (92^(6/39)); mm2_to_awg decreases with area."""
    fails = []
    for n in range(-3, 57):
        a = _ok(run, "elec.awg_diameter", [n])
        back = _ok(run, "elec.mm2_to_awg", [a["area_mm2"]]) if a else None
        if back is None or abs(back - n) > 1e-12 * max(1, abs(n)) + 1e-13:
            fails.append(f"awg {n}: area {a} -> {back}")
    d36 = _ok(run, "elec.awg_diameter", [36])
    if d36 is None or d36["diameter_mm"] != 0.127:
        fails.append(f"awg 36 diameter {d36} != 0.127")
    prev = math.inf
    for A in (1e-3, 0.01, 0.1, 0.5, 1, 2.5, 10, 50, 100, 500):
        n = _ok(run, "elec.mm2_to_awg", [A])
        if n is None or not n < prev:
            fails.append(f"mm2_to_awg not decreasing at {A}: {n} after {prev}")
        prev = n if n is not None else prev
    return fails


def prop_e_series_membership(run):
    """Every result is m * 10^k with m in the series, and no preferred value is nearer in ratio."""
    rng, fails = random.Random(192), []
    for series in E_BASE:
        for _ in range(40):
            x = 10 ** rng.uniform(-12, 9)
            v = _ok(run, "elec.e_series_nearest", [x, series])
            want, dmin = e_nearest(x, series)
            if v is None:
                fails.append(f"{series} {x}: error")
                continue
            m = Decimal(repr(v)).normalize()
            digits = len(str(E_BASE[series][0]))
            mant = int(m.scaleb(-m.adjusted() + digits - 1))
            if mant not in E_BASE[series] or v != want:
                fails.append(f"{series} {x}: {v} (nearest {want})")
            if v == want and v != x:
                if abs(mp.log(M(x) / M(Decimal(repr(v))))) > dmin + mp.mpf(10) ** -40:
                    fails.append(f"{series} {x}: {v} not nearest")
    return fails


def prop_trace_scaling(run):
    """width scales as 1/oz (exactly for powers of two); internal area = 2^(1/0.725) x external;
    width_mm = 0.0254 width_mil; area grows with I and falls with dT."""
    rng, fails = random.Random(2221), []
    ratio = float(mp.power(2, 1 / P725))
    for _ in range(25):
        I, dT = rng.uniform(0.05, 20), rng.uniform(1, 100)
        e1 = _ok(run, "elec.pcb_trace_width", [I, dT, 1.0, "external"])
        e2 = _ok(run, "elec.pcb_trace_width", [I, dT, 2.0, "external"])
        i1 = _ok(run, "elec.pcb_trace_width", [I, dT, 1.0, "internal"])
        if None in (e1, e2, i1):
            fails.append(f"{[I, dT]}: error")
            continue
        if not _close(e2["width_mil"] * 2, e1["width_mil"], e1["width_mil"], 2) or e2["area_mil2"] != e1["area_mil2"]:
            fails.append(f"{[I, dT]}: 1 oz {e1} vs 2 oz {e2}")
        if not _close(i1["area_mil2"], e1["area_mil2"] * ratio, i1["area_mil2"], 64):
            fails.append(f"{[I, dT]}: internal/external {i1['area_mil2'] / e1['area_mil2']} vs {ratio}")
        if not _close(e1["width_mm"], e1["width_mil"] * 0.0254, e1["width_mm"]):
            fails.append(f"{[I, dT]}: width_mm {e1}")
        up = _ok(run, "elec.pcb_trace_width", [I * 1.5, dT, 1.0, "external"])
        hot = _ok(run, "elec.pcb_trace_width", [I, dT * 1.5, 1.0, "external"])
        if up is None or hot is None or not (up["area_mil2"] > e1["area_mil2"] > hot["area_mil2"]):
            fails.append(f"{[I, dT]}: monotonicity {e1} {up} {hot}")
    return fails


PROPERTIES = [prop_parallel_equal_and_order, prop_power_triangle, prop_transient_complements,
              prop_damping_boundary, prop_rlc_resonance, prop_awg_roundtrip, prop_e_series_membership,
              prop_trace_scaling]


# --------------------------------------------------------- known defects ----
# (op, args, (kind, engine value), correct value, explanation). Not in CASES.
# Confirmed against the v2.7 release binary. The correct values are the
# expected values computed above (mpmath, 50 digits), all ordinary doubles.
# Causes are described from the observed behaviour only (src/elec_v2.rs was
# deliberately not read).
_NOTE_RL = ("rl_transient when tau = L/R is not a normal double: the result behaves as x = t * (R/L) with R/L "
            "formed first, so R/L under/overflows although x = t R / L is ordinary. R/L = 1e-400 -> x = 0 and a "
            "silent wrong 0.0 for a true 2e-100 (100%); R/L = 1e-310 subnormal -> relative error 3e-15 "
            "(x = 1e-10..1e-20, tolerance 10 ulps); R/L = 1e310 -> x = inf, rise = I and decay = 0.0 for true "
            "x = 3 or 10 (decay 100% wrong, rise 5% and 4.5e-5 relative). "
            "rc_transient with the same magnitudes of RC (1e400, 1e310, 1e-310) is correct, so only the RL "
            "argument order is at fault. Fix: x = (t/L)*R or (t*R)/L, choosing the order that stays in range "
            "(as rc_transient evidently does). Low severity: needs |log10(L/R)| > 307.")
_NOTE_E = ("e_series_nearest decides 'nearest in ratio' by comparing the two logarithms in doubles: for x one ulp "
           "below the geometric mean of two adjacent preferred values (exact ln(x/lower) - ln(upper/x) = -1.8e-17 "
           "and -2.9e-17) the double logarithms are equal and the tie goes to the upper value. x = "
           "5.130302135352264 (E12, between 4.7 and 5.6) gives 5.6, x = 993.9818911831342 (E192, 988 vs 1000 "
           "across the decade) gives 1000. 2 of the 18 one-ulp boundary probes; all other probes, the 7 other "
           "boundaries and every ordinary value are right. Fix: compare x*x with lower*upper exactly (e.g. "
           "with an fma error term or in rationals) instead of the rounded logarithms. Low severity: the "
           "wrong band is one ulp wide.")


def _note(op, args):
    return _NOTE_RL if op == "elec.rl_transient" else _NOTE_E


_ENGINE_WRONG = [   # (op, args, result key or None, engine result)
    ('elec.rl_transient', [2.0, 1e-200, 1e+200, 1e+300, 'rise'], None, ('ok', 0.0)),
    ('elec.rl_transient', [2.0, 1e-10, 1e+300, 1e+300, 'rise'], None, ('ok', 1.999999999899994e-10)),
    ('elec.rl_transient', [2.0, 1e-10, 1e+300, 1e+299, 'rise'], None, ('ok', 1.9999999999899942e-11)),
    ('elec.rl_transient', [2.0, 1e-10, 1e+300, 1e+290, 'rise'], None, ('ok', 1.999999999999994e-20)),
    ('elec.rl_transient', [2.0, 1e+160, 1e-150, 3e-310, 'rise'], None, ('ok', 2.0)),
    ('elec.rl_transient', [2.0, 1e+160, 1e-150, 3e-310, 'decay'], None, ('ok', 0.0)),
    ('elec.rl_transient', [2.0, 1e+160, 1e-150, 1e-309, 'rise'], None, ('ok', 2.0)),
    ('elec.rl_transient', [2.0, 1e+160, 1e-150, 1e-309, 'decay'], None, ('ok', 0.0)),
    ('elec.e_series_nearest', [5.130302135352264, 'E12'], None, ('ok', 5.6)),
    ('elec.e_series_nearest', [993.9818911831342, 'E192'], None, ('ok', 1000.0)),
]

_ALL_CASES = CASES
_wrong = {(op, repr(a), key) for op, a, key, _ in _ENGINE_WRONG}


def _key(case):
    op, a, want, _ = case
    return op, repr(a), next(iter(want)) if isinstance(want, dict) else None


_expected = {_key(c): (c[2][_key(c)[2]] if _key(c)[2] else c[2]) for c in _ALL_CASES}
assert _wrong <= set(_expected), _wrong - set(_expected)
CASES = [c for c in _ALL_CASES if _key(c) not in _wrong]
# Found by this file, fixed in v2.7 and now checked by verify/themes/electrical_v27_fixes.py.
FIXED_IN_V2_7 = [(op, a, eng, _expected[(op, repr(a), key)], (f"[{key}] " if key else "") + _note(op, a))
                 for op, a, key, eng in _ENGINE_WRONG]
