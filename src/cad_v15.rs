//! v1.5 2D CAD geometry.
//!
//! Additive layer for drawing and CAD work: intersection and construction
//! points, DXF polyline bulge arcs, 2D point transforms and hole patterns.
//! The frozen `geometry`, `curve` and `predicate` modules are not touched.
//!
//! Conventions, shared with the existing `geo.*` operations:
//! - a point is `[x, y]`, a point list is `[[x, y], ...]`;
//! - angles are radians, positive counter-clockwise;
//! - results that can hold zero, one or two points are point lists.
//!
//! Errors: `ARG` wrong argument count, `TYPE` wrong JSON type, `SHAPE` wrong
//! point length, `DOMAIN` degenerate geometry (zero-length line, parallel
//! lines, collinear points, non-positive radius), `NONFINITE` overflow,
//! `LIMIT` more than `MAX_POINTS` points in or out.

use serde_json::{json, Value};

/// Largest point list accepted or produced by one call.
pub const MAX_POINTS: usize = 100_000;

/// Relative tolerance for parallel, collinear, tangent and on-boundary tests.
const EPS: f64 = 1e-12;

type P = [f64; 2];

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "geo.line_intersection" => line_intersection(args),
        "geo.segment_intersection" => segment_intersection(args),
        "geo.line_circle_intersection" => line_circle_intersection(args),
        "geo.circle_circle_intersection" => circle_circle_intersection(args),
        "geo.circle_from_3_points" => circle_from_3_points(args),
        "geo.tangent_points" => tangent_points(args),
        "geo.fillet" => fillet(args),
        "geo.closest_point_on_segment" => closest_point_on_segment(args),
        "geo.bulge_to_arc" => bulge_to_arc(args),
        "geo.rotate_points" => rotate_points(args),
        "geo.scale_points" => scale_points(args),
        "geo.mirror_points" => mirror_points(args),
        "geo.translate_points" => translate_points(args),
        "geo.bolt_circle" => bolt_circle(args),
        "geo.grid_points" => grid_points(args),
        "geo.convex_hull" => convex_hull(args),
        "geo.vertex_angle" => vertex_angle(args),
        // week 1 of the CAD month: arcs, chamfer, offsets, bulge polylines, distances
        "geo.segment_arc_intersection" => segment_arc_intersection(args),
        "geo.arc_arc_intersection" => arc_arc_intersection(args),
        "geo.arc_from_3_points" => arc_from_3_points(args),
        "geo.arc_endpoints" => arc_endpoints(args),
        "geo.point_arc_distance" => point_arc_distance(args),
        "geo.chamfer" => chamfer(args),
        "geo.offset_polygon" => offset_polygon(args),
        "geo.offset_polyline" => offset_polyline(args),
        "geo.bulge_polyline_length" => bulge_polyline_length(args),
        "geo.bulge_polyline_area" => bulge_polyline_area(args),
        "geo.point_segment_distance" => point_segment_distance(args),
        "geo.segment_distance" => segment_distance(args),
        _ => return None,
    };
    Some(result)
}

// ---------------------------------------------------------------- parsing

fn need(args: &[Value], n: usize) -> Result<(), &'static str> {
    if args.len() == n { Ok(()) } else { Err("ARG") }
}

fn number(v: &Value) -> Result<f64, &'static str> {
    let x = v.as_f64().ok_or("TYPE")?;
    if x.is_finite() { Ok(x) } else { Err("NONFINITE") }
}

fn point(v: &Value) -> Result<P, &'static str> {
    let a = v.as_array().ok_or("TYPE")?;
    if a.len() != 2 { return Err("SHAPE"); }
    Ok([number(&a[0])?, number(&a[1])?])
}

fn points(v: &Value) -> Result<Vec<P>, &'static str> {
    let a = v.as_array().ok_or("TYPE")?;
    if a.len() > MAX_POINTS { return Err("LIMIT"); }
    a.iter().map(point).collect()
}

fn positive(v: &Value) -> Result<f64, &'static str> {
    let x = number(v)?;
    if x > 0.0 { Ok(x) } else { Err("DOMAIN") }
}

fn count(v: &Value) -> Result<usize, &'static str> {
    let x = number(v)?;
    if x.fract() != 0.0 { return Err("TYPE"); }
    if x < 1.0 { return Err("DOMAIN"); }
    if x > MAX_POINTS as f64 { return Err("LIMIT"); }
    Ok(x as usize)
}

// ---------------------------------------------------------------- output

fn finite(p: P) -> Result<P, &'static str> {
    if p[0].is_finite() && p[1].is_finite() { Ok(p) } else { Err("NONFINITE") }
}

fn out_point(p: P) -> Result<Value, &'static str> {
    let p = finite(p)?;
    Ok(json!([p[0], p[1]]))
}

fn out_points(ps: &[P]) -> Result<Value, &'static str> {
    let mut out = Vec::with_capacity(ps.len());
    for &p in ps {
        let p = finite(p)?;
        out.push(json!([p[0], p[1]]));
    }
    Ok(Value::Array(out))
}

fn out_numbers(xs: &[f64]) -> Result<Value, &'static str> {
    if xs.iter().all(|x| x.is_finite()) { Ok(json!(xs)) } else { Err("NONFINITE") }
}

// ---------------------------------------------------------------- vectors

fn sub(a: P, b: P) -> P { [a[0] - b[0], a[1] - b[1]] }
fn add(a: P, b: P) -> P { [a[0] + b[0], a[1] + b[1]] }
fn mul(a: P, k: f64) -> P { [a[0] * k, a[1] * k] }
fn dot(a: P, b: P) -> f64 { a[0] * b[0] + a[1] * b[1] }
fn cross(a: P, b: P) -> f64 { a[0] * b[1] - a[1] * b[0] }
fn norm(a: P) -> f64 { a[0].hypot(a[1]) }
/// Left-hand perpendicular: `a` rotated +90 degrees.
fn perp(a: P) -> P { [-a[1], a[0]] }

