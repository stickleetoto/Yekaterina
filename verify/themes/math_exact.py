"""Theme v2.1 Math - exact families `int.*` (big integers) and `dec.*` (exact decimals).

Every expected value below is computed at import time from Python's own
arbitrary-precision `int` and `decimal.Decimal` (a separate implementation from
the engine's num-bigint / bigdecimal). Nothing is copied from engine output.

Conventions read from src/precision.rs and encoded here:

- Results of int.* are decimal strings (int.sign / int.cmp / int.bit_length
  return JSON integers). Inputs may be JSON integers or strings; surrounding
  whitespace is trimmed; a float or a non-digit string is TYPE.
- int.div / int.mod / int.divmod truncate toward zero (remainder takes the sign
  of the dividend). int.div_floor / int.mod_floor / int.divmod_floor floor
  (remainder takes the sign of the divisor), like Python's // and %.
- int.shr is an arithmetic shift that floors, like Python's >>.
- int.bit_length counts the bits of the magnitude (Python int.bit_length).
- int.gcd / int.lcm are non-negative; gcd(0, 0) = lcm(0, 0) = 0.
- int.mod_pow follows Python pow(b, e, m): result in [0, m) for m > 0 and in
  (m, 0] for m < 0; m = 0 is DIV0, e < 0 is DOMAIN.
- int.mod_inverse follows pow(a, -1, m) with m > 0 (m <= 0 or no inverse is DOMAIN).
- int.pow / dec.pow / int.shl / int.shr take the exponent or bit count as a JSON
  unsigned integer (a string or a negative number is TYPE); exponent above
  1,000,000 is LIMIT; a result estimated above 1,000,000 characters is OUT_LIMIT.
- Input strings above 100,000 characters and sequences above 100,000 items are LIMIT;
  an empty sequence is EMPTY.
- dec.* results are the value with trailing zeros removed (bigdecimal
  normalized()), written in plain fixed-point notation: "4", not "4.00"; "0", never "-0".
  The contract (docs/V12_OPERATIONS.md, scripts/verify_v12_operations.py)
  is that no exact result is ever in exponent notation.
- dec.div keeps 100 significant digits, rounding the 101st half away from zero
  (bigdecimal impl_division + get_rounding_term); exact quotients are exact.
- dec.mod is the remainder with the sign of the dividend (Decimal %).
- dec.round is ROUND_HALF_UP (ties away from zero), dec.round_even is
  ROUND_HALF_EVEN, both to n places (n may be negative); dec.floor / ceil / trunc
  round to an integer with ROUND_FLOOR / ROUND_CEILING / ROUND_DOWN.
- dec.scale is the number of fraction digits held by the input as written,
  before normalization ("1.500" -> 3), never negative ("1E+2" -> 0).
- dec.to_number is the correctly rounded binary64 (float(Decimal(s))); a value
  outside the finite range is NONFINITE.
"""
from __future__ import annotations

import math
import random
from decimal import (
    MAX_EMAX,
    MIN_EMIN,
    ROUND_CEILING,
    ROUND_DOWN,
    ROUND_FLOOR,
    ROUND_HALF_EVEN,
    ROUND_HALF_UP,
    Context,
    Decimal,
)

# Exact context: precision far above any operand used here, so add/sub/mul/rem
# are never rounded. A private Context, so the global decimal context is untouched.
CTX = Context(prec=500_000, rounding=ROUND_HALF_EVEN, Emax=MAX_EMAX, Emin=MIN_EMIN)
# dec.div: 100 significant digits, ties away from zero.
DIV_CTX = Context(prec=100, rounding=ROUND_HALF_UP, Emax=MAX_EMAX, Emin=MIN_EMIN)


# ---------------------------------------------------------------- references
def s(n: int) -> str:
    return str(n)


def tdiv(a: int, b: int) -> int:
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def tmod(a: int, b: int) -> int:
    return a - b * tdiv(a, b)


def sign(x) -> int:
    return (x > 0) - (x < 0)


def D(x) -> Decimal:
    return Decimal(str(x)) if not isinstance(x, Decimal) else x


def fx(d) -> str:
    """Normalized plain fixed-point string of an exact decimal."""
    d = D(d)
    if d.is_zero():
        return "0"
    return format(d.normalize(CTX), "f")


def dadd(a, b): return fx(CTX.add(D(a), D(b)))
def dsub(a, b): return fx(CTX.subtract(D(a), D(b)))
def dmul(a, b): return fx(CTX.multiply(D(a), D(b)))
def ddiv(a, b): return fx(DIV_CTX.divide(D(a), D(b)))
def dmod(a, b): return fx(CTX.remainder(D(a), D(b)))


def dquant(x, places: int, mode) -> str:
    return fx(D(x).quantize(Decimal(1).scaleb(-places), rounding=mode, context=CTX))


