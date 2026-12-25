//! v1.5 aggregate registry: argument-signature overlay.
//!
//! 320 operations in the frozen v1.2 table (`src/registry.rs`) declare their
//! arguments only as `args...`. `yk.spec` reports the opcode, the argument
//! names and the return type and nothing else, so for those operations a model
//! could not tell what to pass or in which order.
//!
//! `src/registry.rs` is pinned by `SOURCE_INTEGRITY_V12.txt`, so the real names
//! live here and are laid over the v1.4 aggregate. Opcodes, aliases, return
//! types, summaries, search ranking and execution are unchanged: only `args`
//! differs, and only for the operations listed in `V15_SIGNATURES`.
//!
//! The table between the GENERATED markers is produced from
//! `full_audit/signatures_v15.json` by `scripts/gen_signatures_v15.py`;
//! `scripts/static_audit_v15.py` checks that the two agree.

use std::collections::HashMap;
use std::sync::OnceLock;

use crate::registry_v14 as legacy;

pub use legacy::{OperationSource, OperationSpec};

/// The placeholder the frozen v1.2 table uses when it names no arguments.
pub const UNNAMED_ARGS: &[&str] = &["args..."];

pub const V15_SIGNATURE_COUNT: usize = 320;

pub const V14_BUILTIN_COUNT: usize = 1429;
pub const V15_CAD_COUNT: usize = 57;
pub const V2_COUNT: usize = 205;
pub const BUILTIN_COUNT: usize = V14_BUILTIN_COUNT + V15_CAD_COUNT + V2_COUNT;

/// v1.5 2D CAD geometry, implemented in `src/cad_v15.rs`. Points are `[x, y]`,
/// angles radians counter-clockwise.
pub const V15_CAD_OPERATIONS: &[OperationSpec] = &[
    op("geo.line_intersection", &["line_intersection", "intersect_lines"],
        &["line_a_p1", "line_a_p2", "line_b_p1", "line_b_p2"], "number[]",
        "intersection point of two infinite lines through point pairs"),
    op("geo.segment_intersection", &["segment_intersection", "intersect_segments"],
        &["seg_a_start", "seg_a_end", "seg_b_start", "seg_b_end"], "number[][]",
        "points shared by two closed line segments: none, one, or the ends of a collinear overlap"),
    op("geo.line_circle_intersection", &["line_circle_intersection"],
        &["line_p1", "line_p2", "center", "radius"], "number[][]",
        "intersection points of an infinite line and a circle, ordered along the line"),
    op("geo.circle_circle_intersection", &["circle_intersection", "intersect_circles"],
        &["center1", "radius1", "center2", "radius2"], "number[][]",
        "intersection points of two circles, left of center1->center2 first"),
    op("geo.circle_from_3_points", &["circle_3p", "circumcircle", "circle_through_points"],
        &["p1", "p2", "p3"], "number[]",
        "circle through three points (circumcircle of a triangle) as [cx, cy, radius]"),
    op("geo.tangent_points", &["tangent_points", "circle_tangent_points"],
        &["from_point", "center", "radius"], "number[][]",
        "tangent points on a circle seen from an external point"),
    op("geo.fillet", &["fillet", "corner_fillet"],
        &["corner", "toward_a", "toward_b", "radius"], "number[][]",
        "fillet arc between two lines meeting at a corner as [tangent_a, tangent_b, center]"),
    op("geo.closest_point_on_segment", &["closest_point_segment", "project_point_segment"],
        &["point", "seg_start", "seg_end"], "number[]",
        "nearest point on a closed segment"),
    op("geo.bulge_to_arc", &["bulge_to_arc", "dxf_bulge"],
        &["start", "end", "bulge"], "number[]",
        "DXF polyline bulge arc as [cx, cy, radius, start_angle_rad, sweep_rad, arc_length]"),
    op("geo.rotate_points", &["rotate_points"],
        &["points", "angle_rad", "origin"], "number[][]",
        "rotate 2D points or a shape counter-clockwise about an origin"),
    op("geo.scale_points", &["scale_points"],
        &["points", "factor", "origin"], "number[][]",
        "scale 2D points or a shape uniformly about an origin"),
    op("geo.mirror_points", &["mirror_points", "reflect_points"],
        &["points", "axis_p1", "axis_p2"], "number[][]",
        "mirror 2D points or a shape across the line through two points"),
    op("geo.translate_points", &["translate_points", "move_points"],
        &["points", "offset"], "number[][]",
        "move 2D points or a shape by an [dx, dy] offset"),
    op("geo.bolt_circle", &["bolt_circle", "pcd_holes", "pitch_circle_holes"],
        &["center", "radius", "count", "start_angle_rad"], "number[][]",
        "hole positions evenly spaced on a bolt or pitch circle"),
    op("geo.grid_points", &["grid_points", "rect_pattern"],
        &["origin", "nx", "ny", "spacing"], "number[][]",
        "rectangular grid pattern (array of points in rows and columns), x varies fastest"),
    op("geo.convex_hull", &["convex_hull"],
        &["points"], "number[][]",
        "convex hull (smallest convex polygon around the points) counter-clockwise without collinear boundary points"),
    op("geo.vertex_angle", &["vertex_angle", "angle_at_vertex"],
        &["a", "vertex", "b"], "number",
        "angle a-vertex-b (interior angle at a corner) in radians from 0 to pi"),
    // CAD month, week 1. An arc is [cx, cy, radius, start_angle_rad, sweep_rad].
    op("geo.segment_arc_intersection", &["segment_arc_intersection", "intersect_segment_arc"],
        &["seg_start", "seg_end", "arc"], "number[][]",
        "points shared by a closed segment and an arc span"),
    op("geo.arc_arc_intersection", &["arc_arc_intersection", "intersect_arcs"],
        &["arc1", "arc2"], "number[][]",
        "points shared by two arc spans"),
    op("geo.arc_from_3_points", &["arc_3p", "arc_through_points"],
        &["start", "mid", "end"], "number[]",
        "arc from start through mid to end as [cx, cy, radius, start_angle_rad, sweep_rad]"),
    op("geo.arc_endpoints", &["arc_endpoints", "arc_points"],
        &["arc"], "number[][]",
        "start, end and middle points of an arc given by centre, radius, start angle and sweep"),
    op("geo.point_arc_distance", &["point_arc_distance", "distance_point_arc"],
        &["point", "arc"], "number",
        "shortest distance from a point to an arc span"),
    op("geo.chamfer", &["chamfer", "corner_chamfer"],
        &["corner", "toward_a", "toward_b", "distance_a", "distance_b"], "number[][]",
        "chamfer points at given distances along the two lines of a corner"),
    op("geo.offset_polygon", &["offset_polygon", "polygon_offset"],
        &["points", "distance"], "number[][]",
        "closed polygon offset with mitred corners, positive grows outward"),
    op("geo.offset_polyline", &["offset_polyline", "polyline_offset", "parallel_polyline"],
        &["points", "distance"], "number[][]",
        "open polyline offset with mitred joins, positive to the left of travel"),
    op("geo.bulge_polyline_length", &["bulge_polyline_length", "lwpolyline_length"],
        &["vertices_xyb", "closed"], "number",
        "length of a DXF polyline whose vertices carry bulge arcs"),
    op("geo.bulge_polyline_area", &["bulge_polyline_area", "lwpolyline_area"],
        &["vertices_xyb"], "number",
        "enclosed area of a closed DXF polyline whose vertices carry bulge arcs"),
    op("geo.point_segment_distance", &["point_segment_distance", "distance_point_segment"],
        &["point", "seg_start", "seg_end"], "number",
        "shortest distance from a point to a closed segment"),
    op("geo.segment_distance", &["segment_distance", "distance_between_segments"],
        &["seg_a_start", "seg_a_end", "seg_b_start", "seg_b_end"], "number",
        "shortest distance between two closed segments, 0 when they touch"),
    // CAD month, week 2: ISO 286 limits and fits (micrometres), stacks, drafting units.
    op("cad.it_tolerance", &["it_tolerance", "iso286_it", "it_grade"],
        &["nominal_mm", "it_grade"], "number",
        "ISO 286 standard tolerance ITn in micrometres for a nominal size up to 3150 mm"),
    op("cad.shaft_limits", &["shaft_limits", "shaft_tolerance", "iso286_shaft"],
        &["nominal_mm", "shaft_class"], "number[]",
        "ISO 286 shaft limit deviations [es, ei] in micrometres for a class such as g6"),
    op("cad.hole_limits", &["hole_limits", "hole_tolerance", "iso286_hole"],
        &["nominal_mm", "hole_class"], "number[]",
        "ISO 286 hole limit deviations [ES, EI] in micrometres for a class such as H7"),
    op("cad.fit", &["iso_fit", "limits_and_fits", "fit_clearance"],
        &["nominal_mm", "hole_class", "shaft_class"], "object",
        "ISO 286 fit: hole and shaft deviations, max and min clearance in micrometres, fit type"),
    op("cad.tolerance_stack", &["tolerance_stack", "tolerance_stackup", "stack_up"],
        &["dims_nom_up_lo_dir"], "object",
        "linear tolerance stack-up: nominal, worst-case and root-sum-square limits"),
    op("unit.mm_to_inch_fraction", &["mm_to_inch_fraction", "inch_fraction"],
        &["mm", "max_denominator"], "object",
        "millimetres to the nearest inch fraction such as 1-3/16 with rounding error"),
    op("unit.inch_fraction_to_mm", &["inch_fraction_to_mm", "fraction_inch_to_mm"],
        &["inch_text"], "number",
        "inch fraction text such as 1-3/16 to millimetres"),
    op("unit.deg_to_dms", &["deg_to_dms", "degrees_to_dms"],
        &["degrees"], "object",
        "decimal degrees to degrees, minutes and seconds"),
    op("unit.dms_to_deg", &["dms_to_deg", "dms_to_degrees"],
        &["degrees", "minutes", "seconds"], "number",
        "degrees, minutes and seconds to decimal degrees"),
    // CAD month, week 3: sheet metal, ISO metric threads, section properties.
    op("cad.bend_allowance", &["bend_allowance", "sheet_bend_allowance"],
        &["thickness", "inside_radius", "bend_angle_rad", "k_factor"], "number",
        "sheet-metal bend allowance: neutral-axis arc length of one bend"),
    op("cad.bend_deduction", &["bend_deduction", "sheet_bend_deduction"],
        &["thickness", "inside_radius", "bend_angle_rad", "k_factor"], "number",
        "sheet-metal bend deduction: twice the outside setback minus the bend allowance"),
    op("cad.sheet_flat_length", &["flat_length", "flat_pattern_length", "blank_length"],
        &["outside_flanges", "bend_angles_rad", "thickness", "inside_radius", "k_factor"], "number",
        "sheet-metal flat blank length from outside flange dimensions and bend angles"),
    op("cad.k_factor", &["k_factor", "sheet_k_factor"],
        &["thickness", "inside_radius", "bend_angle_rad", "bend_allowance"], "number",
        "sheet-metal K-factor back-calculated from a measured bend allowance"),
    op("cad.metric_thread", &["metric_thread", "iso_thread", "thread_dimensions"],
        &["designation"], "object",
        "ISO metric thread M10 or M10x1.25: pitch, pitch and minor diameters, tap drill, stress area"),
    op("cad.clearance_hole", &["clearance_hole", "bolt_clearance_hole"],
        &["thread_diameter", "series"], "number",
        "ISO 273 bolt clearance hole diameter for the fine, medium or coarse series"),
    op("cad.bolt_torque", &["bolt_torque", "tightening_torque"],
        &["preload_n", "nominal_mm", "nut_factor"], "number",
        "bolt tightening torque in N m from preload, diameter and nut factor (T = K F d)"),
    op("geo.polygon_section", &["polygon_section", "section_properties"],
        &["outer", "holes"], "object",
        "section properties of a polygon with holes: area, centroid, second moments, moduli"),
    op("geo.rect_section", &["rect_section", "rectangle_section"],
        &["width", "height"], "object",
        "rectangular section: area, second moments of area (moments of inertia), section moduli, radii of gyration"),
    op("geo.circle_section", &["circle_section", "tube_section", "round_section"],
        &["outer_diameter", "inner_diameter"], "object",
        "solid or hollow round section: area, second moments of area (moments of inertia), section moduli, radii of gyration"),
    op("geo.i_section", &["i_section", "i_beam_section", "h_section"],
        &["width", "depth", "flange_thickness", "web_thickness"], "object",
        "symmetric I section: area, second moments of area (moments of inertia), section moduli, radii of gyration"),
    // CAD month, week 4: 3D basics. Points [x, y, z]; a plane is [nx, ny, nz, d] with n . p = d.
    op("geo.plane_from_3_points", &["plane_3p", "plane_through_points"],
        &["p1", "p2", "p3"], "number[]",
        "plane through three 3D points as [nx, ny, nz, d] with a unit normal by the right-hand rule"),
    op("geo.point_plane_distance", &["point_plane_distance", "distance_point_plane"],
        &["point", "plane"], "number",
        "signed distance from a 3D point to a plane, positive on the normal side"),
    op("geo.project_point_plane", &["project_point_plane", "point_onto_plane"],
        &["point", "plane"], "number[]",
        "orthogonal projection of a 3D point onto a plane"),
    op("geo.line_plane_intersection", &["line_plane_intersection", "intersect_line_plane"],
        &["line_p1", "line_p2", "plane"], "number[]",
        "intersection point of the infinite 3D line through two points with a plane"),
    op("geo.plane_plane_intersection", &["plane_plane_intersection", "intersect_planes"],
        &["plane1", "plane2"], "number[][]",
        "line where two planes meet as [point nearest the origin, unit direction]"),
    op("geo.segment_distance3d", &["segment_distance3d", "distance_segments_3d"],
        &["seg_a_start", "seg_a_end", "seg_b_start", "seg_b_end"], "object",
        "shortest distance between two 3D segments with the closest point on each"),
    op("geo.rotate_points3d", &["rotate_points3d", "rotate_about_axis"],
        &["points", "axis_point", "axis_dir", "angle_rad"], "number[][]",
        "rotate 3D points about an arbitrary axis by the right-hand rule"),
    op("geo.mesh_properties", &["mesh_properties", "mesh_volume", "stl_properties"],
        &["vertices", "faces"], "object",
        "triangle mesh area, bounding box, closed check, volume, centroid and inertia tensor"),
];

