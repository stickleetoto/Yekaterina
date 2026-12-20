"""Theme v2.1 Math - core arithmetic, elementary functions, bits and radix.

Covers the 55 operations of the math.*, bit.* and base.* families declared in
src/registry.rs and implemented in src/engine.rs (math.add .. math.tan),
src/extra_math.rs (math.cbrt .. math.approx_eq) and src/radix.rs (bit.*,
base.*).

Every expected value is computed here from the definition: exact rational
arithmetic (fractions.Fraction, correctly rounded back to float), high
precision decimal (decimal.Decimal exp/ln/log10/sqrt and a Machin pi), Python
math for the trigonometric family, and Python int arithmetic for bits and
radix strings. No value is copied from the engine.

Conventions taken from the implementation (and the registry summaries):
- math.* take and return f64; a non-finite result is the error NONFINITE.
- math.div / math.mod / math.recip with a zero divisor give DIV0.
- math.mod is the truncated remainder (fmod): sign of the dividend.
- math.round ties half away from zero; optional integer digits clamped to
  -12..12.
- trigonometric functions use radians; math.atan2 takes (y, x).
- math.log takes (x, base).
- bit.* work on u64 (JSON non-negative integers <= 2**64-1); a shift or bit
  index >= 64 is DOMAIN; negative or fractional input is TYPE.
- base.* radix 2..36 (DOMAIN otherwise); output digits are lowercase, a
  negative number is written with a leading '-'; input digits are
  case-insensitive; an unparsable string is TYPE (base.is_valid -> false).
"""
from __future__ import annotations

import math
import random
from decimal import Decimal, getcontext, localcontext
from fractions import Fraction

getcontext().prec = 60
U64 = (1 << 64) - 1
DIGITS = "0123456789abcdefghijklmnopqrstuvwxyz"

# --------------------------------------------------------------------------
# reference helpers (definitions, not the engine's algorithms)
# --------------------------------------------------------------------------


def F(x) -> Fraction:
    return Fraction(x)


def fl(q) -> float:
    """Correctly rounded float of an exact rational / Decimal."""
    return float(q)


def D(x) -> Decimal:
    return Decimal(x)  # exact binary value of a float


def dec_atan_inv(n: int) -> Decimal:
    # arctan(1/n) by its Taylor series
    x = Decimal(1) / n
    x2 = x * x
    term, total, k = x, x, 1
    eps = Decimal(10) ** -(getcontext().prec + 2)
    while abs(term) > eps:
        term *= -x2
        total += term / (2 * k + 1)
        k += 1
    return total


with localcontext() as _ctx:
    _ctx.prec = 70
    PI = +(16 * dec_atan_inv(5) - 4 * dec_atan_inv(239))
PI_F = float(PI)


def rel(x: float, r: float = 1e-12) -> float:
    """Relative tolerance; 0 only when the expected value is exactly 0."""
    return r * abs(x)


def rel1(x: float, r: float = 1e-12) -> float:
    """Relative above 1, absolute below (for O(1)-scaled results such as trig)."""
    return r * max(1.0, abs(x))


def d_exp(x: float) -> float:
    return fl(D(x).exp())


def d_ln(x: float) -> float:
    return fl(D(x).ln())


def d_log10(x: float) -> float:
    return fl(D(x).log10())


def d_log2(x: float) -> float:
    return fl(D(x).ln() / Decimal(2).ln())


def d_log(x: float, b: float) -> float:
    return fl(D(x).ln() / D(b).ln())


def d_cbrt(x: float) -> float:
    if x == 0:
        return 0.0
    mag = D(abs(x))
    # Newton iteration on y^3 = mag in Decimal
    y = Decimal(abs(x) ** (1.0 / 3.0))
    for _ in range(8):
        y = (2 * y + mag / (y * y)) / 3
    return math.copysign(fl(y), x)


def d_sinh(x: float) -> float:
    e = D(x).exp()
    return fl((e - 1 / e) / 2)


def d_cosh(x: float) -> float:
    e = D(x).exp()
    return fl((e + 1 / e) / 2)


def d_tanh(x: float) -> float:
    e2 = (2 * D(x)).exp()
    return fl((e2 - 1) / (e2 + 1))


def d_exp2(x: float) -> float:
    if x == int(x):
        return fl(Fraction(2) ** int(x))
    return fl((D(x) * Decimal(2).ln()).exp())


def deg2rad(x: float) -> float:
    return fl(D(x) * PI / 180)


def rad2deg(x: float) -> float:
    return fl(D(x) * 180 / PI)


def fmod_ref(a: float, b: float) -> float:
    q = F(a) / F(b)
    return fl(F(a) - int(q) * F(b))  # int() truncates toward zero


def round_ref(x: float, digits: int = 0) -> float:
    """Half away from zero on the exact value of x, digits clamped -12..12."""
    d = max(-12, min(12, digits))
    q = F(x) * Fraction(10) ** d
    n = math.floor(abs(q) + Fraction(1, 2))
    n = n if q >= 0 else -n
    return fl(Fraction(n) / Fraction(10) ** d)


def floor_ref(x: float) -> float:
    return float(math.floor(F(x)))


def ceil_ref(x: float) -> float:
    return float(math.ceil(F(x)))


def trunc_ref(x: float) -> float:
    return float(int(F(x)))


def fract_ref(x: float) -> float:
    return fl(F(x) - int(F(x)))


def hypot_ref(x: float, y: float) -> float:
    s = F(x) ** 2 + F(y) ** 2
    return fl((Decimal(s.numerator) / Decimal(s.denominator)).sqrt())


def sqrt_ref(x: float) -> float:
    return fl(D(x).sqrt())


def to_base(n: int, b: int) -> str:
    if n == 0:
        return "0"
    neg, n = n < 0, abs(n)
    out = []
    while n:
        n, r = divmod(n, b)
        out.append(DIGITS[r])
    return ("-" if neg else "") + "".join(reversed(out))


