# Theme v2.19: Geodesy 2 and colour 2

Thirteen operations: geodesics for every pair of points, polar grid coordinates and military grid
references (`src/geodesic_v2.rs`); CIE LCh, XYZ, CIELUV and the CMC difference
(`src/colour_v2.rs`).

## Geodesy (WGS84, degrees, metres)

| Operation | Arguments | Result |
|---|---|---|
| `geod.geodesic_inverse` | lat1, lon1, lat2, lon2 | distance, azimuth1, azimuth2 |
| `geod.geodesic_direct` | lat, lon, azimuth, distance (0 to 1e9) | lat, lon, azimuth2 |
| `geod.ups_forward` | lat (>= 83.5 or <= -79.5), lon | hemisphere, easting, northing, scale, convergence |
| `geod.ups_inverse` | hemisphere, easting, northing | lat, lon |
| `geod.mgrs_encode` | lat, lon, digits (0 to 5, default 5) | reference |
| `geod.mgrs_decode` | reference | zone (0 = UPS), hemisphere, easting and northing of the south-west corner, size, lat and lon of the centre |

**Geodesics.** `geod.vincenty_inverse` gives up near the antipode (NO_CONVERGE) and is good to about
0.1 mm. `geod.geodesic_inverse` answers for every pair, to about 20 nm. It uses the reduction of
Karney (J. Geodesy 87, 2013) to one unknown, the azimuth at the first point, but takes the two
integrals by 20-point Gauss-Legendre quadrature of the exact integrands instead of a series, and
keeps the azimuth in a bracket, so no pair can fail to converge. It costs about as much as Vincenty.

- `azimuth2` is the direction of travel at point 2.
- Where several shortest lines exist (opposite points) one of them is returned; from the equator to
  the opposite point it is the northern one. Coincident points give 0, 0, 0.
- At a pole the azimuth refers to the meridian of the longitude given for it.
- For near points, and near the point where neighbouring lines meet again, the azimuth is as
  uncertain as 20 nm seen from the other end; the end point is not.

**MGRS** follows NGA.SIG.0012 (WGS84 lettering): UTM from 80 S to 84 N with the Norway and Svalbard
zones, UPS beyond. Zones have two digits. Coordinates are truncated to the square, not rounded.
Decoding accepts one-digit zones, lower case and spaces. A square outside the width of its zone is
not refused; one outside its latitude band is.

## Colour (D65 white of the sRGB matrix, Y = 1)

| Operation | Arguments | Result |
|---|---|---|
| `color.lab_to_lch`, `color.lch_to_lab` | one triple | hue in degrees, [0, 360) |
| `color.rgb_to_xyz`, `color.xyz_to_rgb` | one triple, sRGB 0-255 | out of gamut by more than half a level: DOMAIN |
| `color.xyz_to_luv`, `color.luv_to_xyz` | triple, white (optional) | CIE 1976, exact constants 216/24389 and 24389/27 |
| `color.delta_e_cmc` | standard, sample, l = 2, c = 1 | not symmetric: the weights come from the standard |