/// v2 theme operations, implemented by the theme modules (`src/math_v2.rs` and
/// `src/numtheory_v2.rs` for v2.1 Math, `src/numeric_v2.rs` for v2.2,
/// `src/stats_v2.rs` for v2.3, `src/rotation_v2.rs` for v2.4.1, `src/geometry_v2.rs` (v2.5), `src/mech_v2.rs` (v2.6), `src/elec_v2.rs` (v2.7), `src/thermo_v2.rs` (v2.8), `src/geo_v2.rs` (v2.9), `src/data_v2.rs` (v2.10), `src/signal_v2.rs` (v2.12)
/// for v2.5). Same conventions as the rest of the registry; listed in the
/// order of the theme that added them.
pub const V2_OPERATIONS: &[OperationSpec] = &[
    // v2.1 Math
    op("math.asinh", &["asinh", "arcsinh"], &["x"], "number",
        "inverse hyperbolic sine asinh(x), area hyperbolic sine, ln(x + sqrt(x^2 + 1))"),
    op("math.acosh", &["acosh", "arccosh"], &["x"], "number",
        "inverse hyperbolic cosine acosh(x) for x >= 1, area hyperbolic cosine"),
    op("math.atanh", &["atanh", "arctanh"], &["x"], "number",
        "inverse hyperbolic tangent atanh(x) for -1 < x < 1, area hyperbolic tangent"),
    op("math.log1p", &["log1p", "ln1p"], &["x"], "number",
        "natural log of one plus x, ln(1 + x), accurate for small x (x > -1)"),
    op("math.expm1", &["expm1"], &["x"], "number",
        "e to the x minus one, exp(x) - 1, accurate for small x"),
    op("math.nth_root", &["nth_root", "root_n", "real_root"], &["x", "n"], "number",
        "real n-th root of x (square, cube, fifth root ...); negative x allowed for odd n"),
    op("alg.primes_up_to", &["primes_up_to", "prime_sieve", "primes_below"], &["n"], "number[]",
        "list of all prime numbers up to n by the sieve of Eratosthenes (n at most 2,000,000)"),
    op("alg.nth_prime", &["nth_prime", "prime_n"], &["n"], "integer",
        "the n-th prime number (1st is 2), n at most 200,000"),
    op("frac.simplify", &["simplify_fraction", "reduce_fraction"], &["fraction"], "string",
        "reduce a fraction p/q to lowest terms; also turns a decimal such as 0.75 into an exact fraction"),
    op("frac.add", &["fraction_add", "add_fractions"], &["a", "b"], "string",
        "add two fractions exactly (rational numbers p/q), result in lowest terms"),
    op("frac.sub", &["fraction_sub", "subtract_fractions"], &["a", "b"], "string",
        "subtract two fractions exactly (rational numbers p/q), result in lowest terms"),
    op("frac.mul", &["fraction_mul", "multiply_fractions"], &["a", "b"], "string",
        "multiply two fractions exactly (rational numbers p/q), result in lowest terms"),
    op("frac.div", &["fraction_div", "divide_fractions"], &["a", "b"], "string",
        "divide two fractions exactly (rational numbers p/q), result in lowest terms"),
    op("frac.to_decimal", &["fraction_to_decimal"], &["fraction", "digits"], "string",
        "fraction p/q as decimal text with a given number of places, rounded half to even"),
    op("frac.from_float", &["float_to_fraction", "rational_approximation", "limit_denominator"], &["x", "max_denominator"], "string",
        "closest fraction to a decimal number with a denominator limit (best rational approximation)"),
    op("frac.continued_fraction", &["continued_fraction"], &["fraction"], "integer[]",
        "continued fraction expansion [a0; a1, a2, ...] of an exact fraction p/q"),
    // v2.1.1 Math: number theory (src/numtheory_v2.rs)
    op("int.mod_add", &["modular_add", "add_mod"], &["a", "b", "m"], "string",
        "modular addition (a + b) mod m of big integers, result in 0..m-1"),
    op("int.mod_sub", &["modular_sub", "sub_mod"], &["a", "b", "m"], "string",
        "modular subtraction (a - b) mod m of big integers, result in 0..m-1"),
    op("int.mod_mul", &["modular_mul", "mul_mod"], &["a", "b", "m"], "string",
        "modular multiplication (a * b) mod m of big integers, result in 0..m-1"),
    op("int.mod_sqrt", &["modular_sqrt", "sqrt_mod", "tonelli_shanks"], &["a", "p"], "string",
        "modular square root: smaller x with x^2 = a mod prime p (quadratic residue, Tonelli-Shanks)"),
    op("int.crt", &["chinese_remainder", "crt"], &["residues", "moduli"], "string[]",
        "Chinese remainder theorem: x with x = r_i mod m_i for all i, as [x, lcm]; moduli need not be coprime"),
    op("alg.carmichael", &["carmichael_lambda", "reduced_totient"], &["n"], "integer",
        "Carmichael function lambda(n), the exponent of the multiplicative group mod n (reduced totient)"),
    // v2.1.1 Math: fractions and radix (src/math_v2.rs)
    op("frac.from_continued_fraction", &["continued_fraction_to_fraction", "convergent"], &["terms"], "string",
        "exact fraction p/q from continued fraction terms [a0; a1, a2, ...]"),
    op("frac.pow", &["fraction_pow", "fraction_power"], &["fraction", "n"], "string",
        "raise a fraction to an integer power exactly (negative power inverts)"),
    op("frac.cmp", &["fraction_compare", "compare_fractions"], &["a", "b"], "integer",
        "compare two fractions exactly: -1 if a < b, 0 if equal, 1 if a > b"),
    op("base.convert_fraction", &["convert_base_fraction", "radix_fraction"], &["number", "from_base", "to_base", "digits"], "string",
        "convert a number with a fractional part (digits after the radix point) between bases 2 to 36"),
    // v2.2 Numerical methods (src/numeric_v2.rs)
    op("num.root_brent", &["brent_root", "root_find", "zero_brent"], &["{e,v?}", "lo", "hi", "tol?", "max_iter?"], "number",
        "root of an expression f(x) = 0 on a bracket [lo, hi] by Brent's method (fast, never slower than bisection)"),
    op("num.integrate_adaptive", &["adaptive_quadrature", "gauss_kronrod", "quad"], &["{e,v?}", "a", "b", "tol?", "max_intervals?"], "object",
        "definite integral of an expression by adaptive Gauss-Kronrod quadrature with error estimate; limits may be inf"),
    op("alg.poly_roots", &["polynomial_roots", "roots_of_polynomial"], &["coefficients"], "number[][]",
        "all real and complex roots of a polynomial, coefficients highest degree first, as [re, im] pairs"),
    op("cplx.poly_roots", &["complex_polynomial_roots"], &["coefficients"], "number[][]",
        "all roots of a polynomial with complex coefficients [re, im], highest degree first"),
    op("cplx.poly_eval", &["complex_poly_eval", "complex_horner"], &["coefficients", "z"], "number[]",
        "evaluate a polynomial with complex coefficients at a complex point z by Horner's rule"),
    // v2.3 Statistics and probability (src/stats_v2.rs)
    op("stat.quantile_method", &["quantile_method", "percentile_method"], &["values", "q", "method?"], "number",
        "sample quantile with a named method (numpy names: linear default type 7, hazen, weibull, median_unbiased, inverted_cdf ...)"),
    op("stat.weighted_variance", &["weighted_variance", "wvar"], &["values", "weights", "kind?"], "number",
        "weighted variance of values with weights: population, frequency (n - 1 style) or reliability weights"),
    op("stat.bootstrap_ci", &["bootstrap_ci", "bootstrap_interval"], &["values", "statistic?", "confidence?", "resamples?", "seed?"], "object",
        "percentile bootstrap confidence interval of the mean, median, std or variance, reproducible with a seed"),
    op("test.shapiro_wilk", &["shapiro_wilk", "shapiro"], &["values"], "object",
        "Shapiro-Wilk normality test: W statistic and p-value (Royston), small p means not normally distributed"),
    op("prob.gamma_sf", &["gamma_sf"], &["x", "shape", "scale"], "number",
        "gamma distribution survival function P(X > x), upper tail, shape and scale"),
    op("prob.gamma_ppf", &["gamma_ppf", "gamma_quantile"], &["p", "shape", "scale"], "number",
        "gamma distribution quantile (inverse CDF, percent point function) for p with shape and scale"),
    op("prob.beta_sf", &["beta_sf"], &["x", "a", "b"], "number",
        "beta distribution survival function P(X > x) for x in [0, 1]"),
    op("prob.beta_ppf", &["beta_ppf", "beta_quantile"], &["p", "a", "b"], "number",
        "beta distribution quantile (inverse CDF, percent point function) for p"),
    op("prob.exponential_ppf", &["exponential_ppf", "exponential_quantile"], &["p", "rate"], "number",
        "exponential distribution quantile -ln(1 - p) / rate (inverse CDF)"),
    op("prob.lognormal_ppf", &["lognormal_ppf", "lognormal_quantile"], &["p", "mu", "sigma"], "number",
        "lognormal distribution quantile exp(mu + sigma z_p) (inverse CDF), log-space parameters"),
    op("prob.weibull_ppf", &["weibull_ppf", "weibull_quantile"], &["p", "shape", "scale"], "number",
        "Weibull distribution quantile scale (-ln(1 - p))^(1/shape) (inverse CDF)"),
    op("prob.poisson_sf", &["poisson_sf"], &["lambda", "k"], "number",
        "Poisson survival function P(X > k) events given rate lambda, accurate in the far tail"),
    op("prob.binomial_sf", &["binomial_sf"], &["n", "k", "p"], "number",
        "binomial survival function P(X > k) successes in n trials, accurate in the far tail"),
    // v2.4.1 Linear algebra: matrix exponential and rotations (src/rotation_v2.rs)
    op("mat.expm", &["matrix_exponential", "expm"], &["matrix"], "matrix",
        "matrix exponential e^A by scaling and squaring with the 13th order Pade approximant"),
    op("rot.quat_to_matrix", &["quaternion_to_matrix", "quat_to_rotation_matrix"], &["q_wxyz"], "matrix",
        "3x3 rotation matrix of a quaternion [w, x, y, z] (scalar first, normalised)"),
    op("rot.matrix_to_quat", &["rotation_matrix_to_quaternion", "matrix_to_quaternion"], &["matrix"], "number[]",
        "unit quaternion [w, x, y, z] with w >= 0 of a 3x3 rotation matrix"),
    op("rot.euler_to_matrix", &["euler_to_rotation_matrix", "euler_angles_to_matrix"], &["angles", "sequence"], "matrix",
        "rotation matrix from three Euler angles in radians; sequence like xyz (extrinsic) or XYZ (intrinsic), as scipy"),
    op("rot.matrix_to_euler", &["rotation_matrix_to_euler", "euler_angles"], &["matrix", "sequence"], "number[]",
        "Euler angles in radians of a rotation matrix for a sequence like xyz (extrinsic) or ZYX (intrinsic), as scipy"),
    op("rot.quat_multiply", &["quaternion_multiply", "compose_quaternions"], &["q1", "q2"], "number[]",
        "Hamilton product q1 q2 of quaternions [w, x, y, z]: rotation q2 followed by q1"),
    // v2.5 CAD geometry (src/geometry_v2.rs)
    op("predicate.orient2d", &["orient2d", "orientation_test"], &["a", "b", "c"], "integer",
        "exact orientation of three 2D points: 1 counterclockwise, -1 clockwise, 0 collinear (robust predicate)"),
    op("predicate.incircle", &["incircle", "in_circle_test"], &["a", "b", "c", "d"], "integer",
        "exact in-circle test: 1 if point d is inside the circle through a, b, c, -1 outside, 0 on it"),
    op("predicate.point_in_polygon_exact", &["point_in_polygon_boundary", "pip_exact"], &["point", "polygon"], "string",
        "exact point in polygon test reporting inside, outside or boundary (on an edge or vertex)"),
    op("geo.bezier_point", &["bezier_point", "bezier_eval"], &["control_points", "t"], "number[]",
        "point on a Bezier curve of any degree and dimension at parameter t in [0, 1] (de Casteljau)"),
    op("geo.bspline_point", &["bspline_point", "bspline_eval"], &["control_points", "knots", "degree", "t"], "number[]",
        "point on a B-spline curve with a knot vector and degree at parameter t (de Boor)"),
    op("geo.polygon_with_holes", &["polygon_with_holes", "polygon_area_holes"], &["outer", "holes"], "object",
        "area and centroid of a polygon with holes (outer ring minus hole rings, any orientation)"),
    // v2.6 Mechanics and materials (src/mech_v2.rs)
    op("mech.beam_max", &["beam_deflection", "beam_max_deflection"], &["case", "load", "length", "E", "I"], "object",
        "maximum beam deflection, bending moment and shear for a simply supported or cantilever beam with point or uniform load"),
    op("mech.beam_deflection_at", &["beam_deflection_at", "beam_elastic_curve"], &["case", "load", "length", "E", "I", "x"], "number",
        "beam deflection at position x along a simply supported or cantilever beam (elastic curve)"),
    op("mech.mohr_circle", &["mohr_circle", "principal_stresses"], &["sigma_x", "sigma_y", "tau_xy"], "object",
        "Mohr circle of plane stress: principal stresses, maximum in-plane shear stress and principal angle"),
    op("mech.stress_transform", &["stress_transformation", "rotate_stress"], &["sigma_x", "sigma_y", "tau_xy", "theta"], "number[]",
        "plane stress transformation: normal and shear stress on a plane rotated by an angle theta in radians"),
    op("mech.euler_buckling", &["euler_buckling", "critical_buckling_load"], &["E", "I", "length", "K"], "number",
        "Euler critical buckling load of a column, pi^2 E I / (K L)^2, K the effective length factor"),
    op("mech.johnson_buckling", &["johnson_buckling", "column_buckling"], &["yield_strength", "E", "area", "radius_of_gyration", "length", "K"], "object",
        "column buckling load with the Johnson parabola for intermediate slenderness and Euler for long columns"),
    op("mech.helical_spring_rate", &["spring_rate", "coil_spring_stiffness"], &["G", "wire_diameter", "mean_coil_diameter", "active_coils"], "number",
        "stiffness of a helical compression spring, G d^4 / (8 D^3 N)"),
    op("mech.wahl_factor", &["wahl_factor", "spring_stress_correction"], &["spring_index"], "number",
        "Wahl correction factor for helical spring shear stress from the spring index C = D/d"),
    op("mech.spring_shear_stress", &["spring_shear_stress", "coil_spring_stress"], &["force", "mean_coil_diameter", "wire_diameter"], "number",
        "maximum shear stress in a helical spring wire with the Wahl factor"),
    op("mech.fatigue_safety_factor", &["fatigue_safety_factor", "goodman_safety_factor"], &["alternating_stress", "mean_stress", "endurance_limit", "strength", "criterion"], "number",
        "fatigue safety factor by the Goodman, Soderberg or Gerber criterion from alternating and mean stress"),
    // v2.7 Electrical (src/elec_v2.rs)
    op("elec.series_rlc_impedance", &["rlc_impedance", "series_rlc"], &["R", "L", "C", "frequency"], "object",
        "complex impedance of a series RLC circuit at a frequency: real, imaginary part, magnitude and phase angle"),
    op("elec.parallel_impedance", &["parallel_impedance", "impedances_in_parallel"], &["impedances"], "number[]",
        "equivalent impedance of complex impedances [re, im] connected in parallel"),
    op("elec.ac_power", &["ac_power", "power_triangle"], &["voltage_rms", "current_rms", "phase"], "object",
        "AC real, reactive and apparent power and power factor from rms voltage, current and phase angle"),
    op("elec.three_phase_power", &["three_phase_power", "3_phase_power"], &["line_voltage", "line_current", "power_factor"], "object",
        "balanced three-phase real, reactive and apparent power from line voltage, line current and power factor"),
    op("elec.rc_transient", &["rc_charging", "capacitor_charge_voltage"], &["voltage", "R", "C", "time", "mode"], "number",
        "capacitor voltage in an RC circuit at time t after a step, mode charge or discharge"),
    op("elec.rl_transient", &["rl_current", "inductor_current_rise"], &["current", "R", "L", "time", "mode"], "number",
        "inductor current in an RL circuit at time t after a step, mode rise or decay"),
    op("elec.rlc_damping", &["rlc_damping", "damping_ratio_rlc"], &["R", "L", "C", "topology"], "object",
        "resonant frequency, damping ratio, quality factor and damping regime of a series or parallel RLC circuit"),
    op("elec.awg_diameter", &["awg_to_mm", "wire_gauge_diameter"], &["gauge"], "object",
        "diameter in mm and cross-section in mm2 of an American wire gauge (AWG) size"),
    op("elec.mm2_to_awg", &["mm2_to_awg", "area_to_wire_gauge"], &["area_mm2"], "number",
        "American wire gauge AWG number of a conductor cross-section in mm2"),
    op("elec.e_series_nearest", &["preferred_value", "nearest_resistor_value"], &["value", "series"], "number",
        "nearest standard E-series preferred value (E6, E12, E24, E48, E96, E192) for a resistor or capacitor"),
    op("elec.pcb_trace_width", &["trace_width", "pcb_track_width"], &["current", "temperature_rise", "copper_oz", "layer"], "object",
        "PCB trace width for a current and temperature rise by IPC-2221, external or internal layer"),
    // v2.8 Thermodynamics, fluids and chemistry (src/thermo_v2.rs)
    op("fluid.darcy_friction", &["colebrook", "friction_factor"], &["reynolds", "relative_roughness"], "object",
        "Darcy friction factor of pipe flow from Reynolds number and relative roughness: laminar 64/Re or Colebrook, with the flow regime"),
    op("fluid.swamee_jain", &["swamee_jain", "explicit_friction_factor"], &["reynolds", "relative_roughness"], "number",
        "explicit Swamee-Jain approximation of the Colebrook pipe friction factor"),
    op("fluid.pipe_pressure_drop", &["pipe_pressure_drop", "darcy_weisbach"], &["density", "viscosity", "velocity", "diameter", "length", "roughness"], "object",
        "pressure drop and head loss of flow in a pipe by Darcy-Weisbach with the Colebrook friction factor"),
    op("thermo.lmtd", &["lmtd", "log_mean_temperature_difference"], &["delta_t1", "delta_t2"], "number",
        "log mean temperature difference of a heat exchanger from the two end temperature differences"),
    op("thermo.hx_effectiveness", &["effectiveness_ntu", "heat_exchanger_effectiveness"], &["ntu", "capacity_ratio", "arrangement"], "number",
        "heat exchanger effectiveness from NTU and capacity ratio, counterflow or parallel flow (effectiveness-NTU method)"),
    op("thermo.hx_ntu", &["ntu_from_effectiveness", "heat_exchanger_ntu"], &["effectiveness", "capacity_ratio", "arrangement"], "number",
        "number of transfer units NTU needed for a heat exchanger effectiveness, counterflow or parallel flow"),
    op("chem.molar_mass", &["molar_mass", "molecular_weight"], &["formula"], "object",
        "molar mass in g/mol of a chemical formula string like H2SO4, Ca(OH)2 or CuSO4*5H2O, with element counts"),
    op("chem.ph_weak_acid", &["weak_acid_ph", "ph_acid"], &["ka", "concentration"], "number",
        "pH of a weak acid solution from its Ka and concentration (exact, including water)"),
    op("chem.ph_weak_base", &["weak_base_ph", "ph_base"], &["kb", "concentration"], "number",
        "pH of a weak base solution from its Kb and concentration (exact, including water)"),
    op("chem.balance_check", &["balance_equation_check", "reaction_balanced"], &["reactants", "products"], "object",
        "check that a chemical equation is balanced: reactant and product formulas with coefficients, element imbalance"),
    // v2.9 Waves, optics, astronomy and geodesy (src/geo_v2.rs)
    op("geod.vincenty_inverse", &["geodesic_distance", "ellipsoidal_distance"], &["lat1", "lon1", "lat2", "lon2"], "object",
        "geodesic distance in metres and azimuths between two points on the WGS84 ellipsoid (Vincenty inverse)"),
    op("geod.vincenty_direct", &["geodesic_destination", "ellipsoidal_destination"], &["lat", "lon", "azimuth", "distance"], "object",
        "destination point on the WGS84 ellipsoid from a start point, azimuth in degrees and distance in metres (Vincenty direct)"),
    op("geod.latlon_to_utm", &["to_utm", "utm_coordinates"], &["lat", "lon"], "object",
        "convert WGS84 latitude and longitude in degrees to UTM zone, hemisphere, easting and northing"),
    op("geod.utm_to_latlon", &["from_utm", "utm_to_geographic"], &["zone", "hemisphere", "easting", "northing"], "object",
        "convert a UTM zone, hemisphere N or S, easting and northing to WGS84 latitude and longitude in degrees"),
    op("geod.ellipsoid_radii", &["radius_of_curvature", "meridian_radius"], &["lat"], "object",
        "WGS84 meridional and prime vertical radii of curvature at a latitude in degrees"),
    op("optics.doppler_relativistic", &["relativistic_doppler", "redshift_frequency"], &["frequency", "radial_velocity"], "number",
        "observed light frequency for a source receding (positive velocity) or approaching, relativistic Doppler shift"),
    op("optics.thick_lens_focal", &["thick_lens", "lensmaker_thick"], &["refractive_index", "R1", "R2", "thickness"], "number",
        "focal distance of a thick lens in air from refractive index, surface radii and centre thickness (lensmaker equation)"),
    op("astro.kepler_equation", &["kepler_equation", "eccentric_anomaly"], &["mean_anomaly", "eccentricity"], "number",
        "solve Kepler's equation M = E - e sin E for the eccentric anomaly in radians of an elliptic orbit"),
    op("astro.true_anomaly", &["true_anomaly", "anomaly_from_eccentric"], &["eccentric_anomaly", "eccentricity"], "number",
        "true anomaly in radians from the eccentric anomaly and eccentricity of an elliptic orbit"),
    op("astro.orbital_elements", &["orbital_elements", "state_to_elements"], &["position", "velocity", "mu"], "object",
        "classical orbital elements (a, e, inclination, RAAN, argument of periapsis, true anomaly) from position and velocity vectors"),
    // v2.10 Data, networks, colour and time (src/data_v2.rs)
    op("data.crc", &["crc", "crc_checksum"], &["data", "algorithm"], "object",
        "CRC of a string or byte array by a named catalogue algorithm: crc8, crc16_ccitt_false, crc16_xmodem, crc16_modbus, crc32, crc32c, crc64_xz and more"),
    op("data.internet_checksum", &["internet_checksum", "ip_checksum"], &["data"], "integer",
        "RFC 1071 Internet checksum (16-bit one's complement) of a byte array or string, as in IP, TCP and UDP headers"),
    op("data.luhn_valid", &["luhn_check", "credit_card_check"], &["digits"], "boolean",
        "whether a digit string such as a card or IMEI number passes the Luhn mod 10 check"),
    op("data.luhn_digit", &["luhn_check_digit", "mod10_check_digit"], &["digits"], "integer",
        "Luhn mod 10 check digit to append to a digit string"),
    op("net.cidr_split", &["subnet_split", "split_network"], &["cidr", "new_prefix"], "string[]",
        "split an IPv4 or IPv6 CIDR network into subnets of a longer prefix"),
    op("net.cidr_merge", &["cidr_aggregate", "summarize_networks"], &["cidrs"], "string[]",
        "merge IPv4 or IPv6 CIDR networks into the smallest covering set (route summarization, overlaps removed)"),
    op("color.rgb_to_lab", &["rgb_to_cielab", "srgb_to_lab"], &["rgb"], "number[]",
        "CIE L*a*b* colour (D65) of an sRGB colour with channels 0-255"),
    op("color.lab_to_rgb", &["cielab_to_rgb", "lab_to_srgb"], &["lab"], "number[]",
        "sRGB colour with channels 0-255 of a CIE L*a*b* colour (D65); out-of-gamut colours are refused"),
    op("color.rgb_to_oklab", &["oklab", "srgb_to_oklab"], &["rgb"], "number[]",
        "OKLab perceptual colour coordinates of an sRGB colour with channels 0-255"),
    op("color.delta_e_2000", &["ciede2000", "color_difference"], &["lab1", "lab2"], "number",
        "CIEDE2000 colour difference between two CIE L*a*b* colours"),
    // v2.12 Signals and control (src/signal_v2.rs)
    op("signal.biquad_design", &["biquad", "rbj_filter"], &["type", "fs", "f0", "q", "gain_db"], "object",
        "biquad IIR filter coefficients (RBJ cookbook): lowpass, highpass, bandpass, notch, allpass, peaking, lowshelf, highshelf"),
    op("signal.iir_filter", &["lfilter", "apply_filter"], &["b", "a", "x"], "number[]",
        "apply an IIR or FIR digital filter with coefficients b and a to a signal (like scipy lfilter, zero initial state)"),
    op("signal.freq_response", &["freqz", "filter_response"], &["b", "a", "frequencies", "fs"], "object",
        "frequency response of a digital filter: magnitude, magnitude in dB and phase at frequencies in Hz"),
    op("signal.fir_design", &["firwin", "fir_filter_design"], &["numtaps", "cutoff", "fs", "window", "type"], "number[]",
        "design FIR filter taps by the window method: lowpass, highpass, bandpass, bandstop (like scipy firwin)"),
    op("signal.window_kaiser", &["kaiser", "kaiser_window"], &["n", "beta"], "number[]",
        "Kaiser window of n points with shape parameter beta"),
    op("control.first_order_step", &["first_order_response", "rc_step_response"], &["gain", "tau", "t"], "number",
        "step response of a first-order system with gain and time constant tau at time t"),
    op("control.second_order_step", &["second_order_response", "damped_step_response"], &["zeta", "wn", "t"], "number",
        "step response of a second-order system with damping ratio zeta and natural frequency wn at time t"),
    op("control.second_order_metrics", &["overshoot", "settling_time"], &["zeta", "wn"], "object",
        "percent overshoot, peak time, rise time and settling time of a second-order system step response"),
    op("control.pid_step", &["pid", "pid_controller"], &["kp", "ki", "kd", "dt", "error", "state"], "object",
        "one step of a discrete PID controller: output and the new integral and previous-error state"),
    op("control.bode", &["bode", "bode_plot"], &["num", "den", "w"], "object",
        "Bode magnitude in dB and phase in degrees of a continuous transfer function at angular frequencies"),
    // v2.13 CAD standards and mechanical design (src/cad_std_v2.rs)
    op("cad.gear_geometry", &["spur_gear", "gear_dimensions"], &["module", "teeth", "pressure_angle", "profile_shift"], "object",
        "spur gear dimensions from module and tooth count: pitch, base, tip and root diameters, tooth thickness, undercut (ISO 53 rack)"),
    op("cad.gear_center_distance", &["gear_centre_distance", "gear_pair_distance"], &["module", "z1", "z2", "pressure_angle", "x1", "x2"], "object",
        "centre distance and working pressure angle of a meshing spur gear pair, with profile shift"),
    op("cad.thread_limits", &["thread_tolerance", "metric_thread_limits"], &["designation", "class"], "object",
        "ISO 965-1 limits of a metric screw thread such as M12x1.25 6g or 6H: major, pitch and minor diameter limits in mm"),
    op("cad.thread_pitches", &["fine_thread_pitches", "iso_thread_pitches"], &["diameter"], "object",
        "ISO 261 coarse and fine thread pitches for a nominal diameter, with its choice column"),
    op("cad.parallel_key", &["key_size", "keyway_depth"], &["shaft_diameter"], "object",
        "parallel key size b x h and shaft and hub keyway depths for a shaft diameter (IS 2048)"),
    op("cad.keyway_limits", &["keyway_width_tolerance", "keyway_fit"], &["shaft_diameter", "fit"], "object",
        "keyway width limits in the shaft and hub for a running, light drive or force fit"),
    op("cad.bearing_tolerance", &["bearing_bore_tolerance", "iso492_tolerance"], &["diameter", "ring"], "object",
        "rolling bearing bore or outside diameter deviation, normal tolerance class (ISO 492)"),
    op("cad.bearing_fit", &["bearing_shaft_fit", "bearing_housing_fit"], &["diameter", "class"], "object",
        "clearance or interference between a bearing ring and a shaft or housing tolerance class such as k5 or H7"),
    op("cad.gear_module", &["standard_module", "iso54_module"], &["module"], "object",
        "nearest standard gear module (ISO 54 series I and II) and whether a module is standard"),
    op("elec.ampacity", &["cable_current_rating", "ampacity"], &["conductor_area", "arrangement", "ambient_c", "protection", "circuits"], "object",
        "current rating in amperes of a copper PVC cable by cross-section and installation, with ambient and grouping factors (IS 3961)"),
    // Theme v2.18 Finance 2 (docs/THEME_FINANCE2.md).
    op("fin.day_count", &["days_between_convention", "bond_day_count"], &["start", "end", "convention"], "integer",
        "days between two dates YYYY-MM-DD under a day count convention: 30/360, 30/360 US, 30E/360, ACT/360, ACT/365F or ACT/ACT (ISDA)"),
    op("fin.year_fraction", &["yearfrac", "day_count_fraction"], &["start", "end", "convention"], "number",
        "fraction of a year between two dates YYYY-MM-DD under a day count convention: 30/360, 30/360 US, 30E/360, ACT/360, ACT/365F or ACT/ACT (ISDA)"),
    op("fin.xnpv", &["dated_npv", "npv_dates"], &["rate_percent", "flows", "dates"], "number",
        "net present value of cash flows on irregular dates YYYY-MM-DD, discounted from the first date by (1+r)^(days/365), like spreadsheet XNPV"),
    op("fin.xirr", &["dated_irr", "irr_dates"], &["flows", "dates"], "number",
        "annual internal rate of return in percent of cash flows on irregular dates YYYY-MM-DD, like spreadsheet XIRR; of several roots the one nearest 10 percent"),
    op("fin.annuity_due_pv", &["annuity_due_present_value"], &["payment", "rate_percent", "periods"], "number",
        "present value of an annuity due: equal payments at the start of each period, such as rent or a lease paid in advance"),
    op("fin.annuity_due_fv", &["annuity_due_future_value"], &["payment", "rate_percent", "periods"], "number",
        "future value of an annuity due: equal payments at the start of each period"),
    op("fin.accrued_interest", &["bond_accrued_interest"], &["face", "coupon_rate_percent", "last_coupon_date", "settlement_date", "convention"], "number",
        "accrued interest of a bond since its last coupon date up to settlement, from the annual coupon rate and a day count convention"),
    op("fin.bond_ytm", &["yield_to_maturity", "bond_yield"], &["price", "face", "coupon_rate_percent", "periods"], "number",
        "yield to maturity in percent per period that a coupon bond gives at what it costs now"),
    op("fin.bond_duration", &["macaulay_duration", "modified_duration"], &["face", "coupon_rate_percent", "market_rate_percent", "periods"], "object",
        "Macaulay and modified duration in periods of a coupon bond: its sensitivity to rates"),
    op("fin.bond_convexity", &["convexity"], &["face", "coupon_rate_percent", "market_rate_percent", "periods"], "number",
        "convexity of a coupon bond in periods squared: the second-order price change with yield"),
    // Theme v2.19 Geodesy 2 (docs/THEME_GEODESY2.md).
    op("geod.geodesic_inverse", &["karney_inverse", "shortest_path_ellipsoid"], &["lat1", "lon1", "lat2", "lon2"], "object",
        "shortest geodesic on the WGS84 ellipsoid between any two points, nearly antipodal ones too: distance in metres and azimuths in degrees"),
    op("geod.geodesic_direct", &["karney_direct", "geodesic_endpoint"], &["lat", "lon", "azimuth", "distance"], "object",
        "end point and azimuth of a WGS84 geodesic of any length from a start point, azimuth in degrees and distance in metres"),
    op("geod.ups_forward", &["latlon_to_ups", "polar_stereographic"], &["lat", "lon"], "object",
        "convert polar latitude and longitude to Universal Polar Stereographic (UPS) easting and northing with scale and convergence"),
    op("geod.ups_inverse", &["ups_to_latlon", "polar_stereographic_inverse"], &["hemisphere", "easting", "northing"], "object",
        "convert Universal Polar Stereographic (UPS) easting and northing to latitude and longitude in degrees"),
    op("geod.mgrs_encode", &["latlon_to_mgrs", "to_mgrs"], &["lat", "lon", "digits?"], "string",
        "MGRS military grid reference of a WGS84 latitude and longitude, with 0 to 5 digits per coordinate"),
    op("geod.mgrs_decode", &["mgrs_to_latlon", "from_mgrs"], &["reference"], "object",
        "latitude and longitude of the centre of an MGRS military grid square, with its UTM or UPS corner and size"),
    // Theme v2.19 Colour 2 (docs/THEME_GEODESY2.md).
    op("color.lab_to_lch", &["cielab_to_lch", "lab_to_cylindrical"], &["lab"], "number[]",
        "lightness, chroma and hue angle (CIE LCh) of a CIE L*a*b* colour"),
    op("color.lch_to_lab", &["lch_to_cielab"], &["lch"], "number[]",
        "CIE L*a*b* colour of a lightness, chroma and hue angle (LCh)"),
    op("color.rgb_to_xyz", &["srgb_to_xyz", "rgb_to_ciexyz"], &["rgb"], "number[]",
        "CIE XYZ tristimulus values (D65, white Y = 1) of an sRGB colour with channels 0-255"),
    op("color.xyz_to_rgb", &["xyz_to_srgb", "ciexyz_to_rgb"], &["xyz"], "number[]",
        "sRGB colour with channels 0-255 of CIE XYZ tristimulus values (D65, white Y = 1); out-of-gamut colours are refused"),
    op("color.xyz_to_luv", &["xyz_to_cieluv", "cieluv"], &["xyz", "white?"], "number[]",
        "CIE L*u*v* (CIELUV) colour of XYZ tristimulus values, for a white point (default D65)"),
    op("color.luv_to_xyz", &["cieluv_to_xyz"], &["luv", "white?"], "number[]",
        "XYZ tristimulus values of a CIE L*u*v* (CIELUV) colour, for a white point (default D65)"),
    op("color.delta_e_cmc", &["cmc_color_difference", "delta_e_cmc_lc"], &["lab_standard", "lab_sample", "l?", "c?"], "number",
        "CMC l:c colour difference of a sample from a standard in CIE L*a*b*, for textiles (default 2:1)"),
    // Theme v2.20 Thermodynamics 2 (docs/THEME_THERMO2.md).
    op("thermo.ideal_gas_mass", &["gas_mass"], &["pressure_pa", "volume_m3", "temp_k", "molar_mass_g"], "number",
        "mass in kg of an ideal gas from pressure in Pa, volume in m3, temperature in K and molar mass in g/mol"),
    op("thermo.clausius_clapeyron", &["vapor_pressure_change"], &["p1", "t1_k", "t2_k", "latent_heat_molar"], "number",
        "vapour pressure at a second temperature from one known point and the molar latent heat in J/mol (Clausius-Clapeyron)"),
    op("thermo.antoine_pressure", &["antoine_equation", "antoine_vapor_pressure"], &["a", "b", "c", "temperature"], "number",
        "vapour pressure from Antoine coefficients (log10 form) at a temperature, in the units of the coefficients"),
    op("thermo.antoine_temperature", &["antoine_boiling_point"], &["a", "b", "c", "pressure"], "number",
        "boiling temperature at a pressure from Antoine coefficients (log10 form), in the units of the coefficients"),
    op("thermo.saturation_vapor_pressure", &["magnus_formula", "saturated_vapor_pressure"], &["temp_c", "over?"], "number",
        "saturation vapour pressure of water in Pa over liquid water or ice at a temperature in degrees Celsius (Magnus formula, WMO)"),
    op("thermo.dew_point", &["dewpoint", "dew_point_magnus"], &["temp_c", "relative_humidity"], "number",
        "dew point in degrees Celsius from air temperature and relative humidity in percent"),
    op("thermo.relative_humidity", &["rh_from_dew_point"], &["temp_c", "dew_point_c"], "number",
        "relative humidity in percent from air temperature and dew point in degrees Celsius"),
    op("thermo.humidity_ratio", &["mixing_ratio", "absolute_humidity_ratio"], &["temp_c", "relative_humidity", "pressure_pa?"], "number",
        "humidity ratio of moist air in kg water per kg dry air from temperature in degrees Celsius, relative humidity and pressure (psychrometrics)"),
    op("thermo.moist_air_density", &["humid_air_density", "air_density"], &["temp_c", "relative_humidity", "pressure_pa?"], "number",
        "density of humid air in kg/m3 from temperature in degrees Celsius, relative humidity and pressure"),
    op("thermo.wet_bulb", &["wet_bulb_temperature"], &["temp_c", "relative_humidity", "pressure_pa?"], "number",
        "wet-bulb temperature in degrees Celsius from air temperature, relative humidity and pressure (psychrometer equation)"),
    // Theme v2.22 Dates and durations (docs/THEME_DATES.md).
    op("date.parse", &["date_parse", "parse_date"], &["date"], "object",
        "read an ISO 8601 date or timestamp into year, month, day, weekday, ISO week, day of year, quarter, time and UTC offset"),
    op("date.format", &["date_format", "strftime"], &["date", "pattern"], "string",
        "write a date or timestamp with a strftime pattern such as %d %B %Y"),
    op("date.add", &["date_add", "add_days", "days_after_date"], &["start", "amount", "unit?"], "string",
        "date a number of days, weeks, months or years after or before a date (also hours, minutes, seconds or an ISO duration)"),
    op("date.diff", &["date_diff", "days_between_dates"], &["start", "end", "unit?"], "number",
        "number of days between two dates, or weeks, hours, minutes, seconds, complete months or years"),
    op("date.age", &["date_age", "age_on"], &["birth", "on"], "object",
        "age on a date in complete years, months and days"),
    op("date.weekday", &["day_of_week"], &["date"], "string",
        "day of the week of a date (Monday to Sunday)"),
    op("date.next_weekday", &["following_weekday"], &["date", "weekday", "count?"], "string",
        "next or previous given weekday after a date"),
    op("date.nth_weekday", &["nth_weekday_of_month"], &["year", "month", "weekday", "n"], "string",
        "date of the n-th or last given weekday of a month"),
    op("date.iso_week", &["week_number"], &["date"], "object",
        "ISO 8601 week number and week year of a date"),
    op("date.from_iso_week", &["iso_week_date", "week_to_date"], &["year", "week", "weekday?"], "string",
        "date of the Monday or another weekday of an ISO 8601 calendar week"),
    op("date.day_of_year", &["ordinal_day", "day_number_of_year"], &["date"], "integer",
        "day of the year of a date, 1 to 366"),
    op("date.from_day_of_year", &["ordinal_date"], &["year", "day"], "string",
        "date of the n-th day of a year"),
    op("date.month_end", &["end_of_month"], &["date"], "string",
        "last day of the month of a date"),
    op("date.business_days", &["networkdays", "workdays_between"], &["start", "end", "holidays?", "weekend?"], "integer",
        "number of working days from one date to another, both included, without weekends and holidays"),
    op("date.add_business_days", &["workday", "add_working_days"], &["start", "count", "holidays?", "weekend?"], "string",
        "date a number of working days after or before a date, skipping weekends and holidays"),
    op("date.easter", &["easter_sunday"], &["year", "church?"], "string",
        "date of Easter Sunday, western or orthodox"),
    op("date.julian_day", &["julian_date"], &["date"], "number",
        "astronomical Julian day number of a date and time in UTC"),
    op("date.from_julian_day", &["julian_to_date"], &["julian_day"], "string",
        "calendar date and time of a Julian day number"),
    op("date.to_unix", &["unix_timestamp"], &["date"], "number",
        "Unix timestamp (seconds since 1970) of a date and time"),
    op("date.from_unix", &["unix_to_date"], &["seconds", "offset?"], "string",
        "date and time of a Unix timestamp, at a UTC offset"),
    op("date.to_offset", &["convert_offset"], &["date", "offset"], "string",
        "same moment written at another UTC offset"),
    op("date.duration_parse", &["parse_duration", "hms_to_seconds"], &["text"], "number",
        "seconds in a duration written as 1 h 30 min, 01:30:00 or PT1H30M"),
    op("date.duration_format", &["format_duration", "seconds_to_hms"], &["seconds", "style?"], "string",
        "write seconds as days, hours, minutes and seconds, as a clock (h:mm:ss) or as ISO 8601"),
    // Theme v2.23 Hashes and encodings (docs/THEME_HASHES.md).
    op("hash.md5", &["md5"], &["data", "form?"], "string",
        "MD5 digest of text or bytes in hexadecimal (broken: for checksums only)"),
    op("hash.sha1", &["sha1"], &["data", "form?"], "string",
        "SHA-1 digest of text or bytes in hexadecimal (broken: for checksums only)"),
    op("hash.sha256", &["sha256"], &["data", "form?"], "string",
        "SHA-256 digest of text or bytes in hexadecimal"),
    op("hash.sha384", &["sha384"], &["data", "form?"], "string",
        "SHA-384 digest of text or bytes in hexadecimal"),
    op("hash.sha512", &["sha512"], &["data", "form?"], "string",
        "SHA-512 digest of text or bytes in hexadecimal"),
    op("hash.sha3_256", &["sha3_256"], &["data", "form?"], "string",
        "SHA3-256 digest (Keccak, FIPS 202) of text or bytes in hexadecimal"),
    op("hash.sha3_512", &["sha3_512"], &["data", "form?"], "string",
        "SHA3-512 digest (Keccak, FIPS 202) of text or bytes in hexadecimal"),
    op("hash.blake2b", &["blake2b"], &["data", "size?", "form?"], "string",
        "BLAKE2b digest of 1 to 64 bytes in hexadecimal"),
    op("hash.hmac", &["hmac"], &["key", "data", "algorithm?", "form?"], "string",
        "HMAC message authentication code with a key (SHA-256 by default)"),
    op("hash.fnv1a", &["fnv1a"], &["data", "bits?", "form?"], "string",
        "FNV-1a hash of 32 or 64 bits, fast and not cryptographic"),
    op("enc.base16_encode", &["hex_encode"], &["data", "form?"], "string",
        "write text as hexadecimal bytes (base16)"),
    op("enc.base16_decode", &["hex_decode"], &["text", "form?"], "string",
        "read hexadecimal bytes (base16) back into text"),
    op("enc.base32_encode", &["base32_encode"], &["data", "form?"], "string",
        "Base32 encode text or bytes (RFC 4648)"),
    op("enc.base32_decode", &["base32_decode"], &["text", "form?"], "string",
        "Base32 decode to text or bytes"),
    op("enc.base58_encode", &["base58_encode"], &["data", "form?"], "string",
        "Base58 encode text or bytes (Bitcoin alphabet)"),
    op("enc.base58_decode", &["base58_decode"], &["text", "form?"], "string",
        "Base58 decode to text or bytes (Bitcoin alphabet)"),
    op("enc.base64_encode", &["base64_encode"], &["data", "form?"], "string",
        "Base64 encode text or bytes"),
    op("enc.base64_decode", &["base64_decode"], &["text", "form?"], "string",
        "Base64 decode to text or bytes"),
    op("enc.base64url_encode", &["base64url_encode"], &["data", "form?"], "string",
        "Base64url encode text or bytes, safe in URLs and file names, without padding"),
    op("enc.base64url_decode", &["base64url_decode"], &["text", "form?"], "string",
        "Base64url decode (URL-safe Base64, JWT parts) to text or bytes"),
    op("enc.percent_encode", &["url_encode"], &["data", "form?"], "string",
        "percent-encode text for a URL (RFC 3986)"),
    op("enc.percent_decode", &["url_decode"], &["text", "form?"], "string",
        "decode percent-encoded URL text"),
];

const fn op(
    opcode: &'static str,
    aliases: &'static [&'static str],
    args: &'static [&'static str],
    returns: &'static str,
    summary: &'static str,
) -> OperationSpec {
    OperationSpec { opcode, aliases, args, returns, summary, source: OperationSource::BuiltIn }
}

