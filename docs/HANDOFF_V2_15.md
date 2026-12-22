# Handoff (2026-12-23)

Temporary: the state for continuing on another machine. Delete it when v2.15.0 is out.
Machine setup: `docs/DEV_SETUP.md`.

## State

- Published: v2.14.0 (Latest); `main` holds its source and stays there until v2.15.0
  is released.
- **v2.15 is finished except for the formal speed gate, and is on `dev/v2`** (merged
  2026-12-23, before the gate, by the owner's decision; version already 2.15.0): family
  routing, four optimisations with unchanged results (F1-F4,
  `docs/THEME_PERF_ROUTING.md`), the transport fix for lines that are not UTF-8, the
  reference for the last ten unchecked operations, and the development tools.
- `dev/v2` carries release placeholders (speed figures, release date). CI refuses them
  on `main`, so `dev/v2` cannot be merged into `main` before step 5.
- Verified on the previous machine: responses byte-identical to the build before
  routing (194,208 requests, `scripts/identity_ab.py`), every CI gate.
- The earlier gate runs broke the protocol's CPU-idle condition. They are analysis
  material only; there is no formal verdict yet.

## Continue

1. `docs/DEV_SETUP.md`, on branch `dev/v2`, until `local_ci.py` passes.
2. Adapt the environment section of `bench/GATE_PROTOCOL_V215.md` to the new machine
   (CPU name, logical CPUs for `--affinity`) and commit it **before measuring**. The
   settings, one run per comparison, the decision rule and the 2 % limit stay.
3. Binaries: `python scripts/fetch_release.py 2.5.0 2.14.0`; build `pre` from the tag
   v2.14.0 source and `post` from `dev/v2`, both on the new machine.
4. Run the protocol: CPU under 10 % before every comparison, A/A first.
5. Pass: replace every placeholder `python scripts/check_release_ready.py` lists (the
   speed figures, and `RELEASE_DATE` with the day of release), delete this file, and
   run it again until it passes (on a short branch, merged into `dev/v2` by pull
   request). Then release.
   Fail: analyse per case, fix without changing results on a `feat/*` branch merged
   into `dev/v2`, then a complete new run.
6. Before v2.16: full verification and technical-debt cleanup.

## Release steps

Work reaches `dev/v2` by pull request; after CI, merge. Pull request `dev/v2` -> `main`; merge. Then a
pull request to `main` that adds only `releases/vX.Y.Z/SOURCE_PROVENANCE.txt` (copy the
previous one's fields): merging it runs `promote`, which builds, verifies and publishes.
Download the release, check the SHA-256 and `selftest`, and delete the merged branches.

## Rules

- No optimisation may cost accuracy or change a result; the speed limit is not relaxed.
- Small commits, one cause each, every commit building and passing
  `cargo test --locked --all-targets`; push as you go. Commits and documents in English.
- New operations need a reference written without reading the implementation, and a
  held-out discovery set written before measuring and never used for tuning.
- Frozen: `src/registry.rs`, `src/engine.rs`, `src/model.rs`, `src/server.rs`.
  Corrections go into the `fixes_*_v2.rs` layers.
- Standard tables only from legally public official copies, transcribed twice.

## Open

- O-ring housings, material properties, PCB via current: no legally public source.
- Discovery from sentences is weak for numerics, units, geometry, finance and
  expr/udo: theme v2.16.
