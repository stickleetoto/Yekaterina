"""Theme v2.1 Math - number theory, exact combinatorics, sequences, polynomials.

Covers the 65 operations of the `alg.` and `disc.` families. Every expected
value is computed here at import time from the definition (Python `math`,
`fractions`, `decimal`, or a reference algorithm that differs from the
engine's), never copied from engine output.

Engine conventions encoded below (read from src/algebra.rs, src/discrete.rs,
src/math_v14.rs):

- Integer arguments of `alg.`/`disc.` counting ops are u64: a negative or a
  fractional number is `TYPE`; a value past 2**64-1 arrives as a float and is
  `TYPE` as well.
- Exact big results are decimal strings; u64/i64 results are JSON integers.
- `alg.combination_exact` returns "0" when k > n, `disc.ncr` returns DOMAIN.
- `alg.ext_gcd` returns the Bezout pair produced by the extended Euclidean
  algorithm (the minimal pair for non-negative inputs).
- `alg.crt_pair` returns [x, lcm] with x in [0, lcm).
- `alg.mod_inverse` result lies in [0, m).
- `alg.synthetic_div` returns {"q": quotient, "r": remainder}.
- `alg.proportion(a, b, c)` solves a/b = c/x, so x = b*c/a.

Limits (LIMIT): factorial/double_factorial/combination/permutation n <= 1e5,
fibonacci n <= 1e6, catalan n <= 20000, alg.stirling2 n,k <= 1000,
prime_count n <= 1e7, harmonic n <= 1e7, geometric_sum n <= 2**31-1,
divisors n <= 1e12 (beyond is DOMAIN), disc ncr-based n <= 1e5,
disc factorial-based n <= 1e4, bell n <= 300, disc.stirling2 n <= 2000,
surjections n,k <= 500, power_set n <= 1e5, pell/jacobsthal/lucas n <= 1e5,
tribonacci n <= 5e4, derangements n <= 1e4.
"""
from __future__ import annotations

import math
import random
import sys
from decimal import Decimal, getcontext
from fractions import Fraction

if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)  # factorial(100000) has 456,574 digits

U64 = 2**64 - 1
I64_MIN = -(2**63)
I64_MAX = 2**63 - 1

# ---------------------------------------------------------------- references


def mr_is_prime(n: int) -> bool:
    """Deterministic Miller-Rabin (valid far beyond 2**64); not trial division."""
    if n < 2:
        return False
    small = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    for p in small:
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in small:
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def next_prime_ref(n: int) -> int:
    m = n + 1
    while not mr_is_prime(m):
        m += 1
    return m


def prev_prime_ref(n: int) -> int:
    m = n - 1
    while not mr_is_prime(m):
        m -= 1
    return m


def sieve_count(n: int) -> int:
    if n < 2:
        return 0
    s = bytearray([1]) * (n + 1)
    s[0] = s[1] = 0
    for p in range(2, math.isqrt(n) + 1):
        if s[p]:
            s[p * p :: p] = bytes(len(range(p * p, n + 1, p)))
    return sum(s)


def trial_factor(n: int) -> list[list[int]]:
    out, p = [], 2
    while p * p <= n:
        if n % p == 0:
            e = 0
            while n % p == 0:
                n //= p
                e += 1
            out.append([p, e])
        p += 1
    if n > 1:
        out.append([n, 1])
    return out


