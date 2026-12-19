"""Theme v2.1.1 Math: number theory, fractions and radix.

References are written from the definitions with Python integers and
fractions.Fraction, by methods different from the engine's: trial division
for primality, brute-force search for the Carmichael function and small
modular square roots and CRT solutions, Euler's criterion for residues.
"""
from fractions import Fraction
from math import gcd

# ------------------------------------------------------------------ helpers


def _trial_prime(n: int) -> bool:
    if n < 2:
        return False
    d = 2
    while d * d <= n:
        if n % d == 0:
            return False
        d += 1
    return True


def _trial_factors(n: int) -> list:
    out, d = [], 2
    while d * d <= n:
        e = 0
        while n % d == 0:
            n //= d
            e += 1
        if e:
            out.append([d, e])
        d += 1
    if n > 1:
        out.append([n, 1])
    return out


def _carmichael_brute(n: int) -> int:
    units = [a for a in range(1, n + 1) if gcd(a, n) == 1]
    m = 1
    while any(pow(a, m, n) != 1 % n for a in units):
        m += 1
    return m


def _sqrt_brute(a: int, p: int):
    roots = [x for x in range(p) if x * x % p == a % p]
    return str(min(roots)) if roots else None


def _crt_brute(rs, ms):
    lcm = 1
    for m in ms:
        lcm = lcm * m // gcd(lcm, m)
    for x in range(lcm):
        if all(x % m == r % m for r, m in zip(rs, ms)):
            return [str(x), str(lcm)]
    return None


def _frac_text(f: Fraction) -> str:
    return str(f.numerator) if f.denominator == 1 else f"{f.numerator}/{f.denominator}"


DIGITS = "0123456789abcdefghijklmnopqrstuvwxyz"


def _radix_value(text: str, base: int) -> Fraction:
    neg = text.startswith("-")
    body = text.lstrip("+-")
    whole, _, part = body.partition(".")
    v = Fraction(0)
    for c in whole:
        v = v * base + DIGITS.index(c.lower())
    scale = Fraction(1)
    for c in part:
        scale /= base
        v += DIGITS.index(c.lower()) * scale
    return -v if neg else v


def _radix_text(v: Fraction, base: int, places: int) -> str:
    neg = v < 0
    scaled = abs(v) * base**places
    q, r = divmod(scaled.numerator, scaled.denominator)
    if 2 * r > scaled.denominator or (2 * r == scaled.denominator and q % 2 == 1):
        q += 1
    whole, frac = divmod(q, base**places)

    def digits(n: int, width: int = 0) -> str:
        s = ""
        while n:
            n, d = divmod(n, base)
            s = DIGITS[d] + s
        return s.rjust(width, "0") if width else (s or "0")

    out = digits(whole)
    if places and frac:
        out += "." + digits(frac, places).rstrip("0")
    return ("-" + out) if neg and q else out


P64 = 2**64 - 59          # largest prime below 2^64
P63 = 2**63 - 25          # largest prime below 2^63
M61 = 2**61 - 1           # Mersenne prime
P32A, P32B = 4294967291, 4294967279   # the two largest primes below 2^32

CASES = []

# Primality and factoring against trial division, then known large primes.
for n in list(range(0, 120)) + [7919, 7921, 104729, 999983, 1000001, 2147483647, 4294967297]:
    CASES.append(("alg.is_prime", [n], _trial_prime(n), 0))
for n in [1, 2, 12, 360, 1001, 65536, 999983, 1000001, 4294967297, 600851475143]:
    CASES.append(("alg.prime_factors", [n], _trial_factors(n), 0))