def dscale(x) -> int:
    return max(0, -D(x).as_tuple().exponent)


def dsum(xs) -> str:
    acc = Decimal(0)
    for x in xs:
        acc = CTX.add(acc, D(x))
    return fx(acc)


def dpow(x, n: int) -> str:
    acc = Decimal(1)
    for _ in range(n):
        acc = CTX.multiply(acc, D(x))
    return fx(acc)


# ---------------------------------------------------------------- operands
BIG = 7 ** 300                     # 254 digits
B200 = 2 ** 200 + 1
P127 = 2 ** 127 - 1                # Mersenne prime
U64 = 2 ** 64
NBIG = -BIG

CASES: list = []


def case(op, args, expected):
    CASES.append((op, args, expected, 0))


# ---- int.add / sub / mul
case("int.add", [s(12345678901234567890), s(98765432109876543210)], s(12345678901234567890 + 98765432109876543210))
case("int.add", [s(BIG), s(-B200)], s(BIG - B200))
case("int.add", [5, -7], s(5 - 7))
case("int.add", [" 42 ", "-42"], "0")
case("int.sub", [s(U64), "1"], s(U64 - 1))
case("int.sub", ["0", s(BIG)], s(-BIG))
case("int.sub", [-3, 9], s(-12))
case("int.mul", [s(U64), s(U64)], s(U64 * U64))
case("int.mul", [s(BIG), s(-B200)], s(BIG * -B200))
case("int.mul", ["0", s(NBIG)], "0")

# ---- truncated division family
case("int.div", ["-7", "2"], s(tdiv(-7, 2)))
case("int.div", ["7", "-2"], s(tdiv(7, -2)))
case("int.div", [s(BIG), s(-(U64 + 13))], s(tdiv(BIG, -(U64 + 13))))
case("int.div", ["0", "5"], "0")
case("int.mod", ["-7", "2"], s(tmod(-7, 2)))
case("int.mod", ["7", "-2"], s(tmod(7, -2)))
case("int.mod", [s(NBIG), s(B200)], s(tmod(NBIG, B200)))
case("int.divmod", ["-7", "2"], [s(tdiv(-7, 2)), s(tmod(-7, 2))])
case("int.divmod", [s(NBIG), s(-B200)], [s(tdiv(NBIG, -B200)), s(tmod(NBIG, -B200))])
case("int.divmod", ["6", "3"], ["2", "0"])

