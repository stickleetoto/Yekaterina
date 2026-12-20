"""Theme v2.1 Math: the defects the reference files found, now fixed.

Each case states the value the frozen engine returned before v2.1 (in the
comment) and the correct value computed here from the definition. See
docs/THEME_MATH.md for the causes and src/fixes_v2.rs for the fixes.
"""
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction


def _round_exact(x: float, digits: int) -> float:
    # Half away from zero on the exact binary value of x.
    q = Decimal(Fraction(x).numerator) / Decimal(Fraction(x).denominator)
    return float(q.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP))


N63, N64 = 2**63, 2**64 - 1

CASES = [
    # JSON numbers arrive exactly (were 1 ulp off).
    ("math.abs", [32630.994484940078], 32630.994484940078, 0),                      # was 32630.99448494008
    ("math.max", [1.8309522626052278e+169, 4.28865193875342e+162], 1.8309522626052278e+169, 0),
    # math.round on the exact value; no overflow.
    ("math.round", [2.675, 2], _round_exact(2.675, 2), 0),                          # was 2.68
    ("math.round", [1e307, 12], 1e307, 0),                                          # was NONFINITE
    ("math.round", [0.125, 2], _round_exact(0.125, 2), 0),                          # exact tie: away from zero
    ("math.lerp", [-1e308, 1e308, 0.5], 0.0, 0),                                    # was NONFINITE
    ("int.mod_inverse", ["-5", "1"], "0", 0),                                       # was "1"
    ("alg.mod_pow", [5, 0, 1], 0, 0),                                               # was 1
    ("alg.mod_pow", [0, 0, 1], 0, 0),                                               # was 1
    ("disc.pentagonal", [N63], str(N63 * (3 * N63 - 1) // 2), 0),                    # was a wrapped value
    ("disc.pentagonal", [N64], str(N64 * (3 * N64 - 1) // 2), 0),
    ("disc.hexagonal", [N64], str(N64 * (2 * N64 - 1)), 0),
    ("disc.sum_squares", [N63], str(N63 * (N63 + 1) * (2 * N63 + 1) // 6), 0),
    ("disc.sum_squares", [N64], str(N64 * (N64 + 1) * (2 * N64 + 1) // 6), 0),      # was "0"
    ("disc.sum_cubes", [N64], str((N64 * (N64 + 1) // 2) ** 2), 0),                 # was "0"
    ("disc.triangular", [N64], str(N64 * (N64 + 1) // 2), 0),                       # was "0"
    ("disc.tetrahedral", [N64], str(N64 * (N64 + 1) * (N64 + 2) // 6), 0),          # was "0"
    ("disc.tetrahedral", [N64 - 1], str((N64 - 1) * N64 * (N64 + 1) // 6), 0),      # was "0"
    # Exact decimals in plain notation.
    ("dec.mul", ["0.001", "0.0001"], "0.0000001", 0),                               # was "1E-7"
    ("dec.sub", ["1", "0.999999999999999999999999999999"], "0." + "0" * 29 + "1", 0),  # was "1E-30"
    ("dec.pow", ["0.1", 8], "0.00000001", 0),                                       # was "1E-8"
    ("dec.mul", ["1e10", "1e10"], "1" + "0" * 20, 0),                               # was "1e+20"
]

ERRORS = [
    ("base.to10", ["--5", 10], "TYPE"),                    # was "5"
    ("base.to10", ["-+5", 10], "TYPE"),                    # was "-5"
    ("base.to10", ["1__0", 10], "TYPE"),                   # was "10"
    ("base.to10", ["1_", 10], "TYPE"),                     # was "1"
    ("base.to10", ["10", 2**32 + 10], "DOMAIN"),           # was "10"
    ("base.from10", ["10", 2**32 + 16], "DOMAIN"),
    ("alg.floor_div", [-(2**63), -1], "LIMIT"),            # was no answer (panic)
    ("alg.ceil_div", [-(2**63), -1], "LIMIT"),             # was no answer (panic)
    ("alg.square_pyramidal", [N64], "LIMIT"),              # was 3074457345618258602
    # v2.1.1: '_' is not a digit (num-bigint and bigdecimal skipped it)
    ("int.add", ["1__0", "0"], "TYPE"),                    # was "10"
    ("int.add", ["1_", "0"], "TYPE"),                      # was "1"
    ("int.mod_inverse", ["1_0", "7"], "TYPE"),
    ("dec.add", ["1_0", "0"], "TYPE"),                     # was "10"
    ("dec.mul", ["2", "1_000.5"], "TYPE"),
]


def base_is_valid_is_strict(run):
    bad = []
    for text, want in (("--5", False), ("1__0", False), ("-ff", True), ("+101", True), ("", False)):
        kind, got = run("base.is_valid", [text, 16])
        if kind != "ok" or got is not want:
            bad.append(f"is_valid({text!r}, 16) = {got}, want {want}")
    return bad


def dec_div_depends_on_value_only(run):
    bad = []
    for exp in (30, 120, 150):
        _, a = run("dec.div", [f"1e{exp}", "3"])
        _, b = run("dec.div", ["1" + "0" * exp, "3"])
        if a != b or "e" in str(a).lower():
            bad.append(f"dec.div 1e{exp}/3: {a!r} vs {b!r}")
    return bad


PROPERTIES = [base_is_valid_is_strict, dec_div_depends_on_value_only]
