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
pub const BUILTIN_COUNT: usize = V14_BUILTIN_COUNT + V15_CAD_COUNT;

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
];

fn tokens(text: &str) -> Vec<String> {
    text.to_ascii_lowercase()
        .split(|c: char| !c.is_ascii_alphanumeric())
        .filter(|t| !t.is_empty())
        .map(str::to_owned)
        .collect()
}

/// Words that carry no meaning for choosing a CAD operation.
const CAD_STOP: &[&str] = &[
    "a", "an", "the", "of", "to", "for", "from", "on", "in", "at", "by", "with", "and", "or", "is",
    "are", "do", "does", "these", "this", "that", "where", "what", "how", "which", "whether", "find",
    "calculate", "compute", "get", "given", "value", "each", "other", "it", "its", "into", "onto",
    "as", "be", "check", "convert", "some", "all", "my", "i", "me", "we", "need", "needed",
    "defined", "express", "formed", "using", "via", "about", "around",
];

/// CAD synonyms folded onto the word the summaries and phrases use.
const CAD_SYNONYMS: &[(&str, &str)] = &[
    ("cross", "intersection"), ("crossing", "intersection"), ("intersect", "intersection"),
    ("intersecting", "intersection"), ("hit", "intersection"), ("cut", "intersection"),
    ("meet", "intersection"), ("overlap", "intersection"), ("millimetre", "mm"),
    ("millimeter", "mm"), ("fractional", "fraction"), ("rotation", "rotate"),
    ("reflection", "mirror"), ("reflect", "mirror"), ("enlarge", "scale"), ("inset", "offset"),
    ("bevel", "chamfer"), ("circumscribed", "circle"), ("circumcircle", "circle"),
    ("projection", "project"), ("perpendicular", "project"), ("stackup", "stack"),
    ("endpoint", "end"), ("vertice", "point"), ("vertex", "vertex"), ("developed", "flat"),
    ("tangency", "tangent"), ("microns", "micrometre"), ("micron", "micrometre"),
    ("ibeam", "i"), ("beam", "i"), ("pipe", "tube"), ("hollow", "tube"), ("bar", "round"),
    ("stl", "mesh"), ("perimeter", "length"), ("gap", "distance"), ("shift", "translate"),
    ("move", "translate"), ("hull", "convex"), ("clockwise", "rotate"), ("counterclockwise", "rotate"),
    ("far", "distance"), ("size", "diameter"), ("middle", "mid"), ("centre", "center"),
];

/// Lower-case word with a plural ending removed and a synonym folded in.
fn cad_word(raw: &str) -> Option<String> {
    let w = raw.to_ascii_lowercase();
    if w.is_empty() || CAD_STOP.contains(&w.as_str()) {
        return None;
    }
    if w.chars().any(|c| c.is_ascii_digit()) && w != "2d" && w != "3d" {
        return None;
    }
    let stem = if w.len() > 4 && w.ends_with("ies") {
        format!("{}y", &w[..w.len() - 3])
    } else if w.len() > 4 && (w.ends_with("ches") || w.ends_with("shes") || w.ends_with("xes")) {
        w[..w.len() - 2].to_owned()
    } else if w.len() > 3 && w.ends_with('s') && !w.ends_with("ss") && !w.ends_with("us") {
        w[..w.len() - 1].to_owned()
    } else {
        w
    };
    let folded = CAD_SYNONYMS.iter().find(|(from, _)| *from == stem).map_or(stem.as_str(), |(_, to)| *to);
    Some(folded.to_owned())
}

fn cad_words(text: &str) -> Vec<String> {
    let mut out: Vec<String> = text.split(|c: char| !c.is_ascii_alphanumeric()).filter_map(cad_word).collect();
    out.sort();
    out.dedup();
    out
}

/// The words that describe one operation: its opcode, aliases, argument
/// names, summary and, for CAD operations, the curated phrases.
fn operation_words(spec: &OperationSpec) -> Vec<String> {
    cad_words(&operation_text(spec))
}

fn operation_text(spec: &OperationSpec) -> String {
    let mut text = format!("{} {} {} {}", spec.opcode, spec.aliases.join(" "), spec.args.join(" "), spec.summary);
    for (phrase, opcode) in CAD_HINTS {
        if *opcode == spec.opcode {
            text.push(' ');
            text.push_str(phrase);
        }
    }
    text
}

