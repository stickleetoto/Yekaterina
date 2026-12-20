"""Theme v2.10 Colour and time - color.* (27 visible ops) and time.* (22 visible ops).

Declared in src/registry.rs (color.alpha_over .. color.yiq_to_rgb,
time.seconds_to_minutes .. time.seconds_in_year; argument names there, no
V15_SIGNATURES overlay for either family), summaries in V15_SUMMARIES of
src/registry_v15.rs. Eighteen time ops are V15_HIDDEN and are NOT covered:
the sixteen unit conversions seconds/minutes/hours/days/weeks/ms/us
(-> unit.time) and time.hz_to_period / time.period_to_hz (-> wave.period /
wave.frequency_from_period). The 22 visible time ops are rpm_to_hz, hz_to_rpm,
the six per_second/minute/hour/day rate conversions, elapsed, midpoint,
duration_percent, remaining, pace, eta, cycles, duty_time, duty_percent,
is_leap_year, days_in_year, days_in_month, hours_in_year, seconds_in_year.
Implemented in src/color.rs and src/time_ops.rs; no v1.5 guard
(src/guards_v15.rs V15_NONNEGATIVE) and no fixes_* layer touches either family.

What does NOT exist (so it is not checked here): no CIE XYZ, Lab, LCh or
delta-E (76/94/2000) op, no sRGB<->XYZ matrix anywhere in color.rs, no
3-digit / 8-digit hex, no alpha in hex. No calendar date op: no day-of-year,
ISO week, Julian day number, Unix time, date difference or time-zone op; the
calendar part of time.* is only leap years and month / year lengths.

References, never copied from the engine: exact rational arithmetic (Fraction)
on the exact binary value of every input for everything that is a rational
function (HSV, HSL, CMYK, YIQ, YCbCr, luma, sepia, filters, compositing, all
time ops, the WCAG weights), and mpmath at 50 digits for the sRGB transfer
function (power 2.4 and 1/2.4). Each expected double is the correctly rounded
true value. Standards: IEC 61966-2-1:1999 (sRGB: 0.04045 / 12.92 / 0.055 /
1.055 / 2.4, inverse threshold 0.0031308); WCAG 2.2 relative luminance
(0.2126 / 0.7152 / 0.0722 weights on linearised sRGB, 0.04045 threshold: the
pre-2021 WCAG text's 0.03928 differs only for 8-bit codes strictly between
10.02 and 10.31, i.e. for no integer input) and contrast ratio
(L1 + 0.05) / (L2 + 0.05); ITU-R BT.709 luma weights; ITU-T T.871 (JFIF)
full-range YCbCr (0.299 / 0.587 / 0.114, 0.168736 / 0.331264 / 0.5,
0.5 / 0.418688 / 0.081312; inverse 1.402 / 0.344136 / 0.714136 / 1.772);
proleptic Gregorian leap-year rule (checked against Python calendar.isleap /
calendar.monthrange).

Colour conventions found in the code:
- RGB channels are 0-255 FLOATS (not integers, not 0-1); a channel < 0, > 255
  (or non-finite) is DOMAIN for every op that takes an "rgb" argument. Triples
  of the wrong length are SHAPE, a non-array or a non-number element TYPE.
- rgb_to_hex rounds half AWAY from zero (Rust f64::round: 127.5 -> 0x80,
  0.5 -> 0x01, 0.49999999999999994 -> 0x00) and prints uppercase "#RRGGBB".
- hex_to_rgb: exactly 6 hex digits, case-insensitive, optional leading '#',
  surrounding whitespace trimmed (str::trim); anything else is COLOR (3- and
  8-digit forms, "0x" prefix, signs). Returns INTEGERS.
- HSV / HSL: hue in DEGREES, output in [0, 360] (360.0 appears only as the
  correctly rounded value of a hue just below 360, e.g. [255, 0, 1e-13]);
  saturation / value / lightness 0-1. Achromatic colours get hue 0 and
  saturation 0. Inputs to hsv_to_rgb / hsl_to_rgb: any finite hue (wrapped with
  rem_euclid 360, so -60 is 300), s, v, l in [0, 1] else DOMAIN.
- CMYK: naive device-independent formula k = 1 - max, c = (1 - r - k)/(1 - k);
  black gives [0, 0, 0, 1]; components 0-1; cmyk_to_rgb requires all four in
  [0, 1].
- sRGB transfer: srgb_to_linear takes 0-255 and returns 0-1; linear_to_srgb
  takes linear 0-1 and returns 0-255, refuses negatives (DOMAIN) but NOT values
  above 1 (KNOWN_DEFECT).
- relative_luminance / contrast_ratio: WCAG 2.2 definition (see above), no
  rounding of the ratio. grayscale_luma and saturate use the Rec. 709 weights
  on the GAMMA-ENCODED values (luma, not luminance) and return/act in 0-255.
- No colour-space matrix: there is no sRGB <-> XYZ conversion, so the IEC
  rounded matrix vs primaries-derived matrix question does not arise.
- YIQ: inputs scaled to 0-1 (Y in 0-1), the common 3-decimal NTSC textbook
  coefficients (forward 0.596/-0.274/-0.322, 0.211/-0.523/0.312; inverse
  0.956/0.621, -0.272/-0.647, -1.106/1.703); yiq_to_rgb clamps to 0-255 and
  does not validate its input. The two published matrices are not inverses of
  each other to their own precision (KNOWN_DEFECT).
- YCbCr: full-range JFIF (T.871), 0-255 with 128 chroma offset, NOT clamped
  on the way out (pure red has Cr = 255.5); ycbcr_to_rgb clamps, does not
  validate. The T.871 6-decimal constants make the round trip exact only to
  ~2e-4 levels (standard, not a defect).
- Filters: brightness adds a delta (any sign/size) and clamps; contrast_adjust
  pivots at 128 (not 127.5), factor >= 0; saturate pivots at the Rec. 709 luma,
  factor >= 0; sepia is the classic 0.393/0.769/0.189, 0.349/0.686/0.168,
  0.272/0.534/0.131 matrix, clamped; clamp_rgb accepts any finite numbers.
  mix: a + (b - a) t with t in [0, 1]. premultiply returns [r a, g a, b a, a]
  with alpha in [0, 1]; unpremultiply divides by alpha in (0, 1] and clamps;
  alpha_over is Porter-Duff source-over on straight alpha, alpha in [0, 1],
  both alphas 0 give [0, 0, 0, 0].
- rgb_to_hex validates its colour BEFORE the arity check (["x", 1] is TYPE,
  [[300, 0, 0], 1] DOMAIN); every other op checks arity first.

Time conventions found in the code:
- Durations / rates are plain floats in whatever unit the caller uses; no sign
  checks except where listed: pace (distance > 0), eta (speed > 0),
  duty_percent (period > 0) are DOMAIN, duration_percent with total == 0 is
  DIV0 (a negative total is accepted). elapsed(start, end) = end - start and
  remaining(elapsed, total) = total - elapsed may be negative; duty_time,
  cycles, eta, pace accept negative values in the other argument; percentages
  above 100 are accepted.
- Calendar: PROLEPTIC Gregorian on astronomical year numbering (year 0 is a
  leap year, -4 too, -100 is not), any JSON integer that fits i64; a float year
  (2024.0) is TYPE, a year beyond i64 (2^64 - 1) is TYPE. Months are integers
  1-12: 0 and 13 are DOMAIN, 2.0 is TYPE (a negative month is TYPE too:
  KNOWN_DEFECT). days_in_year / hours_in_year / seconds_in_year are exact
  integers (365/366, 8760/8784, 31536000/31622400).

Tolerances (judgement): ABSOLUTE, a few ulps (U = 2^-52) of the component's
full scale - 255 for 0-255 outputs, 1 for 0-1 outputs, 360 for hues - because
the engine works on x/255 and the natural accuracy of a 0-255 or 0-1 quantity
is a few ulps of its range (as bearings are compared to ulps of 360 in
astro_geodesy). Where a case returns a mixed list the largest scale is used,
and PROPERTIES re-check every component at its own scale on random inputs.
The sRGB transfer and WCAG ops are compared RELATIVELY (8 ulps of the
largest element), since tiny linear values are meaningful. Single IEEE
operations (invert, clamp, the time conversions, elapsed, remaining, pace,
eta) must be correctly rounded (tolerance 0). Avoidable cancellation that
pushes an error past these is a KNOWN_DEFECT, not a reason to widen.

Error contract: wrong arity ARG; string, bool, null or array where a number /
year / month is expected TYPE; a non-array or wrong-type element where a colour
is expected TYPE, wrong length SHAPE; then DOMAIN in argument order; a bad hex
string COLOR; overflow of the result NONFINITE; duration_percent total 0 DIV0.

KNOWN_DEFECTS at the end (not run): rgb_to_cmyk cancellation for dark colours
and the 1e-15 black threshold; rgb_to_hsv / rgb_to_hsl hue (and HSL
saturation) precision near gray, and HSL saturation near white (also for
8-bit inputs), from dividing by 255 before differencing;
linear_to_srgb accepting linear > 1 (output > 255); unpremultiply and
alpha_over not validating channels; hex_to_rgb accepting "##..."; YIQ
forward / inverse mismatch; days_in_month negative month TYPE; midpoint and
duty_time intermediate overflow; duty_time accepting period <= 0.
"""
from __future__ import annotations