CASES += [
    ("alg.is_prime", [P64], True, 0),
    ("alg.is_prime", [P63], True, 0),
    ("alg.is_prime", [M61], True, 0),
    ("alg.is_prime", [2**64 - 1], False, 0),
    ("alg.is_prime", [P32A * P32B], False, 0),
    ("alg.is_prime", [3825123056546413051], False, 0),     # strong pseudoprime to bases 2..23
    ("alg.prime_factors", [P64], [[P64, 1]], 0),
    ("alg.prime_factors", [P32A * P32B], [[P32B, 1], [P32A, 1]], 0),
    ("alg.prime_factors", [P32A**2], [[P32A, 2]], 0),
    ("alg.prime_factors", [2**64 - 1], [[3, 1], [5, 1], [17, 1], [257, 1], [641, 1], [65537, 1], [6700417, 1]], 0),
    ("alg.prime_factors", [2**63], [[2, 63]], 0),
    ("alg.prime_factors", [3 * M61], [[3, 1], [M61, 1]], 0),
    ("alg.totient", [P64], P64 - 1, 0),
    ("alg.totient", [P32A * P32B], (P32A - 1) * (P32B - 1), 0),
    ("alg.totient", [36], 12, 0),
    ("alg.mobius", [P32A * P32B], 1, 0),
    ("alg.mobius", [P32A**2], 0, 0),
    ("alg.mobius", [30], -1, 0),
    ("alg.divisor_count", [P32A * P32B], 4, 0),
    ("alg.divisor_count", [720720], 240, 0),
    ("alg.divisor_sum", [P64], str(P64 + 1), 0),
    ("alg.divisor_sum", [2**64 - 1], str(4 * 6 * 18 * 258 * 642 * 65538 * 6700418), 0),  # prod (p + 1)
    ("alg.next_prime", [P64 - 1], P64, 0),
    ("alg.next_prime", [M61], 2305843009213693967, 0),
    ("alg.prev_prime", [2**64 - 1], P64, 0),
    ("alg.prev_prime", [2**63], P63, 0),
    ("alg.next_prime", [0], 2, 0),
    ("alg.next_prime", [7919], 7927, 0),
]

# Carmichael function against the definition.
for n in list(range(1, 61)) + [561, 1105, 1729, 4096, 9973]:
    CASES.append(("alg.carmichael", [n], _carmichael_brute(n), 0))