/// Curated phrases for common CAD requests. Every word of a phrase must appear
/// in the query.
const CAD_HINTS: &[(&str, &str)] = &[
    ("line intersection", "geo.line_intersection"),
    ("intersection of lines", "geo.line_intersection"),
    ("intersection point", "geo.line_intersection"),
    ("segment intersection point", "geo.segment_intersection"),
    ("line circle intersection", "geo.line_circle_intersection"),
    ("circle circle intersection", "geo.circle_circle_intersection"),
    ("two circles intersect points", "geo.circle_circle_intersection"),
    ("circle through three points", "geo.circle_from_3_points"),
    ("circle from 3 points", "geo.circle_from_3_points"),
    ("tangent points", "geo.tangent_points"),
    ("tangent line circle", "geo.tangent_points"),
    ("fillet", "geo.fillet"),
    ("closest point segment", "geo.closest_point_on_segment"),
    ("nearest point segment", "geo.closest_point_on_segment"),
    ("bulge", "geo.bulge_to_arc"),
    ("dxf arc", "geo.bulge_to_arc"),
    ("rotate points", "geo.rotate_points"),
    ("scale points", "geo.scale_points"),
    ("mirror points", "geo.mirror_points"),
    ("reflect points", "geo.mirror_points"),
    ("translate points", "geo.translate_points"),
    ("move points", "geo.translate_points"),
    ("bolt circle", "geo.bolt_circle"),
    ("pitch circle", "geo.bolt_circle"),
    ("hole pattern circle", "geo.bolt_circle"),
    ("grid pattern", "geo.grid_points"),
    ("rectangular pattern", "geo.grid_points"),
    ("hole grid", "geo.grid_points"),
    ("convex hull", "geo.convex_hull"),
    ("angle at vertex", "geo.vertex_angle"),
    ("angle between three points", "geo.vertex_angle"),
    ("segment arc intersection", "geo.segment_arc_intersection"),
    ("line arc intersection", "geo.segment_arc_intersection"),
    ("arc arc intersection", "geo.arc_arc_intersection"),
    ("two arcs intersect", "geo.arc_arc_intersection"),
    ("arc through three points", "geo.arc_from_3_points"),
    ("arc from 3 points", "geo.arc_from_3_points"),
    ("arc endpoints", "geo.arc_endpoints"),
    ("start end point of arc", "geo.arc_endpoints"),
    ("distance point arc", "geo.point_arc_distance"),
    ("chamfer", "geo.chamfer"),
    ("offset polygon", "geo.offset_polygon"),
    ("polygon offset", "geo.offset_polygon"),
    ("offset polyline", "geo.offset_polyline"),
    ("parallel line offset", "geo.offset_polyline"),
    ("polyline length bulge", "geo.bulge_polyline_length"),
    ("lwpolyline length", "geo.bulge_polyline_length"),
    ("polyline area bulge", "geo.bulge_polyline_area"),
    ("lwpolyline area", "geo.bulge_polyline_area"),
    ("distance point segment", "geo.point_segment_distance"),
    ("distance between segments", "geo.segment_distance"),
    ("clearance between segments", "geo.segment_distance"),
    ("it tolerance", "cad.it_tolerance"),
    ("standard tolerance grade", "cad.it_tolerance"),
    ("shaft tolerance", "cad.shaft_limits"),
    ("shaft limit deviations", "cad.shaft_limits"),
    ("hole tolerance", "cad.hole_limits"),
    ("hole limit deviations", "cad.hole_limits"),
    ("limits and fits", "cad.fit"),
    ("iso fit", "cad.fit"),
    ("fit clearance interference", "cad.fit"),
    ("tolerance stack", "cad.tolerance_stack"),
    ("stack up", "cad.tolerance_stack"),
    ("mm to inch fraction", "unit.mm_to_inch_fraction"),
    ("inch fraction", "unit.mm_to_inch_fraction"),
    ("inch fraction to mm", "unit.inch_fraction_to_mm"),
    ("degrees minutes seconds", "unit.deg_to_dms"),
    ("dms to degrees", "unit.dms_to_deg"),
    ("minutes seconds to decimal", "unit.dms_to_deg"),
    ("bend allowance", "cad.bend_allowance"),
    ("bend deduction", "cad.bend_deduction"),
    ("flat length", "cad.sheet_flat_length"),
    ("flat pattern", "cad.sheet_flat_length"),
    ("sheet metal blank", "cad.sheet_flat_length"),
    ("k factor", "cad.k_factor"),
    ("metric thread", "cad.metric_thread"),
    ("thread pitch", "cad.metric_thread"),
    ("tap drill", "cad.metric_thread"),
    ("tensile stress area", "cad.metric_thread"),
    ("clearance hole", "cad.clearance_hole"),
    ("bolt torque", "cad.bolt_torque"),
    ("tightening torque", "cad.bolt_torque"),
    ("moment of inertia polygon", "geo.polygon_section"),
    ("second moment of area", "geo.polygon_section"),
    ("rectangle section", "geo.rect_section"),
    ("rectangular section", "geo.rect_section"),
    ("tube section", "geo.circle_section"),
    ("round section", "geo.circle_section"),
    ("circular section", "geo.circle_section"),
    ("i beam section", "geo.i_section"),
    ("i section", "geo.i_section"),
    ("section properties", "geo.polygon_section"),
    ("plane through three points", "geo.plane_from_3_points"),
    ("plane from 3 points", "geo.plane_from_3_points"),
    ("distance point plane", "geo.point_plane_distance"),
    ("distance from point to plane", "geo.point_plane_distance"),
    ("project point onto plane", "geo.project_point_plane"),
    ("line plane intersection", "geo.line_plane_intersection"),
    ("line intersects plane", "geo.line_plane_intersection"),
    ("intersection of line and plane", "geo.line_plane_intersection"),
    ("plane plane intersection", "geo.plane_plane_intersection"),
    ("intersection of two planes", "geo.plane_plane_intersection"),
    ("3d segment distance", "geo.segment_distance3d"),
    ("distance between 3d segments", "geo.segment_distance3d"),
    ("skew lines distance", "geo.segment_distance3d"),
    ("rotate about axis", "geo.rotate_points3d"),
    ("rotate points 3d", "geo.rotate_points3d"),
    ("mesh volume", "geo.mesh_properties"),
    ("stl volume", "geo.mesh_properties"),
    ("mesh properties", "geo.mesh_properties"),
    ("mass properties", "geo.mesh_properties"),
    ("volume of mesh", "geo.mesh_properties"),
    ("volume of stl", "geo.mesh_properties"),
    // v2.16: requests the CAD word matcher used to settle
    ("interference fit", "cad.fit"),
    ("angle to dms", "unit.deg_to_dms"),
    ("line segments intersect", "geo.segment_intersection"),
    ("two circles intersect", "geo.circle_circle_intersection"),
];

fn tokens(text: &str) -> Vec<String> {
    text.to_ascii_lowercase()
        .split(|c: char| !c.is_ascii_alphanumeric())
        .filter(|t| !t.is_empty())
        .map(str::to_owned)
        .collect()
}

/// `CAD_HINTS` with each phrase split into words once.
fn hint_words() -> &'static [(Vec<String>, &'static str)] {
    static WORDS: OnceLock<Vec<(Vec<String>, &'static str)>> = OnceLock::new();
    WORDS.get_or_init(|| CAD_HINTS.iter().map(|(phrase, opcode)| (tokens(phrase), *opcode)).collect())
}

fn cad_spec(opcode: &str) -> Option<&'static OperationSpec> {
    static TABLE: OnceLock<HashMap<&'static str, &'static OperationSpec>> = OnceLock::new();
    TABLE.get_or_init(|| first_by_opcode(V15_CAD_OPERATIONS)).get(opcode).copied()
}

fn v2_spec(opcode: &str) -> Option<&'static OperationSpec> {
    static TABLE: OnceLock<HashMap<&'static str, &'static OperationSpec>> = OnceLock::new();
    TABLE.get_or_init(|| first_by_opcode(V2_OPERATIONS)).get(opcode).copied()
}

/// Opcode -> spec, the first spec where an opcode repeats, which is what the
/// linear `find` these lookups replaced (v2.15; `yk.spec` called them up to
/// four times per request over 57 + 127 entries) returned.
fn first_by_opcode(specs: &'static [OperationSpec]) -> HashMap<&'static str, &'static OperationSpec> {
    let mut table = HashMap::new();
    for spec in specs {
        table.entry(spec.opcode).or_insert(spec);
    }
    table
}

/// Operations added after v1.4: the v1.5 CAD layer, then the v2 themes.
fn added_operations() -> impl Iterator<Item = &'static OperationSpec> {
    V15_CAD_OPERATIONS.iter().chain(V2_OPERATIONS.iter())
}

fn cad_resolve(name: &str) -> Option<&'static OperationSpec> {
    let raw = name.trim();
    added_operations()
        .find(|spec| spec.opcode == raw || spec.aliases.contains(&raw))
        .or_else(|| {
            added_operations().find(|spec| {
                spec.opcode.eq_ignore_ascii_case(raw)
                    || spec.aliases.iter().any(|alias| alias.eq_ignore_ascii_case(raw))
            })
        })
}

pub fn capability_code(opcode: &str) -> &'static str {
    if cad_spec(opcode).is_some() {
        "d"
    } else if v2_spec(opcode).is_some() {
        // Exact big-integer and rational results, as the frozen int./dec./base. families.
        if ["int.", "dec.", "base.", "disc.", "frac."].iter().any(|f| opcode.starts_with(f)) { "ed" } else { "d" }
    } else {
        legacy::capability_code(opcode)
    }
}

/// Fixed-size constructions are `1`; operations over a point list are linear.
pub fn cost_code(opcode: &str) -> &'static str {
    match opcode {
        "geo.rotate_points" | "geo.scale_points" | "geo.mirror_points" | "geo.translate_points"
        | "geo.convex_hull" | "geo.bolt_circle" | "geo.grid_points" | "geo.offset_polygon"
        | "geo.offset_polyline" | "geo.bulge_polyline_length" | "geo.bulge_polyline_area"
        | "cad.tolerance_stack" | "cad.sheet_flat_length" | "geo.polygon_section"
        | "geo.rotate_points3d" | "geo.mesh_properties" | "alg.primes_up_to" | "alg.nth_prime" => "n",
        "num.root_brent" | "num.integrate_adaptive" | "alg.poly_roots" | "cplx.poly_roots" | "int.mod_sqrt" => "h",
        "int.crt" | "cplx.poly_eval" | "frac.from_continued_fraction" | "base.convert_fraction"
        | "stat.quantile_method" | "stat.weighted_variance" | "test.shapiro_wilk" | "elec.parallel_impedance" => "n",
        "stat.bootstrap_ci" | "prob.gamma_ppf" | "prob.beta_ppf" | "mat.expm" | "fluid.darcy_friction" | "fluid.pipe_pressure_drop" | "chem.ph_weak_acid" | "chem.ph_weak_base" => "h",
        "chem.molar_mass" | "chem.balance_check" => "n",
        "geod.vincenty_inverse" | "geod.vincenty_direct" | "astro.kepler_equation" => "h",
        "data.crc" | "data.internet_checksum" | "data.luhn_valid" | "data.luhn_digit" | "net.cidr_split" | "net.cidr_merge" => "n",
        "signal.iir_filter" | "signal.freq_response" | "signal.fir_design" | "signal.window_kaiser" | "control.bode" => "n",
        "control.second_order_metrics" => "h",
        "fin.xnpv" | "fin.bond_duration" | "fin.bond_convexity" => "n",
        "fin.xirr" | "fin.bond_ytm" => "h",
        "geod.geodesic_inverse" | "geod.geodesic_direct" => "h",
        "thermo.wet_bulb" => "h",
        "date.business_days" | "date.add_business_days" => "n",
        "hash.md5" | "hash.sha1" | "hash.sha256" | "hash.sha384" | "hash.sha512" | "hash.sha3_256" | "hash.sha3_512" | "hash.blake2b" | "hash.hmac" | "hash.fnv1a" | "enc.base16_encode" | "enc.base16_decode" | "enc.base32_encode" | "enc.base32_decode" | "enc.base58_encode" | "enc.base58_decode" | "enc.base64_encode" | "enc.base64_decode" | "enc.base64url_encode" | "enc.base64url_decode" | "enc.percent_encode" | "enc.percent_decode" => "n",
        _ if cad_spec(opcode).is_some() || v2_spec(opcode).is_some() => "1",
        _ => legacy::cost_code(opcode),
    }
}

// BEGIN GENERATED V15_SIGNATURES
pub const V15_SIGNATURES: &[(&str, &[&str])] = &[
    ("alg.arithmetic_sum", &["first_term", "common_diff", "n_terms"]),
    ("alg.catalan", &["n"]),
    ("alg.ceil_div", &["dividend", "divisor"]),
    ("alg.combination_exact", &["n", "k"]),
    ("alg.crt_pair", &["residue1", "modulus1", "residue2", "modulus2"]),
    ("alg.divisor_count", &["n"]),
    ("alg.divisor_sum", &["n"]),
    ("alg.divisors", &["n"]),
    ("alg.double_factorial", &["n"]),
    ("alg.ext_gcd", &["a", "b"]),
    ("alg.factorial", &["n"]),
    ("alg.fibonacci", &["n"]),
    ("alg.floor_div", &["dividend", "divisor"]),
    ("alg.gcd_many", &["integers"]),
    ("alg.geometric_sum", &["first_term", "ratio", "n_terms"]),
    ("alg.harmonic_number", &["n"]),
    ("alg.is_prime", &["n"]),
    ("alg.lcm_many", &["integers"]),
    ("alg.lucas", &["n"]),
    ("alg.mobius", &["n"]),
    ("alg.mod_inverse", &["a", "modulus"]),
    ("alg.mod_pow", &["base", "exponent", "modulus"]),
    ("alg.next_prime", &["n"]),
    ("alg.permutation_exact", &["n", "k"]),
    ("alg.poly_derivative", &["coeffs_desc"]),
    ("alg.poly_eval", &["coeffs_desc", "x"]),
    ("alg.poly_integral", &["coeffs_desc"]),
    ("alg.prev_prime", &["n"]),
    ("alg.prime_count", &["n"]),
    ("alg.prime_factors", &["n"]),
    ("alg.quadratic_roots", &["a", "b", "c"]),
    ("alg.square_pyramidal", &["n"]),
    ("alg.stirling2", &["n", "k"]),
    ("alg.synthetic_div", &["coeffs_desc", "root"]),
    ("alg.totient", &["n"]),
    ("alg.triangular", &["n"]),
    ("cplx.abs", &["z"]),
    ("cplx.add", &["z1", "z2"]),
    ("cplx.approx_eq", &["z1", "z2", "tolerance"]),
    ("cplx.arg", &["z"]),
    ("cplx.conj", &["z"]),
    ("cplx.cos", &["z"]),
    ("cplx.cosh", &["z"]),
    ("cplx.div", &["z1", "z2"]),
    ("cplx.exp", &["z"]),
    ("cplx.from_imag", &["im"]),
    ("cplx.from_polar", &["r", "theta_rad"]),
    ("cplx.from_polar_deg", &["r", "theta_deg"]),
    ("cplx.from_real", &["re"]),
    ("cplx.is_imag", &["z"]),
    ("cplx.is_real", &["z"]),
    ("cplx.ln", &["z"]),
    ("cplx.mul", &["z1", "z2"]),
    ("cplx.norm_sq", &["z"]),
    ("cplx.normalize", &["z"]),
    ("cplx.phase_deg", &["z"]),
    ("cplx.pow_int", &["z", "n"]),
    ("cplx.pow_real", &["z", "p"]),
    ("cplx.recip", &["z"]),
    ("cplx.rotate", &["z", "angle_rad"]),
    ("cplx.rotate_deg", &["z", "angle_deg"]),
    ("cplx.scale", &["z", "factor"]),
    ("cplx.sin", &["z"]),
    ("cplx.sinh", &["z"]),
    ("cplx.sqrt", &["z"]),
    ("cplx.sub", &["z1", "z2"]),
    ("cplx.tan", &["z"]),
    ("cplx.tanh", &["z"]),
    ("cplx.to_polar", &["z"]),
    ("cplx.to_polar_deg", &["z"]),
    ("eng.capacitance_parallel", &["capacitances_f"]),
    ("eng.capacitance_series", &["capacitances_f"]),
    ("eng.conductance", &["resistance_ohm"]),
    ("eng.current_divider_two", &["total_current_a", "r1_ohm", "r2_ohm"]),
    ("eng.dynamic_pressure", &["density_kg_m3", "velocity_m_s"]),
    ("eng.efficiency", &["output", "input"]),
    ("eng.energy_capacitor", &["capacitance_f", "voltage_v"]),
    ("eng.energy_inductor", &["inductance_h", "current_a"]),
    ("eng.flow_rate", &["area_m2", "velocity_m_s"]),
    ("eng.gear_ratio", &["driven_teeth", "driver_teeth"]),
    ("eng.heat_power", &["heat_j", "time_s"]),
    ("eng.hydraulic_power", &["density_kg_m3", "gravity_m_s2", "flow_rate_m3_s", "head_m"]),
    ("eng.ideal_gas_pressure", &["moles", "temperature_k", "volume_m3"]),
    ("eng.ideal_gas_volume", &["moles", "temperature_k", "pressure_pa"]),
    ("eng.impedance_rc", &["resistance_ohm", "reactance_ohm"]),
    ("eng.impedance_rl", &["resistance_ohm", "reactance_ohm"]),
    ("eng.mechanical_advantage", &["output_force", "input_force"]),
    ("eng.ohm_current", &["voltage_v", "resistance_ohm"]),
    ("eng.ohm_resistance", &["voltage_v", "current_a"]),
    ("eng.ohm_voltage", &["current_a", "resistance_ohm"]),
    ("eng.power_ir", &["current_a", "resistance_ohm"]),
    ("eng.power_vi", &["voltage_v", "current_a"]),
    ("eng.power_vr", &["voltage_v", "resistance_ohm"]),
    ("eng.rc_tau", &["resistance_ohm", "capacitance_f"]),
    ("eng.reactance_capacitive", &["frequency_hz", "capacitance_f"]),
    ("eng.reactance_inductive", &["frequency_hz", "inductance_h"]),
    ("eng.resistance_parallel", &["resistances_ohm"]),
    ("eng.resistance_series", &["resistances_ohm"]),
    ("eng.reynolds", &["density_kg_m3", "velocity_m_s", "length_m", "viscosity_pa_s"]),
    ("eng.rl_tau", &["inductance_h", "resistance_ohm"]),
    ("eng.spring_constant", &["force_n", "displacement_m"]),
    ("eng.strain", &["delta_length", "length"]),
    ("eng.stress", &["force_n", "area_m2"]),
    ("eng.thermal_energy", &["mass_kg", "specific_heat_j_kg_k", "delta_t_k"]),
    ("eng.voltage_divider", &["vin_v", "r1_ohm", "r2_ohm"]),
    ("eng.young_modulus", &["stress_pa", "strain"]),
    ("mat.adjugate", &["matrix"]),
    ("mat.cholesky", &["matrix"]),
    ("mat.cofactor", &["matrix", "row", "col"]),
    ("mat.col", &["matrix", "index"]),
    ("mat.col_mean", &["matrix"]),
    ("mat.concat_cols", &["a", "b"]),
    ("mat.concat_rows", &["a", "b"]),
    ("mat.condition_inf", &["matrix"]),
    ("mat.diag_extract", &["matrix"]),
    ("mat.flatten", &["matrix"]),
    ("mat.hadamard", &["a", "b"]),
    ("mat.is_diagonal", &["matrix"]),
    ("mat.is_identity", &["matrix"]),
    ("mat.is_lower_triangular", &["matrix"]),
    ("mat.is_square", &["matrix"]),
    ("mat.is_symmetric", &["matrix"]),
    ("mat.is_upper_triangular", &["matrix"]),
    ("mat.lu", &["matrix"]),
    ("mat.max_abs", &["matrix"]),
    ("mat.mean", &["matrix"]),
    ("mat.minor", &["matrix", "row", "col"]),
    ("mat.norm1", &["matrix"]),
    ("mat.norm_inf", &["matrix"]),
    ("mat.power", &["matrix", "exponent"]),
    ("mat.qr", &["matrix"]),
    ("mat.rank", &["matrix"]),
    ("mat.reshape", &["values", "rows", "cols"]),
    ("mat.row", &["matrix", "index"]),
    ("mat.row_mean", &["matrix"]),
    ("mat.solve", &["a", "b"]),
    ("mat.swap_cols", &["matrix", "col_a", "col_b"]),
    ("mat.swap_rows", &["matrix", "row_a", "row_b"]),
    ("num.absolute_error", &["exact", "approx"]),
    ("num.argmax", &["values"]),
    ("num.argmin", &["values"]),
    ("num.backward_diff", &["samples", "step"]),
    ("num.central_diff", &["samples", "step"]),
    ("num.cumulative_trapezoid", &["x_values", "y_values"]),
    ("num.euler_ode", &["expr", "x0", "y0", "x_end", "n_steps"]),
    ("num.false_position", &["expr", "lower", "upper"]),
    ("num.forward_diff", &["samples", "step"]),
    ("num.geomspace", &["start", "stop", "count"]),
    ("num.integrate_midpoint", &["expr", "lower", "upper", "n_intervals"]),
    ("num.integrate_simpson_expr", &["expr", "lower", "upper", "n_intervals"]),
    ("num.interpolate_lagrange", &["x_nodes", "y_nodes", "x_query"]),
    ("num.interpolate_linear", &["x_nodes_asc", "y_nodes", "x_query"]),
    ("num.linspace", &["start", "stop", "count"]),
    ("num.logspace", &["start_exp", "stop_exp", "count"]),
    ("num.newton_forward_step", &["x", "f_x", "df_x", "damping"]),
    ("num.percent_error", &["exact", "approx"]),
    ("num.relative_error", &["exact", "approx"]),
    ("num.richardson_derivative", &["expr", "x", "h"]),
    ("num.rk4_ode", &["expr", "x0", "y0", "x_end", "n_steps"]),
    ("num.root_mean_square_error", &["actual", "predicted"]),
    ("num.secant", &["expr", "x0", "x1"]),
    ("num.second_derivative_expr", &["expr", "x", "h"]),
    ("num.trapezoid_uniform", &["samples", "step"]),
    ("phys.acceleration", &["delta_velocity_m_s", "time_s"]),
    ("phys.centripetal_accel", &["velocity_m_s", "radius_m"]),
    ("phys.centripetal_force", &["mass_kg", "velocity_m_s", "radius_m"]),
    ("phys.de_broglie", &["momentum_kg_m_s"]),
    ("phys.density", &["mass_kg", "volume_m3"]),
    ("phys.efficiency", &["output", "input"]),
    ("phys.escape_velocity", &["mass_kg", "radius_m"]),
    ("phys.force", &["mass_kg", "acceleration_m_s2"]),
    ("phys.frequency_from_period", &["period_s"]),
    ("phys.grav_force", &["mass1_kg", "mass2_kg", "distance_m"]),
    ("phys.hooke_force", &["spring_k_n_m", "displacement_m"]),
    ("phys.impulse", &["force_n", "time_s"]),
    ("phys.kinematic_s", &["initial_velocity_m_s", "acceleration_m_s2", "time_s"]),
    ("phys.kinematic_v", &["initial_velocity_m_s", "acceleration_m_s2", "time_s"]),
    ("phys.kinematic_v2", &["initial_velocity_m_s", "acceleration_m_s2", "distance_m"]),
    ("phys.kinetic_energy", &["mass_kg", "velocity_m_s"]),
    ("phys.mass_energy", &["mass_kg"]),
    ("phys.momentum", &["mass_kg", "velocity_m_s"]),
    ("phys.orbital_period", &["mass_kg", "radius_m"]),
    ("phys.orbital_velocity", &["mass_kg", "radius_m"]),
    ("phys.period_from_frequency", &["frequency_hz"]),
    ("phys.photon_energy", &["frequency_hz"]),
    ("phys.potential_energy", &["mass_kg", "gravity_m_s2", "height_m"]),
    ("phys.power", &["work_j", "time_s"]),
    ("phys.pressure", &["force_n", "area_m2"]),
    ("phys.projectile_max_height", &["velocity_m_s", "angle_rad"]),
    ("phys.projectile_range", &["velocity_m_s", "angle_rad", "gravity_m_s2"]),
    ("phys.projectile_time", &["velocity_m_s", "angle_rad"]),
    ("phys.speed", &["distance_m", "time_s"]),
    ("phys.spring_energy", &["spring_k_n_m", "displacement_m"]),
    ("phys.torque", &["radius_m", "force_n", "angle_rad"]),
    ("phys.wave_speed", &["frequency_hz", "wavelength_m"]),
    ("phys.weight", &["mass_kg", "gravity_m_s2"]),
    ("phys.work", &["force_n", "distance_m", "angle_rad"]),
    ("prob.bayes_negative", &["prior", "sensitivity", "specificity"]),
    ("prob.bayes_positive", &["prior", "sensitivity", "specificity"]),
    ("prob.bernoulli_mean", &["p"]),
    ("prob.bernoulli_pmf", &["x_0_or_1", "p"]),
    ("prob.bernoulli_variance", &["p"]),
    ("prob.binary_cross_entropy", &["y_true", "p_pred"]),
    ("prob.binomial_mean", &["n_trials", "p"]),
    ("prob.binomial_variance", &["n_trials", "p"]),
    ("prob.complement", &["p"]),
    ("prob.conditional", &["p_a_and_b", "p_b"]),
    ("prob.discrete_variance", &["values", "probs"]),
    ("prob.expected_value", &["values", "probs"]),
    ("prob.exponential_mean", &["rate"]),
    ("prob.exponential_variance", &["rate"]),
    ("prob.geometric_cdf", &["k_trials", "p"]),
    ("prob.geometric_mean", &["p"]),
    ("prob.geometric_pmf", &["k_trials", "p"]),
    ("prob.geometric_variance", &["p"]),
    ("prob.hypergeometric_pmf", &["population", "pop_successes", "draws", "k_successes"]),
    ("prob.intersection_independent", &["p_a", "p_b"]),
    ("prob.inv_logit", &["log_odds"]),
    ("prob.js_bernoulli", &["p", "q"]),
    ("prob.kl_bernoulli", &["p", "q"]),
    ("prob.logit", &["p"]),
    ("prob.negative_binomial_pmf", &["k_trials", "r_successes", "p"]),
    ("prob.normal_interval", &["lower", "upper", "mean", "sd"]),
    ("prob.normal_mean", &["mean", "sd"]),
    ("prob.normal_variance", &["mean", "sd"]),
    ("prob.normal_z", &["x", "mean", "sd"]),
    ("prob.normalize_weights", &["weights"]),
    ("prob.odds_ratio", &["p1", "p2"]),
    ("prob.poisson_mean", &["lambda"]),
    ("prob.poisson_variance", &["lambda"]),
    ("prob.total_probability", &["p_a_given_b", "p_b"]),
    ("prob.uniform_mean", &["lower", "upper"]),
    ("prob.uniform_variance", &["lower", "upper"]),
    ("prob.union_independent", &["p_a", "p_b"]),
    ("reg.correlation", &["x", "y"]),
    ("reg.linear", &["x", "y"]),
    ("reg.linear_intercept", &["x", "y"]),
    ("reg.linear_r2", &["x", "y"]),
    ("reg.linear_slope", &["x", "y"]),
    ("reg.mae", &["x", "y"]),
    ("reg.mse", &["x", "y"]),
    ("reg.origin_slope", &["x", "y"]),
    ("reg.predict", &["slope", "intercept", "x"]),
    ("reg.residuals", &["x", "y"]),
    ("reg.rmse", &["x", "y"]),
    ("reg.sse", &["x", "y"]),
    ("reg.standard_error", &["x", "y"]),
    ("reg.weighted_linear", &["x", "y", "weights"]),
    ("signal.apply_bartlett", &["samples"]),
    ("signal.apply_blackman", &["samples"]),
    ("signal.apply_hamming", &["samples"]),
    ("signal.apply_hann", &["samples"]),
    ("signal.clip", &["samples", "min_value", "max_value"]),
    ("signal.crest_factor", &["samples"]),
    ("signal.db10", &["power_ratio"]),
    ("signal.db20", &["amplitude_ratio"]),
    ("signal.dc_remove", &["samples"]),
    ("signal.dft", &["samples"]),
    ("signal.fft", &["samples_pow2"]),
    ("signal.from_db10", &["decibels"]),
    ("signal.from_db20", &["decibels"]),
    ("signal.idft", &["spectrum_re_im"]),
    ("signal.ifft", &["spectrum_re_im_pow2"]),
    ("signal.magnitude_spectrum", &["spectrum_re_im"]),
    ("signal.mean", &["samples"]),
    ("signal.pad_zero", &["samples", "target_length"]),
    ("signal.peak_to_peak", &["samples"]),
    ("signal.phase_spectrum", &["spectrum_re_im"]),
    ("signal.power_spectrum", &["spectrum_re_im"]),
    ("signal.rectify", &["samples"]),
    ("signal.resample_linear", &["samples", "n_output_points"]),
    ("signal.reverse", &["samples"]),
    ("signal.rfft", &["samples_pow2"]),
    ("signal.snr", &["signal_samples", "noise_samples"]),
    ("signal.std", &["samples"]),
    ("signal.variance", &["samples"]),
    ("signal.window_bartlett", &["n_points"]),
    ("signal.window_blackman", &["n_points"]),
    ("signal.window_hamming", &["n_points"]),
    ("signal.window_hann", &["n_points"]),
    ("signal.zcr_rate", &["samples"]),
    ("stat.autocorr", &["values", "lag"]),
    ("stat.center", &["values"]),
    ("stat.ecdf", &["values", "at_value"]),
    ("stat.entropy", &["labels"]),
    ("stat.five_number", &["values"]),
    ("stat.frequency", &["values"]),
    ("stat.gini_coefficient", &["nonneg_values"]),
    ("stat.gini_impurity", &["labels"]),
    ("stat.lag", &["values", "lag_steps"]),
    ("stat.mae", &["actual", "predicted"]),
    ("stat.mape", &["actual", "predicted"]),
    ("stat.median_abs_deviation", &["values"]),
    ("stat.mse", &["actual", "predicted"]),
    ("stat.outlier_iqr", &["values"]),
    ("stat.outlier_z", &["values"]),
    ("stat.pooled_mean", &["sample_a", "sample_b"]),
    ("stat.pooled_variance", &["sample_a", "sample_b"]),
    ("stat.quantile", &["values", "q_fraction"]),
    ("stat.quartiles", &["values"]),
    ("stat.ranks", &["values"]),
    ("stat.residuals", &["actual", "predicted"]),
    ("stat.rmse", &["actual", "predicted"]),
    ("stat.sample_covariance", &["x", "y"]),
    ("stat.spearman", &["x", "y"]),
    ("stat.sse", &["actual", "predicted"]),
    ("stat.standardize_sample", &["values"]),
    ("stat.trimmed_mean", &["values", "trim_pct_per_tail"]),
    ("stat.unique_count", &["values"]),
    ("stat.winsorized_mean", &["values", "winsor_pct_per_tail"]),
    ("test.chi_square_gof", &["observed", "expected"]),
    ("test.chi_square_independence", &["contingency_table"]),
    ("test.cohen_d", &["sample_a", "sample_b"]),
    ("test.f_variance_ratio", &["numerator_sample", "denominator_sample"]),
    ("test.mean_diff", &["sample_a", "sample_b"]),
    ("test.proportion_z", &["sample_proportion", "null_proportion", "n"]),
    ("test.t_one_sample", &["values", "hypothesized_mean"]),
    ("test.t_two_equal", &["sample_a", "sample_b"]),
    ("test.t_welch", &["sample_a", "sample_b"]),
    ("test.z_one_sample", &["sample_mean", "hypothesized_mean", "pop_sigma", "n"]),
];
// END GENERATED V15_SIGNATURES

pub const V15_HIDDEN_COUNT: usize = 113;