import calendar
import random
from fractions import Fraction as Fr

import mpmath

mpmath.mp.dps = 50
mp = mpmath

U = 2.0 ** -52
S255, S1, S360 = 4 * U * 255, 4 * U, 4 * U * 360


def M(x):
    """Exact value of a double / rational as an mpmath number."""
    q = Fr(x)
    return mp.mpf(q.numerator) / q.denominator


def D(s):
    """Exact decimal constant."""
    return Fr(s)


def fl(xs):
    return [float(x) for x in xs]


def clamp(x, lo=0, hi=255):
    return min(max(x, lo), hi)


# ==========================================================================
# references (exact)
# ==========================================================================
def ref_hsv(c):
    r, g, b = [Fr(x) / 255 for x in c]
    mx, mn = max(r, g, b), min(r, g, b)
    d = mx - mn
    if d == 0:
        h = Fr(0)
    elif mx == r:
        h = (60 * (g - b) / d) % 360
    elif mx == g:
        h = 60 * ((b - r) / d + 2)
    else:
        h = 60 * ((r - g) / d + 4)
    return [h, Fr(0) if mx == 0 else d / mx, mx]


def ref_hsl(c):
    r, g, b = [Fr(x) / 255 for x in c]
    mx, mn = max(r, g, b), min(r, g, b)
    d, l = mx - mn, (mx + mn) / 2
    return [ref_hsv(c)[0], Fr(0) if d == 0 else d / (1 - abs(2 * l - 1)), l]


def _sector(h, c, x):
    if h < 60:
        return (c, x, 0)
    if h < 120:
        return (x, c, 0)
    if h < 180:
        return (0, c, x)
    if h < 240:
        return (0, x, c)
    if h < 300:
        return (x, 0, c)
    return (c, 0, x)


def ref_hsv_rgb(t):
    h, s, v = [Fr(x) for x in t]
    h %= 360
    c = v * s
    x = c * (1 - abs((h / 60) % 2 - 1))
    return [255 * (q + v - c) for q in _sector(h, c, x)]


def ref_hsl_rgb(t):
    h, s, l = [Fr(x) for x in t]
    h %= 360
    c = (1 - abs(2 * l - 1)) * s
    x = c * (1 - abs((h / 60) % 2 - 1))
    return [255 * (q + l - c / 2) for q in _sector(h, c, x)]


def ref_cmyk(c):
    r, g, b = [Fr(x) / 255 for x in c]
    mx = max(r, g, b)
    if mx == 0:
        return [Fr(0), Fr(0), Fr(0), Fr(1)]
    return [(mx - r) / mx, (mx - g) / mx, (mx - b) / mx, 1 - mx]


def ref_cmyk_rgb(q):
    c, m, y, k = [Fr(x) for x in q]
    return [255 * (1 - c) * (1 - k), 255 * (1 - m) * (1 - k), 255 * (1 - y) * (1 - k)]


def ref_lin(x):
    """IEC 61966-2-1 decoding of the 0-255 value x (exact x/255)."""
    v = Fr(x) / 255
    if v <= D("0.04045"):
        return M(v / D("12.92"))
    return ((M(v) + mp.mpf("0.055")) / mp.mpf("1.055")) ** mp.mpf("2.4")


def ref_enc(x):
    """IEC 61966-2-1 encoding of linear x, scaled to 0-255."""
    v = M(x)
    if v <= mp.mpf("0.0031308"):
        return 255 * mp.mpf("12.92") * v
    return 255 * (mp.mpf("1.055") * v ** (1 / mp.mpf("2.4")) - mp.mpf("0.055"))


WR, WG, WB = D("0.2126"), D("0.7152"), D("0.0722")


def ref_lum(c):
    return M(WR) * ref_lin(c[0]) + M(WG) * ref_lin(c[1]) + M(WB) * ref_lin(c[2])


def ref_contrast(a, b):
    la, lb = ref_lum(a), ref_lum(b)
    return (max(la, lb) + mp.mpf("0.05")) / (min(la, lb) + mp.mpf("0.05"))


def ref_luma(c):
    y = WR * Fr(c[0]) + WG * Fr(c[1]) + WB * Fr(c[2])
    return [y, y, y]


YIQ_F = [[D("0.299"), D("0.587"), D("0.114")], [D("0.596"), D("-0.274"), D("-0.322")],
         [D("0.211"), D("-0.523"), D("0.312")]]
YIQ_I = [[1, D("0.956"), D("0.621")], [1, D("-0.272"), D("-0.647")], [1, D("-1.106"), D("1.703")]]


def ref_yiq(c):
    v = [Fr(x) / 255 for x in c]
    return [sum(k * x for k, x in zip(row, v)) for row in YIQ_F]


def ref_yiq_rgb(t):
    v = [Fr(x) for x in t]
    return [clamp(255 * sum(k * x for k, x in zip(row, v))) for row in YIQ_I]


def ref_ycc(c):
    r, g, b = [Fr(x) for x in c]
    return [D("0.299") * r + D("0.587") * g + D("0.114") * b,
            128 - D("0.168736") * r - D("0.331264") * g + b / 2,
            128 + r / 2 - D("0.418688") * g - D("0.081312") * b]


def ref_ycc_rgb(t):
    y, cb, cr = [Fr(x) for x in t]
    cb, cr = cb - 128, cr - 128
    return [clamp(y + D("1.402") * cr), clamp(y - D("0.344136") * cb - D("0.714136") * cr),
            clamp(y + D("1.772") * cb)]


SEPIA = [[D("0.393"), D("0.769"), D("0.189")], [D("0.349"), D("0.686"), D("0.168")],
         [D("0.272"), D("0.534"), D("0.131")]]


def ref_sepia(c):
    v = [Fr(x) for x in c]
    return [clamp(sum(k * x for k, x in zip(row, v))) for row in SEPIA]


def ref_saturate(c, f):
    y = ref_luma(c)[0]
    return [clamp(y + (Fr(x) - y) * Fr(f)) for x in c]


def ref_contrast_adj(c, f):
    return [clamp((Fr(x) - 128) * Fr(f) + 128) for x in c]


def ref_bright(c, d):
    return [clamp(Fr(x) + Fr(d)) for x in c]


