"""Theme v2.12 signals and control: the ten signal.* / control.* operations v2.12 adds.

Independent of src/signal_v2.rs (deliberately not read): every expected value is
computed here from the published definition with mpmath (50+ digits, on the
exact binary value of every input) and rounded once to a double, never copied
from the engine. Where the contract names scipy / numpy, the mpmath reference
is cross-checked against that function at import time (assert), so a case
cannot pass against a reference scipy would disagree with.

Definitions:
- signal.biquad_design(type, fs, f0, Q[, gain_db]) -> {b, a}: R. Bristow-Johnson,
  "Cookbook formulae for audio EQ biquad filter coefficients": w0 = 2 pi f0/fs,
  alpha = sin(w0)/(2Q), A = 10^(gain_db/40); LPF, HPF, BPF (constant 0 dB peak
  gain), notch, APF, peakingEQ, lowShelf, highShelf (shelves with the Q form of
  alpha); all six divided by a0, so a[0] = 1. (1 -+ cos w0) are evaluated as
  2 sin^2(w0/2) / 2 cos^2(w0/2). Cross-checked against scipy.signal.iirpeak /
  iirnotch (same bilinear designs) and the closed-form gain at DC / Nyquist / f0.
- signal.iir_filter(b, a, x): y[n] = (sum_k b_k x[n-k] - sum_{k>=1} a_k y[n-k]) / a_0,
  zero initial state (scipy.signal.lfilter), evaluated in mpmath; checked
  against lfilter at import.
- signal.freq_response(b, a, freqs, fs): H = B(e^{-jw})/A(e^{-jw}), w = 2 pi f/fs,
  magnitude |H|, 20 log10 |H| (null where |H| = 0), phase atan2(Im, Re)
  (scipy.signal.freqz(b, a, worN=freqs, fs=fs)); checked against freqz.
- signal.fir_design: scipy.signal.firwin's window method (sum over bands of
  right sinc(right m) - left sinc(left m), m = n - (N-1)/2, cutoffs / (fs/2),
  times the symmetric window, scaled to unit response at 0 / Nyquist / the
  centre of the first passband) in mpmath; checked against firwin.
- signal.window_kaiser: I0(beta sqrt(1 - (2n/(N-1) - 1)^2)) / I0(beta) (numpy.kaiser).
- control.first_order_step: K (1 - e^(-t/tau)) (evaluated as -K expm1(-t/tau)).
- control.second_order_step: x = wn t; zeta < 1: 1 - e^(-zeta x)(cos(s x) + zeta/s sin(s x)),
  s = sqrt((1 - zeta)(1 + zeta)); zeta = 1: 1 - e^(-x)(1 + x); zeta > 1:
  1 - (r2 e^(-r1 x) - r1 e^(-r2 x))/(r2 - r1), r1 = 1/(zeta + q), r2 = zeta + q,
  q = sqrt(zeta^2 - 1) (the cancellation-free form of the slow pole). Checked
  against scipy.signal.step at import.
- control.second_order_metrics: overshoot 100 exp(-zeta pi / s) (zeta < 1, else 0);
  peak_time pi/(wn s) (null for zeta >= 1); rise_time = first t with y = 0.9 minus
  first t with y = 0.1; settling_time = last t with |y - 1| = 0.02 (null for
  zeta = 0). Crossings by bisection on the exact response in mpmath at a
  precision that resolves the phase (up to 340 digits for zeta = 1e-300).
  Underdamped settling: the extrema of |y - 1| are at x_k = k pi / s with value
  e^(-zeta x_k); the last crossing lies between the last extremum >= 0.02 and
  the following zero of y - 1, where |y - 1| is monotone.
- control.pid_step: exact Fraction arithmetic of the contract formula.
- control.bode(num, den, w): H(jw) = num(jw)/den(jw) (coefficients from the highest
  power), 20 log10 |H|, phase in degrees unwrapped along w exactly as
  numpy.unwrap does it (scipy.signal.bode); checked against scipy.signal.bode.

Tolerances (K = 8):
- biquad_design: K ulps of S = sum |cookbook terms| / |a0| + |v| sum |a0 terms| / |a0|
  + |w0 dv/dw0| (the unavoidable rounding of w0 = 2 pi f0/fs), the largest
  element of each list. Measured: the engine is within 1 ulp of the correctly
  rounded *relative* value even at f0/fs = 1e-8 (no 1 - cos w0 cancellation),
  and within the w0-rounding bound at f0 = 0.499999 fs.
- iir_filter / freq_response / fir_design: the contract names scipy, so the bound
  is the one stated for scipy-equivalence: 1e-12 x the output scale (max |y|,
  max |H|, max |h|); magnitude_db and phase scale it by 1/|H| at the smallest
  non-null magnitude (d dB = 8.69 d|H|/|H|, d phase = d|H|/|H|). Raised only
  where the definition itself cancels, never to fit the engine: iir_filter to
  4 (len a + len b) u G T (G = sum |g_n| of the all-pole impulse response 1/A,
  T = the largest product sum; scipy itself is 3.8e-12 off the exact output for
  the lowpass with poles at 0.9956, as is the engine), fir_design to K u x the
  firwin terms over |scale sum| (a highpass at 0.4999999 fs cancels 1 - c).
- window_kaiser: per element K ulps of |w| + |dw/du| (u = 1 - r^2 whose largest
  term is 1) + |w| x (I0 evaluation), the list held to the largest element
  tolerance; PROPERTY prop_kaiser_tail holds every element to its own tolerance.
- first_order_step / second_order_step: K ulps of the largest term of the
  definition (|K| for K(1 - e^(-x)); 1, e^(-zeta x)|cos|, e^(-zeta x)|zeta/s sin| for
  the step; for zeta >= 2 the terms of the two-exponential form, whose exponents
  do not cancel) plus the propagated rounding of x = wn t, zeta x and s x.
- second_order_metrics: overshoot K ulps of OS (1 + zeta pi/s (1 + 1/(1-zeta^2)));
  peak_time K ulps of tp (1 + 1/(1 - zeta^2)) (the largest term of 1 - zeta^2);
  crossings K ulps of t plus K ulps of the step response's term scale divided
  by |y'(t)| (the time error a response error that size causes).
- pid_step: K ulps of the largest term (|kp e|, |ki| max(|I|, |e dt|), |kd| max(|e|, |prev|)/dt).
- bode: (K + 2 deg) u (Horner condition of num + den) x 20/ln 10 dB and x 180/pi deg,
  plus K ulps of the value.

Errors: ARG wrong count / missing state key / missing gain_db for peaking and
shelves, TYPE wrong JSON type (including a non-integer numtaps / n), DOMAIN,
EMPTY, LIMIT (> 100000 values, numtaps > 10001), NONFINITE (pole on the unit
circle / jw axis at an asked frequency, overflow).

Measured margins (v2.12 candidate binary, largest error / tolerance): biquad
0.13, iir_filter 0.017 (3.8e-12 relative, the same as scipy), freq_response
0.007, fir_design 0.004, window_kaiser 0.69, first_order_step 0, second_order_step
0.06, metrics 0.13, pid 0.13, bode 0.07.

Observations (inside the contract, not defects):
- second_order_step evaluates 1 - (...) directly: within K ulps of the largest
  term 1 as required, but the relative accuracy at small wn t is lost (8e-8 at
  x = 1e-5, 0.0 or +-2.2e-16 at x = 1e-8 where the step is 5e-17; zeta = 2 gives
  -2.2e-16, a negative step response). first_order_step and biquad_design do
  not have this (expm1 and half-angle forms).
- window_kaiser is not exactly symmetric (up to 1.5e-14 relative between
  mirrored elements; numpy.kaiser is exactly symmetric); every element is within
  its own tolerance, and prop_kaiser_tail holds symmetry to that tolerance.

Spec ambiguities (not asserted): iir_filter accepts b / a longer than 10001 taps
(the taps LIMIT is enforced for fir_design numtaps only); fir_design accepts
"boxcar" as an alias of "rectangular"; a number cutoff for bandpass / bandstop
and a 2-element list for lowpass answer ARG (not TYPE / DOMAIN); gain_db = null
answers TYPE (not "absent"); freq_response refuses a[0] = 0 with DOMAIN although
freqz accepts it (the contract states the rule for iir_filter only); an empty x
for iir_filter answers EMPTY (lfilter returns []); magnitude_db is null only at
an exact zero, so a zero at Nyquist ([1, 1] at fs/2) gives -318 dB like scipy;
the 100000-value LIMIT boundary cannot be returned (see KNOWN_DEFECTS).

Defects (KNOWN_DEFECTS at the end, not in CASES / ERRORS; 35 entries, 7 causes):
second_order_metrics answers a silent negative settling_time for zeta <= ~1e-17
and a settling_time 3.5e-8 too late at zeta = 1e-10, and NONFINITE for zeta >=
~1e200 or wn = 1e-300 where all metrics are ordinary doubles; bode overflows /
underflows an |H|^2-type intermediate (NONFINITE at 1e-200 coefficients, silent
null magnitude and -0.0 deg instead of -90 deg at w = 1e160, 3e-8 relative at a
subnormal |D|^2); a 100000-sample iir_filter output hits the server's result
cap (OUT_LIMIT); freq_response answers 318 dB instead of NONFINITE for a pole
at z = -1 asked at fs/2 (as freqz does); negative numtaps / n answer TYPE.
"""
from __future__ import annotations

import math
import random
import warnings
from fractions import Fraction as Fr

import numpy as np
import scipy.signal as ss
from mpmath import mp

mp.dps = 50

K = 8
U = 2.0 ** -53
CASES = []
ERRORS = []


def M(x):
    """Exact value of the double (or rational) as an mpmath number."""
    q = Fr(x)
    return mp.mpf(q.numerator) / q.denominator


def ulps(scale, k=K):
    return k * math.ulp(abs(float(scale)))


def fl(v):
    """Round an mpmath value once to a double (0.0 below the subnormal range)."""
    return float(v)


def add(op, args, want, tol):
    CASES.append((op, list(args), want, tol))


