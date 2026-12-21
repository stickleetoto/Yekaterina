# Theme v2.12: signals and control

> 2026-12-21. Families `signal` and the new `control`. Reference files:
> `verify/themes/signals.py` (the 39 frozen signal operations; 359 values,
> 505 errors, 7 properties), `verify/themes/signals_v212.py` (the new
> operations, written without reading their code), `signals_fixes.py`.
> Fixes: `src/fixes_signal_v2.rs`. Added operations: `src/signal_v2.rs`.

## Coverage

All 39 visible `signal` operations are value-checked (23 had no reference
before): the DFT from its definition in mpmath with exact angle reduction,
numpy.fft for large sizes, convolution and correlation in exact fractions,
windows from their symmetric definitions. The 10 new operations are checked
against scipy.signal, numpy and mpmath closed forms.

## Conventions (recorded by the reference files)

- **Spectra** are arrays of `[re, im]` pairs. The forward transform is
  unscaled with `exp(-2 pi i k t / n)`; inverses scale by 1/n (numpy). `fft`,
  `ifft` and `rfft` are radix-2 (power-of-two lengths up to 4096); `dft` and
  `idft` take any length up to 2048. `rfft` is the first n/2 + 1 bins.
- **Windows** are symmetric (denominator n - 1, numpy's `hanning` etc., not
  scipy's periodic form); Hamming 0.54 / 0.46, Blackman 0.42 / 0.5 / 0.08;
  length 0 is DOMAIN.
- **convolve** is full mode; `correlate(x, y)` is `convolve(x, reverse(y))`
  (numpy "full", no conjugation). `moving_avg` is valid mode; `ema` starts at
  x0; `decimate` keeps every f-th sample with no anti-alias filter.
- **Power measures:** `snr` is 10 log10 of the mean-square ratio;
  `crest_factor` is peak / RMS (not dB).
- **Zero crossings** are sign changes between successive non-zero samples
  (touching zero and returning is not a crossing; since v2.12).
- **Filters (v2.12):** coefficients `b`, `a` with a[0] = 1; `iir_filter` is
  scipy's `lfilter` with zero state; `freq_response` is `freqz` at given Hz;
  `fir_design` is `firwin` with a symmetric window and scale=True (odd taps
  for highpass and bandstop); biquads follow the RBJ Audio EQ Cookbook.
- **Control (v2.12):** unit step at t = 0; settling band 2 %, rise time
  10 % -> 90 %; PID in parallel form with backward-rectangle integration and
  the state passed in and out; Bode phase unwrapped along w (scipy).

## Defects found and fixed in the frozen operations (30)

- **Transforms:** the naive DFT did not reduce k t mod n before the angle
  (140 times the error bound at n = 2048); the FFT built twiddles by repeated
  multiplication (6 times the bound at n = 4096); inverse transforms
  overflowed before the 1/n scaling; `rfft([])` answered SHAPE. Twiddles now
  come from the reduced index by octant (sin pi is exactly 0).
- **Sequences:** `moving_avg` lost small samples after a large one (plain
  running sum) and returned null for an overflowed window; `diff` returned
  null; `resample_linear` could index past the end and **panic** (INTERNAL for
  348 small (len, n) pairs) and missed its end point by one ulp.
- **Measures:** `mean` disagreed with `stat.mean` (overflow, cancellation);
  `crest_factor` and `snr` overflowed or underflowed their squares;
  `energy([])` was -0.0.
- **Other:** window length 0 was LIMIT; touching zero counted as a crossing;
  `from_db10(3001)` was 236 ulps off (rounding of dB / 10).

## Added operations (10)

`signal.biquad_design`, `signal.iir_filter`, `signal.freq_response`,
`signal.fir_design`, `signal.window_kaiser`, `control.first_order_step`,
`control.second_order_step`, `control.second_order_metrics`,
`control.pid_step`, `control.bode`. Against scipy and numpy: lfilter exact,
firwin within 6e-17, freqz within 2.4e-15, kaiser within 4.4e-16, step
responses within 6.7e-16, Bode within 1.9e-15 dB.

The independent reference (`signals_v212.py`, 603 values) found, and v2.12
fixed before release: settling times negative or late for damping ratios
near zero (an integer peak count and ln M from exp), NONFINITE metrics for
huge damping ratios, Bode magnitudes null or NONFINITE at extreme frequencies
or coefficients (now evaluated on scaled values in the log domain), lost
relative accuracy of the step response near t = 0, and negative counts
answering TYPE.

Kept by design:
- A result above the server's response cap (1 MB, `src/limits.rs`) is
  OUT_LIMIT: an `iir_filter` or `window_kaiser` output near 100,000 values
  can exceed it although the input limit allows them.
- `freq_response` at exactly fs/2 with a pole at z = -1 returns scipy freqz's
  large finite value: the angle pi is not exact in double precision.

## Discovery

22 held-out requests (`full_audit/discovery_v2_12_signals_holdout.json`),
written before measuring: top-1 81.8 %, top-5 90.9 %; gated.