def ref_mix(a, b, t):
    return [Fr(x) + (Fr(y) - Fr(x)) * Fr(t) for x, y in zip(a, b)]


def ref_premul(c, a):
    return [Fr(x) * Fr(a) for x in c] + [Fr(a)]


def ref_unpremul(q):
    a = Fr(q[3])
    return [clamp(Fr(x) / a) for x in q[:3]] + [a]


def ref_over(f, b):
    af, ab = Fr(f[3]), Fr(b[3])
    ao = af + ab * (1 - af)
    if ao == 0:
        return [Fr(0)] * 4
    return [(Fr(f[i]) * af + Fr(b[i]) * ab * (1 - af)) / ao for i in range(3)] + [ao]


def ref_hex(c):
    """Round half away from zero (inputs are >= 0, so floor(x + 1/2)), uppercase."""
    return "#" + "".join("%02X" % int((Fr(x) + Fr(1, 2)).__floor__()) for x in c)


def ref_parse_hex(s):
    """At most one leading '#', surrounding whitespace ignored, exactly 6 hex digits (CASES use valid strings)."""
    t = s.strip()
    t = t[1:] if t.startswith("#") else t
    assert len(t) == 6 and all(ch in "0123456789abcdefABCDEF" for ch in t)
    return [int(t[i:i + 2], 16) for i in (0, 2, 4)]


def leap(y):
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


# ==========================================================================
# CASES
# ==========================================================================
CASES = []
ERRORS = []


def add(op, args, want, tol):
    CASES.append((op, args, want, tol))


def addl(op, args, ref, tol):
    add(op, args, fl(ref), tol)


def addrel(op, args, ref, ulps=8):
    w = fl(ref)
    add(op, args, w, ulps * U * max(abs(x) for x in w))


BLACK, WHITE, RED, GREEN, BLUE = [0, 0, 0], [255, 255, 255], [255, 0, 0], [0, 255, 0], [0, 0, 255]
YELLOW, CYAN, MAGENTA, GRAY = [255, 255, 0], [0, 255, 255], [255, 0, 255], [128, 128, 128]
ORANGE = [255, 136, 0]
PRIMARIES = [BLACK, WHITE, RED, GREEN, BLUE, YELLOW, CYAN, MAGENTA, GRAY, ORANGE]
ODD = [[12.5, 200.25, 99], [0.1, 0.2, 0.3], [254.9, 3.75, 128.5], [201, 37, 222], [66, 66, 255]]

# --- hex -------------------------------------------------------------------
for c in PRIMARIES + [[127.5, 0.5, 254.5], [0.49999999999999994, 254.49999999999997, 18.5], [1, 2, 3],
                      [15.5, 16.4, 9.5]]:
    add("color.rgb_to_hex", [c], ref_hex(c), 0)
for s in ["#FF8800", "#ff8800", "000000", "#FFFFFF", " #1a2B3c ", "\t#0f0F0f\n", "#7f8081"]:
    add("color.hex_to_rgb", [s], ref_parse_hex(s), 0)

# --- HSV / HSL ---------------------------------------------------------------
for c in PRIMARIES + ODD + [[255, 0, 1e-13]]:
    addl("color.rgb_to_hsv", [c], ref_hsv(c), S360)
    addl("color.rgb_to_hsl", [c], ref_hsl(c), S360)
for t in ([0, 1, 1], [120, 1, 1], [240, 1, 0.5], [360, 1, 1], [-60, 1, 1], [30, 0.5, 0.25], [0, 0, 0.5],
          [720.5, 0.3, 0.9], [59.999, 0.8, 0.7], [300, 0, 0], [180, 1, 1]):
    addl("color.hsv_to_rgb", [t], ref_hsv_rgb(t), S255)
for t in ([0, 1, 0.5], [0, 0, 1], [0, 0, 0], [210, 0.6, 0.4], [-30, 1, 0.75], [359.9, 1, 0.5], [120, 1, 0.5],
          [90, 0.25, 0.1], [1000, 0.5, 0.5]):
    addl("color.hsl_to_rgb", [t], ref_hsl_rgb(t), S255)

# --- CMYK (moderate colours: dark ones are KNOWN_DEFECTS) ---------------------
for c in PRIMARIES + [[128, 64, 0], [12, 34, 56], [200.5, 100.25, 50.125], [2, 1, 0]]:
    addl("color.rgb_to_cmyk", [c], ref_cmyk(c), S1)
for q in ([0, 0, 0, 0], [0, 0, 0, 1], [0, 1, 1, 0], [0.2, 0.4, 0.6, 0.1], [1, 1, 1, 0], [0.5, 0, 0.25, 0.5],
          [0, 0.4667, 1, 0]):
    addl("color.cmyk_to_rgb", [q], ref_cmyk_rgb(q), S255)

# --- sRGB transfer, luminance, contrast ---------------------------------------
for c in [BLACK, WHITE, [10, 11, 128], [1, 2, 3], [188, 64.25, 254.9], [0.001, 0.5, 10.3]]:
    addrel("color.srgb_to_linear", [c], [ref_lin(x) for x in c])
for t in ([0, 0, 0], [1, 1, 1], [0.001, 0.5, 0.214], [1e-10, 0.003, 0.0032], [0.18, 0.5, 0.9],
          [0.0031, 0.0032, 0.04]):
    addrel("color.linear_to_srgb", [t], [ref_enc(x) for x in t])
for c in PRIMARIES + [[119, 119, 119], [0.5, 1, 2]]:
    w = float(ref_lum(c))
    add("color.relative_luminance", [c], w, 8 * U * w)
for a, b in ([BLACK, WHITE], [WHITE, BLACK], [GRAY, GRAY], [RED, WHITE], [[119, 119, 119], WHITE],
             [BLUE, YELLOW], [[0, 0, 0], [1, 1, 1]], [ORANGE, [10, 20, 30]]):
    w = float(ref_contrast(a, b))
    add("color.contrast_ratio", [a, b], w, 8 * U * w)

# --- luma, invert, filters ---------------------------------------------------
for c in [BLACK, WHITE, RED, GREEN, BLUE, [10.5, 20.25, 30.125], ORANGE]:
    addl("color.grayscale_luma", [c], ref_luma(c), S255)
for c in [BLACK, WHITE, [12.5, 100, 254.75], ORANGE, [0.1, 254.9, 1e-300]]:
    addl("color.invert", [c], [255 - Fr(x) for x in c], 0)
for a, b, t in ([RED, BLUE, 0], [RED, BLUE, 1], [RED, BLUE, 0.5], [BLACK, WHITE, 0.25],
                [[10.1, 200.2, 30.3], [250, 0, 128], 0.3], [GRAY, GRAY, 0.7]):
    addl("color.mix", [a, b, t], ref_mix(a, b, t), S255)
for c, a in ([ORANGE, 0.5], [ORANGE, 0], [ORANGE, 1], [[10.1, 20.2, 30.3], 0.3], [WHITE, 0.75]):
    addl("color.premultiply", [c, a], ref_premul(c, a), S255)
for q in ([127.5, 68, 0, 0.5], [0, 0, 0, 1], [30, 60, 60, 0.25], [0.1, 0.2, 0.25, 0.001], [3.03, 6.06, 9.09, 0.3],
          [255, 255, 255, 1]):
    addl("color.unpremultiply", [q], ref_unpremul(q), S255)
for f, b in ([[255, 0, 0, 1], [0, 0, 255, 1]], [[255, 0, 0, 0], [0, 0, 255, 1]], [[255, 0, 0, 0], [0, 0, 255, 0]],
             [[255, 0, 0, 0.5], [0, 0, 255, 1]], [[255, 0, 0, 0.5], [0, 0, 255, 0.5]],
             [[10, 20, 30, 0.3], [200, 100, 50, 0.6]], [[255, 255, 255, 0.2], [0, 0, 0, 0]]):
    addl("color.alpha_over", [f, b], ref_over(f, b), S255)