/// Operations hidden from `yk.find` because a canonical operation gives the
/// same result: `(hidden, canonical, extra_args)`, where
/// `canonical(hidden_args ++ extra_args) == hidden(hidden_args)`. They still
/// resolve, execute and answer `yk.spec`; removal is a v2.0 decision. Generated
/// from `full_audit/hidden_v15.json`; evidence in `docs/V15_DUPLICATE_AUDIT.md`.
// BEGIN GENERATED V15_HIDDEN
pub const V15_HIDDEN: &[(&str, &str, &[&str])] = &[
    ("eng.power_vi", "elec.power_vi", &[]),
    ("eng.impedance_rc", "elec.impedance_rc", &[]),
    ("eng.impedance_rl", "elec.impedance_rl", &[]),
    ("eng.conductance", "elec.conductance", &[]),
    ("eng.reactance_capacitive", "elec.xc", &[]),
    ("eng.power_ir", "elec.power_i2r", &[]),
    ("eng.ohm_current", "elec.current", &[]),
    ("eng.ohm_resistance", "elec.resistance", &[]),
    ("eng.ohm_voltage", "elec.voltage", &[]),
    ("elec.db_power_ratio", "signal.db10", &[]),
    ("info.snr_linear_to_db", "signal.db10", &[]),
    ("elec.db_voltage_ratio", "signal.db20", &[]),
    ("info.snr_db_to_linear", "signal.from_db10", &[]),
    ("phys.force", "mech.force", &[]),
    ("phys.impulse", "mech.impulse", &[]),
    ("phys.momentum", "mech.momentum", &[]),
    ("phys.acceleration", "mech.acceleration", &[]),
    ("phys.power", "mech.power", &[]),
    ("phys.pressure", "mech.pressure", &[]),
    ("phys.kinetic_energy", "mech.kinetic_energy", &[]),
    ("phys.spring_energy", "mech.spring_energy", &[]),
    ("phys.centripetal_accel", "mech.centripetal_accel", &[]),
    ("phys.centripetal_force", "mech.centripetal_force", &[]),
    ("eng.gear_ratio", "mech.gear_ratio", &[]),
    ("eng.mechanical_advantage", "mech.mechanical_advantage", &[]),
    ("eng.strain", "mech.strain", &[]),
    ("eng.stress", "mech.stress", &[]),
    ("eng.young_modulus", "mech.young_modulus", &[]),
    ("eng.efficiency", "mech.efficiency", &[]),
    ("phys.efficiency", "mech.efficiency", &[]),
    ("phys.density", "fluid.density", &[]),
    ("wave.mach", "fluid.mach", &[]),
    ("phys.escape_velocity", "astro.escape_velocity", &[]),
    ("phys.orbital_period", "astro.orbital_period", &[]),
    ("phys.orbital_velocity", "astro.orbital_velocity", &[]),
    ("phys.grav_force", "astro.gravitational_force", &[]),
    ("phys.wave_speed", "wave.speed", &[]),
    ("phys.frequency_from_period", "wave.frequency_from_period", &[]),
    ("phys.period_from_frequency", "wave.period", &[]),
    ("time.hz_to_period", "wave.period", &[]),
    ("time.period_to_hz", "wave.frequency_from_period", &[]),
    ("astro.wien_peak", "thermo.wien_peak", &[]),
    ("eng.ideal_gas_pressure", "thermo.ideal_gas_pressure", &[]),
    ("chem.ideal_gas_pressure", "thermo.ideal_gas_pressure", &[]),
    ("eng.ideal_gas_volume", "thermo.ideal_gas_volume", &[]),
    ("chem.ideal_gas_volume", "thermo.ideal_gas_volume", &[]),
    ("chem.ideal_gas_moles", "thermo.ideal_gas_moles", &[]),
    ("chem.ideal_gas_temperature", "thermo.ideal_gas_temp", &[]),
    ("signal.variance", "stat.variance", &[]),
    ("signal.std", "stat.std", &[]),
    ("signal.rms", "stat.rms", &[]),
    ("signal.peak_to_peak", "stat.range", &[]),
    ("signal.cumulative", "stat.cumsum", &[]),
    ("signal.dc_remove", "stat.center", &[]),
    ("reg.correlation", "stat.correlation", &[]),
    ("num.root_mean_square_error", "stat.rmse", &[]),
    ("alg.lucas", "disc.lucas", &[]),
    ("disc.npr", "alg.permutation_exact", &[]),
    ("disc.sum_n", "disc.triangular", &[]),
    ("info.parity_even", "data.parity_even", &[]),
    ("info.parity_odd", "data.parity_odd", &[]),
    ("data.hamming_weight", "bit.popcount", &[]),
    ("num.lerp", "math.lerp", &[]),
    ("prob.inv_logit", "prob.sigmoid", &[]),
    ("predicate.polygon_bbox", "curve.bbox", &[]),
    ("data.bits_to_bytes", "unit.data", &["bit", "B"]),
    ("data.bytes_to_bits", "unit.data", &["B", "bit"]),
    ("data.bytes_to_gb", "unit.data", &["B", "GB"]),
    ("data.bytes_to_gib", "unit.data", &["B", "GiB"]),
    ("data.bytes_to_kb", "unit.data", &["B", "KB"]),
    ("data.bytes_to_kib", "unit.data", &["B", "KiB"]),
    ("data.bytes_to_mb", "unit.data", &["B", "MB"]),
    ("data.bytes_to_mib", "unit.data", &["B", "MiB"]),
    ("data.bytes_to_tb", "unit.data", &["B", "TB"]),
    ("data.bytes_to_tib", "unit.data", &["B", "TiB"]),
    ("data.gb_to_bytes", "unit.data", &["GB", "B"]),
    ("data.gib_to_bytes", "unit.data", &["GiB", "B"]),
    ("data.kb_to_bytes", "unit.data", &["KB", "B"]),
    ("data.kib_to_bytes", "unit.data", &["KiB", "B"]),
    ("data.mb_to_bytes", "unit.data", &["MB", "B"]),
    ("data.mib_to_bytes", "unit.data", &["MiB", "B"]),
    ("data.tb_to_bytes", "unit.data", &["TB", "B"]),
    ("data.tib_to_bytes", "unit.data", &["TiB", "B"]),
    ("time.days_to_hours", "unit.time", &["day", "h"]),
    ("time.days_to_seconds", "unit.time", &["day", "s"]),
    ("time.days_to_weeks", "unit.time", &["day", "week"]),
    ("time.hours_to_days", "unit.time", &["h", "day"]),
    ("time.hours_to_minutes", "unit.time", &["h", "min"]),
    ("time.hours_to_seconds", "unit.time", &["h", "s"]),
    ("time.minutes_to_hours", "unit.time", &["min", "h"]),
    ("time.minutes_to_seconds", "unit.time", &["min", "s"]),
    ("time.ms_to_seconds", "unit.time", &["ms", "s"]),
    ("time.seconds_to_days", "unit.time", &["s", "day"]),
    ("time.seconds_to_hours", "unit.time", &["s", "h"]),
    ("time.seconds_to_minutes", "unit.time", &["s", "min"]),
    ("time.seconds_to_ms", "unit.time", &["s", "ms"]),
    ("time.seconds_to_us", "unit.time", &["s", "us"]),
    ("time.us_to_seconds", "unit.time", &["us", "s"]),
    ("time.weeks_to_days", "unit.time", &["week", "day"]),
    ("eng.flow_rate", "fluid.flow_rate", &[]),
    ("eng.rc_tau", "elec.rc_tau", &[]),
    ("eng.rl_tau", "elec.rl_tau", &[]),
    ("chem.density", "fluid.density", &[]),
    ("chem.specific_gravity", "fluid.specific_gravity", &[]),
    ("eng.dynamic_pressure", "fluid.dynamic_pressure", &[]),
    ("eng.voltage_divider", "elec.voltage_divider", &[]),
    ("phys.projectile_range", "mech.projectile_range", &[]),
    ("eng.reynolds", "fluid.reynolds", &[]),
    ("eng.reactance_inductive", "elec.xl", &[]),
    ("eng.energy_capacitor", "elec.capacitor_energy", &[]),
    ("eng.energy_inductor", "elec.inductor_energy", &[]),
    ("phys.hooke_force", "mech.spring_force", &[]),
    ("info.savings_percent", "data.compression_savings", &[]),
];
// END GENERATED V15_HIDDEN

