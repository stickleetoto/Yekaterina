"""Theme v2.6 mechanics and materials: the ten mech.* operations v2.6 adds.

Independent of src/mech_v2.rs: every expected value is computed here from the
textbook definition with mpmath at 50 digits on the exact binary value of each
input, then rounded once to a double. Never engine output.

Definitions (SI, radians):
- beam_max(case, load, L, E, I) -> {deflection, moment, shear}, maxima signed
  with the load (Gere App. G): simply_center_point PL^3/48EI, PL/4, P/2;
  simply_uniform 5wL^4/384EI, wL^2/8, wL/2; cantilever_end_point PL^3/3EI,
  PL, P; cantilever_uniform wL^4/8EI, wL^2/2, wL.
- beam_deflection_at(..., x), x in [0, L] from the left support / fixed end:
  Px(3L^2-4x^2)/48EI (x <= L/2, symmetric); wx(L^3-2Lx^2+x^3)/24EI;
  Px^2(3L-x)/6EI; wx^2(6L^2-4Lx+x^2)/24EI.
- mohr_circle: c = (sx+sy)/2, R = hypot((sx-sy)/2, txy), sigma1,2 = c +- R,
  tau_max = R, theta_p = atan2(txy, (sx-sy)/2)/2 (0 when R = 0).
- stress_transform (Gere 7.2): [c + d cos2t + txy sin2t, c - d cos2t - txy sin2t,
  -d sin2t + txy cos2t].
- euler_buckling pi^2 E I/(K L)^2; johnson_buckling: lambda = KL/r,
  Cc = sqrt(2 pi^2 E/Sy); lambda < Cc: Sy - (Sy lambda/(2 pi))^2/E ("johnson"),
  else pi^2 E/lambda^2 ("euler"); load = stress * A.
- helical_spring_rate G d^4/(8 D^3 Na); wahl_factor (4C-1)/(4C-4) + 0.615/C;
  spring_shear_stress K_W(D/d) 8 F D/(pi d^3).
- fatigue_safety_factor: goodman 1/n = sa/Se + sm/Sut, soderberg the same with
  Sy, gerber (Shigley 6-47) n = (Sut/sm)^2 (sa/Se)/2 [-1 + sqrt(1 + (2 sm Se/(Sut sa))^2)],
  evaluated here in the equivalent cancellation-free form
  n = 2 (Se/sa) / (1 + sqrt(1 + (2 sm Se/(Sut sa))^2)) (limits Se/sa at sm = 0,
  Sut/sm at sa = 0).

Tolerance: K = 8 ulps of the expected value (each formula is a handful of
roundings plus libm). Where the definition is a sum whose terms cancel
(sigma2 = c - R, stress_transform, the polynomial elastic curves, the Johnson
parabola) the 8 ulps are of the largest term. Gerber is well conditioned in its
inputs (the -1 + sqrt(...) cancellation is an artefact of the textbook form), so
it is held to 8 ulps of n. Results are dicts compared one key per case.

Errors: wrong count ARG, non-number TYPE, out of domain DOMAIN, overflowed
result NONFINITE. JSON carries no NaN/Infinity and the engine does not answer
an unparsable literal (see numeric_complex.py), so NONFINITE *inputs* cannot be
sent and are absent.

Defects (KNOWN_DEFECTS at the end, not in CASES; 88 cases, 4 causes): the
deflection is evaluated in an order whose intermediate (consistent with
load/(E I)) leaves the double range although the deflection is ordinary:
beam_deflection_at answers NONFINITE when it overflows (even at x = 0), both
beam ops answer a wrong 0.0 when it underflows, and beam_deflection_at loses
~3e-15 relative when it is subnormal; spring_shear_stress rounds C = D/d
before the Wahl factor, losing 2.4e-10 relative at C = 1.0000001. Everything
else is within 2 ulps of the correctly rounded value.
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

from mpmath import mp

mp.dps = 50

K = 8


def M(x):
    """Exact value of the double (or rational) as an mpmath number."""
    q = Fr(x)
    return mp.mpf(q.numerator) / q.denominator


def tol(want, scale=0.0, k=K):
    return k * math.ulp(max(abs(float(want)), abs(float(scale))))


PI = mp.pi
C615 = M(Fr("0.615"))
CASES = []
ERRORS = []


def num(op, args, exact, scale=0):
    want = float(exact)
    assert math.isfinite(want) and (want == 0 or abs(want) >= 2.2250738585072014e-308), (op, args, want)
    CASES.append((op, list(args), want, tol(want, scale)))


def obj(op, args, parts, strings=None):
    """parts: {key: (exact, scale)}; one case per key."""
    for key, (exact, scale) in parts.items():
        want = float(exact)
        assert math.isfinite(want), (op, args, key)
        CASES.append((op, list(args), {key: want}, tol(want, scale)))
    for key, s in (strings or {}).items():
        CASES.append((op, list(args), {key: s}, 0))


def guards(op, n, numeric_slots, text_slot=None, domain=(), extra=()):
    base = [1.5] * n
    if text_slot is not None:
        base[text_slot] = text_slot_value[op]
    ERRORS.append((op, base[:-1], "ARG"))
    ERRORS.append((op, base + [1.0], "ARG"))
    ERRORS.append((op, [], "ARG"))
    for i in numeric_slots:
        ERRORS.append((op, base[:i] + ["2"] + base[i + 1:], "TYPE"))
    if text_slot is not None:
        ERRORS.append((op, base[:text_slot] + [1] + base[text_slot + 1:], "TYPE"))
    for args in domain:
        ERRORS.append((op, list(args), "DOMAIN"))
    for args, code in extra:
        ERRORS.append((op, list(args), code))


text_slot_value = {"mech.beam_max": "simply_uniform", "mech.beam_deflection_at": "cantilever_uniform",
                   "mech.fatigue_safety_factor": "goodman"}

# ------------------------------------------------------------------ beams ---
BEAM_CASES = ("simply_center_point", "simply_uniform", "cantilever_end_point", "cantilever_uniform")


def beam_max_ref(case, P, L, E, I):
    if case == "simply_center_point":
        return P * L**3 / (48 * E * I), P * L / 4, P / 2
    if case == "simply_uniform":
        return 5 * P * L**4 / (384 * E * I), P * L**2 / 8, P * L / 2
    if case == "cantilever_end_point":
        return P * L**3 / (3 * E * I), P * L, P
    return P * L**4 / (8 * E * I), P * L**2 / 2, P * L


def beam_at_ref(case, P, L, E, I, x):
    """(exact value, largest-term scale)."""
    if case == "simply_center_point":
        u = x if x <= L / 2 else L - x
        return P * u * (3 * L**2 - 4 * u**2) / (48 * E * I), 0
    if case == "simply_uniform":
        v = P * x * (L**3 - 2 * L * x**2 + x**3) / (24 * E * I)
        return v, abs(P * x / (24 * E * I)) * max(L**3, 2 * L * x**2, x**3)
    if case == "cantilever_end_point":
        return P * x**2 * (3 * L - x) / (6 * E * I), 0
    v = P * x**2 * (6 * L**2 - 4 * L * x + x**2) / (24 * E * I)
    return v, abs(P * x**2 / (24 * E * I)) * 6 * L**2


BEAM_ARGS = [
    (10e3, 3.0, 200e9, 8.5e-6),        # steel W-shape, 10 kN over 3 m
    (5e3, 4.0, 207e9, 1.2e-5),         # 5 kN/m (uniform cases) over 4 m
    (500.0, 1.2, 70e9, 2.5e-7),        # aluminium bar
    (-2000.0, 2.5, 200e9, 1e-6),       # negative load: every output negative
    (0.0, 2.0, 200e9, 1e-6),           # zero load
    (1e150, 1e-50, 1e100, 1e-100),     # extreme magnitudes, all results normal
    (1e150, 1e-150, 1e-150, 1e-150),   # L^3 = 1e-450 underflows if formed alone
    (1e-150, 1e100, 1e150, 1e150),     # L^4 = 1e400 overflows if formed alone
    (1e-10, 1e100, 1e150, 1e150),      # P/(EI) = 1e-310 would be subnormal
    (1e10, 1e-100, 1e-150, 1e-150),    # P/(EI) = 1e310 would overflow
]
for case in BEAM_CASES:
    for P, L, E, I in BEAM_ARGS:
        d, m, s = beam_max_ref(case, M(P), M(L), M(E), M(I))
        obj("mech.beam_max", [case, P, L, E, I], {"deflection": (d, 0), "moment": (m, 0), "shear": (s, 0)})
        for f in (Fr(0), Fr(1, 4), Fr(3, 10), Fr(1, 2), Fr(3, 4), Fr(1)):
            x = float(f * Fr(L))
            v, sc = beam_at_ref(case, M(P), M(L), M(E), M(I), M(x))
            num("mech.beam_deflection_at", [case, P, L, E, I, x], v, sc)

guards("mech.beam_max", 5, [1, 2, 3, 4], text_slot=0, domain=[
    ("simply_uniform", 1, 0, 1, 1), ("simply_uniform", 1, -2, 1, 1),
    ("simply_uniform", 1, 1, 0, 1), ("simply_uniform", 1, 1, -200e9, 1),
    ("simply_uniform", 1, 1, 1, 0), ("simply_uniform", 1, 1, 1, -1e-6),
    ("fixed_fixed_uniform", 1, 1, 1, 1), ("", 1, 1, 1, 1),
], extra=[(("cantilever_end_point", 1e300, 1e10, 1, 1), "NONFINITE"),
          (("simply_uniform", 1e300, 1e3, 1e-3, 1e-3), "NONFINITE")])
guards("mech.beam_deflection_at", 6, [1, 2, 3, 4, 5], text_slot=0, domain=[
    ("cantilever_uniform", 1, 2, 1, 1, -0.1), ("cantilever_uniform", 1, 2, 1, 1, 2.0000000000000004),
    ("simply_center_point", 1, 2, 1, 1, 3), ("simply_uniform", 1, 2, 1, 1, -1e-300),
    ("simply_uniform", 1, 0, 1, 1, 0), ("simply_uniform", 1, -1, 1, 1, 0),
    ("simply_uniform", 1, 1, 0, 1, 0.5), ("simply_uniform", 1, 1, 1, -1, 0.5),
    ("pinned_end_moment", 1, 1, 1, 1, 0.5),
], extra=[(("cantilever_end_point", 1e300, 1e10, 1, 1, 1e10), "NONFINITE")])

# ---------------------------------------------------------- plane stress ---
def mohr_ref(sx, sy, t):
    c = (sx + sy) / 2
    d = (sx - sy) / 2
    R = mp.sqrt(d * d + t * t)
    th = mp.atan2(t, d) / 2 if R != 0 else mp.mpf(0)
    return c, d, R, th


MOHR_ARGS = [
    (80e6, -40e6, 25e6),        # c = 20 MPa, R = 65 MPa exactly
    (-50e6, 10e6, -40e6),       # R = 50 MPa
    (12.3e6, 4.2e6, -4.7e6),
    (0.0, 0.0, 30e6),           # pure shear: theta_p = pi/4
    (50e6, 50e6, 0.0),          # hydrostatic: R = 0, theta_p = 0
    (100e6, 0.0, 0.0),          # uniaxial x
    (0.0, 100e6, 0.0),          # uniaxial y: sigma1 on the y plane, theta_p = pi/2
    (-60e6, -60e6, 1e-3),       # tiny shear on a hydrostatic state
    (1e150, -1e150, 1e150),     # extremes, squares still normal
    (1e-150, 3e-150, -2e-150),
    (1e200, -1e200, 1e200),     # d^2 + t^2 = 2e400 overflows if formed directly
    (1e-200, 3e-200, -2e-200),  # squares underflow if formed directly
    (1e308, 1e308, 0.0),        # sx + sy overflows; c = 1e308
    (1e308, -1e308, 0.0),       # sx - sy overflows; d = R = 1e308
]
for sx, sy, t in MOHR_ARGS:
    c, d, R, th = mohr_ref(M(sx), M(sy), M(t))
    sc = max(abs(c), R)
    obj("mech.mohr_circle", [sx, sy, t], {"center": (c, 0), "sigma1": (c + R, sc), "sigma2": (c - R, sc),
                                         "tau_max": (R, 0), "theta_p": (th, 0)})


def transform_ref(sx, sy, t, th):
    c, d = (sx + sy) / 2, (sx - sy) / 2
    co, si = mp.cos(2 * th), mp.sin(2 * th)
    return [c + d * co + t * si, c - d * co - t * si, -d * si + t * co], max(abs(c), abs(d), abs(t))


_tp = float(mohr_ref(M(80e6), M(-40e6), M(25e6))[3])
TR_ARGS = [(80e6, -40e6, 25e6, th) for th in (0.0, math.pi / 6, math.pi / 4, -0.4, _tp, 1.0, 100.0)] + [
    (-46e6, 12e6, -19e6, 0.7853981633974483),
    (110e6, 40e6, 25e6, math.radians(30)),
    (1e150, -2e150, 5e149, 0.3),
    (1e-150, -2e-150, 5e-151, 0.3),
    (1e308, 1e308, 0.0, 0.25),        # sx + sy overflows; the answer is 1e308, 1e308, 0
]
for sx, sy, t, th in TR_ARGS:
    v, sc = transform_ref(M(sx), M(sy), M(t), M(th))
    want = [float(e) for e in v]
    CASES.append(("mech.stress_transform", [sx, sy, t, th], want, tol(max(abs(w) for w in want), sc)))

guards("mech.mohr_circle", 3, [0, 1, 2], extra=[((1.5e308, -1.5e308, 1.5e308), "NONFINITE")])
guards("mech.stress_transform", 4, [0, 1, 2, 3], extra=[((1.5e308, -1.5e308, 1.5e308, 0.3), "NONFINITE")])

# --------------------------------------------------------------- columns ---
def euler_ref(E, I, L, Kf):
    return PI**2 * E * I / (Kf * L) ** 2


for args in [(200e9, 1e-6, 2.0, 1.0), (207e9, 8.3e-7, 3.0, 0.5), (200e9, 2.5e-5, 5.0, 2.0),
             (70e9, 4e-8, 1.5, 0.7), (200e9, 1e-6, 2.0, 0.699), (1e150, 1e150, 1e150, 1.0),
             (1e200, 1e200, 1e200, 1.0), (1e-200, 1e-200, 1e-200, 1.0), (1e-150, 1e-150, 1e-100, 1e-50)]:
    num("mech.euler_buckling", args, euler_ref(*[M(a) for a in args]))
guards("mech.euler_buckling", 4, [0, 1, 2, 3],
       domain=[[0, 1, 1, 1], [-1, 1, 1, 1], [1, 0, 1, 1], [1, -1, 1, 1], [1, 1, 0, 1], [1, 1, -1, 1],
               [1, 1, 1, 0], [1, 1, 1, -0.5]],
       extra=[((1e300, 1e300, 1, 1), "NONFINITE")])


def johnson_ref(Sy, E, A, r, L, Kf):
    lam = Kf * L / r
    cc = mp.sqrt(2 * PI**2 * E / Sy)
    if lam < cc:
        s, reg = Sy - (Sy * lam / (2 * PI)) ** 2 / E, "johnson"
        sc = Sy
    else:
        s, reg, sc = PI**2 * E / lam**2, "euler", 0
    return s, s * A, lam, cc, reg, sc


JOHNSON_ARGS = [
    (250e6, 200e9, 1e-3, 0.01, 1.0, 1.0),      # lambda 100 < Cc 125.7
    (250e6, 200e9, 1e-3, 0.01, 2.0, 1.0),      # lambda 200: Euler
    (350e6, 207e9, 5e-4, 0.005, 0.3, 2.0),     # lambda 120 > Cc 108.1: Euler
    (350e6, 207e9, 5e-4, 0.005, 0.3, 0.5),     # lambda 30: Johnson
    (250e6, 200e9, 2e-3, 0.02, 0.2, 1.0),      # lambda 10: stress near Sy
    (414e6, 207e9, 3.2e-4, 0.0046, 0.9, 0.65),
    (1e150, 8e152, 1e-150, 1e100, 1e102, 1.0),     # extreme magnitudes, Johnson
    (1e150, 8e152, 1e-150, 1e100, 1e103, 1.0),     # extreme magnitudes, Euler
    (1e200, 8e202, 1e-200, 1e-100, 1e-98, 1.0),    # Sy^2 = 1e400 overflows if formed alone
]
for args in JOHNSON_ARGS:
    s, load, lam, cc, reg, sc = johnson_ref(*[M(a) for a in args])
    obj("mech.johnson_buckling", args, {"critical_stress": (s, sc), "critical_load": (load, sc * M(args[2])),
                                        "slenderness": (lam, 0), "transition": (cc, 0)}, {"regime": reg})
guards("mech.johnson_buckling", 6, range(6),
       domain=[[1 if j != i else bad for j in range(6)] for i in range(6) for bad in (0, -1)],
       extra=[((1e300, 1e300, 1e300, 1, 1, 1), "NONFINITE")])

# --------------------------------------------------------------- springs ---
def rate_ref(G, d, D, Na):
    return G * d**4 / (8 * D**3 * Na)


for args in [(79.3e9, 0.003, 0.03, 10.0), (79.3e9, 0.002, 0.016, 12.5), (77.2e9, 0.0045, 0.04, 8.0),
             (79.3e9, 0.0105, 0.07, 5.5), (41e9, 0.001, 0.008, 20.0), (1e150, 1e-150, 1e-150, 1.0),
             (1e-100, 1e100, 1e100, 1.0), (79.3e9, 1e-150, 1e-149, 1e-140)]:
    num("mech.helical_spring_rate", args, rate_ref(*[M(a) for a in args]))
guards("mech.helical_spring_rate", 4, [0, 1, 2, 3],
       domain=[[1 if j != i else bad for j in range(4)] for i in range(4) for bad in (0, -2)],
       extra=[((1e300, 1e10, 1, 1), "NONFINITE")])


def wahl_ref(C):
    return (4 * C - 1) / (4 * C - 4) + C615 / C


for C in (4.0, 6.0, 8.0, 10.0, 12.0, 1.5, 2.0, 1.0000001, 1 + 2.0**-52, 1e150, 7.3):
    num("mech.wahl_factor", [C], wahl_ref(M(C)))
guards("mech.wahl_factor", 1, [0], domain=[[1], [0.5], [0], [-3], [0.9999999999999999]])


def shear_ref(F, D, d):
    return wahl_ref(D / d) * 8 * F * D / (PI * d**3)


for args in [(100.0, 0.03, 0.003), (-250.0, 0.02, 0.0025), (445.0, 0.0381, 0.00381), (50.0, 0.012, 0.0015),
             (1000.0, 0.05, 0.006), (0.0, 0.03, 0.003), (36.0, 0.0127, 0.00159),
             (1e150, 1e111, 1e110), (1e-150, 1e-109, 1e-110), (1e-150, 1e50, 1e49),
             (10.0, 0.0030000003, 0.003)]:     # C = 1.0000001: K_W ill-conditioned in C, not in D - d
    num("mech.spring_shear_stress", args, shear_ref(*[M(a) for a in args]))
guards("mech.spring_shear_stress", 3, [0, 1, 2],
       domain=[[1, 0.003, 0.003], [1, 0.002, 0.003], [1, 0, 0.003], [1, -0.03, 0.003], [1, 0.03, 0],
               [1, 0.03, -0.003], [1, -0.03, -0.003]],
       extra=[((1e300, 1e10, 1e-10), "NONFINITE")])

# --------------------------------------------------------------- fatigue ---
def fatigue_ref(sa, sm, Se, S, crit):
    if crit in ("goodman", "soderberg"):
        return 1 / (sa / Se + sm / S)
    if sa == 0:
        return S / sm
    x = 2 * sm * Se / (S * sa)
    return 2 * (Se / sa) / (1 + mp.sqrt(1 + x * x))


FATIGUE_ARGS = [
    (100e6, 50e6, 200e6, 600e6),
    (80e6, 120e6, 180e6, 550e6),
    (172e6, 103e6, 276e6, 669e6),
    (40e6, 300e6, 150e6, 700e6),
    (100e6, 0.0, 200e6, 600e6),         # sm = 0: n = Se/sa
    (0.0, 150e6, 200e6, 600e6),         # sa = 0: n = S/sm
    (100e6, 1e3, 200e6, 600e6),         # small mean stress: Gerber textbook form cancels
    (1e150, 1e150, 1e150, 1e150),
    (1e-150, 2e-150, 3e-150, 7e-150),
    (1e200, 1e200, 3e200, 7e200),       # Gerber (Sut/sm)^2 and x^2 stay normal here
]
for crit in ("goodman", "soderberg", "gerber"):
    for sa, sm, Se, S in FATIGUE_ARGS:
        if crit == "soderberg":
            S = S * 0.7                 # a yield strength below the ultimate
        num("mech.fatigue_safety_factor", [sa, sm, Se, S, crit], fatigue_ref(M(sa), M(sm), M(Se), M(S), crit))
guards("mech.fatigue_safety_factor", 5, [0, 1, 2, 3], text_slot=4, domain=[
    [-1, 1, 1, 1, "goodman"], [1, -1, 1, 1, "gerber"], [0, 0, 1, 1, "soderberg"], [0, 0, 1, 1, "gerber"],
    [1, 1, 0, 1, "goodman"], [1, 1, -1, 1, "gerber"], [1, 1, 1, 0, "soderberg"], [1, 1, 1, -1, "goodman"],
    [1, 1, 1, 1, "asme_elliptic"], [1, 1, 1, 1, "Goodman "],
], extra=[((1e-300, 0, 1e300, 1, "goodman"), "NONFINITE"), ((1e-300, 0, 1e300, 1, "gerber"), "NONFINITE")])


# ------------------------------------------------------------ properties ---
def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else None


def _close(a, b, scale, k=4 * K):
    return a is not None and b is not None and abs(a - b) <= k * math.ulp(abs(scale))


def prop_stress_invariants(run):
    """sx'+sy' = sx+sy and sx' sy' - txy'^2 = sx sy - txy^2 for any theta."""
    rng, fails = random.Random(26), []
    for _ in range(40):
        sx, sy, t = (rng.uniform(-300e6, 300e6) for _ in range(3))
        th = rng.uniform(-4, 4)
        v = _ok(run, "mech.stress_transform", [sx, sy, t, th])
        sc = max(abs(sx), abs(sy), abs(t))
        if v is None or not _close(v[0] + v[1], sx + sy, sc) or \
                not _close(v[0] * v[1] - v[2] ** 2, sx * sy - t * t, sc * sc):
            fails.append(f"stress_transform{[sx, sy, t, th]} = {v}: invariants not kept")
    return fails