/// CAD operations alone, weighted over the CAD layer only: the week-4 matcher,
/// kept so CAD discovery is exactly as measured in v1.5.0.
fn cad_word_matches(query: &str) -> Vec<&'static OperationSpec> {
    let q = cad_words(query);
    if q.is_empty() {
        return Vec::new();
    }
    static DOCS: OnceLock<Vec<Vec<String>>> = OnceLock::new();
    let docs = DOCS.get_or_init(|| V15_CAD_OPERATIONS.iter().map(operation_words).collect());
    let n = docs.len() as f64;
    let weight = |w: &String| {
        let df = docs.iter().filter(|d| d.binary_search(w).is_ok()).count() as f64;
        (n / (1.0 + df)).ln() + 1.0
    };
    let weights: Vec<f64> = q.iter().map(weight).collect();
    let total: f64 = weights.iter().sum();
    let lower = query.to_ascii_lowercase();
    let split = lower.find(" to ").map(|at| (cad_words(&lower[..at]), cad_words(&lower[at + 4..])));
    let direction = |opcode: &str| -> f64 {
        let (Some((before, after)), Some(at)) = (&split, opcode.find("_to_")) else { return 0.0 };
        let (ob, oa) = (cad_words(&opcode[..at]), cad_words(&opcode[at + 4..]));
        let meets = |a: &[String], b: &[String]| a.iter().any(|w| b.contains(w));
        if meets(before, &ob) && meets(after, &oa) { 0.25 } else { 0.0 }
    };
    let name_hits = |opcode: &str| -> usize {
        opcode.split(|c: char| !c.is_ascii_alphanumeric()).filter_map(cad_word).filter(|w| q.contains(w)).count()
    };
    let mut scored: Vec<(f64, usize, usize)> = docs
        .iter()
        .enumerate()
        .filter_map(|(i, doc)| {
            let hit: f64 = q.iter().zip(&weights).filter(|(w, _)| doc.binary_search(w).is_ok()).map(|(_, x)| x).sum();
            let op = V15_CAD_OPERATIONS[i].opcode;
            (hit / total >= 0.5).then(|| (hit / total + direction(op), name_hits(op), i))
        })
        .collect();
    scored.sort_by(|a, b| b.0.total_cmp(&a.0).then(b.1.cmp(&a.1)).then(a.2.cmp(&b.2)));
    scored.into_iter().map(|(_, _, i)| &V15_CAD_OPERATIONS[i]).collect()
}

/// Words for the general matcher: as `cad_words`, but a letter followed by a
/// digit starts a new word, so `midpoint2d` gives `midpoint` and `2d`, and
/// `checksum8` gives `checksum`.
fn general_words(text: &str) -> Vec<String> {
    let mut spaced = String::with_capacity(text.len() + 8);
    let mut prev = ' ';
    for c in text.chars() {
        if prev.is_ascii_alphabetic() && c.is_ascii_digit() {
            spaced.push(' ');
        }
        spaced.push(c);
        prev = c;
    }
    cad_words(&spaced)
}

/// Word index over every operation `yk.find` may show (hidden duplicates
/// excluded), with the number of operations using each word. Built once.
/// The words before and after `_to_` in a converter's opcode.
type ConverterWords = (Vec<String>, Vec<String>);

struct WordIndex {
    entries: Vec<(&'static OperationSpec, Vec<String>)>,
    /// Per entry: the words of the opcode itself, and for an `x_to_y`
    /// converter the words before and after `_to_`.
    names: Vec<(Vec<String>, Option<ConverterWords>)>,
    df: HashMap<String, usize>,
}

fn word_index() -> &'static WordIndex {
    static INDEX: OnceLock<WordIndex> = OnceLock::new();
    INDEX.get_or_init(|| {
        let mut entries = Vec::new();
        let mut names = Vec::new();
        let mut df: HashMap<String, usize> = HashMap::new();
        for spec in OPERATIONS.iter() {
            if hidden_canonical(spec.opcode).is_some() {
                continue;
            }
            let words = general_words(&operation_text(spec));
            for w in &words {
                *df.entry(w.clone()).or_default() += 1;
            }
            let converter = spec
                .opcode
                .find("_to_")
                .map(|at| (general_words(&spec.opcode[..at]), general_words(&spec.opcode[at + 4..])));
            names.push((general_words(spec.opcode), converter));
            entries.push((spec, words));
        }
        WordIndex { entries, names, df }
    })
}