/// Summaries laid over v1.4 operations whose frozen summary is only the opcode
/// words ("elec rc tau"). Used by the `yk.find` word matcher; the whole-query
/// search keeps the frozen text. Source: full_audit/summaries_v15.json.
// BEGIN GENERATED V15_SUMMARIES
pub const V15_SUMMARIES: &[(&str, &str)] = &[
    ("math.add", "add numbers: a + b, sum of two numbers, addition (floating point)"),
    ("math.sub", "subtract numbers: a - b, difference of two numbers, subtraction (floating point)"),
    ("math.mul", "multiply numbers: a * b, product of two numbers, multiplication (floating point)"),
    ("math.div", "divide numbers: a / b, quotient of two numbers, division (floating point); division by zero is an error"),
    ("math.mod", "floating remainder a % b (modulo, fmod), result takes the sign of the dividend (truncated); b = 0 is an error"),
    ("math.pow", "raise to power: x^y, a to the exponent b, exponentiation with real exponent (powf); NaN or infinite result is an error"),
    ("math.sqrt", "square root of x (principal, x >= 0); negative input is a domain error"),
    ("math.abs", "absolute value |x|, magnitude of a real number without sign"),
    ("math.round", "round number to nearest integer, ties half away from zero; optional digits (clamped -12..12) for decimal places"),
    ("math.floor", "floor: round down to an integer toward negative infinity (largest integer not greater than x)"),
    ("math.ceil", "ceiling: round up to an integer toward positive infinity (smallest integer not less than x)"),
    ("math.exp", "natural exponential e^x (Euler's number to the power x); overflow is an error"),
    ("math.ln", "natural logarithm, log base e of x; x <= 0 is a domain error"),
    ("math.log10", "base 10 logarithm, common log of x; x <= 0 is a domain error"),
    ("math.sin", "sine of an angle in radians (not degrees)"),
    ("math.cos", "cosine of an angle in radians (not degrees)"),
    ("math.tan", "tangent of an angle in radians (not degrees)"),
    ("math.cbrt", "cube root of x (real, negative inputs allowed, x^(1/3))"),
    ("math.trunc", "truncate fractional part: round toward zero to the integer part of x (drops the decimals)"),
    ("math.fract", "fractional part of x, x minus trunc(x) (keeps the sign of x), the digits after the decimal point"),
    ("math.sign", "numeric sign (signum): returns 1 for positive, -1 for negative, 0 for zero"),
    ("math.hypot", "hypotenuse sqrt(x^2 + y^2) without overflow, Euclidean norm of a 2D vector (Pythagorean theorem)"),
    ("math.deg2rad", "degrees to radians: converts an angle in degrees to radians (x * pi / 180)"),
    ("math.rad2deg", "radians to degrees: converts an angle in radians to degrees (x * 180 / pi)"),
    ("math.asin", "inverse sine (arcsine) in radians, range -pi/2..pi/2; input outside -1..1 is a domain error"),
    ("math.acos", "inverse cosine (arccosine) in radians, range 0..pi; input outside -1..1 is a domain error"),
    ("math.atan", "inverse tangent (arctangent) in radians, range -pi/2..pi/2; single argument, see atan2 for quadrant"),
    ("math.sinh", "hyperbolic sine sinh(x) = (e^x - e^-x)/2"),
    ("math.cosh", "hyperbolic cosine cosh(x) = (e^x + e^-x)/2"),
    ("math.tanh", "hyperbolic tangent tanh(x) = sinh(x)/cosh(x), range -1..1 (sigmoid-like activation)"),
    ("math.log2", "base 2 logarithm, binary log of x; x <= 0 is a domain error"),
    ("math.log", "arbitrary base logarithm log_base(x) = ln(x)/ln(base); x and base must be > 0 and base not 1"),
    ("math.exp2", "base 2 exponential 2^x (two to the power x)"),
    ("math.recip", "reciprocal 1/x, multiplicative inverse; x = 0 is an error"),
    ("math.lerp", "linear interpolation a + (b - a) * t between a and b (t = 0 gives a, t = 1 gives b; t is not clamped)"),
    ("math.approx_eq", "epsilon equality: true if |a - b| <= epsilon, approximate float comparison with absolute tolerance (epsilon >= 0)"),
    ("stat.sum", "sum values: total of a list of numbers (addition of all elements); empty list gives 0"),
    ("stat.mean", "arithmetic mean: average of a list of numbers (sum divided by count); error on empty list"),
    ("stat.min", "minimum value: smallest number in a list (lowest element)"),
    ("stat.max", "maximum value: largest number in a list (highest, greatest element)"),
    ("stat.count", "count values: number of elements in a list or array (length, size)"),
    ("stat.variance", "population variance of a list of numbers (divides by n, not n-1); spread around the mean"),
    ("stat.std", "population standard deviation of a list (divides by n; sqrt of population variance); not the sample n-1 version"),
    ("stat.median", "median: middle value of a list (50th percentile); average of the two middle values for even length"),
    ("stat.product", "product of values: multiply all numbers in a list together (running multiplication)"),
    ("stat.range", "max minus min: range of a list, spread between largest and smallest value"),
    ("stat.percentile", "linear percentile: p-th percentile of a list, p in 0..100, linear interpolation between ranks (numpy default)"),
    ("stat.q1", "first quartile Q1: 25th percentile of a list, linear interpolation"),
    ("stat.q3", "third quartile Q3: 75th percentile of a list, linear interpolation"),
    ("stat.iqr", "interquartile range IQR: Q3 minus Q1 (75th minus 25th percentile) of a list, linear interpolation"),
    ("stat.mode", "most frequent value: mode of a list; on a tie returns the smallest of the most common values"),
    ("stat.geomean", "geometric mean of a list of positive numbers (nth root of product, via logs); error if any value <= 0"),
    ("stat.hmean", "harmonic mean of a list (count divided by sum of reciprocals); error if any value is 0"),
    ("stat.rms", "root mean square: sqrt of the mean of squares of a list of numbers (quadratic mean)"),
    ("stat.mad", "mean absolute deviation: average distance from the mean of a list (not the median absolute deviation)"),
    ("stat.sample_variance", "sample variance of a list (divides by n-1, Bessel correction); needs at least 2 values"),
    ("stat.sample_std", "sample standard deviation of a list (divides by n-1, Bessel correction; sqrt of sample variance); needs 2+ values"),
    ("stat.covariance", "population covariance of two equal-length lists x and y (divides by n); joint variability"),
    ("stat.correlation", "pearson correlation coefficient r between two equal-length lists x and y, from -1 to 1 (linear association)"),
    ("stat.zscore", "population z scores: standardize a list as (x - mean) / std with population std (n); returns list; error if std 0"),
    ("stat.minmax", "min max normalization: rescale a list to the 0..1 range as (x - min) / (max - min); error if all equal"),
    ("stat.cumsum", "cumulative sum: running total of a list, returns list of partial sums (prefix sum)"),
    ("stat.weighted_mean", "weighted arithmetic mean: sum(x*w) / sum(w) of values and weights lists; error if weights sum to 0"),
    ("stat.skewness", "population skewness of a list: third standardized moment (asymmetry), divides by n; error if std 0"),
    ("stat.kurtosis", "excess population kurtosis of a list: fourth standardized moment minus 3 (normal = 0), divides by n; error if std 0"),
    ("stat.cv", "coefficient of variation: population std divided by absolute mean of a list (relative dispersion, RSD); error if mean 0"),
    ("vec.add", "vector addition: elementwise sum a+b of two equal-length number vectors, returns component-wise sum vector"),
    ("vec.sub", "vector subtraction: elementwise difference a-b of two equal-length number vectors, returns component-wise difference"),
    ("vec.scale", "scale vector: multiply every component of a vector by a scalar (scalar multiplication, stretch or shrink)"),
    ("vec.dot", "dot product: inner or scalar product of two equal-length vectors, sum of a[i]*b[i]"),
    ("vec.norm", "euclidean norm: vector length, magnitude or L2 norm, square root of the sum of squared components"),
    ("vec.distance", "euclidean vector distance: L2 straight-line distance between two n-dimensional vectors or points"),
    ("vec.cosine", "cosine similarity: dot product over product of norms, cosine of the angle between two vectors; zero vector is an error"),
    ("vec.cross3", "3D cross product: vector product a x b of two 3-component vectors, perpendicular normal vector"),
    ("vec.sum", "sum vector components: add up all elements of a number vector into one total"),
    ("vec.manhattan", "L1 distance: manhattan or taxicab or city-block distance, sum of absolute coordinate differences of two vectors"),
    ("vec.chebyshev", "L-infinity distance: chebyshev or chessboard distance, largest absolute coordinate difference of two vectors"),
    ("vec.minkowski", "Lp distance: minkowski distance of order p>=1 between two vectors, (sum |a-b|^p)^(1/p); p=1 manhattan, p=2 euclidean"),
    ("vec.hadamard", "elementwise product: hadamard or component-wise multiplication of two equal-length vectors, returns vector"),
    ("vec.negate", "negate each component: flip the sign of every element of a vector, additive inverse -v"),
    ("vec.triple3", "scalar triple product: a . (b x c) of three 3D vectors, signed parallelepiped volume, 3x3 determinant"),
    ("mat.add", "matrix addition: elementwise sum A+B of two same-shape matrices (row-major arrays of rows)"),
    ("mat.sub", "matrix subtraction: elementwise difference A-B of two same-shape matrices (row-major arrays of rows)"),
    ("mat.scale", "scale matrix: multiply every entry of a matrix by a scalar (scalar multiplication)"),
    ("mat.mul", "matrix multiplication: product A*B of two matrices, inner dimensions must match (matmul, dot of rows and columns)"),
    ("mat.transpose", "matrix transpose: swap rows and columns of a matrix, A^T"),
    ("mat.trace", "square matrix trace: sum of the main diagonal entries; non-square matrix is a shape error"),
    ("mat.det", "square matrix determinant: det(A) scalar of a square matrix, zero when singular"),
    ("mat.identity", "identity matrix: n x n square matrix with ones on the diagonal and zeros elsewhere, given size n"),
    ("mat.row_sum", "matrix row sums: vector holding the sum of each row of a matrix"),
    ("mat.col_sum", "matrix column sums: vector holding the sum of each column of a matrix"),
    ("mat.frobenius", "Frobenius matrix norm: square root of the sum of squares of all entries of a matrix (Euclidean matrix norm)"),
    ("mat.vecmul", "matrix vector multiplication: product A*v of a matrix and a column vector, length must equal column count"),
    ("mat.outer", "vector outer product: matrix a*b^T with entry [i][j]=a[i]*b[j] from two vectors (tensor product)"),
    ("geo.distance2d", "2D point distance: euclidean straight-line distance between two points [x, y] in the plane (Pythagorean)"),
    ("geo.distance3d", "3D point distance: euclidean straight-line distance between two points [x, y, z] in space"),
    ("geo.midpoint2d", "2D midpoint: point halfway between two points [x, y] in the plane, the average of their coordinates"),
    ("geo.circle_area", "circle area: pi*r^2 from radius r (disc area); negative radius is an error"),
    ("geo.circle_circumference", "circle circumference: perimeter 2*pi*r of a circle from radius r"),
    ("geo.rectangle_area", "rectangle area: width times height of a rectangle; negative sides are an error"),
    ("geo.rectangle_perimeter", "rectangle perimeter: 2*(width+height) total boundary length of a rectangle"),
    ("geo.midpoint3d", "3D midpoint: point halfway between two points [x, y, z] in space, the average of their coordinates"),
    ("geo.cylinder_volume", "cylinder volume: pi*r^2*h of a circular cylinder from radius and height"),
    ("geo.cone_volume", "cone volume: pi*r^2*h/3 of a circular cone from base radius and height"),
    ("geo.cube_volume", "cube volume: side length cubed, l^3, from edge length"),
    ("geo.cube_area", "cube surface area: 6*l^2 total area of the six faces from edge length"),
    ("geo.box_volume", "rectangular box volume: width*height*depth of a cuboid (rectangular prism)"),
    ("geo.torus_volume", "torus volume: 2*pi^2*R*r^2 of a donut ring from major radius R and minor tube radius r (r<=R)"),
    ("geo.torus_area", "torus surface area: 4*pi^2*R*r of a donut ring from major radius R and minor tube radius r (r<=R)"),
    ("geo.ellipse_area", "ellipse area: pi*a*b from semi-axes a and b (semi-major and semi-minor radii)"),
    ("geo.parallelogram_area", "parallelogram area: base length times perpendicular height"),
    ("geo.regular_polygon_perimeter", "regular polygon perimeter: sides n (integer >=3) times side length, n*s"),
    ("geo.circle_sector_area", "circular sector area: pie slice r^2*theta/2 from radius and central angle in radians (0 to 2*pi)"),
    ("geo.circle_segment_area", "circular segment area: circle slice cut by a chord, r^2*(theta-sin theta)/2 from radius and central angle in radians"),
    ("pct.of", "percent of value: p percent of a value, value * percent / 100 (e.g. 15 percent of 200)"),
    ("pct.change", "percentage change from old to new: (new - old) / old * 100, signed percent; error if old is 0"),
    ("pct.diff", "symmetric percentage difference of a and b: |a-b| / mean of |a| and |b| * 100, always non-negative percent"),
    ("unit.frequency", "convert frequency units: value between Hz, kHz, MHz, GHz (case-insensitive unit names)"),
    ("unit.pressure", "convert pressure units: value between Pa, kPa, MPa, bar, atm, psi (case-insensitive unit names)"),
    ("unit.energy", "convert energy units: value between J, kJ, MJ, Wh, kWh, cal, kcal (case-insensitive unit names)"),
    ("unit.power", "convert power units: value between W, kW, MW and hp horsepower (case-insensitive unit names)"),
    ("unit.force", "convert force units: value between N, kN, MN, dyn, lbf, kgf (case-insensitive unit names)"),
    ("unit.torque", "convert torque units: moment value between Nm, kNm, lbft, lbin (case-insensitive unit names)"),
    ("unit.density", "convert density units: value between kgm3, gcm3, gL, lbft3, lbin3 (case-insensitive unit names)"),
    ("unit.acceleration", "convert acceleration units: value between mps2, g standard gravity, ftps2, gal galileo (case-insensitive)"),
    ("unit.illuminance", "convert illuminance units: value between lux, phot, footcandle, nox (case-insensitive unit names)"),
    ("signal.diff", "first difference of a list: successive differences x[i+1]-x[i] (discrete derivative); output has one fewer element"),
    ("signal.moving_avg", "simple moving average SMA of a list over a window size; valid windows only, output length n-window+1"),
    ("signal.ema", "exponential moving average EMA of a list with smoothing factor alpha in (0,1]; starts at first value, smooths recursively"),
    ("signal.convolve", "discrete linear convolution of two lists (full mode, output length n+m-1); signal filtering with kernel"),
    ("prob.combination", "n choose k: number of combinations nCr, binomial coefficient, unordered selections of k from n; k <= n"),
    ("prob.permutation", "ordered selections: number of permutations nPr = n!/(n-k)! of k items from n; k <= n"),
    ("prob.binomial_pmf", "binomial probability mass: P(X = k) successes in n trials with success probability p (probability mass function)"),
    ("prob.binomial_cdf", "binomial cumulative probability: P(X <= k) in n trials with success probability p (cumulative distribution function)"),
    ("prob.poisson_pmf", "Poisson probability mass: P(X = k) events given rate lambda (probability mass function); k up to 170"),
    ("prob.poisson_cdf", "Poisson cumulative probability: P(X <= k) events given rate lambda (cumulative distribution function); k up to 170"),
    ("prob.normal_pdf", "normal density: Gaussian probability density function at x with mean and standard deviation std (bell curve)"),
    ("prob.normal_cdf", "normal cumulative probability: Gaussian CDF P(X <= x) with mean and std (approximate erf, about 1e-7 accuracy)"),
    ("prob.exponential_pdf", "exponential density: probability density function at x with rate lambda (0 for x < 0)"),
    ("prob.exponential_cdf", "exponential cumulative probability: CDF P(X <= x) = 1 - exp(-rate*x) with rate lambda (0 for x < 0)"),
    ("prob.uniform_pdf", "uniform density: probability density function of continuous uniform distribution on min..max, 1/(max-min) inside"),
    ("prob.uniform_cdf", "uniform cumulative probability: CDF P(X <= x) of continuous uniform distribution on min..max"),
    ("prob.sigmoid", "stable logistic sigmoid: 1/(1+exp(-x)) of a number, numerically stable logistic function, result in 0..1"),
    ("prob.softmax", "stable softmax: converts a list of scores to probabilities summing to 1 (exp normalized, max-shifted for stability)"),
    ("prob.odds", "probability to odds: p / (1 - p) for p in [0,1); odds in favor from probability"),
    ("prob.from_odds", "odds to probability: odds / (1 + odds) for non-negative odds (convert odds in favor to probability)"),
    ("num.inv_lerp", "inverse linear interpolation: t = (x - a) / (b - a), position of x between a and b (normalize, unlerp); a = b is an error"),
    ("bit.and", "bitwise AND of two unsigned 64-bit integers (a & b), bit mask"),
    ("bit.or", "bitwise OR of two unsigned 64-bit integers (a | b), combine bit flags"),
    ("bit.xor", "bitwise XOR (exclusive or) of two unsigned 64-bit integers (a ^ b)"),
    ("bit.not", "bitwise NOT of an unsigned 64-bit integer: flips all 64 bits (one's complement, ~x)"),
    ("bit.shl", "logical left shift of a u64 by bits (x << n, multiply by 2^n, bits shifted out are lost); shift >= 64 is an error"),
    ("bit.shr", "logical right shift of a u64 by bits (x >> n, zero fill, divide by 2^n); shift >= 64 is an error"),
    ("bit.popcount", "count set bits: number of 1 bits in a u64 (population count, Hamming weight, bit count)"),
    ("bit.test", "test one bit: true if bit n (0 = least significant) of a u64 is set; n >= 64 is an error"),
    ("bit.set", "set one bit: turn bit n (0 = least significant) of a u64 to 1, returns the new u64"),
    ("bit.clear", "clear one bit: turn bit n (0 = least significant) of a u64 to 0, returns the new u64"),
    ("bit.toggle", "toggle one bit: flip bit n (0 = least significant) of a u64 (xor with mask), returns the new u64"),
    ("int.add", "exact integer addition of arbitrary-size integers (big integer, no overflow), operands may be decimal strings"),
    ("int.sub", "exact integer subtraction of arbitrary-size integers (big integer, no overflow), operands may be decimal strings"),
    ("int.mul", "exact integer multiplication of arbitrary-size integers (big integer, no overflow), operands may be decimal strings"),
    ("int.mod", "exact integer remainder (modulo) of big integers, truncated: sign follows the dividend; divisor 0 is an error"),
    ("int.pow", "exact integer power a^n of a big integer with unsigned integer exponent (bigint exponentiation); size limits apply"),
    ("int.gcd", "greatest common divisor (GCD, highest common factor) of two exact big integers, Euclid algorithm"),
    ("int.lcm", "least common multiple (LCM, lowest common multiple) of two exact big integers"),
    ("int.neg", "exact integer negation (unary minus, additive inverse, sign flip) of a big integer"),
    ("int.shl", "exact left shift of a big integer by bits (multiply by 2^n, no overflow, arbitrary precision); size limits apply"),
    ("int.shr", "exact right shift of a big integer by bits (floor divide by 2^n, arbitrary precision)"),
    ("dec.add", "exact decimal addition with no binary floating point error (money, fixed-point decimal strings)"),
    ("dec.sub", "exact decimal subtraction with no binary floating point error (money, fixed-point decimal strings)"),
    ("dec.mul", "exact decimal multiplication with no binary floating point error (money, fixed-point decimal strings)"),
    ("dec.mod", "exact decimal remainder (modulo) of decimal strings, sign follows the dividend; divisor 0 is an error"),
    ("dec.neg", "exact decimal negation (unary minus, sign flip) of a decimal string"),
    ("alg.arithmetic_sum", "sum of an arithmetic series (arithmetic progression) from first term, common difference, n terms: n(2a+(n-1)d)/2"),
    ("alg.catalan", "nth Catalan number C(2n,n)/(n+1) as exact big integer string (counts balanced parentheses, binary trees)"),
    ("alg.ceil_div", "integer ceiling division: smallest integer >= dividend/divisor, rounds toward positive infinity; division by zero is an error"),
    ("alg.combination_exact", "exact binomial coefficient n choose k (combinations nCr) as big integer string; returns 0 when k > n"),
    ("alg.crt_pair", "solve two congruences x = r1 mod m1, x = r2 mod m2 with the Chinese remainder theorem; returns [x, lcm(m1,m2)]"),
    ("alg.divisor_count", "number of positive divisors of n (tau, d(n)) from prime factorization product of (exponent+1)"),
    ("alg.divisor_sum", "sum of all positive divisors of n (sigma function, sigma_1) from prime factorization, as big integer string"),
    ("alg.divisors", "sorted list of all positive divisors (factors) of n, n up to 1e12"),
    ("alg.double_factorial", "double factorial n!! = n*(n-2)*(n-4)*... down to 1 as exact big integer string; 0!! and 1!! are 1"),
    ("alg.ext_gcd", "extended Euclidean algorithm for integers a, b: returns [gcd, x, y] with a*x + b*y = gcd (Bezout coefficients)"),
    ("alg.factorial", "exact factorial n! as big integer string (n up to 100000)"),
    ("alg.fibonacci", "nth Fibonacci number F(n) as exact big integer string using fast doubling; F(0)=0, F(1)=1"),
    ("alg.floor_div", "integer floor division: largest integer <= dividend/divisor, rounds toward negative infinity; division by zero is an error"),
    ("alg.gcd_many", "greatest common divisor (GCD, highest common factor) of a list of integers, accepts big integer strings"),
    ("alg.geometric_sum", "sum of a geometric series (geometric progression) from first term, ratio, n terms: a(1-r^n)/(1-r), n*a when ratio is 1"),
    ("alg.harmonic_number", "nth harmonic number H(n) = 1 + 1/2 + ... + 1/n as a float"),
    ("alg.is_prime", "primality test: true if n is a prime number (trial division with 6k+-1 wheel, u64)"),
    ("alg.lcm_many", "least common multiple (LCM, lowest common multiple) of a list of integers, accepts big integer strings"),
    ("alg.mobius", "Moebius function mu(n): 0 if n has a squared prime factor, else +1 or -1 by parity of distinct prime count"),
    ("alg.mod_inverse", "modular multiplicative inverse of a modulo m via extended Euclid, result in [0,m); error if gcd(a,m) is not 1"),
    ("alg.mod_pow", "modular exponentiation base^exponent mod modulus by square-and-multiply (fast power), unsigned 64-bit"),
    ("alg.next_prime", "smallest prime strictly greater than n"),
    ("alg.permutation_exact", "exact number of permutations nPk = n!/(n-k)! (ordered arrangements, falling factorial) as big integer string"),
    ("alg.poly_derivative", "derivative of a polynomial given coefficients in descending power order; returns derivative coefficients"),
    ("alg.poly_eval", "evaluate polynomial at x using Horner's method; coefficients in descending power order"),
    ("alg.poly_integral", "antiderivative (indefinite integral) of polynomial with descending coefficients; optional constant of integration appended last"),
    ("alg.prev_prime", "largest prime strictly less than n; error if n <= 2"),
    ("alg.prime_count", "prime counting function pi(n): number of primes <= n using a sieve of Eratosthenes (n up to 10 million)"),
    ("alg.prime_factors", "prime factorization of n as list of [prime, exponent] pairs by trial division"),
    ("alg.quadratic_roots", "real roots of a*x^2 + b*x + c = 0 via the quadratic formula, sorted ascending; error if discriminant is negative or a is 0"),
    ("alg.square_pyramidal", "square pyramidal number n(n+1)(2n+1)/6 = sum of the first n squares 1^2+...+n^2"),
    ("alg.stirling2", "Stirling number of the second kind S(n,k): ways to partition n items into k non-empty subsets, exact big integer string"),
    ("alg.synthetic_div", "synthetic division (Ruffini/Horner) of polynomial by (x - root): returns quotient coefficients q and remainder r"),
    ("alg.totient", "Euler totient function phi(n): count of integers 1..n coprime to n"),
    ("alg.triangular", "nth triangular number n(n+1)/2 = 1+2+...+n"),
    ("cplx.abs", "complex abs: modulus (magnitude) |z| = sqrt(re^2 + im^2) of z = [re, im], returns a real number"),
    ("cplx.add", "complex add: z1 + z2, sum of two complex numbers given as [re, im] pairs"),
    ("cplx.approx_eq", "complex approx eq: true if |z1 - z2| <= tolerance, approximate equality of complex numbers [re, im]"),
    ("cplx.arg", "complex arg: argument (phase angle, angle) of z = [re, im] in radians via atan2(im, re), range -pi..pi"),
    ("cplx.conj", "complex conj: complex conjugate of z = [re, im], returns [re, -im]"),
    ("cplx.cos", "complex cos: cosine of a complex number z = [re, im] (cos x cosh y - i sin x sinh y)"),
    ("cplx.cosh", "complex cosh: hyperbolic cosine of a complex number z = [re, im]"),
    ("cplx.div", "complex div: z1 / z2, quotient of two complex numbers [re, im]; division by 0 is an error"),
    ("cplx.exp", "complex exp: complex exponential e^z for z = [re, im] (Euler formula e^x (cos y + i sin y))"),
    ("cplx.from_imag", "complex from imag: build the pure imaginary number [0, im] from a real im (im * i)"),
    ("cplx.from_polar", "complex from polar: build [re, im] from modulus r >= 0 and angle theta in radians (r e^(i theta), polar to rectangular)"),
    ("cplx.from_real", "complex from real: build the complex number [re, 0] from a real number (promote real to complex)"),
    ("cplx.is_imag", "complex is imag: true if z = [re, im] is purely imaginary (re = 0 and im != 0)"),
    ("cplx.is_real", "complex is real: true if the imaginary part of z = [re, im] is exactly 0"),
    ("cplx.ln", "complex ln: principal natural logarithm of z = [re, im], ln|z| + i arg z; z = 0 is an error"),
    ("cplx.mul", "complex mul: z1 * z2, product of two complex numbers [re, im]"),
    ("cplx.norm_sq", "complex norm sq: squared modulus |z|^2 = re^2 + im^2 of z = [re, im] (squared magnitude, no sqrt, real)"),
    ("cplx.normalize", "complex normalize: unit complex number z/|z| with the same phase (unit vector); z = 0 is an error"),
    ("cplx.phase_deg", "complex phase deg: argument (phase angle) of z = [re, im] in degrees, atan2(im, re) in -180..180"),
    ("cplx.pow_int", "complex pow int: z^n for integer n (positive, zero or negative) by repeated multiplication (square-and-multiply)"),
    ("cplx.pow_real", "complex pow real: z^p for real exponent p via exp(p ln z), principal branch; z = 0 is an error"),
    ("cplx.recip", "complex recip: reciprocal 1/z of z = [re, im], multiplicative inverse; z = 0 is an error"),
    ("cplx.rotate", "complex rotate: rotate z = [re, im] about the origin by angle_rad radians (multiply by e^(i angle))"),
    ("cplx.rotate_deg", "complex rotate deg: rotate z = [re, im] about the origin by angle in degrees (multiply by e^(i angle))"),
    ("cplx.scale", "complex scale: multiply z = [re, im] by a real factor (scalar multiplication of both parts)"),
    ("cplx.sin", "complex sin: sine of a complex number z = [re, im] (sin x cosh y + i cos x sinh y)"),
    ("cplx.sinh", "complex sinh: hyperbolic sine of a complex number z = [re, im]"),
    ("cplx.sqrt", "complex sqrt: principal square root of z = [re, im] (real part >= 0), defined for negative reals too"),
    ("cplx.sub", "complex sub: z1 - z2, difference of two complex numbers [re, im]"),
    ("cplx.tan", "complex tan: tangent of a complex number z = [re, im] as sin z / cos z"),
    ("cplx.tanh", "complex tanh: hyperbolic tangent of a complex number z = [re, im] as sinh z / cosh z"),
    ("cplx.to_polar", "complex to polar: convert z = [re, im] to [modulus r, angle theta in radians] (rectangular to polar)"),
    ("eng.capacitance_parallel", "equivalent capacitance of capacitors in parallel = sum of farads from an array; values must be nonnegative"),
    ("eng.capacitance_series", "equivalent capacitance of capacitors in series = 1 / sum(1/C) in farads from an array; values positive"),
    ("eng.current_divider_two", "current divider current through R1 = I_total R2 / (R1 + R2) in amps for two parallel resistors in ohms"),
    ("eng.heat_power", "heat transfer rate (thermal power) = heat in joules / time in seconds in watts"),
    ("eng.hydraulic_power", "hydraulic power P = rho g Q h in watts from density, gravity, flow rate in m^3/s and head in meters"),
    ("eng.power_vr", "electrical power P = V^2 / R in watts from voltage in volts and resistance in ohms"),
    ("eng.resistance_parallel", "equivalent resistance of resistors in parallel = 1 / sum(1/R) in ohms from an array; values positive"),
    ("eng.resistance_series", "equivalent resistance of resistors in series = sum of ohms from an array; values nonnegative"),
    ("eng.spring_constant", "Hooke's law spring constant k = F / x in N/m from force in newtons and displacement in meters"),
    ("eng.thermal_energy", "heat energy Q = m c dT in joules from mass in kg, specific heat in J/(kg K) and temperature change in K"),
    ("mat.adjugate", "adjugate (classical adjoint, adjunct) of a square matrix: transpose of the cofactor matrix, up to 12x12"),
    ("mat.cholesky", "Cholesky decomposition of a symmetric positive definite matrix, returns lower triangular L with A = L L^T"),
    ("mat.cofactor", "cofactor C(row,col) of a square matrix: (-1)^(row+col) times the minor determinant, 0-based indices"),
    ("mat.col", "extract column by 0-based index from a matrix as a vector"),
    ("mat.col_mean", "mean of each column of a matrix (column averages), returns vector"),
    ("mat.concat_cols", "horizontally concatenate two matrices side by side (hstack, append columns); row counts must match"),
    ("mat.concat_rows", "vertically stack two matrices (vstack, append rows); column counts must match"),
    ("mat.condition_inf", "infinity-norm condition number of a square matrix: ||A||_inf * ||A^-1||_inf; error if singular"),
    ("mat.diag_extract", "extract the main diagonal of a matrix as a vector"),
    ("mat.flatten", "flatten a matrix into a single vector in row-major order"),
    ("mat.hadamard", "Hadamard product: element-wise (entrywise) multiplication of two same-shape matrices"),
    ("mat.is_diagonal", "check whether a matrix is diagonal (all off-diagonal entries within tolerance of 0); optional tolerance, default 1e-12"),
    ("mat.is_identity", "check whether a matrix is the identity matrix within tolerance; optional tolerance, default 1e-12"),
    ("mat.is_lower_triangular", "check whether a square matrix is lower triangular (entries above diagonal near 0); optional tolerance, default 1e-12"),
    ("mat.is_square", "check whether a matrix has equal number of rows and columns"),
    ("mat.is_symmetric", "check whether a square matrix equals its transpose within tolerance; optional tolerance, default 1e-12"),
    ("mat.is_upper_triangular", "check whether a square matrix is upper triangular (entries below diagonal near 0); optional tolerance, default 1e-12"),
    ("mat.lu", "LU decomposition with partial pivoting of a square matrix: returns {l, u, p} with row permutation vector p; error if singular"),
    ("mat.max_abs", "largest absolute value of any entry in a matrix (max-norm, Chebyshev entrywise norm)"),
    ("mat.mean", "arithmetic mean (average) of all entries of a matrix"),
    ("mat.minor", "minor M(row,col) of a square matrix: determinant after deleting that row and column, 0-based indices"),
    ("mat.norm1", "matrix 1-norm: maximum absolute column sum"),
    ("mat.norm_inf", "matrix infinity-norm: maximum absolute row sum"),
    ("mat.power", "raise a square matrix to an integer power by repeated squaring; negative exponent uses the inverse; exponent 0 gives identity"),
    ("mat.qr", "QR decomposition by classical Gram-Schmidt: returns {q, r}, needs rows >= cols and full column rank"),
    ("mat.rank", "rank of a matrix by Gauss-Jordan elimination with partial pivoting, pivot tolerance 1e-12"),
    ("mat.reshape", "reshape a flat list of values into a rows x cols matrix, row-major; length must equal rows*cols"),
    ("mat.row", "extract row by 0-based index from a matrix as a vector"),
    ("mat.row_mean", "mean of each row of a matrix (row averages), returns vector"),
    ("mat.solve", "solve linear system A x = b for x by Gauss-Jordan elimination with partial pivoting; error if A is singular (max 64x64)"),
    ("mat.swap_cols", "swap two columns of a matrix by 0-based indices, returns new matrix"),
    ("mat.swap_rows", "swap two rows of a matrix by 0-based indices, returns new matrix"),
    ("num.absolute_error", "absolute error |approx - exact| between exact and approximate value"),
    ("num.argmax", "index (0-based) of the first maximum element of a list of numbers"),
    ("num.argmin", "index (0-based) of the first minimum element of a list of numbers"),
    ("num.backward_diff", "finite difference of samples with step h: list of (y[i+1]-y[i])/h (same formula as forward_diff in this code)"),
    ("num.central_diff", "central difference derivative of samples with step h: (y[i+1]-y[i-1])/(2h) for interior points"),
    ("num.cumulative_trapezoid", "running integral by the trapezoidal rule over x and y samples, starts at 0, returns cumulative sums"),
    ("num.euler_ode", "solve ODE y' = f(x,y) with the forward Euler method from (x0,y0) to x_end in n steps; expr is a formula object, returns final y"),
    ("num.false_position", "find root of expr(x) in bracket [lower,upper] with the false position (regula falsi) method; needs sign change; stops when |f|<=tol"),
    ("num.forward_diff", "forward difference derivative of samples with step h: list of (y[i+1]-y[i])/h"),
    ("num.geomspace", "n geometric progression points from start to stop (logarithmically spaced, numpy geomspace); start and stop must be positive"),
    ("num.integrate_midpoint", "numerical integration of expr(x) from lower to upper by the midpoint rule (rectangle method) with n intervals"),
    ("num.integrate_simpson_expr", "numerical integration of expr(x) from lower to upper by Simpson's rule with an even number of intervals"),
    ("num.interpolate_lagrange", "Lagrange polynomial interpolation through nodes (x_nodes, y_nodes) evaluated at x_query"),
    ("num.interpolate_linear", "piecewise linear interpolation at x_query over strictly ascending x nodes; query must lie within the node range"),
    ("num.linspace", "n evenly spaced points from start to stop inclusive (numpy linspace)"),
    ("num.logspace", "n points spaced evenly on log scale: base^(exponent) for exponents from start_exp to stop_exp; optional base, default 10"),
    ("num.newton_forward_step", "one damped Newton-Raphson update x - damping*f(x)/f'(x) from given f_x and df_x; error if derivative is 0"),
    ("num.percent_error", "percent error |approx - exact| / |exact| * 100; error if exact is 0"),
    ("num.relative_error", "relative error |approx - exact| / |exact|; error if exact is 0"),
    ("num.richardson_derivative", "derivative of expr(x) at x by Richardson extrapolation of central differences: (4*D(h/2)-D(h))/3"),
    ("num.rk4_ode", "solve ODE y' = f(x,y) with classical fourth-order Runge-Kutta (RK4) from (x0,y0) to x_end in n steps; returns final y"),
    ("num.secant", "find root of expr(x) with the secant method from two initial guesses x0, x1; optional tolerance and max iterations"),
    ("num.second_derivative_expr", "second derivative of expr(x) at x by central finite difference (f(x+h)-2f(x)+f(x-h))/h^2; optional h, default 1e-4"),
    ("num.trapezoid_uniform", "integrate uniformly spaced samples with step h by the trapezoidal rule (trapezium rule)"),
    ("phys.de_broglie", "de Broglie wavelength = h / |p| in meters from momentum in kg m/s (Planck constant)"),
    ("phys.kinematic_s", "kinematic displacement s = u t + 1/2 a t^2 in meters from initial velocity, acceleration and time (constant acceleration)"),
    ("phys.kinematic_v", "kinematic final velocity v = u + a t in m/s from initial velocity, acceleration and time (constant acceleration)"),
    ("phys.kinematic_v2", "kinematic final velocity v = sqrt(u^2 + 2 a s) from initial velocity, acceleration and distance (no time)"),
    ("phys.mass_energy", "mass-energy equivalence E = m c^2 in joules from mass in kg (Einstein rest energy)"),
    ("phys.photon_energy", "photon energy E = h f in joules from frequency in hertz (Planck relation)"),
    ("phys.potential_energy", "gravitational potential energy U = m g h in joules from mass, gravitational acceleration and height"),
    ("phys.projectile_max_height", "projectile maximum height H = v^2 sin^2(theta) / (2g) from launch speed and launch angle in radians (g default 9.80665)"),
    ("phys.projectile_time", "projectile time of flight T = 2 v sin(theta) / g from launch speed and launch angle in radians (g default 9.80665)"),
    ("phys.speed", "average speed = distance / time in m/s"),
    ("phys.torque", "torque tau = r F sin(theta) in newton meters from lever arm radius, force and angle in radians"),
    ("phys.weight", "weight force W = m g in newtons from mass in kg and gravitational acceleration"),
    ("phys.work", "mechanical work W = F d cos(theta) in joules from force, displacement and angle in radians"),
    ("prob.bayes_negative", "Bayes theorem probability of condition given a negative test from prior, sensitivity, specificity (negative predictive value)"),
    ("prob.bayes_positive", "Bayes theorem probability of condition given a positive test from prior, sensitivity, specificity (posterior, positive predictive value)"),
    ("prob.bernoulli_mean", "mean (expected value) of a Bernoulli distribution with success probability p"),
    ("prob.bernoulli_pmf", "Bernoulli probability mass function: p for outcome 1, 1-p for outcome 0"),
    ("prob.bernoulli_variance", "variance of a Bernoulli distribution, p*(1-p)"),
    ("prob.binary_cross_entropy", "binary cross-entropy (log loss) for true label y and predicted probability p, natural log: -(y ln p + (1-y) ln(1-p))"),
    ("prob.binomial_mean", "mean (expected value) of a binomial distribution, n trials times success probability p"),
    ("prob.binomial_variance", "variance of a binomial distribution, n*p*(1-p)"),
    ("prob.complement", "complement probability of an event, 1 - p"),
    ("prob.conditional", "conditional probability P(A|B) = P(A and B) / P(B); division by zero error if P(B) is 0"),
    ("prob.discrete_variance", "variance of a discrete random variable from values and their probabilities, sum p*(x-mean)^2"),
    ("prob.expected_value", "expected value (mean) of a discrete random variable from values and probabilities, sum x*p"),
    ("prob.exponential_mean", "mean of an exponential distribution from rate lambda, 1/rate"),
    ("prob.exponential_variance", "variance of an exponential distribution from rate lambda, 1/rate^2"),
    ("prob.geometric_cdf", "geometric distribution cumulative distribution function: probability first success occurs within k trials, 1-(1-p)^k"),
    ("prob.geometric_mean", "mean (expected number of trials to first success) of a geometric distribution, 1/p"),
    ("prob.geometric_pmf", "geometric distribution probability mass function: first success on trial k, (1-p)^(k-1)*p"),
    ("prob.geometric_variance", "variance of a geometric distribution (trials to first success), (1-p)/p^2"),
    ("prob.hypergeometric_pmf", "hypergeometric probability mass function: k successes in n draws without replacement from population N with K successes"),
    ("prob.intersection_independent", "probability of both independent events A and B (intersection, AND), P(A)*P(B)"),
    ("prob.js_bernoulli", "Jensen-Shannon divergence between two Bernoulli distributions with parameters p and q (natural log, nats)"),
    ("prob.kl_bernoulli", "Kullback-Leibler divergence KL(p||q) between two Bernoulli distributions with parameters p and q (natural log, nats)"),
    ("prob.logit", "logit (log-odds) of a probability, ln(p/(1-p)); inverse of the logistic sigmoid"),
    ("prob.negative_binomial_pmf", "negative binomial probability mass function: r-th success on trial k, C(k-1,r-1) p^r (1-p)^(k-r)"),
    ("prob.normal_interval", "probability a normal (Gaussian) variable falls between lower and upper bounds, cdf(upper)-cdf(lower) given mean and standard deviation"),
    ("prob.normal_mean", "mean of a normal (Gaussian) distribution; returns the mean argument after validating positive standard deviation"),
    ("prob.normal_variance", "variance of a normal (Gaussian) distribution, standard deviation squared (mean argument ignored)"),
    ("prob.normal_z", "z-score of x under a normal distribution, (x - mean) / standard deviation"),
    ("prob.normalize_weights", "normalize a list of weights to probabilities summing to 1 (divide each by the total)"),
    ("prob.odds_ratio", "odds ratio of two probabilities, (p1/(1-p1)) / (p2/(1-p2))"),
    ("prob.t_pdf", "Student t density: probability density function of the t distribution at x with df degrees of freedom"),
    ("prob.t_ppf", "Student t quantile: inverse CDF (percent point function) of the t distribution for probability p and df degrees of freedom"),
    ("prob.chi2_pdf", "chi-square density: probability density function of the chi-squared distribution at x with df degrees of freedom"),
    ("prob.chi2_ppf", "chi-square quantile: inverse CDF (percent point function) of the chi-squared distribution for p and df; critical value"),
    ("prob.f_pdf", "F density: probability density function of the F (Fisher-Snedecor) distribution at x with df1 and df2 degrees of freedom"),
    ("prob.f_ppf", "F quantile: inverse CDF (percent point function) of the F distribution for p with df1 and df2; critical value for ANOVA"),
    ("prob.normal_ppf", "normal quantile: inverse CDF (probit, percent point function) of the normal distribution for p with mean and std; z critical value"),
    ("prob.gamma_pdf", "gamma density: probability density function at x with shape k and scale theta (scale, not rate)"),
    ("prob.gamma_cdf", "gamma cumulative probability: CDF P(X <= x) of the gamma distribution with shape and scale (not rate)"),
    ("prob.beta_pdf", "beta density: probability density function of the beta distribution at x in [0,1] with shape parameters a and b"),
    ("prob.beta_cdf", "beta cumulative probability: CDF (regularized incomplete beta function) at x in [0,1] with shape parameters a and b"),
    ("prob.lognormal_pdf", "lognormal density: probability density function at x >= 0 where ln(x) is normal with mean mu and std sigma"),
    ("prob.lognormal_cdf", "lognormal cumulative probability: CDF P(X <= x) where ln(x) is normal with mean mu and std sigma (log-space parameters)"),
    ("prob.weibull_pdf", "Weibull density: probability density function at x >= 0 with shape k and scale lambda (reliability, failure time)"),
    ("prob.weibull_cdf", "Weibull cumulative probability: CDF P(X <= x) = 1 - exp(-(x/scale)^shape) with shape and scale (failure probability)"),
    ("prob.poisson_mean", "mean of a Poisson distribution, equal to its rate lambda"),
    ("prob.poisson_variance", "variance of a Poisson distribution, equal to its rate lambda"),
    ("prob.total_probability", "law of total probability: sum of conditional probabilities P(A|B_i) weighted by partition probabilities P(B_i) (weights must sum to 1)"),
    ("prob.uniform_mean", "mean of a continuous uniform distribution on [lower, upper], (a+b)/2"),
    ("prob.uniform_variance", "variance of a continuous uniform distribution on [lower, upper], (b-a)^2/12"),
    ("prob.union_independent", "probability of A or B for independent events (union, OR), P(A)+P(B)-P(A)*P(B)"),
    ("reg.linear", "regression linear: simple least squares line fit y on x (ordinary least squares); returns slope, intercept and r2 object"),
    ("reg.linear_intercept", "regression linear intercept: y-intercept b of the least squares line fit of y on x (OLS)"),
    ("reg.linear_r2", "regression linear r2: coefficient of determination R squared of the least squares line fit of y on x (goodness of fit)"),
    ("reg.linear_slope", "regression linear slope: slope m of the least squares line fit of y on x (OLS trend line gradient)"),
    ("reg.mae", "regression mae: mean absolute error of the residuals of the least squares line fit of y on x (not of two raw lists)"),
    ("reg.mse", "regression mse: mean squared error of the residuals of the least squares line fit of y on x (SSE divided by n)"),
    ("reg.origin_slope", "regression origin slope: least squares slope of y on x through the origin (no intercept), sum(xy)/sum(x^2)"),
    ("reg.predict", "regression predict: evaluate a line slope*x + intercept for a given slope, intercept and x (number or list of x)"),
    ("reg.residuals", "regression residuals: list of y minus fitted value for each point of the least squares line fit of y on x (errors)"),
    ("reg.rmse", "regression rmse: root mean squared error of the residuals of the least squares line fit of y on x (SSE/n, then sqrt)"),
    ("reg.sse", "regression sse: sum of squared errors (residual sum of squares, RSS) of the least squares line fit of y on x"),
    ("reg.standard_error", "regression standard error: residual standard error sqrt(SSE/(n-2)) of the least squares line fit of y on x; needs 3+ points"),
    ("reg.weighted_linear", "regression weighted linear: weighted least squares line fit of y on x with weights (WLS); returns slope and intercept"),
    ("signal.apply_bartlett", "multiply samples by a Bartlett (triangular) window to reduce spectral leakage"),
    ("signal.apply_blackman", "multiply samples by a Blackman window to reduce spectral leakage"),
    ("signal.apply_hamming", "multiply samples by a Hamming window (0.54-0.46cos) to reduce spectral leakage"),
    ("signal.apply_hann", "multiply samples by a Hann (Hanning) window to reduce spectral leakage"),
    ("signal.clip", "clip (clamp) samples to the range [min_value, max_value] (hard limiter, saturation)"),
    ("signal.crest_factor", "crest factor of a signal, peak absolute value divided by RMS (peak-to-average amplitude ratio)"),
    ("signal.db10", "convert a power ratio to decibels (dB), 10*log10(ratio)"),
    ("signal.db20", "convert an amplitude (voltage) ratio to decibels (dB), 20*log10(ratio)"),
    ("signal.dft", "discrete Fourier transform of real samples (naive O(n^2) DFT, up to 2048 points) returning [re, im] pairs"),
    ("signal.fft", "fast Fourier transform (FFT) of real samples, length must be a power of two, returns [re, im] pairs"),
    ("signal.from_db10", "convert decibels to a power ratio, 10^(dB/10) (inverse of db10)"),
    ("signal.from_db20", "convert decibels to an amplitude (voltage) ratio, 10^(dB/20) (inverse of db20)"),
    ("signal.idft", "inverse discrete Fourier transform of [re, im] spectrum (up to 2048 points, scaled by 1/n)"),
    ("signal.ifft", "inverse fast Fourier transform (IFFT) of [re, im] spectrum, length power of two, scaled by 1/n"),
    ("signal.magnitude_spectrum", "magnitude (amplitude) spectrum of a complex [re, im] spectrum, sqrt(re^2+im^2) per bin"),
    ("signal.mean", "mean (average, DC offset) of signal samples"),
    ("signal.pad_zero", "zero-pad samples at the end up to a target length"),
    ("signal.phase_spectrum", "phase spectrum (angle) of a complex [re, im] spectrum in radians, atan2(im, re) per bin"),
    ("signal.power_spectrum", "power spectrum of a complex [re, im] spectrum, re^2+im^2 per bin (not normalized by n)"),
    ("signal.rectify", "full-wave rectify a signal, absolute value of each sample"),
    ("signal.resample_linear", "resample a signal to n output points using linear interpolation"),
    ("signal.reverse", "reverse the order of signal samples (time reversal)"),
    ("signal.rfft", "real FFT of real samples (power-of-two length), keeps the n/2+1 non-negative-frequency [re, im] bins"),
    ("signal.snr", "signal-to-noise ratio in decibels, 10*log10(mean signal power / mean noise power) from two equal-length sample arrays"),
    ("signal.window_bartlett", "generate a symmetric Bartlett (triangular) window of n points"),
    ("signal.window_blackman", "generate a symmetric Blackman window of n points"),
    ("signal.window_hamming", "generate a symmetric Hamming window of n points"),
    ("signal.window_hann", "generate a symmetric Hann (Hanning) window of n points"),
    ("signal.zcr_rate", "zero-crossing rate: sign changes between adjacent samples divided by (length - 1)"),
    ("stat.autocorr", "lag-k autocorrelation of a time series (Pearson correlation of series with itself shifted by lag; 1<=lag<length)"),
    ("stat.center", "center data by subtracting the mean from each value (mean-centering, demean)"),
    ("stat.ecdf", "empirical cumulative distribution function: fraction of values less than or equal to a given point"),
    ("stat.entropy", "Shannon entropy in bits (log2) of the frequency distribution of distinct labels or values"),
    ("stat.five_number", "five-number summary of values: minimum, first quartile, median, third quartile, maximum (linear-interpolated percentiles)"),
    ("stat.frequency", "frequency table of values: list of [value, count] pairs for each distinct value (histogram counts)"),
    ("stat.gini_coefficient", "Gini coefficient of inequality for non-negative values (income inequality measure, 0 equal to near 1 unequal)"),
    ("stat.gini_impurity", "Gini impurity of class labels, 1 - sum of squared class proportions (decision tree split criterion)"),
    ("stat.lag", "lag a series by k steps: drops the first k values (shifted series, time series lag)"),
    ("stat.mae", "mean absolute error (MAE) between actual and predicted values, mean of |actual - predicted|"),
    ("stat.mape", "mean absolute percentage error (MAPE) in percent between actual and predicted, mean |(a-p)/a|*100; error if an actual is 0"),
    ("stat.median_abs_deviation", "median absolute deviation (MAD) of values, median of |x - median| (robust spread, unscaled)"),
    ("stat.mse", "mean squared error (MSE) between actual and predicted values, mean of (actual - predicted)^2"),
    ("stat.outlier_iqr", "outliers by the IQR rule (Tukey fences): values below Q1-1.5*IQR or above Q3+1.5*IQR"),
    ("stat.outlier_z", "outliers by z-score: values whose |z| using population standard deviation exceeds a threshold (default 3)"),
    ("stat.pooled_mean", "pooled mean of two samples, combined sum divided by combined count"),
    ("stat.pooled_variance", "pooled variance of two samples using sample variances weighted by n-1 (as in the two-sample t-test)"),
    ("stat.quantile", "quantile of values at fraction q in [0,1] with linear interpolation (percentile)"),
    ("stat.quartiles", "quartiles of values: first quartile, median, third quartile (25th, 50th, 75th percentiles, linear interpolation)"),
    ("stat.ranks", "1-based ranks of values with ties given the average rank (fractional ranking)"),
    ("stat.residuals", "residuals between actual and predicted values, actual minus predicted for each element"),
    ("stat.rmse", "root mean squared error (RMSE) between actual and predicted values, sqrt of mean squared difference"),
    ("stat.sample_covariance", "sample covariance of x and y (n-1 denominator, Bessel correction)"),
    ("stat.spearman", "Spearman rank correlation coefficient of x and y (Pearson correlation of average ranks)"),
    ("stat.sse", "sum of squared errors (SSE, residual sum of squares) between actual and predicted values"),
    ("stat.standardize_sample", "standardize values to z-scores using sample mean and sample standard deviation (n-1)"),
    ("stat.trimmed_mean", "trimmed mean: average after removing floor(pct/100*n) values from each tail (pct in [0,50))"),
    ("stat.unique_count", "number of distinct values (cardinality, count of unique values) in a list"),
    ("stat.winsorized_mean", "winsorized mean: clamp floor(pct/100*n) values at each tail to the nearest kept value, then average (pct in [0,50))"),
    ("test.t_paired", "paired t statistic: t = mean(a-b) / (sd(a-b)/sqrt(n)) for two matched samples (paired t-test statistic, no p-value)"),
    ("test.eta_squared", "one-way eta squared: effect size SS_between / SS_total of grouped samples in ANOVA (share of variance explained)"),
    ("test.omega_squared", "one-way omega squared: less biased ANOVA effect size of grouped samples (variance explained); can be negative"),
    ("disc.bell", "Bell number B(n): number of set partitions of n elements, exact big integer string (n up to 300)"),
    ("disc.central_binomial", "central binomial coefficient C(2n,n) as exact big integer string"),
    ("disc.circular_permutations", "number of circular arrangements (necklace seating) of n distinct items around a table: (n-1)!, n >= 1"),
    ("disc.collatz_steps", "number of Collatz (3n+1, hailstone) steps for n to reach 1; n=1 gives 0, n=0 is an error"),
    ("disc.compositions", "number of compositions of n into k positive parts (ordered partitions, stars and bars) = C(n-1,k-1)"),
    ("disc.derangements", "number of derangements !n (permutations of n items with no fixed point, subfactorial), exact big integer string"),
    ("disc.digit_sum", "sum of the decimal digits of n (n may be a very long digit string)"),
    ("disc.digital_root", "digital root of n: repeated decimal digit sum until a single digit (0 for 0), computed as 1+(s-1) mod 9"),
    ("disc.handshake", "handshake problem: number of pairwise handshakes among n people = n(n-1)/2 = C(n,2)"),
    ("disc.hexagonal", "nth hexagonal number n(2n-1)"),
    ("disc.jacobsthal", "nth Jacobsthal number J(n): J(0)=0, J(1)=1, J(n)=J(n-1)+2*J(n-2), exact big integer string"),
    ("disc.lah", "unsigned Lah number L(n,k): ways to split n items into k non-empty ordered lists = C(n-1,k-1)*n!/k!"),
    ("disc.lattice_paths", "number of monotone lattice paths (right/up moves) across an x by y grid = C(x+y,x)"),
    ("disc.lucas", "nth Lucas number: L(0)=2, L(1)=1, L(n)=L(n-1)+L(n-2), exact big integer string"),
    ("disc.multinomial", "multinomial coefficient (sum of counts)! / product of counts! from a list of counts, exact big integer string"),
    ("disc.multiset", "number of multisets of size k from n types (combinations with repetition, stars and bars) = C(n+k-1,k)"),
    ("disc.ncr", "binomial coefficient n choose k (combinations nCr) as exact big integer string; error if k > n"),
    ("disc.pell", "nth Pell number P(n): P(0)=0, P(1)=1, P(n)=2*P(n-1)+P(n-2), exact big integer string"),
    ("disc.pentagonal", "nth pentagonal number n(3n-1)/2"),
    ("disc.power_set_count", "size of the power set of an n-element set = 2^n, exact big integer string (n up to 100000)"),
    ("disc.stirling2", "Stirling number of the second kind S(n,k): partitions of n items into k non-empty subsets, exact big integer string"),
    ("disc.sum_cubes", "sum of the first n cubes 1^3+...+n^3 = (n(n+1)/2)^2 (Nicomachus)"),
    ("disc.sum_squares", "sum of the first n squares 1^2+...+n^2 = n(n+1)(2n+1)/6"),
    ("disc.surjections", "number of surjective (onto) functions from an n-set to a k-set by inclusion-exclusion, sum (-1)^i C(k,i) (k-i)^n"),
    ("disc.tetrahedral", "nth tetrahedral number n(n+1)(n+2)/6 (triangular pyramidal number)"),
    ("disc.triangular", "nth triangular number n(n+1)/2 = 1+2+...+n, exact big integer string"),
    ("disc.tribonacci", "nth Tribonacci number: T(0)=0, T(1)=0, T(2)=1, each term sum of previous three, exact big integer string"),
    ("disc.weak_compositions", "number of weak compositions of n into k non-negative parts (stars and bars) = C(n+k-1,k-1)"),
    ("chem.beer_lambert", "Beer-Lambert law absorbance A = epsilon l c from molar absorptivity, path length and concentration (spectrophotometry)"),
    ("chem.boiling_point_elevation", "boiling point elevation dTb = i Kb m from van't Hoff factor, ebullioscopic constant and molality (colligative property)"),
    ("chem.dilution_c2", "dilution final concentration C2 = C1 V1 / V2 from initial concentration, initial volume and final volume"),
    ("chem.dilution_v2", "dilution final volume V2 = C1 V1 / C2 from initial concentration, initial volume and target concentration"),
    ("chem.equivalent_weight", "equivalent weight = molar mass / n-factor (valence, equivalents per mole)"),
    ("chem.freezing_point_depression", "freezing point depression dTf = i Kf m from van't Hoff factor, cryoscopic constant and molality (colligative property)"),
    ("chem.h_from_ph", "hydrogen ion concentration [H+] = 10^(-pH) in mol/L from pH"),
    ("chem.henderson_hasselbalch", "Henderson-Hasselbalch buffer pH = pKa + log10([A-]/[HA]) from pKa, conjugate base and weak acid concentrations"),
    ("chem.mass_from_moles", "mass in grams = moles * molar mass (g/mol)"),
    ("chem.mass_percent", "mass percent (weight percent) = part / total * 100"),
    ("chem.molality", "molality m = moles of solute / kilograms of solvent (mol/kg)"),
    ("chem.molarity", "molarity M = moles of solute / liters of solution (mol/L)"),
    ("chem.moles_from_mass", "moles n = mass in grams / molar mass (g/mol)"),
    ("chem.moles_from_molarity", "moles of solute n = molarity * volume in liters"),
    ("chem.moles_from_particles", "moles from number of particles (atoms, molecules) divided by Avogadro's number 6.02214076e23"),
    ("chem.normality", "normality N = molarity * n-factor (equivalents per liter)"),
    ("chem.oh_from_poh", "hydroxide ion concentration [OH-] = 10^(-pOH) in mol/L from pOH"),
    ("chem.osmotic_pressure", "osmotic pressure Pi = i M R T in pascals (van't Hoff) from molarity in mol/m3, kelvin and van't Hoff factor"),
    ("chem.particles_from_moles", "number of particles (atoms, molecules) = moles * Avogadro's number 6.02214076e23"),
    ("chem.ph_from_h", "pH = -log10([H+]) from hydrogen ion concentration in mol/L"),
    ("chem.ph_from_poh", "pH from pOH using pH = 14 - pOH (at 25 C)"),
    ("chem.poh_from_oh", "pOH = -log10([OH-]) from hydroxide ion concentration in mol/L"),
    ("chem.poh_from_ph", "pOH from pH using pOH = 14 - pH (at 25 C)"),
    ("chem.ppb", "parts per billion = part / total * 1e9"),
    ("chem.ppm", "parts per million = part / total * 1e6"),
    ("chem.volume_percent", "volume percent = part / total * 100 (v/v concentration)"),
    ("net.address_count", "total number of IPv4 addresses in a subnet (2 to the power 32 minus CIDR prefix length), including network and broadcast"),
    ("net.bandwidth_delay_product", "bandwidth-delay product in bytes from link bits per second and round-trip time in seconds (bits/s x RTT / 8)"),
    ("net.baud_from_bitrate", "symbol rate (baud) from bit rate in bits per second divided by bits per symbol"),
    ("net.bitrate_from_baud", "bit rate in bits per second from baud (symbols per second) times bits per symbol"),
    ("net.bits_per_symbol", "bits per symbol from number of modulation levels (log base 2 of levels, needs at least 2)"),
    ("net.broadcast", "broadcast address of an IPv4 subnet (last address, dotted) from an address and CIDR prefix length"),
    ("net.cidr_normalize", "normalize a CIDR string like 10.1.2.3/24 to its network address form 10.1.2.0/24 (host bits cleared)"),
    ("net.contains", "check whether an IPv4 address lies inside a CIDR block (subnet membership test), returns true or false"),
    ("net.first_host", "first usable host address of an IPv4 subnet from an address and CIDR prefix length (/31 and /32 return the network address)"),
    ("net.fragment_count", "number of IP fragments needed for a payload given MTU and header bytes (fragment data rounded down to multiple of 8)"),
    ("net.goodput", "goodput in bits per second: raw link rate times payload bytes over total bytes (protocol overhead removed)"),
    ("net.host_offset", "offset (index) of an IPv4 address within a CIDR block counted from the network address; errors if outside the block"),
    ("net.ipv4_to_u32", "convert dotted IPv4 address string to 32-bit unsigned integer (big-endian numeric form)"),
    ("net.last_host", "last usable host address of an IPv4 subnet from an address and CIDR prefix length (/31 and /32 return the broadcast address)"),
    ("net.mask_from_prefix", "dotted subnet mask (netmask) from CIDR prefix length 0-32, e.g. 24 gives 255.255.255.0"),
    ("net.mtu_payload", "maximum payload bytes per packet: MTU minus header bytes"),
    ("net.network", "network address of an IPv4 subnet (address AND subnet mask) from an address and CIDR prefix length, dotted string"),
    ("net.nth_host", "IPv4 address at a given zero-based offset from the network address of a CIDR block; errors if offset is beyond block size"),
    ("net.overhead_percent", "protocol overhead percent: (total bytes minus payload bytes) / total bytes x 100"),
    ("net.packet_rate", "packets per second a link carries: bits per second divided by packet size in bytes times 8"),
    ("net.prefix_from_mask", "CIDR prefix length from a dotted IPv4 subnet mask (count of leading one bits); errors on non-contiguous masks"),
    ("net.propagation_delay", "propagation delay in seconds: distance in meters divided by signal speed in meters per second"),
    ("net.same_subnet", "check whether two IPv4 addresses are in the same subnet for a given CIDR prefix length, returns true or false"),
    ("net.serialization_delay", "serialization (transmission) delay in seconds to put bytes on a link: bytes x 8 / bits per second"),
    ("net.subnet_count", "number of subnets when splitting a block from one CIDR prefix length into a longer one (2 to the power of the difference)"),
    ("net.subnet_index", "zero-based index of the fixed-size subnet (for a prefix length) containing an IPv4 address, counted from 0.0.0.0"),
    ("net.supernet", "supernet (route summarization) of a CIDR block at a shorter prefix length, returns network CIDR string"),
    ("net.tcp_window_bytes", "TCP window size in bytes needed to fill a link: bits per second x round-trip time in seconds / 8 (bandwidth-delay product)"),
    ("net.transfer_time", "file transfer time in seconds from size in bytes and link speed in bits per second (bytes x 8 / bps)"),
    ("net.u32_to_ipv4", "convert 32-bit unsigned integer to dotted-quad IPv4 address string"),
    ("net.usable_host_count", "usable host addresses in an IPv4 subnet from CIDR prefix length (total minus 2; /31 gives 2, /32 gives 1)"),
    ("net.utilization", "link utilization percent: used divided by capacity x 100"),
    ("net.wildcard_from_prefix", "wildcard mask (inverse netmask, ACL style) in dotted form from CIDR prefix length, e.g. 24 gives 0.0.0.255"),
    ("color.alpha_over", "Porter-Duff alpha compositing (source over) of non-premultiplied RGBA foreground onto background, rgb 0-255 and alpha 0-1"),
    ("color.brightness", "adjust brightness by adding a delta to each RGB channel (0-255), result clamped to 0-255"),
    ("color.clamp_rgb", "clamp each RGB channel to the range 0-255"),
    ("color.cmyk_to_rgb", "convert CMYK (each 0-1) to RGB 0-255 using r = 255 x (1-c) x (1-k)"),
    ("color.contrast_adjust", "adjust contrast of an RGB color (0-255) by a factor around mid-gray 128, clamped to 0-255"),
    ("color.contrast_ratio", "WCAG contrast ratio between two RGB colors (0-255) from relative luminance, ranges 1 to 21"),
    ("color.grayscale_luma", "convert RGB (0-255) to grayscale using Rec. 709 luma weights 0.2126 0.7152 0.0722, returns gray as RGB triple"),
    ("color.hex_to_rgb", "parse a 6-digit hex color string like #FF8800 into integer RGB 0-255"),
    ("color.hsl_to_rgb", "convert HSL (hue degrees 0-360, saturation and lightness 0-1) to RGB 0-255"),
    ("color.hsv_to_rgb", "convert HSV or HSB (hue degrees, saturation and value 0-1) to RGB 0-255"),
    ("color.invert", "invert an RGB color (0-255): negative color 255 minus each channel"),
    ("color.linear_to_srgb", "convert linear-light RGB (0-1) to gamma-encoded sRGB 0-255 (inverse sRGB transfer function, gamma encoding)"),
    ("color.mix", "linear interpolation (lerp, blend) between two RGB colors (0-255) by fraction t in 0-1"),
    ("color.premultiply", "premultiply RGB (0-255) by alpha (0-1), returns premultiplied RGBA"),
    ("color.relative_luminance", "WCAG relative luminance (0-1) of an sRGB color given 0-255 channels, linearized with 0.2126 0.7152 0.0722 weights"),
    ("color.rgb_to_cmyk", "convert RGB 0-255 to CMYK fractions 0-1 (naive formula with black key k = 1 minus max channel)"),
    ("color.rgb_to_hex", "format RGB 0-255 as uppercase hex color string like #FF8800 (channels rounded)"),
    ("color.rgb_to_hsl", "convert RGB 0-255 to HSL: hue in degrees 0-360, saturation and lightness 0-1"),
    ("color.rgb_to_hsv", "convert RGB 0-255 to HSV or HSB: hue in degrees 0-360, saturation and value 0-1"),
    ("color.rgb_to_ycbcr", "convert RGB 0-255 to full-range JPEG YCbCr (BT.601, 128 offset chroma)"),
    ("color.rgb_to_yiq", "convert RGB 0-255 to NTSC YIQ (luma Y, in-phase I, quadrature Q) using inputs scaled to 0-1"),
    ("color.saturate", "scale saturation of an RGB color (0-255) by a factor around its Rec. 709 luma, clamped to 0-255 (0 gives gray)"),
    ("color.sepia", "apply the classic sepia tone matrix to RGB 0-255, result clamped to 0-255"),
    ("color.srgb_to_linear", "convert gamma-encoded sRGB 0-255 to linear-light RGB 0-1 (sRGB EOTF, gamma decoding)"),
    ("color.unpremultiply", "convert premultiplied RGBA (rgb 0-255, alpha 0-1) back to straight alpha by dividing by alpha; alpha must be above 0"),
    ("color.ycbcr_to_rgb", "convert full-range JPEG YCbCr (BT.601) to RGB 0-255, clamped"),
    ("color.yiq_to_rgb", "convert NTSC YIQ to RGB 0-255, clamped"),
    ("info.binary_entropy", "binary entropy function H(p) in bits for a Bernoulli probability p (Shannon entropy of a coin flip)"),
    ("info.channel_capacity_bsc", "capacity of a binary symmetric channel in bits per second: raw rate times (1 - binary entropy of error probability)"),
    ("info.checksum8", "8-bit additive checksum of a byte array (sum of bytes modulo 256)"),
    ("info.code_rate", "error-correcting code rate, data symbols divided by code symbols (k/n)"),
    ("info.compression_ratio", "compression ratio, compressed size divided by original size (smaller is better)"),
    ("info.cross_entropy", "cross-entropy H(p,q) in bits (log2) between two probability distributions p and q"),
    ("info.dice_chars", "Dice coefficient similarity of two strings over their sets of distinct characters, 2|A and B|/(|A|+|B|)"),
    ("info.efficiency", "coding efficiency in percent, entropy divided by average code length (or max bits) times 100"),
    ("info.hamming_string", "Hamming distance between two equal-length strings, number of differing character positions"),
    ("info.hartley_information", "Hartley information (Hartley entropy) in bits for n equally likely outcomes, log2(n)"),
    ("info.jaccard_chars", "Jaccard similarity index of two strings over their sets of distinct characters, |A and B|/|A or B|"),
    ("info.js_divergence", "Jensen-Shannon divergence in bits (log2) between two probability distributions (symmetric, bounded)"),
    ("info.kl_divergence", "Kullback-Leibler divergence KL(p||q) in bits (log2) between two probability distributions (relative entropy)"),
    ("info.levenshtein", "Levenshtein edit distance between two strings (minimum insertions, deletions, substitutions)"),
    ("info.max_entropy", "maximum entropy in bits for n equally likely symbols, log2(n)"),
    ("info.nyquist_bitrate", "Nyquist maximum bit rate of a noiseless channel, 2 * bandwidth_hz * log2(signal levels)"),
    ("info.perplexity", "perplexity from entropy in bits, 2^entropy"),
    ("info.redundancy", "redundancy of a source, 1 - entropy / max entropy"),
    ("info.self_information", "self-information (information content) in bits of an event with probability p, -log2(p)"),
    ("info.shannon_capacity", "Shannon-Hartley channel capacity in bits per second, bandwidth_hz * log2(1 + linear SNR)"),
    ("info.shannon_entropy", "Shannon entropy in bits (log2) of a probability distribution; probabilities must sum to 1"),
    ("info.surprisal", "surprisal in bits of an event with probability p, -log2(p); error if p is 0"),
    ("info.symbols_for_bits", "number of symbols needed to carry a given number of bits with a given number of signal levels, ceil(bits/log2(levels))"),
    ("info.uniform_entropy", "entropy in bits of a uniform distribution over n outcomes, log2(n)"),
    ("info.xor_checksum", "XOR checksum of a byte array (bitwise exclusive-or of all bytes, longitudinal redundancy check)"),
    ("astro.angular_size", "Angular size (angular diameter) in radians of a sphere from radius and distance: 2 atan(radius/distance), same length units"),
    ("astro.distance_modulus", "Distance modulus m - M = 5 log10(d) - 5 from distance in parsecs (pc)"),
    ("astro.distance_pc_from_modulus", "Distance in parsecs from distance modulus (m - M): 10^((modulus + 5)/5)"),
    ("astro.equilibrium_temperature", "Planet equilibrium temperature in kelvin from star temperature (K), star radius (m), orbital distance (m) and Bond albedo 0-1"),
    ("astro.escape_velocity", "Escape velocity in m/s from central mass in kg and radius in meters: sqrt(2GM/r)"),
    ("astro.flux_magnitude_diff", "Magnitude difference m1 - m2 = -2.5 log10(flux1/flux2) from two positive fluxes (Pogson relation)"),
    ("astro.gravitational_force", "Newton's law of universal gravitation: force in newtons between two masses in kg at distance in meters, G m1 m2 / r^2"),
    ("astro.hohmann_delta_v1", "Hohmann transfer first burn delta-v in m/s from circular orbit r1 to transfer ellipse, gravitational parameter mu and radii r1, r2"),
    ("astro.hohmann_delta_v2", "Hohmann transfer second burn (circularization) delta-v in m/s at r2, from gravitational parameter mu and radii r1, r2"),
    ("astro.hohmann_transfer_time", "Hohmann transfer time of flight in seconds: half the period of the transfer ellipse, pi sqrt(a^3/mu), a = (r1+r2)/2"),
    ("astro.hubble_distance_mpc", "Hubble's law distance in megaparsecs (Mpc) from recession velocity in km/s and Hubble constant H0 in km/s/Mpc: v / H0"),
    ("astro.kepler_period", "Kepler's third law orbital period in seconds from semi-major axis in meters and central mass in kg: 2 pi sqrt(a^3/(GM))"),
    ("astro.light_travel_time", "Light travel time in seconds for a distance in meters: distance / speed of light"),
    ("astro.luminosity_flux", "Inverse-square law: flux in W/m^2 from luminosity in watts at distance in meters, L / (4 pi d^2)"),
    ("astro.luminosity_from_flux", "Luminosity in watts from observed flux in W/m^2 at distance in meters: flux times 4 pi d^2 (inverse of inverse-square law)"),
    ("astro.m_to_parsec", "Convert meters to parsecs (pc); 1 pc = 3.0857e16 m"),
    ("astro.magnitude_flux_ratio", "Flux ratio f1/f2 from apparent magnitudes (Pogson): 10^(0.4 (m2 - m1))"),
    ("astro.orbital_period", "Circular orbit period in seconds from central mass in kg and orbital radius in meters: 2 pi sqrt(r^3/(GM)), Kepler's third law"),
    ("astro.orbital_velocity", "Circular orbital velocity in m/s from central mass in kg and orbital radius in meters: sqrt(GM/r)"),
    ("astro.parallax_arcsec", "Stellar parallax angle in arcseconds from distance in parsecs: 1/d"),
    ("astro.parallax_distance_pc", "Distance in parsecs from stellar parallax angle in arcseconds: 1/p"),
    ("astro.parsec_to_m", "Convert parsecs (pc) to meters; 1 pc = 3.0857e16 m"),
    ("astro.photon_energy_wavelength", "Photon energy in joules from wavelength in meters: E = h c / lambda (Planck-Einstein relation)"),
    ("astro.redshift_velocity_approx", "Approximate recession velocity in m/s from redshift z (low-redshift non-relativistic): z times speed of light"),
    ("astro.rocket_delta_v", "Tsiolkovsky rocket equation: delta-v = exhaust velocity * ln(initial mass / final mass), requires final mass not above initial"),
    ("astro.schwarzschild_radius", "Schwarzschild radius (black hole event horizon) in meters from mass in kg: 2GM/c^2"),
    ("astro.small_angle_size", "Small-angle approximation: physical size = angle in radians times distance (same length unit as distance)"),
    ("astro.sphere_density", "Mean density in kg/m^3 of a sphere from mass in kg and radius in meters: M / (4/3 pi r^3)"),
    ("astro.stefan_boltzmann_luminosity", "Stefan-Boltzmann law: star luminosity in watts from radius in meters and temperature in kelvin, 4 pi R^2 sigma T^4"),
    ("astro.surface_gravity", "Surface gravity in m/s^2 from body mass in kg and radius in meters: GM/r^2"),
    ("astro.synodic_period", "Synodic period of two orbital periods (same time unit): 1 / |1/P1 - 1/P2|"),
    ("astro.wavelength_from_photon_energy", "Photon wavelength in meters from energy in joules: lambda = h c / E (inverse Planck-Einstein relation)"),
    ("time.rpm_to_hz", "convert revolutions per minute (rpm) to hertz (cycles per second) by dividing by 60"),
    ("time.hz_to_rpm", "convert hertz (cycles per second) to revolutions per minute (rpm) by multiplying by 60"),
    ("time.per_second_to_per_minute", "convert a rate per second to a rate per minute (multiply by 60)"),
    ("time.per_minute_to_per_second", "convert a rate per minute to a rate per second (divide by 60)"),
    ("time.per_hour_to_per_second", "convert a rate per hour to a rate per second (divide by 3600)"),
    ("time.per_second_to_per_hour", "convert a rate per second to a rate per hour (multiply by 3600)"),
    ("time.per_day_to_per_second", "convert a rate per day to a rate per second (divide by 86400)"),
    ("time.per_second_to_per_day", "convert a rate per second to a rate per day (multiply by 86400)"),
    ("time.elapsed", "elapsed time between two time values: end minus start"),
    ("time.midpoint", "midpoint (average) of two times: (start + end) / 2"),
    ("time.duration_percent", "progress percentage elapsed / total * 100; error if total is 0"),
    ("time.remaining", "remaining time: total minus elapsed"),
    ("time.pace", "pace as time per unit distance: seconds / distance (e.g. seconds per km); distance must be positive"),
    ("time.eta", "estimated time of arrival (ETA): remaining_distance / speed; speed must be positive"),
    ("time.cycles", "number of cycles completed = frequency in hertz * seconds"),
    ("time.duty_time", "on-time within a period from duty cycle: period * duty_percent / 100"),
    ("time.duty_percent", "duty cycle percentage = active time / period * 100; period must be positive"),
    ("time.is_leap_year", "check if a year is a leap year (Gregorian rule: divisible by 4, except centuries not divisible by 400)"),
    ("time.days_in_year", "number of days in a year: 366 for leap years, otherwise 365"),
    ("time.days_in_month", "number of days in a month (1-12) of a given year, February is 29 in leap years"),
    ("time.hours_in_year", "number of hours in a year: 8784 for leap years, otherwise 8760"),
    ("time.seconds_in_year", "number of seconds in a year: 31622400 for leap years, otherwise 31536000"),
    ("geod.great_circle_distance", "Great-circle distance in meters between two lat/lon points in degrees, haversine formula, mean Earth radius 6371008.8 m"),
    ("geod.central_angle", "Central angle in radians between two lat/lon points in degrees (haversine angular distance on a sphere)"),
    ("geod.initial_bearing", "Initial bearing (forward azimuth) in degrees 0-360 clockwise from north, from point 1 to point 2, lat/lon in degrees"),
    ("geod.equirect_distance", "Equirectangular approximation distance in meters between two lat/lon points in degrees (flat-earth, mean latitude), Earth radius 6371008.8"),
    ("geod.chord_distance", "Chord length (straight-line distance) for a central angle in radians on a sphere of given radius: 2 r sin(angle/2)"),
    ("geod.arc_length", "Arc length along a circle or sphere: radius times central angle in radians (s = r theta)"),
    ("geod.earth_arc_length", "Arc length on Earth surface in meters for a central angle in radians, mean radius 6371008.8 m"),
    ("geod.horizon_distance", "Distance to the horizon in meters for an observer height in meters above Earth: sqrt(2Rh + h^2), R 6371008.8 m, no refraction"),
    ("geod.horizon_distance_radius", "Distance to the horizon for observer height on a sphere of given radius: sqrt(2 r h + h^2), same units as inputs"),
    ("geod.sphere_circumference", "Great-circle circumference of a sphere from its radius: 2 pi r"),
    ("geod.sphere_area", "Surface area of a sphere from its radius: 4 pi r^2"),
    ("geod.sphere_volume", "Volume of a sphere from its radius: 4/3 pi r^3"),
    ("geod.radius_from_circumference", "Sphere or circle radius from circumference: C / (2 pi)"),
    ("geod.radius_from_area", "Sphere radius from its surface area: sqrt(A / (4 pi))"),
    ("geod.radius_from_volume", "Sphere radius from its volume: cube root of (3V / (4 pi))"),
    ("geod.deg_lat_to_m", "Convert degrees of latitude to meters along a meridian using mean Earth radius 6371008.8 m (about 111.19 km per degree)"),
    ("geod.m_to_deg_lat", "Convert meters to degrees of latitude along a meridian using mean Earth radius 6371008.8 m"),
    ("geod.deg_lon_to_m", "Convert degrees of longitude to meters at a given latitude in degrees: scaled by cos(latitude), mean Earth radius 6371008.8 m"),
    ("geod.m_to_deg_lon", "Convert meters to degrees of longitude at a given latitude in degrees (divides by cos latitude), mean Earth radius 6371008.8 m"),
    ("geod.mercator_x", "Mercator projection: x coordinate (easting) in meters from longitude in degrees, spherical Earth radius 6371008.8 m"),
    ("geod.mercator_y", "Mercator projection: y coordinate (northing) in meters from latitude in degrees, clamped to +/-85.05112878 degrees, radius 6371008.8 m"),
    ("geod.mercator_lon", "Mercator projection: longitude in degrees from the x coordinate in meters (inverse of the easting formula), radius 6371008.8 m"),
    ("geod.mercator_lat", "Mercator projection: latitude in degrees from the y coordinate in meters (inverse Mercator, 2 atan(exp(y/R)) - 90), radius 6371008.8 m"),
    ("geod.normalize_lon", "Normalize (wrap) a longitude in degrees into the range -180 to 180"),
    ("geod.clamp_lat", "Clamp a latitude in degrees into the valid range -90 to 90"),
    ("geod.dms_to_deg", "Convert degrees, minutes, seconds (DMS) to decimal degrees; sign taken from the degrees argument"),
    ("geod.deg_to_dms", "Convert decimal degrees to an array [degrees, minutes, seconds] (DMS); sign carried on the degrees element"),
    ("geod.geocentric_radius", "Earth geocentric radius in meters at a latitude in degrees on the WGS84 ellipsoid (a 6378137 m, b 6356752.314245 m)"),
    ("geod.gravity_latitude", "Normal gravity in m/s^2 at sea level versus latitude in degrees, International Gravity Formula (1980 / WGS84 series, 9.780327 equator)"),
    ("geod.gravity_altitude", "Gravity in m/s^2 at latitude (degrees) and altitude (meters): latitude formula minus free-air correction 3.086e-6 per meter"),
    ("geod.destination_lat", "Destination point latitude in degrees from start lat/lon, bearing in degrees and distance in meters along a great circle (direct problem)"),
    ("geod.destination_lon", "Destination point longitude in degrees (normalized to -180..180) from start lat/lon, bearing in degrees and distance in meters on a sphere"),
    ("geod.antipode_lat", "Antipode (antipodal point) latitude in degrees: negated latitude"),
    ("geod.antipode_lon", "Antipode (antipodal point) longitude in degrees: longitude plus 180, normalized to -180..180"),
    ("geod.nautical_miles_to_m", "Convert nautical miles to meters (1 nautical mile = 1852 m)"),
    ("geod.m_to_nautical_miles", "Convert meters to nautical miles (1 nautical mile = 1852 m)"),
    ("geod.km_to_miles", "Convert kilometers to statute miles (1 mile = 1.609344 km)"),
    ("geod.miles_to_km", "Convert statute miles to kilometers (1 mile = 1.609344 km)"),
    ("geod.feet_to_m", "Convert feet to meters (1 foot = 0.3048 m)"),
    ("geod.m_to_feet", "Convert meters to feet (1 foot = 0.3048 m)"),
    ("thermo.heat", "heat energy Q = m c dT in joules from mass, specific heat capacity and temperature change (calorimetry)"),
    ("thermo.specific_heat", "specific heat capacity c = Q / (m dT) from heat in joules, mass in kg and temperature change"),
    ("thermo.heat_capacity", "heat capacity C = m c in J/K from mass and specific heat capacity (thermal capacity of an object)"),
    ("thermo.delta_t", "temperature change dT = Q / (m c) from heat energy in joules, mass and specific heat capacity"),
    ("thermo.latent_heat", "latent heat energy Q = m L for phase change (melting, fusion, vaporization) from mass and latent heat"),
    ("thermo.mass_from_latent", "mass melted or vaporized m = Q / L from heat energy in joules and latent heat of fusion or vaporization"),
    ("thermo.conduction", "heat conduction rate in watts, Fourier's law Q/t = k A dT / d from conductivity, area, temperature difference, thickness"),
    ("thermo.thermal_resistance", "thermal resistance R = d / (k A) in K/W of a slab from thickness, thermal conductivity and area"),
    ("thermo.convection", "convective heat transfer rate q = h A dT in watts, Newton's law of cooling, from coefficient, area, temperature difference"),
    ("thermo.radiation", "net radiative heat transfer P = e sigma A (T^4 - Ts^4) in watts, Stefan-Boltzmann, temperatures in kelvin, emissivity 0 to 1"),
    ("thermo.stefan_flux", "radiated flux e sigma T^4 in W/m^2, Stefan-Boltzmann law, from emissivity (0 to 1) and temperature in kelvin"),
    ("thermo.wien_peak", "peak wavelength in meters of blackbody radiation, Wien's displacement law b / T, temperature in kelvin"),
    ("thermo.carnot_efficiency", "Carnot heat engine maximum efficiency 1 - Tc/Th from hot and cold reservoir temperatures in kelvin"),
    ("thermo.carnot_cop_refrigerator", "Carnot refrigerator coefficient of performance COP = Tc / (Th - Tc), reservoir temperatures in kelvin"),
    ("thermo.carnot_cop_heatpump", "Carnot heat pump coefficient of performance COP = Th / (Th - Tc), reservoir temperatures in kelvin"),
    ("thermo.ideal_gas_pressure", "ideal gas law pressure P = n R T / V in pascals from moles, temperature in kelvin and volume in m3"),
    ("thermo.ideal_gas_volume", "ideal gas law volume V = n R T / P in m3 from moles, temperature in kelvin and pressure in pascals"),
    ("thermo.ideal_gas_moles", "ideal gas law amount of gas n = P V / (R T) in moles from pressure in pascals, volume in m3, temperature in kelvin"),
    ("thermo.ideal_gas_temp", "ideal gas law temperature T = P V / (n R) in kelvin from pressure in pascals, volume in m3 and moles"),
    ("thermo.isothermal_work", "work done by ideal gas in isothermal expansion W = n R T ln(V2/V1) in joules, moles, kelvin, initial and final volume"),
    ("thermo.entropy_isothermal", "entropy change dS = Q / T in J/K for heat transfer at constant temperature in kelvin"),
    ("thermo.entropy_ideal_gas_volume", "ideal gas entropy change dS = n R ln(V2/V1) in J/K for isothermal volume change from moles and two volumes"),
    ("thermo.linear_expansion", "thermal linear expansion change in length dL = alpha L dT from expansion coefficient, length and temperature change"),
    ("thermo.area_expansion", "thermal area expansion change in area dA = 2 alpha A dT from linear expansion coefficient, area, temperature change"),
    ("thermo.volume_expansion", "thermal volume expansion change in volume dV = beta V dT from volumetric coefficient, volume and temperature change"),
    ("thermo.final_length", "length after thermal expansion L = L0 (1 + alpha dT) from original length, expansion coefficient, temperature change"),
    ("thermo.final_volume", "volume after thermal expansion V = V0 (1 + beta dT) from original volume, volumetric coefficient, temperature change"),
    ("thermo.thermal_stress", "thermal stress sigma = E alpha dT from Young's modulus, linear expansion coefficient and temperature change (constrained rod)"),
    ("thermo.mix_temperature", "final equilibrium temperature of mixing two bodies (calorimetry) = (m1 c1 T1 + m2 c2 T2) / (m1 c1 + m2 c2)"),
    ("thermo.blackbody_power", "blackbody radiated power P = sigma A T^4 in watts, Stefan-Boltzmann law, from area and temperature in kelvin"),
    ("thermo.heat_flux", "heat flux q = heat rate / area in W/m^2 from heat transfer rate in watts and area"),
    ("thermo.u_value", "overall heat transfer coefficient U = 1 / R, U-value of a wall, as reciprocal of thermal resistance (R-value)"),
    ("thermo.fahrenheit_to_rankine", "convert temperature from degrees Fahrenheit to Rankine (F + 459.67)"),
    ("thermo.rankine_to_fahrenheit", "convert temperature from Rankine to degrees Fahrenheit (R - 459.67)"),
    ("thermo.celsius_to_rankine", "convert temperature from degrees Celsius to Rankine ((C + 273.15) * 9/5)"),
    ("thermo.rankine_to_celsius", "convert temperature from Rankine to degrees Celsius (R * 5/9 - 273.15)"),
    ("thermo.kelvin_to_celsius", "convert temperature from kelvin to degrees Celsius (K - 273.15)"),
    ("thermo.celsius_to_kelvin", "convert temperature from degrees Celsius to kelvin (C + 273.15)"),
    ("thermo.thermal_diffusivity", "thermal diffusivity alpha = k / (rho c) in m2/s from conductivity, density and specific heat capacity"),
    ("thermo.fourier_number", "Fourier number Fo = alpha t / L^2, dimensionless transient heat conduction time, from diffusivity, time, length"),
    ("mech.velocity", "average speed or velocity = distance / time in m/s; errors if time is zero"),
    ("mech.distance", "distance traveled = velocity x time in meters at constant speed (kinematics)"),
    ("mech.time", "time taken = distance / velocity in seconds at constant speed; errors if velocity is zero"),
    ("mech.acceleration", "acceleration = change in velocity / time in m/s^2 (average acceleration, delta v over delta t)"),
    ("mech.force", "Newton's second law force F = m a in newtons from mass in kg and acceleration; mass must be nonnegative"),
    ("mech.mass_from_force", "mass from Newton's second law m = F / a in kg from force in newtons and acceleration"),
    ("mech.work", "mechanical work W = force x distance in joules (force along the displacement)"),
    ("mech.power", "mechanical power = work / time in watts (rate of doing work, joules per second)"),
    ("mech.kinetic_energy", "kinetic energy KE = 1/2 m v^2 in joules from mass in kg and velocity in m/s"),
    ("mech.momentum", "linear momentum p = m v in kg m/s from mass and velocity; mass must be nonnegative"),
    ("mech.impulse", "impulse J = force x time in newton-seconds (change in momentum)"),
    ("mech.torque", "torque = force x lever arm in newton-meters (moment of force)"),
    ("mech.angular_speed", "angular speed (angular velocity) omega = angle in radians / time in rad/s"),
    ("mech.rpm_to_rad_s", "convert rotational speed from revolutions per minute (rpm) to radians per second"),
    ("mech.rad_s_to_rpm", "convert angular velocity from radians per second to revolutions per minute (rpm)"),
    ("mech.rotational_energy", "rotational kinetic energy = 1/2 I omega^2 in joules from moment of inertia and angular velocity"),
    ("mech.angular_momentum", "angular momentum L = I omega from moment of inertia and angular velocity in rad/s"),
    ("mech.centripetal_accel", "centripetal acceleration a = v^2 / r in m/s^2 for circular motion; radius must be positive"),
    ("mech.centripetal_force", "centripetal force F = m v^2 / r in newtons for circular motion; radius positive, mass nonnegative"),
    ("mech.spring_force", "Hooke's law spring restoring force F = -k x in newtons from spring constant and displacement (negative sign)"),
    ("mech.spring_energy", "spring elastic potential energy = 1/2 k x^2 in joules from spring constant and displacement"),
    ("mech.spring_period", "mass-spring oscillator period T = 2 pi sqrt(m / k) in seconds (simple harmonic motion)"),
    ("mech.pendulum_period", "simple pendulum period T = 2 pi sqrt(L / g) in seconds (small-angle approximation) from length and gravity"),
    ("mech.pressure", "pressure = force / area in pascals; area must be positive"),
    ("mech.stress", "normal stress sigma = force / area in pascals (N/m^2); area must be positive"),
    ("mech.strain", "engineering strain = change in length / original length (dimensionless deformation ratio)"),
    ("mech.young_modulus", "Young's modulus (elastic modulus) E = stress / strain in pascals; errors if strain is zero"),
    ("mech.shear_modulus", "shear modulus (modulus of rigidity) G = shear stress / shear strain in pascals"),
    ("mech.bulk_modulus", "bulk modulus K = -pressure change / volume strain in pascals (negative sign, incompressibility)"),
    ("mech.poisson_ratio", "Poisson's ratio nu = -lateral strain / axial strain (dimensionless, minus sign included)"),
    ("mech.mechanical_advantage", "mechanical advantage = output force / input force (lever, pulley, machine force multiplication)"),
    ("mech.efficiency", "mechanical efficiency in percent = output / input x 100 (e.g. work or power out over in)"),
    ("mech.gear_ratio", "gear ratio = driven teeth / driver teeth (number of teeth on each gear)"),
    ("mech.output_rpm", "gear output speed in rpm = input rpm / gear ratio (speed reduction through gears)"),
    ("mech.output_torque", "gear output torque = input torque x gear ratio x efficiency (efficiency as a fraction)"),
    ("mech.wheel_linear_speed", "wheel rim linear speed v = omega x radius in m/s from angular velocity in rad/s"),
    ("mech.rolling_rpm", "wheel rotational speed in rpm = linear speed / (2 pi radius) x 60 for a rolling wheel"),
    ("mech.friction_force", "Coulomb friction force F = mu x normal force in newtons from friction coefficient"),
    ("mech.incline_force", "force along an inclined plane = m g sin(angle) in newtons; angle in radians (gravity component down slope)"),
    ("mech.projectile_range", "projectile range R = v^2 sin(2 theta) / g in meters from launch speed, angle in radians and gravity"),
    ("fluid.density", "fluid density rho = m / V in kg/m3 from mass and volume"),
    ("fluid.specific_weight", "specific weight gamma = rho g in N/m3 from fluid density and gravitational acceleration"),
    ("fluid.pressure_head", "pressure head h = P / (rho g) in meters of fluid from pressure in pascals, density and gravity"),
    ("fluid.hydrostatic_pressure", "hydrostatic pressure P = rho g h in pascals from fluid density, gravity and depth"),
    ("fluid.buoyant_force", "buoyant force F = rho g V in newtons, Archimedes' principle, from fluid density, gravity and displaced volume"),
    ("fluid.flow_rate", "volumetric flow rate Q = A v in m3/s from cross-sectional area and flow velocity"),
    ("fluid.velocity", "flow velocity v = Q / A in m/s from volumetric flow rate and cross-sectional area"),
    ("fluid.area", "cross-sectional area A = Q / v in m2 from volumetric flow rate and flow velocity"),
    ("fluid.mass_flow", "mass flow rate = rho Q in kg/s from fluid density and volumetric flow rate"),
    ("fluid.reynolds", "Reynolds number Re = rho v L / mu, dimensionless, from density, velocity, characteristic length and dynamic viscosity"),
    ("fluid.kinematic_viscosity", "kinematic viscosity nu = mu / rho in m2/s from dynamic viscosity and density"),
    ("fluid.dynamic_viscosity", "dynamic (absolute) viscosity mu = nu rho in Pa s from kinematic viscosity and density"),
    ("fluid.dynamic_pressure", "dynamic pressure q = 1/2 rho v^2 in pascals from fluid density and velocity (velocity pressure)"),
    ("fluid.bernoulli_pressure2", "Bernoulli's equation pressure at point 2: P1 + 1/2 rho (v1^2 - v2^2) + rho g (z1 - z2), from p1, density, speeds, heights"),
    ("fluid.torricelli_velocity", "Torricelli's law efflux velocity v = sqrt(2 g h) in m/s from gravity and fluid head height above the outlet"),
    ("fluid.continuity_velocity2", "continuity equation exit velocity v2 = A1 v1 / A2 from two cross-sectional areas and inlet velocity (incompressible flow)"),
    ("fluid.pipe_area", "circular pipe cross-sectional area A = pi d^2 / 4 from inner diameter"),
    ("fluid.hydraulic_diameter_rect", "hydraulic diameter Dh = 2 w h / (w + h) of a rectangular duct from width and height"),
    ("fluid.darcy_loss", "Darcy-Weisbach head loss hf = f (L/D) v^2 / (2g) in meters from friction factor, pipe length, diameter, velocity, gravity"),
    ("fluid.darcy_pressure_drop", "Darcy-Weisbach pressure drop dP = f (L/D) rho v^2 / 2 in pascals from friction factor, length, diameter, density, velocity"),
    ("fluid.power_hydraulic", "hydraulic power P = pressure * volumetric flow rate in watts from pressure drop in pascals and flow rate in m3/s"),
    ("fluid.pump_power", "pump shaft power P = rho g Q H / efficiency in watts from density, gravity, flow rate, head and pump efficiency"),
    ("fluid.weber", "Weber number We = rho v^2 L / sigma, dimensionless, from density, velocity, length and surface tension"),
    ("fluid.froude", "Froude number Fr = v / sqrt(g L), dimensionless, from velocity, gravity and characteristic length (open channel flow)"),
    ("fluid.mach", "Mach number Ma = v / c, dimensionless, from flow velocity and speed of sound"),
    ("fluid.capillary_rise", "capillary rise height h = 2 sigma cos(theta) / (rho g r), Jurin law, from surface tension, contact angle in rad, density, gravity, radius"),
    ("fluid.stokes_drag", "Stokes drag force F = 6 pi mu r v in newtons on a sphere from viscosity, radius and velocity (low Reynolds number)"),
    ("fluid.terminal_velocity_stokes", "Stokes terminal settling velocity v = 2 r^2 (rho_p - rho_f) g / (9 mu) of a sphere from radius, densities, gravity, viscosity"),
    ("fluid.poiseuille_flow", "Hagen-Poiseuille laminar flow rate Q = pi r^4 dP / (8 mu L) in m3/s from pressure drop, radius, viscosity, pipe length"),
    ("fluid.poiseuille_resistance", "Hagen-Poiseuille hydraulic resistance R = 8 mu L / (pi r^4) of a circular pipe from viscosity, length and radius"),
    ("fluid.ideal_gas_density", "ideal gas density rho = P M / (R T) in kg/m3 from pressure in pascals, molar mass in kg/mol and temperature in kelvin"),
    ("fluid.bulk_velocity", "mean (bulk) flow velocity v = mass flow / (rho A) in m/s from mass flow rate, density and cross-sectional area"),
    ("fluid.orifice_flow", "orifice flow rate Q = Cd A sqrt(2 g h) in m3/s from discharge coefficient, orifice area, gravity and head"),
    ("fluid.specific_gravity", "specific gravity (relative density) = fluid density / reference density, dimensionless"),
    ("fluid.compressibility", "fluid compressibility beta = 1 / K in 1/Pa as reciprocal of the bulk modulus"),
    ("elec.voltage", "Ohm's law voltage V = I R in volts from current in amps and resistance in ohms"),
    ("elec.current", "Ohm's law current I = V / R in amps from voltage and resistance in ohms; errors if resistance is zero"),
    ("elec.resistance", "Ohm's law resistance R = V / I in ohms from voltage in volts and current in amps"),
    ("elec.power_vi", "electrical power P = V I in watts from voltage and current"),
    ("elec.power_i2r", "electrical power P = I^2 R in watts (Joule heating) from current in amps and resistance in ohms"),
    ("elec.power_v2r", "electrical power P = V^2 / R in watts from voltage and resistance in ohms; resistance must be positive"),
    ("elec.energy", "electrical energy = power x time in joules from power in watts and seconds"),
    ("elec.charge", "electric charge Q = I t in coulombs from current in amps and time in seconds"),
    ("elec.current_from_charge", "electric current I = Q / t in amps from charge in coulombs and time in seconds"),
    ("elec.capacitance", "capacitance C = Q / V in farads from charge in coulombs and voltage in volts"),
    ("elec.charge_capacitor", "charge stored on a capacitor Q = C V in coulombs from capacitance in farads and voltage"),
    ("elec.capacitor_energy", "energy stored in a capacitor E = 1/2 C V^2 in joules from capacitance in farads and voltage"),
    ("elec.inductor_energy", "energy stored in an inductor E = 1/2 L I^2 in joules from inductance in henries and current in amps"),
    ("elec.rc_tau", "RC circuit time constant tau = R C in seconds from resistance in ohms and capacitance in farads"),
    ("elec.rl_tau", "RL circuit time constant tau = L / R in seconds from inductance in henries and resistance in ohms"),
    ("elec.xc", "capacitive reactance Xc = 1 / (2 pi f C) in ohms from frequency in hertz and capacitance in farads"),
    ("elec.xl", "inductive reactance XL = 2 pi f L in ohms from frequency in hertz and inductance in henries"),
    ("elec.impedance_rl", "series RL impedance magnitude |Z| = sqrt(R^2 + XL^2) in ohms from resistance and inductive reactance"),
    ("elec.impedance_rc", "series RC impedance magnitude |Z| = sqrt(R^2 + Xc^2) in ohms from resistance and capacitive reactance"),
    ("elec.resonant_frequency", "LC circuit resonant frequency f = 1 / (2 pi sqrt(L C)) in hertz from inductance and capacitance"),
    ("elec.conductance", "electrical conductance G = 1 / R in siemens from resistance in ohms (reciprocal of resistance)"),
    ("elec.resistivity", "material resistivity rho = R A / L in ohm-meters from resistance, cross-section area and length"),
    ("elec.resistance_from_resistivity", "wire resistance R = rho L / A in ohms from resistivity, length and cross-section area"),
    ("elec.wire_area", "wire cross-sectional area = pi d^2 / 4 from diameter (circular conductor)"),
    ("elec.current_density", "current density J = I / A in amps per square meter from current and cross-section area"),
    ("elec.electric_field", "uniform electric field E = V / d in volts per meter from voltage and distance"),
    ("elec.coulomb_force", "Coulomb's law electrostatic force F = k q1 q2 / r^2 in newtons between two point charges (k=8.99e9)"),
    ("elec.electric_potential_point", "electric potential of a point charge V = k q / r in volts (Coulomb potential, k=8.99e9)"),
    ("elec.electric_field_point", "electric field of a point charge E = k q / r^2 in V/m (Coulomb field, k=8.99e9)"),
    ("elec.parallel_two", "two resistors in parallel equivalent resistance = R1 R2 / (R1 + R2) in ohms"),
    ("elec.series_two", "two resistors in series equivalent resistance = R1 + R2 in ohms"),
    ("elec.voltage_divider", "voltage divider output Vout = Vin R2 / (R1 + R2) in volts across the second resistor"),
    ("elec.current_divider_r1", "current divider current through R1 = Itotal R2 / (R1 + R2) in amps for two parallel resistors"),
    ("elec.transformer_voltage", "ideal transformer secondary voltage Vs = Vp Ns / Np from primary voltage and turns ratio"),
    ("elec.transformer_current", "ideal transformer secondary current Is = Ip Np / Ns from primary current and turns ratio"),
    ("elec.transformer_impedance", "transformer impedance reflected to secondary Zs = Zp (Ns / Np)^2 from primary impedance and turns"),
    ("elec.battery_runtime_hours", "battery runtime in hours = capacity in amp-hours / load current in amps"),
    ("elec.battery_energy_wh", "battery energy in watt-hours = voltage x capacity in amp-hours"),
    ("optics.frequency", "Light frequency in hertz from wavelength in meters in vacuum: c / wavelength"),
    ("optics.wavelength", "Light wavelength in meters in vacuum from frequency in hertz: c / frequency"),
    ("optics.photon_energy_frequency", "Photon energy in joules from frequency in hertz: E = h f (Planck relation)"),
    ("optics.photon_energy_wavelength", "Photon energy in joules from wavelength in meters: E = h c / lambda"),
    ("optics.snell_sin2", "Snell's law: sin of refraction angle = n1 sin(angle1) / n2, angle1 in radians (returns the sine, not the angle)"),
    ("optics.critical_angle", "Critical angle for total internal reflection in radians: asin(n2/n1), requires n1 > n2 > 0"),
    ("optics.brewster_angle", "Brewster's angle (polarizing angle) in radians: atan(n2/n1)"),
    ("optics.thin_lens_f", "Thin lens equation: focal length from object distance and image distance, 1/f = 1/do + 1/di"),
    ("optics.thin_lens_image", "Thin lens equation: image distance from focal length and object distance, 1/di = 1/f - 1/do"),
    ("optics.thin_lens_object", "Thin lens equation: object distance from focal length and image distance, 1/do = 1/f - 1/di"),
    ("optics.magnification", "Lens or mirror magnification m = -image distance / object distance (negative means inverted real image)"),
    ("optics.lens_power_diopter", "Optical power in diopters from focal length in meters: 1/f"),
    ("optics.focal_length_from_power", "Focal length in meters from optical power in diopters: 1/P"),
    ("optics.mirror_f", "Spherical mirror equation: focal length from object distance and image distance, 1/f = 1/do + 1/di"),
    ("optics.f_number", "f-number (focal ratio, f-stop) = focal length / aperture diameter"),
    ("optics.aperture_diameter", "Aperture diameter from focal length and f-number: focal length / N"),
    ("optics.airy_angle", "Airy disk angular radius in radians (diffraction limit): 1.22 wavelength / aperture diameter"),
    ("optics.airy_radius", "Airy disk radius on the image plane: 1.22 * wavelength * f-number (same length unit as wavelength)"),
    ("optics.diffraction_grating_angle", "Diffraction grating angle in radians: asin(order * wavelength / slit spacing), grating equation d sin(theta) = m lambda"),
    ("optics.grating_spacing", "Diffraction grating line spacing in meters from lines per meter: 1 / lines_per_m"),
    ("optics.malus_intensity", "Malus's law: transmitted intensity through a polarizer, I0 cos^2(angle), angle in radians"),
    ("optics.inverse_square_intensity", "Inverse-square law: intensity in W/m^2 of an isotropic point source from power in watts at distance, P / (4 pi d^2)"),
    ("optics.illuminance", "Illuminance in lux from luminous flux in lumens over area in m^2: lumens / area"),
    ("optics.luminous_intensity", "Luminous intensity in candela from luminous flux in lumens and solid angle in steradians: lumens / solid angle"),
    ("optics.solid_angle_cone", "Solid angle in steradians of a cone from half-angle in radians: 2 pi (1 - cos(half angle))"),
    ("optics.refractive_speed", "Speed of light in a medium in m/s from refractive index: c / n"),
    ("optics.refractive_index", "Refractive index from speed of light in the medium in m/s: n = c / v"),
    ("optics.optical_path", "Optical path length (optical path difference) = refractive index times geometric distance"),
    ("optics.absorbance", "Absorbance (optical density) = -log10(transmitted / incident) from incident and transmitted intensities"),
    ("optics.transmittance", "Transmittance = transmitted intensity / incident intensity (fraction, 0 to 1 typical)"),
    ("optics.beer_lambert", "Beer-Lambert law absorbance A = molar absorptivity epsilon * concentration * path length"),
    ("optics.reflection_normal", "Fresnel reflectance at normal incidence (reflection coefficient R): ((n1 - n2)/(n1 + n2))^2"),
    ("optics.doppler_light_approx", "Doppler shift of light, non-relativistic approx: observed frequency = f (1 - radial velocity / c), velocity in m/s positive receding"),
    ("optics.resolution_rayleigh", "Rayleigh criterion angular resolution in radians: 1.22 wavelength / aperture diameter"),
    ("optics.depth_of_field_hyperfocal", "Hyperfocal distance (depth of field): f^2 / (N c) + f from focal length, f-number and circle of confusion, same length unit"),
    ("wave.speed", "wave speed v = f x wavelength in m/s from frequency in hertz and wavelength in meters"),
    ("wave.frequency", "wave frequency f = speed / wavelength in hertz; wavelength must be positive"),
    ("wave.wavelength", "wavelength = wave speed / frequency in meters; frequency must be positive"),
    ("wave.period", "wave period T = 1 / f in seconds from frequency in hertz"),
    ("wave.frequency_from_period", "frequency f = 1 / T in hertz from period in seconds"),
    ("wave.angular_frequency", "angular frequency omega = 2 pi f in rad/s from frequency in hertz"),
    ("wave.wave_number", "wave number k = 2 pi / wavelength in rad/m (angular wavenumber)"),
    ("wave.phase_velocity", "phase velocity v = omega / k in m/s from angular frequency and wave number"),
    ("wave.intensity", "wave or sound intensity I = power / area in watts per square meter"),
    ("wave.db_intensity", "sound intensity level in decibels = 10 log10(I / I_ref) from intensity and reference intensity"),
    ("wave.db_amplitude", "amplitude level in decibels = 20 log10(A / A_ref) from amplitude and reference"),
    ("wave.intensity_ratio_db", "convert decibels to intensity (power) ratio = 10^(dB/10)"),
    ("wave.amplitude_ratio_db", "convert decibels to amplitude (voltage, pressure) ratio = 10^(dB/20)"),
    ("wave.sound_intensity_sphere", "sound intensity from a point source I = P / (4 pi r^2) in W/m^2 (inverse square law, spherical spreading)"),
    ("wave.sound_pressure_level", "sound pressure level SPL = 20 log10(p / p_ref) in decibels from pressure and reference pressure"),
    ("wave.pressure_from_spl", "sound pressure in pascals = p_ref x 10^(SPL/20) from SPL in decibels and reference pressure"),
    ("wave.doppler_observer", "Doppler effect moving observer, stationary source: f' = f (c + vo) / c, observed frequency in hertz"),
    ("wave.doppler_source", "Doppler effect moving source, stationary observer: f' = f c / (c - vs), observed frequency in hertz"),
    ("wave.doppler_full", "Doppler effect observed frequency f' = f (c + vo) / (c - vs) for moving observer and source, in hertz"),
    ("wave.string_speed", "transverse wave speed on a string v = sqrt(T / mu) in m/s from tension in newtons and linear density"),
    ("wave.string_fundamental", "vibrating string fundamental frequency f1 = (1 / 2L) sqrt(T / mu) in hertz from length, tension, linear density"),
    ("wave.open_pipe_fundamental", "open pipe (open both ends) fundamental frequency f1 = v / (2 L) in hertz from length and sound speed"),
    ("wave.closed_pipe_fundamental", "closed pipe (one end closed) fundamental frequency f1 = v / (4 L) in hertz from length and sound speed"),
    ("wave.beat_frequency", "beat frequency = absolute difference |f1 - f2| in hertz of two tones"),
    ("wave.standing_nodes", "number of nodes in a standing wave on a string for harmonic n = n + 1 (integer count)"),
    ("wave.standing_antinodes", "number of antinodes in a standing wave for harmonic n = n (integer count, loops)"),
    ("wave.rms_sine", "root mean square (RMS) of a sine wave = peak / sqrt(2) from peak amplitude"),
    ("wave.peak_sine", "peak amplitude of a sine wave = RMS x sqrt(2) from root mean square value"),
    ("wave.mean_power_resistive", "mean AC power in a resistive load P = Vrms x Irms in watts (unity power factor)"),
    ("wave.acoustic_impedance", "specific acoustic impedance Z = rho c in rayl (Pa s/m) from density and sound speed"),
    ("wave.reflection_pressure", "pressure reflection coefficient R = (Z2 - Z1) / (Z2 + Z1) at an interface between two acoustic impedances"),
    ("wave.transmission_intensity", "intensity transmission coefficient T = 4 Z1 Z2 / (Z1 + Z2)^2 at an acoustic impedance boundary"),
    ("wave.wavelength_temperature_air", "sound wavelength in air = (331.3 + 0.606 T_c) / f in meters from frequency and temperature in celsius"),
    ("wave.sound_speed_air", "speed of sound in air = 331.3 + 0.606 T in m/s from temperature in celsius"),
    ("data.transfer_seconds", "transfer time in seconds for a size in bytes at a rate in bits per second (bytes x 8 / bits per second)"),
    ("data.throughput_bps", "throughput in bits per second from bytes transferred and elapsed seconds (bytes x 8 / seconds)"),
    ("data.throughput_Bps", "data throughput Bps: bytes divided by seconds, transfer rate in bytes per second (not bits)"),
    ("data.compression_ratio", "compression ratio: original size divided by compressed size"),
    ("data.compression_savings", "space savings percent from compression: (original minus compressed) / original x 100"),
    ("data.overhead_percent", "overhead percent of a total: (total minus payload) / total x 100"),
    ("data.payload_efficiency", "payload efficiency percent: payload divided by total x 100"),
    ("data.packets_needed", "number of packets needed for bytes at a given payload per packet (ceiling division)"),
    ("data.blocks_needed", "number of fixed-size blocks (sectors, pages) needed to store bytes (ceiling division)"),
    ("data.ceil_div", "integer ceiling division: smallest whole number of chunks covering value"),
    ("data.xor_checksum", "XOR checksum (longitudinal redundancy, LRC style) of a byte array, 8-bit result"),
    ("data.sum8_checksum", "8-bit additive checksum of a byte array (sum modulo 256)"),
    ("data.sum16_checksum", "16-bit additive checksum of a byte array (sum modulo 65536)"),
    ("data.fletcher16", "Fletcher-16 checksum of a byte array (two sums modulo 255), returned as 16-bit integer"),
    ("data.adler32", "Adler-32 checksum of a byte array (zlib, modulo 65521), returned as 32-bit integer"),
    ("data.parity_even", "even parity test: true if an unsigned integer has an even number of one bits"),
    ("data.parity_odd", "odd parity test: true if an unsigned integer has an odd number of one bits"),
    ("data.hamming_distance", "Hamming distance between two unsigned integers: number of differing bits (popcount of XOR)"),
    ("data.bit_length", "number of bits needed to represent an unsigned integer (0 gives 0), position of highest set bit"),
    ("data.address_space", "size of an address space of N bits as an exact decimal string (2 to the power N, big integer, up to 4096 bits)"),
    ("data.entropy_uniform", "Shannon entropy in bits of a uniform distribution over N equally likely symbols (log base 2 of N)"),
    ("verify.finite", "check scalar finiteness: true if a number is neither NaN nor infinity (is finite sanity check)"),
    ("verify.finite_all", "check sequence finiteness: true if every element of a number array is finite, no NaN or infinity"),
    ("verify.rel_change", "symmetric relative change: |b-a| divided by max(|a|,|b|), 0 when both zero; relative difference of two numbers"),
    ("verify.monotonic_inc", "nondecreasing sequence check: true if each element is >= the previous one (monotonic increasing, sorted ascending)"),
    ("verify.monotonic_dec", "nonincreasing sequence check: true if each element is <= the previous one (monotonic decreasing, sorted descending)"),
    ("verify.bounded", "sequence range assertion: true if every element of an array lies within [min, max] inclusive (bounded check)"),
    ("verify.residual_l2", "L2 residual norm: square root of the sum of squares of a residual vector (error size, least squares)"),
    ("verify.residual_rms", "RMS residual: root mean square of a residual vector, sqrt(sum of squares / n); empty is an error"),
    ("verify.residual_max", "maximum absolute residual: largest |r| of a residual vector, L-infinity or worst-case error; empty is an error"),
    ("verify.in_range", "scalar range assertion: true if value lies within [min, max] inclusive (between check)"),
    ("verify.positive", "strict positivity assertion: true if value > 0 (greater than zero check)"),
    ("verify.nonnegative", "nonnegative assertion: true if value >= 0 (zero or greater check)"),
    ("verify.percent_error", "absolute percent error: |value-reference|/|reference|*100; zero reference is a divide-by-zero error"),
    ("verify.sign_consistent", "nonzero sign consistency: true if all nonzero elements share one sign, zeros ignored (all positive or all negative)"),
    ("verify.convergence", "successive-value convergence diagnostics: last step abs/rel change vs abs_tol and rel_tol, ok flag, order estimate p"),
    ("verify.condition_ok", "condition-number threshold check: true if condition number <= threshold (default 1e8), ill-conditioned guard"),
    ("frame.identity", "identity frame transform: no-op rigid transform from a named coordinate frame to itself (rotation I, zero translation)"),
    ("frame.transform_vec", "transform tagged vector: rotate a frame-tagged 3D vector by a rigid transform (no translation), frame must match from"),
    ("frame.transform_point", "transform tagged point: rotate then translate a frame-tagged 3D point by a rigid transform into the target frame"),
    ("frame.point_minus_point", "same-frame point displacement: vector p1-p2 between two frame-tagged 3D points; frames must match"),
    ("frame.distance", "same-frame point distance: euclidean distance between two frame-tagged 3D points; frames must match"),
    ("curve.is_closed", "polyline closure check: true if first and last point of a 2D point list coincide within tolerance (closed loop)"),
    ("curve.closure_error", "endpoint closure distance: euclidean gap between first and last point of a 2D polyline (open-ness, loop gap)"),
    ("curve.area", "absolute polygon area: shoelace formula on 2D points, sign dropped, closing duplicate point ignored"),
    ("curve.arc_length", "polyline arc length: total path length, sum of segment lengths of consecutive 2D points (perimeter if closed)"),
    ("curve.orientation", "polygon winding orientation: 'ccw' counterclockwise, 'cw' clockwise or 'degenerate' from signed shoelace area of 2D points"),
    ("curve.duplicate_points", "duplicate point count: number of 2D points repeating an earlier point within tolerance, closing point excluded"),
    ("curve.centroid", "polygon area centroid: center of mass [x, y] of a 2D polygon via shoelace weights; zero-area polygon is an error"),
    ("predicate.point_in_circle", "point circle containment: true if point [x, y] lies inside or on a circle given center and radius"),
    ("predicate.circle_in_circle", "circle containment predicate: true if inner circle (center, radius) lies fully inside outer circle, dist+r_in <= r_out"),
    ("predicate.aabb_intersects", "axis-aligned box intersection: true if two 2D bounding boxes [[xmin,ymin],[xmax,ymax]] overlap or touch (AABB collision)"),
    ("predicate.aabb_contains", "axis-aligned box containment: true if outer 2D box [[xmin,ymin],[xmax,ymax]] fully contains inner box (AABB)"),
    ("predicate.polygon_in_polygon", "polygon containment predicate: true if inner 2D polygon lies fully inside outer polygon, boundary counts as inside"),
    ("predicate.polygons_intersect", "polygon overlap/intersection predicate: true if two 2D polygons share any point (edges cross, touch or one inside other)"),
    ("predicate.disjoint", "polygon disjointness predicate: true if two 2D polygons share no point, the negation of polygons_intersect"),
    ("linalg.eigenvalues_symmetric", "sorted symmetric-matrix eigenvalues: Jacobi method, returned in descending order; optional tol and max_iter"),
    ("linalg.pinv", "Moore-Penrose pseudoinverse: generalized inverse of any matrix via SVD, singular values below tol*max dropped"),
    ("linalg.condition_number", "2-norm condition number: largest/smallest singular value via SVD; null if rank-deficient or singular"),
    ("linalg.nullity", "matrix nullity: dimension of the null space, columns minus numerical rank (SVD, tolerance tol)"),
    ("linalg.covariance", "sample covariance matrix: columns as variables, rows as observations, mean-centered, divided by n-1 (needs >=2 rows)"),
    ("linalg.moore_penrose_error", "Moore-Penrose identity residuals: Frobenius errors of A*P*A=A, P*A*P=P and symmetry of A*P and P*A for pinv"),
    ("linalg.rayleigh_quotient", "Rayleigh quotient: x^T A x / x^T x of a square matrix A and vector x, eigenvalue estimate; zero x is an error"),
    ("linalg.spectral_norm", "largest singular value: spectral or operator 2-norm of a matrix via SVD, max stretch of A"),
    ("special.gamma", "Gamma function Gamma(x), generalized factorial (Gamma(n) = (n-1)!), real x; poles at 0 and negative integers are errors"),
    ("special.log_gamma", "natural log Gamma ln Gamma(x), log of the generalized factorial, avoids overflow; x <= 0 is an error"),
    ("special.beta", "Beta function B(a, b) = Gamma(a) Gamma(b) / Gamma(a + b), Euler integral of the first kind; a, b > 0"),
    ("special.log_beta", "natural log Beta ln B(a, b) = lnGamma(a) + lnGamma(b) - lnGamma(a + b); a, b > 0"),
    ("special.erf", "error function erf(x), Gauss error function, 2/sqrt(pi) times integral of e^-t^2 (normal CDF relation)"),
    ("special.erfc", "complementary error function erfc(x) = 1 - erf(x), accurate for large x (normal tail probability)"),
    ("special.bessel_jn", "integer-order Bessel function of the first kind J_n(x); order is an integer 0..64, x real"),
    ("special.sinc", "unnormalized sinc sin(x)/x (sinc(0) = 1), cardinal sine, x in radians (not sin(pi x)/(pi x))"),
    ("optimize.argmin_grid", "grid-search scalar minimum: evaluate expr in x at samples evenly spaced points on [lo, hi], return best x and f(x)"),
    ("optimize.gradient_descent1d", "scalar gradient descent: minimize expr in x from x0 with learning_rate, central-difference slope; returns x, fx, iterations"),
    ("optimize.gradient_descent2d", "two-variable gradient descent: minimize expr in x,y from x0,y0 with learning_rate, finite-difference gradient, steepest descent"),
    ("optimize.coordinate_descent2d", "two-variable coordinate descent: minimize expr in x,y by alternating golden-section line searches over span around point"),
    ("optimize.finite_diff_grad2d", "central finite-difference gradient: [df/dx, df/dy] of expr(x, y) at a point, step h (default 1e-5), numeric derivative"),
    ("optimize.finite_diff_hessian2d", "central finite-difference Hessian: 2x2 second-derivative matrix of expr(x, y) at a point, step h (default 1e-4)"),
    ("optimize.bfgs2d", "two-variable BFGS minimization: quasi-Newton minimizer of expr in x,y with Armijo backtracking, finite-difference gradient"),
    ("ode.residual", "finite-difference ODE residual |(y1 - y0)/h - f(x, y0)| for dy/dx = f(x, y) (dy_expr in x, y), check a solution step"),
    ("ode.adaptive_reject_ratio", "RK45 rejected-step ratio: adaptive Dormand-Prince solve of dy/dx = f(x,y) from x0 to x1, returns accepted, rejected, ratio"),
    ("series.convergence", "partial-sum convergence diagnostic: from last three partial sums returns value, delta, ratio, converged flag (abs/rel tol)"),
    ("series.aitken", "Aitken delta-squared acceleration of the last three terms of a sequence or partial sums, estimates the limit"),
    ("series.richardson_limit", "Richardson extrapolated limit from coarse and fine estimates with step halving and error order p: fine + (fine - coarse)/(2^p - 1)"),
];
// END GENERATED V15_SUMMARIES