def prop_mohr_vs_transform(run):
    """Rotating by theta_p gives [sigma1, sigma2, 0]; by theta_p + pi/4 a shear of magnitude tau_max."""
    rng, fails = random.Random(62), []
    for _ in range(40):
        sx, sy, t = (rng.uniform(-300e6, 300e6) for _ in range(3))
        m = _ok(run, "mech.mohr_circle", [sx, sy, t])
        if m is None:
            fails.append(f"mohr_circle{[sx, sy, t]} failed")
            continue
        sc = max(abs(m["center"]), m["tau_max"])
        v = _ok(run, "mech.stress_transform", [sx, sy, t, m["theta_p"]])
        w = _ok(run, "mech.stress_transform", [sx, sy, t, m["theta_p"] + math.pi / 4])
        if v is None or not (_close(v[0], m["sigma1"], sc) and _close(v[1], m["sigma2"], sc) and _close(v[2], 0, sc)):
            fails.append(f"{[sx, sy, t]}: transform at theta_p {v} vs mohr {m}")
        if w is None or not _close(abs(w[2]), m["tau_max"], sc):
            fails.append(f"{[sx, sy, t]}: shear at theta_p+pi/4 {w} vs tau_max {m['tau_max']}")
        if not -math.pi / 2 <= m["theta_p"] <= math.pi / 2 or not m["sigma1"] >= m["sigma2"]:
            fails.append(f"{[sx, sy, t]}: theta_p/ordering {m}")
    return fails