def from_base(s: str, b: int) -> int | None:
    """Strict: optional single leading '-', then >= 1 digit valid for b."""
    s = s.strip()
    neg = s.startswith("-")
    body = s[1:] if neg else s
    if not body:
        return None
    n = 0
    for ch in body.lower():
        v = DIGITS.find(ch)
        if v < 0 or v >= b:
            return None
        n = n * b + v
    return -n if neg else n


# --------------------------------------------------------------------------
# value cases
# --------------------------------------------------------------------------

BIG = 2**60 + 12345          # exact integer past 2**53 (as u64 / int)
BIGF = float(2**60)          # exactly representable float past 2**53
HUGE = 1e300
TINY = 1e-300
A64 = 0xF0F0_F0F0_F0F0_F0F0
B64 = 0xFF00_FF00_FF00_FF00
C64 = 0x8000_0000_0000_0001

CASES = [
    # ---- add / sub / mul / div: correctly rounded exact arithmetic ----
    ("math.add", [0.1, 0.2], fl(F(0.1) + F(0.2)), 0),
    ("math.add", [HUGE, HUGE], fl(F(HUGE) * 2), 0),
    ("math.add", [TINY, -TINY], 0.0, 0),
    ("math.add", [2**60, 2**53], fl(F(2**60) + F(2**53)), 0),
    ("math.sub", [0.3, 0.1], fl(F(0.3) - F(0.1)), 0),
    ("math.sub", [-HUGE, HUGE], fl(-F(HUGE) * 2), 0),
    ("math.sub", [TINY, 1e-301], fl(F(TINY) - F(1e-301)), 0),
    ("math.mul", [1.5, -4], -6.0, 0),
    ("math.mul", [1e-200, 1e-200], fl(F(1e-200) * F(1e-200)), 0),  # underflow to 0
    ("math.mul", [2**31, 2**31], float(2**62), 0),
    ("math.mul", [1e154, 1e154], fl(F(1e154) * F(1e154)), 0),
    ("math.div", [1, 3], fl(Fraction(1, 3)), 0),
    ("math.div", [-7, 2], -3.5, 0),
    ("math.div", [HUGE, 1e-5], fl(F(HUGE) / F(1e-5)), 0),
    ("math.div", [0, -5], 0.0, 0),
    # ---- mod: truncated remainder (fmod) ----
    ("math.mod", [7.5, 2], fmod_ref(7.5, 2), 0),
    ("math.mod", [-7.5, 2], fmod_ref(-7.5, 2), 0),
    ("math.mod", [7.5, -2], fmod_ref(7.5, -2), 0),
    ("math.mod", [HUGE, 3], fmod_ref(HUGE, 3), 0),
    ("math.mod", [BIGF + 2**12, 7], fmod_ref(BIGF + 2**12, 7), 0),
    ("math.mod", [TINY, 1], TINY, 0),
    # ---- pow ----
    ("math.pow", [2, 10], 1024.0, 0),
    ("math.pow", [2, -1074], fl(Fraction(1, 2**1074)), 0),
    ("math.pow", [-2, 3], -8.0, 0),
    ("math.pow", [0, 0], 1.0, 0),
    ("math.pow", [9, 0.5], 3.0, rel(3.0)),
    ("math.pow", [1e10, 30], fl(F(1e10) ** 30), rel(1e300)),
    ("math.pow", [2, 0.5], sqrt_ref(2.0), rel(1.4)),
    # ---- sqrt ----
    ("math.sqrt", [2], sqrt_ref(2.0), 0),
    ("math.sqrt", [0], 0.0, 0),
    ("math.sqrt", [TINY], sqrt_ref(TINY), 0),
    ("math.sqrt", [HUGE], sqrt_ref(HUGE), 0),
    ("math.sqrt", [2**60], float(2**30), 0),
    # ---- abs ----
    ("math.abs", [-3.5], 3.5, 0),
    ("math.abs", [-TINY], TINY, 0),
    ("math.abs", [-HUGE], HUGE, 0),
    ("math.abs", [0], 0.0, 0),
    # ---- round: half away from zero, digits clamped -12..12 ----
    ("math.round", [2.5], round_ref(2.5), 0),
    ("math.round", [-2.5], round_ref(-2.5), 0),
    ("math.round", [0.5], round_ref(0.5), 0),
    ("math.round", [-0.4999999999999999], round_ref(-0.4999999999999999), 0),
    ("math.round", [HUGE], HUGE, 0),
    ("math.round", [TINY], 0.0, 0),
    ("math.round", [1.25, 1], round_ref(1.25, 1), rel(1.3)),
    ("math.round", [-1.25, 1], round_ref(-1.25, 1), rel(1.3)),
    ("math.round", [1.005, 2], round_ref(1.005, 2), rel(1.0)),  # exact value 1.00499..
    ("math.round", [0.125, 2], round_ref(0.125, 2), rel(0.13)),  # exact binary tie
    ("math.round", [1234.5, -2], round_ref(1234.5, -2), rel(1200.0)),
    ("math.round", [0.1234567890123456, 20], round_ref(0.1234567890123456, 20), rel(0.12)),
    ("math.round", [HUGE, 2], HUGE, rel(HUGE)),
    # ---- floor / ceil / trunc / fract ----
    ("math.floor", [-2.5], floor_ref(-2.5), 0),
    ("math.floor", [2.999], floor_ref(2.999), 0),
    ("math.floor", [-TINY], floor_ref(-TINY), 0),
    ("math.floor", [HUGE], floor_ref(HUGE), 0),
    ("math.floor", [BIGF + 2**9], BIGF + 2**9, 0),
    ("math.ceil", [-2.5], ceil_ref(-2.5), 0),
    ("math.ceil", [2.000001], ceil_ref(2.000001), 0),
    ("math.ceil", [TINY], ceil_ref(TINY), 0),
    ("math.ceil", [-HUGE], ceil_ref(-HUGE), 0),
    ("math.trunc", [-2.7], trunc_ref(-2.7), 0),
    ("math.trunc", [2.7], trunc_ref(2.7), 0),
    ("math.trunc", [HUGE], trunc_ref(HUGE), 0),
    ("math.trunc", [-TINY], 0.0, 0),
    ("math.fract", [2.75], fract_ref(2.75), 0),
    ("math.fract", [-2.75], fract_ref(-2.75), 0),
    ("math.fract", [HUGE], fract_ref(HUGE), 0),
    ("math.fract", [2.0**51 + 0.5], fract_ref(2.0**51 + 0.5), 0),
    ("math.fract", [-TINY], -TINY, 0),
    # ---- min / max / clamp ----
    ("math.min", [3, -1], -1.0, 0),
    ("math.min", [-HUGE, TINY], -HUGE, 0),
    ("math.min", [BIGF, BIGF + 256], BIGF, 0),
    ("math.max", [3, -1], 3.0, 0),
    ("math.max", [-TINY, 0], 0.0, 0),
    ("math.max", [BIGF, BIGF + 256], BIGF + 256, 0),
    ("math.clamp", [5, 0, 3], 3.0, 0),
    ("math.clamp", [-5, 0, 3], 0.0, 0),
    ("math.clamp", [1.5, 0, 3], 1.5, 0),
    ("math.clamp", [HUGE, -1, 1], 1.0, 0),
    ("math.clamp", [7, 7, 7], 7.0, 0),
    # ---- exp / ln / log10 / log2 / log / exp2 ----
    ("math.exp", [1], d_exp(1.0), rel(2.7)),
    ("math.exp", [0], 1.0, 0),
    ("math.exp", [709], d_exp(709.0), rel(d_exp(709.0))),
    ("math.exp", [-700], d_exp(-700.0), rel(d_exp(-700.0))),
    ("math.exp", [-1000], 0.0, 0),
    ("math.exp", [TINY], 1.0, 0),
    ("math.ln", [10], d_ln(10.0), rel(2.3)),
    ("math.ln", [1], 0.0, 0),
    ("math.ln", [TINY], d_ln(TINY), rel(690.0)),
    ("math.ln", [HUGE], d_ln(HUGE), rel(690.0)),
    ("math.ln", [5e-324], d_ln(5e-324), rel(744.0)),
    ("math.log10", [1000], 3.0, rel(3.0)),
    ("math.log10", [2], d_log10(2.0), rel(0.3)),
    ("math.log10", [TINY], d_log10(TINY), rel(300.0)),
    ("math.log10", [1.7976931348623157e308], d_log10(1.7976931348623157e308), rel(308.0)),
    ("math.log2", [8], 3.0, rel(3.0)),
    ("math.log2", [5e-324], -1074.0, rel(1074.0)),
    ("math.log2", [HUGE], d_log2(HUGE), rel(997.0)),
    ("math.log2", [2**60], 60.0, rel(60.0)),
    ("math.log", [8, 2], 3.0, rel(3.0)),
    ("math.log", [100, 10], 2.0, rel(2.0)),
    ("math.log", [8, 0.5], -3.0, rel(3.0)),
    ("math.log", [HUGE, TINY], -1.0, rel(1.0)),
    ("math.log", [3, 7], d_log(3.0, 7.0), rel(0.56)),
    ("math.exp2", [10], 1024.0, 0),
    ("math.exp2", [-1074], 5e-324, 0),
    ("math.exp2", [0.5], d_exp2(0.5), rel(1.4)),
    ("math.exp2", [1023.5], d_exp2(1023.5), rel(d_exp2(1023.5))),
    ("math.exp2", [-1.5], d_exp2(-1.5), rel(0.35)),
    # ---- trigonometry (radians) ----
    ("math.sin", [PI_F / 6], math.sin(PI_F / 6), rel1(0.5)),
    ("math.sin", [0], 0.0, 0),
    ("math.sin", [TINY], TINY, rel(TINY)),
    ("math.sin", [-PI_F / 2], -1.0, rel1(1.0)),
    ("math.sin", [1e22], math.sin(1e22), rel1(1.0)),
    ("math.sin", [30], math.sin(30.0), rel1(1.0)),  # radians, not degrees
    ("math.cos", [0], 1.0, 0),
    ("math.cos", [PI_F], -1.0, rel1(1.0)),
    ("math.cos", [PI_F / 3], math.cos(PI_F / 3), rel1(0.5)),
    ("math.cos", [TINY], 1.0, 0),
    ("math.cos", [-1e6], math.cos(-1e6), rel1(1.0)),
    ("math.tan", [PI_F / 4], math.tan(PI_F / 4), rel1(1.0)),
    ("math.tan", [-TINY], -TINY, rel(TINY)),
    ("math.tan", [PI_F / 2], math.tan(PI_F / 2), rel(math.tan(PI_F / 2), 1e-9)),
    ("math.tan", [1], math.tan(1.0), rel1(1.6)),
    ("math.asin", [0.5], fl(PI / 6), rel1(0.5)),
    ("math.asin", [1], fl(PI / 2), rel1(1.6)),
    ("math.asin", [-1], fl(-PI / 2), rel1(1.6)),
    ("math.asin", [TINY], TINY, rel(TINY)),
    ("math.acos", [0.5], fl(PI / 3), rel1(1.0)),
    ("math.acos", [-1], PI_F, rel1(3.2)),
    ("math.acos", [1], 0.0, 0),
    ("math.acos", [0], fl(PI / 2), rel1(1.6)),
    ("math.atan", [1], fl(PI / 4), rel1(0.8)),
    ("math.atan", [HUGE], fl(PI / 2), rel1(1.6)),
    ("math.atan", [-TINY], -TINY, rel(TINY)),
    ("math.atan", [-1], fl(-PI / 4), rel1(0.8)),
    ("math.atan2", [1, 1], fl(PI / 4), rel1(0.8)),
    ("math.atan2", [1, -1], fl(3 * PI / 4), rel1(2.4)),
    ("math.atan2", [-1, -1], fl(-3 * PI / 4), rel1(2.4)),
    ("math.atan2", [0, -1], PI_F, rel1(3.2)),
    ("math.atan2", [0, 0], 0.0, 0),
    ("math.atan2", [1, 0], fl(PI / 2), rel1(1.6)),  # (y, x): y first
    ("math.atan2", [HUGE, TINY], fl(PI / 2), rel1(1.6)),
    ("math.deg2rad", [180], PI_F, rel1(3.2)),
    ("math.deg2rad", [-90], fl(-PI / 2), rel1(1.6)),
    ("math.deg2rad", [HUGE], deg2rad(HUGE), rel(deg2rad(HUGE))),
    ("math.deg2rad", [TINY], deg2rad(TINY), rel(deg2rad(TINY))),
    ("math.rad2deg", [PI_F], rad2deg(PI_F), rel1(180.0)),
    ("math.rad2deg", [1], rad2deg(1.0), rel1(57.3)),
    ("math.rad2deg", [-TINY], rad2deg(-TINY), rel(rad2deg(TINY))),
    ("math.rad2deg", [1e306], rad2deg(1e306), rel(rad2deg(1e306))),
    # ---- hyperbolic ----
    ("math.sinh", [1], d_sinh(1.0), rel(1.18)),
    ("math.sinh", [TINY], TINY, rel(TINY)),
    ("math.sinh", [-700], d_sinh(-700.0), rel(d_sinh(-700.0))),
    ("math.sinh", [710], d_sinh(710.0), rel(d_sinh(710.0))),  # finite though exp(710) is not
    ("math.cosh", [0], 1.0, 0),
    ("math.cosh", [-1], d_cosh(1.0), rel(1.54)),
    ("math.cosh", [710], d_cosh(710.0), rel(d_cosh(710.0))),
    ("math.cosh", [TINY], 1.0, 0),
    ("math.tanh", [0.5], d_tanh(0.5), rel(0.46)),
    ("math.tanh", [20], d_tanh(20.0), rel(1.0)),
    ("math.tanh", [-TINY], -TINY, rel(TINY)),
    ("math.tanh", [-1000], -1.0, 0),
    # ---- cbrt / sign / hypot / recip / lerp / approx_eq ----
    ("math.cbrt", [27], 3.0, rel(3.0)),
    ("math.cbrt", [-27], -3.0, rel(3.0)),
    ("math.cbrt", [TINY], d_cbrt(TINY), rel(1e-100)),
    ("math.cbrt", [2**60], float(2**20), rel(2.0**20)),
    ("math.cbrt", [-HUGE], d_cbrt(-HUGE), rel(1e100)),
    ("math.cbrt", [2], d_cbrt(2.0), rel(1.26)),
    ("math.sign", [5], 1.0, 0),
    ("math.sign", [-TINY], -1.0, 0),
    ("math.sign", [0], 0.0, 0),
    ("math.sign", [HUGE], 1.0, 0),
    ("math.hypot", [3, 4], 5.0, 0),
    ("math.hypot", [HUGE, HUGE], hypot_ref(HUGE, HUGE), rel(1.4e300)),
    ("math.hypot", [TINY, TINY], hypot_ref(TINY, TINY), rel(1.4e-300)),
    ("math.hypot", [0, -7], 7.0, 0),
    ("math.hypot", [1, 1], hypot_ref(1.0, 1.0), rel(1.4)),
    ("math.recip", [4], 0.25, 0),
    ("math.recip", [3], fl(Fraction(1, 3)), 0),
    ("math.recip", [-TINY], fl(1 / F(-TINY)), rel(1e300)),
    ("math.recip", [HUGE], fl(1 / F(HUGE)), rel(1e-300)),
    ("math.lerp", [0, 10, 0.25], 2.5, 0),
    ("math.lerp", [5, 5, 100], 5.0, 0),
    ("math.lerp", [1, 3, -1], fl(F(1) + (F(3) - F(1)) * -1), 0),  # t not clamped
    ("math.lerp", [0.1, 0.3, 1], fl(F(0.1) + (F(0.3) - F(0.1))), rel(0.3, 1e-15)),
    ("math.lerp", [-1e300, 1e300, 0.25], fl(F(-1e300) + (F(1e300) - F(-1e300)) * F(0.25)), rel(5e299)),
    ("math.approx_eq", [1, 1.0000001, 1e-6], abs(F(1) - F(1.0000001)) <= F(1e-6), 0),
    ("math.approx_eq", [1, 2, 0.5], abs(F(1) - F(2)) <= F(0.5), 0),
    ("math.approx_eq", [1, 1.5, 0.5], abs(F(1) - F(1.5)) <= F(0.5), None),  # boundary
    ("math.approx_eq", [0.1 + 0.2, 0.3, 0], (0.1 + 0.2) == 0.3, 0),
    ("math.approx_eq", [0.1 + 0.2, 0.3, 5.551115123125783e-17],
     abs(F(0.1 + 0.2) - F(0.3)) <= F(5.551115123125783e-17), 0),
    ("math.approx_eq", [HUGE, -HUGE, 1e308], abs(F(HUGE) * 2) <= F(1e308), 0),
    # ---- bit.* on u64, values past 2**53 ----
    ("bit.and", [A64, B64], A64 & B64, 0),
    ("bit.and", [0, U64], 0, 0),
    ("bit.and", [BIG, U64], BIG, 0),
    ("bit.or", [A64, B64], A64 | B64, 0),
    ("bit.or", [0, 0], 0, 0),
    ("bit.or", [1 << 63, 1], (1 << 63) | 1, 0),
    ("bit.xor", [A64, B64], A64 ^ B64, 0),
    ("bit.xor", [U64, U64], 0, 0),
    ("bit.xor", [BIG, 1], BIG ^ 1, 0),
    ("bit.not", [0], U64, 0),
    ("bit.not", [U64], 0, 0),
    ("bit.not", [2**53 + 1], U64 ^ (2**53 + 1), 0),
    ("bit.shl", [1, 63], 1 << 63, 0),
    ("bit.shl", [U64, 4], (U64 << 4) & U64, 0),
    ("bit.shl", [5, 0], 5, 0),
    ("bit.shl", [BIG, 3], (BIG << 3) & U64, 0),
    ("bit.shr", [U64, 63], 1, 0),
    ("bit.shr", [1 << 63, 0], 1 << 63, 0),
    ("bit.shr", [2**53 + 1, 1], (2**53 + 1) >> 1, 0),
    ("bit.shr", [1, 1], 0, 0),
    ("bit.popcount", [0], 0, 0),
    ("bit.popcount", [U64], 64, 0),
    ("bit.popcount", [2**53 + 1], bin(2**53 + 1).count("1"), 0),
    ("bit.popcount", [A64], bin(A64).count("1"), 0),
    ("bit.test", [1 << 63, 63], True, 0),
    ("bit.test", [1 << 63, 62], False, 0),
    ("bit.test", [0, 0], False, 0),
    ("bit.test", [BIG, 0], bool(BIG & 1), 0),
    ("bit.set", [0, 63], 1 << 63, 0),
    ("bit.set", [U64, 5], U64, 0),
    ("bit.set", [BIG, 1], BIG | 2, 0),
    ("bit.clear", [U64, 63], U64 & ~(1 << 63), 0),
    ("bit.clear", [0, 0], 0, 0),
    ("bit.clear", [BIG, 60], BIG & ~(1 << 60), 0),
    ("bit.toggle", [2**53, 53], 0, 0),
    ("bit.toggle", [0, 0], 1, 0),
    ("bit.toggle", [U64, 63], U64 ^ (1 << 63), 0),
    # ---- base.* (radix strings, arbitrary size) ----
    ("base.convert", ["ff", 16, 2], to_base(0xFF, 2), 0),
    ("base.convert", ["FF", 16, 2], to_base(0xFF, 2), None),  # case-insensitive input
    ("base.convert", ["-zz", 36, 10], to_base(-(35 * 36 + 35), 10), 0),
    ("base.convert", ["0", 2, 36], "0", 0),
    ("base.convert", [to_base(2**200 + 7, 16), 16, 36], to_base(2**200 + 7, 36), 0),
    ("base.convert", [to_base(U64, 2), 2, 16], "ffffffffffffffff", 0),
    ("base.to10", ["777", 8], str(0o777), 0),
    ("base.to10", ["-1" + "0" * 100, 2], str(-(2**100)), 0),
    ("base.to10", ["Z", 36], "35", 0),
    ("base.to10", ["0", 2], "0", 0),
    ("base.to10", [to_base(2**64 + 1, 7), 7], str(2**64 + 1), 0),
    ("base.from10", [255, 16], to_base(255, 16), 0),
    ("base.from10", [-255, 2], to_base(-255, 2), 0),
    ("base.from10", ["123456789012345678901234567890", 36], to_base(123456789012345678901234567890, 36), 0),
    ("base.from10", [U64, 16], to_base(U64, 16), 0),
    ("base.from10", [-(2**63), 2], to_base(-(2**63), 2), 0),
    ("base.from10", [0, 2], "0", 0),
    ("base.from10", [str(-(10**40)), 36], to_base(-(10**40), 36), 0),
    ("base.is_valid", ["1012", 2], from_base("1012", 2) is not None, 0),
    ("base.is_valid", ["zz", 36], from_base("zz", 36) is not None, 0),
    ("base.is_valid", ["", 10], from_base("", 10) is not None, 0),
    ("base.is_valid", ["-ff", 16], from_base("-ff", 16) is not None, 0),
    ("base.is_valid", ["12.5", 10], from_base("12.5", 10) is not None, 0),
    ("base.is_valid", ["-", 10], from_base("-", 10) is not None, 0),
    ("base.is_valid", ["1" * 300, 2], from_base("1" * 300, 2) is not None, 0),
]

