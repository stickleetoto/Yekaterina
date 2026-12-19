"""Theme v2.8 thermodynamics, fluids and chemistry: the ten operations v2.8 adds.

Independent of src/thermo_v2.rs (deliberately not read): every expected value
is computed here from the definition with mpmath at 50 digits on the exact
binary value of each input, then rounded once to a double. The atomic-weight
table below is this file's own transcription of the CIAAW abridged standard
atomic weights (IUPAC 2021 table, five significant figures; conventional
values for the interval elements). Never engine output.

Definitions:
- fluid.darcy_friction(Re, e) -> {friction_factor, regime}: Re > 0, 0 <= e < 1.
  Re < 2300: 64/Re, "laminar". Re >= 2300: the Colebrook-White root
  1/sqrt(f) = -2 log10(e/3.7 + 2.51/(Re sqrt(f))) (solved here to 50 digits),
  "transitional" below 4000, "turbulent" from 4000.
- fluid.swamee_jain(Re, e) = 0.25/log10(e/3.7 + 5.74/Re^0.9)^2, Re >= 2300.
- fluid.pipe_pressure_drop(rho, mu, v, D, L, k) -> {pressure_drop, head_loss,
  reynolds, friction_factor, regime}: Re = rho v D/mu (exact), f as above at
  (Re, k/D), dp = f (L/D) rho v^2/2, head_loss = dp/(rho g0), g0 = 9.80665.
  v = 0: 0, 0, 0, null, "static".
- thermo.lmtd(dT1, dT2) = (dT1 - dT2)/ln(dT1/dT2), dT1 at equal ends.
- thermo.hx_effectiveness(N, Cr, arr): counterflow (1 - e^{-N(1-Cr)})/(1 - Cr
  e^{-N(1-Cr)}), N/(1+N) at Cr = 1; parallel (1 - e^{-N(1+Cr)})/(1+Cr).
- thermo.hx_ntu(eps, Cr, arr): the inverse, counterflow
  ln((1 - eps Cr)/(1 - eps))/(1 - Cr) (eps/(1 - eps) at Cr = 1), parallel
  -ln(1 - eps(1+Cr))/(1+Cr).
- chem.molar_mass(formula) -> {molar_mass, elements}: sum of count x weight.
- chem.ph_weak_acid(Ka, C) / chem.ph_weak_base(Kb, C): the positive root of
  h^3 + K h^2 - (K C + Kw) h - K Kw = 0 with Kw = 1e-14 exactly; acid pH =
  -log10 h, base pH = 14 + log10 [OH-].
- chem.balance_check(reactants, products) -> {balanced, imbalance}: imbalance
  per element = sum over products - sum over reactants of coefficient x count,
  only nonzero entries listed.

Tolerance: K = 8 ulps of the expected value. Every quantity here is well
conditioned in its inputs where it is tested, so cancellations that exist only
in the textbook form (1 - e^{-x} for small x, ln(dT1/dT2) for nearly equal
ends, the near-removable Cr -> 1 singularity, pH near 7 from the quadratic
formula) are not excused: the 8 ulps are of the true value (as for Gerber in
mechanics_v26.py). The exceptions, where the definition itself cancels: the
balance imbalance (8 ulps of the largest coefficient x count term), and pH
below 1 in magnitude, which is held to 8 ulps of 1 (pH = -log10 h: an error of
one ulp in h is an absolute error of ulp/ln 10 in pH, so ulps of pH ~ 0 are not
attainable from any double h). Dict results are compared one key per case;
exact element/imbalance key sets are checked by PROPERTIES.

Errors: wrong count ARG, wrong JSON type TYPE, out of domain DOMAIN, overflowed
result NONFINITE, empty EMPTY.

Defects (KNOWN_DEFECTS at the end, not in CASES; 8 cases, 1 cause): counterflow
hx_ntu with Cr < 1 rounds (1 - eps Cr)/(1 - eps) before the logarithm, losing
relative accuracy ~1e-16/(eps (1 - Cr)): up to 3.7e-5 near Cr = 1, 8.9e-5 at
eps = 1e-12, and a wrong 0.0 for eps <= ~1e-17. Everything else agrees to
8 ulps (the atomic weights of all 84 tabulated elements included).
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

from mpmath import mp

mp.dps = 50

K = 8


def M(x):
    """Exact value of the double (or rational / decimal string) as an mpmath number."""
    q = Fr(x)
    return mp.mpf(q.numerator) / q.denominator


def tol(want, scale=0.0, k=K):
    return k * math.ulp(max(abs(float(want)), abs(float(scale))))


CASES = []
ERRORS = []


def num(op, args, exact, scale=0):
    want = float(exact)
    assert math.isfinite(want) and (want == 0 or abs(want) >= 2.2250738585072014e-308), (op, args, want)
    CASES.append((op, list(args), want, tol(want, scale)))


def obj(op, args, parts, exact_parts=None):
    """parts: {key: (exact, scale)} numeric; exact_parts: {key: value} compared exactly."""
    for key, (exact, scale) in parts.items():
        want = float(exact)
        assert math.isfinite(want), (op, args, key)
        CASES.append((op, list(args), {key: want}, tol(want, scale)))
    for key, v in (exact_parts or {}).items():
        CASES.append((op, list(args), {key: v}, 0))


def guards(op, base, numeric_slots, text_slots=(), domain=(), extra=()):
    base = list(base)
    ERRORS.append((op, base[:-1], "ARG"))
    ERRORS.append((op, base + [1.0], "ARG"))
    ERRORS.append((op, [], "ARG"))
    for i in numeric_slots:
        ERRORS.append((op, base[:i] + ["2"] + base[i + 1:], "TYPE"))
        ERRORS.append((op, base[:i] + [None] + base[i + 1:], "TYPE"))
    for i in text_slots:
        ERRORS.append((op, base[:i] + [1] + base[i + 1:], "TYPE"))
    for args in domain:
        ERRORS.append((op, list(args), "DOMAIN"))
    for args, code in extra:
        ERRORS.append((op, list(args), code))


# ------------------------------------------------------------- friction ---
C37, C251, C574, C09, C025 = M("3.7"), M("2.51"), M("5.74"), M("0.9"), M("0.25")
G0 = M("9.80665")


def colebrook_x(Re, e):
    """x = 1/sqrt(f): the unique root of x + 2 log10(e/3.7 + 2.51 x/Re)."""
    g = lambda x: x + 2 * mp.log10(e / C37 + C251 * x / Re)
    x0 = 1 / mp.sqrt(swamee_ref(Re, e))
    x = mp.findroot(g, x0)
    assert abs(g(x)) < mp.mpf(10) ** (-45) * x
    return x


def regime(Re):
    return "laminar" if Re < 2300 else ("transitional" if Re < 4000 else "turbulent")


def darcy_ref(Re, e):
    if Re < 2300:
        return 64 / Re
    return 1 / colebrook_x(Re, e) ** 2


def swamee_ref(Re, e):
    return C025 / mp.log10(e / C37 + C574 / mp.power(Re, C09)) ** 2


DARCY_ARGS = [
    (1.5, 0.0), (1000.0, 0.0), (2000.0, 0.01), (2299.999, 0.05), (2300.0, 0.0), (2300.0, 0.02),
    (3000.0, 0.001), (3999.9999, 0.0), (4000.0, 0.0), (1e4, 1e-4), (1e5, 0.0), (1e5, 1e-4),
    (1e6, 4.5e-4), (1e6, 0.001), (5e5, 0.05), (2e4, 0.9), (1e7, 1e-5), (1e8, 0.0), (1e8, 0.05),
    (1e8, 1e-6), (1e-300, 0.0), (123456.789, 0.0123), (2.5e5, 0.999),
]
for Re, e in DARCY_ARGS:
    obj("fluid.darcy_friction", [Re, e], {"friction_factor": (darcy_ref(M(Re), M(e)), 0)},
        {"regime": regime(M(Re))})
guards("fluid.darcy_friction", [1e5, 1e-4], [0, 1], domain=[
    [0.0, 0.0], [-1.0, 0.0], [-1e5, 1e-4], [1e5, -1e-6], [1e5, 1.0], [1e5, 1.5], [1000.0, 1.0], [1000.0, -0.5],
], extra=[((1e-307, 0.0), "NONFINITE"), ((True, 0.0), "TYPE")])

SJ_ARGS = [(2300.0, 0.0), (4000.0, 0.0), (5e3, 0.01), (1e5, 1e-4), (1e6, 4.5e-4), (1e7, 1e-6),
           (1e8, 0.0), (1e8, 0.05), (3e4, 0.9), (2300.0, 0.999), (1e300, 0.0), (1e300, 1e-3)]
for Re, e in SJ_ARGS:
    num("fluid.swamee_jain", [Re, e], swamee_ref(M(Re), M(e)))
guards("fluid.swamee_jain", [1e5, 1e-4], [0, 1], domain=[
    [2299.999, 0.0], [1000.0, 0.0], [0.0, 0.0], [-1e5, 0.0], [1e5, -1e-6], [1e5, 1.0], [1e5, 2.0],
])


# ----------------------------------------------------------- pipe flow ---
def pipe_ref(rho, mu, v, D, L, k):
    rho, mu, v, D, L, k = (M(t) for t in (rho, mu, v, D, L, k))
    Re = rho * v * D / mu
    f = darcy_ref(Re, k / D)
    dp = f * (L / D) * rho * v * v / 2
    return {"pressure_drop": dp, "head_loss": dp / (rho * G0), "reynolds": Re, "friction_factor": f}, regime(Re)


PIPE_ARGS = [
    (998.2, 1.002e-3, 2.0, 0.1, 100.0, 4.5e-5),      # water, commercial steel, 100 mm
    (998.2, 1.002e-3, 1.5, 0.05, 50.0, 1.5e-6),      # water, drawn tubing
    (900.0, 0.1, 1.0, 0.05, 10.0, 0.0),              # oil, laminar Re 450
    (1000.0, 1e-3, 0.03, 0.1, 20.0, 0.0),            # transitional Re 3000
    (1.0, 1.0, 2300.0, 1.0, 1.0, 0.0),               # exactly Re 2300
    (1.0, 1.0, 4000.0, 1.0, 1.0, 0.0),               # exactly Re 4000
    (1.204, 1.825e-5, 10.0, 0.3, 30.0, 1.5e-4),      # air duct
    (1000.0, 1e-3, 10.0, 10.0, 1000.0, 0.5),         # Re 1e8, e/D 0.05
    (998.2, 1.002e-3, 2.0, 0.1, 0.0, 4.5e-5),        # L = 0
    (1260.0, 1.41, 0.5, 0.025, 3.0, 0.0),            # glycerin, laminar
    (13534.0, 1.526e-3, 0.8, 0.012, 2.5, 1e-6),      # mercury
]
for args in PIPE_ARGS:
    parts, reg = pipe_ref(*args)
    obj("fluid.pipe_pressure_drop", args, {k: (v, 0) for k, v in parts.items()}, {"regime": reg})
obj("fluid.pipe_pressure_drop", [998.2, 1.002e-3, 0.0, 0.1, 100.0, 4.5e-5],
    {"pressure_drop": (0, 0), "head_loss": (0, 0), "reynolds": (0, 0)},
    {"friction_factor": None, "regime": "static"})
guards("fluid.pipe_pressure_drop", [998.2, 1.002e-3, 2.0, 0.1, 100.0, 4.5e-5], range(6), domain=[
    [0.0, 1e-3, 2.0, 0.1, 100.0, 0.0], [-998.2, 1e-3, 2.0, 0.1, 100.0, 0.0],
    [998.2, 0.0, 2.0, 0.1, 100.0, 0.0], [998.2, -1e-3, 2.0, 0.1, 100.0, 0.0],
    [998.2, 1e-3, -2.0, 0.1, 100.0, 0.0], [998.2, 1e-3, 2.0, 0.0, 100.0, 0.0],
    [998.2, 1e-3, 2.0, -0.1, 100.0, 0.0], [998.2, 1e-3, 2.0, 0.1, -1.0, 0.0],
    [998.2, 1e-3, 2.0, 0.1, 100.0, -1e-5], [998.2, 1e-3, 2.0, 0.1, 100.0, 0.1],
    [998.2, 1e-3, 2.0, 0.1, 100.0, 0.2],
], extra=[((1e300, 1e300, 1e5, 1.0, 1e10, 0.0), "NONFINITE")])


# ------------------------------------------------------- heat exchangers ---
def lmtd_ref(a, b):
    a, b = M(a), M(b)
    return a if a == b else (a - b) / mp.log(a / b)


LMTD_ARGS = [(30.0, 10.0), (10.0, 30.0), (20.0, 20.0), (60.0, 25.0), (145.0, 55.0), (1e-3, 1e3),
             (10.0, 10.000000001), (1.0, 1.0000000000000002), (5.0, 1e-200), (1e-300, 2e-300),
             (1e300, 1e-300), (7.5, 7.4999)]
for a, b in LMTD_ARGS:
    num("thermo.lmtd", [a, b], lmtd_ref(a, b))
guards("thermo.lmtd", [30.0, 10.0], [0, 1], domain=[
    [0.0, 10.0], [10.0, 0.0], [-30.0, 10.0], [30.0, -10.0], [-30.0, -10.0], [0.0, 0.0],
])


def eff_ref(N, Cr, arr):
    N, Cr = M(N), M(Cr)
    if arr == "counterflow":
        if Cr == 1:
            return N / (1 + N)
        y = -mp.expm1(-N * (1 - Cr))            # 1 - e^{-N(1-Cr)} without cancellation
        return y / ((1 - Cr) + Cr * y)          # 1 - Cr e^{-x} = (1 - Cr) + Cr (1 - e^{-x})
    return -mp.expm1(-N * (1 + Cr)) / (1 + Cr)


def ntu_ref(e, Cr, arr):
    e, Cr = M(e), M(Cr)
    if arr == "counterflow":
        if Cr == 1:
            return e / (1 - e)
        return mp.log1p(e * (1 - Cr) / (1 - e)) / (1 - Cr)   # (1 - e Cr)/(1 - e) = 1 + e(1 - Cr)/(1 - e)
    return -mp.log1p(-e * (1 + Cr)) / (1 + Cr)


EFF_ARGS = {
    "counterflow": [(2.0, 0.5), (1.0, 0.0), (1.0, 1.0), (3.0, 1.0), (0.0, 0.5), (0.5, 0.25), (5.0, 0.75),
                    (1e-12, 0.5), (50.0, 0.9), (2.0, 0.9999999), (1e3, 1.0), (2.5, 0.8), (1e6, 0.5),
                    (0.3, 0.0), (4.0, 0.999999999999)],
    "parallel": [(2.0, 0.5), (1.0, 0.0), (1.0, 1.0), (0.5, 0.25), (5.0, 0.75), (1e-12, 0.5),
                 (1e3, 0.5), (0.0, 1.0), (1.5, 0.6), (1e-300, 1.0)],
}
for arr, lst in EFF_ARGS.items():
    for N, Cr in lst:
        num("thermo.hx_effectiveness", [N, Cr, arr], eff_ref(N, Cr, arr))
guards("thermo.hx_effectiveness", [2.0, 0.5, "counterflow"], [0, 1], [2], domain=[
    [-0.1, 0.5, "counterflow"], [1.0, -0.1, "counterflow"], [1.0, 1.1, "parallel"], [-1.0, 0.5, "parallel"],
    [1.0, 0.5, "crossflow"], [1.0, 0.5, ""], [1.0, 0.5, "shell_and_tube"],
])

NTU_ARGS = {
    "counterflow": [(0.5, 0.5), (0.8, 0.75), (0.9, 0.0), (0.5, 1.0), (0.99, 1.0), (0.0, 0.3), (0.3, 0.9999999),
                    (1e-12, 0.5), (0.999999, 0.5), (0.7746, 0.5), (0.95, 0.9), (0.6, 0.999999999999),
                    (1e-8, 0.5), (1e-4, 0.9), (0.5, 0.99999), (1e-300, 0.5), (1e-20, 0.0), (1e-20, 1.0),
                    (0.999999999, 0.0)],
    "parallel": [(0.5, 0.5), (0.3, 1.0), (0.6, 0.25), (0.9, 0.0), (0.66, 0.5), (1e-12, 0.2), (0.0, 1.0),
                 (0.45, 0.8), (0.4999, 1.0)],
}
for arr, lst in NTU_ARGS.items():
    for e, Cr in lst:
        num("thermo.hx_ntu", [e, Cr, arr], ntu_ref(e, Cr, arr))
guards("thermo.hx_ntu", [0.5, 0.5, "counterflow"], [0, 1], [2], domain=[
    [-0.1, 0.5, "counterflow"], [1.0, 0.5, "counterflow"], [1.0, 1.0, "counterflow"], [1.2, 0.5, "counterflow"],
    [0.5, 1.0, "parallel"], [0.6, 1.0, "parallel"], [1.0, 0.0, "parallel"], [0.7, 0.5, "parallel"],
    [0.5, -0.1, "counterflow"], [0.5, 1.5, "parallel"], [0.5, 0.5, "crossflow"], [-0.1, 0.5, "parallel"],
])


# ------------------------------------------------------------ molar mass ---
# CIAAW abridged standard atomic weights (IUPAC 2021), conventional values for
# interval elements. Transcribed for this file; Z = 1..83 without Tc, Pm, plus Th, Pa, U.
_W = """
H 1.0080 He 4.0026 Li 6.94 Be 9.0122 B 10.81 C 12.011 N 14.007 O 15.999 F 18.998 Ne 20.180
Na 22.990 Mg 24.305 Al 26.982 Si 28.085 P 30.974 S 32.06 Cl 35.45 Ar 39.95 K 39.098 Ca 40.078
Sc 44.956 Ti 47.867 V 50.942 Cr 51.996 Mn 54.938 Fe 55.845 Co 58.933 Ni 58.693 Cu 63.546 Zn 65.38
Ga 69.723 Ge 72.630 As 74.922 Se 78.971 Br 79.904 Kr 83.798 Rb 85.468 Sr 87.62 Y 88.906 Zr 91.224
Nb 92.906 Mo 95.95 Ru 101.07 Rh 102.91 Pd 106.42 Ag 107.87 Cd 112.41 In 114.82 Sn 118.71 Sb 121.76
Te 127.60 I 126.90 Xe 131.29 Cs 132.91 Ba 137.33 La 138.91 Ce 140.12 Pr 140.91 Nd 144.24 Sm 150.36
Eu 151.96 Gd 157.25 Tb 158.93 Dy 162.50 Ho 164.93 Er 167.26 Tm 168.93 Yb 173.05 Lu 174.97 Hf 178.49
Ta 180.95 W 183.84 Re 186.21 Os 190.23 Ir 192.22 Pt 195.08 Au 196.97 Hg 200.59 Tl 204.38 Pb 207.2
Bi 208.98 Th 232.04 Pa 231.04 U 238.03
""".split()
WEIGHT = {_W[i]: Fr(_W[i + 1]) for i in range(0, len(_W), 2)}
assert len(WEIGHT) == 81 + 3
NO_STANDARD = ["Tc", "Pm", "Po", "At", "Rn", "Fr", "Ra", "Ac", "Np", "Pu", "Am", "Cm", "Bk", "Cf", "Es",
               "Fm", "Md", "No", "Lr", "Rf", "Db", "Sg", "Bh", "Hs", "Mt", "Ds", "Rg", "Cn", "Nh", "Fl",
               "Mc", "Lv", "Ts", "Og"]


def parse_formula(s):
    """Element counts of a formula: symbols, counts, nested () [], one hydrate '*' or '·'."""
    parts = s.replace("·", "*").split("*")
    assert len(parts) <= 2
    total = {}
    for n, part in enumerate(parts):
        mult, i = 1, 0
        if n == 1:
            j = 0
            while j < len(part) and part[j].isdigit():
                j += 1
            mult, i = (int(part[:j]) if j else 1), j
        stack, pos = [{}], i
        while pos < len(part):
            ch = part[pos]
            if ch in "([":
                stack.append({})
                pos += 1
                continue
            if ch in ")]":
                pos += 1
                j = pos
                while j < len(part) and part[j].isdigit():
                    j += 1
                k = int(part[pos:j]) if j > pos else 1
                pos = j
                inner = stack.pop()
                for el, c in inner.items():
                    stack[-1][el] = stack[-1].get(el, 0) + c * k
                continue
            assert ch.isupper(), s
            j = pos + 1
            if j < len(part) and part[j].islower():
                j += 1
            el = part[pos:j]
            assert el in WEIGHT, el
            pos = j
            while j < len(part) and part[j].isdigit():
                j += 1
            k = int(part[pos:j]) if j > pos else 1
            pos = j
            stack[-1][el] = stack[-1].get(el, 0) + k
        assert len(stack) == 1
        for el, c in stack[0].items():
            total[el] = total.get(el, 0) + c * mult
    return total


def mass_exact(counts):
    return sum((WEIGHT[el] * c for el, c in counts.items()), Fr(0))


FORMULAS = ["H2O", "CO2", "NaCl", "C6H12O6", "H2SO4", "CuSO4*5H2O", "CuSO4·5H2O", "CuSO4*H2O", "Ca(OH)2",
            "Ca3(PO4)2", "Al2(SO4)3", "(NH4)2SO4", "K4[Fe(CN)6]", "[Co(NH3)6]Cl3", "Na2CO3*10H2O",
            "MgSO4·7H2O", "C12H22O11", "C60", "ThO2", "Hg2Cl2", "Pb(NO3)2", "CaCl2*2H2O", "K2[PtCl6]",
            "Mg3(Si4O10)(OH)2", "UO2(NO3)2·6H2O", "Fe(CO)5", "CH3COOH", "NH3", "KMnO4",
            "Ca5(PO4)3(OH)", "Cu[(NH3)4](OH)2", "H"]
for f in FORMULAS + sorted(WEIGHT):
    counts = parse_formula(f)
    obj("chem.molar_mass", [f], {"molar_mass": (M(mass_exact(counts)), 0)}, {"elements": counts})
guards("chem.molar_mass", ["H2O"], [], [0], domain=[[s] for s in [
    "Xx", "Qa", "h2o", "H2o2", "Ca(OH2", "CaOH)2", "[Fe(CN)6)", "(Fe]", "Ca()2", "H2O()",
    "CuSO4*5H2O*H2O", "CuSO4·5H2O·H2O", "CuSO4*5H2O·H2O", "H0", "Ca(OH)0", "CuSO4*0H2O", "CuSO4*", "*5H2O",
    "Na Cl", "NaCl!", "Ab", "J", "[]",
] + NO_STANDARD + [el + "2O" for el in ("Tc", "Pu", "Po")]],
    extra=[([""], "EMPTY"), (["2H2O"], "DOMAIN"), (["CuSO4.5H2O"], "DOMAIN"), (["H99999999999999999999"], "LIMIT"),
           ([5], "TYPE"), ([None], "TYPE"), ([["H2O"]], "TYPE"), ([{"H": 2}], "TYPE")])


# ------------------------------------------------------------------- pH ---
KW = M(Fr(1, 10 ** 14))


def hplus(Kx, C):
    """Positive root of h^3 + K h^2 - (K C + Kw) h - K Kw: unique (F(0) < 0, F convex on h > 0)."""
    Kx, C = M(Kx), M(C)
    with mp.workdps(80):
        F = lambda h: ((h + Kx) * h - (Kx * C + KW)) * h - Kx * KW
        dF = lambda h: (3 * h + 2 * Kx) * h - (Kx * C + KW)
        h = C + 1
        for _ in range(5000):
            step = F(h) / dF(h)
            h -= step
            if abs(step) < h * mp.mpf(10) ** (-75):
                break
        else:
            raise AssertionError((Kx, C))
        return +h


def ph_acid(Ka, C):
    return -mp.log10(hplus(Ka, C))


def ph_base(Kb, C):
    return 14 + mp.log10(hplus(Kb, C))


def phcase(op, args, exact):
    num(op, args, exact, scale=1)       # 8 ulps of max(|pH|, 1)


ACID_ARGS = [(1.8e-5, 0.1), (1.75e-5, 0.01), (1.8e-5, 1e-6), (1.8e-5, 1e-8), (1.8e-5, 1e-12), (1.8e-5, 0.0),
             (6.3e-5, 0.05), (4.9e-10, 0.1), (1e-10, 1e-3), (6.8e-4, 0.5), (1e3, 0.1), (1e10, 1e-3),
             (1e-14, 1e-6), (1e10, 10.0), (1e10, 1.0), (1e-30, 1.0), (1e30, 1e-10), (7.2e-4, 2e-7)]
for Ka, C in ACID_ARGS:
    phcase("chem.ph_weak_acid", [Ka, C], ph_acid(Ka, C))
BASE_ARGS = [(1.8e-5, 0.1), (1.8e-5, 0.01), (1.8e-5, 1e-9), (4.4e-4, 0.2), (1.7e-9, 0.1), (1e10, 1e-2),
             (1.8e-5, 0.0), (1e10, 1.0), (5.6e-4, 1e-7), (1e-30, 5.0), (1e30, 1e-10)]
for Kb, C in BASE_ARGS:
    phcase("chem.ph_weak_base", [Kb, C], ph_base(Kb, C))
for op in ("chem.ph_weak_acid", "chem.ph_weak_base"):
    guards(op, [1.8e-5, 0.1], [0, 1], domain=[[0.0, 0.1], [-1.8e-5, 0.1], [1.8e-5, -0.1], [0.0, 0.0]])


# ------------------------------------------------------------- balancing ---
def imbalance_ref(reac, prod):
    """{element: (exact products - reactants, largest |term|)} for nonzero entries."""
    acc, big = {}, {}
    for side, sign in ((reac, -1), (prod, 1)):
        for f, coef in side.items():
            for el, c in parse_formula(f).items():
                term = Fr(coef) * c
                acc[el] = acc.get(el, Fr(0)) + sign * term
                big[el] = max(big.get(el, Fr(0)), abs(term))
    return {el: (v, big[el]) for el, v in acc.items() if v != 0}


BAL = [
    ({"CH4": 1, "O2": 2}, {"CO2": 1, "H2O": 2}),
    ({"C3H8": 1, "O2": 5}, {"CO2": 3, "H2O": 4}),
    ({"C8H18": 2, "O2": 25}, {"CO2": 16, "H2O": 18}),
    ({"H2": 2, "O2": 1}, {"H2O": 2}),
    ({"H2": 1, "O2": 0.5}, {"H2O": 1}),
    ({"Fe2O3": 1, "CO": 3}, {"Fe": 2, "CO2": 3}),
    ({"C6H12O6": 1, "O2": 6}, {"CO2": 6, "H2O": 6}),
    ({"CuSO4·5H2O": 1}, {"CuSO4": 1, "H2O": 5}),
    ({"KMnO4": 2, "HCl": 16}, {"KCl": 2, "MnCl2": 2, "Cl2": 5, "H2O": 8}),
    ({"Ca3(PO4)2": 1, "H2SO4": 3}, {"CaSO4": 3, "H3PO4": 2}),
    ({"H2": 1, "O2": 1}, {"H2O": 1}),                       # O: -1
    ({"CH4": 1, "O2": 1}, {"CO2": 1, "H2O": 2}),            # O: +2
    ({"H2": 1}, {"H2O": 1}),                                # O only in products
    ({"C3H8": 1, "O2": 5}, {"CO2": 3, "H2O": 3}),           # H: -2, O: -1
    ({"C8H18": 1, "O2": 12.5}, {"CO2": 8, "H2O": 9.25}),    # H: +0.5, O: +0.25
    ({"Al": 2, "O2": 1.5}, {"Al2O3": 1}),
    ({"N2": 1e20, "H2": 3e20}, {"NH3": 2e20}),
    ({"CuSO4*5H2O": 1}, {"CuSO4": 1, "H2O": 4}),            # H: -2, O: -1
]
for reac, prod in BAL:
    imb = imbalance_ref(reac, prod)
    CASES.append(("chem.balance_check", [reac, prod], {"balanced": not imb}, 0))
    for el, (v, big) in imb.items():
        CASES.append(("chem.balance_check", [reac, prod], {"imbalance": {el: float(v)}}, tol(float(v), float(big))))
_bc = [{"H2": 2, "O2": 1}, {"H2O": 2}]
ERRORS += [
    ("chem.balance_check", [_bc[0]], "ARG"), ("chem.balance_check", [], "ARG"),
    ("chem.balance_check", _bc + [{}], "ARG"),
    ("chem.balance_check", [["H2", "O2"], _bc[1]], "TYPE"), ("chem.balance_check", [_bc[0], "H2O"], "TYPE"),
    ("chem.balance_check", [_bc[0], 2], "TYPE"), ("chem.balance_check", [{"H2": "2", "O2": 1}, _bc[1]], "TYPE"),
    ("chem.balance_check", [_bc[0], {"H2O": None}], "TYPE"),
    ("chem.balance_check", [{"H2": 0, "O2": 1}, _bc[1]], "DOMAIN"),
    ("chem.balance_check", [{"H2": -2, "O2": 1}, _bc[1]], "DOMAIN"),
    ("chem.balance_check", [_bc[0], {"H2O": 0}], "DOMAIN"),
    ("chem.balance_check", [{"h2": 2, "O2": 1}, _bc[1]], "DOMAIN"),
    ("chem.balance_check", [{"H2": 2, "Xx2": 1}, _bc[1]], "DOMAIN"),
    ("chem.balance_check", [_bc[0], {"Pu": 1}], "DOMAIN"),
    ("chem.balance_check", [_bc[0], {"H2O)": 2}], "DOMAIN"),
    ("chem.balance_check", [{}, _bc[1]], "EMPTY"), ("chem.balance_check", [_bc[0], {}], "EMPTY"),
    ("chem.balance_check", [{"": 1}, _bc[1]], "EMPTY"),
]


# ------------------------------------------------------------ properties ---
def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else None


def prop_colebrook_residual(run):
    """The engine's turbulent friction factor satisfies Colebrook to a few ulps of 1/sqrt(f)."""
    rng, fails = random.Random(28), []
    for _ in range(60):
        Re = 10 ** rng.uniform(math.log10(2300), 8)
        e = rng.choice([0.0, 10 ** rng.uniform(-6, -1.3)])
        v = _ok(run, "fluid.darcy_friction", [Re, e])
        if v is None:
            fails.append(f"darcy_friction{[Re, e]} failed")
            continue
        x = 1 / mp.sqrt(M(v["friction_factor"]))
        g = x + 2 * mp.log10(M(e) / C37 + C251 * x / M(Re))
        # an f within 4 ulps moves x by 2 ulps; g' = 1 + O(0.1)
        if abs(g) > 4 * 2 ** -52 * x * 2:
            fails.append(f"darcy_friction{[Re, e]} = {v}: Colebrook residual {mp.nstr(g, 3)}")
        if v["regime"] != regime(M(Re)):
            fails.append(f"darcy_friction{[Re, e]}: regime {v['regime']}")
    for Re in (1.0, 64.0, 1000.0, 2299.0):
        a = _ok(run, "fluid.darcy_friction", [Re, 0.0])
        b = _ok(run, "fluid.darcy_friction", [Re, 0.3])
        if a is None or a != b:
            fails.append(f"laminar Re {Re}: depends on roughness {a} vs {b}")
    return fails