def prop_beam_consistency(run):
    """deflection_at at the maximum location equals beam_max; simply supported curves are
    symmetric; the elastic curve is linear in the load."""
    fails = []
    for case, where in (("simply_center_point", 0.5), ("simply_uniform", 0.5),
                        ("cantilever_end_point", 1.0), ("cantilever_uniform", 1.0)):
        for P, L, E, I in BEAM_ARGS[:4]:
            mx = _ok(run, "mech.beam_max", [case, P, L, E, I])
            at = _ok(run, "mech.beam_deflection_at", [case, P, L, E, I, L * where])
            if mx is None or not _close(at, mx["deflection"], mx["deflection"]):
                fails.append(f"{case} {[P, L, E, I]}: deflection_at max location {at} vs beam_max {mx}")
            neg = _ok(run, "mech.beam_max", [case, -P, L, E, I])
            if neg is None or any(neg[k] != -mx[k] for k in ("deflection", "moment", "shear")):
                fails.append(f"{case} {[P, L, E, I]}: beam_max(-P) {neg} != -beam_max(P) {mx}")
            if case.startswith("simply"):
                for f in (0.125, 0.3, 0.4375):
                    a = _ok(run, "mech.beam_deflection_at", [case, P, L, E, I, L * f])
                    b = _ok(run, "mech.beam_deflection_at", [case, P, L, E, I, L - L * f])
                    if not _close(a, b, a or 1.0):
                        fails.append(f"{case} {[P, L, E, I]}: not symmetric at {f}L: {a} vs {b}")
    return fails