def guards(op, base, numeric_slots, text_slots=(), list_slots=()):
    """ARG for wrong counts, TYPE for each slot given the wrong JSON type."""
    ERRORS.append((op, base[:-1], "ARG"))
    ERRORS.append((op, base + [1.0], "ARG"))
    ERRORS.append((op, [], "ARG"))
    for i in numeric_slots:
        ERRORS.append((op, base[:i] + ["2"] + base[i + 1:], "TYPE"))
        ERRORS.append((op, base[:i] + [[2.0]] + base[i + 1:], "TYPE"))
    for i in text_slots:
        ERRORS.append((op, base[:i] + [1] + base[i + 1:], "TYPE"))
    for i in list_slots:
        ERRORS.append((op, base[:i] + [2.0] + base[i + 1:], "TYPE"))
        ERRORS.append((op, base[:i] + [["2"]] + base[i + 1:], "TYPE"))


# ---------------------------------------------------------- biquad_design ---
def rbj_terms(typ, w0, Q, g):
    """Cookbook coefficients as lists of signed terms (b0, b1, b2, a0, a1, a2)."""
    c, s = mp.cos(w0), mp.sin(w0)
    omc, opc = 2 * mp.sin(w0 / 2) ** 2, 2 * mp.cos(w0 / 2) ** 2       # 1 - cos, 1 + cos
    al = s / (2 * Q)
    A = mp.power(10, g / 40) if g is not None else mp.mpf(1)
    sA = mp.sqrt(A)
    a_std = ([1, al], [-2 * c], [1, -al])
    if typ == "lowpass":
        return ([omc / 2], [omc], [omc / 2]) + a_std
    if typ == "highpass":
        return ([opc / 2], [-opc], [opc / 2]) + a_std
    if typ == "bandpass":
        return ([al], [mp.mpf(0)], [-al]) + a_std
    if typ == "notch":
        return ([mp.mpf(1)], [-2 * c], [mp.mpf(1)]) + a_std
    if typ == "allpass":
        return ([1, -al], [-2 * c], [1, al]) + a_std
    if typ == "peaking":
        return ([1, al * A], [-2 * c], [1, -al * A], [1, al / A], [-2 * c], [1, -al / A])
    if typ == "lowshelf":
        return ([A * A, A, -A * A * c, A * c, 2 * A * sA * al],
                [2 * A * A, -2 * A, -2 * A * A * c, -2 * A * c],
                [A * A, A, -A * A * c, A * c, -2 * A * sA * al],
                [A, 1, A * c, -c, 2 * sA * al],
                [-2 * A, 2, -2 * A * c, -2 * c],
                [A, 1, A * c, -c, -2 * sA * al])
    if typ == "highshelf":
        return ([A * A, A, A * A * c, -A * c, 2 * A * sA * al],
                [-2 * A * A, 2 * A, -2 * A * A * c, -2 * A * c],
                [A * A, A, A * A * c, -A * c, -2 * A * sA * al],
                [A, 1, -A * c, c, 2 * sA * al],
                [2 * A, -2, -2 * A * c, -2 * c],
                [A, 1, -A * c, c, -2 * sA * al])
    raise ValueError(typ)


def rbj(typ, fs, f0, Q, g=None):
    """(b, a, tol_b, tol_a) with b, a as doubles."""
    Qm, gm = M(Q), (M(g) if g is not None else None)
    w0 = 2 * mp.pi * M(f0) / M(fs)

    def norm(w):
        t = rbj_terms(typ, w, Qm, gm)
        a0 = sum(t[3])
        return [sum(x) / a0 for x in t]

    t = rbj_terms(typ, w0, Qm, gm)
    a0 = sum(t[3])
    a0_terms = sum(abs(x) for x in t[3]) / abs(a0)
    vals = norm(w0)
    out, tols = [], []
    for i in range(6):
        v = vals[i]
        dv = mp.diff(lambda w: norm(w)[i], w0)
        S = sum(abs(x) for x in t[i]) / abs(a0) + abs(v) * a0_terms + abs(w0 * dv)
        out.append(fl(v))
        tols.append(ulps(S))
    assert out[3] == 1.0
    return out[:3], out[3:], max(tols[:3]), max(tols[3:])


def biquad(typ, fs, f0, Q, g=None):
    args = [typ, fs, f0, Q] + ([] if g is None else [g])
    b, a, tb, ta = rbj(typ, fs, f0, Q, g)
    add("signal.biquad_design", args, {"b": b}, tb)
    add("signal.biquad_design", args, {"a": a}, ta)
    return b, a


# scipy cross-check: the cookbook filters are the bilinear transforms (prewarped at f0) of the
# analog prototypes (s = s'/W, W = 2 fs tan(w0/2)) 1/(s^2+s/Q+1), s^2/(..), (s/Q)/(..),
# (s^2+1)/(..), (s^2-s/Q+1)/(..), (s^2+s A/Q+1)/(s^2+s/(A Q)+1).
for f0, fs, Q, g in ((60.0, 1000.0, 30.0, 3.0), (1000.0, 48000.0, 0.7, -6.0), (0.2, 1.0, 5.0, 12.0)):
    W = 2 * fs * math.tan(math.pi * f0 / fs)
    A = 10 ** (g / 40)
    den = [1 / W**2, 1 / (Q * W), 1.0]
    for typ, num, d in (("lowpass", [1.0], den), ("highpass", [1 / W**2, 0, 0], den),
                        ("bandpass", [0, 1 / (Q * W), 0], den), ("notch", [1 / W**2, 0, 1.0], den),
                        ("allpass", [1 / W**2, -1 / (Q * W), 1.0], den),
                        ("peaking", [1 / W**2, A / (Q * W), 1.0], [1 / W**2, 1 / (A * Q * W), 1.0])):
        b, a, _, _ = rbj(typ, fs, f0, Q, g if typ == "peaking" else None)
        bs, as_ = ss.bilinear(num, d, fs)
        bs, as_ = bs / as_[0], as_ / as_[0]
        assert np.allclose(b, bs, rtol=1e-10, atol=1e-12) and np.allclose(a, as_, rtol=1e-10, atol=1e-12), typ

for typ in ("lowpass", "highpass", "bandpass", "notch", "allpass"):
    biquad(typ, 48000.0, 1000.0, 0.7071)
    biquad(typ, 44100.0, 12000.0, 2.5)
    biquad(typ, 1.0, 1e-5, 0.7071)             # 1 - cos w0 ~ 2e-9: cancellation in the textbook form
    biquad(typ, 1.0, 1e-8, 0.5)
    biquad(typ, 1.0, 0.25, 1.0)                # cos w0 ~ 0: a1 dominated by the w0 rounding
    biquad(typ, 1.0, 0.499999, 0.7071)         # 1 + cos w0 ~ 2e-11
    biquad(typ, 1000.0, 100.0, 1e-6)           # alpha huge
    biquad(typ, 1000.0, 100.0, 1e6)            # alpha tiny
biquad("lowpass", 1.0, 0.1, 1.0, 6.0)         # gain_db optional (ignored) for the plain types
biquad("notch", 8000.0, 50.0, 0.3, -12.0)
for typ in ("peaking", "lowshelf", "highshelf"):
    for fs, f0, Q, g in ((48000.0, 1000.0, 0.7071, 6.0), (48000.0, 1000.0, 0.7071, -6.0),
                         (44100.0, 15000.0, 3.0, 12.0), (1.0, 1e-5, 0.7071, 3.0),
                         (1.0, 0.25, 1.0, -24.0), (1000.0, 100.0, 2.0, 0.0),
                         (1000.0, 100.0, 1e-3, 1e-10), (1.0, 0.45, 50.0, 120.0),
                         (1000.0, 100.0, 0.5, -300.0)):
        biquad(typ, fs, f0, Q, g)

BQ = "signal.biquad_design"
guards(BQ, ["peaking", 48000.0, 1000.0, 0.7071, 6.0], (1, 2, 3, 4), text_slots=(0,))
ERRORS.extend([
    (BQ, ["lowpass", 48000.0, 1000.0], "ARG"),
    (BQ, ["lowpass", 48000.0, 1000.0, 0.7, 1.0, 2.0], "ARG"),
    (BQ, ["peaking", 48000.0, 1000.0, 0.7071], "ARG"),
    (BQ, ["lowshelf", 48000.0, 1000.0, 0.7071], "ARG"),
    (BQ, ["highshelf", 48000.0, 1000.0, 0.7071], "ARG"),
    (BQ, ["bandreject", 48000.0, 1000.0, 0.7071], "DOMAIN"),
    (BQ, ["", 48000.0, 1000.0, 0.7071], "DOMAIN"),
    (BQ, ["lowpass", 0.0, 1000.0, 0.7071], "DOMAIN"),
    (BQ, ["lowpass", -48000.0, 1000.0, 0.7071], "DOMAIN"),
    (BQ, ["lowpass", 48000.0, 0.0, 0.7071], "DOMAIN"),
    (BQ, ["lowpass", 48000.0, -1000.0, 0.7071], "DOMAIN"),
    (BQ, ["lowpass", 48000.0, 24000.0, 0.7071], "DOMAIN"),
    (BQ, ["lowpass", 48000.0, 30000.0, 0.7071], "DOMAIN"),
    (BQ, ["highshelf", 1.0, 0.5, 0.7071, 3.0], "DOMAIN"),
    (BQ, ["lowpass", 48000.0, 1000.0, 0.0], "DOMAIN"),
    (BQ, ["peaking", 48000.0, 1000.0, -1.0, 3.0], "DOMAIN"),
    (BQ, ["peaking", 48000.0, 1000.0, 0.7071, 1e5], "NONFINITE"),
])


# ------------------------------------------------------------- iir_filter ---
def lfilter_mp(b, a, x):
    bm, am = [M(v) for v in b], [M(v) for v in a]
    a0 = am[0]
    y = []
    for n in range(len(x)):
        acc = mp.mpf(0)
        for k in range(min(len(bm), n + 1)):
            if bm[k]:
                acc += bm[k] * M(x[n - k])
        for k in range(1, min(len(am), n + 1)):
            if am[k]:
                acc -= am[k] * y[n - k]
        y.append(acc / a0)
    return y


def rnd(seed, n, lo=-1.0, hi=1.0):
    r = random.Random(seed)
    return [r.uniform(lo, hi) for _ in range(n)]