CASES += [
    ("alg.carmichael", [P64], P64 - 1, 0),
    ("alg.carmichael", [2**63], 2**61, 0),
    ("alg.carmichael", [P32A * P32B], (P32A - 1) * (P32B - 1) // gcd(P32A - 1, P32B - 1), 0),
]

# Modular arithmetic on big integers.
BIG_A = 3**200 + 17
BIG_B = -(7**150)
BIG_M = 10**60 + 7
for a, b, m in [(5, 7, 3), (-7, 3, 5), (0, 0, 1), (10**30, 10**30, 97), (BIG_A, BIG_B, BIG_M), (-1, -1, 2**127 - 1)]:
    CASES.append(("int.mod_add", [str(a), str(b), str(m)], str((a + b) % m), 0))
    CASES.append(("int.mod_sub", [str(a), str(b), str(m)], str((a - b) % m), 0))
    CASES.append(("int.mod_mul", [str(a), str(b), str(m)], str((a * b) % m), 0))
CASES.append(("int.mod_mul", [123456789, -987654321, 1000000007], str((123456789 * -987654321) % 1000000007), 0))

# Square roots mod p: brute force for small primes (residues and not).
for p in [2, 3, 5, 7, 13, 17, 41, 97, 113]:
    for a in range(0, p, max(1, p // 7)):
        r = _sqrt_brute(a, p)
        if r is not None:
            CASES.append(("int.mod_sqrt", [a, p], r, 0))
# Large primes: the root of a known square (the smaller of x, p - x).
for p, x in [(998244353, 123456789), (M61, 10**17 + 3), (P64, 2**63 + 11), (2**81 - 51, 3**50)]:   # 2^81 - 51 is prime, below the 3.3e24 bound
    CASES.append(("int.mod_sqrt", [str(x * x % p), str(p)], str(min(x % p, p - x % p)), 0))

# Chinese remainder theorem against brute force.
for rs, ms in [([2, 3, 2], [3, 5, 7]), ([3, 6], [6, 15]), ([0], [1]), ([5], [7]), ([-1, -1], [4, 6]),
               ([1, 2, 3, 4], [5, 7, 9, 11]), ([7, 7], [12, 18])]:
    CASES.append(("int.crt", [rs, ms], _crt_brute(rs, ms), 0))
# Two big coprime moduli: x = 1 + M k with k = (2 - 1) / M mod M61.
CASES.append(("int.crt", [["1", "2"], [str(BIG_M), str(M61)]],
              [str((1 + BIG_M * (pow(BIG_M, -1, M61) % M61)) % (BIG_M * M61)), str(BIG_M * M61)], 0))

# Fractions.
for terms in [[4, 2, 6, 7], [0, 1, 2, 3], [-3, 1, 2], [1], [3, 7, 15, 1, 292], [1] * 40]:
    f = Fraction(terms[-1])
    for t in reversed(terms[:-1]):
        f = t + 1 / f
    CASES.append(("frac.from_continued_fraction", [terms], _frac_text(f), 0))
for base, n in [("2/3", 5), ("-2/3", 3), ("2/3", -4), ("-5/7", -3), ("0", 0), ("0", 5), ("1", 100000),
                ("-1", 99999), ("3/4", 0), ("7", 20), ("1.5", 2)]:
    CASES.append(("frac.pow", [base, n], _frac_text(Fraction(base) ** n), 0))
for a, b in [("1/3", "0.333"), ("2/4", "1/2"), ("-1/2", "-1/3"), ("10", "99/10"), ("0", "-0/5"),
             ("1/3", 0.3333333333333333), (f"1/{10**100}", "0")]:
    want = (Fraction(a) > Fraction(str(b))) - (Fraction(a) < Fraction(str(b)))
    CASES.append(("frac.cmp", [a, b], want, 0))

# Radix with fractional parts.
for text, src, dst, places in [("101.101", 2, 10, 10), ("0.1", 10, 2, 8), ("0.1", 10, 2, 30), ("-ff.8", 16, 10, 3),
                               ("0.5", 10, 3, 4), ("12", 10, 2, 0), ("z.z", 36, 10, 6), ("0.0001", 2, 16, 4),
                               ("3.14159", 10, 16, 12), ("777.777", 8, 2, 20), ("-0.0", 10, 2, 5), (".5", 10, 2, 3),
                               ("1.25", 10, 2, 1), ("1.75", 10, 2, 1), ("0.2", 10, 5, 4)]:
    CASES.append(("base.convert_fraction", [text, src, dst, places], _radix_text(_radix_value(text, src), dst, places), 0))

ERRORS = [
    ("alg.prime_factors", [0], "DOMAIN"),
    ("alg.totient", [0], "DOMAIN"),
    ("alg.carmichael", [0], "DOMAIN"),
    ("alg.carmichael", [-5], "TYPE"),
    ("alg.carmichael", [2.5], "TYPE"),
    ("alg.next_prime", [P64], "LIMIT"),
    ("alg.prev_prime", [2], "DOMAIN"),
    ("int.mod_add", [1, 2], "ARG"),
    ("int.mod_add", [1, 2, 0], "DOMAIN"),
    ("int.mod_mul", [1, 2, -7], "DOMAIN"),
    ("int.mod_sub", ["1.5", 2, 7], "TYPE"),
    ("int.mod_add", ["1_0", 2, 7], "TYPE"),
    ("int.mod_add", [1.5, 2, 7], "TYPE"),
    ("int.mod_add", ["9" * 5000, 2, 7], "LIMIT"),
    ("int.mod_sqrt", [5, 13], "DOMAIN"),          # not a residue
    ("int.mod_sqrt", [4, 15], "DOMAIN"),          # not prime
    ("int.mod_sqrt", [4, 1], "DOMAIN"),
    ("int.mod_sqrt", [4, 0], "DOMAIN"),
    ("int.mod_sqrt", [4, str(10**25 + 13)], "LIMIT"),
    ("int.mod_sqrt", [4, str(2**89 - 1)], "LIMIT"),       # a Mersenne prime above the bound
    ("int.crt", [[1, 2], [4, 6]], "DOMAIN"),      # 1 mod 4 and 2 mod 6 contradict
    ("int.crt", [[1], [4, 6]], "ARG"),
    ("int.crt", [[], []], "ARG"),
    ("int.crt", [[1], [0]], "DOMAIN"),
    ("int.crt", [1, 4], "TYPE"),
    ("int.crt", [[1] * 1001, [2] * 1001], "LIMIT"),
    ("frac.from_continued_fraction", [[1, 0]], "DOMAIN"),
    ("frac.from_continued_fraction", [[1, -2]], "DOMAIN"),
    ("frac.from_continued_fraction", [[]], "ARG"),
    ("frac.from_continued_fraction", [[1.5]], "TYPE"),
    ("frac.from_continued_fraction", [[1] * 10001], "LIMIT"),
    ("frac.pow", ["0", -1], "DIV0"),
    ("frac.pow", ["10", 5000], "LIMIT"),
    ("frac.pow", ["2", 100001], "LIMIT"),
    ("frac.pow", ["2", 1.5], "TYPE"),
    ("frac.cmp", ["1/0", "1"], "DIV0"),
    ("frac.cmp", ["abc", "1"], "TYPE"),
    ("base.convert_fraction", ["1.2", 2, 10, 3], "TYPE"),
    ("base.convert_fraction", ["1.", 10, 2, 3], "TYPE"),
    ("base.convert_fraction", ["", 10, 2, 3], "TYPE"),
    ("base.convert_fraction", ["-", 10, 2, 3], "TYPE"),
    ("base.convert_fraction", ["1_0", 10, 2, 3], "TYPE"),
    ("base.convert_fraction", ["1.1.1", 10, 2, 3], "TYPE"),
    ("base.convert_fraction", ["10", 1, 2, 3], "DOMAIN"),
    ("base.convert_fraction", ["10", 10, 37, 3], "DOMAIN"),
    ("base.convert_fraction", ["10", 10, 2**32 + 2, 3], "DOMAIN"),
    ("base.convert_fraction", ["10", 10, 2, 1001], "LIMIT"),
    ("base.convert_fraction", ["10", 10, 2], "ARG"),
]


def mod_sqrt_roots_square_back(run):
    bad = []
    for p in [10007, 998244353, 2**31 - 1, M61]:
        for a in [2, 3, 5, 10, 12345, p - 1]:
            kind, r = run("int.mod_sqrt", [str(a), str(p)])
            residue = pow(a, (p - 1) // 2, p) == 1
            if residue and (kind != "ok" or int(r) ** 2 % p != a % p or int(r) > p - int(r)):
                bad.append(f"mod_sqrt({a}, {p}) = {kind} {r}")
            if not residue and (kind, r) != ("err", "DOMAIN"):
                bad.append(f"mod_sqrt({a}, {p}) non-residue gave {kind} {r}")
    return bad


def crt_solution_satisfies_every_congruence(run):
    bad = []
    for ms in [[3, 5, 7, 11, 13], [M61, 2**31 - 1, 97], [12, 18, 30], [10**20 + 39, 10**18 + 9]]:
        for seed in range(3):
            rs = [(seed * 7919 + i * 104729) % m for i, m in enumerate(ms)]
            kind, out = run("int.crt", [[str(r) for r in rs], [str(m) for m in ms]])
            if kind == "err":
                consistent = all((rs[i] - rs[j]) % gcd(ms[i], ms[j]) == 0
                                 for i in range(len(ms)) for j in range(len(ms)))
                if consistent:
                    bad.append(f"crt({rs}, {ms}) refused a consistent system")
                continue
            x, lcm = int(out[0]), int(out[1])
            if not 0 <= x < lcm or any(x % m != r % m for r, m in zip(rs, ms)):
                bad.append(f"crt({rs}, {ms}) = {out}")
    return bad


def fast_factoring_agrees_with_products(run):
    bad = []
    primes = [P32A, P32B, 65537, 2147483647, 1000003, 101, 2]
    for i, p in enumerate(primes):
        for q in primes[i:]:
            n = p * q
            if n >= 2**64:
                continue
            kind, fs = run("alg.prime_factors", [n])
            want = [[p, 2]] if p == q else sorted([[p, 1], [q, 1]])
            if kind != "ok" or fs != want:
                bad.append(f"prime_factors({n}) = {fs}")
    return bad


def radix_round_trip(run):
    bad = []
    for text in ["101.0101", "-11.1", "0.000001", "1111111111111111111111.1"]:
        kind, dec = run("base.convert_fraction", [text, 2, 10, 40])
        kind2, back = run("base.convert_fraction", [dec, 10, 2, 40])
        if kind != "ok" or kind2 != "ok" or back != text.lstrip("+"):
            bad.append(f"{text} -> {dec} -> {back}")
    return bad


def large_primes_answer_quickly(run):
    # Trial division took 3.1-4.6 s per call for a prime near 2^64 (v2.1.0).
    import time
    start = time.perf_counter()
    for op in ("alg.is_prime", "alg.prime_factors", "alg.totient", "alg.mobius", "alg.divisor_sum"):
        run(op, [P64])
    elapsed = time.perf_counter() - start
    return [f"five large-prime calls took {elapsed:.2f} s"] if elapsed > 1.0 else []


PROPERTIES = [
    large_primes_answer_quickly,
    mod_sqrt_roots_square_back,
    crt_solution_satisfies_every_congruence,
    fast_factoring_agrees_with_products,
    radix_round_trip,
]
