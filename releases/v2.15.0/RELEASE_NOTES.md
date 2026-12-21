# Yekaterina v2.15.0 — Release Notes

Theme **v2.15 Performance: fix-layer routing**. No new operations and no changed
results: every response is byte-identical to v2.14.0. What changes is the path a
request takes inside the engine.

## Highlights

- **Family routing.** Since v2.6 each theme added a correction layer, and every request
  passed through all of them before reaching its operation. One family match now
  sends each request only to the modules that own its family, in the same priority
  order.
- **Speed:** QUIET_NOTES
- **Identity:** 194,208 requests (golden, full audit, every theme case and property,
  error probes, hidden aliases, `yk.spec`, user operations) answer byte for byte as in
  v2.14.0.
- New tools: `bench/ab_gate.py` (per-case speed gate with CPU pinning for hybrid CPUs)
  and `scripts/identity_ab.py` (raw-response identity between two builds).

## Verification

All CI gates on the release commit, golden 527/527, the frozen full audit, every theme
file and the udo state check.

## License

Apache License 2.0.
