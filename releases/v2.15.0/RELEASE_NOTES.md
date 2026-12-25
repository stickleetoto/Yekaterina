# Yekaterina v2.15.0 — Release Notes

Theme **v2.15 Performance: fix-layer routing**. No new operations and no changed
results: every response to a valid request is byte-identical to v2.14.0. What changes is the path a
request takes inside the engine.

## Highlights

- **Family routing.** Since v2.6 each theme added a correction layer, and every request
  passed through all of them before reaching its operation. One family match now
  sends each request only to the modules that own its family, in the same priority
  order.
- **Speed:** against v2.5.0, before those layers existed, the median of 56 benchmark cases is
  6.4 % faster and none is slower beyond the 2 % limit; batches of 10,000 small operations
  are 11.8 % faster, FFTs 9 %, solvers up to twice as fast. Measured on a quiet machine
  under rules fixed beforehand (`bench/GATE_PROTOCOL_V215.md`).
- **Identity:** 194,208 requests (golden, full audit, every theme case and property,
  error probes, hidden aliases, `yk.spec`, user operations) answer byte for byte as in
  v2.14.0.
- New tools: `bench/ab_gate.py` (per-case speed gate with CPU pinning for hybrid CPUs)
  and `scripts/identity_ab.py` (raw-response identity between two builds).

## Also in this release

- **A malformed line no longer stops the server.** A request line that is not UTF-8 used
  to end the server silently; it now gets a parse error and the server keeps serving.
- **Every visible operation is value-checked** (1,500 of 1,500): the last ten got an
  independent reference. It found two heat-transfer operations that fail only at extreme
  magnitudes (products beyond 1e308 or below 1e-308 on the way to an ordinary result);
  this is recorded in KNOWN_ISSUES and not changed here.

## Verification

All CI gates on the release commit, golden 527/527, the frozen full audit, every theme
file and the udo state check.

## License

Apache License 2.0.