# --------------------------------------------------------------------------
# error contract (read from engine.rs / extra_math.rs / radix.rs)
# --------------------------------------------------------------------------

_ONE = ["math.sqrt", "math.abs", "math.floor", "math.ceil", "math.exp", "math.ln",
        "math.log10", "math.sin", "math.cos", "math.tan", "math.cbrt", "math.trunc",
        "math.fract", "math.sign", "math.deg2rad", "math.rad2deg", "math.asin",
        "math.acos", "math.atan", "math.sinh", "math.cosh", "math.tanh", "math.log2",
        "math.exp2", "math.recip", "bit.not", "bit.popcount"]
_TWO = ["math.add", "math.sub", "math.mul", "math.div", "math.mod", "math.pow",
        "math.min", "math.max", "math.hypot", "math.atan2", "math.log",
        "bit.and", "bit.or", "bit.xor", "bit.shl", "bit.shr", "bit.test", "bit.set",
        "bit.clear", "bit.toggle", "base.to10", "base.from10", "base.is_valid"]
_THREE = ["math.clamp", "math.lerp", "math.approx_eq", "base.convert"]

ERRORS = (
    [(op, [], "ARG") for op in _ONE]
    + [(op, [1, 2], "ARG") for op in _ONE if not op.startswith("bit.")]
    + [("bit.not", [1, 2], "ARG"), ("bit.popcount", [1, 2], "ARG")]
    + [(op, [1], "ARG") for op in _TWO if not op.startswith("base.")]
    + [("base.to10", ["1"], "ARG"), ("base.from10", [1], "ARG"), ("base.is_valid", ["1"], "ARG"),
       ("base.to10", ["1", 10, 2], "ARG")]
    + [(op, [1, 2], "ARG") for op in _THREE if not op.startswith("base.")]
    + [("base.convert", ["1", 10], "ARG"), ("base.convert", ["1", 10, 2, 3], "ARG")]
    + [("math.round", [], "ARG"), ("math.round", [1.5, 1, 2], "ARG")]
    + [
        # domain / division / overflow
        ("math.div", [1, 0], "DIV0"),
        ("math.div", [HUGE, TINY], "NONFINITE"),
        ("math.mod", [1, 0], "DIV0"),
        ("math.recip", [0], "DIV0"),
        ("math.recip", [1e-310], "NONFINITE"),
        ("math.sqrt", [-1], "DOMAIN"),
        ("math.sqrt", [-TINY], "DOMAIN"),
        ("math.ln", [0], "DOMAIN"),
        ("math.ln", [-1], "DOMAIN"),
        ("math.log10", [0], "DOMAIN"),
        ("math.log2", [-TINY], "DOMAIN"),
        ("math.log", [0, 10], "DOMAIN"),
        ("math.log", [10, 1], "DOMAIN"),
        ("math.log", [10, 0], "DOMAIN"),
        ("math.log", [10, -2], "DOMAIN"),
        ("math.asin", [1.0000000000000002], "DOMAIN"),
        ("math.asin", [-2], "DOMAIN"),
        ("math.acos", [-1.0000000000000002], "DOMAIN"),
        ("math.acos", [HUGE], "DOMAIN"),
        ("math.clamp", [1, 2, 1], "DOMAIN"),
        ("math.approx_eq", [1, 1, -1e-9], "DOMAIN"),
        ("math.pow", [-8, 0.5], "NONFINITE"),
        ("math.pow", [0, -1], "NONFINITE"),
        ("math.pow", [10, 400], "NONFINITE"),
        ("math.exp", [710], "NONFINITE"),
        ("math.exp2", [1024], "NONFINITE"),
        ("math.add", [1.7976931348623157e308, 1.7976931348623157e308], "NONFINITE"),
        ("math.sub", [-1.7976931348623157e308, 1.7976931348623157e308], "NONFINITE"),
        ("math.mul", [HUGE, HUGE], "NONFINITE"),
        ("math.sinh", [711], "NONFINITE"),
        ("math.cosh", [-711], "NONFINITE"),
        ("math.hypot", [1.7976931348623157e308, 1.7976931348623157e308], "NONFINITE"),
        ("math.rad2deg", [1.7976931348623157e308], "NONFINITE"),
        # types
        ("math.add", ["1", 2], "TYPE"),
        ("math.sin", [None], "TYPE"),
        ("math.round", [1.5, 1.5], "TYPE"),
        ("math.lerp", [0, 1, "t"], "TYPE"),
        ("bit.and", [-1, 0], "TYPE"),
        ("bit.or", [1.5, 0], "TYPE"),
        ("bit.not", [2**64], "TYPE"),
        ("bit.popcount", [-1], "TYPE"),
        # bit index / shift >= 64
        ("bit.shl", [1, 64], "DOMAIN"),
        ("bit.shr", [1, 64], "DOMAIN"),
        ("bit.test", [1, 64], "DOMAIN"),
        ("bit.set", [1, 64], "DOMAIN"),
        ("bit.clear", [1, 100], "DOMAIN"),
        ("bit.toggle", [1, U64], "DOMAIN"),
        # radix
        ("base.convert", ["1", 1, 10], "DOMAIN"),
        ("base.convert", ["1", 10, 37], "DOMAIN"),
        ("base.to10", ["12", 0], "DOMAIN"),
        ("base.from10", [10, 37], "DOMAIN"),
        ("base.is_valid", ["1", 1], "DOMAIN"),
        ("base.to10", ["19", 8], "TYPE"),
        ("base.to10", [123, 10], "TYPE"),
        ("base.convert", ["", 10, 2], "TYPE"),
        ("base.from10", [1.5, 2], "TYPE"),
        ("base.from10", ["12a", 16], "TYPE"),  # from10 reads its string in base 10
    ]
)