fn unit(a: P) -> Result<P, &'static str> {
    let n = norm(a);
    if n == 0.0 { Err("DOMAIN") } else { Ok(mul(a, 1.0 / n)) }
}

// ---------------------------------------------------------------- intersections

/// Intersection of the infinite lines a1-a2 and b1-b2.
fn line_intersection(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 4)?;
    let (a1, a2, b1, b2) = (point(&args[0])?, point(&args[1])?, point(&args[2])?, point(&args[3])?);
    let r = sub(a2, a1);
    let s = sub(b2, b1);
    let (nr, ns) = (norm(r), norm(s));
    if nr == 0.0 || ns == 0.0 { return Err("DOMAIN"); }
    let denom = cross(r, s);
    if denom.abs() <= EPS * nr * ns { return Err("DOMAIN"); }
    let t = cross(sub(b1, a1), s) / denom;
    out_point(add(a1, mul(r, t)))
}

/// Points shared by the closed segments a1-a2 and b1-b2: none, one, or the two
/// ends of a collinear overlap.
fn segment_intersection(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 4)?;
    let (a1, a2, b1, b2) = (point(&args[0])?, point(&args[1])?, point(&args[2])?, point(&args[3])?);
    let r = sub(a2, a1);
    let s = sub(b2, b1);
    let (nr, ns) = (norm(r), norm(s));
    if nr == 0.0 || ns == 0.0 { return Err("DOMAIN"); }
    let qp = sub(b1, a1);
    let denom = cross(r, s);
    if denom.abs() > EPS * nr * ns {
        let t = cross(qp, s) / denom;
        let u = cross(qp, r) / denom;
        let tol = 1e-12;
        if (-tol..=1.0 + tol).contains(&t) && (-tol..=1.0 + tol).contains(&u) {
            return out_points(&[add(a1, mul(r, t.clamp(0.0, 1.0)))]);
        }
        return out_points(&[]);
    }
    // Parallel. Collinear only if b1 lies on the line through a1-a2.
    if cross(qp, r).abs() > EPS * nr * norm(qp).max(nr) {
        return out_points(&[]);
    }
    let rr = dot(r, r);
    let t0 = dot(qp, r) / rr;
    let t1 = t0 + dot(s, r) / rr;
    let lo = t0.min(t1).max(0.0);
    let hi = t0.max(t1).min(1.0);
    if lo > hi + EPS { return out_points(&[]); }
    if (hi - lo) * nr <= EPS * nr.max(1.0) {
        return out_points(&[add(a1, mul(r, lo))]);
    }
    out_points(&[add(a1, mul(r, lo)), add(a1, mul(r, hi))])
}

/// Points of the infinite line a1-a2 on a circle, ordered along a1->a2.
fn line_circle_points(a1: P, a2: P, c: P, r: f64) -> Result<Vec<P>, &'static str> {
    let d = unit(sub(a2, a1))?;
    let f = sub(a1, c);
    let b = dot(f, d);
    let disc = b * b - (dot(f, f) - r * r);
    let tol = EPS * r * r.max(norm(f));
    if disc < -tol { return Ok(vec![]); }
    if disc <= tol { return Ok(vec![add(a1, mul(d, -b))]); }
    let h = disc.sqrt();
    Ok(vec![add(a1, mul(d, -b - h)), add(a1, mul(d, -b + h))])
}

/// Intersection of the infinite line a1-a2 with a circle, ordered along a1->a2.
fn line_circle_intersection(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 4)?;
    let (a1, a2, c) = (point(&args[0])?, point(&args[1])?, point(&args[2])?);
    let r = positive(&args[3])?;
    out_points(&line_circle_points(a1, a2, c, r)?)
}

/// Points shared by two circles; `DOMAIN` for coincident circles.
fn circle_circle_points(c1: P, r1: f64, c2: P, r2: f64) -> Result<Vec<P>, &'static str> {
    let v = sub(c2, c1);
    let d = norm(v);
    let scale = r1.max(r2).max(d);
    if d == 0.0 {
        return if (r1 - r2).abs() <= EPS * scale { Err("DOMAIN") } else { Ok(vec![]) };
    }
    if d > r1 + r2 + EPS * scale || d < (r1 - r2).abs() - EPS * scale {
        return Ok(vec![]);
    }
    let u = mul(v, 1.0 / d);
    let a = (r1 * r1 - r2 * r2 + d * d) / (2.0 * d);
    let h2 = r1 * r1 - a * a;
    let base = add(c1, mul(u, a));
    if h2 <= EPS * scale * scale {
        return Ok(vec![base]);
    }
    let h = h2.sqrt();
    let n = perp(u);
    Ok(vec![add(base, mul(n, h)), add(base, mul(n, -h))])
}

/// Intersection of two circles. With two points, the first lies to the left
/// of the direction c1 -> c2.
fn circle_circle_intersection(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 4)?;
    let c1 = point(&args[0])?;
    let r1 = positive(&args[1])?;
    let c2 = point(&args[2])?;
    let r2 = positive(&args[3])?;
    out_points(&circle_circle_points(c1, r1, c2, r2)?)
}

// ---------------------------------------------------------------- construction

/// Centre and radius of the circle through three points; `DOMAIN` if collinear.
fn circumcircle(a: P, b: P, c: P) -> Result<(P, f64), &'static str> {
    let ab = sub(b, a);
    let ac = sub(c, a);
    let d = 2.0 * cross(ab, ac);
    let scale = norm(ab).max(norm(ac));
    if d.abs() <= EPS * scale * scale { return Err("DOMAIN"); }
    let ab2 = dot(ab, ab);
    let ac2 = dot(ac, ac);
    let ux = (ac[1] * ab2 - ab[1] * ac2) / d;
    let uy = (ab[0] * ac2 - ac[0] * ab2) / d;
    Ok((add(a, [ux, uy]), ux.hypot(uy)))
}