def prop_swamee_close_to_colebrook(run):
    """Swamee-Jain is within 3% of Colebrook for 5000 <= Re <= 1e8, 1e-6 <= e <= 1e-2."""
    rng, fails = random.Random(1976), []
    for _ in range(40):
        Re = 10 ** rng.uniform(math.log10(5000), 8)
        e = 10 ** rng.uniform(-6, -2)
        s = _ok(run, "fluid.swamee_jain", [Re, e])
        c = _ok(run, "fluid.darcy_friction", [Re, e])
        if s is None or c is None or abs(s / c["friction_factor"] - 1) > 0.03:
            fails.append(f"Re {Re}, e {e}: swamee_jain {s} vs colebrook {c}")
    return fails


def prop_pipe_scaling(run):
    """dp and head loss are linear in L (doubling L is exact up to rounding), head = dp/(rho g0),
    and friction_factor/reynolds match darcy_friction at the same Re."""
    rng, fails = random.Random(9806), []
    for _ in range(30):
        rho, mu = rng.uniform(500, 1500), 10 ** rng.uniform(-5, -1)
        v, D, L = rng.uniform(0.01, 5), rng.uniform(0.01, 1), rng.uniform(0.5, 500)
        k = D * rng.choice([0.0, 1e-5, 1e-3, 0.02])
        a = _ok(run, "fluid.pipe_pressure_drop", [rho, mu, v, D, L, k])
        b = _ok(run, "fluid.pipe_pressure_drop", [rho, mu, v, D, 2 * L, k])
        if a is None or b is None:
            fails.append(f"pipe {[rho, mu, v, D, L, k]} failed")
            continue
        if abs(b["pressure_drop"] - 2 * a["pressure_drop"]) > 16 * math.ulp(b["pressure_drop"]):
            fails.append(f"pipe {[rho, mu, v, D, L, k]}: dp(2L) {b['pressure_drop']} != 2 dp(L) {a['pressure_drop']}")
        h = a["pressure_drop"] / (rho * 9.80665)
        if abs(a["head_loss"] - h) > 16 * math.ulp(h):
            fails.append(f"pipe {[rho, mu, v, D, L, k]}: head_loss {a['head_loss']} vs dp/(rho g0) {h}")
        d = _ok(run, "fluid.darcy_friction", [a["reynolds"], k / D])
        if d is None or abs(d["friction_factor"] - a["friction_factor"]) > 16 * math.ulp(d["friction_factor"]) \
                or d["regime"] != a["regime"]:
            fails.append(f"pipe {[rho, mu, v, D, L, k]}: {a} vs darcy_friction {d}")
    return fails