# --------------------------------------------------------------------------
# properties (fixed seed)
# --------------------------------------------------------------------------


def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else None


def _sent(run, *xs):
    """True when every float reaches the engine unchanged.

    The engine's JSON reader mis-rounds some 17-significant-digit literals
    (KNOWN_DEFECTS, first entry). Properties about an operation skip such
    inputs so a transport error is not reported as an operation error; the
    transport defect itself is pinned in KNOWN_DEFECTS and
    prop_transport_short_decimals.
    """
    return all(_ok(run, "math.abs", [x]) == abs(x) for x in xs)


def _too_many_skipped(name, skipped, total):
    return [f"{name}: {skipped}/{total} inputs did not survive transport"] if skipped * 2 > total else []


def prop_transport_short_decimals(run):
    """Decimals with <= 15 significant digits and |exponent| <= 22 must arrive exactly."""
    rng, out = random.Random(2112), []
    for _ in range(60):
        digits = rng.randrange(1, 16)
        mant = rng.randrange(10 ** (digits - 1), 10**digits)
        text = f"{'-' if rng.random() < 0.5 else ''}{mant}e{rng.randrange(-22, 23)}"
        x = float(text)
        got = _ok(run, "math.abs", [x])
        if got != abs(x):
            out.append(f"abs({text}) = {got!r}, expected {abs(x)!r}")
    return out