/// The canonical opcode that replaces `opcode` in `yk.find` results, if hidden.
pub fn hidden_canonical(opcode: &str) -> Option<&'static str> {
    V15_HIDDEN.iter().find(|(hidden, _, _)| *hidden == opcode).map(|(_, canonical, _)| *canonical)
}

fn overlaid() -> &'static HashMap<&'static str, OperationSpec> {
    static TABLE: OnceLock<HashMap<&'static str, OperationSpec>> = OnceLock::new();
    TABLE.get_or_init(|| {
        let names: HashMap<&'static str, &'static [&'static str]> =
            V15_SIGNATURES.iter().copied().collect();
        let summaries: HashMap<&'static str, &'static str> = V15_SUMMARIES.iter().copied().collect();
        legacy::OPERATIONS
            .iter()
            .filter_map(|base| {
                let args = names.get(base.opcode).copied();
                let summary = summaries.get(base.opcode).copied();
                (args.is_some() || summary.is_some()).then(|| {
                    let spec = OperationSpec {
                        args: args.unwrap_or(base.args),
                        summary: summary.unwrap_or(base.summary),
                        ..*base
                    };
                    (base.opcode, spec)
                })
            })
            .collect()
    })
}

fn overlay(spec: &'static OperationSpec) -> &'static OperationSpec {
    overlaid().get(spec.opcode).unwrap_or(spec)
}

#[derive(Debug, Clone, Copy)]
pub struct OperationsView;

pub const OPERATIONS: OperationsView = OperationsView;

type OperationsIter = std::iter::Chain<
    std::iter::Chain<
        std::iter::Map<
            <legacy::OperationsView as IntoIterator>::IntoIter,
            fn(&'static OperationSpec) -> &'static OperationSpec,
        >,
        std::slice::Iter<'static, OperationSpec>,
    >,
    std::slice::Iter<'static, OperationSpec>,
>;

impl OperationsView {
    pub const fn len(&self) -> usize { BUILTIN_COUNT }
    pub const fn is_empty(&self) -> bool { false }

    /// The v1.4 aggregate in its original order with argument names laid over
    /// it, then the v1.5 CAD operations, then the v2 theme operations.
    pub fn iter(&self) -> OperationsIter {
        legacy::OPERATIONS
            .into_iter()
            .map(overlay as fn(_) -> _)
            .chain(V15_CAD_OPERATIONS.iter())
            .chain(V2_OPERATIONS.iter())
    }
}

impl IntoIterator for OperationsView {
    type Item = &'static OperationSpec;
    type IntoIter = OperationsIter;

    fn into_iter(self) -> Self::IntoIter { self.iter() }
}

/// v1.4 resolution with the argument names laid over the result. New CAD
/// aliases only take effect when v1.4 has no owner for the supplied name.
/// Every operation is resolved through here, by each engine layer in turn, so
/// opcodes and aliases are answered from a table built once from
/// `slow_resolve` itself; other spellings (case variants, unknown names) take
/// the slow path. The table only caches: answers are identical by
/// construction, which `fast_resolve_matches_slow_resolve` checks.
pub fn resolve(name: &str) -> Option<&'static OperationSpec> {
    match name_table().get(name) {
        Some(spec) => Some(*spec),
        None => slow_resolve(name),
    }
}

/// v2.3: the error aliases mean the error between two lists. `reg.*` and
/// `stat.*` both declared `mae`, `mse`, `rmse`, `sse` and `residuals`, and
/// the regression versions (statistics of a fitted line of y on x) were
/// registered first, so `mae([1,2,3,4],[2,4,5,8])` gave 0.35 instead of 2.25.
/// The `reg.*` operations keep their full names.
pub const ALIASES_V23: &[(&str, &str)] = &[
    ("mae", "stat.mae"),
    ("mse", "stat.mse"),
    ("rmse", "stat.rmse"),
    ("sse", "stat.sse"),
    ("residuals", "stat.residuals"),
];

fn slow_resolve(name: &str) -> Option<&'static OperationSpec> {
    if let Some((_, target)) = ALIASES_V23.iter().find(|(alias, _)| *alias == name) {
        return legacy::resolve(target).map(overlay);
    }
    legacy::resolve(name).map(overlay).or_else(|| cad_resolve(name))
}

/// Hash of an operation name, eight bytes at a time. One batch item looks its
/// name up in every layer, six to eight times, and the standard hash was most
/// of that. That one resists input chosen to collide in a growing table; here
/// the table is fixed when the program is built, so no input can fill it.
#[derive(Default)]
struct NameHasher(u64);

impl NameHasher {
    fn mix(&mut self, word: u64) {
        let product = u128::from(self.0 ^ word) * 0x9e37_79b9_7f4a_7c15;
        self.0 = (product as u64) ^ ((product >> 64) as u64);
    }
}

impl std::hash::Hasher for NameHasher {
    fn write(&mut self, bytes: &[u8]) {
        let (words, rest) = bytes.as_chunks::<8>();
        for word in words {
            self.mix(u64::from_le_bytes(*word));
        }
        let mut last = [0u8; 8];
        last[..rest.len()].copy_from_slice(rest);
        // the length tells apart names that differ in trailing zero bytes only
        self.mix(u64::from_le_bytes(last) ^ (bytes.len() as u64).rotate_left(56));
    }

    /// The end mark of `str`; the length is in the hash already.
    fn write_u8(&mut self, _: u8) {}

    fn finish(&self) -> u64 {
        self.0
    }
}

type NameTable = HashMap<&'static str, &'static OperationSpec, std::hash::BuildHasherDefault<NameHasher>>;

fn name_table() -> &'static NameTable {
    static TABLE: OnceLock<NameTable> = OnceLock::new();
    TABLE.get_or_init(|| {
        let mut table = NameTable::default();
        for spec in OPERATIONS.iter() {
            for name in std::iter::once(spec.opcode).chain(spec.aliases.iter().copied()) {
                if let Some(found) = slow_resolve(name) {
                    table.entry(name).or_insert(found);
                }
            }
        }
        table
    })
}