/// Circle through three points, as `[cx, cy, radius]`.
fn circle_from_3_points(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let (center, r) = circumcircle(point(&args[0])?, point(&args[1])?, point(&args[2])?)?;
    out_numbers(&[center[0], center[1], r])
}

/// Tangent points on a circle seen from `point`: none inside, the point itself
/// on the circle, otherwise two (counter-clockwise one first, seen from the centre).
fn tangent_points(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let p = point(&args[0])?;
    let c = point(&args[1])?;
    let r = positive(&args[2])?;
    let v = sub(p, c);
    let d = norm(v);
    if d < r * (1.0 - EPS) { return out_points(&[]); }
    if d <= r * (1.0 + EPS) { return out_points(&[p]); }
    let phi = v[1].atan2(v[0]);
    let alpha = (r / d).acos();
    let at = |t: f64| add(c, [r * t.cos(), r * t.sin()]);
    out_points(&[at(phi + alpha), at(phi - alpha)])
}

/// Fillet of radius `radius` between the lines corner->toward_a and
/// corner->toward_b, as `[tangent_on_a, tangent_on_b, center]`.
fn fillet(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 4)?;
    let corner = point(&args[0])?;
    let u = unit(sub(point(&args[1])?, corner))?;
    let v = unit(sub(point(&args[2])?, corner))?;
    let r = positive(&args[3])?;
    let cos = dot(u, v).clamp(-1.0, 1.0);
    let theta = cos.acos();
    if theta <= 1e-9 || std::f64::consts::PI - theta <= 1e-9 { return Err("DOMAIN"); }
    let half = theta / 2.0;
    let t = r / half.tan();
    let w = unit(add(u, v))?;
    let center = add(corner, mul(w, r / half.sin()));
    out_points(&[add(corner, mul(u, t)), add(corner, mul(v, t)), center])
}

/// Point of the closed segment a-b nearest to `point`.
fn closest_point_on_segment(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let (p, a, b) = (point(&args[0])?, point(&args[1])?, point(&args[2])?);
    let ab = sub(b, a);
    let len2 = dot(ab, ab);
    if len2 == 0.0 { return out_point(a); }
    let t = (dot(sub(p, a), ab) / len2).clamp(0.0, 1.0);
    out_point(add(a, mul(ab, t)))
}

/// DXF polyline bulge (tan of a quarter of the included angle, positive for a
/// counter-clockwise arc) to
/// `[cx, cy, radius, start_angle_rad, sweep_rad, arc_length]`.
fn bulge_to_arc(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let start = point(&args[0])?;
    let end = point(&args[1])?;
    let bulge = number(&args[2])?;
    let chord = sub(end, start);
    if bulge == 0.0 || norm(chord) == 0.0 { return Err("DOMAIN"); }
    let mid = mul(add(start, end), 0.5);
    let center = add(mid, mul(perp(chord), (1.0 - bulge * bulge) / (4.0 * bulge)));
    let radius = norm(sub(start, center));
    let sweep = 4.0 * bulge.atan();
    let start_angle = (start[1] - center[1]).atan2(start[0] - center[0]);
    out_numbers(&[center[0], center[1], radius, start_angle, sweep, radius * sweep.abs()])
}

// ---------------------------------------------------------------- transforms

fn map_points(v: &Value, f: impl Fn(P) -> P) -> Result<Value, &'static str> {
    let ps = points(v)?;
    let mapped: Vec<P> = ps.into_iter().map(f).collect();
    out_points(&mapped)
}

fn rotate_points(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let angle = number(&args[1])?;
    let o = point(&args[2])?;
    let (s, c) = angle.sin_cos();
    map_points(&args[0], |p| {
        let d = sub(p, o);
        add(o, [d[0] * c - d[1] * s, d[0] * s + d[1] * c])
    })
}

fn scale_points(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let k = number(&args[1])?;
    if k == 0.0 { return Err("DOMAIN"); }
    let o = point(&args[2])?;
    map_points(&args[0], |p| add(o, mul(sub(p, o), k)))
}

fn mirror_points(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let a = point(&args[1])?;
    let u = unit(sub(point(&args[2])?, a))?;
    map_points(&args[0], |p| {
        let d = sub(p, a);
        let along = mul(u, dot(d, u));
        add(a, sub(mul(along, 2.0), d))
    })
}

fn translate_points(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let offset = point(&args[1])?;
    map_points(&args[0], |p| add(p, offset))
}

// ---------------------------------------------------------------- patterns

/// `count` points evenly spaced counter-clockwise on a circle, the first at
/// `start_angle_rad`.
fn bolt_circle(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 4)?;
    let c = point(&args[0])?;
    let r = positive(&args[1])?;
    let n = count(&args[2])?;
    let start = number(&args[3])?;
    let step = std::f64::consts::TAU / n as f64;
    let ps: Vec<P> = (0..n)
        .map(|i| {
            let t = start + step * i as f64;
            add(c, [r * t.cos(), r * t.sin()])
        })
        .collect();
    out_points(&ps)
}

/// `nx` by `ny` points from `origin` with `spacing = [dx, dy]`, row by row
/// (x varies fastest).
fn grid_points(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 4)?;
    let o = point(&args[0])?;
    let nx = count(&args[1])?;
    let ny = count(&args[2])?;
    let step = point(&args[3])?;
    if nx.saturating_mul(ny) > MAX_POINTS { return Err("LIMIT"); }
    let mut ps = Vec::with_capacity(nx * ny);
    for j in 0..ny {
        for i in 0..nx {
            ps.push(add(o, [step[0] * i as f64, step[1] * j as f64]));
        }
    }
    out_points(&ps)
}

