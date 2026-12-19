# Theme v2.1: Math

> 2026-12-20. Families `math`, `alg`, `disc`, `int`, `dec`, `bit`, `base`, and
> the new `frac`. Reference files: `verify/themes/math_*.py`. Fixes:
> `src/fixes_v2.rs`. Added operations: `src/math_v2.rs`.

## Coverage

All 174 visible operations of the theme (184 after v2.1.1) are value-checked (was 100 of 158
before the theme): `math` 46/46, `alg` 39/39, `disc` 28/28, `int` 26/26,
`dec` 20/20, `bit` 11/11, `base` 4/4, `frac` 8/8.

| File | Value cases | Error cases | Properties |
|---|---|---|---|
| `math_core.py` (math, base, bit) | 254 | 142 | 11 |
| `math_number_theory.py` (alg, disc) | 312 | 150 | 12 |
| `math_exact.py` (int, dec) | 168 | 145 | 9 |
| `math_additions.py` (16 added) | 58 | 23 | 6 |
| `math_fixes.py` (fixed defects) | 22 | 9 | 2 |

References are written from the definition: Python `math`, `fractions`,
`decimal` at 60 digits or more, and algorithms different from the engine's
(Miller-Rabin against trial division, matrix-power Fibonacci against fast
doubling, the Bell triangle, Stirling numbers by the explicit formula).
Edges: zero, negatives, 1e300, 1e-300, 5e-324, 2^53, 2^63, 2^64 - 1, 7^300,
rounding ties, each operation's limit.

## Defects found and fixed

| Defect | Before | After |
|---|---|---|
| JSON numbers parsed one ulp off (`serde_json` without `float_roundtrip`) for every float argument of every operation | `math.abs(32630.994484940078)` = 32630.99448494008 | exact |
| `alg.floor_div` / `alg.ceil_div` (-2^63, -1) panicked in the worker | no answer, client timeout | `LIMIT` |
| `disc.*` figurate numbers and power sums computed n+1, 3n-1, 2n+1 in u64 | `sum_squares(2^64-1)` = "0" | exact big integer |
| `alg.square_pyramidal` wrapped in u128 | 3074457345618258602 at 2^64-1 | `LIMIT` |
| `alg.mod_pow(x, 0, 1)` | 1 | 0 |
| `int.mod_inverse(-5, 1)` | "1" | "0" |
| `math.round` rounded x * 10^d | `round(2.675, 2)` = 2.68; `round(1e307, 12)` = `NONFINITE` | 2.67 (half away from zero on the exact value); 1e307 |
| `math.lerp` overflowed in b - a | `lerp(-1e308, 1e308, 0.5)` = `NONFINITE` | 0 |
| `base.*` accepted malformed digits and truncated the radix | "--5" -> 5, "1__0" -> 10, radix 2^32+10 -> 10 | `TYPE`, `TYPE`, `DOMAIN` |
| `dec.*` printed exponent notation | "1E-7", "1e+20" | "0.0000001", "100000000000000000000" |
| `dec.div` depended on how a number was written | "1e150"/3 and the written-out number gave different digits | same result |
| `math.atanh` (added in this theme) lost ten digits near +/-1 with the library formula | -7.254328619281081 | -7.254328619247669 |

## Added operations (16)

`math.asinh`, `math.acosh`, `math.atanh`, `math.log1p`, `math.expm1`,
`math.nth_root` (real n-th root, exact for exact powers), `alg.primes_up_to`
(n <= 2,000,000), `alg.nth_prime` (n <= 200,000), and exact rationals
`frac.simplify`, `frac.add`, `frac.sub`, `frac.mul`, `frac.div`,
`frac.to_decimal` (half to even), `frac.from_float` (Python's
`Fraction.limit_denominator`), `frac.continued_fraction`.

Fractions are written "p/q" (or "p"), always reduced, sign on the numerator;
inputs may be "p/q", integers, or decimal text ("0.75"). Numerators and
denominators are limited to 4,096 digits (`LIMIT`, never a wrong value).

## Discovery

50 held-out requests written before the theme
(`full_audit/discovery_v2_math_holdout.json`), measured once: top-1 74.0 %,
top-5 86.0 % (sentences 71.8 %, keywords 81.8 %). Gated at this level.

## v2.1.1: number theory, fractions, radix

| Change | Before | After |
|---|---|---|
| `alg.is_prime`, `next_prime`, `prev_prime`, `prime_factors`, `divisor_count`, `divisor_sum`, `totient`, `mobius` on a prime near 2^64 | 3.1-4.6 s per call (trial division) | under 2 ms (deterministic Miller-Rabin, Pollard-Brent rho; same results) |
| `int.*`, `dec.*` with '_' in a number | "1__0" read as 10, "1_" as 1 | `TYPE` |

Added (10): `int.mod_add`, `int.mod_sub`, `int.mod_mul` (big integers, result
in 0..m-1), `int.mod_sqrt` (smaller root mod a prime p below 3.3e24, where
Miller-Rabin with the primes up to 41 proves primality; `LIMIT` above),
`int.crt` (any number of congruences, moduli need not be coprime, returns
[x, lcm]), `alg.carmichael`, `frac.from_continued_fraction`, `frac.pow`,
`frac.cmp`, `base.convert_fraction` (fractional digits between radixes 2-36,
half to even at the requested places, trailing zeros removed).

Reference file `verify/themes/math_v211.py`: 340 value cases, 48 error cases,
5 properties (including a speed bound for large primes). Held-out discovery
(`full_audit/discovery_v211_holdout.json`, 24 requests written before
measuring): top-1 54.2 %, top-5 70.8 %; gated. The set note records why the first measurement (58.3 %) was not kept.

## Conventions worth knowing

- `math.mod`, `int.div`, `int.mod`, `dec.mod` truncate toward zero (the result
  has the sign of the dividend); `*_floor` variants floor.
- `math.round` and `dec.round` round half away from zero; `dec.round_even` and
  `frac.to_decimal` round half to even.
- `base.*` output is lowercase; input is case-insensitive.
