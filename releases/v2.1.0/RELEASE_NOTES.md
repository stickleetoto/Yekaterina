# Yekaterina v2.1.0 — Release Notes

Theme **v2.1 Math**. Every operation in the math families is now checked
against an independent reference, thirteen defects found that way are fixed,
and sixteen common operations are added, including exact fractions.

## Highlights

- **All 174 math operations value-checked** (`math`, `alg`, `disc`, `int`,
  `dec`, `bit`, `base`, `frac`): 814 value cases, 469 error cases, 40
  property checks against Python `math`, `fractions`, `decimal` and
  independent algorithms. Engine-wide value coverage 726 -> 812 of 1,389.
- **JSON numbers are now read exactly.** Before, some 17-digit numbers
  reached every operation one unit in the last place off.
- **No more hang on `alg.floor_div(-2^63, -1)`** (it panicked and the request
  never answered); it now returns `LIMIT`.
- **16 new operations**: `math.asinh/acosh/atanh/log1p/expm1/nth_root`,
  `alg.primes_up_to`, `alg.nth_prime`, and exact rationals
  `frac.simplify/add/sub/mul/div/to_decimal/from_float/continued_fraction`.
- 1,486 -> **1,502** operations; still **3 MCP tools**, schema unchanged.

## Behaviour changes (fixes)

| Operation | Before | Now |
|---|---|---|
| every float argument | possibly 1 ulp off | exact |
| `alg.floor_div` / `alg.ceil_div` (-2^63, -1) | no answer | `LIMIT` |
| `disc.triangular`, `tetrahedral`, `pentagonal`, `hexagonal`, `sum_squares`, `sum_cubes` near 2^64 | wrapped (several returned "0") | exact |
| `alg.square_pyramidal(2^64-1)` | 3074457345618258602 | `LIMIT` |
| `alg.mod_pow(x, 0, 1)`, `int.mod_inverse(-5, 1)` | 1 | 0 |
| `math.round(2.675, 2)` | 2.68 | 2.67 (exact value 2.67499999...) |
| `math.round(1e307, 12)`, `math.lerp(-1e308, 1e308, 0.5)` | `NONFINITE` | 1e307, 0 |
| `base.to10("--5")`, `("1__0")`, radix 2^32+10 | 5, 10, 10 | `TYPE`, `TYPE`, `DOMAIN` |
| `dec.mul("0.001", "0.0001")`, `dec.mul("1e10", "1e10")` | "1E-7", "1e+20" | "0.0000001", "100000000000000000000" |
| `dec.div("1e150", "3")` | differed from the written-out number | same result |

## Examples

```text
frac.add("1/3", "1/6")              -> "1/2"
frac.from_float(3.141592653589793, 1000) -> "355/113"
frac.continued_fraction("415/93")   -> [4, 2, 6, 7]
math.nth_root(-27, 3)               -> -3
alg.nth_prime(1000)                 -> 7919
```

## Verification

All CI gates on the release commit: static audit, tests, clippy, selftest,
golden 527/527, frozen full audit 1,410/1,410 strict, every v1.5 verifier,
all theme reference files, value-coverage floors, five discovery gates
(math held-out top-1 74.0 %), benchmark invariants; paired A/B against
v2.0.0 shows no per-call difference outside +/-2 % and an equal cold start.
The release workflow runs `selftest` on the packaged binary.

Details: `docs/THEME_MATH.md` in the source repository.

## License

Apache License 2.0.
