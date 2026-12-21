"""Theme v2.12 Signal processing - the 39 visible signal.* operations.

Declared in src/registry.rs (signal.diff .. signal.decimate with argument names there; the v1.4
block signal.apply_bartlett .. signal.zcr_rate declared "args..." with the argument names in
V15_SIGNATURES of src/registry_v15.rs), summaries in V15_SUMMARIES. Hidden aliases not covered
here: signal.rms / variance / std / peak_to_peak / cumulative / dc_remove (aliases of stat.rms,
stat.variance, stat.std, stat.range, stat.cumsum, stat.center). Implemented in src/signal.rs
(diff, moving_avg, ema, convolve, correlate, energy, power, normalize_peak, zero_crossings,
decimate) and src/advanced_signal.rs (everything else), engine.rs dispatching "signal" to
signal::execute first, then advanced_signal::execute. No guards_v15 rule and no fixes_*_v2 layer
touches this family.

References, never copied from the engine:
- Transforms: the DFT definition X_k = sum_t x_t exp(-2 pi i k t / n) evaluated with mpmath
  (50 digits, the angle reduced exactly as (k t mod n) / n before cospi / sinpi) for n <= 64;
  numpy.fft.fft / ifft for larger n (pocketfft's error, ~u sqrt(log n) ||x||_2, is far below the
  tolerance below); closed forms (exp(-2 pi i k j / n) for an impulse at j) where available.
- convolve / correlate: exact Fraction sums of the definition, cross-checked at import against
  numpy.convolve(x, h, "full") and numpy.correlate(x, y, "full").
- Windows: the symmetric definitions evaluated with mpmath, cross-checked at import against
  numpy.hanning / hamming / blackman / bartlett (all symmetric).
- Scalar measures: exact Fraction / mpmath (dB = 10 log10 or 20 log10 at 50 digits, energy,
  power, mean, crest factor, SNR).
- Background: Oppenheim & Schafer, Discrete-Time Signal Processing (DFT, linear convolution,
  windows); Harris 1978 (window definitions); IEC 60027-3 (decibel: 10 log10 for power
  quantities, 20 log10 for root-power / amplitude quantities); Higham, Accuracy and Stability
  of Numerical Algorithms, 4.2 (summation error bounds).

Conventions found in the code:
- Complex spectra are arrays of [re, im] PAIRS (never separate arrays). dft / fft / rfft take
  REAL samples only (a [re, im] pair inside is TYPE); idft / ifft / magnitude / power /
  phase_spectrum take [re, im] pairs only (a bare number is TYPE, a pair of length != 2 is
  SHAPE). Forward sign exp(-2 pi i k t / n), no scaling; the inverses use exp(+...) and scale by
  1/n (numpy's "backward" norm), so ifft(fft(x)) = x.
- fft / ifft / rfft: iterative radix-2 (bit reversal, twiddles by repeated multiplication
  w *= w_len); length must be a power of two (SHAPE otherwise, 1 allowed), at most 4096 samples
  (LIMIT). rfft is the fft truncated to the first n/2 + 1 bins (n = 1 gives 1 bin), so it equals
  the head of fft bit for bit. dft / idft: naive O(n^2), any n 1 .. 2048 (LIMIT above 2048; the
  array reader refuses more than 4096 elements first with LIMIT as well).
- magnitude = hypot(re, im); power = re^2 + im^2 (not divided by n, NONFINITE on overflow);
  phase = atan2(im, re) in [-pi, pi], with atan2's signed-zero rule ([-1, -0.0] gives -pi,
  [0, 0] gives 0). An empty spectrum gives [] for these three.
- Windows are SYMMETRIC (denominator n - 1, as numpy.hanning etc.; NOT the periodic
  scipy.signal.get_window form): hann 0.5 - 0.5 cos(2 pi i/(n-1)), hamming 0.54 - 0.46 cos(..),
  blackman 0.42 - 0.5 cos(..) + 0.08 cos(2 ..) (the rounded "classic" coefficients, not the exact
  Blackman 7938/18608 ...), bartlett 1 - |2 (i - (n-1)/2)/(n-1)| (zero end points, so n = 2 gives
  [0, 0] as numpy.bartlett). n = 1 gives [1]. Not normalised (no sum or energy scaling). The
  window length argument is a JSON integer (as_u64): 3.0, -1, true are TYPE; n > 100,000 is LIMIT
  (n = 0 is LIMIT too: KNOWN_DEFECT). apply_* multiplies sample i by the window value of
  (i, len) - the same function - so apply_x(s) = s * window_x(len(s)) exactly, [] gives [].
- convolve: full linear convolution, length n + m - 1, direct O(nm) sums (LIMIT when n m > 2e6,
  EMPTY for either list empty). correlate(x, y) = convolve(x, reverse(y)): numpy.correlate(x, y,
  "full") - lag order from -(m-1) to n-1, no conjugation (real only), no normalisation.
- diff: x[i+1] - x[i], n - 1 values, [] and [a] give []. moving_avg(x, w): "valid" mode only,
  n - w + 1 values, w 1 .. n (DOMAIN otherwise), computed by a RUNNING sum s += x[i] - x[i-w]
  (cancellation: KNOWN_DEFECT). ema(x, alpha): y_0 = x_0, y_i = alpha x_i + (1 - alpha) y_{i-1},
  alpha in (0, 1] (DOMAIN otherwise; alpha = 1 copies x), EMPTY for []. decimate(x, f): x[0],
  x[f], x[2f], ... - plain down-sampling WITHOUT an anti-alias filter (as the summary says, unlike
  scipy.signal.decimate), f >= 1; [] gives []. pad_zero(x, n): zeros appended up to n >= len(x)
  (n = len(x) returns x; n < len or n > 100,000 is DOMAIN). resample_linear(x, n): n points
  spanning both end points, sample i at position i (len-1)/(n-1); n = 1 gives [x0]; len 1 gives n
  copies; x empty, n = 0 or n > 100,000 are DOMAIN. reverse, rectify (|x|), clip(x, lo, hi)
  (clamp, lo > hi DOMAIN, lo = hi allowed) are elementwise and exact.
- Scalar measures: mean = sum / n; energy = sum x^2 (no 1/n, [] gives -0.0: KNOWN_DEFECT);
  power = sum x^2 / n (EMPTY for []); crest_factor = max|x| / sqrt(sum x^2 / n) (an AMPLITUDE
  ratio, not in dB; DOMAIN for an all-zero signal); snr(s, n) = 10 log10(P_s / P_n) with P the
  mean square (a POWER ratio, so 10 log10; equal lengths required, SHAPE otherwise or when
  empty; DIV0 for silent noise, DOMAIN for a silent signal). db10 = 10 log10(power ratio), db20 =
  20 log10(amplitude ratio), ratio <= 0 (also -0.0) DOMAIN; from_db10 = 10^(dB/10), from_db20 =
  10^(dB/20), NONFINITE on overflow, underflow to 0 allowed. normalize_peak = x / max|x|
  (DOMAIN for [] and an all-zero signal).
- Zero crossings: the pair (a, b) counts when a < 0 and b >= 0, or a > 0 and b <= 0. A step from
  zero to nonzero never counts, so [1, 0, -1] and [1, 0, 0, -1] count 1 and [0, 1] counts 0, but
  a touch [1, 0, 1] and a final [.., 1, 0] count 1 although the sign never changes (KNOWN_DEFECT).
  zcr_rate = crossings / (n - 1), and 0.0 (not an error) for n < 2. -0.0 is treated as 0.
- Array readers: signal.rs ops accept up to 100,000 elements, advanced_signal.rs ops up to 4,096
  (more is LIMIT). Every element must be a JSON number (true, null, strings, nested arrays are
  TYPE). Integer arguments (window, factor, n, n_points) go through as_u64: 2.5, -1, true, "2" are
  TYPE.

Tolerances (absolute, as verify_themes.py compares; stated per case family):
- Forward transforms (dft, fft, rfft): 4 u ||x||_1 max(1, log2 n), u = 2^-52. Inverse transforms
  (idft, ifft): 4 u (||X||_1 / n) max(1, log2 n) (the same bound after the 1/n scaling). Never
  widened: inputs whose engine error exceeds it are KNOWN_DEFECTS (large-n dft, impulse ffts).
- Element-wise exact operations (diff, reverse, rectify, clip, decimate, pad_zero, apply_* against
  the double window product): 0 or one rounding (u |result|).
- Windows: 4 u absolute (values in [0, 1]; the cancellation of 0.5 - 0.5 cos near the end
  points is shared with numpy and judged by absolute error, see judgement calls).
- convolve / correlate: the recursive-summation bound min(n, m) u max_k sum |x_i h_j| (+ u per
  product). moving_avg: (w + 1) u max|x|. ema: 4 u max|x| / alpha (the error contraction bound).
- Scalar measures: 4 ulps relative where the formula has a fixed number of roundings (db, from_db
  with exactly representable dB/10, dB/20, mean / energy / power / crest factor of n <= 4 exact
  inputs); otherwise the summation bound (n + 2) u sum|terms| (power, energy, mean), crest
  factor (n + 4) u |result|, snr 4 u |result| + (10 / ln 10) (2 n + 2) u.

Error contract: arity first (ARG), then argument types in order (TYPE; for correlate the SECOND
list is read first), then SHAPE / EMPTY / LIMIT / DOMAIN / DIV0 as each function checks them,
NONFINITE last on a non-finite result (dft, fft, convolve, scalars; NOT diff / moving_avg /
resample_linear, which emit JSON null: KNOWN_DEFECTS).

Judgement calls:
- The tolerance of the transforms follows the task's u ||x||_1 log2 n bound with constant 4; a
  correct radix-2 FFT with accurately tabulated twiddles stays near 1 on these inputs. The naive
  dft's error is dominated by the unreduced angle 2 pi (k t) / n (k t up to 4e6), which costs up
  to 140 times the bound at n = 2048 and already 1.6 times at n = 8 for an impulse at t = 7, so
  dft / idft CASES keep n small and inputs where the bound holds; the rest is in KNOWN_DEFECTS.
- from_db* with a non-representable dB/10 or dB/20 inherit the rounding of that quotient (relative
  error ~ ln10 |dB/10| u, ~236 ulps at 3001 dB): the CASES use quotients that are exact or small;
  the large-argument loss is a KNOWN_DEFECT (exact decomposition 10^q 10^(r/10) avoids it).
- Zero crossings: the reference counts sign changes between successive NONZERO samples. CASES use
  inputs where that and the engine rule agree; the disagreeing touch / trailing-zero patterns are
  KNOWN_DEFECTS (librosa and numpy count them differently again: there is no single standard,
  but a touch is not a crossing under any definition that matches "sign changes").
- zcr_rate of fewer than two samples returning 0.0 is taken as a deliberate convention (as
  librosa), not a defect; normalize_peak([]) answering DOMAIN (zero peak) rather than EMPTY too.
- Window end-point cancellation (hann w[1] ~ (pi/(n-1))^2 with absolute error u/2, relative
  1e-7 at n = 1e5) is identical in numpy / scipy; window values are weights in [0, 1] and are
  judged by absolute error, so it is not listed.
- KNOWN_DEFECT args are not repeated in ERRORS (window n = 0, rfft([])), so the ERRORS stay valid
  after a fix.

KNOWN_DEFECTS at the end (not run): naive dft / idft angle reduction; fft / ifft twiddle
recursion at large n; ifft / idft intermediate overflow before the 1/n scaling; moving_avg running
sum cancellation and JSON null on overflow; diff and resample_linear JSON null; resample_linear
INTERNAL error (index past the end) and inexact last sample; signal.mean overflow and
cancellation (stat.mean is right); crest_factor and snr overflow / underflow of the squares;
energy([]) = -0.0; rfft([]) SHAPE vs fft EMPTY; window n = 0 LIMIT; zero crossings counting
touches; from_db* argument rounding.
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

import mpmath
import numpy

mpmath.mp.dps = 50

U = 2.0 ** -52
LN10 = math.log(10.0)

CASES = []
ERRORS = []


def add(op, args, want, tol=0.0):
    CASES.append((op, args, want, tol))


def rel(want, ulps=4):
    return ulps * U * abs(want)


def lg(n):
    return max(1.0, math.log2(n)) if n > 0 else 1.0


# ==========================================================================
# reference helpers
# ==========================================================================
def _dft_mp(xs, inverse=False):
    """Exact-angle DFT in mpmath: xs complex; returns list of complex (python)."""
    n = len(xs)
    sign = 1 if inverse else -1
    zs = [mpmath.mpc(z.real, z.imag) for z in xs]
    out = []
    for k in range(n):
        s = mpmath.mpc(0)
        for t, z in enumerate(zs):
            m = (k * t) % n
            if z != 0:
                a = mpmath.mpf(2 * m) / n
                s += z * mpmath.mpc(mpmath.cospi(a), sign * mpmath.sinpi(a))
        if inverse:
            s /= n
        out.append(complex(s))
    return out


def ref_dft(xs, inverse=False):
    xs = [complex(z) for z in xs]
    if len(xs) <= 64:
        return _dft_mp(xs, inverse)
    a = numpy.array(xs, dtype=complex)
    return [complex(z) for z in (numpy.fft.ifft(a) if inverse else numpy.fft.fft(a))]


def pairs(zs):
    return [[z.real, z.imag] for z in zs]


def cplx(ps):
    return [complex(a, b) for a, b in ps]


def tol_fwd(xs):
    return 4 * U * sum(abs(complex(z)) for z in xs) * lg(len(xs))


def tol_inv(zs):
    n = len(zs)
    return 4 * U * sum(abs(complex(z)) for z in zs) / n * lg(n)


def win_ref(kind, n):
    if n == 1:
        return [1.0]
    out = []
    for i in range(n):
        x = mpmath.mpf(i) / (n - 1)
        c1, c2 = mpmath.cospi(2 * x), mpmath.cospi(4 * x)
        if kind == "hann":
            w = mpmath.mpf("0.5") - mpmath.mpf("0.5") * c1
        elif kind == "hamming":
            w = mpmath.mpf("0.54") - mpmath.mpf("0.46") * c1
        elif kind == "blackman":
            w = mpmath.mpf("0.42") - mpmath.mpf("0.5") * c1 + mpmath.mpf("0.08") * c2
        else:
            w = 1 - abs(2 * (mpmath.mpf(i) - mpmath.mpf(n - 1) / 2) / (n - 1))
        out.append(float(w))
    return out


NP_WIN = {"hann": numpy.hanning, "hamming": numpy.hamming, "blackman": numpy.blackman, "bartlett": numpy.bartlett}
for _k, _f in NP_WIN.items():  # the reference is the symmetric numpy window
    for _n in (1, 2, 3, 8, 33):
        assert max(abs(a - b) for a, b in zip(win_ref(_k, _n), _f(_n))) < 1e-15, (_k, _n)


def ref_conv(x, h):
    out = [Fr(0)] * (len(x) + len(h) - 1)
    for i, a in enumerate(x):
        for j, b in enumerate(h):
            out[i + j] += Fr(a) * Fr(b)
    return [float(v) for v in out]


def tol_conv(x, h):
    acc = [0.0] * (len(x) + len(h) - 1)
    for i, a in enumerate(x):
        for j, b in enumerate(h):
            acc[i + j] += abs(a * b)
    return (min(len(x), len(h)) + 1) * U * max(acc)


_cx, _ch = [1.0, 2.0, 3.0, -1.0], [0.0, 1.0, 0.5]
assert numpy.allclose(ref_conv(_cx, _ch), numpy.convolve(_cx, _ch, "full"), rtol=0, atol=1e-15)
assert numpy.allclose(ref_conv(_cx, _ch[::-1]), numpy.correlate(_cx, _ch, "full"), rtol=0, atol=1e-15)


def mlog10(q):
    return mpmath.log10(mpmath.mpf(q.numerator) / q.denominator) if isinstance(q, Fr) else mpmath.log10(q)


def sq(xs):
    return sum(Fr(v) ** 2 for v in xs)


def ref_crossings(xs):
    s = [1 if v > 0 else -1 for v in xs if v != 0]
    return sum(1 for a, b in zip(s, s[1:]) if a != b)


def rnd(seed, n, lo=-1.0, hi=1.0):
    r = random.Random(seed)
    return [r.uniform(lo, hi) for _ in range(n)]


def sine(n, cycles, amp=1.0, phase=0.0):
    return [amp * math.sin(2 * math.pi * cycles * t / n + phase) for t in range(n)]


def impulse(n, j):
    x = [0.0] * n
    x[j] = 1.0
    return x


# ==========================================================================
# fft / rfft / dft (forward)
# ==========================================================================
FFT_INPUTS = [
    [5.0], [1.0, 2.0], [1.0, 2.0, 3.0, 4.0], [1.0] * 8, impulse(16, 0), impulse(16, 1),
    [math.cos(2 * math.pi * 2 * t / 8) for t in range(8)],          # bin-centred cosine, bins 2 and 6
    sine(16, 2.5),                                                   # between bins (leakage)
    rnd(12001, 32), rnd(12002, 64), rnd(12003, 256), rnd(12004, 1024), rnd(12005, 4096),
    [v * 1e300 for v in rnd(12006, 8)], [v * 1e-300 for v in rnd(12007, 8)],
    [float(t) for t in range(128)],                                  # ramp
]
for x in FFT_INPUTS:
    X = ref_dft(x)
    add("signal.fft", [x], pairs(X), tol_fwd(x))
    add("signal.rfft", [x], pairs(X[: len(x) // 2 + 1]), tol_fwd(x))
# closed forms: DC and alternating
add("signal.fft", [[3.0] * 4], [[12.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]], tol_fwd([3.0] * 4))
add("signal.fft", [[1.0, -1.0] * 4], [[0.0, 0.0]] * 4 + [[8.0, 0.0]] + [[0.0, 0.0]] * 3, tol_fwd([1.0] * 8))
add("signal.rfft", [[1.0, -1.0] * 4], [[0.0, 0.0]] * 4 + [[8.0, 0.0]], tol_fwd([1.0] * 8))

DFT_INPUTS = [
    [7.0], [1.0, 2.0], [1.0, 2.0, 3.0], [2.0] * 5, impulse(5, 0), impulse(7, 1), rnd(12011, 3), rnd(12012, 5),
    rnd(12013, 6), rnd(12014, 7), rnd(12015, 4), [v * 1e300 for v in rnd(12016, 3)], [v * 1e-300 for v in rnd(12017, 5)],
]
for x in DFT_INPUTS:
    add("signal.dft", [x], pairs(ref_dft(x)), tol_fwd(x))

# ==========================================================================
# ifft / idft (inverse, [re, im] input, 1/n scaling)
# ==========================================================================
def rcplx(seed, n, scale=1.0):
    r = random.Random(seed)
    return [complex(r.uniform(-1, 1), r.uniform(-1, 1)) * scale for _ in range(n)]


IFFT_INPUTS = [
    [complex(5, -2)], [complex(3, 0), complex(-1, 0)], [complex(10, 0), complex(-2, 2), complex(-2, 0), complex(-2, -2)],
    [complex(8, 0)] + [0j] * 7, [complex(1, 1)] * 4, rcplx(12021, 16), rcplx(12022, 64), rcplx(12023, 256),
    rcplx(12024, 1024), rcplx(12025, 8, 1e300), rcplx(12026, 8, 1e-300),
]
for z in IFFT_INPUTS:
    add("signal.ifft", [pairs(z)], pairs(ref_dft(z, inverse=True)), tol_inv(z))

IDFT_INPUTS = [
    [complex(5, -2)], [complex(3, 0), complex(-1, 0)], [complex(6, 0), complex(-1.5, 0.8660254037844386), complex(-1.5, -0.8660254037844386)],
    [complex(5, 0)] + [0j] * 4, rcplx(12031, 3), rcplx(12032, 5), rcplx(12033, 6), rcplx(12034, 2, 1e300), rcplx(12035, 3, 1e-300),
]
for z in IDFT_INPUTS:
    add("signal.idft", [pairs(z)], pairs(ref_dft(z, inverse=True)), tol_inv(z))

# ==========================================================================
# spectra of [re, im] pairs
# ==========================================================================
SPEC = [[3.0, 4.0], [0.0, 0.0], [-1.0, 0.0], [0.0, -2.0], [1.0, 1.0], [-1.0, -0.0], [-2.5, 1e-3], [1e300, 1e300],
        [1e-300, 3e-300], [5e-324, 0.0]]
SPEC_RND = [[a, b] for a, b in zip(rnd(12041, 50, -10, 10), rnd(12042, 50, -10, 10))]


def mag(p):
    return float(mpmath.sqrt(mpmath.mpf(p[0]) ** 2 + mpmath.mpf(p[1]) ** 2))


def phs(p):
    if p[1] == 0:  # +-0 imaginary part: atan2's signed-zero rule (mpmath has no -0)
        return math.atan2(p[1], p[0])
    return float(mpmath.atan2(mpmath.mpf(p[1]), mpmath.mpf(p[0])))


SPEC_FFT = pairs(ref_dft([float(t) for t in range(8)]))
for ps in (SPEC, SPEC_RND, [[3.0, 4.0]], [], SPEC_FFT):
    m = [mag(p) for p in ps]
    add("signal.magnitude_spectrum", [ps], m, max([2 * U * v for v in m] + [0.0]))
    ph = [phs(p) for p in ps]
    add("signal.phase_spectrum", [ps], ph, 2 * U * math.pi)
for ps in (SPEC[:7] + [[1e150, -1e150], [1e-150, 1e-150]], SPEC_RND, [[3.0, 4.0]], [], SPEC_FFT):
    pw = [float(Fr(p[0]) ** 2 + Fr(p[1]) ** 2) for p in ps]
    add("signal.power_spectrum", [ps], pw, max([3 * U * v for v in pw] + [0.0]))

# ==========================================================================
# windows and their application
# ==========================================================================
for kind in ("hann", "hamming", "blackman", "bartlett"):
    for n in (1, 2, 3, 4, 5, 7, 8, 16, 101, 1024):
        add(f"signal.window_{kind}", [n], win_ref(kind, n), 4 * U)
    for x in ([], [2.0], [3.0, -4.0], rnd(12051, 7, -5, 5), rnd(12052, 16), rnd(12053, 100, -1e3, 1e3),
              [v * 1e300 for v in rnd(12054, 9)], [v * 1e-300 for v in rnd(12055, 9)]):
        w = win_ref(kind, len(x)) if x else []
        want = [float(Fr(a) * Fr(b)) for a, b in zip(x, w)]
        add(f"signal.apply_{kind}", [x], want, max([5 * U * abs(v) for v in x] + [0.0]))

# ==========================================================================
# convolution and correlation
# ==========================================================================
CONV = [
    ([1.0], [1.0]), ([1.0, 2.0, 3.0], [0.0, 1.0, 0.5]), ([1.0, 2.0, 3.0], [1.0]), ([2.0], [1.0, -1.0, 4.0]),
    ([1.0, 1.0, 1.0, 1.0], [1.0, 1.0, 1.0, 1.0]), (impulse(7, 3), [1.0, 2.0, 3.0]),
    (rnd(12061, 50), rnd(12062, 7)), (rnd(12063, 13, -1e3, 1e3), rnd(12064, 100)),
    ([v * 1e150 for v in rnd(12065, 6)], [v * 1e150 for v in rnd(12066, 4)]),
    ([v * 1e-150 for v in rnd(12067, 6)], [v * 1e-150 for v in rnd(12068, 4)]),
]
for x, h in CONV:
    add("signal.convolve", [x, h], ref_conv(x, h), tol_conv(x, h))
    add("signal.correlate", [x, h], ref_conv(x, h[::-1]), tol_conv(x, h))

# ==========================================================================
# element-wise and resampling operations
# ==========================================================================
for x in ([], [1.0], [1.0, 4.0, 9.0, 16.0], [0.1, 0.2, 0.3], rnd(12071, 40, -1e6, 1e6), [1e300, -1e300, 5e299],
          [1e-300, 3e-300, -2e-300]):
    add("signal.diff", [x], [float(Fr(b) - Fr(a)) for a, b in zip(x, x[1:])], 0.0)
for x in ([], [3.0], [1.0, -2.0, 3.5], rnd(12072, 20), [1e308, -1e-308]):
    add("signal.reverse", [x], x[::-1], 0.0)
    add("signal.rectify", [x], [abs(v) for v in x], 0.0)
for x, lo, hi in (([1.0, -5.0, 3.0], -1.0, 2.0), ([], 0.0, 1.0), ([0.5, 1.5], 1.0, 1.0), (rnd(12073, 30, -3, 3), -1.5, 0.25),
                  ([-1e308, 1e308, 0.0], -1e-300, 1e-300)):
    add("signal.clip", [x, lo, hi], [min(max(v, lo), hi) for v in x], 0.0)
for x, f in (([float(i) for i in range(1, 11)], 3), ([1.0, 2.0, 3.0], 1), ([1.0, 2.0, 3.0], 5), ([], 2),
             (rnd(12074, 101), 10)):
    add("signal.decimate", [x, f], x[::f], 0.0)
for x, n in (([1.0, 2.0], 5), ([], 3), ([1.0, 2.0], 2), (rnd(12075, 5), 16), ([7.0], 1)):
    add("signal.pad_zero", [x, n], x + [0.0] * (n - len(x)), 0.0)


def ref_resample(x, n):
    if n == 1:
        return [x[0]]
    if len(x) == 1:
        return [x[0]] * n
    out = []
    for i in range(n):
        p = Fr(i * (len(x) - 1), n - 1)
        lo = math.floor(p)
        t = p - lo
        out.append(float(Fr(x[lo]) + (Fr(x[min(lo + 1, len(x) - 1)]) - Fr(x[lo])) * t))
    return out


for x, n in (([1.0, 2.0, 3.0], 5), ([1.0, 2.0, 3.0], 2), ([1.0, 2.0, 3.0], 1), ([5.0], 3), ([0.0, 10.0], 11),
             ([0.0, 1.0, 4.0, 9.0], 7), ([4.0, -2.0, 1.0], 9), (rnd(12076, 10), 4), (rnd(12077, 9, -100, 100), 33)):
    add("signal.resample_linear", [x, n], ref_resample(x, n), 4 * U * max(abs(v) for v in x))

# ==========================================================================
# moving averages
# ==========================================================================
for x, w in (([1.0, 2.0, 3.0, 4.0, 5.0], 2), ([1.0, 2.0, 3.0, 4.0, 5.0], 5), ([1.0, 2.0, 3.0], 1), ([4.0], 1),
             (rnd(12081, 60), 7), (rnd(12082, 500, -1e3, 1e3), 32), ([v * 1e300 for v in rnd(12083, 9)], 3)):
    want = [float(sum(Fr(v) for v in x[i:i + w]) / w) for i in range(len(x) - w + 1)]
    add("signal.moving_avg", [x, w], want, (w + 1) * U * max(abs(v) for v in x))


def ref_ema(x, a):
    a, y, out = Fr(a), Fr(x[0]), [x[0]]
    for v in x[1:]:
        y = a * Fr(v) + (1 - a) * y
        out.append(float(y))
    return out


for x, a in (([1.0, 2.0, 3.0], 0.5), ([1.0, 2.0, 3.0], 1.0), ([5.0], 0.3), ([0.0, 10.0, 10.0, 10.0], 0.25),
             (rnd(12084, 100), 0.1), (rnd(12085, 50, -1e6, 1e6), 0.9), ([1e308, -1e308, 1e308], 0.5)):
    add("signal.ema", [x, a], ref_ema(x, a), 4 * U * max(abs(v) for v in x) / a)

# ==========================================================================
# scalar measures
# ==========================================================================
for x in ([3.0], [1.0, 2.0, 3.0, 4.0], [-1.0, 1.0], [0.5, 0.25], rnd(12091, 100), rnd(12092, 1000, 0, 1e6),
          [1e300, 2e300], [1e-300, -3e-300, 5e-300]):
    s = sum(Fr(v) for v in x)
    add("signal.mean", [x], float(s / len(x)), (len(x) + 2) * U * float(sum(abs(Fr(v)) for v in x)) / len(x))
for x in ([], [3.0], [1.0, 2.0, 3.0, 4.0], [-1.0, 1.0], rnd(12093, 100), rnd(12094, 1000, -1e6, 1e6),
          [1e150, -2e150], [1e-150, 3e-150]):
    e = sq(x)
    add("signal.energy", [x], float(e), (len(x) + 2) * U * float(e))
    if x:
        add("signal.power", [x], float(e / len(x)), (len(x) + 2) * U * float(e / len(x)))
for x in ([1.0, -1.0], [1.0, 0.0, 0.0, 0.0], [3.0, 4.0], [2.0], sine(64, 4), rnd(12095, 100), [5.0, -5.0, 5.0, 5.0],
          [v * 1e150 for v in rnd(12096, 6)], [v * 1e-150 for v in rnd(12097, 6)]):
    pk = max(abs(v) for v in x)
    cf = float(pk / mpmath.sqrt(mpmath.mpf(sq(x).numerator) / sq(x).denominator / len(x)))
    add("signal.crest_factor", [x], cf, (len(x) + 4) * U * cf)
for x in ([1.0, -2.0, 0.5], [3.0], [-4.0], [0.0, 2.0, 1.0], rnd(12098, 30, -7, 7), [1e-310, -2e-310],
          [1e308, -1.5e308]):
    pk = max(abs(v) for v in x)
    add("signal.normalize_peak", [x], [float(Fr(v) / Fr(pk)) for v in x], 0.0)


def ref_snr(s, n):
    return float(10 * mlog10(sq(s) / sq(n)))


for s, n in (([1.0, 1.0], [1.0, 1.0]), ([2.0, 2.0], [1.0, 1.0]), ([10.0], [1.0]), ([1.0, -1.0], [0.1, 0.1]),
             (sine(64, 3), rnd(12101, 64, -0.1, 0.1)), (rnd(12102, 200), rnd(12103, 200, -1e-3, 1e-3)),
             ([3.0, 4.0], [0.0, 5.0]), ([1e150, 1e150], [1e149, -1e149])):
    v = ref_snr(s, n)
    add("signal.snr", [s, n], v, 4 * U * abs(v) + 10 / LN10 * (2 * len(s) + 2) * U)

for r in (1.0, 10.0, 100.0, 2.0, 0.5, 1e-3, 3.7, 1e300, 1e-300, 5e-324, 1.0000000000000002, 0.9999999999999999, 1.7976931348623157e308):
    v10 = float(10 * mpmath.log10(mpmath.mpf(r)))
    v20 = float(20 * mpmath.log10(mpmath.mpf(r)))
    add("signal.db10", [r], v10, rel(v10))
    add("signal.db20", [r], v20, rel(v20))
# dB arguments whose dB/10 (dB/20) quotient is exact, or small (condition number < 2)
for d in (0.0, 10.0, 20.0, -30.0, 3.0, -3.0, 1.0, 0.1, 5.0, 2.5, -7.5, 100.0, 3000.0, -3000.0, 3070.0):
    add("signal.from_db10", [d], float(mpmath.power(10, mpmath.mpf(d) / 10)), rel(float(mpmath.power(10, mpmath.mpf(d) / 10))))
for d in (0.0, 20.0, 40.0, -60.0, 6.0, -6.0, 1.0, 5.0, 2.5, 1.25, 200.0, 6000.0, -6000.0, 6160.0):
    add("signal.from_db20", [d], float(mpmath.power(10, mpmath.mpf(d) / 20)), rel(float(mpmath.power(10, mpmath.mpf(d) / 20))))
add("signal.from_db20", [-10000.0], 0.0, 0.0)          # 1e-500 underflows to +0

# ==========================================================================
# zero crossings (inputs where the engine rule and the sign-change count agree)
# ==========================================================================
for x in ([1.0, -1.0, 1.0, -1.0], [1.0, 0.0, -1.0], [1.0, 0.0, 0.0, -1.0], [0.0, 0.0, 0.0], [-1.0, 0.0, 1.0], [],
          [0.0, 1.0, 0.0, -1.0], [2.0], [1.0, 0.0, -1.0, 0.0, 1.0], sine(100, 3, phase=0.1), rnd(12111, 500),
          [1e-300, -1e-300, 1e300], [1.0, -0.0, -1.0]):
    c = ref_crossings(x)
    add("signal.zero_crossings", [x], c, 0)
    add("signal.zcr_rate", [x], c / (len(x) - 1) if len(x) >= 2 else 0.0, U)

# ==========================================================================
# ERRORS
# ==========================================================================
BIG = [0.0] * 100001
B4097 = [0.0] * 4097
P4097 = [[0.0, 0.0]] * 4097
BAD_REAL = ["abc", True, None, 5, [[1.0, 2.0]], ["a"], [True], [None], [1.0, [2.0]], {"x": 1}]
BAD_CPLX = ["abc", None, 5, [1.0, 2.0], [[1.0, "a"]], [[True, 0.0]], [[None, 0.0]], [[[1.0], 2.0]], [["1", "2"]]]

ONE_REAL_ADV = ["signal.apply_bartlett", "signal.apply_blackman", "signal.apply_hamming", "signal.apply_hann",
                "signal.crest_factor", "signal.mean", "signal.rectify", "signal.reverse", "signal.zcr_rate",
                "signal.dft", "signal.fft", "signal.rfft"]
ONE_REAL_SIG = ["signal.diff", "signal.energy", "signal.power", "signal.normalize_peak", "signal.zero_crossings"]
for op in ONE_REAL_ADV + ONE_REAL_SIG:
    ERRORS += [(op, [], "ARG"), (op, [[1.0], [1.0]], "ARG")]
    ERRORS += [(op, [b], "TYPE") for b in BAD_REAL]
for op in ONE_REAL_ADV:
    ERRORS.append((op, [B4097], "LIMIT"))
for op in ONE_REAL_SIG:
    ERRORS.append((op, [BIG], "LIMIT"))
ERRORS += [(op, [[]], "EMPTY") for op in ("signal.crest_factor", "signal.mean", "signal.dft", "signal.fft", "signal.power")]
ERRORS += [
    ("signal.dft", [[0.0] * 2049], "LIMIT"),
    ("signal.fft", [[1.0, 2.0, 3.0]], "SHAPE"), ("signal.fft", [[0.0] * 100], "SHAPE"),
    ("signal.rfft", [[1.0, 2.0, 3.0]], "SHAPE"), ("signal.rfft", [[0.0] * 1000], "SHAPE"),
    ("signal.fft", [[1e308, 1e308]], "NONFINITE"), ("signal.dft", [[1e308, 1e308, 1e308]], "NONFINITE"),
    ("signal.rfft", [[1e308, 1e308]], "NONFINITE"),
    ("signal.crest_factor", [[0.0, 0.0]], "DOMAIN"), ("signal.crest_factor", [[0.0]], "DOMAIN"),
    ("signal.normalize_peak", [[]], "DOMAIN"), ("signal.normalize_peak", [[0.0, -0.0]], "DOMAIN"),
    ("signal.energy", [[1e200]], "NONFINITE"), ("signal.power", [[1e200, 1e200]], "NONFINITE"),
    ("signal.mean", [[1.0, 2.0, "3"]], "TYPE"),
]

CPLX_OPS = ["signal.idft", "signal.ifft", "signal.magnitude_spectrum", "signal.phase_spectrum", "signal.power_spectrum"]
for op in CPLX_OPS:
    ERRORS += [(op, [], "ARG"), (op, [[[1.0, 0.0]], [[1.0, 0.0]]], "ARG"), (op, [P4097], "LIMIT")]
    ERRORS += [(op, [b], "TYPE") for b in BAD_CPLX]
    ERRORS += [(op, [[[1.0, 2.0, 3.0]]], "SHAPE"), (op, [[[1.0]]], "SHAPE"), (op, [[[]]], "SHAPE")]
ERRORS += [
    ("signal.idft", [[]], "EMPTY"), ("signal.ifft", [[]], "EMPTY"),
    ("signal.idft", [[[0.0, 0.0]] * 2049], "LIMIT"),
    ("signal.ifft", [[[1.0, 0.0]] * 3], "SHAPE"), ("signal.ifft", [[[1.0, 0.0]] * 6], "SHAPE"),
    ("signal.power_spectrum", [[[1e200, 0.0]]], "NONFINITE"), ("signal.power_spectrum", [[[1e155, 1e155]]], "NONFINITE"),
]

for op in ("signal.convolve", "signal.correlate"):
    ERRORS += [
        (op, [], "ARG"), (op, [[1.0]], "ARG"), (op, [[1.0], [1.0], [1.0]], "ARG"),
        (op, ["a", [1.0]], "TYPE"), (op, [[1.0], "a"], "TYPE"), (op, [[1.0], [True]], "TYPE"),
        (op, [[None], [1.0]], "TYPE"), (op, [[[1.0]], [1.0]], "TYPE"), (op, [5, [1.0]], "TYPE"),
        (op, [[], [1.0]], "EMPTY"), (op, [[1.0], []], "EMPTY"), (op, [[], []], "EMPTY"),
        (op, [[0.0] * 2000, [0.0] * 1001], "LIMIT"), (op, [BIG, [1.0]], "LIMIT"), (op, [[1.0], BIG], "LIMIT"),
        (op, [[1e200], [1e200]], "NONFINITE"), (op, [[1e300, 1e300], [1e10, 1e10]], "NONFINITE"),
    ]

ERRORS += [
    ("signal.snr", [[1.0]], "ARG"), ("signal.snr", [[1.0], [1.0], [1.0]], "ARG"),
    ("signal.snr", ["a", [1.0]], "TYPE"), ("signal.snr", [[1.0], [None]], "TYPE"), ("signal.snr", [[1.0], 2], "TYPE"),
    ("signal.snr", [[1.0], [1.0, 2.0]], "SHAPE"), ("signal.snr", [[], []], "SHAPE"), ("signal.snr", [[1.0], []], "SHAPE"),
    ("signal.snr", [[1.0], [0.0]], "DIV0"), ("signal.snr", [[0.0, 0.0], [1.0, 1.0]], "DOMAIN"),
    ("signal.snr", [[0.0], [0.0]], "DIV0"), ("signal.snr", [B4097, B4097], "LIMIT"),
]
ERRORS += [
    ("signal.moving_avg", [[1.0, 2.0]], "ARG"), ("signal.moving_avg", [[1.0], 1, 1], "ARG"),
    ("signal.moving_avg", ["a", 1], "TYPE"), ("signal.moving_avg", [[1.0, 2.0], 1.5], "TYPE"),
    ("signal.moving_avg", [[1.0, 2.0], -1], "TYPE"), ("signal.moving_avg", [[1.0, 2.0], "2"], "TYPE"),
    ("signal.moving_avg", [[1.0, 2.0], True], "TYPE"), ("signal.moving_avg", [[1.0, 2.0], None], "TYPE"),
    ("signal.moving_avg", [[1.0, 2.0], 0], "DOMAIN"), ("signal.moving_avg", [[1.0, 2.0], 3], "DOMAIN"),
    ("signal.moving_avg", [[], 1], "DOMAIN"), ("signal.moving_avg", [BIG, 1], "LIMIT"),
    ("signal.ema", [[1.0]], "ARG"), ("signal.ema", [[1.0], 0.5, 1], "ARG"),
    ("signal.ema", [[], 0.5], "EMPTY"), ("signal.ema", [[1.0], "a"], "TYPE"), ("signal.ema", [[1.0], None], "TYPE"),
    ("signal.ema", [[1.0], True], "TYPE"), ("signal.ema", [["x"], 0.5], "TYPE"),
    ("signal.ema", [[1.0], 0], "DOMAIN"), ("signal.ema", [[1.0], 1.5], "DOMAIN"), ("signal.ema", [[1.0], -0.5], "DOMAIN"),
    ("signal.ema", [[1.0], 1.0000000000000002], "DOMAIN"), ("signal.ema", [BIG, 0.5], "LIMIT"),
    ("signal.decimate", [[1.0]], "ARG"), ("signal.decimate", [[1.0], 1, 1], "ARG"),
    ("signal.decimate", [[1.0], 1.5], "TYPE"), ("signal.decimate", [[1.0], -2], "TYPE"), ("signal.decimate", [[1.0], "2"], "TYPE"),
    ("signal.decimate", [[1.0], True], "TYPE"), ("signal.decimate", [["a"], 2], "TYPE"),
    ("signal.decimate", [[1.0, 2.0], 0], "DOMAIN"), ("signal.decimate", [BIG, 2], "LIMIT"),
    ("signal.clip", [[1.0], 0.0], "ARG"), ("signal.clip", [[1.0], 0.0, 1.0, 2.0], "ARG"),
    ("signal.clip", [[1.0], "a", 1.0], "TYPE"), ("signal.clip", [[1.0], 0.0, None], "TYPE"),
    ("signal.clip", [[1.0], True, 2.0], "TYPE"), ("signal.clip", [[True], 0.0, 1.0], "TYPE"),
    ("signal.clip", [[1.0], 2.0, 1.0], "DOMAIN"), ("signal.clip", [B4097, 0.0, 1.0], "LIMIT"),
    ("signal.pad_zero", [[1.0]], "ARG"), ("signal.pad_zero", [[1.0], 2, 3], "ARG"),
    ("signal.pad_zero", [[1.0], 2.5], "TYPE"), ("signal.pad_zero", [[1.0], -1], "TYPE"), ("signal.pad_zero", [[1.0], True], "TYPE"),
    ("signal.pad_zero", [["a"], 2], "TYPE"),
    ("signal.pad_zero", [[1.0, 2.0], 1], "DOMAIN"), ("signal.pad_zero", [[1.0], 0], "DOMAIN"),
    ("signal.pad_zero", [[1.0], 100001], "DOMAIN"), ("signal.pad_zero", [B4097, 5000], "LIMIT"),
    ("signal.resample_linear", [[1.0]], "ARG"), ("signal.resample_linear", [[1.0], 2, 3], "ARG"),
    ("signal.resample_linear", [[1.0], 2.5], "TYPE"), ("signal.resample_linear", [[1.0], -1], "TYPE"),
    ("signal.resample_linear", [[1.0], "3"], "TYPE"), ("signal.resample_linear", [[None], 3], "TYPE"),
    ("signal.resample_linear", [[1.0, 2.0], 0], "DOMAIN"), ("signal.resample_linear", [[], 2], "DOMAIN"),
    ("signal.resample_linear", [[1.0], 100001], "DOMAIN"), ("signal.resample_linear", [B4097, 5], "LIMIT"),
]
for kind in ("hann", "hamming", "blackman", "bartlett"):
    op = f"signal.window_{kind}"
    ERRORS += [(op, [], "ARG"), (op, [3, 4], "ARG"), (op, [3.5], "TYPE"), (op, [3.0], "TYPE"), (op, [-1], "TYPE"),
               (op, ["3"], "TYPE"), (op, [True], "TYPE"), (op, [None], "TYPE"), (op, [[3]], "TYPE"), (op, [100001], "LIMIT")]
for op in ("signal.db10", "signal.db20", "signal.from_db10", "signal.from_db20"):
    ERRORS += [(op, [], "ARG"), (op, [1.0, 2.0], "ARG"), (op, ["1"], "TYPE"), (op, [True], "TYPE"), (op, [None], "TYPE"),
               (op, [[1.0]], "TYPE")]
for op in ("signal.db10", "signal.db20"):
    ERRORS += [(op, [0.0], "DOMAIN"), (op, [-1.0], "DOMAIN"), (op, [-0.0], "DOMAIN"), (op, [-1e-300], "DOMAIN")]
ERRORS += [("signal.from_db10", [3090.0], "NONFINITE"), ("signal.from_db20", [6200.0], "NONFINITE"),
           ("signal.from_db10", [1e308], "NONFINITE")]


# ==========================================================================
# PROPERTIES (fixed seeds)
# ==========================================================================
def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else ("ERR", v)


def _cl(v):
    return cplx(v) if isinstance(v, list) else None


def _maxdiff(a, b):
    return max((abs(x - y) for x, y in zip(a, b)), default=0.0) if len(a) == len(b) else math.inf


def prop_fft_inverse(run):
    """ifft(fft(x)) = x and idft(dft(x)) = x within 2 x the transform bound; rfft equals the
    first n/2 + 1 bins of fft exactly; fft of real input is Hermitian (X[n-k] = conj X[k])."""
    rng, out = random.Random(12201), []
    for n in (1, 2, 4, 8, 16, 32, 64, 128, 256):
        x = [rng.uniform(-10, 10) for _ in range(n)]
        t = 2 * tol_fwd(x)
        X = _ok(run, "signal.fft", [x])
        xi = _cl(_ok(run, "signal.ifft", [X])) if isinstance(X, list) else None
        if xi is None or _maxdiff(xi, x) > t:
            out.append(f"ifft(fft(x)) n={n}: {None if xi is None else _maxdiff(xi, x)} > {t}")
            continue
        if _ok(run, "signal.rfft", [x]) != X[: n // 2 + 1]:
            out.append(f"rfft != head of fft, n={n}")
        Xc = cplx(X)
        if max(abs(Xc[(n - k) % n] - Xc[k].conjugate()) for k in range(n)) > t:
            out.append(f"Hermitian symmetry n={n}")
    for n in (1, 2, 3, 5, 6):
        x = [rng.uniform(-10, 10) for _ in range(n)]
        X = _ok(run, "signal.dft", [x])
        xi = _cl(_ok(run, "signal.idft", [X])) if isinstance(X, list) else None
        if xi is None or _maxdiff(xi, x) > 2 * tol_fwd(x):
            out.append(f"idft(dft(x)) n={n}")
    return out


def prop_parseval_linearity(run):
    """Parseval: sum power_spectrum(fft x) = n sum x^2 within 2 sqrt(n S) d + n u S (d the
    transform bound); magnitude^2 = power; linearity fft(a x + b y) = a fft x + b fft y; dft = fft
    for small power-of-two n."""
    rng, out = random.Random(12202), []
    for n in (2, 4, 8, 32, 128, 512):
        x = [rng.uniform(-1, 1) for _ in range(n)]
        X = _ok(run, "signal.fft", [x])
        P = _ok(run, "signal.power_spectrum", [X])
        M = _ok(run, "signal.magnitude_spectrum", [X])
        S = float(n * sq(x))
        d = tol_fwd(x)
        if abs(sum(P) - S) > 2 * math.sqrt(n * S) * d + (n + 2) * U * S:
            out.append(f"Parseval n={n}: {sum(P)} vs {S}")
        if max(abs(m * m - p) for m, p in zip(M, P)) > 4 * U * max(P):
            out.append(f"magnitude^2 != power n={n}")
        y = [rng.uniform(-1, 1) for _ in range(n)]
        a, b = rng.uniform(-3, 3), rng.uniform(-3, 3)
        z = [a * u + b * v for u, v in zip(x, y)]
        Z = cplx(_ok(run, "signal.fft", [z]))
        Y = cplx(_ok(run, "signal.fft", [y]))
        comb = [a * p + b * q for p, q in zip(cplx(X), Y)]
        if _maxdiff(Z, comb) > tol_fwd(z) + abs(a) * d + abs(b) * tol_fwd(y) + 4 * U * sum(map(abs, comb)):
            out.append(f"linearity n={n}")
        if n <= 4 and _maxdiff(cplx(_ok(run, "signal.dft", [x])), cplx(X)) > 2 * d:
            out.append(f"dft != fft n={n}")
    return out


def prop_convolution_theorem(run):
    """fft(pad(conv(x, h), N)) = fft(pad x) * fft(pad h) for N >= n + m - 1; correlate(x, y) =
    convolve(x, reverse(y)) exactly and = numpy.correlate(x, y, "full"); convolve is commutative
    exactly (same products, possibly different order: checked within the summation bound)."""
    rng, out = random.Random(12203), []
    for _ in range(12):
        n, m = rng.randint(1, 40), rng.randint(1, 20)
        x = [rng.uniform(-1, 1) for _ in range(n)]
        h = [rng.uniform(-1, 1) for _ in range(m)]
        c = _ok(run, "signal.convolve", [x, h])
        N = 1 << (n + m - 2).bit_length() if n + m > 2 else 1
        C = cplx(_ok(run, "signal.fft", [_ok(run, "signal.pad_zero", [c, N])]))
        XH = [p * q for p, q in zip(cplx(_ok(run, "signal.fft", [x + [0.0] * (N - n)])),
                                    cplx(_ok(run, "signal.fft", [h + [0.0] * (N - m)])))]
        bound = tol_fwd(c) + sum(map(abs, h)) * tol_fwd(x) + sum(map(abs, x)) * tol_fwd(h) \
            + N * tol_conv(x, h) + 4 * U * sum(map(abs, XH))
        if _maxdiff(C, XH) > bound:
            out.append(f"convolution theorem n={n} m={m}: {_maxdiff(C, XH)} > {bound}")
        cr = _ok(run, "signal.correlate", [x, h])
        if cr != _ok(run, "signal.convolve", [x, _ok(run, "signal.reverse", [h])]):
            out.append(f"correlate != convolve(x, reverse y) n={n} m={m}")
        if _maxdiff(cr, list(numpy.correlate(x, h, "full"))) > 2 * tol_conv(x, h):
            out.append(f"correlate != numpy full n={n} m={m}")
        if _maxdiff(_ok(run, "signal.convolve", [h, x]), c) > 2 * tol_conv(x, h):
            out.append(f"convolve not commutative n={n} m={m}")
    return out


def prop_windows(run):
    """Symmetry w[i] = w[n-1-i] within 4u; end points (hann 0, hamming 0.08, blackman 0,
    bartlett 0) within 4u; maximum 1 at the centre of odd windows within 4u; values in
    [-4u, 1 + 4u]; apply_x(s) = s * window_x(len s) exactly."""
    rng, out = random.Random(12204), []
    ends = {"hann": 0.0, "hamming": 0.08, "blackman": 0.0, "bartlett": 0.0}
    for kind in ends:
        for n in (2, 3, 4, 5, 9, 10, 64, 65, 257, 1000, 1001):
            w = _ok(run, f"signal.window_{kind}", [n])
            if not isinstance(w, list) or len(w) != n:
                out.append(f"{kind}({n}): {w}")
                continue
            if max(abs(w[i] - w[n - 1 - i]) for i in range(n)) > 4 * U:
                out.append(f"{kind}({n}) not symmetric")
            if abs(w[0] - ends[kind]) > 4 * U or abs(w[-1] - ends[kind]) > 4 * U:
                out.append(f"{kind}({n}) end points {w[0]} {w[-1]}")
            if n % 2 and abs(w[n // 2] - 1.0) > 4 * U:
                out.append(f"{kind}({n}) centre {w[n // 2]}")
            if min(w) < -4 * U or max(w) > 1 + 4 * U:
                out.append(f"{kind}({n}) out of [0, 1]")
            s = [rng.uniform(-5, 5) for _ in range(n)]
            if _ok(run, f"signal.apply_{kind}", [s]) != [a * b for a, b in zip(s, w)]:
                out.append(f"apply_{kind} != s * window, n={n}")
    return out


def prop_db_round_trips(run):
    """from_db10(db10(r)) = r and from_db20(db20(r)) = r within (4 + ln10 |dB|/10 (/20)) u
    relative; db20(r) = 2 db10(r) within 4u; db10(from_db10(d)) = d within 4u |d| + 8u;
    db10(r^-1) = -db10(r)."""
    rng, out = random.Random(12205), []
    for _ in range(40):
        r = 10 ** rng.uniform(-200, 200)
        d10, d20 = _ok(run, "signal.db10", [r]), _ok(run, "signal.db20", [r])
        b10 = _ok(run, "signal.from_db10", [d10])
        b20 = _ok(run, "signal.from_db20", [d20])
        if abs(b10 - r) > (6 + LN10 * abs(d10) / 10) * U * r or abs(b20 - r) > (6 + LN10 * abs(d20) / 20) * U * r:
            out.append(f"round trip {r}: {b10} {b20}")
        if abs(d20 - 2 * d10) > 8 * U * abs(d20) + 8 * U:
            out.append(f"db20 != 2 db10 at {r}")
        if abs(_ok(run, "signal.db10", [1 / r]) + d10) > 8 * U * abs(d10) + 8 * U:
            out.append(f"db10(1/r) != -db10(r) at {r}")
        d = rng.uniform(-300, 300)
        back = _ok(run, "signal.db10", [_ok(run, "signal.from_db10", [d])])
        if abs(back - d) > 8 * U * abs(d) + 8 * U:
            out.append(f"db10(from_db10({d})) = {back}")
    return out


def prop_scalar_laws(run):
    """energy = n power; crest_factor >= 1 and = max|x| / sqrt(power); snr(s, s) = 0;
    snr(k s, s) = 20 log10 |k|; snr(s, n) = db10(power s / power n); normalize_peak has peak
    exactly 1 and equals x / max|x|; mean of a constant is that constant; zcr_rate =
    zero_crossings / (n - 1); zero_crossings matches the sign-change count on data without zeros."""
    rng, out = random.Random(12206), []
    for _ in range(25):
        n = rng.randint(1, 300)
        x = [rng.uniform(-1e3, 1e3) for _ in range(n)]
        e, p = _ok(run, "signal.energy", [x]), _ok(run, "signal.power", [x])
        if abs(e - n * p) > 2 * (n + 2) * U * e:
            out.append(f"energy != n power, n={n}")
        cf = _ok(run, "signal.crest_factor", [x])
        if cf < 1 - (n + 4) * U or abs(cf - max(map(abs, x)) / math.sqrt(p)) > (n + 6) * U * cf:
            out.append(f"crest factor n={n}: {cf}")
        if _ok(run, "signal.snr", [x, x]) != 0.0:
            out.append(f"snr(s, s) != 0, n={n}")
        k = rng.choice((2.0, 10.0, 0.5, 1e3))
        s2 = _ok(run, "signal.snr", [[k * v for v in x], x])
        if abs(s2 - 20 * math.log10(k)) > 4 * U * 60 + 10 / LN10 * (2 * n + 2) * U:
            out.append(f"snr(k s, s) n={n} k={k}: {s2}")
        y = [rng.uniform(-1, 1) for _ in range(n)]
        s3 = _ok(run, "signal.snr", [x, y])
        q = _ok(run, "signal.db10", [_ok(run, "signal.power", [x]) / _ok(run, "signal.power", [y])])
        if abs(s3 - q) > 8 * U * abs(q) + 10 / LN10 * (2 * n + 4) * U:
            out.append(f"snr != db10(power ratio) n={n}")
        z = _ok(run, "signal.normalize_peak", [x])
        pk = max(map(abs, x))
        if max(map(abs, z)) != 1.0 or z != [v / pk for v in x]:
            out.append(f"normalize_peak n={n}")
        c = rng.uniform(-1e6, 1e6)
        if abs(_ok(run, "signal.mean", [[c] * n]) - c) > (n + 2) * U * abs(c):
            out.append(f"mean of constant n={n}")
        zc = _ok(run, "signal.zero_crossings", [x])
        if zc != ref_crossings(x):
            out.append(f"zero_crossings n={n}: {zc} vs {ref_crossings(x)}")
        if n >= 2 and _ok(run, "signal.zcr_rate", [x]) != zc / (n - 1):
            out.append(f"zcr_rate != crossings / (n - 1), n={n}")
    return out


def prop_sequence_ops(run):
    """reverse twice is the identity; rectify = |x|; clip stays within [lo, hi] and is the identity
    inside; decimate = x[::f]; pad_zero keeps the prefix; diff of a cumulative sum of integers
    recovers them; moving_avg with w = n is the mean; ema with alpha = 1 copies; resample_linear
    keeps the first sample exactly and the last within u |x|max, and resampling to len(x) returns x."""
    rng, out = random.Random(12207), []
    for _ in range(20):
        n = rng.randint(1, 60)
        x = [rng.uniform(-100, 100) for _ in range(n)]
        if _ok(run, "signal.reverse", [_ok(run, "signal.reverse", [x])]) != x:
            out.append(f"reverse twice n={n}")
        if _ok(run, "signal.rectify", [x]) != [abs(v) for v in x]:
            out.append(f"rectify n={n}")
        lo, hi = sorted((rng.uniform(-100, 100), rng.uniform(-100, 100)))
        cl = _ok(run, "signal.clip", [x, lo, hi])
        if any(not (lo <= c <= hi) or (lo <= v <= hi and c != v) for c, v in zip(cl, x)):
            out.append(f"clip n={n}")
        f = rng.randint(1, 7)
        if _ok(run, "signal.decimate", [x, f]) != x[::f]:
            out.append(f"decimate n={n} f={f}")
        m = n + rng.randint(0, 10)
        if _ok(run, "signal.pad_zero", [x, m]) != x + [0.0] * (m - n):
            out.append(f"pad_zero n={n} m={m}")
        ints = [rng.randint(-1000, 1000) for _ in range(n)]
        cum = [float(sum(ints[: i + 1])) for i in range(n)]
        if _ok(run, "signal.diff", [cum]) != [float(v) for v in ints[1:]]:
            out.append(f"diff of cumsum n={n}")
        ma = _ok(run, "signal.moving_avg", [x, n])
        if len(ma) != 1 or abs(ma[0] - float(sum(Fr(v) for v in x) / n)) > (n + 1) * U * 100:
            out.append(f"moving_avg(w=n) n={n}")
        if _ok(run, "signal.ema", [x, 1.0]) != x:
            out.append(f"ema alpha=1 n={n}")
        k = rng.randint(2, 200)
        if (k - 1) * ((n - 1) / (k - 1)) > n - 1:
            continue  # last position rounds past the end: INTERNAL, see KNOWN_DEFECTS
        r = _ok(run, "signal.resample_linear", [x, k])
        if not isinstance(r, list) or len(r) != k or r[0] != x[0] or abs(r[-1] - x[-1]) > U * 100:
            out.append(f"resample_linear end points n={n} k={k}: {r if not isinstance(r, list) else (r[0], r[-1])}")
        if n >= 2 and _maxdiff(_ok(run, "signal.resample_linear", [x, n]), x) > 4 * U * 100:
            out.append(f"resample_linear to len(x) n={n}")
    return out


PROPERTIES = [prop_fft_inverse, prop_parseval_linearity, prop_convolution_theorem, prop_windows,
              prop_db_round_trips, prop_scalar_laws, prop_sequence_ops]

# ===========================================================================
# KNOWN_DEFECTS: (op, args, (kind, engine value), correct value, explanation)
# A correct value of ("err", code) means the engine should have refused.
# Not run by verify_themes.py.
# ===========================================================================

def _imp_bin(n, j, k, sign=-1, scale=1):
    """Exact bin k of the (inverse when sign = +1, scaled by 1/scale) DFT of an impulse at j."""
    a = mpmath.mpf(2 * ((k * j) % n)) / n
    return [float(mpmath.cospi(a) / scale), float(sign * mpmath.sinpi(a) / scale)]


_P8 = [[0.0, 0.0]] * 7 + [[1.0, 0.0]]
_IMP4096 = [[0.0, 0.0], [1.0, 0.0]] + [[0.0, 0.0]] * 4094

# Found by this file, fixed in v2.12 and now checked by verify/themes/signals_fixes.py.
FIXED_IN_V2_12 = [
    # --- transform accuracy ----------------------------------------------------------------------------
    ("signal.dft", [impulse(8, 7)],
     ("ok", [[1.0, 0.0], [0.7071067811865474, 0.7071067811865477], [-4.286263797015736e-16, 1.0],
             [-0.7071067811865474, 0.7071067811865477], [-1.0, -8.572527594031472e-16],
             [-0.7071067811865461, -0.7071067811865489], [-4.904777002955296e-16, -1.0],
             [0.7071067811865505, -0.7071067811865446]]),
     [_imp_bin(8, 7, k) for k in range(8)],
     "advanced_signal.rs dft: the angle is sign * TAU * (k*t) as f64 / n with k*t up to (n-1)^2, NOT reduced "
     "mod n first, so the absolute angle error is ~ulp(2 pi k t / n) (here 2 pi 49/8 = 38.5, ulp 7e-15) instead "
     "of ~ulp(2 pi). Max error 4.2e-15 at bin 7, bound 4 u ||x||_1 log2 n = 2.7e-15 (1.6x). Fix: "
     "ang = TAU * ((k*t) % n) as f64 / n (a reduced naive DFT measures ~0.06 of the bound at n = 256 and 1000)."),
    ("signal.dft", [impulse(2048, 2047)],
     ("ok", {"bin": 1882, "value": [0.873094978418958, -0.48755016014723984]}),
     {"bin": 1882, "value": _imp_bin(2048, 2047, 1882)},
     "Same unreduced angle at the largest size: error 1.37e-12 at bin 1882, 140x the bound 9.8e-15 (random "
     "data: 6x at n = 256, 9.7x at n = 1000, 9.5x at n = 2048)."),
    ("signal.idft", [_P8],
     ("ok", [[0.125, 0.0], [0.08838834764831842, -0.08838834764831846], [-5.35782974626967e-17, -0.125],
             [-0.08838834764831842, -0.08838834764831846], [-0.125, 1.071565949253934e-16],
             [-0.08838834764831827, 0.08838834764831861], [-6.13097125369412e-17, 0.125],
             [0.08838834764831881, 0.08838834764831807]]),
     [_imp_bin(8, 7, t, 1, 8) for t in range(8)],
     "idft shares dft(): same unreduced angle. Error 5.2e-16 vs the inverse bound 4 u (||X||_1/n) log2 n = "
     "3.3e-16."),
    ("signal.fft", [impulse(4096, 1)],
     ("ok", {"bin": 2041, "value": [-0.999942349675957, -0.010737659167263693]}),
     {"bin": 2041, "value": _imp_bin(4096, 1, 2041)},
     "advanced_signal.rs fft_inplace: twiddles generated by repeated multiplication w = w * w_len over len/2 "
     "steps, so the twiddle error grows linearly (~(len/2) u) instead of staying at a few u. Error 6.7e-14 at "
     "bin 2041, 6.3x the bound 4 u log2 n = 1.07e-14; n = 1024 gives 1.8e-14 (2x, bin 508); n <= 256 stays "
     "inside. Random data averages it out (0.8x at 4096), an impulse does not. Fix: w = cis(sign TAU j / len) "
     "per j (or a precomputed table of cos/sin)."),
    ("signal.rfft", [impulse(4096, 1)],
     ("ok", {"bin": 2041, "value": [-0.999942349675957, -0.010737659167263693]}),
     {"bin": 2041, "value": _imp_bin(4096, 1, 2041)},
     "rfft is the fft truncated: same twiddle recursion error."),
    ("signal.ifft", [_IMP4096],
     ("ok", {"index": 2041, "value": [-0.00024412655021385668, 2.6214988201327374e-06]}),
     {"index": 2041, "value": _imp_bin(4096, 1, 2041, 1, 4096)},
     "ifft shares fft_inplace: error 1.6e-17 at t = 2041 vs the inverse bound 4 u log2 n / n = 2.6e-18 (6.3x)."),
    ("signal.ifft", [[[1e308, 0.0], [1e308, 0.0]]], ("err", "NONFINITE"), [[1e308, 0.0], [0.0, 0.0]],
     "fft_inplace scales by 1/n AFTER the butterflies: u + v = 2e308 overflows to inf before / 2. The inverse "
     "of [1e308, 1e308] is [1e308, 0]. Fix: scale the input (or each stage by 1/2) before summing."),
    ("signal.idft", [[[1e308, 0.0], [1e308, 0.0]]], ("err", "NONFINITE"), [[1e308, 0.0], [0.0, 0.0]],
     "dft(): the sum s overflows before s / n; same fix."),
    # --- running sums and non-finite results ------------------------------------------------------------
    ("signal.moving_avg", [[1e16, 1.0, 1.0, 1.0], 2], ("ok", [5e15, 0.0, 0.0]), [5e15, 1.0, 1.0],
     "signal.rs moving_avg keeps a running sum s += x[i] - x[i-w]; once a large sample leaves the window its "
     "rounding stays in s (1e16 + 1 rounds to 1e16, then 1 - 1e16 cancels it to 0), so every later average is "
     "wrong, here by 100 %. Random data drifts slowly (3.6 u at n = 3000, w = 7). Fix: re-sum each window "
     "(O(n w), w <= n) or use a compensated running sum."),
    ("signal.moving_avg", [[1e16, 1.0, 1.0], 1], ("ok", [1e16, 0.0, 0.0]), [1e16, 1.0, 1.0],
     "Same cancellation with w = 1, where the average is the sample itself."),
    ("signal.moving_avg", [[1e308, 1e308], 2], ("ok", [None]), [1e308],
     "The window sum overflows (2e308) before / w and moving_avg never checks finiteness, so json!(inf) "
     "serialises as null inside a successful result. True average 1e308. Fix: sum / w per term (or scale), "
     "and NONFINITE for a non-finite output as convolve does."),
    ("signal.diff", [[1e308, -1e308]], ("ok", [None]), ("err", "NONFINITE"),
     "signal.rs diff: -2e308 overflows; the result is not checked, so the engine returns null in an 'ok' "
     "array. The true difference is not representable: NONFINITE (as signal.energy and convolve answer)."),
    ("signal.resample_linear", [[-1e308, 1e308], 3], ("ok", [-1e308, None, 1e308]), [-1e308, 0.0, 1e308],
     "x[lo] + (x[hi] - x[lo]) * t: the difference overflows to inf and inf * t gives inf (or NaN at t = 0), "
     "emitted as null. Midpoint is 0. Fix: (1 - t) x[lo] + t x[hi], check finiteness."),
    ("signal.resample_linear", [[0.0, 1.0, 2.0, 3.0], 188], ("err", "INTERNAL"), ref_resample([0.0, 1.0, 2.0, 3.0], 188),
     "advanced_signal.rs resample: scale = (len-1)/(n-1) is rounded and the last position p = (n-1) * scale "
     "rounds ABOVE len-1 (187 * (3/187) > 3), so hi = ceil(p) = len indexes past the end: a panic, reported as "
     "INTERNAL. 348 of the (len, n) pairs with len < 60, n < 200 hit it (e.g. (6, 148), (8, 26), (24, 165)). "
     "Fix: p = (i * (len-1)) as f64 / (n-1) as f64, clamp hi to len-1, and emit x[len-1] for i = n-1."),
    ("signal.resample_linear", [[0.0, 1.0], 50], ("ok", {"last": 0.9999999999999999}), {"last": 1.0},
     "The same rounding the other way: (n-1) * (1/49) = 0.9999999999999999 < 1, so the last output is "
     "x[0] + (x[1] - x[0]) * 0.999.. instead of the end point x[1] the operation promises."),
    # --- scalar measures --------------------------------------------------------------------------------
    ("signal.mean", [[1e308, 1e308]], ("err", "NONFINITE"), 1e308,
     "advanced_signal.rs mean: plain sum overflows before / n. stat.mean answers 1e308; signal.mean's summary "
     "('mean (average, DC offset) of signal samples') is the same operation. Fix: delegate to stat.mean."),
    ("signal.mean", [[1e16, 1.0, -1e16]], ("ok", 0.0), float(Fr(1, 3)),
     "Plain recursive summation loses the 1 (1e16 + 1 = 1e16); stat.mean returns 0.3333333333333333 for the "
     "same input. Inconsistent sibling."),
    ("signal.crest_factor", [[1e200, 1e200]], ("ok", 0.0), 1.0,
     "crest(): x*x overflows, rms = inf, peak / inf = 0 is finite and returned: a WRONG value, not an error. "
     "stat.rms([1e200, 1e200]) = 1e200 (scaled). Fix: scale by the peak first: peak / (peak sqrt(mean((x/peak)^2)))."),
    ("signal.crest_factor", [[1e-200, 1e-200]], ("err", "DOMAIN"), 1.0,
     "x*x underflows to 0, rms = 0 and the 'all-zero signal' DOMAIN fires for a non-zero signal. Same fix."),
    ("signal.snr", [[1e-200], [1e-200]], ("err", "DIV0"), 0.0,
     "snr(): noise power 1e-400 underflows to 0 and DIV0 is reported; the ratio of the powers is 1 (0 dB). "
     "Fix: 20 log10(rms_s / rms_n) with scaled RMS, or sum the squares after dividing by the peak."),
    ("signal.snr", [[1e200], [1e199]], ("err", "NONFINITE"), 20.0,
     "Signal power 1e400 overflows to inf; the true SNR is 20 dB. Same fix."),
    ("signal.energy", [[]], ("ok", -0.0), 0.0,
     "signal.rs energy: Iterator::sum of an empty f64 iterator returns -0.0 on the pinned toolchain (-0.0 is "
     "the float sum identity), so the energy of no samples is negative zero. Low severity; power refuses [] with EMPTY, "
     "so the siblings also disagree on whether [] is allowed."),
    # --- error-code consistency -------------------------------------------------------------------------
    ("signal.rfft", [[]], ("err", "SHAPE"), ("err", "EMPTY"),
     "rfft tests is_empty() || !is_power_of_two() together and answers SHAPE; its sibling fft (same input "
     "reader) answers EMPTY for []. Low severity."),
    ("signal.window_hann", [0], ("err", "LIMIT"), [],
     "window(): n == 0 || n > 100,000 share one LIMIT branch. A zero-length window is under every limit; "
     "numpy.hanning(0) and scipy.signal.get_window('hann', 0) return []. DOMAIN would also be acceptable; "
     "LIMIT is not. Same for window_hamming, window_blackman, window_bartlett (all LIMIT for 0)."),
    # --- zero crossings -----------------------------------------------------------------------------------
    ("signal.zero_crossings", [[1.0, 0.0, 1.0]], ("ok", 1), 0,
     "signal.rs zero_crossings counts (a > 0, b <= 0) and (a < 0, b >= 0): a TOUCH of zero is counted as a "
     "crossing although the sign never changes ('count signal zero crossings'; zcr_rate's summary says "
     "'sign changes between adjacent samples'). Fix: carry the last nonzero sign and count changes of it."),
    ("signal.zero_crossings", [[-1.0, 0.0, -1.0]], ("ok", 1), 0, "As above, from below."),
    ("signal.zero_crossings", [[1.0, 0.0, 0.0]], ("ok", 1), 0,
     "A signal that ends at zero after positive samples has no sign change."),
    ("signal.zcr_rate", [[1.0, 0.0, 1.0]], ("ok", 0.5), 0.0,
     "advanced_signal.rs zcr_rate uses the same pair rule (a duplicate of signal.rs's loop)."),
    # --- from_db argument rounding ------------------------------------------------------------------------
    ("signal.from_db10", [3001.0], ("ok", 1.258925411794233e+300), float(mpmath.power(10, mpmath.mpf(3001) / 10)),
     "10f64.powf(dB / 10.0): dB / 10 = 300.1 is rounded (abs error up to ulp(300)/2 = 2.8e-14) and powf "
     "amplifies it by ln 10 * 300: relative error 5.2e-14 = 236 ulps. The input is exact, so the result is "
     "well defined; small |dB| are within 4 ulps. Fix: q = round(dB/10) exactly as an integer when possible, "
     "10^q * 10^((dB - 10 q)/10) (the remainder is computed exactly by fma / Sterbenz)."),
    ("signal.from_db20", [6001.0], ("ok", 1.1220184543019928e+300), float(mpmath.power(10, mpmath.mpf(6001) / 20)),
     "Same for dB / 20 = 300.05: 118 ulps."),
]

# All fixed in v2.12.
KNOWN_DEFECTS = []