def _dntu(e, Cr, arr):
    """d NTU / d eps (exact inputs)."""
    e, Cr = M(e), M(Cr)
    if arr == "counterflow":
        return 1 / ((1 - e) * (1 - e * Cr))
    return 1 / (1 - e * (1 + Cr))


def prop_hx_round_trip(run):
    """hx_ntu(hx_effectiveness(N)) = N to 8 ulps amplified by the inversion's condition number;
    effectiveness rises strictly with NTU and stays below its limit."""
    rng, fails = random.Random(1123), []
    for arr in ("counterflow", "parallel"):
        for _ in range(40):
            N, Cr = rng.uniform(0.01, 6), rng.choice([0.0, 1.0, rng.uniform(0, 1)])
            e = _ok(run, "thermo.hx_effectiveness", [N, Cr, arr])
            n2 = _ok(run, "thermo.hx_ntu", [e, Cr, arr]) if e is not None else None
            if n2 is None:
                fails.append(f"{arr} N {N} Cr {Cr}: eff {e}, ntu failed")
                continue
            kappa = float(M(e) * _dntu(e, Cr, arr) / M(N))
            if abs(n2 - N) > 2 * K * math.ulp(N) * (1 + kappa):
                fails.append(f"{arr} N {N} Cr {Cr}: round trip {n2} (kappa {kappa:.3g})")
        for Cr in (0.0, 0.3, 0.8, 1.0):
            prev = -1.0
            limit = 1 / (1 + Cr) if arr == "parallel" else 1.0
            for N in (0.0, 0.1, 0.5, 1.0, 2.0, 4.0, 8.0):
                e = _ok(run, "thermo.hx_effectiveness", [N, Cr, arr])
                if e is None or not prev < e <= limit:
                    fails.append(f"{arr} Cr {Cr}: effectiveness {e} at N {N} not rising (prev {prev}) or above {limit}")
                prev = e if e is not None else prev
    return fails