/// Convex hull, counter-clockwise from the lowest-x (then lowest-y) point,
/// without collinear boundary points.
fn convex_hull(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 1)?;
    let mut ps = points(&args[0])?;
    if ps.is_empty() { return Err("SHAPE"); }
    ps.sort_by(|a, b| a[0].total_cmp(&b[0]).then(a[1].total_cmp(&b[1])));
    ps.dedup();
    if ps.len() < 3 { return out_points(&ps); }
    // v2.5: the turn is decided exactly (a float sign dropped a true hull vertex
    // one ulp off a line).
    let turn = |o: P, a: P, b: P| crate::geometry_v2::orient2d(o, a, b) as f64;
    let mut hull: Vec<P> = Vec::with_capacity(ps.len() * 2);
    for &p in &ps {
        while hull.len() >= 2 && turn(hull[hull.len() - 2], hull[hull.len() - 1], p) <= 0.0 { hull.pop(); }
        hull.push(p);
    }
    let lower = hull.len() + 1;
    for &p in ps.iter().rev().skip(1) {
        while hull.len() >= lower && turn(hull[hull.len() - 2], hull[hull.len() - 1], p) <= 0.0 { hull.pop(); }
        hull.push(p);
    }
    hull.pop();
    out_points(&hull)
}

/// Angle a-vertex-b in radians, from 0 to pi.
fn vertex_angle(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let (a, v, b) = (point(&args[0])?, point(&args[1])?, point(&args[2])?);
    let u = sub(a, v);
    let w = sub(b, v);
    if norm(u) == 0.0 || norm(w) == 0.0 { return Err("DOMAIN"); }
    Ok(json!(cross(u, w).abs().atan2(dot(u, w))))
}

// ---------------------------------------------------------------- arcs
//
// An arc is `[cx, cy, radius, start_angle_rad, sweep_rad]`, the first five
// values `geo.bulge_to_arc` returns. A positive sweep runs counter-clockwise;
// `0 < |sweep| <= 2 pi`.

use std::f64::consts::TAU;

/// Angular tolerance for "this point lies within the arc's span".
const ANGLE_EPS: f64 = 1e-10;

#[derive(Clone, Copy)]
struct Arc {
    c: P,
    r: f64,
    start: f64,
    sweep: f64,
}

impl Arc {
    fn at(&self, angle: f64) -> P {
        add(self.c, [self.r * angle.cos(), self.r * angle.sin()])
    }

    fn start_point(&self) -> P { self.at(self.start) }
    fn end_point(&self) -> P { self.at(self.start + self.sweep) }

    /// Whether the direction `angle` (radians, from the centre) is inside the span.
    fn spans(&self, angle: f64) -> bool {
        let delta = if self.sweep > 0.0 {
            (angle - self.start).rem_euclid(TAU)
        } else {
            (self.start - angle).rem_euclid(TAU)
        };
        delta <= self.sweep.abs() + ANGLE_EPS || delta >= TAU - ANGLE_EPS
    }

    fn spans_point(&self, p: P) -> bool {
        self.spans((p[1] - self.c[1]).atan2(p[0] - self.c[0]))
    }
}

fn arc(v: &Value) -> Result<Arc, &'static str> {
    let a = v.as_array().ok_or("TYPE")?;
    if a.len() != 5 { return Err("SHAPE"); }
    let c = [number(&a[0])?, number(&a[1])?];
    let r = number(&a[2])?;
    let start = number(&a[3])?;
    let sweep = number(&a[4])?;
    if r <= 0.0 || sweep == 0.0 || sweep.abs() > TAU * (1.0 + EPS) { return Err("DOMAIN"); }
    Ok(Arc { c, r, start, sweep })
}

fn arc_value(a: &Arc) -> Result<Value, &'static str> {
    out_numbers(&[a.c[0], a.c[1], a.r, a.start, a.sweep])
}

/// Points shared by a closed segment and an arc span.
fn segment_arc_intersection(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let (s, e) = (point(&args[0])?, point(&args[1])?);
    let a = arc(&args[2])?;
    let d = sub(e, s);
    let len2 = dot(d, d);
    let tol = 1e-12;
    let hits: Vec<P> = line_circle_points(s, e, a.c, a.r)?
        .into_iter()
        .filter(|&p| {
            let t = dot(sub(p, s), d) / len2;
            (-tol..=1.0 + tol).contains(&t) && a.spans_point(p)
        })
        .collect();
    out_points(&hits)
}

/// Points shared by two arc spans; `DOMAIN` when both lie on one circle.
fn arc_arc_intersection(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let (a, b) = (arc(&args[0])?, arc(&args[1])?);
    let hits: Vec<P> = circle_circle_points(a.c, a.r, b.c, b.r)?
        .into_iter()
        .filter(|&p| a.spans_point(p) && b.spans_point(p))
        .collect();
    out_points(&hits)
}

/// Arc from `start` through `mid` to `end`, as
/// `[cx, cy, radius, start_angle_rad, sweep_rad]`.
fn arc_from_3_points(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let (s, m, e) = (point(&args[0])?, point(&args[1])?, point(&args[2])?);
    let (c, r) = circumcircle(s, m, e)?;
    let ts = (s[1] - c[1]).atan2(s[0] - c[0]);
    let te = (e[1] - c[1]).atan2(e[0] - c[0]);
    let sweep = if cross(sub(m, s), sub(e, s)) > 0.0 {
        (te - ts).rem_euclid(TAU)
    } else {
        -(ts - te).rem_euclid(TAU)
    };
    arc_value(&Arc { c, r, start: ts, sweep })
}