def prop_sin_asin_roundtrip(run):
    rng, out, skipped = random.Random(2112), [], 0
    for _ in range(40):
        x = rng.uniform(-1.4, 1.4)  # principal range, away from the steep ends
        if not _sent(run, x):
            skipped += 1
            continue
        s = _ok(run, "math.sin", [x])
        back = None if s is None else _ok(run, "math.asin", [s])
        if back is None or abs(back - x) > 1e-12:
            out.append(f"asin(sin({x!r})) = {back!r}")
        if s is not None and abs(s - math.sin(x)) > 1e-15:
            out.append(f"sin({x!r}) = {s!r}, reference {math.sin(x)!r}")
    out += _too_many_skipped("prop_sin_asin_roundtrip", skipped, 40)
    return out


def prop_exp_ln_roundtrip(run):
    rng, out, skipped = random.Random(2112), [], 0
    for _ in range(40):
        x = rng.uniform(-700.0, 700.0)
        if not _sent(run, x):
            skipped += 1
            continue
        e = _ok(run, "math.exp", [x])
        back = None if e is None else _ok(run, "math.ln", [e])
        if back is None or abs(back - x) > 1e-12 * max(1.0, abs(x)):
            out.append(f"ln(exp({x!r})) = {back!r}")
        if e is not None and abs(e - d_exp(x)) > 1e-14 * d_exp(x):
            out.append(f"exp({x!r}) = {e!r}, reference {d_exp(x)!r}")
    out += _too_many_skipped("prop_exp_ln_roundtrip", skipped, 40)
    return out