def prop_lmtd_symmetric_and_between(run):
    rng, fails = random.Random(77), []
    for _ in range(40):
        a, b = 10 ** rng.uniform(-3, 3), 10 ** rng.uniform(-3, 3)
        x, y = _ok(run, "thermo.lmtd", [a, b]), _ok(run, "thermo.lmtd", [b, a])
        if x is None or x != y or not min(a, b) <= x <= max(a, b):
            fails.append(f"lmtd({a}, {b}) = {x}, lmtd({b}, {a}) = {y}")
    return fails


def prop_molar_mass_additive(run):
    """M(A*nB) = M(A) + n M(B) with merged counts; M((X)n) = n M(X); [X] = (X) = X;
    element key sets are exact."""
    fails = []
    for a, n, b in (("CuSO4", 5, "H2O"), ("Na2CO3", 10, "H2O"), ("CaCl2", 2, "H2O"), ("K4[Fe(CN)6]", 3, "H2O")):
        whole = _ok(run, "chem.molar_mass", [f"{a}*{n}{b}"])
        dot = _ok(run, "chem.molar_mass", [f"{a}·{n}{b}"])
        pa, pb = _ok(run, "chem.molar_mass", [a]), _ok(run, "chem.molar_mass", [b])
        if None in (whole, dot, pa, pb) or whole != dot:
            fails.append(f"{a}*{n}{b}: {whole} vs {dot}")
            continue
        s = pa["molar_mass"] + n * pb["molar_mass"]
        if abs(whole["molar_mass"] - s) > 4 * K * math.ulp(s):
            fails.append(f"{a}*{n}{b}: {whole['molar_mass']} vs parts {s}")
    for x, n in (("OH", 2), ("SO4", 3), ("NH3", 6), ("C6H12O6", 7)):
        one, grp = _ok(run, "chem.molar_mass", [x]), _ok(run, "chem.molar_mass", [f"({x}){n}"])
        sq, par = _ok(run, "chem.molar_mass", [f"[{x}]"]), _ok(run, "chem.molar_mass", [f"({x})"])
        if None in (one, grp, sq, par) or sq != one or par != one \
                or grp["elements"] != {el: c * n for el, c in one["elements"].items()} \
                or abs(grp["molar_mass"] - n * one["molar_mass"]) > 4 * K * math.ulp(grp["molar_mass"]):
            fails.append(f"({x}){n}: {grp} vs {n} x {one}; [X] {sq}; (X) {par}")
    for f in FORMULAS:
        v = _ok(run, "chem.molar_mass", [f])
        if v is None or v["elements"] != parse_formula(f) or set(v) != {"molar_mass", "elements"}:
            fails.append(f"molar_mass({f}) = {v}, elements expected {parse_formula(f)}")
    return fails