/// `[start_point, end_point, mid_point]` of an arc.
fn arc_endpoints(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 1)?;
    let a = arc(&args[0])?;
    out_points(&[a.start_point(), a.end_point(), a.at(a.start + a.sweep / 2.0)])
}

/// Shortest distance from a point to an arc span.
fn point_arc_distance(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let p = point(&args[0])?;
    let a = arc(&args[1])?;
    let v = sub(p, a.c);
    let d = norm(v);
    let dist = if d == 0.0 {
        a.r
    } else if a.spans(v[1].atan2(v[0])) {
        (d - a.r).abs()
    } else {
        norm(sub(p, a.start_point())).min(norm(sub(p, a.end_point())))
    };
    out_numbers(&[dist]).map(|v| v[0].clone())
}

// ---------------------------------------------------------------- chamfer and offsets

/// Chamfer of a corner: the points `dist_a` along corner->toward_a and
/// `dist_b` along corner->toward_b.
fn chamfer(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 5)?;
    let corner = point(&args[0])?;
    let u = unit(sub(point(&args[1])?, corner))?;
    let v = unit(sub(point(&args[2])?, corner))?;
    let (da, db) = (positive(&args[3])?, positive(&args[4])?);
    if cross(u, v).abs() <= 1e-12 { return Err("DOMAIN"); }
    out_points(&[add(corner, mul(u, da)), add(corner, mul(v, db))])
}

/// Intersection of the line through `p` along `e1` and the line through `q`
/// along `e2`; `None` when they are parallel.
fn line_meet(p: P, e1: P, q: P, e2: P) -> Option<P> {
    let denom = cross(e1, e2);
    if denom.abs() <= 1e-12 * norm(e1) * norm(e2) { return None; }
    let t = cross(sub(q, p), e2) / denom;
    Some(add(p, mul(e1, t)))
}

/// Offset vertices with mitred joins. `normal(i)` is the unit offset normal of
/// edge i (from vertex i to i + 1); `closed` wraps the first and last edges.
fn mitre(pts: &[P], d: f64, closed: bool, normal: impl Fn(usize) -> P) -> Vec<P> {
    let n = pts.len();
    let edges = if closed { n } else { n - 1 };
    let dir = |i: usize| sub(pts[(i + 1) % n], pts[i]);
    (0..n)
        .map(|i| {
            if !closed && i == 0 { return add(pts[0], mul(normal(0), d)); }
            if !closed && i == n - 1 { return add(pts[i], mul(normal(edges - 1), d)); }
            let prev = (i + edges - 1) % edges;
            let (n1, n2) = (normal(prev), normal(i));
            let q1 = add(pts[prev], mul(n1, d));
            let q2 = add(pts[i], mul(n2, d));
            line_meet(q1, dir(prev), q2, dir(i)).unwrap_or(q2)
        })
        .collect()
}

fn distinct_vertices(v: &Value, closed: bool) -> Result<Vec<P>, &'static str> {
    let mut pts = points(v)?;
    if closed && pts.len() > 1 && pts.first() == pts.last() { pts.pop(); }
    let min = if closed { 3 } else { 2 };
    if pts.len() < min { return Err("SHAPE"); }
    let edges = if closed { pts.len() } else { pts.len() - 1 };
    for i in 0..edges {
        if sub(pts[(i + 1) % pts.len()], pts[i]) == [0.0, 0.0] { return Err("DOMAIN"); }
    }
    Ok(pts)
}

/// An offset collapsed when some edge now points against its original
/// direction (or vanished).
fn edges_reversed(orig: &[P], out: &[P], closed: bool) -> bool {
    let n = orig.len();
    let edges = if closed { n } else { n - 1 };
    (0..edges).any(|i| {
        let j = (i + 1) % n;
        dot(sub(out[j], out[i]), sub(orig[j], orig[i])) <= 0.0
    })
}

fn signed_area(pts: &[P]) -> f64 {
    let n = pts.len();
    (0..n).map(|i| cross(pts[i], pts[(i + 1) % n])).sum::<f64>() / 2.0
}

/// Closed polygon offset with mitred corners: a positive distance grows the
/// polygon, a negative one shrinks it, whatever the winding. `DOMAIN` when an
/// edge collapses or turns back (the offset passed through itself).
/// Self-intersections between non-adjacent edges of a deep inward offset of a
/// concave polygon are not detected.
fn offset_polygon(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let pts = distinct_vertices(&args[0], true)?;
    let d = number(&args[1])?;
    let area = signed_area(&pts);
    if area == 0.0 { return Err("DOMAIN"); }
    let s = area.signum();
    let n = pts.len();
    // Outward normal: right of travel for a counter-clockwise polygon.
    let normal = |i: usize| {
        let e = sub(pts[(i + 1) % n], pts[i]);
        mul([e[1], -e[0]], s / norm(e))
    };
    let out = mitre(&pts, d, true, normal);
    let new_area = signed_area(&out);
    if new_area.signum() != s || new_area == 0.0 || edges_reversed(&pts, &out, true) {
        return Err("DOMAIN");
    }
    out_points(&out)
}

/// Open polyline offset with mitred joins; a positive distance moves it to the
/// left of the direction of travel. `DOMAIN` when a segment collapses or turns
/// back.
fn offset_polyline(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let pts = distinct_vertices(&args[0], false)?;
    let d = number(&args[1])?;
    let normal = |i: usize| {
        let e = sub(pts[i + 1], pts[i]);
        mul(perp(e), 1.0 / norm(e))
    };
    let out = mitre(&pts, d, false, normal);
    if edges_reversed(&pts, &out, false) { return Err("DOMAIN"); }
    out_points(&out)
}

// ---------------------------------------------------------------- bulge polylines

