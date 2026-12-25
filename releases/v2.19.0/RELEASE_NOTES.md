# Yekaterina v2.19.0 - Release Notes

> Not published on its own; released as part of v2.21.0.

Theme **v2.19 Geodesy 2 and colour 2**: thirteen new operations, 1,636 in all.

- **Geodesics for every pair of points:** `geod.geodesic_inverse` and `geod.geodesic_direct` on
  WGS84, to about 20 nm, also for opposite points, where `geod.vincenty_inverse` does not converge.
- **Grids:** `geod.ups_forward`, `geod.ups_inverse` for the poles; `geod.mgrs_encode`,
  `geod.mgrs_decode` for military grid references everywhere.
- **Colour:** CIE LCh, XYZ and CIELUV conversions and the CMC l:c difference (`color.delta_e_cmc`).

Every new operation is checked against an independent reference (2,316 values, 481 error cases,
16 laws). This version contains v2.16 (plain-English search), v2.17 (installation, Linux and
macOS) and v2.18 (finance 2); see their release notes.