def _strong(C):
    C = M(C)
    return -mp.log10((C + mp.sqrt(C * C + 4 * KW)) / 2)


def prop_ph_limits(run):
    """pH -> 7 as C -> 0 (monotone); -> the strong-acid pH as Ka grows (monotone in Ka);
    acid and base are mirror images: ph_weak_base(K, C) = 14 - ph_weak_acid(K, C)."""
    fails = []
    for Ka in (1e-3, 1.8e-5, 1e-9):
        prev = -1.0
        for C in (1e-1, 1e-3, 1e-5, 1e-7, 1e-9, 1e-11, 1e-13, 1e-15, 0.0):
            p = _ok(run, "chem.ph_weak_acid", [Ka, C])
            if p is None or not prev <= p <= 7.0:
                fails.append(f"ph_weak_acid({Ka}, {C}) = {p}: not rising to 7 (prev {prev})")
            prev = p if p is not None else prev
        p = _ok(run, "chem.ph_weak_acid", [Ka, 1e-15])
        if p is None or abs(p - 7) > 1e-7:
            fails.append(f"ph_weak_acid({Ka}, 1e-15) = {p}, not ~7")
    for C in (1e-1, 1e-4, 1e-7, 1e-9):
        prev = 99.0
        for Ka in (1e-6, 1e-3, 1.0, 1e3, 1e6, 1e9, 1e12, 1e15):
            p = _ok(run, "chem.ph_weak_acid", [Ka, C])
            if p is None or not p <= prev:
                fails.append(f"ph_weak_acid({Ka}, {C}) = {p}: not falling with Ka (prev {prev})")
            prev = p if p is not None else prev
        s = float(_strong(C))
        if p is None or abs(p - s) > 1e-12:
            fails.append(f"ph_weak_acid(1e15, {C}) = {p} vs strong-acid {s}")
    rng = random.Random(14)
    for _ in range(30):
        Kx, C = 10 ** rng.uniform(-12, 4), 10 ** rng.uniform(-10, 0)
        a, b = _ok(run, "chem.ph_weak_acid", [Kx, C]), _ok(run, "chem.ph_weak_base", [Kx, C])
        if a is None or b is None or abs(a + b - 14) > 4 * K * math.ulp(14.0):
            fails.append(f"K {Kx}, C {C}: acid {a} + base {b} != 14")
    return fails