for c, d in ([[100, 150, 200], 10], [[100, 150, 200], -50], [[100, 150, 200], 300], [[0.5, 1, 2], -1],
             [ORANGE, 0], [[100, 150, 200], -1e308]):
    addl("color.brightness", [c, d], ref_bright(c, d), S255)
for c, f in ([[100, 150, 200], 1], [[100, 150, 200], 0], [[100, 150, 200], 2], [[100, 150, 200], 0.5],
             [[255, 0, 128], 1.5], [[0.1, 127.9, 254.9], 1]):
    addl("color.contrast_adjust", [c, f], ref_contrast_adj(c, f), S255)
for c, f in ([[100, 150, 200], 0], [[100, 150, 200], 1], [[100, 150, 200], 2], [[100, 150, 200], 0.5],
             [RED, 2], [GRAY, 5]):
    addl("color.saturate", [c, f], ref_saturate(c, f), S255)
for c in [BLACK, WHITE, [100, 100, 100], RED, [50, 60, 70], ORANGE]:
    addl("color.sepia", [c], ref_sepia(c), S255)
for c in ([-5, 300, 128.5], [0, 255, 0], [-1e300, 1e300, 254.99], [1e-300, -0.0, 255.0000000000001]):
    addl("color.clamp_rgb", [c], [clamp(Fr(x)) for x in c], 0)

# --- YIQ / YCbCr --------------------------------------------------------------
for c in PRIMARIES + [[100, 150, 200], [12.5, 200.25, 99]]:
    addl("color.rgb_to_yiq", [c], ref_yiq(c), S1)
    addl("color.rgb_to_ycbcr", [c], ref_ycc(c), S255)
for t in ([0, 0, 0], [1, 0, 0], [0.5, 0.1, -0.05], [0.3, -0.2, 0.1], [1, 0.5, 0.5], [0.299, 0.596, 0.211]):
    addl("color.yiq_to_rgb", [t], ref_yiq_rgb(t), S255)
for t in ([0, 128, 128], [255, 128, 128], [76.245, 84.97232, 255.5], [128, 100, 150], [16, 240, 16],
          [235, 16, 240]):
    addl("color.ycbcr_to_rgb", [t], ref_ycc_rgb(t), S255)

# --- time: single IEEE operation -> correctly rounded (tol 0) ---------------
SINGLE = {
    "time.rpm_to_hz": lambda x: x / 60, "time.hz_to_rpm": lambda x: x * 60,
    "time.per_second_to_per_minute": lambda x: x * 60, "time.per_minute_to_per_second": lambda x: x / 60,
    "time.per_hour_to_per_second": lambda x: x / 3600, "time.per_second_to_per_hour": lambda x: x * 3600,
    "time.per_day_to_per_second": lambda x: x / 86400, "time.per_second_to_per_day": lambda x: x * 86400,
}
for op, fn in SINGLE.items():
    for x in (0, 1, 60, 3000, -120, 0.1, 1e-300, 2.5e300, 86400, 7.3):
        add(op, [x], float(fn(Fr(x))), 0)
for a, b in ([10, 25], [25, 10], [0, 0], [-1.5, 2.25], [0.1, 0.3], [1e16, 1e16 + 2], [-1e308, 1e308 / 2]):
    add("time.elapsed", [a, b], float(Fr(b) - Fr(a)), 0)
    add("time.remaining", [a, b], float(Fr(b) - Fr(a)), 0)
for a, b in ([0, 10], [-4, 4], [1, 2], [3, 3], [0.1, 0.2], [1e308, -1e308], [-7.5, -2.5]):
    w = float((Fr(a) + Fr(b)) / 2)
    add("time.midpoint", [a, b], w, U * abs(w))
for d, s in ([5, 1500], [42.195, 3 * 3600 + 120], [1, 0], [0.5, 100], [10, -5], [3, 1]):
    add("time.pace", [d, s], float(Fr(s) / Fr(d)), 0)
for d, v in ([100, 50], [0, 5], [1e3, 3], [-10, 5], [1, 1e-300]):
    add("time.eta", [d, v], float(Fr(d) / Fr(v)), 0)
for f_, s in ([50, 2], [0.5, 3], [1e3, 1e-3], [-5, 2], [60, 0.1], [0, 5]):
    add("time.cycles", [f_, s], float(Fr(f_) * Fr(s)), 0)
for p, dp in ([10, 50], [0.02, 25], [1, 100], [1, 0], [3, 33.3], [1e-3, 12.5]):
    w = float(Fr(p) * Fr(dp) / 100)
    add("time.duty_time", [p, dp], w, 2 * U * abs(w))
for a, p in ([5, 10], [1, 3], [0, 1], [15, 10], [2.5, 0.01], [-1, 4]):
    w = float(Fr(a) / Fr(p) * 100)
    add("time.duty_percent", [a, p], w, 2 * U * abs(w))
for e, t in ([30, 120], [1, 3], [0, 5], [150, 100], [5, -10], [0.7, 0.9]):
    w = float(Fr(e) / Fr(t) * 100)
    add("time.duration_percent", [e, t], w, 2 * U * abs(w))

# --- time: calendar (exact integers / booleans) ----------------------------------
I64_MIN, I64_MAX = -2 ** 63, 2 ** 63 - 1
YEARS = [2000, 1900, 2024, 2023, 1, 9999, 0, -4, -100, -400, 1600, 2100, 1582, 10000, I64_MIN, I64_MAX]
for y in YEARS:
    add("time.is_leap_year", [y], leap(y), 0)
    n = 366 if leap(y) else 365
    add("time.days_in_year", [y], n, 0)
    add("time.hours_in_year", [y], 24 * n, 0)
    add("time.seconds_in_year", [y], 86400 * n, 0)
for y, m in ([2024, 2], [2023, 2], [1900, 2], [2000, 2], [2024, 1], [2024, 4], [2024, 12], [9999, 2], [1, 2],
             [-4, 2], [0, 2], [-100, 2], [2023, 9], [2023, 11], [2023, 7]):
    want = calendar.monthrange(y, m)[1] if 1 <= y <= 9999 else ([31, 29 if leap(y) else 28] + [31, 30, 31, 30,
                                                                    31, 31, 30, 31, 30, 31])[m - 1]
    add("time.days_in_month", [y, m], want, 0)

# ==========================================================================
# ERRORS
# ==========================================================================
# argument kinds: rgb (validated 0-255 triple), tri (unvalidated triple), quad, num, hex, year, month
SIG = {
    "color.alpha_over": [("quad", [255, 0, 0, 0.5]), ("quad", [0, 0, 255, 1])],
    "color.brightness": [("rgb", [1, 2, 3]), ("num", 10)],
    "color.clamp_rgb": [("tri", [1, 2, 3])],
    "color.cmyk_to_rgb": [("quad", [0.1, 0.2, 0.3, 0.4])],
    "color.contrast_adjust": [("rgb", [1, 2, 3]), ("num", 1.5)],
    "color.contrast_ratio": [("rgb", [1, 2, 3]), ("rgb", [4, 5, 6])],
    "color.grayscale_luma": [("rgb", [1, 2, 3])],
    "color.hex_to_rgb": [("hex", "#FF8800")],
    "color.hsl_to_rgb": [("tri", [10, 0.5, 0.5])],
    "color.hsv_to_rgb": [("tri", [10, 0.5, 0.5])],
    "color.invert": [("rgb", [1, 2, 3])],
    "color.linear_to_srgb": [("tri", [0.1, 0.2, 0.3])],
    "color.mix": [("rgb", [1, 2, 3]), ("rgb", [4, 5, 6]), ("num", 0.5)],
    "color.premultiply": [("rgb", [1, 2, 3]), ("num", 0.5)],
    "color.relative_luminance": [("rgb", [1, 2, 3])],
    "color.rgb_to_cmyk": [("rgb", [1, 2, 3])],
    "color.rgb_to_hex": [("rgb", [1, 2, 3])],
    "color.rgb_to_hsl": [("rgb", [1, 2, 3])],
    "color.rgb_to_hsv": [("rgb", [1, 2, 3])],
    "color.rgb_to_ycbcr": [("rgb", [1, 2, 3])],
    "color.rgb_to_yiq": [("rgb", [1, 2, 3])],
    "color.saturate": [("rgb", [1, 2, 3]), ("num", 1.5)],
    "color.sepia": [("rgb", [1, 2, 3])],
    "color.srgb_to_linear": [("rgb", [1, 2, 3])],
    "color.unpremultiply": [("quad", [10, 20, 30, 0.5])],
    "color.ycbcr_to_rgb": [("tri", [100, 128, 128])],
    "color.yiq_to_rgb": [("tri", [0.5, 0.1, 0.1])],
}
for op in SINGLE:
    SIG[op] = [("num", 5)]
