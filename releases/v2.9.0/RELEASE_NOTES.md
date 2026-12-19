# Yekaterina v2.9.0 — Release Notes

Theme **v2.9 Waves, optics, astronomy and geodesy**. Every operation of the
four families is checked against an independent reference, 84 defects are
fixed, and the engine gains ellipsoidal geodesy, UTM and orbit tools.

## Highlights

- **Verified.** All 141 visible `wave`, `optics`, `astro` and `geod`
  operations are value-checked.
- **84 fixes**, among them: longitudes normalized exactly (2^60 degrees was
  off by 180), DMS keeps the sign of angles between -1 and 0, distances near
  the antipode no longer snap to exactly pi R, the equirectangular distance
  wraps the antimeridian, the solid angle of a tiny cone is no longer 0, and
  `astro.kepler_period` reads its arguments in the advertised order
  (central_mass_kg, radius_m) - **callers who passed (radius, mass) to match
  the old behaviour must swap them**.
- **New:** `geod.vincenty_inverse` / `geod.vincenty_direct` (WGS84),
  `geod.latlon_to_utm` / `geod.utm_to_latlon`, `geod.ellipsoid_radii`,
  `optics.doppler_relativistic`, `optics.thick_lens_focal`,
  `astro.kepler_equation`, `astro.true_anomaly`, `astro.orbital_elements`.
- 1,573 -> **1,583** operations; still **3 MCP tools**, schema unchanged.

## Examples

```text
geod.vincenty_inverse(-37.95103342, 144.42486789, -37.65282114, 143.92649554)
    -> {"distance": 54972.271, "azimuth1": 306.86816, "azimuth2": 307.17363}
geod.latlon_to_utm(52.2, 0.12)
    -> {"zone": 31, "hemisphere": "N", "easting": 303189.31, "northing": 5787193.03}
astro.kepler_equation(1, 0.5)          -> 1.4987011335178484
geod.deg_to_dms(-0.5)                  -> [0, -30, 0]
```

## Verification

All CI gates on the release commit, including the new reference files,
golden 527/527, the frozen full audit, every theme file and the v1.5 CAD
verifiers.

Details: `docs/THEME_PHYSICS.md` in the source repository.

## License

Apache License 2.0.