def brute_divisors(n: int) -> list[int]:
    lo, hi = [], []
    for i in range(1, math.isqrt(n) + 1):
        if n % i == 0:
            lo.append(i)
            if i != n // i:
                hi.append(n // i)
    return lo + hi[::-1]


def totient_brute(n: int) -> int:
    return sum(1 for k in range(1, n + 1) if math.gcd(k, n) == 1)


def mobius_from(fs) -> int:
    if any(e > 1 for _, e in fs):
        return 0
    return -1 if len(fs) % 2 else 1


def mat_mul(a, b):
    n, m, p = len(a), len(b), len(b[0])
    return [[sum(a[i][k] * b[k][j] for k in range(m)) for j in range(p)] for i in range(n)]


def mat_pow(m, e):
    r = [[int(i == j) for j in range(len(m))] for i in range(len(m))]
    while e:
        if e & 1:
            r = mat_mul(r, m)
        m = mat_mul(m, m)
        e >>= 1
    return r


def fib(n: int) -> int:  # matrix power, not fast doubling
    return mat_pow([[1, 1], [1, 0]], n)[0][1]


def lucas(n: int) -> int:
    return 2 if n == 0 else fib(n - 1) + fib(n + 1)


def pell(n: int) -> int:
    return mat_pow([[2, 1], [1, 0]], n)[0][1]


def tribonacci(n: int) -> int:
    return mat_pow([[1, 1, 1], [1, 0, 0], [0, 1, 0]], n)[2][0]


def jacobsthal(n: int) -> int:
    return (2**n - (-1) ** n) // 3


def derangements(n: int) -> int:
    d = 1
    for i in range(1, n + 1):
        d = i * d + (-1) ** i
    return d


def bell(n: int) -> int:  # Bell triangle
    row = [1]
    for _ in range(n):
        new = [row[-1]]
        for x in row:
            new.append(new[-1] + x)
        row = new
    return row[0]


def stirling2(n: int, k: int) -> int:  # explicit inclusion-exclusion formula
    if k > n:
        return 0
    return sum((-1) ** i * math.comb(k, i) * (k - i) ** n for i in range(k + 1)) // math.factorial(k)


def surjections_dp(n: int, k: int) -> int:  # Surj(n,k) = k*(Surj(n-1,k)+Surj(n-1,k-1))
    row = [1] + [0] * k
    for _ in range(n):
        row = [0] + [j * (row[j] + row[j - 1]) for j in range(1, k + 1)]
    return row[k]


def lah_rec(n: int, k: int) -> int:  # L(m+1,j) = (m+j) L(m,j) + L(m,j-1)
    row = [1] + [0] * k
    for m in range(n):
        row = [0] + [(m + j) * row[j] + row[j - 1] for j in range(1, k + 1)]
    return row[k]


def lah_closed(n: int, k: int) -> int:
    if k == 0:
        return int(n == 0)
    if k > n:
        return 0
    return math.comb(n - 1, k - 1) * math.factorial(n) // math.factorial(k)


def multinomial(counts) -> int:
    r, total = 1, 0
    for c in counts:
        total += c
        r *= math.comb(total, c)
    return r


def double_factorial(n: int) -> int:
    return math.prod(range(n, 0, -2)) if n > 0 else 1


def egcd_iter(a: int, b: int):
    """Classical iterative extended Euclid; returns (g, x, y)."""
    old_r, r = a, b
    old_s, s = 1, 0
    old_t, t = 0, 1
    while r:
        q = old_r // r
        old_r, r = r, old_r - q * r
        old_s, s = s, old_s - q * s
        old_t, t = t, old_t - q * t
    return [old_r, old_s, old_t]


def crt_ref(r1, m1, r2, m2):
    g = math.gcd(m1, m2)
    if (r2 - r1) % g:
        return None
    lcm = m1 // g * m2
    if lcm <= 10**6:  # brute force where cheap
        x = next(x for x in range(lcm) if (x - r1) % m1 == 0 and (x - r2) % m2 == 0)
    else:
        t = ((r2 - r1) // g * pow(m1 // g, -1, m2 // g)) % (m2 // g)
        x = (r1 + m1 * t) % lcm
    assert (x - r1) % m1 == 0 and (x - r2) % m2 == 0 and 0 <= x < lcm
    return [x, lcm]


def digital_root_loop(s: str) -> int:
    while len(s) > 1:
        s = str(sum(int(c) for c in s))
    return int(s)


def collatz(n: int) -> int:
    steps = 0
    while n != 1:
        n = n // 2 if n % 2 == 0 else 3 * n + 1
        steps += 1
    return steps


def poly_div_linear(coeffs, root):
    """Long division by (x - root) with exact fractions."""
    num = [Fraction(c) for c in coeffs]
    q = []
    for i in range(len(num) - 1):
        lead = num[i]
        q.append(lead)
        num[i + 1] += lead * Fraction(root)
    return [float(x) for x in q], float(num[-1])


def series_sum(a, step, n, geometric=False):
    a, step = Fraction(a), Fraction(step)
    total, term = Fraction(0), a
    for _ in range(n):
        total += term
        term = term * step if geometric else term + step
    return float(total)


def rel(x: float, k: float = 1e-12) -> float:
    return k * max(1.0, abs(x))


# Sanity checks of the reference algorithms against direct definitions.
_F = [0, 1]
for _ in range(60):
    _F.append(_F[-1] + _F[-2])
assert all(fib(i) == _F[i] for i in range(60))
_T = [0, 0, 1]
for _ in range(40):
    _T.append(_T[-1] + _T[-2] + _T[-3])
assert all(tribonacci(i) == _T[i] for i in range(40))
assert all(lah_rec(n, k) == lah_closed(n, k) for n in range(12) for k in range(12))
assert all(surjections_dp(n, k) == math.factorial(k) * stirling2(n, k) for n in range(10) for k in range(10))
assert all(derangements(n) == round(math.factorial(n) / math.e) for n in range(1, 15))
assert [bell(i) for i in range(7)] == [1, 1, 2, 5, 15, 52, 203]

# Known factorizations (each prime verified with Miller-Rabin below).
F_2_64_1 = [[3, 1], [5, 1], [17, 1], [257, 1], [641, 1], [65537, 1], [6700417, 1]]
F_EULER3 = [[71, 1], [839, 1], [1471, 1], [6857, 1]]  # 600851475143
M61 = 2**61 - 1
LARGEST_U64_PRIME = 18446744073709551557
for _fs in (F_2_64_1, F_EULER3):
    assert all(mr_is_prime(p) for p, _ in _fs)
assert math.prod(p**e for p, e in F_2_64_1) == U64
assert math.prod(p**e for p, e in F_EULER3) == 600851475143
assert mr_is_prime(M61) and mr_is_prime(LARGEST_U64_PRIME)
assert all(not mr_is_prime(m) for m in range(LARGEST_U64_PRIME + 1, 2**64))


def sigma_from(fs) -> int:
    return math.prod((p ** (e + 1) - 1) // (p - 1) for p, e in fs)


def phi_from(fs) -> int:
    return math.prod(p ** (e - 1) * (p - 1) for p, e in fs)


def tau_from(fs) -> int:
    return math.prod(e + 1 for _, e in fs)


HCN = 963761198400  # highly composite, 6720 divisors, < 1e12
HCN_DIVS = brute_divisors(HCN)
TEN12_DIVS = brute_divisors(10**12)
P_BELOW_1E12 = prev_prime_ref(10**12)

# Boundaries of u64-valued results.
TRI_MAX = math.isqrt(2 * U64)
while TRI_MAX * (TRI_MAX + 1) // 2 > U64:
    TRI_MAX -= 1
SQPYR_MAX = int(round((3 * U64) ** (1 / 3)))
while SQPYR_MAX * (SQPYR_MAX + 1) * (2 * SQPYR_MAX + 1) // 6 > U64:
    SQPYR_MAX -= 1
while (SQPYR_MAX + 1) * (SQPYR_MAX + 2) * (2 * SQPYR_MAX + 3) // 6 <= U64:
    SQPYR_MAX += 1

getcontext().prec = 60


def H(n: int) -> float:
    return math.fsum(1.0 / k for k in range(1, n + 1)) if n > 1000 else float(sum(Fraction(1, k) for k in range(1, n + 1)))


# ------------------------------------------------------------------- CASES

S = str  # big-integer results are decimal strings

CASES = [
    # alg.arithmetic_sum(first, diff, n)
    ("alg.arithmetic_sum", [3, 2, 10], series_sum(3, 2, 10), 0.0),
    ("alg.arithmetic_sum", [10, -3, 7], series_sum(10, -3, 7), 0.0),
    ("alg.arithmetic_sum", [0.5, 0.25, 4], series_sum(0.5, 0.25, 4), 0.0),
    ("alg.arithmetic_sum", [5, 7, 0], 0.0, 0.0),
    ("alg.arithmetic_sum", [1, 1, 10**6], float(10**6 * (10**6 + 1) // 2), 0.0),
    # alg.catalan
    ("alg.catalan", [0], "1", 0),
    ("alg.catalan", [10], S(math.comb(20, 10) // 11), 0),
    ("alg.catalan", [35], S(math.comb(70, 35) // 36), 0),
    ("alg.catalan", [20000], S(math.comb(40000, 20000) // 20001), 0),
    # alg.ceil_div
    ("alg.ceil_div", [7, 2], -(-7 // 2), 0),
    ("alg.ceil_div", [-7, 2], -(7 // 2), 0),
    ("alg.ceil_div", [7, -2], -(-7 // -2), 0),
    ("alg.ceil_div", [-7, -2], -(7 // -2), 0),
    ("alg.ceil_div", [0, 5], 0, 0),
    ("alg.ceil_div", [2**62 + 1, 3], -(-(2**62 + 1) // 3), 0),
    ("alg.ceil_div", [I64_MIN, 1], I64_MIN, 0),
    # alg.combination_exact
    ("alg.combination_exact", [5, 2], S(math.comb(5, 2)), 0),
    ("alg.combination_exact", [0, 0], "1", 0),
    ("alg.combination_exact", [5, 7], "0", 0),
    ("alg.combination_exact", [100000, 50000], S(math.comb(100000, 50000)), 0),
    ("alg.combination_exact", [100000, 99999], "100000", 0),
    # alg.crt_pair
    ("alg.crt_pair", [2, 3, 3, 5], crt_ref(2, 3, 3, 5), 0),
    ("alg.crt_pair", [2, 4, 4, 6], crt_ref(2, 4, 4, 6), 0),
    ("alg.crt_pair", [-1, 7, 3, 11], crt_ref(-1, 7, 3, 11), 0),
    ("alg.crt_pair", [0, 1, 0, 1], [0, 1], 0),
    ("alg.crt_pair", [123456, 2**31 - 1, 654321, 2**31 + 11], crt_ref(123456, 2**31 - 1, 654321, 2**31 + 11), 0),
    # alg.divisor_count
    ("alg.divisor_count", [12], len(brute_divisors(12)), 0),
    ("alg.divisor_count", [1], 1, 0),
    ("alg.divisor_count", [HCN], len(HCN_DIVS), 0),
    ("alg.divisor_count", [U64], tau_from(F_2_64_1), 0),
    ("alg.divisor_count", [2**63], 64, 0),
    # alg.divisor_sum
    ("alg.divisor_sum", [12], S(sum(brute_divisors(12))), 0),
    ("alg.divisor_sum", [1], "1", 0),
    ("alg.divisor_sum", [HCN], S(sum(HCN_DIVS)), 0),
    ("alg.divisor_sum", [U64], S(sigma_from(F_2_64_1)), 0),
    ("alg.divisor_sum", [M61], S(M61 + 1), 0),
    # alg.divisors
    ("alg.divisors", [12], brute_divisors(12), 0),
    ("alg.divisors", [1], [1], 0),
    ("alg.divisors", [10**12], TEN12_DIVS, 0),
    ("alg.divisors", [HCN], HCN_DIVS, 0),
    ("alg.divisors", [P_BELOW_1E12], [1, P_BELOW_1E12], 0),
    # alg.double_factorial
    ("alg.double_factorial", [0], "1", 0),
    ("alg.double_factorial", [1], "1", 0),
    ("alg.double_factorial", [7], S(7 * 5 * 3), 0),
    ("alg.double_factorial", [8], S(8 * 6 * 4 * 2), 0),
    ("alg.double_factorial", [100000], S(double_factorial(100000)), 0),
    # alg.ext_gcd
    ("alg.ext_gcd", [240, 46], egcd_iter(240, 46), 0),
    ("alg.ext_gcd", [0, 5], egcd_iter(0, 5), 0),
    ("alg.ext_gcd", [5, 0], egcd_iter(5, 0), 0),
    ("alg.ext_gcd", [1, 1], egcd_iter(1, 1), 0),
    ("alg.ext_gcd", [2**62, 3**39], egcd_iter(2**62, 3**39), 0),
    # alg.factorial
    ("alg.factorial", [0], "1", 0),
    ("alg.factorial", [1], "1", 0),
    ("alg.factorial", [25], S(math.factorial(25)), 0),
    ("alg.factorial", [100000], S(math.factorial(100000)), 0),
    # alg.fibonacci
    ("alg.fibonacci", [0], "0", 0),
    ("alg.fibonacci", [1], "1", 0),
    ("alg.fibonacci", [93], S(fib(93)), 0),
    ("alg.fibonacci", [1000], S(fib(1000)), 0),
    ("alg.fibonacci", [1_000_000], S(fib(1_000_000)), 0),
    # alg.floor_div
    ("alg.floor_div", [7, 2], 7 // 2, 0),
    ("alg.floor_div", [-7, 2], -7 // 2, 0),
    ("alg.floor_div", [7, -2], 7 // -2, 0),
    ("alg.floor_div", [-7, -2], -7 // -2, 0),
    ("alg.floor_div", [0, -3], 0, 0),
    ("alg.floor_div", [2**62 + 1, -3], (2**62 + 1) // -3, 0),
    ("alg.floor_div", [I64_MIN, 1], I64_MIN, 0),
    # alg.gcd_many
    ("alg.gcd_many", [[12, 18, 24]], S(math.gcd(12, 18, 24)), 0),
    ("alg.gcd_many", [[-12, 18]], "6", 0),
    ("alg.gcd_many", [[0, 0]], "0", 0),
    ("alg.gcd_many", [[-7]], "7", 0),
    ("alg.gcd_many", [["123456789012345678901234567890", "987654321098765432109876543210"]],
     S(math.gcd(123456789012345678901234567890, 987654321098765432109876543210)), 0),
    ("alg.gcd_many", [[S(2**100 * 3**5), S(2**90 * 3**7 * 5), 2**62]], S(math.gcd(2**100 * 3**5, 2**90 * 3**7 * 5, 2**62)), 0),
    # alg.geometric_sum
    ("alg.geometric_sum", [1, 2, 10], series_sum(1, 2, 10, True), 0.0),
    ("alg.geometric_sum", [3, 1, 5], 15.0, 0.0),
    ("alg.geometric_sum", [2, 0.5, 10], series_sum(2, 0.5, 10, True), 0.0),
    ("alg.geometric_sum", [5, -1, 3], series_sum(5, -1, 3, True), 0.0),
    ("alg.geometric_sum", [4, 3, 0], 0.0, 0.0),
    ("alg.geometric_sum", [1.5, 1.1, 20], series_sum(1.5, Fraction(11, 10), 20, True), rel(series_sum(1.5, Fraction(11, 10), 20, True))),
    # alg.harmonic_number: tol for n=1e6 is the naive-summation bound n*u*H(n)
    ("alg.harmonic_number", [0], 0.0, 0.0),
    ("alg.harmonic_number", [1], 1.0, 0.0),
    ("alg.harmonic_number", [10], float(Fraction(7381, 2520)), 1e-15),
    ("alg.harmonic_number", [10**6], H(10**6), 10**6 * 2**-53 * H(10**6)),
    # alg.is_prime
    ("alg.is_prime", [0], False, 0),
    ("alg.is_prime", [1], False, 0),
    ("alg.is_prime", [2], True, 0),
    ("alg.is_prime", [97], True, 0),
    ("alg.is_prime", [91], False, 0),
    ("alg.is_prime", [M61], True, 0),
    ("alg.is_prime", [LARGEST_U64_PRIME], True, 0),
    ("alg.is_prime", [U64], False, 0),
    # alg.lcm_many
    ("alg.lcm_many", [[4, 6]], "12", 0),
    ("alg.lcm_many", [[0, 5]], "0", 0),
    ("alg.lcm_many", [[-4, 6]], "12", 0),
    ("alg.lcm_many", [list(range(1, 51))], S(math.lcm(*range(1, 51))), 0),
    ("alg.lcm_many", [[S(2**70), S(3**50), 1]], S(2**70 * 3**50), 0),
    # alg.mobius
    ("alg.mobius", [1], 1, 0),
    ("alg.mobius", [2], -1, 0),
    ("alg.mobius", [6], 1, 0),
    ("alg.mobius", [12], 0, 0),
    ("alg.mobius", [30], -1, 0),
    ("alg.mobius", [U64], mobius_from(F_2_64_1), 0),
    ("alg.mobius", [2**63], 0, 0),
    # alg.mod_inverse
    ("alg.mod_inverse", [3, 11], pow(3, -1, 11), 0),
    ("alg.mod_inverse", [10, 17], pow(10, -1, 17), 0),
    ("alg.mod_inverse", [-3, 7], pow(-3, -1, 7), 0),
    ("alg.mod_inverse", [1, 1], 0, 0),
    ("alg.mod_inverse", [123456789, M61], pow(123456789, -1, M61), 0),
    ("alg.mod_inverse", [I64_MAX, M61], pow(I64_MAX, -1, M61), 0),
    # alg.mod_pow
    ("alg.mod_pow", [4, 13, 497], pow(4, 13, 497), 0),
    ("alg.mod_pow", [2, 10**18, 10**9 + 7], pow(2, 10**18, 10**9 + 7), 0),
    ("alg.mod_pow", [0, 0, 7], pow(0, 0, 7), 0),
    ("alg.mod_pow", [U64 - 1, 3, U64], pow(U64 - 1, 3, U64), 0),
    ("alg.mod_pow", [U64, U64, U64 - 1], pow(U64, U64, U64 - 1), 0),
    # alg.next_prime
    ("alg.next_prime", [0], 2, 0),
    ("alg.next_prime", [1], 2, 0),
    ("alg.next_prime", [2], 3, 0),
    ("alg.next_prime", [13], 17, 0),
    ("alg.next_prime", [10**15], next_prime_ref(10**15), 0),
    ("alg.next_prime", [M61 - 1], M61, 0),
    # alg.permutation_exact
    ("alg.permutation_exact", [5, 2], S(math.perm(5, 2)), 0),
    ("alg.permutation_exact", [5, 0], "1", 0),
    ("alg.permutation_exact", [0, 0], "1", 0),
    ("alg.permutation_exact", [5, 5], "120", 0),
    ("alg.permutation_exact", [100000, 3], S(math.perm(100000, 3)), 0),
    ("alg.permutation_exact", [100000, 100000], S(math.factorial(100000)), 0),
    # alg.poly_derivative
    ("alg.poly_derivative", [[3, 2, 1]], [6.0, 2.0], 0.0),
    ("alg.poly_derivative", [[5]], [0.0], 0.0),
    ("alg.poly_derivative", [[1, 0, 0, 0]], [3.0, 0.0, 0.0], 0.0),
    ("alg.poly_derivative", [[0.5, -1.5, 2, 7]], [1.5, -3.0, 2.0], 0.0),
    # alg.poly_eval
    ("alg.poly_eval", [[1, -3, 2], 2], 0.0, 0.0),
    ("alg.poly_eval", [[1, -3, 2], 0.5], float(Fraction(1, 4) - Fraction(3, 2) + 2), 0.0),
    ("alg.poly_eval", [[7], 1e300], 7.0, 0.0),
    ("alg.poly_eval", [[2, 0, 0, -1], -3], float(2 * (-27) - 1), 0.0),
    ("alg.poly_eval", [[1, 0], 0], 0.0, 0.0),
    # alg.poly_integral (optional constant last)
    ("alg.poly_integral", [[3, 2, 1]], [1.0, 1.0, 1.0, 0.0], 0.0),
    ("alg.poly_integral", [[3, 2, 1], 5], [1.0, 1.0, 1.0, 5.0], 0.0),
    ("alg.poly_integral", [[6]], [6.0, 0.0], 0.0),
    ("alg.poly_integral", [[1, 1]], [0.5, 1.0, 0.0], 0.0),
    # alg.prev_prime
    ("alg.prev_prime", [3], 2, 0),
    ("alg.prev_prime", [4], 3, 0),
    ("alg.prev_prime", [100], 97, 0),
    ("alg.prev_prime", [10**15], prev_prime_ref(10**15), 0),
    ("alg.prev_prime", [M61 + 1], M61, 0),
    # alg.prime_count
    ("alg.prime_count", [0], 0, 0),
    ("alg.prime_count", [1], 0, 0),
    ("alg.prime_count", [2], 1, 0),
    ("alg.prime_count", [100], sieve_count(100), 0),
    ("alg.prime_count", [10**7], sieve_count(10**7), 0),
    # alg.prime_factors
    ("alg.prime_factors", [1], [], 0),
    ("alg.prime_factors", [360], trial_factor(360), 0),
    ("alg.prime_factors", [600851475143], F_EULER3, 0),
    ("alg.prime_factors", [U64], F_2_64_1, 0),
    ("alg.prime_factors", [2**63], [[2, 63]], 0),
    ("alg.prime_factors", [M61], [[M61, 1]], 0),
    # alg.quadratic_roots (ascending)
    ("alg.quadratic_roots", [1, -3, 2], [1.0, 2.0], 0.0),
    ("alg.quadratic_roots", [1, 2, 1], [-1.0, -1.0], 0.0),
    ("alg.quadratic_roots", [1, 0, -2], [-math.sqrt(2), math.sqrt(2)], 4e-16),
    ("alg.quadratic_roots", [2, 0, 0], [0.0, 0.0], 0.0),
    ("alg.quadratic_roots", [-1, 0, 4], [-2.0, 2.0], 0.0),
    # alg.square_pyramidal
    ("alg.square_pyramidal", [0], 0, 0),
    ("alg.square_pyramidal", [1], 1, 0),
    ("alg.square_pyramidal", [10], sum(i * i for i in range(11)), 0),
    ("alg.square_pyramidal", [SQPYR_MAX], SQPYR_MAX * (SQPYR_MAX + 1) * (2 * SQPYR_MAX + 1) // 6, 0),
    # alg.stirling2
    ("alg.stirling2", [5, 2], S(stirling2(5, 2)), 0),
    ("alg.stirling2", [0, 0], "1", 0),
    ("alg.stirling2", [5, 0], "0", 0),
    ("alg.stirling2", [3, 5], "0", 0),
    ("alg.stirling2", [1000, 500], S(stirling2(1000, 500)), 0),
    # alg.synthetic_div
    ("alg.synthetic_div", [[1, -6, 11, -6], 1], dict(zip("qr", poly_div_linear([1, -6, 11, -6], 1))), 0.0),
    ("alg.synthetic_div", [[2, 0, -1], 3], dict(zip("qr", poly_div_linear([2, 0, -1], 3))), 0.0),
    ("alg.synthetic_div", [[1, 5], -5], {"q": [1.0], "r": 0.0}, 0.0),
    ("alg.synthetic_div", [[1, 0, 0, 0, -1], 0.5], dict(zip("qr", poly_div_linear([1, 0, 0, 0, -1], 0.5))), 0.0),
    # alg.totient
    ("alg.totient", [1], 1, 0),
    ("alg.totient", [9], totient_brute(9), 0),
    ("alg.totient", [36], totient_brute(36), 0),
    ("alg.totient", [M61], M61 - 1, 0),
    ("alg.totient", [U64], phi_from(F_2_64_1), 0),
    # alg.triangular
    ("alg.triangular", [0], 0, 0),
    ("alg.triangular", [1], 1, 0),
    ("alg.triangular", [10], 55, 0),
    ("alg.triangular", [TRI_MAX], TRI_MAX * (TRI_MAX + 1) // 2, 0),
    # alg.linear_root / alg.proportion
    ("alg.linear_root", [2, -8], 4.0, 0.0),
    ("alg.linear_root", [-3, 9], 3.0, 0.0),
    ("alg.linear_root", [5, 0], 0.0, 0.0),
    ("alg.linear_root", [1e-300, 1], -1e300, rel(1e300, 1e-15)),
    ("alg.linear_root", [4, 1], -0.25, 0.0),
    ("alg.proportion", [2, 4, 3], float(Fraction(4) * 3 / 2), 0.0),
    ("alg.proportion", [1, 1, 1], 1.0, 0.0),
    ("alg.proportion", [-2, 4, 3], -6.0, 0.0),
    ("alg.proportion", [3, 0, 7], 0.0, 0.0),
    ("alg.proportion", [1e-10, 1e10, 2], 2e20, rel(2e20, 1e-15)),
    # disc.bell
    ("disc.bell", [0], "1", 0),
    ("disc.bell", [1], "1", 0),
    ("disc.bell", [5], "52", 0),
    ("disc.bell", [300], S(bell(300)), 0),
    # disc.central_binomial
    ("disc.central_binomial", [0], "1", 0),
    ("disc.central_binomial", [10], S(math.comb(20, 10)), 0),
    ("disc.central_binomial", [50000], S(math.comb(100000, 50000)), 0),
    # disc.circular_permutations
    ("disc.circular_permutations", [1], "1", 0),
    ("disc.circular_permutations", [5], "24", 0),
    ("disc.circular_permutations", [10001], S(math.factorial(10000)), 0),
    # disc.collatz_steps
    ("disc.collatz_steps", [1], 0, 0),
    ("disc.collatz_steps", [27], collatz(27), 0),
    ("disc.collatz_steps", [837799], collatz(837799), 0),
    ("disc.collatz_steps", [2**60], 60, 0),
    ("disc.collatz_steps", [2**53 + 1], collatz(2**53 + 1), 0),
    # disc.compositions
    ("disc.compositions", [5, 2], S(math.comb(4, 1)), 0),
    ("disc.compositions", [5, 5], "1", 0),
    ("disc.compositions", [5, 1], "1", 0),
    ("disc.compositions", [100000, 3], S(math.comb(99999, 2)), 0),
    # disc.derangements
    ("disc.derangements", [0], "1", 0),
    ("disc.derangements", [1], "0", 0),
    ("disc.derangements", [5], "44", 0),
    ("disc.derangements", [10000], S(derangements(10000)), 0),
    # disc.digit_sum
    ("disc.digit_sum", [12345], 15, 0),
    ("disc.digit_sum", ["0"], 0, 0),
    ("disc.digit_sum", [U64], sum(map(int, str(U64))), 0),
    ("disc.digit_sum", ["12345678901234567890123"], sum(map(int, "12345678901234567890123")), 0),
    ("disc.digit_sum", ["9" * 1_000_000], 9_000_000, 0),
    # disc.digital_root
    ("disc.digital_root", [0], 0, 0),
    ("disc.digital_root", [9], 9, 0),
    ("disc.digital_root", [18], 9, 0),
    ("disc.digital_root", [12345], digital_root_loop("12345"), 0),
    ("disc.digital_root", ["000"], 0, 0),
    ("disc.digital_root", ["98765432109876543210987"], digital_root_loop("98765432109876543210987"), 0),
    # disc.handshake
    ("disc.handshake", [0], "0", 0),
    ("disc.handshake", [1], "0", 0),
    ("disc.handshake", [10], S(math.comb(10, 2)), 0),
    ("disc.handshake", [U64], S(math.comb(U64, 2)), 0),
    # disc.hexagonal
    ("disc.hexagonal", [0], "0", 0),
    ("disc.hexagonal", [1], "1", 0),
    ("disc.hexagonal", [5], "45", 0),
    ("disc.hexagonal", [10**15], S(10**15 * (2 * 10**15 - 1)), 0),
    # disc.jacobsthal
    ("disc.jacobsthal", [0], "0", 0),
    ("disc.jacobsthal", [1], "1", 0),
    ("disc.jacobsthal", [10], S(jacobsthal(10)), 0),
    ("disc.jacobsthal", [100000], S(jacobsthal(100000)), 0),
    # disc.lah
    ("disc.lah", [3, 2], S(lah_rec(3, 2)), 0),
    ("disc.lah", [0, 0], "1", 0),
    ("disc.lah", [5, 0], "0", 0),
    ("disc.lah", [3, 5], "0", 0),
    ("disc.lah", [300, 150], S(lah_rec(300, 150)), 0),
    ("disc.lah", [10000, 9999], S(lah_closed(10000, 9999)), 0),
    # disc.lattice_paths
    ("disc.lattice_paths", [2, 2], "6", 0),
    ("disc.lattice_paths", [0, 0], "1", 0),
    ("disc.lattice_paths", [0, 5], "1", 0),
    ("disc.lattice_paths", [50000, 50000], S(math.comb(100000, 50000)), 0),
    # disc.lucas
    ("disc.lucas", [0], "2", 0),
    ("disc.lucas", [1], "1", 0),
    ("disc.lucas", [10], "123", 0),
    ("disc.lucas", [100000], S(lucas(100000)), 0),
    # disc.multinomial
    ("disc.multinomial", [[2, 1, 1]], "12", 0),
    ("disc.multinomial", [[0]], "1", 0),
    ("disc.multinomial", [[5]], "1", 0),
    ("disc.multinomial", [[3, 3, 3]], S(multinomial([3, 3, 3])), 0),
    ("disc.multinomial", [[5000, 5000]], S(math.comb(10000, 5000)), 0),
    # disc.multiset
    ("disc.multiset", [3, 2], "6", 0),
    ("disc.multiset", [0, 0], "1", 0),
    ("disc.multiset", [1, 100], "1", 0),
    ("disc.multiset", [5, 0], "1", 0),
    ("disc.multiset", [50000, 50001], S(math.comb(100000, 50001)), 0),
    # disc.ncr
    ("disc.ncr", [5, 2], "10", 0),
    ("disc.ncr", [0, 0], "1", 0),
    ("disc.ncr", [100000, 50000], S(math.comb(100000, 50000)), 0),
    ("disc.ncr", [100000, 0], "1", 0),
    # disc.pell
    ("disc.pell", [0], "0", 0),
    ("disc.pell", [1], "1", 0),
    ("disc.pell", [5], "29", 0),
    ("disc.pell", [100000], S(pell(100000)), 0),
    # disc.pentagonal
    ("disc.pentagonal", [0], "0", 0),
    ("disc.pentagonal", [1], "1", 0),
    ("disc.pentagonal", [5], "35", 0),
    ("disc.pentagonal", [10**15], S(10**15 * (3 * 10**15 - 1) // 2), 0),
    # disc.power_set_count
    ("disc.power_set_count", [0], "1", 0),
    ("disc.power_set_count", [10], "1024", 0),
    ("disc.power_set_count", [100000], S(2**100000), 0),
    # disc.stirling2
    ("disc.stirling2", [5, 3], "25", 0),
    ("disc.stirling2", [0, 0], "1", 0),
    ("disc.stirling2", [3, 5], "0", 0),
    ("disc.stirling2", [500, 250], S(stirling2(500, 250)), 0),
    ("disc.stirling2", [2000, 3], S(stirling2(2000, 3)), 0),
    # disc.sum_cubes
    ("disc.sum_cubes", [0], "0", 0),
    ("disc.sum_cubes", [1], "1", 0),
    ("disc.sum_cubes", [10], S(sum(i**3 for i in range(11))), 0),
    ("disc.sum_cubes", [10**15], S((10**15 * (10**15 + 1) // 2) ** 2), 0),
    # disc.sum_squares
    ("disc.sum_squares", [0], "0", 0),
    ("disc.sum_squares", [10], S(sum(i * i for i in range(11))), 0),
    ("disc.sum_squares", [10**15], S(10**15 * (10**15 + 1) * (2 * 10**15 + 1) // 6), 0),
    # disc.surjections
    ("disc.surjections", [3, 2], "6", 0),
    ("disc.surjections", [0, 0], "1", 0),
    ("disc.surjections", [3, 0], "0", 0),
    ("disc.surjections", [2, 3], "0", 0),
    ("disc.surjections", [200, 100], S(surjections_dp(200, 100)), 0),
    ("disc.surjections", [500, 2], S(2**500 - 2), 0),
    # disc.tetrahedral
    ("disc.tetrahedral", [0], "0", 0),
    ("disc.tetrahedral", [1], "1", 0),
    ("disc.tetrahedral", [10], S(sum(i * (i + 1) // 2 for i in range(11))), 0),
    ("disc.tetrahedral", [10**15], S(math.comb(10**15 + 2, 3)), 0),
    # disc.triangular
    ("disc.triangular", [0], "0", 0),
    ("disc.triangular", [10], "55", 0),
    ("disc.triangular", [U64 - 1], S(math.comb(U64, 2)), 0),
    # disc.tribonacci
    ("disc.tribonacci", [0], "0", 0),
    ("disc.tribonacci", [1], "0", 0),
    ("disc.tribonacci", [2], "1", 0),
    ("disc.tribonacci", [10], S(_T[10]), 0),
    ("disc.tribonacci", [50000], S(tribonacci(50000)), 0),
    # disc.weak_compositions
    ("disc.weak_compositions", [3, 2], "4", 0),
    ("disc.weak_compositions", [0, 3], "1", 0),
    ("disc.weak_compositions", [5, 1], "1", 0),
    ("disc.weak_compositions", [50000, 50001], S(math.comb(100000, 50000)), 0),
]

# Correct expectations the engine does not meet (kept out of CASES/ERRORS so the
# file passes; each is reported). (op, args, engine value, correct value, why)
CASES.append(("disc.hexagonal", [2**63], S(2**63 * (2 * 2**63 - 1)), 0))  # 2n-1 = 2**64-1 still fits

_WRAP = "u64 intermediate wraps (release build has no overflow checks) before widening to BigUint"
# Found by this file, fixed in v2.1 (src/fixes_v2.rs) and now checked by
# verify/themes/math_fixes.py. Kept as the record of what was wrong.
FIXED_IN_V2_1: list[tuple] = [
    ("alg.mod_pow", [5, 0, 1], 1, pow(5, 0, 1),
     "accumulator starts at 1 and is never reduced when exponent is 0; x mod 1 is always 0 (result must lie in [0, m))"),
    ("alg.mod_pow", [0, 0, 1], 1, pow(0, 0, 1), "same as above"),
    ("alg.floor_div", [I64_MIN, -1], "no response: num-integer div_floor panics 'attempt to divide with overflow' "
     "in a tokio worker, the request never answers (client timeout)", 2**63,
     "i64::MIN / -1 overflows i64; must return LIMIT (or the exact 2**63), not panic"),
    ("alg.ceil_div", [I64_MIN, -1], "no response: div_ceil panics 'attempt to divide with overflow', request times out",
     2**63, "same overflow as floor_div"),
    ("disc.pentagonal", [2**63], "42535295865117307928310139910543638528",
     S(2**63 * (3 * 2**63 - 1) // 2), "3*n-1 computed in u64: " + _WRAP),
    ("disc.pentagonal", [U64], "170141183460469231685570443531610226690",
     S(U64 * (3 * U64 - 1) // 2), "3*n-1 computed in u64: " + _WRAP),
    ("disc.hexagonal", [U64], "340282366920938463389587631136930004995",
     S(U64 * (2 * U64 - 1)), "2*n-1 computed in u64: " + _WRAP),
    ("disc.sum_squares", [2**63], "14178431955039102645844503982466138112",
     S(2**63 * (2**63 + 1) * (2**64 + 1) // 6), "2*n+1 computed in u64: " + _WRAP),
    ("disc.sum_squares", [U64], "0", S(U64 * (U64 + 1) * (2 * U64 + 1) // 6), "n+1 computed in u64: " + _WRAP),
    ("disc.sum_cubes", [U64], "0", S((U64 * (U64 + 1) // 2) ** 2), "n+1 computed in u64: " + _WRAP),
    ("disc.triangular", [U64], "0", S(U64 * (U64 + 1) // 2), "n+1 computed in u64: " + _WRAP),
    ("disc.tetrahedral", [U64], "0", S(math.comb(U64 + 2, 3)), "n+1, n+2 computed in u64: " + _WRAP),
    ("disc.tetrahedral", [U64 - 1], "0", S(math.comb(U64 + 1, 3)), "n+2 computed in u64: " + _WRAP),
    ("alg.square_pyramidal", [U64], 3074457345618258602, "LIMIT (true value "
     + S(U64 * (U64 + 1) * (2 * U64 + 1) // 6) + " exceeds u64)",
     "n*(n+1)*(2n+1) overflows u128 and wraps, so the u64 range check passes on a garbage value; "
     "n = 2**43 is caught correctly"),
]

# ------------------------------------------------------------------- ERRORS

ARITY = {
    "alg.arithmetic_sum": [1, 2], "alg.catalan": [], "alg.ceil_div": [7], "alg.combination_exact": [5],
    "alg.crt_pair": [1, 2, 3], "alg.divisor_count": [], "alg.divisor_sum": [1, 2], "alg.divisors": [],
    "alg.double_factorial": [3, 4], "alg.ext_gcd": [4], "alg.factorial": [], "alg.fibonacci": [1, 2],
    "alg.floor_div": [7, 2, 1], "alg.gcd_many": [[4], [6]], "alg.geometric_sum": [1, 2],
    "alg.harmonic_number": [], "alg.is_prime": [2, 3], "alg.lcm_many": [], "alg.mobius": [],
    "alg.mod_inverse": [3], "alg.mod_pow": [2, 3], "alg.next_prime": [], "alg.permutation_exact": [5],
    "alg.poly_derivative": [], "alg.poly_eval": [[1, 2]], "alg.poly_integral": [[1], 0, 1],
    "alg.prev_prime": [], "alg.prime_count": [10, 20], "alg.prime_factors": [], "alg.quadratic_roots": [1, 2],
    "alg.square_pyramidal": [], "alg.stirling2": [5], "alg.synthetic_div": [[1, 2]], "alg.totient": [],
    "alg.triangular": [1, 2], "alg.linear_root": [1], "alg.proportion": [1, 2],
    "disc.bell": [], "disc.central_binomial": [1, 2], "disc.circular_permutations": [],
    "disc.collatz_steps": [], "disc.compositions": [5], "disc.derangements": [], "disc.digit_sum": [],
    "disc.digital_root": [1, 2], "disc.handshake": [], "disc.hexagonal": [], "disc.jacobsthal": [],
    "disc.lah": [3], "disc.lattice_paths": [2], "disc.lucas": [], "disc.multinomial": [],
    "disc.multiset": [3], "disc.ncr": [5], "disc.pell": [], "disc.pentagonal": [],
    "disc.power_set_count": [], "disc.stirling2": [5], "disc.sum_cubes": [], "disc.sum_squares": [],
    "disc.surjections": [3], "disc.tetrahedral": [], "disc.triangular": [], "disc.tribonacci": [],
    "disc.weak_compositions": [3],
}

ERRORS = [(op, args, "ARG") for op, args in ARITY.items()] + [
    # u64 arguments: negative, fractional and past-u64 are TYPE
    ("alg.factorial", [-1], "TYPE"),
    ("alg.factorial", [2.5], "TYPE"),
    ("alg.is_prime", [2**64], "TYPE"),
    ("alg.catalan", [-3], "TYPE"),
    ("disc.ncr", [-5, 2], "TYPE"),
    ("disc.digit_sum", [-5], "TYPE"),
    ("disc.digit_sum", ["12a"], "TYPE"),
    ("disc.digit_sum", [""], "TYPE"),
    ("disc.digital_root", ["-18"], "TYPE"),
    ("disc.multinomial", [[-1, 2]], "TYPE"),
    # documented limits
    ("alg.factorial", [100001], "LIMIT"),
    ("alg.double_factorial", [100001], "LIMIT"),
    ("alg.catalan", [20001], "LIMIT"),
    ("alg.combination_exact", [100001, 1], "LIMIT"),
    ("alg.permutation_exact", [100001, 1], "LIMIT"),
    ("alg.fibonacci", [1_000_001], "LIMIT"),
    ("alg.stirling2", [1001, 1], "LIMIT"),
    ("alg.prime_count", [10**7 + 1], "LIMIT"),
    ("alg.harmonic_number", [10**7 + 1], "LIMIT"),
    ("alg.geometric_sum", [1, 1, 2**31], "LIMIT"),
    ("alg.triangular", [TRI_MAX + 1], "LIMIT"),
    ("alg.square_pyramidal", [SQPYR_MAX + 1], "LIMIT"),
    ("alg.square_pyramidal", [2**43], "LIMIT"),
    ("alg.crt_pair", [1, 2**32 + 15, 2, 2**31 - 1], "LIMIT"),
    ("disc.bell", [301], "LIMIT"),
    ("disc.central_binomial", [50001], "LIMIT"),
    ("disc.circular_permutations", [10002], "LIMIT"),
    ("disc.derangements", [10001], "LIMIT"),
    ("disc.jacobsthal", [100001], "LIMIT"),
    ("disc.pell", [100001], "LIMIT"),
    ("disc.lucas", [100001], "LIMIT"),
    ("disc.tribonacci", [50001], "LIMIT"),
    ("disc.power_set_count", [100001], "LIMIT"),
    ("disc.stirling2", [2001, 1], "LIMIT"),
    ("disc.surjections", [501, 1], "LIMIT"),
    ("disc.ncr", [100001, 0], "LIMIT"),
    ("disc.multiset", [50000, 50002], "LIMIT"),
    ("disc.weak_compositions", [50000, 50002], "LIMIT"),
    ("disc.lattice_paths", [50001, 50000], "LIMIT"),
    ("disc.lattice_paths", [U64, 1], "LIMIT"),
    ("disc.lah", [10001, 2], "LIMIT"),
    ("disc.multinomial", [[5000, 5001]], "LIMIT"),
    ("disc.multinomial", [[]], "LIMIT"),
    ("disc.collatz_steps", [U64], "LIMIT"),
    ("disc.compositions", [100002, 2], "LIMIT"),
    # domain violations
    ("alg.permutation_exact", [5, 6], "DOMAIN"),
    ("alg.prev_prime", [2], "DOMAIN"),
    ("alg.prev_prime", [0], "DOMAIN"),
    ("alg.prime_factors", [0], "DOMAIN"),
    ("alg.divisors", [0], "DOMAIN"),
    ("alg.divisors", [10**12 + 1], "DOMAIN"),
    ("alg.divisor_count", [0], "DOMAIN"),
    ("alg.divisor_sum", [0], "DOMAIN"),
    ("alg.totient", [0], "DOMAIN"),
    ("alg.mobius", [0], "DOMAIN"),
    ("alg.mod_inverse", [2, 4], "DOMAIN"),
    ("alg.mod_inverse", [3, 0], "DOMAIN"),
    ("alg.mod_inverse", [3, -7], "DOMAIN"),
    ("alg.crt_pair", [1, 4, 2, 6], "DOMAIN"),
    ("alg.crt_pair", [1, 0, 2, 5], "DOMAIN"),
    ("alg.quadratic_roots", [0, 2, 1], "DOMAIN"),
    ("alg.quadratic_roots", [1, 0, 1], "DOMAIN"),
    ("alg.linear_root", [0, 1], "DOMAIN"),
    ("alg.proportion", [0, 1, 2], "DOMAIN"),
    ("disc.ncr", [3, 5], "DOMAIN"),
    ("disc.circular_permutations", [0], "DOMAIN"),
    ("disc.collatz_steps", [0], "DOMAIN"),
    ("disc.compositions", [0, 0], "DOMAIN"),
    ("disc.compositions", [3, 4], "DOMAIN"),
    ("disc.multiset", [0, 1], "DOMAIN"),
    ("disc.weak_compositions", [3, 0], "DOMAIN"),
    # zero divisor / modulus
    ("alg.floor_div", [5, 0], "DIV0"),
    ("alg.ceil_div", [5, 0], "DIV0"),
    ("alg.mod_pow", [2, 3, 0], "DIV0"),
    # empty / shape / non-finite
    ("alg.gcd_many", [[]], "EMPTY"),
    ("alg.lcm_many", [[]], "EMPTY"),
    ("alg.gcd_many", [["12x"]], "TYPE"),
    ("alg.poly_eval", [[], 1], "EMPTY"),
    ("alg.poly_derivative", [[]], "EMPTY"),
    ("alg.synthetic_div", [[5], 1], "SHAPE"),
    ("alg.geometric_sum", [2, 10, 400], "NONFINITE"),
    ("alg.arithmetic_sum", [1e308, 1e308, 10], "NONFINITE"),
    ("alg.poly_eval", [[1, 0, 0], 1e200], "NONFINITE"),
    ("alg.linear_root", [1e-300, 1e10], "NONFINITE"),
    ("alg.proportion", [1e-300, 1e300, 1e300], "NONFINITE"),
] 

# --------------------------------------------------------------- PROPERTIES


def _ok(run, op, args, fails):
    kind, val = run(op, args)
    if kind != "ok":
        fails.append(f"{op}{args} -> error {val}")
        return None
    return val


def prop_gcd_times_lcm(run):
    rng, fails = random.Random(2101), []
    for _ in range(40):
        a = rng.choice([-1, 1]) * rng.randrange(1, 10 ** rng.randrange(1, 40))
        b = rng.choice([-1, 1]) * rng.randrange(1, 10 ** rng.randrange(1, 40))
        g = _ok(run, "alg.gcd_many", [[S(a), S(b)]], fails)
        l = _ok(run, "alg.lcm_many", [[S(a), S(b)]], fails)
        if g is None or l is None:
            continue
        if int(g) != math.gcd(a, b) or int(g) * int(l) != abs(a * b):
            fails.append(f"gcd/lcm({a},{b}) = {g},{l}")
    return fails


def prop_mod_inverse(run):
    rng, fails = random.Random(2102), []
    for _ in range(40):
        m = rng.randrange(2, 2**62)
        a = rng.randrange(-(2**62), 2**62)
        kind, inv = run("alg.mod_inverse", [a, m])
        if math.gcd(a, m) != 1:
            if (kind, inv) != ("err", "DOMAIN"):
                fails.append(f"mod_inverse({a},{m}) non-coprime -> {kind} {inv}")
            continue
        if kind != "ok" or not (0 <= inv < m) or (a * inv) % m != 1 % m:
            fails.append(f"mod_inverse({a},{m}) -> {kind} {inv}")
    return fails


def prop_crt(run):
    rng, fails = random.Random(2103), []
    for _ in range(40):
        m1, m2 = rng.randrange(1, 2**30), rng.randrange(1, 2**30)
        x0 = rng.randrange(0, 2**40)
        r1, r2 = x0 % m1 - rng.randrange(3) * m1, x0 % m2 + rng.randrange(3) * m2
        out = _ok(run, "alg.crt_pair", [r1, m1, r2, m2], fails)
        if out is None:
            continue
        x, l = out
        if l != math.lcm(m1, m2) or not (0 <= x < l) or (x - r1) % m1 or (x - r2) % m2:
            fails.append(f"crt({r1},{m1},{r2},{m2}) -> {out}")
    return fails


def prop_prime_factors(run):
    rng, fails = random.Random(2104), []
    nums = [rng.randrange(2, 10**12) for _ in range(30)] + [rng.randrange(2, 2**20) * rng.choice([2**30, 3**25, 7**14]) for _ in range(10)]
    for n in nums:
        fs = _ok(run, "alg.prime_factors", [n], fails)
        if fs is None:
            continue
        ps = [p for p, _ in fs]
        if math.prod(p**e for p, e in fs) != n or ps != sorted(set(ps)) or not all(mr_is_prime(p) and e >= 1 for p, e in fs):
            fails.append(f"prime_factors({n}) -> {fs}")
        tau = _ok(run, "alg.divisor_count", [n], fails)
        phi = _ok(run, "alg.totient", [n], fails)
        mu = _ok(run, "alg.mobius", [n], fails)
        if (tau, phi, mu) != (tau_from(fs), phi_from(fs), mobius_from(fs)):
            fails.append(f"tau/phi/mu({n}) -> {tau},{phi},{mu}")
    return fails


def prop_divisors(run):
    rng, fails = random.Random(2105), []
    for n in [rng.randrange(1, 10**9) for _ in range(25)] + [720720, 1, 2]:
        ds = _ok(run, "alg.divisors", [n], fails)
        if ds is None:
            continue
        if ds != sorted(set(ds)) or any(n % d for d in ds) or ds[0] != 1 or ds[-1] != n:
            fails.append(f"divisors({n}) not sorted divisors: {ds[:8]}...")
        cnt = _ok(run, "alg.divisor_count", [n], fails)
        sig = _ok(run, "alg.divisor_sum", [n], fails)
        if cnt != len(ds) or sig != S(sum(ds)):
            fails.append(f"divisors({n}): count {cnt} / sum {sig} vs list")
        if n <= 2000 and ds != brute_divisors(n):
            fails.append(f"divisors({n}) incomplete")
    return fails


def prop_fibonacci_lucas(run):
    rng, fails = random.Random(2106), []
    for n in [rng.randrange(1, 5000) for _ in range(20)]:
        f = {k: int(_ok(run, "alg.fibonacci", [k], fails) or 0) for k in (n - 1, n, n + 1, 2 * n)}
        ln = int(_ok(run, "disc.lucas", [n], fails) or 0)
        if ln != f[n - 1] + f[n + 1]:
            fails.append(f"L({n}) != F({n}-1)+F({n}+1)")
        if f[2 * n] != f[n] * ln:
            fails.append(f"F(2*{n}) != F({n})L({n})")
        if f[n + 1] * f[n - 1] - f[n] ** 2 != (-1) ** n:
            fails.append(f"Cassini fails at {n}")
    return fails


def prop_binomial(run):
    rng, fails = random.Random(2107), []
    for _ in range(30):
        n = rng.randrange(0, 3000)
        k = rng.randrange(0, n + 1)
        a = _ok(run, "alg.combination_exact", [n, k], fails)
        b = _ok(run, "alg.combination_exact", [n, n - k], fails)
        c = _ok(run, "disc.ncr", [n, k], fails)
        if not (a == b == c == S(math.comb(n, k))):
            fails.append(f"C({n},{k}) symmetry/agreement: {a!s:.20} {b!s:.20} {c!s:.20}")
        if 0 < k < n:
            p = [int(_ok(run, "disc.ncr", [n - 1, j], fails) or 0) for j in (k - 1, k)]
            if sum(p) != int(c or 0):
                fails.append(f"Pascal rule fails at ({n},{k})")
    return fails


def prop_ext_gcd(run):
    rng, fails = random.Random(2108), []
    cases = [(rng.randrange(-(2**62), 2**62), rng.randrange(-(2**62), 2**62)) for _ in range(40)] + [(0, 0), (-4, 6), (I64_MAX, -1)]
    for a, b in cases:
        out = _ok(run, "alg.ext_gcd", [a, b], fails)
        if out is None:
            continue
        g, x, y = out
        if g != math.gcd(a, b) or a * x + b * y != g:
            fails.append(f"ext_gcd({a},{b}) -> {out}")
    return fails


def prop_floor_ceil_div(run):
    rng, fails = random.Random(2109), []
    for _ in range(40):
        a = rng.randrange(-(2**63) + 1, 2**63)
        b = rng.choice([-1, 1]) * rng.randrange(1, 10 ** rng.randrange(1, 19))
        f = _ok(run, "alg.floor_div", [a, b], fails)
        c = _ok(run, "alg.ceil_div", [a, b], fails)
        if f != a // b or c != -((-a) // b):
            fails.append(f"floor/ceil_div({a},{b}) -> {f},{c}")
    return fails


def prop_partition_numbers(run):
    rng, fails = random.Random(2110), []
    for _ in range(15):
        n = rng.randrange(0, 60)
        k = rng.randrange(0, n + 2)
        s_alg = _ok(run, "alg.stirling2", [n, k], fails)
        s_disc = _ok(run, "disc.stirling2", [n, k], fails)
        surj = _ok(run, "disc.surjections", [n, k], fails)
        if s_alg != s_disc or s_alg != S(stirling2(n, k)) or surj != S(math.factorial(k) * stirling2(n, k)):
            fails.append(f"S({n},{k}) alg {s_alg!s:.20} disc {s_disc!s:.20} surj {surj!s:.20}")
        b = _ok(run, "disc.bell", [n], fails)
        if b != S(sum(stirling2(n, j) for j in range(n + 1))):
            fails.append(f"B({n}) != sum S({n},k)")
    return fails


def prop_quadratic_relative(run):
    """Both roots to a few ulp, including cancellation-prone coefficients."""
    rng, fails = random.Random(2111), []
    cases = [(1.0, -1e8, 1.0), (1.0, 1e8, 1.0), (1e-3, 1e5, 1e-3), (3.0, -7.0, 2.0)]
    cases += [(rng.uniform(0.1, 10), rng.uniform(-1e6, 1e6), rng.uniform(-10, 10)) for _ in range(20)]
    for a, b, c in cases:
        if b * b - 4 * a * c < 0:
            continue
        A, B, C = Decimal(a), Decimal(b), Decimal(c)
        s = (B * B - 4 * A * C).sqrt()
        want = sorted([(-B - s) / (2 * A), (-B + s) / (2 * A)])
        got = _ok(run, "alg.quadratic_roots", [a, b, c], fails)
        if got is None:
            continue
        for g, w in zip(got, want):
            if w == 0:
                bad = abs(g) > 1e-300
            else:
                bad = abs((Decimal(g) - w) / w) > Decimal(8) * Decimal(2) ** -53
            if bad:
                fails.append(f"quadratic_roots({a},{b},{c}) -> {got}, want {[float(x) for x in want]}")
                break
    return fails


def prop_mod_pow(run):
    rng, fails = random.Random(2112), []
    for _ in range(40):
        m = rng.randrange(2, 2**64)
        b, e = rng.randrange(0, 2**64), rng.randrange(0, 2**64)
        got = _ok(run, "alg.mod_pow", [b, e, m], fails)
        if got != pow(b, e, m):
            fails.append(f"mod_pow({b},{e},{m}) -> {got}")
    return fails


PROPERTIES = [
    prop_gcd_times_lcm,
    prop_mod_inverse,
    prop_crt,
    prop_prime_factors,
    prop_divisors,
    prop_fibonacci_lucas,
    prop_binomial,
    prop_ext_gcd,
    prop_floor_ceil_div,
    prop_partition_numbers,
    prop_quadratic_relative,
    prop_mod_pow,
]