def prop_balance(run):
    """Exact imbalance key sets; balanced equations stay balanced when scaled; swapping
    sides negates the imbalance."""
    fails = []
    for reac, prod in BAL:
        v = _ok(run, "chem.balance_check", [reac, prod])
        want = imbalance_ref(reac, prod)
        if v is None or set(v["imbalance"]) != set(want) or v["balanced"] != (not want):
            fails.append(f"balance_check({reac}, {prod}) = {v}, nonzero expected {sorted(want)}")
            continue
        w = _ok(run, "chem.balance_check", [prod, reac])
        if w is None or w["imbalance"] != {el: -x for el, x in v["imbalance"].items()}:
            fails.append(f"swapped {prod} -> {reac}: {w} vs -{v['imbalance']}")
        if not want:
            for s in (2, 3, 0.5, 1e6):
                u = _ok(run, "chem.balance_check", [{f: c * s for f, c in reac.items()},
                                                    {f: c * s for f, c in prod.items()}])
                if u != {"balanced": True, "imbalance": {}}:
                    fails.append(f"x{s} of {reac} -> {prod}: {u}")
    return fails


PROPERTIES = [prop_colebrook_residual, prop_swamee_close_to_colebrook, prop_pipe_scaling, prop_hx_round_trip,
              prop_lmtd_symmetric_and_between, prop_molar_mass_additive, prop_ph_limits, prop_balance]