fn push_unique(out: &mut Vec<&'static OperationSpec>, spec: &'static OperationSpec, limit: usize) {
    if out.len() < limit && !out.iter().any(|seen| seen.opcode == spec.opcode) {
        out.push(spec);
    }
}

/// `yk.find` ranking: exact names first, then curated CAD phrases, then the
/// v1.4 results in their original order (argument names laid over them;
/// ranking never sees the new names), then `find_v2` for plain English, then
/// added operations whose opcode, alias or summary contains the query.
///
/// A hidden duplicate is replaced by its canonical operation in place, unless
/// the query is the hidden operation's full opcode. A generic alias owned by a
/// hidden operation (`conductance`) shows the canonical one instead.
pub fn search(query: &str, limit: usize) -> Vec<&'static OperationSpec> {
    let mut out = Vec::new();
    if limit == 0 { return out; }
    let q = query.trim();
    for spec in ranked(query, limit.saturating_mul(3).saturating_add(8)) {
        let shown = match hidden_canonical(spec.opcode) {
            Some(canonical) if !spec.opcode.eq_ignore_ascii_case(q) => match resolve(canonical) {
                Some(canonical_spec) => canonical_spec,
                None => continue,
            },
            _ => spec,
        };
        push_unique(&mut out, shown, limit);
    }
    out
}

