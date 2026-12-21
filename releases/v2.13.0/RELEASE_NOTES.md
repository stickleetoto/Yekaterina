# Yekaterina v2.13.0 — Release Notes

Theme **v2.13 CAD standards and mechanical design**. Engineering-standard tables you
can rely on: each one transcribed twice, independently, from a legally public copy of
the standard, and checked against an independent reference.

## Highlights

- **ISO 286 limits and fits, complete.** Every hole and shaft letter the standard
  defines, up to 3,150 mm, plus IT01 and IT0. All 3,925 readable rows of the ISO 286-2
  limit tables agree with the engine.
- **Metric threads:** `cad.thread_limits("M12x1.25", "6g")` gives major, pitch and minor
  diameter limits (ISO 965-1; checked against the printed ISO 965-2 limits);
  `cad.thread_pitches` lists the ISO 261 coarse and fine pitches.
- **Keys and keyways:** `cad.parallel_key`, `cad.keyway_limits` (running, light drive and
  force fits).
- **Bearings:** `cad.bearing_tolerance` (normal class, ISO 492) and `cad.bearing_fit`
  with any ISO 286 shaft or housing class.
- **Gears:** `cad.gear_geometry`, `cad.gear_center_distance` (profile shift, working
  pressure angle), `cad.gear_module` (ISO 54 series).
- **Cable current ratings:** `elec.ampacity` (IS 3961 Part V copper PVC cables, with
  protection, ambient and grouping factors).
- **Behaviour change:** ISO 286 classes the standard leaves undefined (K above IT8 over
  3 mm, N above IT8 up to 1 mm, K/M/N/P/R/S at IT1-IT2) now answer DOMAIN.
- 1,603 -> **1,613** operations; still **3 MCP tools**, schema unchanged.

## Not in this release

O-ring housing dimensions, a material property table and PCB via current: no legally
public official source was found for them. They remain on the roadmap.

## Verification

All CI gates on the release commit, including the new reference file, golden 527/527,
the frozen full audit, every theme file and the v1.5 CAD verifiers.

Details: `docs/THEME_CAD_STANDARDS.md` and `full_audit/standards/README.md` in the
source repository.

## License

Apache License 2.0.