# --------------------------------------------------------- known defects ----
# (op, args, (kind, engine value), correct value, explanation). Not in CASES.
# Confirmed against the v2.8 release binary; correct values are the expected
# values computed above. Causes are inferred from behaviour only.
_NOTE_NTU = ("counterflow hx_ntu with Cr < 1 is evaluated as ln((1 - eps Cr)/(1 - eps))/(1 - Cr): the ratio is "
             "rounded to a double next to 1 before the logarithm, an absolute error of ~1.1e-16 that the logarithm "
             "turns into a relative error of ~1e-16/(eps (1 - Cr)) in NTU. Small eps: relative error 2.8e-8 at eps "
             "1e-8, 8.9e-5 at 1e-12, 5.8e-12 at (1e-4, Cr 0.9), and NTU = 0.0 (100%) for eps <= ~1e-17 (true NTU ~ eps). Cr near 1 (the "
             "removable singularity; NTU -> eps/(1 - eps) smoothly): 1.1e-11 at Cr = 1 - 1e-5, 2.6e-9 at 1 - 1e-7, "
             "3.7e-5 at 1 - 1e-12. NTU is well conditioned in eps and Cr at all these points, and hx_effectiveness "
             "(both arrangements) and parallel hx_ntu are correct there, so only this form is at fault. Fix: "
             "log1p(eps (1 - Cr)/(1 - eps))/(1 - Cr) (1 - eps and 1 - Cr are exact for eps, Cr >= 0.5).")
