"""Theme v2.1 Math: references for the operations the theme adds.

Expected values come from Python's math module, fractions.Fraction (exact
rationals, limit_denominator) and a plain trial-division prime test.
"""
import math
import random
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from fractions import Fraction


def _f(fr: Fraction) -> str:
    return str(fr.numerator) if fr.denominator == 1 else f"{fr.numerator}/{fr.denominator}"


def _is_prime(n: int) -> bool:
    if n < 2:
        return False
    i = 2
    while i * i <= n:
        if n % i == 0:
            return False
        i += 1
    return True


def _primes(n: int) -> list:
    return [k for k in range(n + 1) if _is_prime(k)]


def _to_decimal(fr: Fraction, digits: int) -> str:
    with localcontext() as ctx:
        ctx.prec = 5000
        q = (Decimal(fr.numerator) / Decimal(fr.denominator)).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_EVEN)
    s = format(q, "f")
    # A value that rounds to zero is written without a minus sign.
    return s[1:] if s.startswith("-") and q == 0 else s


def _cf(fr: Fraction) -> list:
    n, d, out = fr.numerator, fr.denominator, []
    while d:
        a = n // d
        out.append(a)
        n, d = d, n - a * d
    return out


EPS = 1e-15
CASES = [
    # inverse hyperbolics, log1p, expm1: Python math as the reference
    ("math.asinh", [0.5], math.asinh(0.5), EPS),
    ("math.asinh", [-1e300], math.asinh(-1e300), 1e-12),
    ("math.asinh", [0], 0.0, 0),
    ("math.acosh", [1], 0.0, 0),
    ("math.acosh", [10], math.acosh(10), EPS),
    ("math.atanh", [0.5], math.atanh(0.5), EPS),
    ("math.atanh", [-0.999999], math.atanh(-0.999999), 1e-12),
    ("math.log1p", [1e-12], math.log1p(1e-12), 1e-28),
    ("math.log1p", [3], math.log1p(3), EPS),
    ("math.expm1", [1e-12], math.expm1(1e-12), 1e-28),
    ("math.expm1", [-5], math.expm1(-5), EPS),
    # nth root: exact powers come back exact
    ("math.nth_root", [32, 5], 2.0, 0),
    ("math.nth_root", [-27, 3], -3.0, 0),
    ("math.nth_root", [1e300, 3], 1e100, 1e85),
    ("math.nth_root", [2, 2], math.sqrt(2), EPS),
    ("math.nth_root", [7, 1], 7.0, 0),
    ("math.nth_root", [0, 9], 0.0, 0),
    # primes: trial division
    ("alg.primes_up_to", [30], _primes(30), 0),
    ("alg.primes_up_to", [2], [2], 0),
    ("alg.primes_up_to", [0], [], 0),
    ("alg.primes_up_to", [997], _primes(997), 0),
    ("alg.nth_prime", [1], 2, 0),
    ("alg.nth_prime", [168], 997, 0),
    ("alg.nth_prime", [1000], 7919, 0),
    ("alg.nth_prime", [10000], 104729, 0),
    # fractions: Python Fraction
    ("frac.simplify", ["42/56"], _f(Fraction(42, 56)), 0),
    ("frac.simplify", ["-6/-4"], _f(Fraction(-6, -4)), 0),
    ("frac.simplify", ["0.375"], _f(Fraction("0.375")), 0),
    ("frac.simplify", ["-12.5"], _f(Fraction("-12.5")), 0),
    ("frac.simplify", [7], "7", 0),
    ("frac.simplify", ["0/5"], "0", 0),
    ("frac.add", ["1/3", "1/6"], _f(Fraction(1, 3) + Fraction(1, 6)), 0),
    ("frac.add", ["-7/12", "5/18"], _f(Fraction(-7, 12) + Fraction(5, 18)), 0),
    ("frac.add", [f"1/{2**100}", f"1/{3**60}"], _f(Fraction(1, 2**100) + Fraction(1, 3**60)), 0),
    ("frac.sub", ["3/4", "5/6"], _f(Fraction(3, 4) - Fraction(5, 6)), 0),
    ("frac.sub", ["1/3", "1/3"], "0", 0),
    ("frac.mul", ["2/3", "-9/4"], _f(Fraction(2, 3) * Fraction(-9, 4)), 0),
    ("frac.mul", ["0.1", "0.2"], _f(Fraction("0.1") * Fraction("0.2")), 0),
    ("frac.div", ["1/2", "3/4"], _f(Fraction(1, 2) / Fraction(3, 4)), 0),
    ("frac.div", ["-5", "10"], _f(Fraction(-5, 10)), 0),
    ("frac.to_decimal", ["1/3", 5], _to_decimal(Fraction(1, 3), 5), 0),
    ("frac.to_decimal", ["2/3", 4], _to_decimal(Fraction(2, 3), 4), 0),
    ("frac.to_decimal", ["5/2", 0], _to_decimal(Fraction(5, 2), 0), 0),
    ("frac.to_decimal", ["7/2", 0], _to_decimal(Fraction(7, 2), 0), 0),
    ("frac.to_decimal", ["1/8", 2], _to_decimal(Fraction(1, 8), 2), 0),
    ("frac.to_decimal", ["-3/8", 2], _to_decimal(Fraction(-3, 8), 2), 0),
    ("frac.to_decimal", ["22/7", 30], _to_decimal(Fraction(22, 7), 30), 0),
    ("frac.to_decimal", ["-1/1000", 2], _to_decimal(Fraction(-1, 1000), 2), 0),
    ("frac.from_float", [math.pi, 1000], _f(Fraction(math.pi).limit_denominator(1000)), 0),
    ("frac.from_float", [math.pi, 100], _f(Fraction(math.pi).limit_denominator(100)), 0),
    ("frac.from_float", [0.1, 1000000], _f(Fraction(0.1).limit_denominator(1000000)), 0),
    ("frac.from_float", [-math.e, 50], _f(Fraction(-math.e).limit_denominator(50)), 0),
    ("frac.from_float", [0.5, 1], _f(Fraction(0.5).limit_denominator(1)), 0),
    ("frac.from_float", [1e-9, 1000], _f(Fraction(1e-9).limit_denominator(1000)), 0),
    ("frac.continued_fraction", ["415/93"], _cf(Fraction(415, 93)), 0),
    ("frac.continued_fraction", ["-7/3"], _cf(Fraction(-7, 3)), 0),
    ("frac.continued_fraction", ["5"], [5], 0),
    ("frac.continued_fraction", ["1.41421356"], _cf(Fraction("1.41421356")), 0),
]