for op in ("time.elapsed", "time.midpoint", "time.duration_percent", "time.remaining", "time.pace", "time.eta",
           "time.cycles", "time.duty_time", "time.duty_percent"):
    SIG[op] = [("num", 2), ("num", 8)]
for op in ("time.is_leap_year", "time.days_in_year", "time.hours_in_year", "time.seconds_in_year"):
    SIG[op] = [("year", 2024)]
SIG["time.days_in_month"] = [("year", 2024), ("month", 2)]

BAD = {
    "num": [("1", "TYPE"), (True, "TYPE"), (None, "TYPE"), ([1], "TYPE"), ({"x": 1}, "TYPE")],
    "year": [("2024", "TYPE"), (True, "TYPE"), (None, "TYPE"), (2024.5, "TYPE"), (2024.0, "TYPE"), ([2024], "TYPE"),
             (2 ** 64 - 1, "TYPE")],
    "month": [("2", "TYPE"), (True, "TYPE"), (None, "TYPE"), (2.0, "TYPE"), ([2], "TYPE")],
    "hex": [(255, "TYPE"), (True, "TYPE"), (None, "TYPE"), (["#FF8800"], "TYPE")],
}
for k, n in (("rgb", 3), ("tri", 3), ("quad", 4)):
    BAD[k] = [("1", "TYPE"), (True, "TYPE"), (None, "TYPE"), (5, "TYPE"), ([1] * (n - 1), "SHAPE"),
              ([1] * (n + 1), "SHAPE"), ([], "SHAPE"), (["1"] + [0] * (n - 1), "TYPE"),
              ([0] * (n - 1) + [True], "TYPE"), ([0, None] + [0] * (n - 2), "TYPE"), ([[1]] + [0] * (n - 1), "TYPE")]
for op, sig in SIG.items():
    a = [v for _, v in sig]
    ERRORS += [(op, [], "ARG"), (op, a + [1], "ARG"), (op, a + [a[-1]], "ARG")]
    if len(a) > 1:
        ERRORS.append((op, a[:-1], "ARG"))
    for i, (kind, _) in enumerate(sig):
        for bad, code in BAD[kind]:
            ERRORS.append((op, a[:i] + [bad] + a[i + 1:], code))

# DOMAIN: every "rgb" argument, each channel out of range
for op, sig in SIG.items():
    a = [v for _, v in sig]
    for i, (kind, _) in enumerate(sig):
        if kind == "rgb":
            for bad in ([-1, 0, 0], [0, 255.5, 0], [0, 0, 256], [-1e-300, 0, 0], [0, 0, 1e308], [-0.0001, 300, 0]):
                ERRORS.append((op, a[:i] + [bad] + a[i + 1:], "DOMAIN"))
DOMAIN = [
    ("color.hsv_to_rgb", [[[0, -0.1, 0.5]], [[0, 1.1, 0.5]], [[0, 0.5, -0.01]], [[0, 0.5, 1.5]], [[1e308, 2, 0]]]),
    ("color.hsl_to_rgb", [[[0, -0.1, 0.5]], [[0, 1.1, 0.5]], [[0, 0.5, -0.01]], [[0, 0.5, 1.5]]]),
    ("color.cmyk_to_rgb", [[[-0.5, 0, 0, 0]], [[0, 1.0001, 0, 0]], [[0, 0, -1e-300, 0]], [[0, 0, 0, 1.0001]],
                           [[0, 0, 0, -1]]]),
    ("color.linear_to_srgb", [[[-0.1, 0, 0]], [[0, -1e-300, 0]], [[0, 0, -5]]]),
    ("color.mix", [[[1, 2, 3], [4, 5, 6], -0.1], [[1, 2, 3], [4, 5, 6], 1.1], [[1, 2, 3], [4, 5, 6], -1e-300]]),
    ("color.premultiply", [[[1, 2, 3], -0.1], [[1, 2, 3], 1.5]]),
    ("color.unpremultiply", [[[1, 2, 3, 0]], [[1, 2, 3, -0.5]], [[1, 2, 3, 1.5]], [[0, 0, 0, -0.0]]]),
    ("color.alpha_over", [[[1, 2, 3, -0.1], [1, 2, 3, 1]], [[1, 2, 3, 1], [1, 2, 3, 1.1]],
                          [[1, 2, 3, 2], [1, 2, 3, 1]]]),
    ("color.contrast_adjust", [[[1, 2, 3], -1], [[1, 2, 3], -1e-300]]),
    ("color.saturate", [[[1, 2, 3], -0.5], [[1, 2, 3], -1e-300]]),
    ("time.pace", [[0, 5], [-1, 5], [-0.0, 5]]),
    ("time.eta", [[5, 0], [5, -1]]),
    ("time.duty_percent", [[5, 0], [5, -10]]),
    ("time.days_in_month", [[2024, 0], [2024, 13], [2024, 100], [1900, 0]]),
]
for op, lst in DOMAIN:
    ERRORS += [(op, a, "DOMAIN") for a in lst]
ERRORS += [(op, [s], "COLOR") for op in ["color.hex_to_rgb"] for s in
           ["#FFF", "FFF", "#GG0000", "#FF88001", "#FF880", "", "#", "FF 8800", "0xFF8800", "#ff8800ff", "+F+F88",
            "#\uff26\uff268800", "#FF8800#", "-F8800", "# FF8800"]]
ERRORS += [
    ("time.duration_percent", [1, 0], "DIV0"),
    ("time.duration_percent", [0, -0.0], "DIV0"),
    # overflow of the true result
    ("time.hz_to_rpm", [1e307], "NONFINITE"),
    ("time.per_second_to_per_minute", [3e307], "NONFINITE"),
    ("time.per_second_to_per_hour", [1e306], "NONFINITE"),
    ("time.per_second_to_per_day", [1e304], "NONFINITE"),
    ("time.cycles", [1e200, 1e200], "NONFINITE"),
    ("time.elapsed", [-1e308, 1e308], "NONFINITE"),
    ("time.remaining", [-1e308, 1e308], "NONFINITE"),
    ("time.pace", [1e-10, 1e300], "NONFINITE"),
    ("time.eta", [1e300, 1e-10], "NONFINITE"),
    ("time.duty_percent", [1e307, 1e-5], "NONFINITE"),
    ("time.duration_percent", [1e307, 1e-5], "NONFINITE"),
    ("time.duty_time", [1e306, 1e5], "NONFINITE"),
]


# ==========================================================================
# PROPERTIES (fixed seeds)
# ==========================================================================
def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else None


def _rand_rgb(rng, integer):
    """Random colour away from gray (max - min >= 1% of max) and not dark (max >= 1): the near-gray hue and dark
    CMYK precision losses are KNOWN_DEFECTS."""
    while True:
        c = [rng.randint(0, 255) for _ in range(3)] if integer else [rng.uniform(0, 255) for _ in range(3)]
        if max(c) >= 1 and max(c) - min(c) >= 0.01 * max(c):
            return c