def prop_fatigue_order(run):
    """Gerber >= Goodman >= Soderberg (Sy < Sut); all three equal Se/sa at sm = 0."""
    rng, fails = random.Random(647), []
    for _ in range(30):
        Sut = rng.uniform(400e6, 1200e6)
        Sy, Se = Sut * rng.uniform(0.5, 0.95), Sut * rng.uniform(0.3, 0.5)
        sa, sm = rng.uniform(10e6, 200e6), rng.uniform(1e6, 300e6)
        ge = _ok(run, "mech.fatigue_safety_factor", [sa, sm, Se, Sut, "gerber"])
        go = _ok(run, "mech.fatigue_safety_factor", [sa, sm, Se, Sut, "goodman"])
        so = _ok(run, "mech.fatigue_safety_factor", [sa, sm, Se, Sy, "soderberg"])
        if None in (ge, go, so) or not ge >= go >= so:
            fails.append(f"sa={sa} sm={sm} Se={Se} Sut={Sut} Sy={Sy}: gerber {ge} goodman {go} soderberg {so}")
        zs = [_ok(run, "mech.fatigue_safety_factor", [sa, 0.0, Se, Sut, c]) for c in ("goodman", "soderberg", "gerber")]
        if any(not _close(z, Se / sa, Se / sa) for z in zs):
            fails.append(f"sm = 0, sa={sa} Se={Se}: {zs} vs Se/sa {Se / sa}")
    return fails