/// Operations ranked by the share of the query's words they contain, each
/// word weighted by how few operations use it. At least half the weighted
/// query must be covered. Ties go to the operation whose own name repeats
/// more query words, then to the CAD layer, then to registry order; "x to y"
/// prefers a converter named `x_to_y` and demotes one named `y_to_x`.
fn word_matches(query: &str) -> Vec<&'static OperationSpec> {
    let q = general_words(query);
    if q.is_empty() {
        return Vec::new();
    }
    let index = word_index();
    let n = index.entries.len() as f64;
    let weights: Vec<f64> = q
        .iter()
        .map(|w| (n / (1.0 + *index.df.get(w).unwrap_or(&0) as f64)).ln() + 1.0)
        .collect();
    let total: f64 = weights.iter().sum();
    let lower = query.to_ascii_lowercase();
    let split = lower.find(" to ").map(|at| (general_words(&lower[..at]), general_words(&lower[at + 4..])));
    let direction = |i: usize| -> f64 {
        let (Some((before, after)), Some((ob, oa))) = (&split, &index.names[i].1) else { return 0.0 };
        let meets = |a: &[String], b: &[String]| a.iter().any(|w| b.contains(w));
        if meets(before, ob) && meets(after, oa) {
            0.25
        } else if meets(before, oa) && meets(after, ob) {
            -0.25
        } else {
            0.0
        }
    };
    let name_hits = |i: usize| -> usize { index.names[i].0.iter().filter(|w| q.contains(w)).count() };
    let mut scored: Vec<(f64, usize, bool, usize)> = index
        .entries
        .iter()
        .enumerate()
        .filter_map(|(i, (spec, doc))| {
            let hit: f64 = q.iter().zip(&weights).filter(|(w, _)| doc.binary_search(w).is_ok()).map(|(_, x)| x).sum();
            let checked = cad_spec(spec.opcode).is_some();
            (hit / total >= 0.5).then(|| (hit / total + direction(i), name_hits(i), checked, i))
        })
        .collect();
    // Remaining ties go to the v1.5 CAD operations, whose results are checked
    // against the standards, then to registry order.
    scored.sort_by(|a, b| b.0.total_cmp(&a.0).then(b.1.cmp(&a.1)).then(b.2.cmp(&a.2)).then(a.3.cmp(&b.3)));
    scored.into_iter().map(|(_, _, _, i)| index.entries[i].0).collect()
}

fn cad_spec(opcode: &str) -> Option<&'static OperationSpec> {
    V15_CAD_OPERATIONS.iter().find(|spec| spec.opcode == opcode)
}

fn cad_resolve(name: &str) -> Option<&'static OperationSpec> {
    let raw = name.trim();
    V15_CAD_OPERATIONS
        .iter()
        .find(|spec| spec.opcode == raw || spec.aliases.contains(&raw))
        .or_else(|| {
            V15_CAD_OPERATIONS.iter().find(|spec| {
                spec.opcode.eq_ignore_ascii_case(raw)
                    || spec.aliases.iter().any(|alias| alias.eq_ignore_ascii_case(raw))
            })
        })
}

pub fn capability_code(opcode: &str) -> &'static str {
    if cad_spec(opcode).is_some() { "d" } else { legacy::capability_code(opcode) }
}

/// Fixed-size constructions are `1`; operations over a point list are linear.
pub fn cost_code(opcode: &str) -> &'static str {
    match opcode {
        "geo.rotate_points" | "geo.scale_points" | "geo.mirror_points" | "geo.translate_points"
        | "geo.convex_hull" | "geo.bolt_circle" | "geo.grid_points" | "geo.offset_polygon"
        | "geo.offset_polyline" | "geo.bulge_polyline_length" | "geo.bulge_polyline_area"
        | "cad.tolerance_stack" | "cad.sheet_flat_length" | "geo.polygon_section"
        | "geo.rotate_points3d" | "geo.mesh_properties" => "n",
        _ if cad_spec(opcode).is_some() => "1",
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

/// The canonical opcode that replaces `opcode` in `yk.find` results, if hidden.
pub fn hidden_canonical(opcode: &str) -> Option<&'static str> {
    V15_HIDDEN.iter().find(|(hidden, _, _)| *hidden == opcode).map(|(_, canonical, _)| *canonical)
}

