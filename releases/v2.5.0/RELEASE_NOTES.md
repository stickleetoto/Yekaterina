# Yekaterina v2.5.0 — Release Notes

Theme **v2.5 CAD geometry**. Geometric predicates are now decided exactly,
and the engine gains robust orientation and in-circle tests, Bezier and
B-spline evaluation and polygons with holes.

## Highlights

- **No hidden tolerances.** Curve and predicate operations compared float
  cross products with an absolute 1e-12: a 1e-6 triangle had no orientation
  or centroid, segments 1e-7 apart "intersected", and near misses at unit
  scale snapped together. Orientations are now decided exactly (a float
  filter with Shewchuk's error bound, exact big-integer arithmetic when it
  is inconclusive). Closed-set boundary policy and the explicit `tol`
  arguments are unchanged.
- **Any scale.** Areas, centroids and distances work for coordinates from
  1e-200 to 1e300 (lengths of 2e200 were null, a square at offset 2^30 had
  area 0).
- **Correct containment.** `polygon_in_polygon` no longer accepts a polygon
  that crosses a slot of the outer one; `convex_hull` keeps a vertex one ulp
  off a line; `point_in_circle` is exact.
- **New:** `predicate.orient2d`, `predicate.incircle`,
  `predicate.point_in_polygon_exact` (inside / outside / boundary),
  `geo.bezier_point`, `geo.bspline_point`, `geo.polygon_with_holes`.
- 1,536 -> **1,542** operations; still **3 MCP tools**, schema unchanged.

## Examples

```text
predicate.orient2d([0.1, 0.1], [0.2, 0.2], [0.30000000000000004, 0.3])  -> -1
predicate.point_in_polygon_exact([2, 1], [[0,0],[2,0],[2,2],[0,2]])      -> "boundary"
geo.bspline_point([[0,0],[1,2],[2,0]], [0,0,0,1,1,1], 2, 0.5)           -> [1, 1]
geo.polygon_with_holes([[0,0],[4,0],[4,4],[0,4]], [[[1,1],[1,3],[3,3],[3,1]]])
                                                                       -> {"area": 12, "centroid": [2, 2]}
```

## Verification

All CI gates on the release commit, including three new reference files
(exact rational references for every predicate; scipy BSpline), golden
527/527, the frozen full audit, every theme file and the v1.5 CAD verifiers.

Details: `docs/THEME_GEOMETRY.md` in the source repository.

## License

Apache License 2.0.