/// DXF LWPOLYLINE vertices `[x, y, bulge]` (`[x, y]` means bulge 0). The bulge
/// of vertex i shapes the segment from vertex i to vertex i + 1.
fn bulge_vertices(v: &Value) -> Result<Vec<(P, f64)>, &'static str> {
    let a = v.as_array().ok_or("TYPE")?;
    if a.len() > MAX_POINTS { return Err("LIMIT"); }
    if a.len() < 2 { return Err("SHAPE"); }
    a.iter()
        .map(|vx| {
            let t = vx.as_array().ok_or("TYPE")?;
            match t.len() {
                2 => Ok(([number(&t[0])?, number(&t[1])?], 0.0)),
                3 => Ok(([number(&t[0])?, number(&t[1])?], number(&t[2])?)),
                _ => Err("SHAPE"),
            }
        })
        .collect()
}

/// Length and signed area contribution (relative to the chord) of one segment.
fn bulge_segment(p: P, q: P, bulge: f64) -> (f64, f64) {
    let chord = norm(sub(q, p));
    if bulge == 0.0 || chord == 0.0 { return (chord, 0.0); }
    let theta = 4.0 * bulge.atan();
    let r = chord / (2.0 * (theta.abs() / 2.0).sin());
    (r * theta.abs(), r * r / 2.0 * (theta - theta.sin()))
}

fn bulge_polyline_length(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let vs = bulge_vertices(&args[0])?;
    let closed = args[1].as_bool().ok_or("TYPE")?;
    let n = vs.len();
    let segments = if closed { n } else { n - 1 };
    let total: f64 = (0..segments).map(|i| bulge_segment(vs[i].0, vs[(i + 1) % n].0, vs[i].1).0).sum();
    out_numbers(&[total]).map(|v| v[0].clone())
}

/// Enclosed area of a closed bulge polyline (absolute value).
fn bulge_polyline_area(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 1)?;
    let vs = bulge_vertices(&args[0])?;
    let n = vs.len();
    let mut signed = 0.0;
    for i in 0..n {
        let (p, b) = vs[i];
        let q = vs[(i + 1) % n].0;
        signed += cross(p, q) / 2.0 + bulge_segment(p, q, b).1;
    }
    out_numbers(&[signed.abs()]).map(|v| v[0].clone())
}

// ---------------------------------------------------------------- distances

fn segment_point_distance(p: P, a: P, b: P) -> f64 {
    let ab = sub(b, a);
    let len2 = dot(ab, ab);
    let t = if len2 == 0.0 { 0.0 } else { (dot(sub(p, a), ab) / len2).clamp(0.0, 1.0) };
    norm(sub(p, add(a, mul(ab, t))))
}

fn point_segment_distance(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let d = segment_point_distance(point(&args[0])?, point(&args[1])?, point(&args[2])?);
    out_numbers(&[d]).map(|v| v[0].clone())
}

