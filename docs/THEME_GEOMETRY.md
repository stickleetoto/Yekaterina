# Theme v2.5: CAD geometry

> 2026-12-20. Families `curve`, `predicate`, robustness of the `geo` and v1.5
> CAD predicates. Reference files: `verify/themes/cad_geometry.py`,
> `verify/themes/geometry_v25.py`, `verify/themes/geometry_fixes.py`. Fixes in
> place: `src/curve.rs`, `src/predicate.rs`, `src/cad_v15.rs`. Added
> operations: `src/geometry_v2.rs`.

## Coverage

`curve` 16/16, `predicate` 19/19 (with the three added), `geo` 74/74 (71
were value-checked by the v1.5 CAD verifiers; robustness is checked here).
References are exact rational arithmetic on the inputs' binary values for
every predicate, area and centroid.

## Conventions (recorded by the reference files)

- **Boundary policy: closed sets.** A point on an edge or vertex is inside a
  polygon; touching, T-junctions and collinear overlap count as
  intersecting; AABB tests are inclusive; `circle_in_circle` allows internal
  tangency; `circles_intersect` means the circle curves share a point;
  `segment_circle_intersect` tests against the filled disc. Clearances are +d
  inside, 0 on the boundary, negative outside.
- **Explicit tolerances**: `tol` (default 1e-9, a distance) for closure,
  duplicate points and `point_on_segment`; in `backtrack_count` it is a sine.
  The v1.5 CAD layer documents a relative 1e-12 for parallel / collinear
  decisions; it is kept and pinned.
- **Since v2.5 there are no hidden absolute tolerances**: orientations are
  exact, and "degenerate" means an area below its own rounding bound.
- `predicate.point_in_polygon_exact` reports "boundary" explicitly, for
  callers that want a different policy.

## Defects found and fixed (18)

- An absolute 1e-12 on float cross products (`curve.rs`): micro-scale
  segments 1e-7 apart intersected, a 1e-6 triangle was degenerate with no
  centroid, a unit-scale near miss (1e-13) intersected. Now exact.
- The shoelace on raw coordinates lost a 2^-10 square at offset 2^30 (area
  0); shifted and scaled now. The centroid of a triangle with 1e300 sides was
  null.
- A segment shorter than 1e-6 was treated as a point; `circle_in_polygon` had
  a 1e-12 slack; `polygon_in_polygon` only sampled vertices and midpoints (a
  rectangle across a slot was "inside"); the ray-crossing abscissa was not
  robust (a point 2^-32 above an edge at 2^19 was inside).
- Unscaled distances: arc lengths of 2e200 were null, closure errors of
  1e-200 were 0, `point_in_circle` at 1e300 was false.
- `geo.convex_hull` decided turns by a float sign and dropped a true vertex
  one ulp off a line.
- `point_in_circle([0.6, 0.8], [0, 0], 1)` was true; the exact squared
  distance is 1 + 4.4e-17 (decided exactly now).

## Added operations (6)

- `predicate.orient2d(a, b, c)`, `predicate.incircle(a, b, c, d)`: exact signs
  (Shewchuk's floating-point filter, exact big-integer fallback);
  `incircle` is independent of the orientation of a, b, c.
- `predicate.point_in_polygon_exact(point, polygon)`: "inside", "outside" or
  "boundary".
- `geo.bezier_point(control, t)`: de Casteljau, any degree and dimension.
- `geo.bspline_point(control, knots, degree, t)`: de Boor; knots
  non-decreasing, len(control) + degree + 1 of them, t in the valid span.
- `geo.polygon_with_holes(outer, holes)`: area and centroid, any ring
  orientation.

## Discovery

22 held-out requests (`full_audit/discovery_v25_geometry_holdout.json`):
top-1 54.5 %, top-5 68.2 % (sentences 50.0 %). Gated at this level; the
geometry sentences are among the weakest measured.
