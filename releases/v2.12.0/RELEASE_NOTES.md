# Yekaterina v2.12.0 — Release Notes

Theme **v2.12 Signals and control**. Every signal operation is checked
against an independent reference, 30 defects are fixed, and the engine gains
filter design, filtering and control-system tools.

## Highlights

- **Verified signal processing.** All 39 `signal` operations are value-checked
  (23 had no reference before). Transforms now use exactly reduced twiddle
  factors (the DFT was up to 140 times its error bound), `resample_linear`
  can no longer crash on certain sizes, moving averages keep small samples
  after large ones, and power measures no longer overflow.
- **Filters:** `signal.biquad_design` (RBJ cookbook: low/high/band-pass,
  notch, all-pass, peaking, shelves), `signal.fir_design` (scipy firwin),
  `signal.iir_filter` (scipy lfilter), `signal.freq_response` (freqz),
  `signal.window_kaiser`.
- **Control:** `control.first_order_step`, `control.second_order_step`,
  `control.second_order_metrics` (overshoot, peak, rise and settling time),
  `control.pid_step`, `control.bode`.
- **Behaviour changes:** a window of length 0 is DOMAIN (was LIMIT); zero
  crossings count sign changes only ([1, 0, 1] has none).
- 1,593 -> **1,603** operations; still **3 MCP tools**, schema unchanged.

## Examples

```text
signal.biquad_design("lowpass", 48000, 1000, 0.7071)   -> {"b": [...], "a": [1, ...]}
signal.fir_design(31, 1000, 8000, "hamming", "lowpass") -> 31 taps summing to 1
control.second_order_metrics(0.3, 1)
    -> {"overshoot_pct": 37.23, "peak_time": 3.293, "rise_time": 1.321, "settling_time": 11.23}
control.bode([1], [1, 1], [1])                         -> {"magnitude_db": [-3.0103], "phase_deg": [-45]}
```

## Verification

All CI gates on the release commit, including four new reference files
(scipy, numpy and mpmath), golden 527/527, the frozen full audit, every theme
file and the v1.5 CAD verifiers.

Details: `docs/THEME_SIGNALS.md` in the source repository.

## License

Apache License 2.0.