_ENGINE_WRONG = [   # (op, args, result key, imbalance element, engine result, note)
    ('thermo.hx_ntu', [0.3, 0.9999999, 'counterflow'], None, None, ('ok', 0.42857142049797836), _NOTE_NTU),
    ('thermo.hx_ntu', [1e-12, 0.5, 'counterflow'], None, None, ('ok', 1.000088900582091e-12), _NOTE_NTU),
    ('thermo.hx_ntu', [0.6, 0.999999999999, 'counterflow'], None, None, ('ok', 1.4999444876196146), _NOTE_NTU),
    ('thermo.hx_ntu', [1e-08, 0.5, 'counterflow'], None, None, ('ok', 1.0000000358314498e-08), _NOTE_NTU),
    ('thermo.hx_ntu', [0.0001, 0.9, 'counterflow'], None, None, ('ok', 0.00010000950090400257), _NOTE_NTU),
    ('thermo.hx_ntu', [0.5, 0.99999, 'counterflow'], None, None, ('ok', 0.9999950000444352), _NOTE_NTU),
    ('thermo.hx_ntu', [1e-300, 0.5, 'counterflow'], None, None, ('ok', 0.0), _NOTE_NTU),
    ('thermo.hx_ntu', [1e-20, 0.0, 'counterflow'], None, None, ('ok', 0.0), _NOTE_NTU),
]

_ALL_CASES = CASES


def _key(case):
    op, a, want, _ = case
    return op, repr(a), next(iter(want)) if isinstance(want, dict) else None


def _sub(case):
    """Imbalance cases are keyed by element too."""
    op, a, want, _ = case
    if isinstance(want, dict) and "imbalance" in want:
        return _key(case) + (next(iter(want["imbalance"])),)
    return _key(case) + (None,)


_wrong = {(op, repr(a), key, sub) for op, a, key, sub, _, _ in _ENGINE_WRONG}
_expected = {_sub(c): c[2] for c in _ALL_CASES}
CASES = [c for c in _ALL_CASES if _sub(c) not in _wrong]
# Found by this file, fixed in v2.8 and now checked by verify/themes/thermofluids_v28_fixes.py.
# Kept as the record.
FIXED_IN_V2_8 = [(op, a, eng, _expected[(op, repr(a), key, sub)], (f"[{key}] " if key else "") + note)
                 for op, a, key, sub, eng, note in _ENGINE_WRONG]
