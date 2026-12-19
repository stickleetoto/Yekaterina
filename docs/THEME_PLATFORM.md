# Theme v2.0: Platform

> 2026-12-20. The tools every later theme release depends on.

## What it adds

| Piece | Where | Purpose |
|---|---|---|
| `yekaterina --version` | `src/main.rs` | package version, operation count, tool count, MCP initialize version |
| `yekaterina selftest` | `src/selftest.rs`, `src/main.rs` | 24 operations across the v1.2, v1.3, v1.4 and v1.5 CAD layers (30 since v2.2, with the v2.1 and v2.2 layers) checked against values written from their definitions; exit 0 only if all pass |
| `yekaterina --help` | `src/main.rs` | usage; unknown arguments print it and exit 2 |
| Value-check coverage | `scripts/value_coverage.py`, `full_audit/value_coverage.json` | counts visible operations named by a value-checking source; CI fails if the total or any family falls |
| Theme reference runner | `scripts/verify_themes.py`, `verify/themes/` | runs each theme's reference cases, error contracts and properties; CI step |
| One release workflow | `.github/workflows/promote.yml` on `main` | builds the exact source named in `releases/vX.Y.Z/SOURCE_PROVENANCE.txt`, demo, smoke test, ZIP, checksum, publish; used since v1.5.1 |

Without arguments, or with `--workers`, the binary is the MCP server as before
and writes only protocol to stdout.

## Coverage at the start of v2

726 of 1,373 visible operations (52.9 %) are value-checked. Weakest families:
`eng` 1/10, `elec` 4/38, `wave` 4/34, `geod`, `mech`, `thermo` 5/40,
`time` 3/22, `fluid`, `optics` 5/35, `phys` 3/13, `data` 5/21, `cplx` 10/34.
Each later theme raises its families and the floor with it
(`python scripts/value_coverage.py --write`).

## Selftest values

Every expected value is written from the mathematics, for example: the
population standard deviation of 2, 4, 4, 4, 5, 5, 7, 9 is 2; the upper normal
tail at 1.96 is erfc(1.96/sqrt 2)/2; ISO 286 H7/g6 at 25 mm gives clearance
7 to 41 um; the unit right tetrahedron has volume 1/6; the skin depth of
copper at 60 Hz is sqrt(rho / (pi f mu0)).

## Limits

- Coverage counts an operation once a value-checking source names it; it does
  not measure how many inputs or edge cases are checked. Theme files raise the
  depth (`verify/themes/README.md`).
- `selftest` checks a fixed sample, not the registry.