def iir(b, a, x, check_scipy=True):
    with mp.workdps(40):
        y = [fl(v) for v in lfilter_mp(b, a, x)]
    scale = max(abs(v) for v in y)
    # Direct-form rounding: each step's local error (a few u of the largest product sum) is fed
    # back through 1/A(z); G = sum |g_n| of the all-pole impulse response bounds the amplification.
    g = ss.lfilter([1.0], a, [1.0] + [0.0] * (min(len(x), 20000) - 1)) * a[0]
    G = float(np.sum(np.abs(g)))
    T = max(sum(abs(c) for c in b) * max(abs(v) for v in x), sum(abs(c) for c in a[1:]) * scale) / abs(a[0])
    t = max(1e-12 * scale, 4 * (len(a) + len(b)) * U * G * T)
    if check_scipy:
        ys = ss.lfilter(b, a, x)
        assert np.max(np.abs(ys - y)) <= t, (b, a, np.max(np.abs(ys - y)), t)
    add("signal.iir_filter", [b, a, x], y, t)
    return y


LP = rbj("lowpass", 48000.0, 1000.0, 0.7071)[:2]
LP_LOW = rbj("lowpass", 1.0, 1e-3, 0.7071)[:2]
HP = rbj("highpass", 1.0, 0.3, 2.0)[:2]
PK = rbj("peaking", 1.0, 0.05, 4.0, 9.0)[:2]
iir([1.0], [1.0], [1.0, -2.5, 3.25, 0.0])                                 # identity
iir([0.25, 0.25, 0.25, 0.25], [1.0], rnd(1, 64))                         # moving average (FIR)
iir([1.0, 0.5], [1.0, -0.3], [1.0, 0.0, 0.0, 0.0, 0.0, 0.0])               # impulse response
iir([0.1], [1.0, -0.9], [1.0] * 200)                                     # leaky integrator step
iir([2.0, 1.0], [4.0, -2.0, 0.5], rnd(2, 50))                            # a[0] != 1 normalisation
iir([1.0, -1.0, 0.5, 0.25, -0.125], [1.0, 0.5], rnd(3, 40))              # b longer than a
iir([0.5], [1.0, -0.5, 0.25, -0.125, 0.0625], rnd(4, 40))                # a longer than b
iir(LP[0], LP[1], [math.sin(2 * math.pi * 3000.0 * n / 48000.0) for n in range(480)])
iir(LP_LOW[0], LP_LOW[1], [1.0] * 3000)                                  # poles near z = 1
iir(HP[0], HP[1], rnd(5, 500, -1e3, 1e3))
iir(PK[0], PK[1], rnd(6, 20000))                                         # long signal
LONG_X = rnd(7, 100000)
iir([0.5, 0.5], [1.0], LONG_X)                                           # at the LIMIT boundary
iir([0.5, -0.5], [1.0, 0.25], rnd(8, 40000))
iir([1e-300], [1.0, -0.5], [1e-10, 0.0, 0.0])
iir([1e150], [1e-150, 0.0], [1e5, -1e5])
iir([1.0], [1.0, -1.0], [1.0, 1.0, 1.0, 1.0])                            # marginally stable

IF = "signal.iir_filter"
guards(IF, [[1.0, 0.5], [1.0, -0.3], [1.0, 2.0]], (), list_slots=(0, 1, 2))
ERRORS.extend([
    (IF, [[1.0], [0.0, 1.0], [1.0, 2.0]], "DOMAIN"),
    (IF, [[1.0], [0.0], [1.0]], "DOMAIN"),
    (IF, [[], [1.0], [1.0]], "EMPTY"),
    (IF, [[1.0], [], [1.0]], "EMPTY"),
    (IF, [[1.0], [1.0], [1.0] * 100001], "LIMIT"),
    (IF, [[1.0], [1.0, -2.0], [1.0] * 1100], "NONFINITE"),               # unstable: 2^n overflows
    (IF, [[1e308, 1e308], [1.0], [1.0, 1.0]], "NONFINITE"),
    (IF, [[1.0], [1e-300, 1.0], [1e300]], "NONFINITE"),
    (IF, [[1.0, True], [1.0], [1.0]], "TYPE"),
])


# ---------------------------------------------------------- freq_response ---
def H_mp(b, a, f, fs):
    w = 2 * mp.pi * M(f) / M(fs)
    z = mp.expj(-w)
    num = sum(M(c) * z ** k for k, c in enumerate(b))
    den = sum(M(c) * z ** k for k, c in enumerate(a))
    return num / den


def freq(b, a, freqs, fs, check_scipy=True):
    hs = [H_mp(b, a, f, fs) for f in freqs]
    mags = [abs(h) for h in hs]
    scale = max(mags)
    nz = [m for m in mags if m != 0]
    tm = 1e-12 * float(scale)
    if not nz:
        tm = 0.0
    worst = float(scale / min(nz)) if nz else 1.0
    mag = [fl(m) for m in mags]
    db = [fl(20 * mp.log10(m)) if m != 0 else None for m in mags]
    ph = [fl(mp.atan2(h.imag, h.real)) for h in hs]
    for h, m in zip(hs, mags):    # keep clear of the atan2 cut and of ill-defined phases
        assert m == 0 or abs(abs(mp.atan2(h.imag, h.real)) - mp.pi) > 1e-6
    if check_scipy:
        _, hsc = ss.freqz(b, a, worN=np.array(freqs, dtype=float), fs=fs)
        assert np.max(np.abs(np.abs(hsc) - mag)) <= tm
    args = [b, a, freqs, fs]
    add("signal.freq_response", args, {"magnitude": mag}, tm)
    add("signal.freq_response", args, {"magnitude_db": db}, 1e-12 * worst * 20 / math.log(10))
    add("signal.freq_response", args, {"phase": ph}, 1e-12 * worst)


freq([1.0, 1.0], [1.0], [0.0, 100.0, 250.0, 400.0], 1000.0)
freq([1.0, -1.0], [1.0], [0.0, 1.0, 250.0, 500.0], 1000.0)                # exact zero at DC -> null
freq([0.0], [1.0], [10.0, 20.0], 100.0)                                  # H = 0 everywhere
freq([1.0, 0.5], [1.0, -0.3], [0.0, 0.1, 0.25, 0.4, 0.5], 1.0)
freq(LP[0], LP[1], [0.0, 10.0, 500.0, 1000.0, 2000.0, 5000.0, 20000.0], 48000.0)
freq(PK[0], PK[1], [0.0, 0.01, 0.04, 0.05, 0.06, 0.2, 0.45], 1.0)
freq(HP[0], HP[1], [1e-6, 0.1, 0.3, 0.4999], 1.0)
freq([0.25, 0.25, 0.25, 0.25], [1.0], [0.0, 1e-9, 0.1, 0.2, 0.3], 1.0)
freq([1.0], [1.0, -1.0], [100.0, 300.0], 1000.0)                         # pole at z = 1, not asked
freq([1.0], [2.0, -1.8, 0.85], [0.0, 0.05, 0.1, 0.3], 1.0)               # a[0] != 1
freq([3.0, 2.0, 1.0], [1.0], [1e-300, 1e-12, 0.123], 1.0)
freq([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0], [1.0, 0.5], [0.0, 0.02, 0.07, 0.11, 0.37], 1.0)
freq([1e-200], [1.0, -0.5], [0.0, 0.25], 1e300)

FR = "signal.freq_response"
guards(FR, [[1.0, 1.0], [1.0], [10.0, 20.0], 100.0], (3,), list_slots=(0, 1, 2))
ERRORS.extend([
    (FR, [[1.0], [1.0], [-1.0], 100.0], "DOMAIN"),
    (FR, [[1.0], [1.0], [50.000000001], 100.0], "DOMAIN"),
    (FR, [[1.0], [1.0], [60.0], 100.0], "DOMAIN"),
    (FR, [[1.0], [1.0], [10.0], 0.0], "DOMAIN"),
    (FR, [[1.0], [1.0], [10.0], -100.0], "DOMAIN"),
    (FR, [[], [1.0], [10.0], 100.0], "EMPTY"),
    (FR, [[1.0], [], [10.0], 100.0], "EMPTY"),
    (FR, [[1.0], [1.0], [], 100.0], "EMPTY"),
    (FR, [[1.0], [1.0], [1.0] * 100001, 100.0], "LIMIT"),
    (FR, [[1.0], [1.0, -1.0], [0.0], 1000.0], "NONFINITE"),              # pole at z = 1, asked at DC
    (FR, [[1.0], [1.0, 1.0], [0.0, 500.0], 1000.0], "NONFINITE"),        # pole at z = -1, Nyquist
    (FR, [[1.0, -1.0], [1.0, -1.0], [0.0], 1000.0], "NONFINITE"),        # 0/0
])


# ------------------------------------------------------------- fir_design ---
PASS_ZERO = {"lowpass": True, "highpass": False, "bandpass": False, "bandstop": True}
SCIPY_WIN = {"hamming": "hamming", "hann": "hann", "blackman": "blackman", "rectangular": "boxcar"}


def window_mp(name, N):
    if N == 1:
        return [mp.mpf(1)]
    out = []
    for n in range(N):
        c1 = mp.cospi(mp.mpf(2 * n) / (N - 1))
        c2 = mp.cospi(mp.mpf(4 * n) / (N - 1))
        if name == "hamming":
            out.append(mp.mpf("0.54") - mp.mpf("0.46") * c1)
        elif name == "hann":
            out.append(mp.mpf("0.5") - mp.mpf("0.5") * c1)
        elif name == "blackman":
            out.append(mp.mpf("0.42") - mp.mpf("0.5") * c1 + mp.mpf("0.08") * c2)
        else:
            out.append(mp.mpf(1))
    return out


def firwin_mp(N, cutoff, fs, window, typ):
    cuts = [M(c) / (M(fs) / 2) for c in (cutoff if isinstance(cutoff, list) else [cutoff])]
    pass_zero = PASS_ZERO[typ]
    pass_nyq = (len(cuts) % 2 == 1) ^ pass_zero
    edges = ([mp.mpf(0)] if pass_zero else []) + cuts + ([mp.mpf(1)] if pass_nyq else [])
    bands = list(zip(edges[0::2], edges[1::2]))
    alpha = mp.mpf(N - 1) / 2

    def sinc(v):
        return mp.mpf(1) if v == 0 else mp.sinpi(v) / (mp.pi * v)

    win = window_mp(window, N)
    h, terms = [], []
    for n in range(N):
        m = n - alpha
        h.append(sum(r * sinc(r * m) - l * sinc(l * m) for l, r in bands) * win[n])
        terms.append(sum(abs(r * sinc(r * m)) + abs(l * sinc(l * m)) for l, r in bands) * abs(win[n]))
    left, right = bands[0]
    sf = mp.mpf(0) if left == 0 else (mp.mpf(1) if right == 1 else (left + right) / 2)
    cs = [mp.cospi((n - alpha) * sf) for n in range(N)]
    s = sum(hn * c for hn, c in zip(h, cs))
    # largest-term scale of a normalised tap: its own band terms, plus the tap times the
    # (cancelling) terms of the scale sum s, all over |s|
    S = (max(terms) + max(abs(v) for v in h) * sum(t * abs(c) for t, c in zip(terms, cs)) / abs(s)) / abs(s)
    return [hn / s for hn in h], S