ERRORS = [
    ("math.asinh", [], "ARG"),
    ("math.acosh", [0.999], "DOMAIN"),
    ("math.atanh", [1], "DOMAIN"),
    ("math.atanh", [-1.5], "DOMAIN"),
    ("math.log1p", [-1], "DOMAIN"),
    ("math.expm1", [1000], "NONFINITE"),
    ("math.expm1", ["x"], "TYPE"),
    ("math.nth_root", [-16, 4], "DOMAIN"),
    ("math.nth_root", [8, 0], "DOMAIN"),
    ("math.nth_root", [8], "ARG"),
    ("alg.primes_up_to", [2000001], "LIMIT"),
    ("alg.primes_up_to", [-1], "DOMAIN"),
    ("alg.primes_up_to", [2.5], "TYPE"),
    ("alg.nth_prime", [0], "DOMAIN"),
    ("alg.nth_prime", [200001], "LIMIT"),
    ("frac.simplify", ["1/0"], "DIV0"),
    ("frac.simplify", ["a/b"], "TYPE"),
    ("frac.simplify", [[1, 2]], "TYPE"),
    ("frac.div", ["1", "0"], "DIV0"),
    ("frac.add", ["1/2"], "ARG"),
    ("frac.to_decimal", ["1/3", 1001], "LIMIT"),
    ("frac.from_float", [0.5, 0], "DOMAIN"),
    ("frac.mul", [f"1/{'9' * 4000}", f"1/{'9' * 4000}"], "LIMIT"),
]