def _far(got, ref, scales, k=8):
    """Indices where |got - ref| exceeds k ulps of the component scale."""
    return [i for i, (g, r, s) in enumerate(zip(got, ref, scales)) if abs(g - float(r)) > k * U * s]


def prop_component_accuracy(run):
    """Every component of rgb_to_hsv / rgb_to_hsl / rgb_to_cmyk / rgb_to_yiq is within 8 ulps of ITS OWN scale
    (360 for hue, 1 for the 0-1 components) of the exact value, on integer and float colours; hue in [0, 360],
    the other components in [0, 1]."""
    rng, out = random.Random(21001), []
    for n in range(240):
        c = _rand_rgb(rng, n % 2 == 0)
        for op, ref, sc in (("color.rgb_to_hsv", ref_hsv, [360, 1, 1]), ("color.rgb_to_hsl", ref_hsl, [360, 1, 1]),
                            ("color.rgb_to_cmyk", ref_cmyk, [1, 1, 1, 1]), ("color.rgb_to_yiq", ref_yiq, [1, 1, 1])):
            got = _ok(run, op, [c])
            if got is None:
                out.append(f"{op}({c}) failed")
                continue
            bad = _far(got, ref(c), sc)
            if bad:
                out.append(f"{op}({c}) = {got}, components {bad} off (exact {fl(ref(c))})")
            if op != "color.rgb_to_yiq":
                lo = 1 if op != "color.rgb_to_cmyk" else 0
                if (lo and not 0 <= got[0] <= 360) or any(not 0 <= x <= 1 for x in got[lo:]):
                    out.append(f"{op}({c}) = {got} out of range")
    return out


def prop_round_trips(run):
    """rgb -> hsv -> rgb, rgb -> hsl -> rgb, rgb -> cmyk -> rgb and sRGB decode -> encode return the colour to
    1e-11 levels (error propagation of a few ulps per step; far below 1/255); hex is exact on integer colours;
    premultiply -> unpremultiply to 8 ulps of 255; invert is an involution (exact on integer colours,
    to 1 ulp of 255 on floats, since 255 - x is rounded); rgb -> ycbcr -> rgb to 2.5e-4
    levels (the bound implied by T.871's 6-decimal inverse constants, |exact - rounded| <= 1.3e-6 per unit of
    chroma, chroma <= 128)."""
    rng, out = random.Random(21002), []
    for n in range(150):
        c = _rand_rgb(rng, n % 3 == 0)
        for fwd, back in (("color.rgb_to_hsv", "color.hsv_to_rgb"), ("color.rgb_to_hsl", "color.hsl_to_rgb"),
                          ("color.rgb_to_cmyk", "color.cmyk_to_rgb"), ("color.srgb_to_linear", "color.linear_to_srgb")):
            mid = _ok(run, fwd, [c])
            got = _ok(run, back, [mid]) if mid is not None else None
            if got is None or any(abs(g - x) > 1e-11 for g, x in zip(got, c)):
                out.append(f"{fwd}->{back} {c} -> {mid} -> {got}")
        ci = [rng.randint(0, 255) for _ in range(3)]
        h = _ok(run, "color.rgb_to_hex", [ci])
        if h != ref_hex(ci) or _ok(run, "color.hex_to_rgb", [h]) != ci or _ok(run, "color.hex_to_rgb", [h.lower()]) != ci:
            out.append(f"hex round trip {ci} -> {h}")
        a = rng.uniform(0.01, 1)
        p = _ok(run, "color.premultiply", [c, a])
        u = _ok(run, "color.unpremultiply", [p]) if p is not None else None
        if u is None or any(abs(g - x) > 8 * U * 255 for g, x in zip(u[:3], c)) or u[3] != a:
            out.append(f"premultiply round trip {c}, {a} -> {p} -> {u}")
        inv = _ok(run, "color.invert", [c])
        twice = _ok(run, "color.invert", [inv]) if inv is not None else None
        if twice is None or any(abs(g - x) > U * 255 for g, x in zip(twice, c)) or \
                _ok(run, "color.invert", [ci]) != [255 - x for x in ci] or \
                _ok(run, "color.invert", [_ok(run, "color.invert", [ci])]) != ci:
            out.append(f"invert twice {c} -> {inv} -> {twice}")
        y = _ok(run, "color.rgb_to_ycbcr", [c])
        back = _ok(run, "color.ycbcr_to_rgb", [y]) if y is not None else None
        if back is None or any(abs(g - x) > 2.5e-4 for g, x in zip(back, c)):
            out.append(f"ycbcr round trip {c} -> {y} -> {back}")
    return out


def prop_contrast(run):
    """WCAG contrast ratio: symmetric (exactly), 1 on equal colours, inside [1, 21], 21 for black/white, and
    equal (8 ulps) to (max(L) + 0.05)/(min(L) + 0.05) built from the engine's own relative_luminance, which is
    itself in [0, 1] and within 8 ulps of the exact WCAG value."""
    rng, out = random.Random(21003), []
    for n in range(150):
        a = [rng.randint(0, 255) for _ in range(3)] if n % 2 else [rng.uniform(0, 255) for _ in range(3)]
        b = [rng.uniform(0, 255) for _ in range(3)]
        r1, r2 = _ok(run, "color.contrast_ratio", [a, b]), _ok(run, "color.contrast_ratio", [b, a])
        la, lb = _ok(run, "color.relative_luminance", [a]), _ok(run, "color.relative_luminance", [b])
        if None in (r1, r2, la, lb):
            out.append(f"contrast/luminance failed for {a}, {b}")
            continue
        if r1 != r2 or not 1 <= r1 <= 21:
            out.append(f"contrast_ratio({a}, {b}) = {r1}, swapped {r2}")
        w = (max(la, lb) + 0.05) / (min(la, lb) + 0.05)
        if abs(r1 - w) > 8 * U * w:
            out.append(f"contrast_ratio({a}, {b}) = {r1} vs luminance formula {w}")
        for c, l in ((a, la), (b, lb)):
            e = float(ref_lum(c))
            if not 0 <= l <= 1 or abs(l - e) > 8 * U * e:
                out.append(f"relative_luminance({c}) = {l}, exact {e}")
        if _ok(run, "color.contrast_ratio", [a, a]) != 1.0:
            out.append(f"contrast_ratio({a}, {a}) != 1")
    if _ok(run, "color.contrast_ratio", [BLACK, WHITE]) != 21.0:
        out.append("black/white contrast is not 21")
    return out