# ---- floored division family
case("int.div_floor", ["-7", "2"], s(-7 // 2))
case("int.div_floor", [s(NBIG), s(U64 + 13)], s(NBIG // (U64 + 13)))
case("int.div_floor", ["7", "-2"], s(7 // -2))
case("int.mod_floor", ["7", "-2"], s(7 % -2))
case("int.mod_floor", ["-7", "2"], s(-7 % 2))
case("int.mod_floor", [s(NBIG), s(B200)], s(NBIG % B200))
case("int.divmod_floor", ["-7", "2"], [s(-7 // 2), s(-7 % 2)])
case("int.divmod_floor", [s(BIG), s(-B200)], [s(BIG // -B200), s(BIG % -B200)])

# ---- powers, roots, shifts
case("int.pow", ["2", 200], s(2 ** 200))
case("int.pow", ["-3", 301], s((-3) ** 301))
case("int.pow", ["0", 0], "1")
case("int.pow", [s(B200), 3], s(B200 ** 3))
case("int.sqrt", [s(BIG)], s(math.isqrt(BIG)))
case("int.sqrt", ["0"], "0")
case("int.sqrt", [s(10 ** 200 - 1)], s(math.isqrt(10 ** 200 - 1)))
case("int.sqrt", [s(B200)], s(math.isqrt(B200)))
case("int.shl", ["1", 128], s(1 << 128))
case("int.shl", [s(NBIG), 77], s(NBIG << 77))
case("int.shl", ["5", 0], "5")
case("int.shr", ["-5", 1], s(-5 >> 1))
case("int.shr", [s(BIG), 100], s(BIG >> 100))
case("int.shr", ["-1", 1000], s(-1 >> 1000))
case("int.shr", [s(NBIG), 123], s(NBIG >> 123))
case("int.bit_length", ["0"], (0).bit_length())
case("int.bit_length", ["-8"], (-8).bit_length())
case("int.bit_length", [s(BIG)], BIG.bit_length())
case("int.bit_length", [s(U64)], U64.bit_length())

# ---- gcd / lcm
case("int.gcd", [s(2 ** 200 * 3), s(2 ** 100 * 9)], s(math.gcd(2 ** 200 * 3, 2 ** 100 * 9)))
case("int.gcd", ["-12", "-18"], s(math.gcd(-12, -18)))
case("int.gcd", ["0", "0"], s(math.gcd(0, 0)))
case("int.gcd", [s(BIG), s(B200)], s(math.gcd(BIG, B200)))
case("int.lcm", ["4", "6"], s(math.lcm(4, 6)))
case("int.lcm", ["-4", "6"], s(math.lcm(-4, 6)))
case("int.lcm", ["0", s(BIG)], s(math.lcm(0, BIG)))
case("int.lcm", [s(7 ** 150), s(B200)], s(math.lcm(7 ** 150, B200)))

# ---- unary
case("int.abs", [s(NBIG)], s(abs(NBIG)))
case("int.abs", ["0"], "0")
case("int.abs", [-5], "5")
case("int.neg", [s(BIG)], s(-BIG))
case("int.neg", ["0"], "0")
case("int.neg", ["-5"], "5")
case("int.sign", [s(NBIG)], sign(NBIG))
case("int.sign", ["0"], 0)
case("int.sign", [s(B200)], sign(B200))
case("int.cmp", [s(U64), s(U64 - 1)], sign(U64 - (U64 - 1)))
case("int.cmp", [s(BIG), s(BIG)], 0)
case("int.cmp", [s(NBIG), "1"], sign(NBIG - 1))
case("int.cmp", ["9007199254740993", "9007199254740992"], 1)

# ---- sequences
MIXED = [s(BIG), -5, "0", s(-B200), 12]
case("int.min", [MIXED], s(min(BIG, -5, 0, -B200, 12)))
case("int.min", [["7"]], "7")
case("int.max", [MIXED], s(max(BIG, -5, 0, -B200, 12)))
case("int.max", [["-3", "-3", "-9"]], "-3")
case("int.sum", [MIXED], s(BIG - 5 + 0 - B200 + 12))
case("int.sum", [[s(U64), s(-U64)]], "0")
case("int.product", [[s(BIG), s(-B200), "3"]], s(BIG * -B200 * 3))
case("int.product", [["99999999999", "99999999999", "99999999999"]], s(99999999999 ** 3))
case("int.product", [["5", "0", s(BIG)]], "0")

# ---- modular arithmetic
case("int.mod_pow", [s(BIG), s(B200), s(10 ** 40 + 7)], s(pow(BIG, B200, 10 ** 40 + 7)))
case("int.mod_pow", ["-2", "3", "-7"], s(pow(-2, 3, -7)))
case("int.mod_pow", ["3", "0", "1"], s(pow(3, 0, 1)))
case("int.mod_pow", ["0", "0", "7"], s(pow(0, 0, 7)))
case("int.mod_pow", ["-5", "3", "7"], s(pow(-5, 3, 7)))
case("int.mod_inverse", ["271", "383"], s(pow(271, -1, 383)))
case("int.mod_inverse", ["-271", "383"], s(pow(-271, -1, 383)))
case("int.mod_inverse", [s(BIG), s(P127)], s(pow(BIG, -1, P127)))
case("int.mod_inverse", ["5", "1"], s(pow(5, -1, 1)))

# ---- dec arithmetic
BIGD = s(BIG) + ".5"
LONGF = "123456789.123456789123456789123456789123456789"
case("dec.add", ["0.1", "0.2"], dadd("0.1", "0.2"))
case("dec.add", [0.1, 0.2], dadd("0.1", "0.2"))           # JSON numbers read by their shortest text
case("dec.add", ["1.50", "2.50"], dadd("1.50", "2.50"))
case("dec.add", [BIGD, "0.5"], dadd(BIGD, "0.5"))
case("dec.add", [LONGF, "-0.000001"], dadd(LONGF, "-0.000001"))
case("dec.sub", ["10.5", "20.75"], dsub("10.5", "20.75"))
case("dec.sub", [BIGD, BIGD], "0")
case("dec.sub", ["-0.1", "0.1"], dsub("-0.1", "0.1"))
case("dec.sub", [LONGF, "0.000000000000000000000000000000000009"], dsub(LONGF, "0.000000000000000000000000000000000009"))
case("dec.mul", ["1.5", "-2.25"], dmul("1.5", "-2.25"))
case("dec.mul", [LONGF, "-987654321.987654321"], dmul(LONGF, "-987654321.987654321"))
case("dec.mul", [BIGD, "2"], dmul(BIGD, "2"))
case("dec.mul", ["0", "-3.5"], "0")
case("dec.div", ["1", "3"], ddiv("1", "3"))
case("dec.div", ["2", "3"], ddiv("2", "3"))
case("dec.div", ["-22", "7"], ddiv("-22", "7"))
case("dec.div", ["1", "8"], ddiv("1", "8"))
case("dec.div", ["7.5", "-2.5"], ddiv("7.5", "-2.5"))
case("dec.div", ["0", "3"], "0")
# exact quotient has 101 significant digits ending in 5: a true tie, rounded away from zero
TIE = "2." + "0" * 98 + "1"
case("dec.div", [TIE, "2"], ddiv(TIE, "2"))
case("dec.div", ["-" + TIE, "2"], ddiv("-" + TIE, "2"))
case("dec.mod", ["-7.5", "2"], dmod("-7.5", "2"))
case("dec.mod", ["7", "-2.5"], dmod("7", "-2.5"))
case("dec.mod", ["1e5", "0.003"], dmod("1e5", "0.003"))
case("dec.mod", [BIGD, "7.25"], dmod(BIGD, "7.25"))
case("dec.abs", ["-123.4500"], fx(CTX.abs(D("-123.4500"))))
case("dec.abs", ["-0.0"], "0")
case("dec.abs", ["-" + BIGD], fx(D(BIGD)))
case("dec.neg", ["0"], "0")
case("dec.neg", ["-2.50"], fx(CTX.minus(D("-2.50"))))
case("dec.neg", [BIGD], fx(CTX.minus(D(BIGD))))
case("dec.cmp", ["1.0", "1"], 0)
case("dec.cmp", ["-0.001", "-0.0010001"], sign(D("-0.001") - D("-0.0010001")))
case("dec.cmp", [BIGD, s(BIG)], sign(D(BIGD) - D(s(BIG))))
case("dec.cmp", ["0.1", 0.2], -1)

# ---- rounding
case("dec.round", ["2.675", 2], dquant("2.675", 2, ROUND_HALF_UP))
case("dec.round", ["2.5", 0], dquant("2.5", 0, ROUND_HALF_UP))
case("dec.round", ["-2.5", 0], dquant("-2.5", 0, ROUND_HALF_UP))
case("dec.round", ["123.456", -1], dquant("123.456", -1, ROUND_HALF_UP))
case("dec.round", ["0.5", -1], dquant("0.5", -1, ROUND_HALF_UP))
case("dec.round", ["1.00049999999999999999999", 3], dquant("1.00049999999999999999999", 3, ROUND_HALF_UP))
case("dec.round", [BIGD, 0], dquant(BIGD, 0, ROUND_HALF_UP))
case("dec.round", ["1.5", 5], dquant("1.5", 5, ROUND_HALF_UP))
case("dec.round_even", ["2.5", 0], dquant("2.5", 0, ROUND_HALF_EVEN))
case("dec.round_even", ["3.5", 0], dquant("3.5", 0, ROUND_HALF_EVEN))
case("dec.round_even", ["-2.5", 0], dquant("-2.5", 0, ROUND_HALF_EVEN))
case("dec.round_even", ["2.665", 2], dquant("2.665", 2, ROUND_HALF_EVEN))
case("dec.round_even", ["2.6751", 2], dquant("2.6751", 2, ROUND_HALF_EVEN))
case("dec.round_even", ["25", -1], dquant("25", -1, ROUND_HALF_EVEN))
case("dec.round_even", [BIGD, 0], dquant(BIGD, 0, ROUND_HALF_EVEN))
case("dec.floor", ["-0.5"], dquant("-0.5", 0, ROUND_FLOOR))
case("dec.floor", ["2.999999999999999999999999"], dquant("2.999999999999999999999999", 0, ROUND_FLOOR))
case("dec.floor", ["-" + BIGD], dquant("-" + BIGD, 0, ROUND_FLOOR))
case("dec.ceil", ["-0.5"], dquant("-0.5", 0, ROUND_CEILING))
case("dec.ceil", ["2.000000000000000000000001"], dquant("2.000000000000000000000001", 0, ROUND_CEILING))
case("dec.ceil", [BIGD], dquant(BIGD, 0, ROUND_CEILING))
case("dec.trunc", ["-2.7"], dquant("-2.7", 0, ROUND_DOWN))
case("dec.trunc", ["2.7"], dquant("2.7", 0, ROUND_DOWN))
case("dec.trunc", ["-" + BIGD], dquant("-" + BIGD, 0, ROUND_DOWN))
case("dec.scale", ["1.500"], dscale("1.500"))
case("dec.scale", ["100"], dscale("100"))
case("dec.scale", ["1E+2"], dscale("1E+2"))
case("dec.scale", ["-0.000123"], dscale("-0.000123"))
case("dec.scale", [LONGF], dscale(LONGF))

# ---- decimal sequences
DSEQ = ["0.1", "-2.5", "3", BIGD, "-0.000001"]
case("dec.min", [DSEQ], fx(min(D(x) for x in DSEQ)))
case("dec.min", [["1.0", "1"]], "1")
case("dec.max", [DSEQ], fx(max(D(x) for x in DSEQ)))
case("dec.max", [["-1.50", "-2"]], fx(D("-1.50")))
case("dec.sum", [["0.1"] * 10], dsum(["0.1"] * 10))
case("dec.sum", [DSEQ], dsum(DSEQ))
case("dec.sum", [["0.1", "0.2"]], dadd("0.1", "0.2"))
case("dec.product", [["1.5", "-2", "0.25"]], fx(CTX.multiply(CTX.multiply(D("1.5"), D("-2")), D("0.25"))))
case("dec.product", [[BIGD, "1.1", "-3"]], fx(CTX.multiply(CTX.multiply(D(BIGD), D("1.1")), D("-3"))))
case("dec.pow", ["1.5", 3], dpow("1.5", 3))
case("dec.pow", ["-1.1", 0], "1")
case("dec.pow", ["1.01", 50], dpow("1.01", 50))
case("dec.pow", ["-2.5", 7], dpow("-2.5", 7))
case("dec.to_number", ["0.1"], float(D("0.1")))
case("dec.to_number", ["9007199254740993"], float(D("9007199254740993")))
case("dec.to_number", ["1e-400"], float(D("1e-400")))
case("dec.to_number", ["-123456789012345678901234567890.123456789"], float(D("-123456789012345678901234567890.123456789")))
case("dec.to_number", ["0.1000000000000000055511151231257827"], float(D("0.1000000000000000055511151231257827")))


# ---------------------------------------------------------------- errors
LONG = "1" * 100_001
INT_ARITY = {
    "int.add": 2, "int.sub": 2, "int.mul": 2, "int.div": 2, "int.mod": 2, "int.pow": 2,
    "int.gcd": 2, "int.lcm": 2, "int.abs": 1, "int.neg": 1, "int.sign": 1, "int.cmp": 2,
    "int.divmod": 2, "int.div_floor": 2, "int.mod_floor": 2, "int.divmod_floor": 2,
    "int.sqrt": 1, "int.shl": 2, "int.shr": 2, "int.bit_length": 1, "int.min": 1,
    "int.max": 1, "int.sum": 1, "int.product": 1, "int.mod_pow": 3, "int.mod_inverse": 2,
    "dec.add": 2, "dec.sub": 2, "dec.mul": 2, "dec.div": 2, "dec.mod": 2, "dec.abs": 1,
    "dec.neg": 1, "dec.cmp": 2, "dec.round": 2, "dec.round_even": 2, "dec.floor": 1,
    "dec.ceil": 1, "dec.trunc": 1, "dec.scale": 1, "dec.min": 1, "dec.max": 1,
    "dec.sum": 1, "dec.product": 1, "dec.pow": 2, "dec.to_number": 1,
}
ERRORS: list = []
# wrong arity: one argument too many for every operation, and none at all
for _op, _n in INT_ARITY.items():
    _fill = [["1"]] if _op.endswith(("min", "max", "sum", "product")) else ["1"]
    ERRORS.append((_op, _fill * (_n + 1), "ARG"))
    ERRORS.append((_op, [], "ARG"))

ERRORS += [
    # division by zero
    ("int.div", ["5", "0"], "DIV0"),
    ("int.mod", [s(BIG), "0"], "DIV0"),
    ("int.divmod", ["5", "0"], "DIV0"),
    ("int.div_floor", ["-5", "0"], "DIV0"),
    ("int.mod_floor", ["5", "0"], "DIV0"),
    ("int.divmod_floor", ["5", "-0"], "DIV0"),
    ("int.mod_pow", ["2", "3", "0"], "DIV0"),
    ("dec.div", ["1.5", "0.000"], "DIV0"),
    ("dec.mod", ["1.5", "0"], "DIV0"),
    # invalid digit strings / wrong JSON types
    ("int.add", ["12a", "1"], "TYPE"),
    ("int.add", ["1.5", "1"], "TYPE"),
    ("int.mul", [1.5, 2], "TYPE"),
    ("int.sub", [None, "1"], "TYPE"),
    ("int.sqrt", [""], "TYPE"),
    ("dec.add", ["1.2.3", "1"], "TYPE"),
    ("dec.mul", ["abc", "1"], "TYPE"),
    ("dec.cmp", [[1], "1"], "TYPE"),
    ("int.sum", ["1"], "TYPE"),
    ("dec.sum", ["1"], "TYPE"),
    ("int.min", [["1", "x"]], "TYPE"),
    ("int.pow", ["2", "3"], "TYPE"),          # exponent must be a JSON unsigned integer
    ("int.pow", ["2", -1], "TYPE"),
    ("dec.pow", ["1.5", -1], "TYPE"),         # negative exponent refused: result would not be exact
    ("int.shl", ["1", -1], "TYPE"),
    ("int.shr", ["1", 1.5], "TYPE"),
    ("dec.round", ["1.5", "2"], "TYPE"),
    # empty sequences
    ("int.sum", [[]], "EMPTY"),
    ("int.product", [[]], "EMPTY"),
    ("int.min", [[]], "EMPTY"),
    ("int.max", [[]], "EMPTY"),
    ("dec.sum", [[]], "EMPTY"),
    ("dec.product", [[]], "EMPTY"),
    ("dec.min", [[]], "EMPTY"),
    ("dec.max", [[]], "EMPTY"),
    # domain
    ("int.sqrt", ["-1"], "DOMAIN"),
    ("int.sqrt", [s(NBIG)], "DOMAIN"),
    ("int.mod_inverse", ["4", "8"], "DOMAIN"),
    ("int.mod_inverse", ["3", "0"], "DOMAIN"),
    ("int.mod_inverse", ["3", "-7"], "DOMAIN"),
    ("int.mod_pow", ["2", "-1", "7"], "DOMAIN"),
    ("dec.to_number", ["1e400"], "NONFINITE"),
    ("dec.to_number", ["-1e309"], "NONFINITE"),
    # limits
    ("int.add", [LONG, "1"], "LIMIT"),
    ("dec.add", [LONG, "1"], "LIMIT"),
    ("int.pow", ["2", 1_000_001], "LIMIT"),
    ("dec.pow", ["1.5", 1_000_001], "LIMIT"),
    ("int.shl", ["1", 1_000_001], "LIMIT"),
    ("int.shr", ["1", 1_000_001], "LIMIT"),
    ("dec.round", ["1.5", 100_001], "LIMIT"),
    ("dec.round_even", ["1.5", -100_001], "LIMIT"),
    ("int.sum", [["1"] * 100_001], "LIMIT"),
    ("int.pow", ["10", 1_000_000], "OUT_LIMIT"),
    ("dec.pow", ["9" * 99_999, 11], "OUT_LIMIT"),
]


# ---------------------------------------------------------------- properties
def _rint(rng: random.Random, max_digits: int = 300, allow_zero: bool = True) -> int:
    n = rng.randint(1, max_digits)
    v = rng.randint(10 ** (n - 1) if n > 1 else 0, 10 ** n - 1)
    if not allow_zero and v == 0:
        v = 1
    return -v if rng.random() < 0.5 else v


def _rdec(rng: random.Random, max_digits: int = 150) -> str:
    """Random decimal with a non-zero integer part and a fraction whose last
    digit is 1, 3, 7 or 9, so products never gain trailing zeros or become
    tiny (keeps every result inside plain fixed-point notation)."""
    ip = rng.randint(1, 10 ** rng.randint(1, max_digits) - 1)
    fd = rng.randint(1, max_digits)
    frac = "".join(rng.choice("0123456789") for _ in range(fd - 1)) + rng.choice("1379")
    return ("-" if rng.random() < 0.5 else "") + f"{ip}.{frac}"


def _get(run, op, args, fails):
    kind, val = run(op, args)
    if kind != "ok":
        fails.append(f"{op}{str(args)[:80]} -> error {val}")
        return None
    return val


def prop_truncated_division(run):
    rng, fails = random.Random(2101), []
    for _ in range(30):
        a, b = _rint(rng), _rint(rng, allow_zero=False)
        q = _get(run, "int.div", [s(a), s(b)], fails)
        r = _get(run, "int.mod", [s(a), s(b)], fails)
        qr = _get(run, "int.divmod", [s(a), s(b)], fails)
        if q is None or r is None or qr is None:
            continue
        qi, ri = int(q), int(r)
        if q != s(tdiv(a, b)) or r != s(tmod(a, b)) or qr != [q, r]:
            fails.append(f"trunc div/mod mismatch a={a} b={b}: {q} {r} {qr}")
        if qi * b + ri != a or abs(ri) >= abs(b) or (ri != 0 and sign(ri) != sign(a)):
            fails.append(f"(a div b)*b + (a mod b) != a or bad remainder sign, a={a} b={b}")
    return fails


def prop_floored_division(run):
    rng, fails = random.Random(2102), []
    for _ in range(30):
        a, b = _rint(rng), _rint(rng, allow_zero=False)
        q = _get(run, "int.div_floor", [s(a), s(b)], fails)
        r = _get(run, "int.mod_floor", [s(a), s(b)], fails)
        qr = _get(run, "int.divmod_floor", [s(a), s(b)], fails)
        if q is None or r is None or qr is None:
            continue
        qi, ri = int(q), int(r)
        if q != s(a // b) or r != s(a % b) or qr != [q, r]:
            fails.append(f"floor div/mod mismatch a={a} b={b}: {q} {r} {qr}")
        if qi * b + ri != a or abs(ri) >= abs(b) or (ri != 0 and sign(ri) != sign(b)):
            fails.append(f"floor identity or remainder sign broken, a={a} b={b}")
    return fails


def prop_gcd_lcm(run):
    rng, fails = random.Random(2103), []
    for _ in range(30):
        k = _rint(rng, 60, allow_zero=False)
        a, b = _rint(rng, 150) * k, _rint(rng, 150) * k     # share a factor
        g = _get(run, "int.gcd", [s(a), s(b)], fails)
        l = _get(run, "int.lcm", [s(a), s(b)], fails)
        if g is None or l is None:
            continue
        if g != s(math.gcd(a, b)) or l != s(math.lcm(a, b)):
            fails.append(f"gcd/lcm differ from math.gcd/math.lcm for a={a} b={b}")
        if int(g) * int(l) != abs(a * b):
            fails.append(f"gcd*lcm != |a*b| for a={a} b={b}")
    return fails


def prop_pow_matches_python(run):
    rng, fails = random.Random(2104), []
    for _ in range(25):
        a, n = _rint(rng, 300), rng.randint(0, 12)
        got = _get(run, "int.pow", [s(a), n], fails)
        if got is not None and got != s(a ** n):
            fails.append(f"int.pow({a}, {n}) differs from Python a**n")
        b, e, m = _rint(rng), abs(_rint(rng)), _rint(rng, allow_zero=False)
        got = _get(run, "int.mod_pow", [s(b), s(e), s(m)], fails)
        if got is not None and got != s(pow(b, e, m)):
            fails.append(f"int.mod_pow({b}, {e}, {m}) = {got}, pow() = {pow(b, e, m)}")
        mm = abs(m) + 2
        if math.gcd(b, mm) == 1:
            got = _get(run, "int.mod_inverse", [s(b), s(mm)], fails)
            if got is not None and got != s(pow(b, -1, mm)):
                fails.append(f"int.mod_inverse({b}, {mm}) = {got}, pow(a,-1,m) = {pow(b, -1, mm)}")
    return fails


def prop_shift_and_sqrt(run):
    rng, fails = random.Random(2105), []
    for _ in range(25):
        a, k = _rint(rng), rng.randint(0, 700)
        up = _get(run, "int.shl", [s(a), k], fails)
        down = _get(run, "int.shr", [s(a), k], fails)
        if up is not None and up != s(a * 2 ** k):
            fails.append(f"int.shl({a}, {k}) != a * 2**k")
        if down is not None and down != s(a >> k):
            fails.append(f"int.shr({a}, {k}) != floor(a / 2**k)")
        n = abs(a)
        r = _get(run, "int.sqrt", [s(n)], fails)
        if r is not None and (r != s(math.isqrt(n)) or not (int(r) ** 2 <= n < (int(r) + 1) ** 2)):
            fails.append(f"int.sqrt({n}) = {r}, isqrt = {math.isqrt(n)}")
        bl = _get(run, "int.bit_length", [s(a)], fails)
        if bl is not None and bl != a.bit_length():
            fails.append(f"int.bit_length({a}) = {bl}, expected {a.bit_length()}")
    return fails


def prop_dec_add_sub_inverse(run):
    rng, fails = random.Random(2106), []
    for _ in range(30):
        a, b = _rdec(rng), _rdec(rng)
        total = _get(run, "dec.add", [a, b], fails)
        if total is None:
            continue
        if total != dadd(a, b):
            fails.append(f"dec.add({a}, {b}) = {total}, Decimal = {dadd(a, b)}")
        back = _get(run, "dec.sub", [total, b], fails)
        if back is not None and back != fx(a):
            fails.append(f"dec.sub(dec.add(a, b), b) = {back}, expected {fx(a)}")
    return fails


def prop_dec_mul_reference(run):
    rng, fails = random.Random(2107), []
    for _ in range(30):
        a, b = _rdec(rng), _rdec(rng)
        got = _get(run, "dec.mul", [a, b], fails)
        if got is not None and got != dmul(a, b):
            fails.append(f"dec.mul({a}, {b}) = {got}, Decimal = {dmul(a, b)}")
    for _ in range(10):
        xs = [_rdec(rng, 40) for _ in range(rng.randint(1, 6))]
        prod = Decimal(1)
        for x in xs:
            prod = CTX.multiply(prod, D(x))
        got = _get(run, "dec.product", [xs], fails)
        if got is not None and got != fx(prod):
            fails.append(f"dec.product({xs}) = {got}, Decimal = {fx(prod)}")
    return fails


def prop_compare_consistent_with_sub(run):
    rng, fails = random.Random(2108), []
    for i in range(30):
        a = _rint(rng)
        b = a if i % 5 == 0 else _rint(rng)
        c = _get(run, "int.cmp", [s(a), s(b)], fails)
        diff = _get(run, "int.sub", [s(a), s(b)], fails)
        if c is None or diff is None:
            continue
        sg = _get(run, "int.sign", [diff], fails)
        if c != sign(a - b) or sg != c:
            fails.append(f"int.cmp({a}, {b}) = {c}, sign(int.sub) = {sg}, expected {sign(a - b)}")
    for i in range(30):
        a = _rdec(rng)
        b = a + "000" if i % 5 == 0 else _rdec(rng)     # equal value, different scale
        c = _get(run, "dec.cmp", [a, b], fails)
        diff = _get(run, "dec.sub", [a, b], fails)
        if c is None or diff is None:
            continue
        if c != D(a).compare(D(b)) or sign(D(diff)) != c:
            fails.append(f"dec.cmp({a}, {b}) = {c} inconsistent with dec.sub = {diff}")
    return fails


def prop_rounding_modes(run):
    """dec.round / dec.round_even equal Python quantize in their mode, and agree
    with each other everywhere except on exact ties."""
    rng, fails = random.Random(2109), []
    for i in range(30):
        ip = rng.randint(0, 10 ** 30)
        fd = rng.randint(1, 30)
        frac = "".join(rng.choice("0123456789") for _ in range(fd))
        if i % 3 == 0:
            frac = frac[: rng.randint(0, fd - 1)] + "5"            # force a tie at some place
        x = ("-" if rng.random() < 0.5 else "") + f"{ip}.{frac}"
        n = rng.randint(-3, len(frac))
        up = _get(run, "dec.round", [x, n], fails)
        ev = _get(run, "dec.round_even", [x, n], fails)
        if up is None or ev is None:
            continue
        if up != dquant(x, n, ROUND_HALF_UP):
            fails.append(f"dec.round({x}, {n}) = {up}, ROUND_HALF_UP = {dquant(x, n, ROUND_HALF_UP)}")
        if ev != dquant(x, n, ROUND_HALF_EVEN):
            fails.append(f"dec.round_even({x}, {n}) = {ev}, ROUND_HALF_EVEN = {dquant(x, n, ROUND_HALF_EVEN)}")
        tie = CTX.multiply(CTX.abs(CTX.subtract(D(x), D(dquant(x, n, ROUND_DOWN)))), CTX.power(Decimal(10), n)) == Decimal("0.5")
        if not tie and up != ev:
            fails.append(f"round and round_even disagree off a tie: {x} to {n}")
    return fails


PROPERTIES = [
    prop_truncated_division,
    prop_floored_division,
    prop_gcd_lcm,
    prop_pow_matches_python,
    prop_shift_and_sqrt,
    prop_dec_add_sub_inverse,
    prop_dec_mul_reference,
    prop_compare_consistent_with_sub,
    prop_rounding_modes,
]


# ---------------------------------------------------------------- known defects
# (op, args, engine value observed, correct value, why). Kept out of CASES so the
# file passes; each must move back into CASES once the engine is fixed.
_TINY = "0.999999999999999999999999999999"
_E150 = "1" + "0" * 150
# Found by this file, fixed in v2.1 (src/fixes_v2.rs) and now checked by
# verify/themes/math_fixes.py. Kept as the record of what was wrong.
FIXED_IN_V2_1 = [
    ("dec.mul", ["0.001", "0.0001"], "1E-7", dmul("0.001", "0.0001"),
     "exact result in exponent notation: bigdecimal Display switches to E-form below 1e-6; "
     "contract in docs/V12_OPERATIONS.md says no exact result is ever in exponent notation"),
    ("dec.sub", ["1", _TINY], "1E-30", dsub("1", _TINY),
     "same exponent-notation defect for a small difference"),
    ("dec.pow", ["0.1", 8], "1E-8", dpow("0.1", 8),
     "same exponent-notation defect"),
    ("dec.mul", ["1e10", "1e10"], "1e+20", dmul("1e10", "1e10"),
     "integer with more than 15 trailing zeros printed as '1e+20' (lower-case e, unlike the 'E' of small values)"),
    ("dec.div", ["1e150", "3"], "3" * 100 + "e+50", ddiv("1e150", "3"),
     "exponent notation; and the result depends on how the dividend is spelled: "
     "dec.div('1' + 150 zeros, '3') returns 150 threes (all integer digits kept, no 100-digit cap) "
     "while '1e150' gives 100 threes x 10^50 - one value, two different answers"),
    ("dec.div", [_E150, "3"], "3" * 150, ddiv(_E150, "3"),
     "precision is 100 significant digits only when the dividend's coefficient is short; "
     "a long integer dividend keeps every integer digit (bigdecimal impl_division counts precision "
     "from the first quotient's digit count) - inconsistent with '1e150' / '3'"),
    ("int.mod_inverse", ["-5", "1"], "1", s(pow(-5, -1, 1)),
     "result outside [0, m): num-bigint modinv returns m - 0 for a negative operand when the inverse is 0 "
     "(only possible for m = 1); int.mod_inverse('5', '1') correctly returns '0'"),
]