fn overlaid() -> &'static HashMap<&'static str, OperationSpec> {
    static TABLE: OnceLock<HashMap<&'static str, OperationSpec>> = OnceLock::new();
    TABLE.get_or_init(|| {
        let names: HashMap<&'static str, &'static [&'static str]> =
            V15_SIGNATURES.iter().copied().collect();
        legacy::OPERATIONS
            .iter()
            .filter_map(|base| {
                names
                    .get(base.opcode)
                    .map(|args| (base.opcode, OperationSpec { args, ..*base }))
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
    std::iter::Map<
        <legacy::OperationsView as IntoIterator>::IntoIter,
        fn(&'static OperationSpec) -> &'static OperationSpec,
    >,
    std::slice::Iter<'static, OperationSpec>,
>;

impl OperationsView {
    pub const fn len(&self) -> usize { BUILTIN_COUNT }
    pub const fn is_empty(&self) -> bool { false }

    /// The v1.4 aggregate in its original order with argument names laid over
    /// it, then the v1.5 CAD operations.
    pub fn iter(&self) -> OperationsIter {
        legacy::OPERATIONS
            .into_iter()
            .map(overlay as fn(_) -> _)
            .chain(V15_CAD_OPERATIONS.iter())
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

fn slow_resolve(name: &str) -> Option<&'static OperationSpec> {
    legacy::resolve(name).map(overlay).or_else(|| cad_resolve(name))
}

fn name_table() -> &'static HashMap<&'static str, &'static OperationSpec> {
    static TABLE: OnceLock<HashMap<&'static str, &'static OperationSpec>> = OnceLock::new();
    TABLE.get_or_init(|| {
        let mut table = HashMap::new();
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
/// ranking never sees the new names), then CAD operations whose opcode, alias
/// or summary contains the query.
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
    let mut hits: Vec<(usize, &str)> = CAD_HINTS
        .iter()
        .filter_map(|(phrase, opcode)| {
            let words = tokens(phrase);
            in_order(&words).then_some((words.len(), *opcode))
        })
        .collect();
    hits.sort_by(|a, b| b.0.cmp(&a.0));
    for (_, opcode) in hits {
        if let Some(spec) = cad_spec(opcode) { push_unique(&mut out, spec, limit); }
    }


    for spec in legacy::search(q, limit) { push_unique(&mut out, overlay(spec), limit); }

    // Then word overlap, for phrasings neither a phrase nor the whole-query
    // search covers, after the general search so it never displaces a general
    // match: first among CAD operations (weighted over the CAD layer, exactly
    // as measured in v1.5.0), then among all operations.
    for spec in cad_word_matches(q) { push_unique(&mut out, spec, limit); }
    for spec in word_matches(q) { push_unique(&mut out, spec, limit); }

    let lower = q.to_ascii_lowercase();
    for spec in V15_CAD_OPERATIONS {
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
    use std::collections::HashSet;

    fn is_name(s: &str) -> bool {
        !s.is_empty()
            && s.len() <= 24
            && s.starts_with(|c: char| c.is_ascii_lowercase())
            && s.chars().all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == '_')
    }

    #[test]
    fn general_sentences_find_operations() {
        // Found only by the general word matcher: the whole-query search returns nothing.
        for (query, expected) in [
            ("volume of a cylinder", "geo.cylinder_volume"),
            ("midpoint of two points", "geo.midpoint2d"),
            ("unit conversion length", "unit.length"),
            ("eigenvalues of a symmetric matrix", "linalg.eigenvalues_symmetric"),
        ] {
            assert_eq!(search(query, 5)[0].opcode, expected, "{query:?}");
        }
        // Hidden duplicates never come back through word matching.
        let index = word_index();
        assert!(index.entries.iter().all(|(spec, _)| hidden_canonical(spec.opcode).is_none()));
        assert_eq!(index.entries.len(), OPERATIONS.iter().count() - V15_HIDDEN.len());
        assert_eq!(general_words("geo.midpoint2d checksum8"), vec!["2d", "checksum", "geo", "midpoint"]);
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
        assert_eq!(OPERATIONS.len(), 1486);
        assert_eq!(OPERATIONS.iter().count(), 1486);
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
    fn only_args_change() {
        for (base, now) in legacy::OPERATIONS.iter().zip(OPERATIONS.iter()) {
            assert_eq!(base.opcode, now.opcode);
            assert_eq!(base.aliases, now.aliases);
            assert_eq!(base.returns, now.returns);
            assert_eq!(base.summary, now.summary);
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