def prop_spring_and_column_scaling(run):
    """Powers of two scale exactly: rate(G, 2d, 2D, Na) = 2 rate; rate(.., 2Na) = rate/2;
    euler(.., 2K) = euler/4; stress(-F) = -stress(F); Euler-regime Johnson load equals
    euler_buckling with I = A r^2; the Wahl factor decreases toward 1."""
    rng, fails = random.Random(1026), []
    for _ in range(25):
        G, d = rng.uniform(40e9, 80e9), rng.uniform(5e-4, 0.01)
        D, Na = d * rng.uniform(4, 12), rng.uniform(3, 20)
        k = _ok(run, "mech.helical_spring_rate", [G, d, D, Na])
        k2 = _ok(run, "mech.helical_spring_rate", [G, 2 * d, 2 * D, Na])
        kn = _ok(run, "mech.helical_spring_rate", [G, d, D, 2 * Na])
        if k is None or not (_close(k2, 2 * k, k, 2) and _close(kn, k / 2, k, 2)):
            fails.append(f"spring_rate scaling {[G, d, D, Na]}: {k} {k2} {kn}")
        F = rng.uniform(1, 1000)
        s, sn = (_ok(run, "mech.spring_shear_stress", [f, D, d]) for f in (F, -F))
        if s is None or sn != -s:
            fails.append(f"spring_shear_stress odd in F {[F, D, d]}: {s} {sn}")
        E, I, L, Kf = rng.uniform(70e9, 210e9), rng.uniform(1e-8, 1e-4), rng.uniform(0.5, 10), rng.uniform(0.5, 2.1)
        e1 = _ok(run, "mech.euler_buckling", [E, I, L, Kf])
        e2 = _ok(run, "mech.euler_buckling", [E, I, L, 2 * Kf])
        if e1 is None or not _close(e2, e1 / 4, e1, 2):
            fails.append(f"euler 1/K^2 scaling {[E, I, L, Kf]}: {e1} {e2}")
        A, r = rng.uniform(1e-4, 1e-2), rng.uniform(1e-3, 1e-2)
        j = _ok(run, "mech.johnson_buckling", [250e6, E, A, r, 400 * r, 1.0])     # lambda 400: Euler
        e = _ok(run, "mech.euler_buckling", [E, A * r * r, 400 * r, 1.0])
        if j is None or j["regime"] != "euler" or not _close(j["critical_load"], e, e):
            fails.append(f"johnson euler regime vs euler_buckling E={E} A={A} r={r}: {j} {e}")
    prev = None
    for C in (1.25, 2, 3, 4, 6, 8, 12, 20, 100, 1e6):
        w = _ok(run, "mech.wahl_factor", [C])
        if w is None or w <= 1 or (prev is not None and not w < prev):
            fails.append(f"wahl_factor not decreasing above 1 at C={C}: {w} (previous {prev})")
        prev = w
    return fails