def fir(N, cutoff, fs, window, typ):
    with mp.workdps(30):
        hm, S = firwin_mp(N, cutoff, fs, window, typ)
        h = [fl(v) for v in hm]
    scale = max(abs(v) for v in h)
    t = max(1e-12 * scale, K * U * float(S))
    hs = ss.firwin(N, cutoff, fs=fs, window=SCIPY_WIN[window], pass_zero=PASS_ZERO[typ], scale=True)
    assert np.max(np.abs(hs - h)) <= t, (N, cutoff, typ, np.max(np.abs(hs - h)))
    add("signal.fir_design", [N, cutoff, fs, window, typ], h, t)


for w in ("hamming", "hann", "blackman", "rectangular"):
    fir(5, 100.0, 1000.0, w, "lowpass")
    fir(31, 3000.0, 48000.0, w, "lowpass")
    fir(32, 0.1, 1.0, w, "lowpass")                       # even, lowpass allowed
    fir(31, 0.35, 1.0, w, "highpass")
    fir(41, [0.1, 0.2], 1.0, w, "bandpass")
    fir(40, [0.1, 0.2], 1.0, w, "bandpass")               # even bandpass allowed
    fir(41, [100.0, 300.0], 1000.0, w, "bandstop")
fir(1, 0.1, 1.0, "hamming", "lowpass")
fir(1, 0.1, 1.0, "hann", "highpass")
fir(1, [0.1, 0.2], 1.0, "blackman", "bandpass")
fir(1, [0.1, 0.2], 1.0, "rectangular", "bandstop")
fir(2, 0.25, 1.0, "rectangular", "lowpass")
fir(3, 1e-6, 1.0, "hamming", "lowpass")
fir(3, 0.4999999, 1.0, "hamming", "highpass")
fir(101, 1e-4, 1.0, "blackman", "lowpass")
fir(1001, 0.05, 1.0, "hamming", "lowpass")
fir(10001, 0.01, 1.0, "hann", "lowpass")                  # at the LIMIT boundary
fir(10001, [0.123, 0.321], 1.0, "blackman", "bandstop")
fir(7, [0.1], 1.0, "hamming", "lowpass")                  # a one-element list is a number for low / high
fir(11, 1e299, 1e300, "hann", "lowpass")

FD = "signal.fir_design"
guards(FD, [31, 0.2, 1.0, "hamming", "lowpass"], (0, 2), text_slots=(3, 4))
ERRORS.extend([
    (FD, [31, "0.2", 1.0, "hamming", "lowpass"], "TYPE"),
    (FD, [5.5, 0.1, 1.0, "hann", "lowpass"], "TYPE"),
    (FD, [0, 0.1, 1.0, "hann", "lowpass"], "DOMAIN"),
    (FD, [-3, 0.1, 1.0, "hann", "lowpass"], "DOMAIN"),
    (FD, [10002, 0.1, 1.0, "hann", "lowpass"], "LIMIT"),
    (FD, [31, 0.1, 1.0, "kaiser", "lowpass"], "DOMAIN"),
    (FD, [31, 0.1, 1.0, "hann", "allpass"], "DOMAIN"),
    (FD, [32, 0.1, 1.0, "hann", "highpass"], "DOMAIN"),
    (FD, [2, 0.1, 1.0, "hann", "highpass"], "DOMAIN"),
    (FD, [32, [0.1, 0.2], 1.0, "hann", "bandstop"], "DOMAIN"),
    (FD, [31, 0.0, 1.0, "hann", "lowpass"], "DOMAIN"),
    (FD, [31, 0.5, 1.0, "hann", "lowpass"], "DOMAIN"),
    (FD, [31, 0.7, 1.0, "hann", "lowpass"], "DOMAIN"),
    (FD, [31, -0.1, 1.0, "hann", "highpass"], "DOMAIN"),
    (FD, [31, [0.2, 0.1], 1.0, "hann", "bandpass"], "DOMAIN"),
    (FD, [31, [0.1, 0.1], 1.0, "hann", "bandpass"], "DOMAIN"),
    (FD, [31, [0.0, 0.1], 1.0, "hann", "bandpass"], "DOMAIN"),
    (FD, [31, [0.1, 0.5], 1.0, "hann", "bandstop"], "DOMAIN"),
    (FD, [31, 0.1, 0.0, "hann", "lowpass"], "DOMAIN"),
    (FD, [31, 0.1, -1.0, "hann", "lowpass"], "DOMAIN"),
])