def prop_deg_rad_roundtrip(run):
    rng, out, skipped = random.Random(2112), [], 0
    for _ in range(40):
        x = rng.uniform(-1e6, 1e6)
        if not _sent(run, x):
            skipped += 1
            continue
        r = _ok(run, "math.deg2rad", [x])
        back = None if r is None else _ok(run, "math.rad2deg", [r])
        if r is None or abs(r - deg2rad(x)) > 1e-15 * max(1.0, abs(r)):
            out.append(f"deg2rad({x!r}) = {r!r}, reference {deg2rad(x)!r}")
        if back is None or abs(back - x) > 1e-14 * max(1.0, abs(x)):
            out.append(f"rad2deg(deg2rad({x!r})) = {back!r}")
    out += _too_many_skipped("prop_deg_rad_roundtrip", skipped, 40)
    return out


def prop_base_roundtrip(run):
    rng, out = random.Random(2112), []
    for _ in range(40):
        n = rng.randrange(-(2**200), 2**200)
        b, c = rng.randrange(2, 37), rng.randrange(2, 37)
        s = _ok(run, "base.from10", [str(n), b])
        if s != to_base(n, b):
            out.append(f"from10({n}, {b}) = {s!r}")
            continue
        if _ok(run, "base.to10", [s, b]) != str(n):
            out.append(f"to10({s!r}, {b}) != {n}")
        if _ok(run, "base.convert", [s.upper(), b, c]) != to_base(n, c):
            out.append(f"convert({s!r}, {b}, {c}) != {to_base(n, c)!r}")
        if _ok(run, "base.is_valid", [s, b]) is not True:
            out.append(f"is_valid({s!r}, {b}) is not true")
    return out


