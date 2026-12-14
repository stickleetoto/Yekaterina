# Yekaterina v1.5.0 — Release Checklist

v1.5.0 is the CAD release: the CAD-month work only. M2 (installation) and M3
(dates, hashes) moved to the next version (decided 2026-12-14). Same pipeline
as v1.4.0: the exact source commit on `dev/v1.5` is recorded on `main`, and the
`promote-v1.5.0` workflow builds, smoke-tests, packages and publishes it.

## R1 — Scope

- [x] CAD month weeks 1-4 merged on `dev/v1.5` (PR #16-#19): 57 CAD operations.
- [x] CAD discovery measured on tuning and held-out request sets, gated in CI.
- [x] Release notes `releases/v1.5.0/RELEASE_NOTES.md`; README for v1.5.0.

## R2 — Release identity

- [x] `Cargo.toml` and the root `yekaterina` entry of `Cargo.lock` = `1.5.0`.
- [x] `scripts/static_audit_v15.py` expects `1.5.0`.
- [x] MCP `initialize` version stays `1.0.0` (protocol surface unchanged).
- [x] `CHANGELOG.md` dated, `CURRENT_STATE.md` updated.

## R3 — Exact-source verification

All `.github/workflows/ci.yml` steps on the release commit, locally and in CI:

- [x] static audit 46/46, cargo test, clippy, release build.
- [x] demo, v1.3 / v1.4 runtime verifiers, v1.5 signatures 320/320.
- [x] v1.5 CAD verifiers: runtime, ISO 286, ISO threads, 3D; both discovery gates.
- [x] hidden duplicates, input guards, v1.2 reference verifiers.
- [x] Golden 527/527, frozen full audit 1,410/1,410 `--strict`, benchmark gate.
- [x] Paired A/B against the v1.4.0 source (`d227177`): no per-call difference
      outside +/-2 % (`bench/paired_ab.py`), cold start equal (40 alternating
      pairs). Absolute timings move with machine load; the paired comparison
      is the reference. Baseline recorded in `bench_results/v1.5.0-frozen/`.

## R4 — Windows distribution (on `main`)

- [ ] `releases/v1.5.0/RELEASE_NOTES.md` and `SOURCE_PROVENANCE.txt` on `main`,
      provenance naming the exact `dev/v1.5` source commit and its CI run.
- [ ] `.github/workflows/promote-v1.5.0.yml` pinned to that commit.
- [ ] Local dry run: `tools/MAKE_WINDOWS_RELEASE.ps1 -Version 1.5.0` and
      `SMOKE_TEST_WINDOWS.bat` against the release binary.

## R5 — Publication

- [ ] Merge to `main`; the workflow builds, runs the demo and smoke test,
      packages the ZIP, checks its SHA-256 and creates the `v1.5.0` release.
- [ ] Verify the published asset names, sizes and checksum remotely.
- [ ] v1.4.0 release left unchanged.
