# Yekaterina v2.1.1 — Release Notes

Second part of theme **v2.1 Math**: number theory, fractions and radix.
Prime operations on large numbers are now fast, and ten operations are added.

## Highlights

- **Large primes in milliseconds.** `alg.is_prime`, `next_prime`,
  `prev_prime`, `prime_factors`, `divisor_count`, `divisor_sum`, `totient`
  and `mobius` used trial division: a prime near 2^64 took 3.1-4.6 s per
  call and held a worker. They now use deterministic Miller-Rabin and
  Pollard-Brent rho, under 2 ms, with identical results.
- **Modular arithmetic on big integers**: `int.mod_add`, `int.mod_sub`,
  `int.mod_mul`, `int.mod_sqrt` (Tonelli-Shanks), `int.crt` (the general
  Chinese remainder theorem; moduli need not be coprime).
- **`alg.carmichael`**, the Carmichael function lambda(n).
- **Fractions**: `frac.pow`, `frac.cmp`, `frac.from_continued_fraction`.
- **`base.convert_fraction`**: numbers with fractional parts between bases
  2 and 36 (binary 101.101 -> 5.625).
- 1,502 -> **1,512** operations; still **3 MCP tools**, schema unchanged.

## Behaviour change (fix)

| Operation | Before | Now |
|---|---|---|
| `int.*`, `dec.*` with '_' in a number | "1__0" -> 10, "1_" -> 1 | `TYPE` |

## Examples

```text
int.mod_sqrt(10, 13)                    -> "6"        (6^2 = 36 = 10 mod 13)
int.crt([2, 3, 2], [3, 5, 7])           -> ["23", "105"]
int.crt([3, 6], [6, 15])                -> ["21", "30"]
alg.carmichael(561)                     -> 80
frac.from_continued_fraction([3, 7, 15, 1]) -> "355/113"
frac.pow("2/3", -2)                     -> "9/4"
base.convert_fraction("0.1", 10, 2, 8)  -> "0.0001101"
```

## Verification

Every CI gate on the release commit, including the new reference file
`verify/themes/math_v211.py` (340 value cases against trial division, the
Carmichael definition, brute-force square roots and CRT, `fractions`; 48
error cases; 5 properties including a speed bound for large primes) and a
held-out discovery set for the new operations (top-1 58.3 %, top-5 75.0 %).
Paired A/B against v2.1.0 on the standard workload. The release workflow
runs `selftest` on the packaged binary.

Details: `docs/THEME_MATH.md` in the source repository.

## License

Apache License 2.0.
