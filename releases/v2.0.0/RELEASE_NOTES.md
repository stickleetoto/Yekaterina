# Yekaterina v2.0.0 — Release Notes

v2.0.0 opens the **verified core** line: each v2 minor version takes one
domain (math, statistics, linear algebra, CAD, mechanics, electrical, ...)
and value-checks it against independent references. This first release is
the **platform** those themes need. No operation was added, removed or
renamed, and no result changed.

## Highlights

- `yekaterina selftest` checks 24 operations across every layer against
  values written from their definitions and exits non-zero on any failure.
- `yekaterina --version` and `--help`.
- Value-check coverage is measured and gated: 726 of 1,373 visible operations
  (52.9 %) today; CI fails if any family's coverage falls.
- A reference runner for the theme releases, and one release workflow for
  every version.
- Exactly **3 MCP tools**, schema **412 tokens / 1,725 bytes**, MCP
  `initialize` 1.0.0, all opcodes and results unchanged from v1.5.1.

## Using the new commands

```text
yekaterina --version
yekaterina 2.0.0 (1486 operations, 3 MCP tools, MCP initialize 1.0.0)

yekaterina selftest
PASS math.add                   42.0
...
selftest: 24 of 24 checks passed (yekaterina 2.0.0)
```

Run `selftest` after installing to confirm the binary computes correctly on
your machine. MCP clients start the binary without arguments, as before.

## Roadmap

`docs/ROADMAP.md` in the source repository: v2.1 Math, v2.2 Numerical
methods, v2.3 Statistics and probability, v2.4 Linear algebra, v2.5 CAD
geometry, v2.6 CAD standards, v2.7 Mechanics, v2.8 Electrical, v2.9 Thermo
and fluids, v2.10 Waves, optics, astronomy and geodesy, v2.11 Data and
networks, v2.12 Units and finance, v2.13 Signals and control; then v3 (new
capability).

## Verification

All CI gates on the release commit (static audit, tests, clippy, selftest,
golden 527/527, frozen full audit 1,410/1,410 strict, all v1.5 verifiers,
discovery gates, value-coverage gate, benchmark invariants) and a paired A/B
against v1.5.1.

## License

Apache License 2.0.
