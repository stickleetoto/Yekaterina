# v1.5 CAD 3D basics and CAD discovery

> 2026-12-11, CAD month week 4. Implementation: `src/cad_3d_v15.rs` (operations)
> and `src/registry_v15.rs` (`yk.find` word matcher). Verification:
> `scripts/verify_v15_cad_3d.py`, `scripts/measure_cad_discovery.py`.

## Operations

Points and vectors are `[x, y, z]`. A plane is `[nx, ny, nz, d]`, the points
with `n . p = d`. Inputs may use any non-zero normal length; outputs always
have a unit normal. Angles are radians.

| Operation | Returns |
|---|---|
| `geo.plane_from_3_points(p1, p2, p3)` | plane with the normal of `(p2 - p1) x (p3 - p1)`, so the points run counter-clockwise seen from the normal side; `DOMAIN` if collinear |
| `geo.point_plane_distance(point, plane)` | signed distance, positive on the normal side |
| `geo.project_point_plane(point, plane)` | foot of the perpendicular on the plane |
| `geo.line_plane_intersection(line_p1, line_p2, plane)` | point where the infinite line meets the plane; `DOMAIN` if parallel |
| `geo.plane_plane_intersection(plane1, plane2)` | `[point, direction]`: the point on the line nearest the origin and the unit direction `n1 x n2`; `DOMAIN` if parallel |
| `geo.segment_distance3d(a_start, a_end, b_start, b_end)` | object: `distance`, `point_a`, `point_b` (closest points; segments may have zero length) |
| `geo.rotate_points3d(points, axis_point, axis_dir, angle_rad)` | points rotated about the axis by the right-hand rule |
| `geo.mesh_properties(vertices, faces)` | object: `triangles`, `closed`, `area`, `bbox_min`, `bbox_max`, `volume`, `centroid`, `inertia` |

`geo.mesh_properties` takes triangle faces `[i, j, k]` indexing `vertices`.
`closed` is true when every edge is used by exactly two faces in opposite
directions (watertight and consistently oriented). Only then are `volume`,
`centroid` and `inertia` computed; otherwise they are `null` and `area` and
the bounding box are still given. Either winding gives the same solid.
`inertia` is the 3x3 tensor about the centroid at unit density, with products
of inertia negated off the diagonal (`I_xy = -int x y dV`): multiply by the
density for mass properties. Point lists are limited to 100,000 vertices and
200,000 faces.

Existing operations already cover the rest of basic 3D work: `vec.cross3`,
`vec.dot`, `vec.angle`, `geo.distance3d`, `geo.midpoint3d`, and rigid frame
transforms under `frame.*`.

## Verification

`scripts/verify_v15_cad_3d.py` checks properties and independent
constructions rather than the engine formulas: 200 random planes (points on
the plane, unit right-handed normal, projections, line and plane-plane
intersections lying on both), 52 segment pairs against a 401 x 401 grid search
refined by alternating projections (including near-parallel, touching and
zero-length segments), 100 rotations against unit quaternions, and meshes:
boxes, boxes moved and turned (inertia transforms as `R I R^T`), regular
3-, 6-, 64- and 720-gon prisms against exact polygon formulas, and a
tetrahedron.

## CAD discovery

`yk.find` reached CAD operations only through curated phrases matched in word
order, and through the whole query appearing in an opcode, alias or summary.
A request phrased any other way ("where do these two lines cross") found
nothing.

**Measurement.** `full_audit/cad_discovery_v15.json` holds 114 requests, two
per CAD operation, phrased as a user would. `scripts/measure_cad_discovery.py`
reports how often the intended operation is first (top-1) and in the first
five (top-5).

**Change.** After the curated phrases, CAD operations are now ranked by
weighted word overlap: each operation's words come from its opcode, aliases,
argument names, summary and phrases; query and operation words are folded
(plural endings, a short CAD synonym list such as cross/hit/meet ->
intersection, millimetre -> mm, pipe -> tube) and stop words dropped; each
word is weighted by how few CAD operations use it, and at least half of the
weighted query must be covered. Ties go to the operation whose own name
repeats more query words, and "x to y" prefers a converter named `x_to_y`.
Five summaries gained the words users use for them (circumcircle, array of
rows and columns, smallest convex polygon, interior angle at a corner, arc
given by centre and angles).

The word matches come after the general search: a first version ranked them
before it and pushed general answers down ("distance from point to line" lost
`geo.point_line_distance` from the top five, "standard deviation" put
`cad.it_tolerance` first). Now every general result keeps its place and order,
checked on 32 general queries against the previous binary, and CAD matches
only fill the remaining places. Queries the general search answers with
nothing (for example "area of a circle") may now list loosely related CAD
operations.

| Query set | Before | After |
|---|---|---|
| Tuning set, 114 queries | top-1 51.8 %, top-5 52.6 % | top-1 100 %, top-5 100 % |
| Held-out set, 57 queries | not measured | top-1 84.2 %, top-5 98.2 % |

The held-out set (`full_audit/cad_discovery_v15_holdout.json`, one request
per operation) was written before the matcher was tuned and measured once
afterwards. The gap between the two rows is the part of the gain that came
from tuning on the first set; 84.2 % is the honest estimate. Both are CI
gates at their current level (`floor_top1`, `floor_top5` in each file), and
the held-out set must never be used for tuning.

Known held-out misses: placeholder names count as words ("line AB and line
CD" finds nothing), and a more general operation can outrank a specific one
("i-beam second moment of area" puts the polygon section first, "shortest
distance between two segments in 3d" puts the 2D distance first).