def prop_hypot_identity(run):
    rng, out, skipped = random.Random(2112), [], 0
    for _ in range(80):
        x = rng.uniform(-1e3, 1e3) * 10 ** rng.randrange(-100, 100)
        y = rng.uniform(-1e3, 1e3) * 10 ** rng.randrange(-100, 100)
        if not _sent(run, x, y):
            skipped += 1
            continue
        h = _ok(run, "math.hypot", [x, y])
        want = hypot_ref(x, y)  # sqrt(x^2 + y^2) exactly, then rounded
        if h is None or abs(h - want) > 1e-15 * want:
            out.append(f"hypot({x!r}, {y!r}) = {h!r}, reference {want!r}")
        # symmetry and sign independence
        if _ok(run, "math.hypot", [-y, x]) != h:
            out.append(f"hypot not symmetric at ({x!r}, {y!r})")
    out += _too_many_skipped("prop_hypot_identity", skipped, 80)
    return out


def prop_floor_ceil_trunc_fract(run):
    rng, out, skipped = random.Random(2112), [], 0
    for _ in range(40):
        x = rng.choice([rng.uniform(-1e6, 1e6), rng.uniform(-10, 10),
                        rng.uniform(-1, 1) * 2.0 ** rng.randrange(40, 70)])
        if not _sent(run, x):
            skipped += 1
            continue
        fl_ = _ok(run, "math.floor", [x])
        ce = _ok(run, "math.ceil", [x])
        tr = _ok(run, "math.trunc", [x])
        fr = _ok(run, "math.fract", [x])
        neg_floor = _ok(run, "math.floor", [-x])
        if fl_ != floor_ref(x) or ce != ceil_ref(x) or tr != trunc_ref(x) or fr != fract_ref(x):
            out.append(f"x={x!r}: floor {fl_!r} ceil {ce!r} trunc {tr!r} fract {fr!r}")
            continue
        if neg_floor is None or ce != -neg_floor:
            out.append(f"ceil({x!r}) != -floor(-x)")
        if F(tr) + F(fr) != F(x):
            out.append(f"trunc + fract != x for {x!r}")
        if tr != (fl_ if x >= 0 else ce):
            out.append(f"trunc({x!r}) is not floor/ceil by sign")
        if not (F(fl_) <= F(x) < F(fl_) + 1):
            out.append(f"floor({x!r}) bracket fails")
    out += _too_many_skipped("prop_floor_ceil_trunc_fract", skipped, 40)
    return out


def prop_bits_vs_int(run):
    rng, out = random.Random(2112), []
    for _ in range(30):
        a, b = rng.getrandbits(64), rng.getrandbits(64)
        n = rng.randrange(64)
        checks = [
            ("bit.and", [a, b], a & b), ("bit.or", [a, b], a | b), ("bit.xor", [a, b], a ^ b),
            ("bit.not", [a], ~a & U64), ("bit.shl", [a, n], (a << n) & U64),
            ("bit.shr", [a, n], a >> n), ("bit.popcount", [a], bin(a).count("1")),
            ("bit.test", [a, n], bool((a >> n) & 1)), ("bit.set", [a, n], a | (1 << n)),
            ("bit.clear", [a, n], a & ~(1 << n) & U64), ("bit.toggle", [a, n], a ^ (1 << n)),
        ]
        for op, args, want in checks:
            kind, got = run(op, args)
            if kind != "ok" or got != want or type(got) is not type(want):
                out.append(f"{op}{args} -> {kind} {got!r}, expected {want!r}")
    return out