def inverse_pairs(run):
    rng = random.Random(21)
    bad = []
    for _ in range(200):
        x = rng.uniform(-50, 50)
        kind, y = run("math.asinh", [x])
        if kind != "ok" or abs(math.sinh(y) - x) > 1e-9 * max(1, abs(x)):
            bad.append(f"sinh(asinh({x})) = {y}")
        u = rng.uniform(-0.999, 0.999)
        kind, y = run("math.atanh", [u])
        if kind != "ok" or abs(math.tanh(y) - u) > 1e-12:
            bad.append(f"tanh(atanh({u})) = {y}")
        # Below about -3, expm1 is close to -1 and log1p of it is ill-conditioned:
        # the round trip cannot be exact there, whatever the implementation.
        e = rng.uniform(-3, 30)
        kind, y = run("math.expm1", [e])
        kind2, z = run("math.log1p", [y]) if kind == "ok" else ("err", None)
        if kind2 != "ok" or abs(z - e) > 1e-9 * max(1, abs(e)):
            bad.append(f"log1p(expm1({e})) = {z}")
    return bad[:5]


def roots_power_back(run):
    rng = random.Random(22)
    bad = []
    for _ in range(200):
        n = rng.randint(1, 12)
        x = rng.uniform(-1e6, 1e6) if n % 2 else rng.uniform(0, 1e6)
        kind, r = run("math.nth_root", [x, n])
        if kind != "ok" or abs(r ** n - x) > 1e-9 * max(1, abs(x)):
            bad.append(f"nth_root({x}, {n}) = {r}")
    return bad[:5]


def fraction_field_laws(run):
    rng = random.Random(23)
    bad = []
    for _ in range(150):
        a = Fraction(rng.randint(-10**12, 10**12), rng.randint(1, 10**9))
        b = Fraction(rng.randint(-10**12, 10**12), rng.randint(1, 10**9)) or Fraction(1)
        for op, want in (("frac.add", a + b), ("frac.sub", a - b), ("frac.mul", a * b), ("frac.div", a / b)):
            kind, got = run(op, [_f(a), _f(b)])
            if kind != "ok" or got != _f(want):
                bad.append(f"{op}({a}, {b}) = {got}, want {_f(want)}")
    return bad[:5]


def from_float_is_limit_denominator(run):
    rng = random.Random(24)
    bad = []
    for _ in range(200):
        x = rng.uniform(-100, 100)
        m = rng.choice([1, 2, 7, 10, 100, 1000, 65536, 10**9])
        kind, got = run("frac.from_float", [x, m])
        want = _f(Fraction(x).limit_denominator(m))
        if kind != "ok" or got != want:
            bad.append(f"from_float({x!r}, {m}) = {got}, want {want}")
    return bad[:5]


def continued_fraction_rebuilds(run):
    rng = random.Random(25)
    bad = []
    for _ in range(150):
        fr = Fraction(rng.randint(-10**15, 10**15), rng.randint(1, 10**12))
        kind, terms = run("frac.continued_fraction", [_f(fr)])
        if kind != "ok":
            bad.append(f"cf({fr}) -> {terms}")
            continue
        v = Fraction(terms[-1])
        for t in reversed(terms[:-1]):
            v = t + 1 / v
        if v != fr:
            bad.append(f"cf({fr}) = {terms} rebuilds {v}")
    return bad[:5]


def primes_agree(run):
    bad = []
    kind, ps = run("alg.primes_up_to", [20000])
    if kind != "ok" or ps != _primes(20000):
        bad.append("primes_up_to(20000) differs from trial division")
    for n in (2, 3, 25, 100, 1229, 2262):
        kind, p = run("alg.nth_prime", [n])
        if kind != "ok" or p != _primes(20000)[n - 1]:
            bad.append(f"nth_prime({n}) = {p}")
    return bad


PROPERTIES = [inverse_pairs, roots_power_back, fraction_field_laws, from_float_is_limit_denominator,
              continued_fraction_rebuilds, primes_agree]