/// Shortest distance between two closed segments (0 when they touch).
fn segment_distance(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 4)?;
    let (a1, a2, b1, b2) = (point(&args[0])?, point(&args[1])?, point(&args[2])?, point(&args[3])?);
    let r = sub(a2, a1);
    let s = sub(b2, b1);
    let denom = cross(r, s);
    if denom != 0.0 {
        let qp = sub(b1, a1);
        let t = cross(qp, s) / denom;
        let u = cross(qp, r) / denom;
        if (0.0..=1.0).contains(&t) && (0.0..=1.0).contains(&u) { return Ok(json!(0.0)); }
    }
    let d = segment_point_distance(a1, b1, b2)
        .min(segment_point_distance(a2, b1, b2))
        .min(segment_point_distance(b1, a1, a2))
        .min(segment_point_distance(b2, a1, a2));
    out_numbers(&[d]).map(|v| v[0].clone())
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::f64::consts::{FRAC_PI_2, PI};

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("op is dispatched")
    }

    fn close(v: &Value, expected: &[f64]) {
        let got: Vec<f64> = flatten(v);
        assert_eq!(got.len(), expected.len(), "{v} vs {expected:?}");
        for (g, e) in got.iter().zip(expected) {
            assert!((g - e).abs() <= 1e-9 * e.abs().max(1.0), "{v} vs {expected:?}");
        }
    }

    fn flatten(v: &Value) -> Vec<f64> {
        match v {
            Value::Array(a) => a.iter().flat_map(flatten).collect(),
            other => vec![other.as_f64().unwrap()],
        }
    }

    #[test]
    fn every_listed_operation_dispatches() {
        for op in OPS {
            assert!(execute(op, &[]).is_some(), "{op}");
        }
        assert!(execute("geo.circle_area", &[]).is_none());
    }

    #[test]
    fn line_and_segment_intersections() {
        close(&run("geo.line_intersection", json!([[0, 0], [2, 2], [0, 2], [2, 0]])).unwrap(), &[1.0, 1.0]);
        assert_eq!(run("geo.line_intersection", json!([[0, 0], [1, 0], [0, 1], [1, 1]])), Err("DOMAIN"));
        close(&run("geo.segment_intersection", json!([[0, 0], [2, 2], [0, 2], [2, 0]])).unwrap(), &[1.0, 1.0]);
        assert_eq!(run("geo.segment_intersection", json!([[0, 0], [1, 1], [3, 0], [2, 1]])).unwrap(), json!([]));
        close(&run("geo.segment_intersection", json!([[0, 0], [4, 0], [2, 0], [6, 0]])).unwrap(), &[2.0, 0.0, 4.0, 0.0]);
        close(&run("geo.segment_intersection", json!([[0, 0], [2, 0], [2, 0], [3, 0]])).unwrap(), &[2.0, 0.0]);
        close(&run("geo.segment_intersection", json!([[0, 0], [2, 0], [2, 0], [2, 5]])).unwrap(), &[2.0, 0.0]);
    }

    #[test]
    fn circle_intersections() {
        close(&run("geo.line_circle_intersection", json!([[-5, 0], [5, 0], [0, 0], 2])).unwrap(), &[-2.0, 0.0, 2.0, 0.0]);
        close(&run("geo.line_circle_intersection", json!([[-5, 2], [5, 2], [0, 0], 2])).unwrap(), &[0.0, 2.0]);
        assert_eq!(run("geo.line_circle_intersection", json!([[-5, 3], [5, 3], [0, 0], 2])).unwrap(), json!([]));
        close(&run("geo.circle_circle_intersection", json!([[0, 0], 5, [8, 0], 5])).unwrap(), &[4.0, 3.0, 4.0, -3.0]);
        close(&run("geo.circle_circle_intersection", json!([[0, 0], 2, [4, 0], 2])).unwrap(), &[2.0, 0.0]);
        assert_eq!(run("geo.circle_circle_intersection", json!([[0, 0], 1, [5, 0], 1])).unwrap(), json!([]));
        assert_eq!(run("geo.circle_circle_intersection", json!([[1, 1], 2, [1, 1], 2])), Err("DOMAIN"));
    }

    #[test]
    fn construction() {
        close(&run("geo.circle_from_3_points", json!([[1, 0], [0, 1], [-1, 0]])).unwrap(), &[0.0, 0.0, 1.0]);
        assert_eq!(run("geo.circle_from_3_points", json!([[0, 0], [1, 1], [2, 2]])), Err("DOMAIN"));
        let s = 0.5 * 3f64.sqrt();
        close(&run("geo.tangent_points", json!([[2, 0], [0, 0], 1])).unwrap(), &[0.5, s, 0.5, -s]);
        assert_eq!(run("geo.tangent_points", json!([[0.5, 0], [0, 0], 1])).unwrap(), json!([]));
        close(&run("geo.fillet", json!([[0, 0], [10, 0], [0, 10], 2])).unwrap(), &[2.0, 0.0, 0.0, 2.0, 2.0, 2.0]);
        assert_eq!(run("geo.fillet", json!([[0, 0], [1, 0], [2, 0], 1])), Err("DOMAIN"));
        close(&run("geo.closest_point_on_segment", json!([[1, 5], [0, 0], [4, 0]])).unwrap(), &[1.0, 0.0]);
        close(&run("geo.closest_point_on_segment", json!([[9, 5], [0, 0], [4, 0]])).unwrap(), &[4.0, 0.0]);
        close(&run("geo.vertex_angle", json!([[1, 0], [0, 0], [0, 3]])).unwrap(), &[FRAC_PI_2]);
    }

    #[test]
    fn dxf_bulge() {
        // Half circle, counter-clockwise from (0,0) to (2,0): centre (1,0), below the chord.
        close(&run("geo.bulge_to_arc", json!([[0, 0], [2, 0], 1])).unwrap(), &[1.0, 0.0, 1.0, PI, PI, PI]);
        // Quarter circle: bulge tan(pi/8), from (1,0) to (0,1) around the origin.
        let b = (PI / 8.0).tan();
        close(&run("geo.bulge_to_arc", json!([[1, 0], [0, 1], b])).unwrap(), &[0.0, 0.0, 1.0, 0.0, FRAC_PI_2, FRAC_PI_2]);
        assert_eq!(run("geo.bulge_to_arc", json!([[0, 0], [2, 0], 0])), Err("DOMAIN"));
    }

    #[test]
    fn transforms_and_patterns() {
        close(&run("geo.rotate_points", json!([[[2, 1]], FRAC_PI_2, [1, 1]])).unwrap(), &[1.0, 2.0]);
        close(&run("geo.scale_points", json!([[[3, 1]], 2, [1, 1]])).unwrap(), &[5.0, 1.0]);
        close(&run("geo.mirror_points", json!([[[2, 0]], [0, 0], [1, 1]])).unwrap(), &[0.0, 2.0]);
        close(&run("geo.translate_points", json!([[[1, 1], [2, 3]], [10, -1]])).unwrap(), &[11.0, 0.0, 12.0, 2.0]);
        close(&run("geo.bolt_circle", json!([[0, 0], 10, 4, 0])).unwrap(), &[10.0, 0.0, 0.0, 10.0, -10.0, 0.0, 0.0, -10.0]);
        close(&run("geo.grid_points", json!([[0, 0], 2, 2, [5, 3]])).unwrap(), &[0.0, 0.0, 5.0, 0.0, 0.0, 3.0, 5.0, 3.0]);
        close(
            &run("geo.convex_hull", json!([[[0, 0], [2, 0], [1, 1], [2, 2], [0, 2], [1, 0]]])).unwrap(),
            &[0.0, 0.0, 2.0, 0.0, 2.0, 2.0, 0.0, 2.0],
        );
        assert_eq!(run("geo.bolt_circle", json!([[0, 0], 10, 2.5, 0])), Err("TYPE"));
        assert_eq!(run("geo.grid_points", json!([[0, 0], 1000, 1000, [1, 1]])), Err("LIMIT"));
    }

    #[test]
    fn arcs() {
        let s3 = 0.5 * 3f64.sqrt();
        let quarter = json!([0, 0, 1, 0, FRAC_PI_2]);
        close(&run("geo.segment_arc_intersection", json!([[-2, 0.5], [2, 0.5], quarter])).unwrap(), &[s3, 0.5]);
        assert_eq!(run("geo.segment_arc_intersection", json!([[-2, -0.5], [2, -0.5], quarter])).unwrap(), json!([]));
        close(
            &run("geo.arc_arc_intersection", json!([[0, 0, 1, 0, PI], [1, 0, 1, 0, PI]])).unwrap(),
            &[0.5, s3],
        );
        assert_eq!(run("geo.arc_arc_intersection", json!([[0, 0, 1, 0, PI], [0, 0, 1, 1, 1]])), Err("DOMAIN"));
        close(&run("geo.arc_from_3_points", json!([[1, 0], [0, 1], [-1, 0]])).unwrap(), &[0.0, 0.0, 1.0, 0.0, PI]);
        close(&run("geo.arc_from_3_points", json!([[-1, 0], [0, 1], [1, 0]])).unwrap(), &[0.0, 0.0, 1.0, PI, -PI]);
        close(&run("geo.arc_endpoints", json!([[0, 0, 1, 0, PI]])).unwrap(), &[1.0, 0.0, -1.0, 0.0, 0.0, 1.0]);
        close(&run("geo.point_arc_distance", json!([[0, 3], [0, 0, 1, 0, PI]])).unwrap(), &[2.0]);
        close(&run("geo.point_arc_distance", json!([[0, -3], [0, 0, 1, 0, PI]])).unwrap(), &[10f64.sqrt()]);
        assert_eq!(run("geo.arc_endpoints", json!([[0, 0, -1, 0, 1]])), Err("DOMAIN"));
        assert_eq!(run("geo.arc_endpoints", json!([[0, 0, 1, 0, 0]])), Err("DOMAIN"));
    }

    #[test]
    fn chamfer_and_offsets() {
        close(&run("geo.chamfer", json!([[0, 0], [10, 0], [0, 10], 2, 3])).unwrap(), &[2.0, 0.0, 0.0, 3.0]);
        let square = json!([[0, 0], [2, 0], [2, 2], [0, 2]]);
        close(&run("geo.offset_polygon", json!([square, 1])).unwrap(), &[-1.0, -1.0, 3.0, -1.0, 3.0, 3.0, -1.0, 3.0]);
        close(&run("geo.offset_polygon", json!([square, -0.5])).unwrap(), &[0.5, 0.5, 1.5, 0.5, 1.5, 1.5, 0.5, 1.5]);
        let clockwise = json!([[0, 2], [2, 2], [2, 0], [0, 0]]);
        close(&run("geo.offset_polygon", json!([clockwise, 1])).unwrap(), &[-1.0, 3.0, 3.0, 3.0, 3.0, -1.0, -1.0, -1.0]);
        assert_eq!(run("geo.offset_polygon", json!([square, -1.5])), Err("DOMAIN"));
        close(&run("geo.offset_polyline", json!([[[0, 0], [2, 0], [2, 2]], 1])).unwrap(), &[0.0, 1.0, 1.0, 1.0, 1.0, 2.0]);
        assert_eq!(run("geo.offset_polyline", json!([[[0, 0], [0, 0]], 1])), Err("DOMAIN"));
    }

    #[test]
    fn bulge_polylines_and_distances() {
        close(&run("geo.bulge_polyline_length", json!([[[0, 0, 1], [2, 0]], false])).unwrap(), &[PI]);
        close(&run("geo.bulge_polyline_length", json!([[[0, 0, 1], [2, 0, 1]], true])).unwrap(), &[2.0 * PI]);
        close(&run("geo.bulge_polyline_area", json!([[[0, 0, 1], [2, 0, 1]]])).unwrap(), &[PI]);
        close(&run("geo.bulge_polyline_area", json!([[[0, 0, 1], [2, 0], [2, 2], [0, 2]]])).unwrap(), &[4.0 + PI / 2.0]);
        close(&run("geo.bulge_polyline_area", json!([[[0, 0], [2, 0], [2, 2], [0, 2]]])).unwrap(), &[4.0]);
        close(&run("geo.point_segment_distance", json!([[1, 5], [0, 0], [4, 0]])).unwrap(), &[5.0]);
        close(&run("geo.segment_distance", json!([[0, 0], [4, 0], [0, 3], [4, 3]])).unwrap(), &[3.0]);
        close(&run("geo.segment_distance", json!([[0, 0], [2, 2], [0, 2], [2, 0]])).unwrap(), &[0.0]);
    }

    #[test]
    fn errors_are_compact_codes() {
        assert_eq!(run("geo.line_intersection", json!([[0, 0], [1, 1]])), Err("ARG"));
        assert_eq!(run("geo.line_intersection", json!([[0, 0, 0], [1, 1], [0, 1], [1, 0]])), Err("SHAPE"));
        assert_eq!(run("geo.line_intersection", json!([[0, "x"], [1, 1], [0, 1], [1, 0]])), Err("TYPE"));
        assert_eq!(run("geo.line_circle_intersection", json!([[0, 0], [1, 0], [0, 0], -1])), Err("DOMAIN"));
    }

    const OPS: &[&str] = &[
        "geo.line_intersection",
        "geo.segment_intersection",
        "geo.line_circle_intersection",
        "geo.circle_circle_intersection",
        "geo.circle_from_3_points",
        "geo.tangent_points",
        "geo.fillet",
        "geo.closest_point_on_segment",
        "geo.bulge_to_arc",
        "geo.rotate_points",
        "geo.scale_points",
        "geo.mirror_points",
        "geo.translate_points",
        "geo.bolt_circle",
        "geo.grid_points",
        "geo.convex_hull",
        "geo.vertex_angle",
        "geo.segment_arc_intersection",
        "geo.arc_arc_intersection",
        "geo.arc_from_3_points",
        "geo.arc_endpoints",
        "geo.point_arc_distance",
        "geo.chamfer",
        "geo.offset_polygon",
        "geo.offset_polyline",
        "geo.bulge_polyline_length",
        "geo.bulge_polyline_area",
        "geo.point_segment_distance",
        "geo.segment_distance",
    ];
}