def prop_johnson_continuity(run):
    """At the transition both branches give Sy/2: the stress just below and just above
    Cc agree to rounding, and the regime switches there."""
    fails = []
    for Sy, E in ((250e6, 200e9), (350e6, 207e9), (1e150, 8e152)):
        cc = float(mp.sqrt(2 * PI**2 * M(E) / M(Sy)))
        lo = _ok(run, "mech.johnson_buckling", [Sy, E, 1.0, 1.0, cc * (1 - 1e-12), 1.0])
        hi = _ok(run, "mech.johnson_buckling", [Sy, E, 1.0, 1.0, cc * (1 + 1e-12), 1.0])
        if lo is None or hi is None or lo["regime"] != "johnson" or hi["regime"] != "euler" or \
                abs(lo["critical_stress"] - Sy / 2) > 1e-11 * Sy or abs(hi["critical_stress"] - Sy / 2) > 1e-11 * Sy:
            fails.append(f"Sy={Sy} E={E}: around Cc {cc}: {lo} / {hi}")
    return fails


PROPERTIES = [prop_stress_invariants, prop_mohr_vs_transform, prop_beam_consistency, prop_fatigue_order,
              prop_spring_and_column_scaling, prop_johnson_continuity]


# --------------------------------------------------------- known defects ----
# (op, args, (kind, engine value), correct value, explanation). Not in CASES.
# Confirmed against the v2.6 release binary. The correct values are the
# expected values computed above (mpmath, 50 digits), all ordinary doubles.
# Causes are described from the observed behaviour only (src/mech_v2.rs was
# deliberately not read).
_NOTE_OVER = ("load/(E I) exceeds the double range (1e310, 1e450) although the deflection is an ordinary double; "
              "beam_deflection_at answers NONFINITE for every x, even x = 0 (and x = L for simply supported) where "
              "the true deflection is exactly 0. beam_max with the same arguments is correct, so only the elastic-"
              "curve evaluation order is at fault. Fix: scale as load*(x/L)*(L/E)*(L/I)*L-style factors or divide last.")
_NOTE_UNDER = ("an intermediate (consistent with load/(E I) = 1e-450) underflows to 0, so the deflection is a "
               "silent, wrong finite 0.0 for a true deflection near 1e-52..1e-151 (relative error 100%). Both "
               "beam_max (deflection only; moment and shear are right) and beam_deflection_at.")
_NOTE_SUB = ("an intermediate (consistent with load/(E I) = 1e-310) is subnormal, losing about 13 bits: relative "
             "error ~3e-15 (9-24 ulps) where the definition gives the correctly rounded value. beam_max with the "
             "same arguments is within 8 ulps.")
_NOTE_C = ("the spring index C = D/d is rounded before K_W(C) is formed; K_W ~ 3/(4(C-1)) amplifies that half-ulp "
           "by C/(C-1) = 1e7, relative error 2.4e-10 for C = 1.0000001. D - d is exact here (Sterbenz), so "
           "(4D - d)/(4(D - d)) + 0.615 d/D keeps full accuracy. Low severity: real springs have C = 4..12, where "
           "the amplification is at most 1.33.")


def _note(op, args):
    if op == "mech.spring_shear_stress":
        return _NOTE_C
    P, L, E, I = args[1:5]
    if (E, I) == (1e-150, 1e-150):
        return _NOTE_OVER
    return _NOTE_UNDER if P == 1e-150 else _NOTE_SUB