def prop_filters(run):
    """Identity settings: brightness delta 0, contrast_adjust factor 1, saturate factor 1, mix t = 0 / 1,
    alpha_over with an opaque / transparent foreground, premultiply alpha 1 (8 ulps of 255); saturate factor 0
    equals grayscale_luma; clamp_rgb is idempotent and the identity on valid colours; outputs stay in 0-255."""
    rng, out = random.Random(21004), []
    tol = 8 * U * 255
    for n in range(120):
        c, d = [rng.uniform(0, 255) for _ in range(3)], [rng.uniform(0, 255) for _ in range(3)]
        checks = [
            ("brightness 0", _ok(run, "color.brightness", [c, 0]), c),
            ("contrast_adjust 1", _ok(run, "color.contrast_adjust", [c, 1]), c),
            ("saturate 1", _ok(run, "color.saturate", [c, 1]), c),
            ("saturate 0", _ok(run, "color.saturate", [c, 0]), _ok(run, "color.grayscale_luma", [c])),
            ("mix 0", _ok(run, "color.mix", [c, d, 0]), c),
            ("mix 1", _ok(run, "color.mix", [c, d, 1]), d),
            ("over opaque", _ok(run, "color.alpha_over", [c + [1], d + [0.5]]), c + [1]),
            ("over transparent", _ok(run, "color.alpha_over", [c + [0], d + [0.5]]), d + [0.5]),
            ("premultiply 1", _ok(run, "color.premultiply", [c, 1]), c + [1]),
            ("clamp_rgb", _ok(run, "color.clamp_rgb", [c]), c),
        ]
        for name, got, want in checks:
            if got is None or want is None or len(got) != len(want) or any(abs(g - w) > tol for g, w in zip(got, want)):
                out.append(f"{name}: {c}, {d} -> {got}, expected {want}")
        f = rng.uniform(0, 4)
        for op, args in (("color.saturate", [c, f]), ("color.contrast_adjust", [c, f]), ("color.sepia", [c]),
                         ("color.brightness", [c, rng.uniform(-300, 300)]), ("color.mix", [c, d, rng.random()])):
            got = _ok(run, op, args)
            if got is None or any(not 0 <= x <= 255 for x in got):
                out.append(f"{op}{args} = {got} outside 0-255")
        wild = [rng.uniform(-1e3, 1e3) for _ in range(3)]
        once = _ok(run, "color.clamp_rgb", [wild])
        if once is None or _ok(run, "color.clamp_rgb", [once]) != once:
            out.append(f"clamp_rgb not idempotent on {wild}")
    return out


def prop_calendar(run):
    """is_leap_year agrees with calendar.isleap (proleptic Gregorian) on random years including negative and
    very large ones; days_in_year = 365 + leap, hours_in_year = 24 days, seconds_in_year = 86400 days; the twelve
    days_in_month sum to days_in_year; days_in_month equals calendar.monthrange for years 1-9999."""
    rng, out = random.Random(21005), []
    years = [rng.randint(-10 ** 6, 10 ** 6) for _ in range(60)] + [rng.randint(1, 9999) for _ in range(40)] + \
            [rng.randint(-2 ** 63, 2 ** 63 - 1) for _ in range(10)] + [400 * rng.randint(-1000, 1000) for _ in range(5)] + \
            [100 * rng.randint(-1000, 1000) for _ in range(5)]
    for y in years:
        lp = _ok(run, "time.is_leap_year", [y])
        if lp != calendar.isleap(y):
            out.append(f"is_leap_year({y}) = {lp}")
        n = 366 if calendar.isleap(y) else 365
        for op, want in (("time.days_in_year", n), ("time.hours_in_year", 24 * n), ("time.seconds_in_year", 86400 * n)):
            got = _ok(run, op, [y])
            if got != want:
                out.append(f"{op}({y}) = {got}, expected {want}")
        if abs(y) < 10 ** 7:
            months = [_ok(run, "time.days_in_month", [y, m]) for m in range(1, 13)]
            if None in months or sum(months) != n:
                out.append(f"days_in_month({y}, 1..12) = {months}")
            elif 1 <= y <= 9999 and months != [calendar.monthrange(y, m)[1] for m in range(1, 13)]:
                out.append(f"days_in_month({y}, 1..12) = {months} vs calendar.monthrange")
    return out


def prop_time_relations(run):
    """Unit pairs are inverse to 1 ulp; elapsed(a, b) == remaining(a, b) (both b - a); midpoint is symmetric and
    lies between its arguments; duty_percent == duration_percent for a positive denominator;
    duty_time(p, duty_percent(a, p)) ~ a; eta(d, v) v ~ d; pace(d, s) d ~ s; cycles is symmetric."""
    rng, out = random.Random(21006), []
    pairs = [("time.rpm_to_hz", "time.hz_to_rpm"), ("time.per_second_to_per_minute", "time.per_minute_to_per_second"),
             ("time.per_hour_to_per_second", "time.per_second_to_per_hour"),
             ("time.per_day_to_per_second", "time.per_second_to_per_day")]
    for _ in range(80):
        x = rng.uniform(-1e4, 1e4) * 10 ** rng.randint(-5, 5)
        for f1, f2 in pairs:
            y = _ok(run, f2, [_ok(run, f1, [x])])
            if y is None or abs(y - x) > 2 * U * abs(x):
                out.append(f"{f2}({f1}({x})) = {y}")
        a, b = rng.uniform(-1e6, 1e6), rng.uniform(-1e6, 1e6)
        if _ok(run, "time.elapsed", [a, b]) != _ok(run, "time.remaining", [a, b]):
            out.append(f"elapsed/remaining differ at {a}, {b}")
        m1, m2 = _ok(run, "time.midpoint", [a, b]), _ok(run, "time.midpoint", [b, a])
        if m1 != m2 or not min(a, b) <= m1 <= max(a, b):
            out.append(f"midpoint({a}, {b}) = {m1}, swapped {m2}")
        p, act = rng.uniform(0.01, 100), rng.uniform(0, 100)
        dp = _ok(run, "time.duty_percent", [act, p])
        if dp != _ok(run, "time.duration_percent", [act, p]):
            out.append(f"duty_percent vs duration_percent at {act}, {p}")
        back = _ok(run, "time.duty_time", [p, dp])
        if back is None or abs(back - act) > 8 * U * max(abs(act), 1e-300):
            out.append(f"duty_time({p}, duty_percent({act}, {p})) = {back}")
        d, v = rng.uniform(0.01, 1e4), rng.uniform(0.01, 1e3)
        t = _ok(run, "time.eta", [d, v])
        if abs(t * v - d) > 4 * U * d:
            out.append(f"eta({d}, {v}) * v = {t * v}")
        pc = _ok(run, "time.pace", [d, t])
        if abs(pc * d - t) > 4 * U * t:
            out.append(f"pace({d}, {t}) * d = {pc * d}")
        if _ok(run, "time.cycles", [a, v]) != _ok(run, "time.cycles", [v, a]):
            out.append(f"cycles not symmetric at {a}, {v}")
    return out


PROPERTIES = [prop_component_accuracy, prop_round_trips, prop_contrast, prop_filters, prop_calendar,
              prop_time_relations]

# ===========================================================================
# KNOWN_DEFECTS: (op, args, (kind, engine value), correct value, explanation)
# A correct value of ("err", code) means the engine should have refused.
# Not run by verify_themes.py.
# ===========================================================================
DOMAIN_ERR = ("err", "DOMAIN")
_DARK = [1.7831627933565062e-07, 8.36073200827212e-08, 8.8194259553237e-08]
_GRAY_V = [85.03156080001223, 85.03156079265197, 85.03156079821301]
_GRAY_L = [154.86366431442553, 154.8636642906856, 154.86366432597916]
_YIQ = [0.5519607843137255, -0.18, 0.01980392156862745]   # rgb_to_yiq([100, 150, 200]), as the engine returns it


def _yiq_exact_inverse(t):
    """Exact inverse of the engine's forward YIQ matrix, applied to t, in 0-255."""
    a = mp.matrix([[M(k) for k in row] for row in YIQ_F])
    v = mp.inverse(a) * mp.matrix([M(x) for x in t])
    return [float(255 * v[i]) for i in range(3)]