def prop_fmod_truncated(run):
    rng, out, skipped = random.Random(2112), [], 0
    for _ in range(80):
        a = rng.uniform(-1, 1) * 10 ** rng.randrange(-5, 300)
        b = rng.uniform(-1, 1) * 10 ** rng.randrange(-5, 20)
        if b == 0:
            continue
        if not _sent(run, a, b):
            skipped += 1
            continue
        got = _ok(run, "math.mod", [a, b])
        want = fmod_ref(a, b)  # exact: a - trunc(a/b)*b
        if got is None or got != want:
            out.append(f"mod({a!r}, {b!r}) = {got!r}, reference {want!r}")
        elif got != 0 and math.copysign(1, got) != math.copysign(1, a):
            out.append(f"mod({a!r}, {b!r}) sign is not the dividend's")
    out += _too_many_skipped("prop_fmod_truncated", skipped, 80)
    return out


def prop_round_half_away(run):
    rng, out, skipped = random.Random(2112), [], 0
    for _ in range(40):
        k = rng.randrange(-(2**40), 2**40)
        x = k + 0.5  # exact tie
        got = _ok(run, "math.round", [x])
        if got != round_ref(x):
            out.append(f"round({x!r}) = {got!r}, reference {round_ref(x)!r}")
        neg = _ok(run, "math.round", [-x])
        if got is None or neg != -got:
            out.append(f"round(-{x!r}) = {neg!r} is not -round(x)")
        y = rng.uniform(-1e4, 1e4)
        d = rng.randrange(0, 5)
        if not _sent(run, y):
            skipped += 1
            continue
        g2 = _ok(run, "math.round", [y, d])
        if g2 is None or abs(g2 - round_ref(y, d)) > 1e-12 * max(1.0, abs(y)):
            out.append(f"round({y!r}, {d}) = {g2!r}, reference {round_ref(y, d)!r}")
    out += _too_many_skipped("prop_round_half_away", skipped, 40)
    return out


def prop_arith_correctly_rounded(run):
    rng, out, skipped = random.Random(2112), [], 0
    for _ in range(80):
        a = rng.uniform(-1, 1) * 10 ** rng.randrange(-300, 300)
        b = rng.uniform(-1, 1) * 10 ** rng.randrange(-300, 300)
        if not _sent(run, a, b):
            skipped += 1
            continue
        refs = {"math.add": F(a) + F(b), "math.sub": F(a) - F(b), "math.mul": F(a) * F(b)}
        if b != 0:
            refs["math.div"] = F(a) / F(b)
        for op, q in refs.items():
            try:
                want = fl(q)
            except OverflowError:
                continue
            if math.isinf(want):
                continue
            got = _ok(run, op, [a, b])
            if got != want:
                out.append(f"{op}({a!r}, {b!r}) = {got!r}, reference {want!r}")
        if _ok(run, "math.add", [a, b]) != _ok(run, "math.add", [b, a]):
            out.append(f"add not commutative at ({a!r}, {b!r})")
        lo, hi = sorted([a, b])
        if _ok(run, "math.min", [a, b]) != lo or _ok(run, "math.max", [a, b]) != hi:
            out.append(f"min/max wrong at ({a!r}, {b!r})")
    out += _too_many_skipped("prop_arith_correctly_rounded", skipped, 80)
    return out


PROPERTIES = [
    prop_transport_short_decimals,
    prop_sin_asin_roundtrip,
    prop_exp_ln_roundtrip,
    prop_deg_rad_roundtrip,
    prop_base_roundtrip,
    prop_hypot_identity,
    prop_floor_ceil_trunc_fract,
    prop_bits_vs_int,
    prop_fmod_truncated,
    prop_round_half_away,
    prop_arith_correctly_rounded,
]

# Cases where the engine disagrees with the definition. Kept out of CASES so
# the file passes; each entry: (op, args, engine value, correct value, why).
# Found by this file, fixed in v2.1 (src/fixes_v2.rs) and now checked by
# verify/themes/math_fixes.py. Kept as the record of what was wrong.
FIXED_IN_V2_1 = [
    ("math.abs", [32630.994484940078], 32630.99448494008, 32630.994484940078,
     "JSON float arguments are parsed up to 1 ulp off: serde_json is built without "
     "float_roundtrip, so a 17-significant-digit literal (what repr/ryu emit for an "
     "arbitrary double) is rounded twice. Affects every float argument of every op."),
    ("math.max", [1.8309522626052278e+169, 4.28865193875342e+162], 1.830952262605228e+169,
     1.8309522626052278e+169,
     "same transport defect: max returns a value equal to neither argument"),
    ("math.round", [2.675, 2], 2.68, round_ref(2.675, 2),
     "x * 10^digits is rounded before the tie test: in f64 2.675 * 100 == 267.5, but "
     "the exact value of 2.675 is 2.67499999999999982236..., so half away from zero "
     "gives 2.67 (Python round and Decimal.quantize agree)"),
    ("math.round", [1e307, 12], "error NONFINITE", 1e307,
     "x * 10^digits overflows to inf; x is already an integer, the result is x"),
    ("math.lerp", [-1e308, 1e308, 0.5], "error NONFINITE",
     fl(F(-1e308) + (F(1e308) - F(-1e308)) * F(0.5)),
     "b - a overflows although the interpolated value is finite"),
    ("base.to10", ["--5", 10], "5", "error TYPE",
     "parse_big strips one '-' and BigInt::parse_bytes accepts a second sign: '--5' -> 5, "
     "'-+5' -> -5, base.is_valid('--5', 10) -> true"),
    ("base.to10", ["1__0", 10], "10", "error TYPE",
     "num-bigint skips '_' (doubled or trailing, '1_' -> 1); '_' is not a digit of any "
     "radix and even Python int rejects '1__0' and '1_'"),
    ("base.to10", ["10", 2**32 + 10], "10", "error DOMAIN",
     "radix is read as u64 then cast 'as u32' before the 2..36 check: 2**32+10 becomes 10"),
]