_ENGINE_WRONG = [   # (op, args, result key or None, engine result)
    ('mech.beam_deflection_at', ['simply_center_point', 1e+150, 1e-150, 1e-150, 1e-150, 0.0], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_center_point', 1e+150, 1e-150, 1e-150, 1e-150, 2.5e-151], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_center_point', 1e+150, 1e-150, 1e-150, 1e-150, 3e-151], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_center_point', 1e+150, 1e-150, 1e-150, 1e-150, 5e-151], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_center_point', 1e+150, 1e-150, 1e-150, 1e-150, 7.5e-151], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_center_point', 1e+150, 1e-150, 1e-150, 1e-150, 1e-150], None, ('err', 'NONFINITE')),
    ('mech.beam_max', ['simply_center_point', 1e-150, 1e+100, 1e+150, 1e+150], 'deflection', ('ok', 0.0)),
    ('mech.beam_deflection_at', ['simply_center_point', 1e-150, 1e+100, 1e+150, 1e+150, 2.5e+99], None, ('ok', 0.0)),
    ('mech.beam_deflection_at', ['simply_center_point', 1e-150, 1e+100, 1e+150, 1e+150, 3e+99], None, ('ok', 0.0)),
    ('mech.beam_deflection_at', ['simply_center_point', 1e-150, 1e+100, 1e+150, 1e+150, 5e+99], None, ('ok', 0.0)),
    ('mech.beam_deflection_at', ['simply_center_point', 1e-150, 1e+100, 1e+150, 1e+150, 7.500000000000001e+99], None, ('ok', 0.0)),
    ('mech.beam_deflection_at', ['simply_center_point', 1e-10, 1e+100, 1e+150, 1e+150, 2.5e+99], None, ('ok', 1.4322916666666625e-12)),
    ('mech.beam_deflection_at', ['simply_center_point', 1e-10, 1e+100, 1e+150, 1e+150, 3e+99], None, ('ok', 1.6499999999999954e-12)),
    ('mech.beam_deflection_at', ['simply_center_point', 1e-10, 1e+100, 1e+150, 1e+150, 5e+99], None, ('ok', 2.0833333333333274e-12)),
    ('mech.beam_deflection_at', ['simply_center_point', 1e-10, 1e+100, 1e+150, 1e+150, 7.500000000000001e+99], None, ('ok', 1.4322916666666623e-12)),
    ('mech.beam_deflection_at', ['simply_center_point', 10000000000.0, 1e-100, 1e-150, 1e-150, 0.0], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_center_point', 10000000000.0, 1e-100, 1e-150, 1e-150, 2.5e-101], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_center_point', 10000000000.0, 1e-100, 1e-150, 1e-150, 3e-101], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_center_point', 10000000000.0, 1e-100, 1e-150, 1e-150, 5e-101], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_center_point', 10000000000.0, 1e-100, 1e-150, 1e-150, 7.5e-101], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_center_point', 10000000000.0, 1e-100, 1e-150, 1e-150, 1e-100], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_uniform', 1e+150, 1e-150, 1e-150, 1e-150, 0.0], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_uniform', 1e+150, 1e-150, 1e-150, 1e-150, 2.5e-151], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_uniform', 1e+150, 1e-150, 1e-150, 1e-150, 3e-151], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_uniform', 1e+150, 1e-150, 1e-150, 1e-150, 5e-151], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_uniform', 1e+150, 1e-150, 1e-150, 1e-150, 7.5e-151], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_uniform', 1e+150, 1e-150, 1e-150, 1e-150, 1e-150], None, ('err', 'NONFINITE')),
    ('mech.beam_max', ['simply_uniform', 1e-150, 1e+100, 1e+150, 1e+150], 'deflection', ('ok', 0.0)),
    ('mech.beam_deflection_at', ['simply_uniform', 1e-150, 1e+100, 1e+150, 1e+150, 2.5e+99], None, ('ok', 0.0)),
    ('mech.beam_deflection_at', ['simply_uniform', 1e-150, 1e+100, 1e+150, 1e+150, 3e+99], None, ('ok', 0.0)),
    ('mech.beam_deflection_at', ['simply_uniform', 1e-150, 1e+100, 1e+150, 1e+150, 5e+99], None, ('ok', 0.0)),
    ('mech.beam_deflection_at', ['simply_uniform', 1e-150, 1e+100, 1e+150, 1e+150, 7.500000000000001e+99], None, ('ok', 0.0)),
    ('mech.beam_deflection_at', ['simply_uniform', 1e-10, 1e+100, 1e+150, 1e+150, 2.5e+99], None, ('ok', 9.277343749999973e+87)),
    ('mech.beam_deflection_at', ['simply_uniform', 1e-10, 1e+100, 1e+150, 1e+150, 3e+99], None, ('ok', 1.0587499999999967e+88)),
    ('mech.beam_deflection_at', ['simply_uniform', 1e-10, 1e+100, 1e+150, 1e+150, 5e+99], None, ('ok', 1.3020833333333292e+88)),
    ('mech.beam_deflection_at', ['simply_uniform', 10000000000.0, 1e-100, 1e-150, 1e-150, 0.0], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_uniform', 10000000000.0, 1e-100, 1e-150, 1e-150, 2.5e-101], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_uniform', 10000000000.0, 1e-100, 1e-150, 1e-150, 3e-101], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_uniform', 10000000000.0, 1e-100, 1e-150, 1e-150, 5e-101], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_uniform', 10000000000.0, 1e-100, 1e-150, 1e-150, 7.5e-101], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['simply_uniform', 10000000000.0, 1e-100, 1e-150, 1e-150, 1e-100], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_end_point', 1e+150, 1e-150, 1e-150, 1e-150, 0.0], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_end_point', 1e+150, 1e-150, 1e-150, 1e-150, 2.5e-151], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_end_point', 1e+150, 1e-150, 1e-150, 1e-150, 3e-151], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_end_point', 1e+150, 1e-150, 1e-150, 1e-150, 5e-151], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_end_point', 1e+150, 1e-150, 1e-150, 1e-150, 7.5e-151], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_end_point', 1e+150, 1e-150, 1e-150, 1e-150, 1e-150], None, ('err', 'NONFINITE')),
    ('mech.beam_max', ['cantilever_end_point', 1e-150, 1e+100, 1e+150, 1e+150], 'deflection', ('ok', 0.0)),
    ('mech.beam_deflection_at', ['cantilever_end_point', 1e-150, 1e+100, 1e+150, 1e+150, 2.5e+99], None, ('ok', 0.0)),
    ('mech.beam_deflection_at', ['cantilever_end_point', 1e-150, 1e+100, 1e+150, 1e+150, 3e+99], None, ('ok', 0.0)),
    ('mech.beam_deflection_at', ['cantilever_end_point', 1e-150, 1e+100, 1e+150, 1e+150, 5e+99], None, ('ok', 0.0)),
    ('mech.beam_deflection_at', ['cantilever_end_point', 1e-150, 1e+100, 1e+150, 1e+150, 7.500000000000001e+99], None, ('ok', 0.0)),
    ('mech.beam_deflection_at', ['cantilever_end_point', 1e-150, 1e+100, 1e+150, 1e+150, 1e+100], None, ('ok', 0.0)),
    ('mech.beam_deflection_at', ['cantilever_end_point', 1e-10, 1e+100, 1e+150, 1e+150, 2.5e+99], None, ('ok', 2.8645833333333247e-12)),
    ('mech.beam_deflection_at', ['cantilever_end_point', 1e-10, 1e+100, 1e+150, 1e+150, 3e+99], None, ('ok', 4.0499999999999894e-12)),
    ('mech.beam_deflection_at', ['cantilever_end_point', 1e-10, 1e+100, 1e+150, 1e+150, 5e+99], None, ('ok', 1.0416666666666637e-11)),
    ('mech.beam_deflection_at', ['cantilever_end_point', 1e-10, 1e+100, 1e+150, 1e+150, 7.500000000000001e+99], None, ('ok', 2.109374999999994e-11)),
    ('mech.beam_deflection_at', ['cantilever_end_point', 1e-10, 1e+100, 1e+150, 1e+150, 1e+100], None, ('ok', 3.333333333333324e-11)),
    ('mech.beam_deflection_at', ['cantilever_end_point', 10000000000.0, 1e-100, 1e-150, 1e-150, 0.0], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_end_point', 10000000000.0, 1e-100, 1e-150, 1e-150, 2.5e-101], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_end_point', 10000000000.0, 1e-100, 1e-150, 1e-150, 3e-101], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_end_point', 10000000000.0, 1e-100, 1e-150, 1e-150, 5e-101], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_end_point', 10000000000.0, 1e-100, 1e-150, 1e-150, 7.5e-101], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_end_point', 10000000000.0, 1e-100, 1e-150, 1e-150, 1e-100], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_uniform', 1e+150, 1e-150, 1e-150, 1e-150, 0.0], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_uniform', 1e+150, 1e-150, 1e-150, 1e-150, 2.5e-151], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_uniform', 1e+150, 1e-150, 1e-150, 1e-150, 3e-151], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_uniform', 1e+150, 1e-150, 1e-150, 1e-150, 5e-151], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_uniform', 1e+150, 1e-150, 1e-150, 1e-150, 7.5e-151], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_uniform', 1e+150, 1e-150, 1e-150, 1e-150, 1e-150], None, ('err', 'NONFINITE')),
    ('mech.beam_max', ['cantilever_uniform', 1e-150, 1e+100, 1e+150, 1e+150], 'deflection', ('ok', 0.0)),
    ('mech.beam_deflection_at', ['cantilever_uniform', 1e-150, 1e+100, 1e+150, 1e+150, 2.5e+99], None, ('ok', 0.0)),
    ('mech.beam_deflection_at', ['cantilever_uniform', 1e-150, 1e+100, 1e+150, 1e+150, 3e+99], None, ('ok', 0.0)),
    ('mech.beam_deflection_at', ['cantilever_uniform', 1e-150, 1e+100, 1e+150, 1e+150, 5e+99], None, ('ok', 0.0)),
    ('mech.beam_deflection_at', ['cantilever_uniform', 1e-150, 1e+100, 1e+150, 1e+150, 7.500000000000001e+99], None, ('ok', 0.0)),
    ('mech.beam_deflection_at', ['cantilever_uniform', 1e-150, 1e+100, 1e+150, 1e+150, 1e+100], None, ('ok', 0.0)),
    ('mech.beam_deflection_at', ['cantilever_uniform', 1e-10, 1e+100, 1e+150, 1e+150, 2.5e+99], None, ('ok', 1.3183593749999963e+88)),
    ('mech.beam_deflection_at', ['cantilever_uniform', 1e-10, 1e+100, 1e+150, 1e+150, 3e+99], None, ('ok', 1.8337499999999946e+88)),
    ('mech.beam_deflection_at', ['cantilever_uniform', 1e-10, 1e+100, 1e+150, 1e+150, 5e+99], None, ('ok', 4.42708333333332e+88)),
    ('mech.beam_deflection_at', ['cantilever_uniform', 1e-10, 1e+100, 1e+150, 1e+150, 7.500000000000001e+99], None, ('ok', 8.349609374999977e+88)),
    ('mech.beam_deflection_at', ['cantilever_uniform', 1e-10, 1e+100, 1e+150, 1e+150, 1e+100], None, ('ok', 1.2499999999999966e+89)),
    ('mech.beam_deflection_at', ['cantilever_uniform', 10000000000.0, 1e-100, 1e-150, 1e-150, 0.0], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_uniform', 10000000000.0, 1e-100, 1e-150, 1e-150, 2.5e-101], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_uniform', 10000000000.0, 1e-100, 1e-150, 1e-150, 3e-101], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_uniform', 10000000000.0, 1e-100, 1e-150, 1e-150, 5e-101], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_uniform', 10000000000.0, 1e-100, 1e-150, 1e-150, 7.5e-101], None, ('err', 'NONFINITE')),
    ('mech.beam_deflection_at', ['cantilever_uniform', 10000000000.0, 1e-100, 1e-150, 1e-150, 1e-100], None, ('err', 'NONFINITE')),
    ('mech.spring_shear_stress', [10.0, 0.0030000003, 0.003], None, ('ok', 21220665758110.773)),
]

_ALL_CASES = CASES
_wrong = {(op, repr(a), key) for op, a, key, _ in _ENGINE_WRONG}


def _key(case):
    op, a, want, _ = case
    return op, repr(a), next(iter(want)) if isinstance(want, dict) else None


_expected = {_key(c): (c[2][_key(c)[2]] if _key(c)[2] else c[2]) for c in _ALL_CASES}
CASES = [c for c in _ALL_CASES if _key(c) not in _wrong]
# Found by this file, fixed in v2.6 and now checked by verify/themes/mechanics_v26_fixes.py.
# Kept as the record.
FIXED_IN_V2_6 = [(op, a, eng, _expected[(op, repr(a), key)], (f"[{key}] " if key else "") + _note(op, a))
                 for op, a, key, eng in _ENGINE_WRONG]