# Found by this file, fixed in v2.10 and now checked by verify/themes/data_fixes.py.
# Kept as the record.
FIXED_IN_V2_10 = [
    # --- CMYK --------------------------------------------------------------------------------------
    ("color.rgb_to_cmyk", [_DARK], ("ok", [0.0, 0.5311290693889864, 0.5054053710774702, 0.9999999993007205]),
     fl(ref_cmyk(_DARK)),
     "color.rgb_to_cmyk: c = (1 - r - k)/(1 - k) with k = 1 - max rounded to the ulp of 1 (1.1e-16); for a dark "
     "colour 1 - k is ~7e-10, so both numerator and denominator carry an absolute error ~1e-16, a relative error "
     "~1.6e-7: here m is off by 1.4e-9 and y by 8.1e-8 (3.6e8 ulps of 1). Dark 8-bit colours are hit too: "
     "[0, 4, 5] gives m = 0.20000000000000454 (20 ulps; exact 0.2). Fix: compute on the 0-255 channels, "
     "c = (max - r)/max, k = 1 - max/255 (max - r is exact by Sterbenz when close)."),
    ("color.rgb_to_cmyk", [[1e-13, 0, 0]], ("ok", [0.0, 0.0, 0.0, 1.0]), fl(ref_cmyk([1e-13, 0, 0])),
     "color.rgb_to_cmyk: 'if k >= 1 - 1e-15 then pure black' treats every colour with max channel below "
     "~2.55e-13 (on 0-255) as black and drops its chroma: the exact CMYK of [1e-13, 0, 0] is "
     "[0, 1, 1, 1 - 1e-13/255] (correctly rounded k = 0.9999999999999996). Only exact black needs the special "
     "case; with the (max - x)/max form above the threshold is unnecessary. Low severity."),
    # --- HSV / HSL near gray ---------------------------------------------------------------------------------
    ("color.rgb_to_hsv", [_GRAY_V], ("ok", [314.6671205451157, 8.655909448567787e-11, 0.33345710117651856]),
     fl(ref_hsv(_GRAY_V)),
     "color.rs rgb_to_hsv: the channels are divided by 255 (each rounded) before g - b and max - min are formed, "
     "so for a near-gray colour (max - min = 7.4e-9 on the 0-255 scale here) the rounding errors of r/255, "
     "g/255, b/255 (~3e-17) are amplified by 1/d: hue off by 6.0e-5 deg (7.5e8 ulps of 360) and saturation by 2e-7 relative. "
     "Hue of a near-gray colour is intrinsically sensitive to its inputs, so the practical impact is nil, but the "
     "loss is avoidable: differences of the raw 0-255 doubles are exact (Sterbenz), so (g - b)/(max - min) and "
     "(max - min)/max computed on 0-255 values are correctly rounded. Integer colours keep their hue within ~1 ulp of 360."),
    ("color.rgb_to_hsl", [_GRAY_L], ("ok", [280.35849619621195, 1.7622761251268407e-10, 0.6073084874836564]),
     fl(ref_hsl(_GRAY_L)),
     "color.rs rgb_to_hsl: same hue loss as rgb_to_hsv (it reuses it), plus the saturation is computed as "
     "(v - l)/min(l, 1 - l) from l = v (1 - s_v/2), a cancellation of rounded quantities: relative error 2e-7 here "
     "([200, 200.000001, 200]: 2e-9). Fix: s = (max - min)/(255 - |max + min - 255|) on the 0-255 channels, "
     "l = (max + min)/510."),
    ("color.rgb_to_hsl", [[252, 251, 252]], ("ok", [300.0, 0.1428571428571498, 0.9862745098039215]),
     fl(ref_hsl([252, 251, 252])),
     "color.rs rgb_to_hsl saturation for a near-WHITE 8-bit colour: 1 - l = 0.0137 is formed from the rounded "
     "l = v (1 - s_v/2), so s = (v - l)/(1 - l) has relative error 4.9e-14 (31 ulps of 1; exact 1/7). Same "
     "cause and fix as the previous entry; this one is an ordinary integer input."),
    # --- sRGB transfer --------------------------------------------------------------------------------
    ("color.linear_to_srgb", [[2, 0, 0]], ("ok", [345.0802917680935, 0.0, 0.0]), DOMAIN_ERR,
     "color.rs linear_to_srgb refuses only negative linear values; linear > 1 is extrapolated with the power "
     "law and returns a channel above 255, outside the documented 0-255 output (V15_SUMMARIES: linear-light RGB "
     "0-1 -> sRGB 0-255) and outside what every other color op (and the inverse srgb_to_linear) accepts "
     "(> 255 is DOMAIN there). Either refuse > 1 (DOMAIN, consistent with the family) or document extended "
     "sRGB. Judgement call: recorded as a contract inconsistency."),
    # --- channel validation --------------------------------------------------------------------------------
    ("color.unpremultiply", [[-10, 300, 0, 0.5]], ("ok", [0.0, 255.0, 0.0, 0.5]), DOMAIN_ERR,
     "color.rs unpremultiply validates only alpha; premultiplied channels are not checked, so a negative "
     "channel or one above 255 alpha (impossible for a premultiplied colour) is silently clamped to 0 / 255. "
     "Every other op taking a colour refuses out-of-range channels with DOMAIN; this one should refuse "
     "c < 0 or c > 255 a."),
    ("color.alpha_over", [[300, -5, 0, 1], [0, 0, 0, 1]], ("ok", [300.0, -5.0, 0.0, 1.0]), DOMAIN_ERR,
     "color.rs alpha_over validates both alphas but neither colour's channels: out-of-range channels pass "
     "through to an output outside 0-255. Fix: run the rgb channel check (0-255) on both RGBA arguments."),
    ("color.hex_to_rgb", ["##FF8800"], ("ok", [255, 136, 0]), ("err", "COLOR"),
     "color.rs hex_to_rgb uses trim_start_matches('#'), which strips ANY number of leading '#', so '##FF8800' "
     "(and '###FF8800') parse; the documented form has at most one. Fix: strip_prefix('#'). Low severity."),
    # --- time -----------------------------------------------------------------------------------------
    ("time.days_in_month", [2024, -1], ("err", "TYPE"), DOMAIN_ERR,
     "time_ops.rs reads the month with as_u64, so a negative integer month is TYPE while 0 and 13 are DOMAIN; "
     "-1 is a well-typed integer outside 1-12. Fix: as_i64 then range check."),
    ("time.midpoint", [1e308, 1e308], ("err", "NONFINITE"), 1e308,
     "time_ops.rs midpoint = (a + b)/2 overflows in the intermediate sum when both arguments exceed ~9e307 "
     "(true result 1e308). Fix: a/2 + b/2 (or a + (b - a)/2 for opposite signs). Low severity."),
    ("time.duty_time", [1e307, 50], ("err", "NONFINITE"), 5e306,
     "time_ops.rs duty_time = period * duty / 100 overflows in the product (true 5e306). Fix: "
     "period * (duty / 100). Low severity."),
    ("time.duty_time", [-1, 50], ("ok", -0.5), DOMAIN_ERR,
     "time_ops.rs duty_time accepts a zero or negative period (returning a negative on-time) while its "
     "inverse duty_percent refuses period <= 0 with DOMAIN; the two ops of the same pair disagree on the "
     "domain. Judgement call: recorded as an inconsistency (duty_time should require period > 0)."),
]

# Kept in v2.10 as the published convention (each matrix is a textbook NTSC
# matrix; the pair is not mutually inverse to 3 decimals). Recorded, not a defect.
CONVENTIONS = [
    ("color.yiq_to_rgb", [_YIQ], ("ok", [100.00565000000002, 149.96745, 200.11555]), _yiq_exact_inverse(_YIQ),
     "color.rs: rgb_to_yiq and yiq_to_rgb use the two common 3-decimal NTSC textbook matrices, but they are not "
     "inverses of each other to 3 decimals: the exact inverse of the forward matrix is 0.956/0.621, "
     "-0.2727/-0.6468, -1.1037/1.7006, so its 3-decimal rounding would be -0.273, -1.104, 1.701 where the code "
     "has -0.272, -1.106, 1.703. The round trip rgb -> yiq -> rgb of [100, 150, 200] is off by 0.12 levels "
     "(up to ~0.5 for saturated colours; clamping hides it for primaries). Each matrix alone is a published "
     "convention (checked in CASES with the code's coefficients); the pair is internally inconsistent. Fix: "
     "derive the inverse from the forward matrix (or use the FCC 1953 4-decimal pair)."),
]