# ----------------------------------------------------------- window_kaiser ---
def kaiser_mp(N, beta):
    """(values, per-element tolerances)."""
    if N == 1:
        return [1.0], [0.0]
    b = M(beta)
    i0b = mp.besseli(0, b)
    vals, tols = [None] * N, [None] * N
    for n in range((N + 1) // 2):
        r = mp.mpf(2 * n) / (N - 1) - 1
        u = 1 - r * r
        x = b * mp.sqrt(u)
        w = mp.besseli(0, x) / i0b
        dwdu = mp.besseli(1, x) / i0b * b / (2 * mp.sqrt(u)) if u else mp.mpf(0)
        # u's largest term is 1 (abs error ~ulp(1)); the two I0 evaluations a few ulps of w, and the
        # relative error of x = beta sqrt(u) moves w by x I1(x)/I0(beta)
        S = abs(w) * 2 + abs(dwdu) + abs(x * mp.besseli(1, x) / i0b)
        vals[n] = vals[N - 1 - n] = fl(w)
        tols[n] = tols[N - 1 - n] = ulps(S)
    return vals, tols


KAISER_PER_ELEMENT = []


def kaiser(N, beta, check_numpy=True):
    with mp.workdps(30):
        w, t = kaiser_mp(N, beta)
    if check_numpy:
        wn = np.kaiser(N, beta)
        assert np.max(np.abs(wn - w)) <= max(t) + 1e-15, (N, beta, np.max(np.abs(wn - w)), max(t))
    add("signal.window_kaiser", [N, beta], w, max(t))
    KAISER_PER_ELEMENT.append((N, beta, w, t))


for N, beta in ((1, 0.0), (1, 8.6), (2, 5.0), (5, 3.0), (5, 0.0), (6, 3.0), (11, 1e-8), (16, 6.0),
                (51, 8.6), (64, 14.0), (101, 50.0), (33, 700.0), (2, 700.0), (1001, 0.5),
                (4001, 12.0), (7, 1e-300)):
    kaiser(N, beta)

WK = "signal.window_kaiser"
guards(WK, [16, 6.0], (0, 1))
ERRORS.extend([
    (WK, [5.5, 1.0], "TYPE"),
    (WK, [True, 1.0], "TYPE"),
    (WK, [0, 1.0], "DOMAIN"),
    (WK, [-5, 1.0], "DOMAIN"),
    (WK, [5, -1e-300], "DOMAIN"),
    (WK, [5, -1.0], "DOMAIN"),
    (WK, [5, 700.0000001], "DOMAIN"),
    (WK, [5, 1e300], "DOMAIN"),
    (WK, [100001, 1.0], "LIMIT"),
])


# ------------------------------------------------------- first_order_step ---
FO = "control.first_order_step"


def first(Kg, tau, t):
    x = M(t) / M(tau)
    y = -M(Kg) * mp.expm1(-x)
    S = abs(M(Kg)) * (1 + x * mp.exp(-x))
    add(FO, [Kg, tau, t], fl(y), ulps(S))


for args in ((1.0, 1.0, 1.0), (2.0, 1.0, 1.0), (5.0, 0.01, 0.003), (-3.0, 2.0, 7.0), (1.0, 1.0, 0.0),
             (1.0, 1.0, 1e-10), (1.0, 1.0, 1e-300), (2.5, 1e-300, 1e-300), (1.0, 1.0, 40.0),
             (1.0, 1.0, 1e300), (1e308, 1e-300, 1.0), (0.0, 1.0, 1.0), (1e-300, 3.0, 2.0),
             (12.0, 0.47, 0.4699999999999999), (1.0, 1e300, 1.0)):
    first(*args)
guards(FO, [1.0, 1.0, 1.0], (0, 1, 2))
ERRORS.extend([(FO, [1.0, 0.0, 1.0], "DOMAIN"), (FO, [1.0, -1.0, 1.0], "DOMAIN"),
               (FO, [1.0, 1.0, -1e-300], "DOMAIN"), (FO, [1.0, 1.0, -1.0], "DOMAIN")])


# ------------------------------------------------------ second_order_step ---
def step_parts(z, x):
    """(y, term scale S, dy/dx) for the dimensionless step response y(x), x = wn t."""
    if z < 1:
        s = mp.sqrt((1 - z) * (1 + z))
        g = mp.exp(-z * x)
        c, sn = mp.cos(s * x), mp.sin(s * x)
        d = z / s * sn
        y = 1 - g * (c + d)
        S = 1 + g * (abs(c) + abs(d)) * (1 + abs(z * x)) + g * (abs(s * x * sn) + abs(z * x * c))
        dy = g * sn / s
        return y, S, dy
    if z == 1:
        g = mp.exp(-x)
        y = -mp.expm1(-x) - x * g
        S = 1 + g * (1 + 2 * x + x * x)
        return y, S, x * g
    q = mp.sqrt((z - 1) * (z + 1))
    r1, r2 = 1 / (z + q), z + q
    e1, e2 = mp.exp(-r1 * x), mp.exp(-r2 * x)
    y = 1 - (r2 * e1 - r1 * e2) / (r2 - r1)
    if z < 2:       # terms of the cosh / sinh form (no cancellation near zeta = 1)
        ch, sh = (e1 + e2) / 2, z / q * (e1 - e2) / 2
        S = 1 + (abs(ch) + abs(sh)) * (1 + abs(z * x)) + abs(q * x) * (abs(e1 - e2) / 2 + abs(z / q * ch))
    else:           # terms of the two-exponential form (no cancellation of zeta x against q x)
        S = 1 + (r2 * e1 * (1 + r1 * x) + r1 * e2 * (1 + r2 * x)) / (r2 - r1)
    dy = (e1 - e2) / (2 * q)
    return y, S, dy


def step_y(z, x):
    return step_parts(z, x)[0]


SO = "control.second_order_step"


def second(z, wn, t):
    zm, x = M(z), M(wn) * M(t)
    with mp.workdps(max(60, int(mp.log10(x + 1)) + 40) if x > 0 else 60):
        y, S, dy = step_parts(zm, x)
        S = S + abs(x * dy)
        add(SO, [z, wn, t], fl(y), ulps(S))


ZETAS = (0.0, 0.001, 0.3, 0.5, 0.7071, 0.999999, 1.0, 1.000001, 2.0, 1000.0)
for z in ZETAS:
    for wn, t in ((1.0, 0.0), (1.0, 0.5), (1.0, 2.0), (10.0, 0.7), (2 * math.pi, 3.3), (1.0, 50.0),
                  (1e-6, 1e6), (1e6, 1e-6), (0.5, 4000.0), (3.0, 1e-5)):
        second(z, wn, t)
for args in ((0.0, 1.0, 1e300), (0.0, 1.0, 1e6), (0.001, 1.0, 1e6), (0.3, 1.0, 1e300), (2.0, 1e300, 1e-300),
             (1000.0, 1.0, 1e5), (1e8, 1.0, 1e3), (1e-300, 1.0, 3.0), (1.0, 1e300, 1e-301),
             (0.9999999999999999, 1.0, 2.0), (1.0000000000000002, 1.0, 2.0), (0.3, 1e-300, 1e300)):
    second(*args)
guards(SO, [0.5, 1.0, 1.0], (0, 1, 2))
ERRORS.extend([(SO, [-0.1, 1.0, 1.0], "DOMAIN"), (SO, [-1e-300, 1.0, 1.0], "DOMAIN"),
               (SO, [0.5, 0.0, 1.0], "DOMAIN"), (SO, [0.5, -1.0, 1.0], "DOMAIN"),
               (SO, [0.5, 1.0, -1.0], "DOMAIN")])


# --------------------------------------------------- second_order_metrics ---
def bisect(f, lo, hi, iters=None):
    flo = f(lo)
    for _ in range(iters or (mp.prec + 20)):
        mid = (lo + hi) / 2
        if mid == lo or mid == hi:
            break
        fm = f(mid)
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return (lo + hi) / 2


def bracket_up(f, lo=mp.mpf(1)):
    """Smallest power-of-two multiple with f > 0 (f increasing from negative)."""
    hi = lo
    while f(hi) <= 0:
        hi *= 2
    return hi


def crossing_tol(z, x, wn):
    _, S, dy = step_parts(z, x)
    t = x / wn
    return ulps(t) + float(K * U * 2 * S / (abs(dy) * wn))


def metrics_ref(z, wn):
    zm, wm = M(z), M(wn)
    out, tol = {}, {}
    if zm < 1:
        s = mp.sqrt((1 - zm) * (1 + zm))
        E = zm * mp.pi / s
        os_ = 100 * mp.exp(-E)
        out["overshoot_pct"] = os_
        tol["overshoot_pct"] = ulps(os_ * (1 + E * (1 + 1 / (1 - zm * zm))))
        tp = mp.pi / (wm * s)
        out["peak_time"] = tp
        tol["peak_time"] = ulps(tp * (1 + 1 / (1 - zm * zm)))
        x_hi = mp.pi / s
    else:
        out["overshoot_pct"] = mp.mpf(0)
        tol["overshoot_pct"] = 0.0
        out["peak_time"] = None
        tol["peak_time"] = 0.0
        x_hi = bracket_up(lambda x: step_y(zm, x) - mp.mpf("0.9"))
    x10 = bisect(lambda x: step_y(zm, x) - mp.mpf("0.1"), mp.mpf(0), x_hi)
    x90 = bisect(lambda x: step_y(zm, x) - mp.mpf("0.9"), mp.mpf(0), x_hi)
    out["rise_time"] = (x90 - x10) / wm
    tol["rise_time"] = ulps((x90 - x10) / wm) + crossing_tol(zm, x10, wm) + crossing_tol(zm, x90, wm)
    if zm == 0:
        out["settling_time"], tol["settling_time"] = None, 0.0
    elif zm < 1:
        with mp.workdps(max(mp.dps, int(mp.log10(4 / zm)) + 40)):
            s = mp.sqrt((1 - zm) * (1 + zm))
            Kp = int(mp.floor(s * mp.log(50) / (zm * mp.pi)))
            xk = Kp * mp.pi / s
            phi = mp.acos(zm)
            xz = ((Kp + 1) * mp.pi - phi) / s
            sign = 1 if Kp % 2 == 0 else -1
            xs = bisect(lambda x: sign * mp.exp(-zm * x) * mp.sin(s * x + phi) / s - mp.mpf("0.02"), xk, xz)
            assert mp.exp(-zm * xk) >= mp.mpf("0.02") > mp.exp(-zm * (Kp + 1) * mp.pi / s)
            out["settling_time"] = xs / wm
            tol["settling_time"] = crossing_tol(zm, xs, wm)
    else:
        xh = bracket_up(lambda x: step_y(zm, x) - mp.mpf("0.98"))
        xs = bisect(lambda x: step_y(zm, x) - mp.mpf("0.98"), mp.mpf(0), xh)
        out["settling_time"] = xs / wm
        tol["settling_time"] = crossing_tol(zm, xs, wm)
    return out, tol


SM = "control.second_order_metrics"
METRICS = {}


def metrics(z, wn):
    out, tol = metrics_ref(z, wn)
    METRICS[(z, wn)] = out
    for key in ("overshoot_pct", "peak_time", "rise_time", "settling_time"):
        v = out[key]
        add(SM, [z, wn], {key: None if v is None else fl(v)}, tol[key])


for z in ZETAS + (0.1, 0.6, 0.9, 0.99, 1e-300, 1e8, 0.9999999999999999, 1.0000000000000002):
    for wn in (1.0, 2 * math.pi * 50.0):
        metrics(z, wn)
for z, wn in ((0.5, 1e-300), (0.5, 1e300), (1.0, 1e-300), (2.0, 1e300), (1e300, 1.0), (0.05, 3.0),
              (1e-6, 1.0), (1e-10, 1.0), (1e-17, 1.0), (1e10, 1.0), (1e150, 1.0), (1e200, 1.0), (0.5, 1e-250)):
    metrics(z, wn)

# scipy cross-check of the step response and the metrics' crossings
for z in (0.0, 0.3, 0.7071, 1.0, 2.0):
    tt = np.linspace(0, 20, 401)
    _, ys = ss.step(([1.0], [1.0, 2 * z, 1.0]), T=tt)
    ym = np.array([float(step_y(M(z), M(float(t)))) for t in tt])
    assert np.max(np.abs(ys - ym)) < 1e-9, z
for (z, wn), out in METRICS.items():
    if out["peak_time"] is not None and 1e-3 < float(out["peak_time"]) < 1e3:
        assert abs(float(step_y(M(z), M(wn) * out["peak_time"])) - (1 + float(out["overshoot_pct"]) / 100)) < 1e-12

guards(SM, [0.5, 1.0], (0, 1))
ERRORS.extend([(SM, [-0.5, 1.0], "DOMAIN"), (SM, [-1e-300, 1.0], "DOMAIN"),
               (SM, [0.5, 0.0], "DOMAIN"), (SM, [0.5, -2.0], "DOMAIN")])


# --------------------------------------------------------------- pid_step ---
PS = "control.pid_step"


def pid(kp, ki, kd, dt, e, state):
    kp_, ki_, kd_, dt_, e_ = (Fr(v) for v in (kp, ki, kd, dt, e))
    if state is None:
        I, prev, dterm = Fr(0), e_, False
    else:
        I, prev, dterm = Fr(state["integral"]), Fr(state["prev_error"]), True
    In = I + e_ * dt_
    out = kp_ * e_ + ki_ * In + (kd_ * (e_ - prev) / dt_ if dterm else 0)
    S_I = max(abs(I), abs(e_ * dt_))
    S_o = max(abs(kp_ * e_), abs(ki_) * S_I, abs(kd_) * max(abs(e_), abs(prev)) / dt_ if dterm else 0)
    args = [kp, ki, kd, dt, e, state]
    add(PS, args, {"output": float(out)}, ulps(float(S_o)))
    add(PS, args, {"state": {"integral": float(In), "prev_error": float(e)}}, ulps(float(S_I)))


pid(1.0, 2.0, 3.0, 0.1, 1.0, None)
pid(1.0, 2.0, 3.0, 0.1, 1.0, {"integral": 1.0, "prev_error": 0.5})
pid(2.5, 0.0, 0.0, 0.01, -4.0, {"integral": 100.0, "prev_error": 7.0})
pid(0.0, 0.0, 1.0, 1e-3, 0.25, {"integral": 0.0, "prev_error": 0.25})
pid(0.6, 1.2, 0.075, 0.02, 0.3, {"integral": -0.7, "prev_error": 0.31})
pid(1e3, 1e-3, 1e-6, 1e-9, 1e-6, {"integral": 1e-12, "prev_error": -1e-6})
pid(1.0, 1.0, 1.0, 1e300, 1e-300, None)
pid(1e150, 1e150, 1e150, 1e-150, 1e-150, {"integral": 1e-150, "prev_error": 0.0})
pid(-1.0, -2.0, -3.0, 0.5, 2.0, {"integral": 3.0, "prev_error": -2.0})
pid(1.0, 1.0, 1.0, 0.1, 0.1, {"integral": 0.1, "prev_error": 0.1, "note": "ignored"})
pid(3.0, 0.5, 0.25, 0.001, 1e10, None)
guards(PS, [1.0, 2.0, 3.0, 0.1, 1.0, None], (0, 1, 2, 3, 4))
ERRORS.extend([
    (PS, [1.0, 2.0, 3.0, 0.1, 1.0], "ARG"),
    (PS, [1.0, 2.0, 3.0, 0.1, 1.0, {"integral": 1.0}], "ARG"),
    (PS, [1.0, 2.0, 3.0, 0.1, 1.0, {"prev_error": 1.0}], "ARG"),
    (PS, [1.0, 2.0, 3.0, 0.1, 1.0, {}], "ARG"),
    (PS, [1.0, 2.0, 3.0, 0.1, 1.0, 5.0], "TYPE"),
    (PS, [1.0, 2.0, 3.0, 0.1, 1.0, "state"], "TYPE"),
    (PS, [1.0, 2.0, 3.0, 0.1, 1.0, [1.0, 0.5]], "TYPE"),
    (PS, [1.0, 2.0, 3.0, 0.1, 1.0, {"integral": "1", "prev_error": 0.5}], "TYPE"),
    (PS, [1.0, 2.0, 3.0, 0.1, 1.0, {"integral": 1.0, "prev_error": [0.5]}], "TYPE"),
    (PS, [1.0, 2.0, 3.0, 0.0, 1.0, None], "DOMAIN"),
    (PS, [1.0, 2.0, 3.0, -0.1, 1.0, None], "DOMAIN"),
    (PS, [1e308, 0.0, 0.0, 1.0, 1e308, None], "NONFINITE"),
])


# ------------------------------------------------------------------- bode ---
BD = "control.bode"


def unwrap_mp(p):
    out = [p[0]]
    corr = mp.mpf(0)
    for i in range(1, len(p)):
        dd = p[i] - p[i - 1]
        ddmod = (dd + mp.pi) % (2 * mp.pi) - mp.pi
        if ddmod == -mp.pi and dd > 0:
            ddmod = mp.pi
        if abs(dd) >= mp.pi:
            corr += ddmod - dd
        out.append(p[i] + corr)
    return out


def bode(num, den, w, check_scipy=True):
    deg = max(len(num), len(den))
    hs, conds = [], []
    for wi in w:
        s = mp.mpc(0, M(wi))
        N = mp.polyval([M(c) for c in num], s)
        D = mp.polyval([M(c) for c in den], s)
        hs.append(N / D)
        cn = sum(abs(M(c)) * M(wi) ** (len(num) - 1 - k) for k, c in enumerate(num)) / abs(N) if N else 0
        cd = sum(abs(M(c)) * M(wi) ** (len(den) - 1 - k) for k, c in enumerate(den)) / abs(D)
        conds.append(cn + cd)
    mags = [abs(h) for h in hs]
    db = [fl(20 * mp.log10(m)) if m else None for m in mags]
    ph = unwrap_mp([mp.atan2(h.imag, h.real) for h in hs])
    deg_ = [fl(p * 180 / mp.pi) for p in ph]
    for h in hs:
        assert abs(abs(mp.atan2(h.imag, h.real)) - mp.pi) > 1e-6 or h.imag == 0
    rel = (K + 2 * deg) * U * float(max(conds))
    t_db = rel * 20 / math.log(10) + max(ulps(v) for v in db if v is not None) if any(db) else rel
    t_ph = rel * 180 / math.pi + max(ulps(v) for v in deg_)
    if check_scipy:
        with warnings.catch_warnings():     # scipy warns on tiny leading coefficients; values are checked
            warnings.simplefilter("ignore")
            _, mdb, mph = ss.bode((num, den), w=np.array(w, dtype=float))
        assert np.max(np.abs(mdb - [v for v in db])) <= max(t_db, 1e-11), (num, den)
        assert np.max(np.abs(mph - deg_)) <= max(t_ph, 1e-11), (num, den, mph, deg_)
    add(BD, [num, den, w], {"magnitude_db": db}, t_db)
    add(BD, [num, den, w], {"phase_deg": deg_}, t_ph)


bode([1.0], [1.0, 1.0], [0.0, 0.01, 0.1, 1.0, 10.0, 100.0])
bode([1.0], [0.5, 1.0], [2.0, 4.0])
bode([1.0], [1.0, 0.0], [0.1, 1.0, 10.0])                                  # integrator
bode([1.0, 0.0], [1.0], [0.5, 1.0, 2.0])                                   # differentiator
bode([1.0], [1.0, 3.0, 3.0, 1.0], [0.01, 0.3, 1.0, 1.7, 3.0, 10.0, 100.0])    # 1/(s+1)^3: phase to -270
bode([1.0], [1.0, 0.2, 1.0], [0.1, 0.5, 0.9, 0.99, 1.01, 1.1, 2.0, 10.0])  # resonant, zeta = 0.1
bode([1.0, -1.0], [1.0, 1.0], [0.0, 0.5, 1.0, 2.0, 50.0])                  # all-pass, non-minimum phase
bode([10.0, 100.0], [1.0, 11.0, 10.0], [0.1, 1.0, 10.0, 1000.0])
bode([0.0, 0.0, 1.0], [0.0, 1.0, 1.0], [1.0, 3.0])                         # leading zeros
bode([1.0], [1.0, 1.0], [1e-300, 1e-8, 1e8, 1e150])
bode([2.0, 0.0, 1.0], [1.0, 0.4, 4.0], [0.0, 0.5, 0.7, 1.5, 2.5, 30.0])    # notch-like zeros at jw/sqrt2
bode([1.0], [1.0, 2.0, 2.0, 1.0, 0.5, 0.1], [0.01, 0.2, 0.5, 0.8, 1.2, 2.0, 5.0, 20.0])
bode([1e-200], [1e-200, 1e-200], [1.0, 2.0])
bode([1e160], [1e160, 1e160], [1.0])
bode([1.0], [1e-160, 1e-160], [1.0])
bode([1e200], [1.0, 1.0], [1.0])
bode([1.0], [1.0, 1.0], [1e160])
bode([1.0], [1.0, 1.0], [1e300])
bode([1.0], [1.0, 0.0, 0.0], [1e-170], check_scipy=False)     # scipy overflows (|H| = 1e340)
bode([1.0], [1.0, 1.0], [float(i) * 0.01 for i in range(1, 2001)])
guards(BD, [[1.0], [1.0, 1.0], [1.0, 2.0]], (), list_slots=(0, 1, 2))
ERRORS.extend([
    (BD, [[1.0], [1.0, 1.0], [-1.0]], "DOMAIN"),
    (BD, [[1.0], [0.0], [1.0]], "DOMAIN"),
    (BD, [[1.0], [0.0, 0.0, 0.0], [1.0]], "DOMAIN"),
    (BD, [[], [1.0], [1.0]], "EMPTY"),
    (BD, [[1.0], [], [1.0]], "EMPTY"),
    (BD, [[1.0], [1.0, 1.0], []], "EMPTY"),
    (BD, [[1.0], [1.0, 1.0], [1.0] * 100001], "LIMIT"),
    (BD, [[1.0], [1.0, 0.0], [0.0]], "NONFINITE"),                         # integrator at w = 0
    (BD, [[1.0], [1.0, 0.0, 1.0], [0.5, 1.0]], "NONFINITE"),               # poles at +-j
])


# ------------------------------------------------------------- properties ---
def _ok(run, op, args):
    kind, got = run(op, args)
    return got if kind == "ok" else None


def _H(b, a, w):
    """Exact H(e^{jw}) of the given (engine) coefficients, w in rad/sample (mpmath)."""
    z = mp.expj(-w)
    return sum(M(c) * z ** k for k, c in enumerate(b)) / sum(M(c) * z ** k for k, c in enumerate(a))


def prop_biquad_gains(run):
    """Gains of the engine's coefficients, evaluated exactly: lowpass DC 1, highpass Nyquist 1,
    peaking gain_db at f0, shelves A^2 / 1 at DC / Nyquist (low) and 1 / A^2 (high), notch 0 at
    f0, bandpass 1 at f0, allpass |H| = 1 everywhere. Tolerance: the coefficient tolerance
    amplified by the condition of the gain (sum |terms| / |denominator|)."""
    fails = []
    rng = random.Random(1212)
    for _ in range(30):
        fs = rng.choice([1.0, 8000.0, 44100.0, 48000.0])
        f0 = fs * rng.uniform(0.005, 0.45)
        Q = rng.uniform(0.3, 10)
        g = rng.uniform(-24, 24)
        w0 = 2 * mp.pi * M(f0) / M(fs)

        def gain(typ, w, with_g=False):
            r = _ok(run, BQ, [typ, fs, f0, Q] + ([g] if with_g else []))
            if r is None or r["a"][0] != 1.0:
                fails.append(f"{typ} {fs} {f0} {Q} {g}: {r}")
                return None, 1
            b, a = r["b"], r["a"]
            z = mp.expj(-w)
            den = sum(M(c) * z ** k for k, c in enumerate(a))
            cond = (sum(abs(c) for c in b) + sum(abs(c) for c in a)) / abs(den)
            return abs(_H(b, a, w)), float(cond)

        for typ, w, want, wg in (("lowpass", 0, 1, False), ("highpass", mp.pi, 1, False),
                                 ("bandpass", w0, 1, False), ("notch", w0, 0, False),
                                 ("peaking", w0, mp.power(10, M(g) / 20), True),
                                 ("lowshelf", 0, mp.power(10, M(g) / 20), True),
                                 ("lowshelf", mp.pi, 1, True),
                                 ("highshelf", mp.pi, mp.power(10, M(g) / 20), True),
                                 ("highshelf", 0, 1, True)):
            h, cond = gain(typ, w, wg)
            if h is not None and abs(h - want) > 64 * U * cond * max(1, float(want)):
                fails.append(f"{typ} fs={fs} f0={f0} Q={Q} g={g}: |H| at {float(w)} = {float(h)}, want {float(want)}")
        for w in (0, w0 / 3, w0, mp.mpf(1.5), mp.pi):
            h, cond = gain("allpass", w)
            if h is not None and abs(h - 1) > 64 * U * cond:
                fails.append(f"allpass fs={fs} f0={f0} Q={Q}: |H| at {float(w)} = {float(h)}")
    return fails


def prop_impulse_vs_freq_response(run):
    """The DFT of the engine's impulse response equals the engine's freq_response at the bins
    (exact for FIR; an IIR with poles of radius <= 0.6 truncated after 256 samples, 0.6^256 ~ 1e-57)."""
    fails = []
    n = 256
    for b, a in (([0.2, -0.5, 1.0, 0.3, -0.1], [1.0]),
                 ([0.3, 0.1, -0.2], [1.0, -0.4, 0.36]),
                 (rbj("lowpass", 1.0, 0.1, 0.6)[0], rbj("lowpass", 1.0, 0.1, 0.6)[1]),
                 (rbj("allpass", 1.0, 0.2, 0.5)[0], rbj("allpass", 1.0, 0.2, 0.5)[1])):
        h = _ok(run, IF, [b, a, [1.0] + [0.0] * (n - 1)])
        bins = [0, 1, 7, 31, 64, 100, 128]
        fr = _ok(run, FR, [b, a, [k / n for k in bins], 1.0])
        if h is None or fr is None:
            fails.append(f"{b} {a}: {h is None} {fr is None}")
            continue
        X = np.fft.fft(h)
        for i, k in enumerate(bins):
            if abs(abs(X[k]) - fr["magnitude"][i]) > 1e-12 * max(1, abs(X[k])):
                fails.append(f"{b} {a} bin {k}: |DFT| {abs(X[k])} vs magnitude {fr['magnitude'][i]}")
            if abs(X[k]) > 1e-6:
                dp = (np.angle(X[k]) - fr["phase"][i] + math.pi) % (2 * math.pi) - math.pi
                if abs(dp) > 1e-11 / abs(X[k]):
                    fails.append(f"{b} {a} bin {k}: phase {np.angle(X[k])} vs {fr['phase'][i]}")
    return fails


def prop_fir_symmetry_and_scale(run):
    """firwin taps are symmetric and the response at the scale frequency is exactly 1 (to rounding)."""
    fails = []
    rng = random.Random(2121)
    for _ in range(25):
        typ = rng.choice(list(PASS_ZERO))
        N = rng.randrange(1, 200)
        if typ in ("highpass", "bandstop") and N % 2 == 0:
            N += 1
        fs = rng.choice([1.0, 1000.0, 48000.0])
        if typ in ("lowpass", "highpass"):
            cutoff = fs / 2 * rng.uniform(0.02, 0.95)
            sf = 0.0 if typ == "lowpass" else 1.0
        else:
            c1 = rng.uniform(0.02, 0.6)
            c2 = rng.uniform(c1 + 0.05, 0.97)
            cutoff = [fs / 2 * c1, fs / 2 * c2]
            sf = 0.0 if typ == "bandstop" else (c1 + c2) / 2
        win = rng.choice(list(SCIPY_WIN))
        h = _ok(run, FD, [N, cutoff, fs, win, typ])
        if h is None or len(h) != N:
            fails.append(f"{N} {cutoff} {fs} {win} {typ}: {h if h is None else len(h)}")
            continue
        scale = max(abs(v) for v in h)
        if any(abs(h[i] - h[N - 1 - i]) > 1e-15 * scale for i in range(N)):
            fails.append(f"{N} {cutoff} {fs} {win} {typ}: not symmetric")
        alpha = (N - 1) / 2
        resp = math.fsum(v * math.cos(math.pi * (i - alpha) * sf) for i, v in enumerate(h))
        if abs(resp - 1) > 1e-12:
            fails.append(f"{N} {cutoff} {fs} {win} {typ}: response at scale frequency {resp}")
    return fails


def prop_kaiser_tail(run):
    """Every Kaiser element to its own tolerance (the CASES hold the list to the largest one);
    symmetric, peak exactly 1 at the centre of an odd window, all in (0, 1]."""
    fails = []
    for N, beta, want, tols in KAISER_PER_ELEMENT:
        got = _ok(run, WK, [N, beta])
        if got is None or len(got) != N:
            fails.append(f"kaiser({N}, {beta}): {got if got is None else len(got)}")
            continue
        bad = [(i, got[i], want[i]) for i in range(N) if abs(got[i] - want[i]) > tols[i]]
        if bad:
            i, g_, w_ = bad[0]
            fails.append(f"kaiser({N}, {beta}): {len(bad)} elements beyond their own tolerance, "
                         f"first [{i}] {g_!r} vs {w_!r} (rel {abs(g_ - w_) / w_:.2e}, tol {tols[i]:.2e})")
        if any(abs(got[i] - got[N - 1 - i]) > tols[i] for i in range(N)):
            fails.append(f"kaiser({N}, {beta}): not symmetric to the element tolerance")
        if N % 2 == 1 and got[N // 2] != 1.0:
            fails.append(f"kaiser({N}, {beta}): centre {got[N // 2]!r}")
        if any(not (0 < v <= 1) for v in got):
            fails.append(f"kaiser({N}, {beta}): value outside (0, 1]")
    return fails


def prop_step_limits(run):
    """y(0) = 0, y -> 1 for zeta > 0, first-order K(1 - e^-1) at t = tau, monotone for zeta >= 1,
    bounded by 1 + overshoot."""
    fails = []
    for z in (0.001, 0.3, 0.7071, 0.999999, 1.0, 1.000001, 2.0, 1000.0):
        if _ok(run, SO, [z, 3.0, 0.0]) != 0.0:
            fails.append(f"zeta={z}: y(0) != 0")
        T = 1e6 * max(1.0, z) / 3.0 if z >= 0.001 else 1e7
        y = _ok(run, SO, [z, 3.0, T])
        if y is None or abs(y - 1) > 4 * U:
            fails.append(f"zeta={z}: y({T}) = {y}")
        if z >= 1:
            ys = [_ok(run, SO, [z, 3.0, 0.05 * i * max(1.0, z)]) for i in range(60)]
            if any(b < a for a, b in zip(ys, ys[1:])) or max(ys) > 1:
                fails.append(f"zeta={z}: not monotone / above 1")
    for Kg, tau in ((1.0, 1.0), (3.5, 0.02), (-2.0, 7.0)):
        y = _ok(run, FO, [Kg, tau, tau])
        if y is None or abs(y - Kg * (1 - math.exp(-1))) > 4 * math.ulp(Kg):
            fails.append(f"first_order({Kg}, {tau}) at t = tau: {y}")
    return fails


def prop_metrics_vs_sampled_step(run):
    """The engine's metrics agree with the engine's own step response: y(peak_time) = 1 + OS/100,
    y(t10) = 0.1 and y(t10 + rise) = 0.9 at the first crossings (found here by bisection on the engine's
    step), |y(settling) - 1| = 0.02 and |y - 1| <= 0.02 on a sample grid after it."""
    fails = []
    for z in (0.1, 0.3, 0.5, 0.7071, 0.9, 1.0, 1.5, 3.0):
        wn = 2.0
        m = _ok(run, SM, [z, wn])
        if m is None:
            fails.append(f"zeta={z}: metrics failed")
            continue
        y = lambda t: _ok(run, SO, [z, wn, t])
        if m["peak_time"] is not None:
            if abs(y(m["peak_time"]) - (1 + m["overshoot_pct"] / 100)) > 1e-12:
                fails.append(f"zeta={z}: y(peak) {y(m['peak_time'])} vs 1 + OS {1 + m['overshoot_pct'] / 100}")
        lo, hi = 0.0, (m["peak_time"] or 50.0 * z)
        for _ in range(80):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if y(mid) < 0.1 else (lo, mid)
        t10 = hi
        if abs(y(t10 + m["rise_time"]) - 0.9) > 1e-9:
            fails.append(f"zeta={z}: y(t10 + rise) = {y(t10 + m['rise_time'])}")
        ts = m["settling_time"]
        if abs(abs(y(ts) - 1) - 0.02) > 1e-9:
            fails.append(f"zeta={z}: |y(settling) - 1| = {abs(y(ts) - 1)}")
        if any(abs(y(ts * (1 + 0.01 * i)) - 1) > 0.02 + 1e-12 for i in range(1, 200)):
            fails.append(f"zeta={z}: |y - 1| > 0.02 after settling_time {ts}")
    return fails


def prop_pid_proportional(run):
    """With ki = kd = 0 the output is kp e (one rounding), whatever the state."""
    fails = []
    rng = random.Random(77)
    for _ in range(40):
        kp, e, dt = rng.uniform(-10, 10), rng.uniform(-1e3, 1e3), rng.uniform(1e-4, 1)
        st = rng.choice([None, {"integral": rng.uniform(-5, 5), "prev_error": rng.uniform(-5, 5)}])
        r = _ok(run, PS, [kp, 0.0, 0.0, dt, e, st])
        if r is None or r["output"] != kp * e or r["state"]["prev_error"] != e:
            fails.append(f"kp={kp} e={e} dt={dt} state={st}: {r}")
    return fails


def prop_bode_first_order_corner(run):
    """1/(tau s + 1) at w = 1/tau: -10 log10 2 dB and -45 degrees; -20 dB/decade far above."""
    fails = []
    for tau in (1.0, 0.5, 0.25, 4.0, 1e-3, 1e3, 1e-100):
        r = _ok(run, BD, [[1.0], [tau, 1.0], [1 / tau, 1e4 / tau, 1e5 / tau]])
        if r is None:
            fails.append(f"tau={tau}: failed")
            continue
        db, ph = r["magnitude_db"], r["phase_deg"]
        if abs(db[0] + 10 * math.log10(2)) > 1e-13 or abs(ph[0] + 45) > 1e-12:
            fails.append(f"tau={tau}: corner {db[0]} dB {ph[0]} deg")
        if abs((db[2] - db[1]) + 20) > 1e-6:
            fails.append(f"tau={tau}: slope {db[2] - db[1]} dB/decade")
    return fails


PROPERTIES = [prop_biquad_gains, prop_impulse_vs_freq_response, prop_fir_symmetry_and_scale,
              prop_kaiser_tail, prop_step_limits, prop_metrics_vs_sampled_step, prop_pid_proportional,
              prop_bode_first_order_corner]


# --------------------------------------------------------- known defects ----
# (op, args, (kind, engine value), correct value, explanation). Not in CASES / ERRORS.
# Confirmed against the v2.12 candidate binary. The correct values are the expected values
# computed above; causes are described from the observed behaviour only (src/signal_v2.rs was
# deliberately not read).
_NOTE_OUT = ("the operation accepts up to 100000 input values (the contract's LIMIT is > 100000), but a "
             "100000-sample output is refused by the server's result cap (MAX_RESULT_NODES = 100000 nodes "
             "counts the array itself, and MAX_RESULT_BYTES = 1 MB is reached near 55000 random doubles), "
             "so the boundary input gives OUT_LIMIT. Contract mismatch: lower the input LIMIT to what the "
             "result cap can return (the same applies to window_kaiser n = 100000), or document OUT_LIMIT.")
_NOTE_SETTLE_NEG = ("settling_time is a silent, negative, wrong value (-2.9e19 / -9.2e16) for zeta <= ~1e-17; "
                    "the true last 2 % crossing is ~ln(50)/(zeta wn) (3.9e300 for zeta = 1e-300, 3.9e17 for "
                    "1e-17), an ordinary double. The constant magnitudes (~-2^64 ln-ish, -2^63/100) suggest a "
                    "float -> integer conversion of the extremum count overflowing (e.g. k = floor(s ln50 / "
                    "(zeta pi)) cast to i64/u64). zeta = 0 (null) is right; 1e-10 is the case below.")
_NOTE_SETTLE_LATE = ("settling_time 39120231439.53 is 1385 s (about 440 periods) after the true last crossing "
                     "39120230054.09 (relative 3.5e-8); at the engine's time the envelope e^(-zeta wn t) is "
                     "already 0.0199999972 < 0.02, so no crossing can be there. Likely an envelope / step-size "
                     "approximation or a root-finder tolerance that does not scale with t ~ 1/zeta.")
_NOTE_METRICS_RANGE = ("NONFINITE although every metric is an ordinary double (times ~1e200..1e300, overshoot 0 "
                       "or 16.3 %): an intermediate leaves the double range, consistent with zeta^2 (zeta >= "
                       "~1e155) or 1/wn^2-type scaling (wn = 1e-300; 1e-250 is fine). Non-physical inputs; "
                       "low severity, but the contract maps only overflowed *results* to NONFINITE.")
_NOTE_BODE = ("an intermediate consistent with |num(jw)|^2 or |den(jw)|^2 leaves the double range: 1e-200 "
              "coefficients -> NONFINITE; 1e160 coefficients -> magnitude_db and phase_deg null (silent; true "
              "-3.0103 dB, -45 deg); 1/(s+1) at w = 1e160 / 1e300 -> magnitude_db null and phase -0.0 deg "
              "(silent and wrong: true -3200 / -6000 dB and -90 deg); 1e-160 denominator -> |D|^2 subnormal, "
              "9.7e-5 dB (3e-8 relative) error; 1/s^2 at w = 1e-170 -> NONFINITE (true 6800 dB, 180 deg; "
              "scipy overflows there too, every other case scipy.signal.bode answers correctly). Fix: divide "
              "complex numbers by scaling (Smith's algorithm) and take 20 log10 |N| - 20 log10 |D| via hypot.")


def _note(op, args):
    if op == IF:
        return _NOTE_OUT
    if op == BD:
        return _NOTE_BODE
    z, wn = args
    if z == 1e-10:
        return _NOTE_SETTLE_LATE
    return _NOTE_SETTLE_NEG if z < 1e-10 else _NOTE_METRICS_RANGE


_NOTE_NYQ = ("the contract makes a pole on the unit circle NONFINITE; a = [1, 1] has its pole at z = -1 and is "
             "asked at exactly fs/2, but the engine answers |H| = 8.2e15 (318 dB), the reciprocal of the "
             "rounding of 1 + cos(pi) (scipy.signal.freqz gives the same number, as w = pi is not exact in "
             "double). DC (z = 1, exact) is caught. Either reduce the angle exactly (f/fs = 1/2 -> z = -1) or "
             "drop the clause for Nyquist; decide which contract wins.")
_NOTE_NEG = ("a negative integer count (numtaps / n) answers TYPE; it is a JSON integer, and the contract "
             "makes n >= 1 a DOMAIN rule (0 answers DOMAIN). Cosmetic; data_v210 records the same pattern.")

_ENGINE_WRONG = [   # (op, args, result key or None, engine result)
    ('signal.iir_filter', [[0.5, 0.5], [1.0], LONG_X], None, ('err', 'OUT_LIMIT')),
    ('control.second_order_metrics', [1e-300, 1.0], 'settling_time', ('ok', -2.897607783230849e+19)),
    ('control.second_order_metrics', [1e-300, 314.1592653589793], 'settling_time', ('ok', -9.223372036854776e+16)),
    ('control.second_order_metrics', [1e-17, 1.0], 'settling_time', ('ok', -2.897607783230849e+19)),
    ('control.second_order_metrics', [1e-10, 1.0], 'settling_time', ('ok', 39120231439.528915)),
    ('control.second_order_metrics', [0.5, 1e-300], 'overshoot_pct', ('err', 'NONFINITE')),
    ('control.second_order_metrics', [0.5, 1e-300], 'peak_time', ('err', 'NONFINITE')),
    ('control.second_order_metrics', [0.5, 1e-300], 'rise_time', ('err', 'NONFINITE')),
    ('control.second_order_metrics', [0.5, 1e-300], 'settling_time', ('err', 'NONFINITE')),
    ('control.second_order_metrics', [1.0, 1e-300], 'overshoot_pct', ('err', 'NONFINITE')),
    ('control.second_order_metrics', [1.0, 1e-300], 'peak_time', ('err', 'NONFINITE')),
    ('control.second_order_metrics', [1.0, 1e-300], 'rise_time', ('err', 'NONFINITE')),
    ('control.second_order_metrics', [1.0, 1e-300], 'settling_time', ('err', 'NONFINITE')),
    ('control.second_order_metrics', [1e+300, 1.0], 'overshoot_pct', ('err', 'NONFINITE')),
    ('control.second_order_metrics', [1e+300, 1.0], 'peak_time', ('err', 'NONFINITE')),
    ('control.second_order_metrics', [1e+300, 1.0], 'rise_time', ('err', 'NONFINITE')),
    ('control.second_order_metrics', [1e+300, 1.0], 'settling_time', ('err', 'NONFINITE')),
    ('control.second_order_metrics', [1e+200, 1.0], 'overshoot_pct', ('err', 'NONFINITE')),
    ('control.second_order_metrics', [1e+200, 1.0], 'peak_time', ('err', 'NONFINITE')),
    ('control.second_order_metrics', [1e+200, 1.0], 'rise_time', ('err', 'NONFINITE')),
    ('control.second_order_metrics', [1e+200, 1.0], 'settling_time', ('err', 'NONFINITE')),
    ('control.bode', [[1e-200], [1e-200, 1e-200], [1.0, 2.0]], 'magnitude_db', ('err', 'NONFINITE')),
    ('control.bode', [[1e-200], [1e-200, 1e-200], [1.0, 2.0]], 'phase_deg', ('err', 'NONFINITE')),
    ('control.bode', [[1e+160], [1e+160, 1e+160], [1.0]], 'magnitude_db', ('ok', [None])),
    ('control.bode', [[1e+160], [1e+160, 1e+160], [1.0]], 'phase_deg', ('ok', [None])),
    ('control.bode', [[1.0], [1e-160, 1e-160], [1.0]], 'magnitude_db', ('ok', [3196.989796742321])),
    ('control.bode', [[1.0], [1.0, 1.0], [1e+160]], 'magnitude_db', ('ok', [None])),
    ('control.bode', [[1.0], [1.0, 1.0], [1e+160]], 'phase_deg', ('ok', [-0.0])),
    ('control.bode', [[1.0], [1.0, 1.0], [1e+300]], 'magnitude_db', ('ok', [None])),
    ('control.bode', [[1.0], [1.0, 1.0], [1e+300]], 'phase_deg', ('ok', [-0.0])),
    ('control.bode', [[1.0], [1.0, 0.0, 0.0], [1e-170]], 'magnitude_db', ('err', 'NONFINITE')),
    ('control.bode', [[1.0], [1.0, 0.0, 0.0], [1e-170]], 'phase_deg', ('err', 'NONFINITE')),
]
_ERRORS_WRONG = [   # (op, args, engine result, note)
    ('signal.freq_response', [[1.0], [1.0, 1.0], [0.0, 500.0], 1000.0],
     ('ok', {'magnitude': [0.5, 8165619676597685.0], 'magnitude_db': [-6.020599913279624, 318.23978296556896],
             'phase': [0.0, 1.5707963267948966]}), _NOTE_NYQ),
    ('signal.fir_design', [-3, 0.1, 1.0, 'hann', 'lowpass'], ('err', 'TYPE'), _NOTE_NEG),
    ('signal.window_kaiser', [-5, 1.0], ('err', 'TYPE'), _NOTE_NEG),
]

_ALL_CASES = CASES
_wrong = {(op, repr(a), key) for op, a, key, _ in _ENGINE_WRONG}


def _key(case):
    op, a, want, _ = case
    return op, repr(a), next(iter(want)) if isinstance(want, dict) else None


_expected = {_key(c): (c[2][_key(c)[2]] if _key(c)[2] else c[2]) for c in _ALL_CASES}
assert len(_expected) == len(_ALL_CASES)            # one case per (op, args, key)
assert _wrong <= set(_expected)
CASES = [c for c in _ALL_CASES if _key(c) not in _wrong]
_ALL_ERRORS = ERRORS
_err_code = {(op, repr(a)): code for op, a, code in _ALL_ERRORS}
_err_wrong = {(op, repr(a)) for op, a, _, _ in _ERRORS_WRONG}
assert _err_wrong <= set(_err_code)
ERRORS = [e for e in _ALL_ERRORS if (e[0], repr(e[1])) not in _err_wrong]
KNOWN_DEFECTS = ([(op, a, eng, _expected[(op, repr(a), key)], (f"[{key}] " if key else "") + _note(op, a))
                  for op, a, key, eng in _ENGINE_WRONG]
                 + [(op, a, eng, _err_code[(op, repr(a))], note) for op, a, eng, note in _ERRORS_WRONG])

# Fixed in v2.12 before release (checked by verify/themes/signals_v212_fixes.py),
# except two behaviours kept by design and documented in docs/THEME_SIGNALS.md:
# the iir_filter result above the server's 1 MB cap (OUT_LIMIT) and the
# freq_response pole at exactly fs/2 (scipy's finite value).
FIXED_IN_V2_12 = [d for d in KNOWN_DEFECTS if d[0] != "signal.iir_filter"]
KNOWN_DEFECTS = [d for d in KNOWN_DEFECTS if d[0] == "signal.iir_filter"]