fn ranked(query: &str, limit: usize) -> Vec<&'static OperationSpec> {
    let mut out = Vec::new();
    let q = query.trim();
    if limit == 0 || q.is_empty() { return out; }

    if let Some(spec) = resolve(q) { push_unique(&mut out, spec, limit); }

    // A phrase matches when its words appear in the query in the same order
    // (so "inch fraction to mm" and "mm to inch fraction" stay apart). Every
    // matching phrase counts; the most specific (most words) comes first, so
    // "line arc intersection" prefers the arc phrase over "line intersection".
    let q_tokens = tokens(q);
    let in_order = |words: &[String]| {
        let mut rest = q_tokens.iter();
        words.iter().all(|word| rest.any(|t| t == word))
    };
    let mut hits: Vec<(usize, &str)> = hint_words()
        .iter()
        .filter_map(|(words, opcode)| in_order(words).then_some((words.len(), *opcode)))
        .collect();
    hits.sort_by(|a, b| b.0.cmp(&a.0));
    for (_, opcode) in hits {
        if let Some(spec) = cad_spec(opcode) { push_unique(&mut out, spec, limit); }
    }


    for spec in crate::search_v1::search(q, limit) { push_unique(&mut out, overlay(spec), limit); }

    // Then the ranking for plain English (v2.16), which replaced the v1.5 word
    // matchers: after the whole-query search, so an exact name, alias or
    // summary text still comes first.
    for spec in crate::find_v2::search(q, limit) { push_unique(&mut out, spec, limit); }

    let lower = q.to_ascii_lowercase();
    for spec in added_operations() {
        if spec.opcode.contains(&lower)
            || spec.summary.contains(&lower)
            || spec.aliases.iter().any(|alias| alias.contains(&lower))
        {
            push_unique(&mut out, spec, limit);
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The hashed `cad_spec` / `v2_spec` return the element the linear search
    /// they replaced returned (compared by content: a `const` slice may be a
    /// different copy at each use), for every registered name and a few others.
    #[test]
    fn hashed_spec_lookups_match_linear_search() {
        let linear = |specs: &'static [OperationSpec], op: &str| specs.iter().find(|spec| spec.opcode == op);
        let names = OPERATIONS.iter().map(|spec| spec.opcode).chain(["", "geo", "cad.", "nope.x", "GEO.FILLET", " geo.fillet"]);
        for op in names {
            assert_eq!(format!("{:?}", cad_spec(op)), format!("{:?}", linear(V15_CAD_OPERATIONS, op)), "{op}");
            assert_eq!(format!("{:?}", v2_spec(op)), format!("{:?}", linear(V2_OPERATIONS, op)), "{op}");
        }
    }
    use std::collections::HashSet;

    fn is_name(s: &str) -> bool {
        !s.is_empty()
            && s.len() <= 24
            && s.starts_with(|c: char| c.is_ascii_lowercase())
            && s.chars().all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == '_')
    }

    #[test]
    fn error_aliases_mean_the_error_between_two_lists() {
        for (alias, target) in ALIASES_V23 {
            assert_eq!(resolve(alias).expect("alias").opcode, *target, "{alias}");
            // the regression versions keep their full names
            let reg = target.replace("stat.", "reg.");
            assert_eq!(resolve(&reg).expect("reg").opcode, reg);
        }
    }

    #[test]
    fn summaries_overlay_only_the_summary() {
        for (opcode, summary) in V15_SUMMARIES {
            let base = legacy::resolve(opcode).expect("registered");
            let live = resolve(opcode).expect("registered");
            assert_eq!(live.summary, *summary, "{opcode}");
            assert_eq!((live.opcode, live.aliases, live.returns), (base.opcode, base.aliases, base.returns));
            assert!(hidden_canonical(opcode).is_none(), "{opcode} is hidden");
        }
        let listed: HashSet<&str> = V15_SUMMARIES.iter().map(|(op, _)| *op).collect();
        assert_eq!(listed.len(), V15_SUMMARIES.len(), "duplicate opcode in V15_SUMMARIES");
    }

    #[test]
    fn general_sentences_find_operations() {
        // Found only by the general word matcher: the whole-query search returns nothing.
        for (query, expected) in [
            ("volume of a cylinder", "geo.cylinder_volume"),
            // Found through the v1.5 summaries (frozen text: "mech spring force", "astro schwarzschild radius").
            ("hooke's law spring force", "mech.spring_force"),
            ("schwarzschild radius of a black hole", "astro.schwarzschild_radius"),
            ("unit conversion length", "unit.length"),
            ("eigenvalues of a symmetric matrix", "linalg.eigenvalues_symmetric"),
        ] {
            assert_eq!(search(query, 5).first().map(|s| s.opcode), Some(expected), "{query:?}");
        }
    }

    #[test]
    fn fast_resolve_matches_slow_resolve() {
        let mut names: Vec<String> = Vec::new();
        for spec in OPERATIONS.iter() {
            names.push(spec.opcode.to_owned());
            names.push(spec.opcode.to_ascii_uppercase());
            names.push(format!(" {} ", spec.opcode));
            for alias in spec.aliases {
                names.push((*alias).to_owned());
                names.push(alias.to_ascii_uppercase());
            }
        }
        names.extend(["", "nope.nothing", "MATH.ADD", "Fillet"].map(str::to_owned));
        for name in &names {
            let (fast, slow) = (resolve(name), slow_resolve(name));
            assert_eq!(fast.map(|s| (s.opcode, s.args)), slow.map(|s| (s.opcode, s.args)), "{name:?}");
        }
    }

    #[test]
    fn overlay_covers_exactly_the_unnamed_operations() {
        assert_eq!(V15_SIGNATURES.len(), V15_SIGNATURE_COUNT);
        let listed: HashSet<&str> = V15_SIGNATURES.iter().map(|(op, _)| *op).collect();
        assert_eq!(listed.len(), V15_SIGNATURE_COUNT, "duplicate opcode in V15_SIGNATURES");
        let unnamed: HashSet<&str> = legacy::OPERATIONS
            .iter()
            .filter(|spec| spec.args == UNNAMED_ARGS)
            .map(|spec| spec.opcode)
            .collect();
        assert_eq!(listed, unnamed);
    }

    #[test]
    fn no_operation_is_left_unnamed() {
        assert_eq!(legacy::OPERATIONS.len(), V14_BUILTIN_COUNT);
        assert_eq!(V15_CAD_OPERATIONS.len(), V15_CAD_COUNT);
        assert_eq!(V2_OPERATIONS.len(), V2_COUNT);
        assert_eq!(OPERATIONS.len(), 1691);
        assert_eq!(OPERATIONS.iter().count(), 1691);
        let left: Vec<&str> = OPERATIONS
            .iter()
            .filter(|spec| spec.args == UNNAMED_ARGS)
            .map(|spec| spec.opcode)
            .collect();
        assert!(left.is_empty(), "still unnamed: {left:?}");
    }

    #[test]
    fn names_are_compact_identifiers() {
        for (op, args) in V15_SIGNATURES {
            assert!(!args.is_empty(), "{op} has no names");
            for name in *args {
                assert!(is_name(name), "{op}: bad argument name {name:?}");
            }
            let unique: HashSet<&&str> = args.iter().collect();
            assert_eq!(unique.len(), args.len(), "{op}: repeated argument name");
        }
    }

    #[test]
    fn only_args_and_listed_summaries_change() {
        let summaries: HashMap<&str, &str> = V15_SUMMARIES.iter().copied().collect();
        for (base, now) in legacy::OPERATIONS.iter().zip(OPERATIONS.iter()) {
            assert_eq!(base.opcode, now.opcode);
            assert_eq!(base.aliases, now.aliases);
            assert_eq!(base.returns, now.returns);
            assert_eq!(now.summary, summaries.get(base.opcode).copied().unwrap_or(base.summary));
            assert_eq!(base.source, now.source);
        }
    }

    #[test]
    fn resolve_and_search_apply_the_overlay() {
        for (op, args) in V15_SIGNATURES {
            assert_eq!(resolve(op).unwrap().args, *args, "{op}");
        }
        for query in ["add", "standard deviation", "matrix inverse", "complex", "probability", "circle area"] {
            // v1.4 order, with hidden duplicates replaced by their canonical
            // operation and repeats dropped.
            let mut expected: Vec<&str> = Vec::new();
            for spec in legacy::search(query, 10) {
                let shown = hidden_canonical(spec.opcode).unwrap_or(spec.opcode);
                if !expected.contains(&shown) { expected.push(shown); }
            }
            let after: Vec<&str> = search(query, 10).iter().map(|s| s.opcode).collect();
            assert_eq!(&after[..expected.len()], &expected[..], "search order changed for {query:?}");
        }
        assert!(search("arithmetic_sum", 5).iter().all(|spec| spec.args != UNNAMED_ARGS));
    }

    #[test]
    fn names_hash_apart() {
        use std::hash::BuildHasher;
        let hash = |s: &str| std::hash::BuildHasherDefault::<NameHasher>::default().hash_one(s);
        let names: Vec<&str> = name_table().keys().copied().collect();
        let full: HashSet<u64> = names.iter().map(|n| hash(n)).collect();
        assert_eq!(full.len(), names.len());
        // the table picks a slot by the low bits and tells names apart in it by the top seven
        let slots: HashSet<u64> = names.iter().map(|n| hash(n) % 8192).collect();
        assert!(slots.len() * 10 > names.len() * 7, "{} of {}", slots.len(), names.len());
        let tags: HashSet<u64> = names.iter().map(|n| hash(n) >> 57).collect();
        assert_eq!(tags.len(), 128);
        assert_ne!(hash("a"), hash("a\0"));
    }

    #[test]
    fn hidden_table_is_well_formed() {
        assert_eq!(V15_HIDDEN.len(), V15_HIDDEN_COUNT);
        let hidden: HashSet<&str> = V15_HIDDEN.iter().map(|(op, _, _)| *op).collect();
        assert_eq!(hidden.len(), V15_HIDDEN_COUNT, "duplicate hidden opcode");
        for (op, canonical, _) in V15_HIDDEN {
            assert_eq!(resolve(op).unwrap().opcode, *op, "{op} must stay resolvable");
            assert_eq!(resolve(canonical).unwrap().opcode, *canonical, "{canonical} must exist");
            assert!(!hidden.contains(canonical), "{canonical} is itself hidden");
            assert!(V15_CAD_OPERATIONS.iter().all(|spec| spec.opcode != *op), "{op} is new in v1.5");
        }
    }

    #[test]
    fn hidden_operations_leave_search_results() {
        for (op, canonical, _) in V15_HIDDEN {
            let words = op.split('.').nth(1).unwrap().replace('_', " ");
            let hits: Vec<&str> = search(&words, 20).iter().map(|s| s.opcode).collect();
            assert!(!hits.contains(op), "{op} still listed for {words:?}: {hits:?}");
            // The exact name still finds the hidden operation itself.
            assert_eq!(search(op, 5)[0].opcode, *op);
            let _ = canonical;
        }
        let hits: Vec<&str> = search("variance", 20).iter().map(|s| s.opcode).collect();
        assert!(hits.contains(&"stat.variance") && !hits.contains(&"signal.variance"), "{hits:?}");
        let hits: Vec<&str> = search("ohm", 20).iter().map(|s| s.opcode).collect();
        assert!(!hits.iter().any(|op| op.starts_with("eng.ohm_")), "{hits:?}");
    }

    #[test]
    fn cad_operations_are_new_and_owned() {
        let names: HashSet<&str> = legacy::OPERATIONS.iter().map(|spec| spec.opcode).collect();
        let mut seen = HashSet::new();
        for spec in V15_CAD_OPERATIONS {
            assert!(!names.contains(spec.opcode), "{} already exists in v1.4", spec.opcode);
            assert!(seen.insert(spec.opcode), "duplicate {}", spec.opcode);
            assert!(spec.args.iter().all(|name| is_name(name)), "{}", spec.opcode);
            for alias in spec.aliases {
                assert!(legacy::resolve(alias).is_none(), "{alias} is already owned in v1.4");
                assert_eq!(resolve(alias).unwrap().opcode, spec.opcode);
            }
            assert_eq!(resolve(spec.opcode).unwrap().opcode, spec.opcode);
            assert_eq!(capability_code(spec.opcode), "d");
        }
    }

    #[test]
    fn cad_requests_find_cad_operations() {
        for (query, expected) in [
            ("line intersection", "geo.line_intersection"),
            ("intersection point of two lines", "geo.line_intersection"),
            ("circle through three points", "geo.circle_from_3_points"),
            ("dxf bulge to arc", "geo.bulge_to_arc"),
            ("bolt circle hole positions", "geo.bolt_circle"),
            ("pitch circle", "geo.bolt_circle"),
            ("fillet radius corner", "geo.fillet"),
            ("convex hull", "geo.convex_hull"),
            ("mirror points", "geo.mirror_points"),
            ("rectangular pattern", "geo.grid_points"),
            ("line arc intersection", "geo.segment_arc_intersection"),
            ("arc through three points", "geo.arc_from_3_points"),
            ("chamfer corner", "geo.chamfer"),
            ("offset polygon", "geo.offset_polygon"),
            ("lwpolyline area", "geo.bulge_polyline_area"),
            ("distance between segments", "geo.segment_distance"),
            ("iso fit H7 g6", "cad.fit"),
            ("shaft tolerance g6", "cad.shaft_limits"),
            ("tolerance stack up", "cad.tolerance_stack"),
            ("inch fraction to mm", "unit.inch_fraction_to_mm"),
            ("degrees minutes seconds", "unit.deg_to_dms"),
            ("sheet metal bend allowance", "cad.bend_allowance"),
            ("flat pattern length of a bracket", "cad.sheet_flat_length"),
            ("M10 metric thread tap drill", "cad.metric_thread"),
            ("clearance hole for M8 bolt", "cad.clearance_hole"),
            ("bolt tightening torque", "cad.bolt_torque"),
            ("second moment of area of a polygon", "geo.polygon_section"),
            ("i beam section modulus", "geo.i_section"),
            ("tube section moduli", "geo.circle_section"),
            ("plane through three points", "geo.plane_from_3_points"),
            ("intersection of a line and a plane", "geo.line_plane_intersection"),
            ("intersection of two planes", "geo.plane_plane_intersection"),
            ("volume of an stl mesh", "geo.mesh_properties"),
            ("rotate points about an axis", "geo.rotate_points3d"),
            // Phrasings no curated phrase covers go through the word matcher.
            ("where do two circles intersect", "geo.circle_circle_intersection"),
            ("convert 1-3/16 inch to mm", "unit.inch_fraction_to_mm"),
            ("how far is a point from a plane", "geo.point_plane_distance"),
            ("moment of inertia of a hollow pipe", "geo.circle_section"),
            // CAD word matches never displace a general result.
            ("distance from point to line", "geo.point_line_distance"),
            ("standard deviation", "stat.std"),
            ("angle between vectors", "vec.angle"),
            ("point in polygon", "predicate.point_in_polygon"),
        ] {
            assert_eq!(search(query, 5)[0].opcode, expected, "{query:?}");
        }
    }
}
