//! v1.5 3D CAD basics (CAD month, week 4).
//!
//! Points and vectors are `[x, y, z]`. A plane is `[nx, ny, nz, d]`, the set of
//! points with `n . p = d`; inputs need not have a unit normal, outputs always
//! do. Angles are radians; rotation follows the right-hand rule about the axis
//! direction.
//!
//! A triangle mesh is a vertex list and a face list of `[i, j, k]` indices,
//! counter-clockwise seen from outside. Mass properties assume unit density.
//!
//! Errors: `ARG`, `TYPE`, `NONFINITE`, `SHAPE`, `LIMIT` as elsewhere; `DOMAIN`
//! for degenerate input (collinear points, zero normal or axis, parallel line
//! and plane, parallel planes, a face index outside the vertex list).

use serde_json::{json, Value};

use crate::cad_v15::MAX_POINTS;

const EPS: f64 = 1e-12;

type V = [f64; 3];

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "geo.plane_from_3_points" => plane_from_3_points(args),
        "geo.point_plane_distance" => point_plane_distance(args),
        "geo.project_point_plane" => project_point_plane(args),
        "geo.line_plane_intersection" => line_plane_intersection(args),
        "geo.plane_plane_intersection" => plane_plane_intersection(args),
        "geo.segment_distance3d" => segment_distance3d(args),
        "geo.rotate_points3d" => rotate_points3d(args),
        "geo.mesh_properties" => mesh_properties(args),
        _ => return None,
    };
    Some(result)
}

// ---------------------------------------------------------------- helpers

fn need(args: &[Value], n: usize) -> Result<(), &'static str> {
    if args.len() == n { Ok(()) } else { Err("ARG") }
}

fn number(v: &Value) -> Result<f64, &'static str> {
    let x = v.as_f64().ok_or("TYPE")?;
    if x.is_finite() { Ok(x) } else { Err("NONFINITE") }
}

fn vec3(v: &Value) -> Result<V, &'static str> {
    let a = v.as_array().ok_or("TYPE")?;
    if a.len() != 3 {
        return Err("SHAPE");
    }
    Ok([number(&a[0])?, number(&a[1])?, number(&a[2])?])
}

fn vec3s(v: &Value) -> Result<Vec<V>, &'static str> {
    let a = v.as_array().ok_or("TYPE")?;
    if a.len() > MAX_POINTS {
        return Err("LIMIT");
    }
    a.iter().map(vec3).collect()
}

fn add(a: V, b: V) -> V { [a[0] + b[0], a[1] + b[1], a[2] + b[2]] }
fn sub(a: V, b: V) -> V { [a[0] - b[0], a[1] - b[1], a[2] - b[2]] }
fn mul(a: V, s: f64) -> V { [a[0] * s, a[1] * s, a[2] * s] }
fn dot(a: V, b: V) -> f64 { a[0] * b[0] + a[1] * b[1] + a[2] * b[2] }
fn cross(a: V, b: V) -> V {
    [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
}
fn norm(a: V) -> f64 { dot(a, a).sqrt() }

fn out(x: f64) -> Result<Value, &'static str> {
    if x.is_finite() { Ok(json!(x)) } else { Err("NONFINITE") }
}

fn out_v(p: V) -> Result<Value, &'static str> {
    if p.iter().all(|x| x.is_finite()) { Ok(json!(p)) } else { Err("NONFINITE") }
}

/// A plane with its normal scaled to unit length.
fn plane(v: &Value) -> Result<(V, f64), &'static str> {
    let a = v.as_array().ok_or("TYPE")?;
    if a.len() != 4 {
        return Err("SHAPE");
    }
    let n = [number(&a[0])?, number(&a[1])?, number(&a[2])?];
    let d = number(&a[3])?;
    let len = norm(n);
    if len == 0.0 || !len.is_finite() {
        return Err("DOMAIN");
    }
    Ok((mul(n, 1.0 / len), d / len))
}

fn plane_value(n: V, d: f64) -> Result<Value, &'static str> {
    let p = [n[0], n[1], n[2], d];
    if p.iter().all(|x| x.is_finite()) { Ok(json!(p)) } else { Err("NONFINITE") }
}

// ---------------------------------------------------------------- planes

/// Plane through three points; the normal follows p1 -> p2 -> p3
/// counter-clockwise (right-hand rule).
fn plane_from_3_points(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let (p1, p2, p3) = (vec3(&args[0])?, vec3(&args[1])?, vec3(&args[2])?);
    let (a, b) = (sub(p2, p1), sub(p3, p1));
    let n = cross(a, b);
    let len = norm(n);
    if len <= EPS * norm(a) * norm(b) || len == 0.0 {
        return Err("DOMAIN");
    }
    let n = mul(n, 1.0 / len);
    plane_value(n, dot(n, p1))
}

/// Signed distance, positive on the side the normal points to.
fn point_plane_distance(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let p = vec3(&args[0])?;
    let (n, d) = plane(&args[1])?;
    out(dot(n, p) - d)
}

fn project_point_plane(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let p = vec3(&args[0])?;
    let (n, d) = plane(&args[1])?;
    out_v(sub(p, mul(n, dot(n, p) - d)))
}

/// Intersection of the infinite line through two points with a plane.
fn line_plane_intersection(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let (a, b) = (vec3(&args[0])?, vec3(&args[1])?);
    let (n, d) = plane(&args[2])?;
    let u = sub(b, a);
    let len = norm(u);
    let denom = dot(n, u);
    if len == 0.0 || denom.abs() <= EPS * len {
        return Err("DOMAIN");
    }
    out_v(add(a, mul(u, (d - dot(n, a)) / denom)))
}

/// Line of two planes as `[point, unit_direction]`; the point is the one on the
/// line nearest the origin and the direction is n1 x n2.
fn plane_plane_intersection(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let (n1, d1) = plane(&args[0])?;
    let (n2, d2) = plane(&args[1])?;
    let u = cross(n1, n2);
    let uu = dot(u, u);
    if uu.sqrt() <= 1e-12 {
        return Err("DOMAIN");
    }
    let p = mul(add(mul(cross(n2, u), d1), mul(cross(u, n1), d2)), 1.0 / uu);
    let dir = mul(u, 1.0 / uu.sqrt());
    if p.iter().chain(dir.iter()).all(|x| x.is_finite()) {
        Ok(json!([p, dir]))
    } else {
        Err("NONFINITE")
    }
}

// ---------------------------------------------------------------- segments

/// Closest points of two closed segments (Ericson, Real-Time Collision
/// Detection, 5.1.9), including segments of zero length.
fn closest_segments(p1: V, q1: V, p2: V, q2: V) -> (V, V) {
    let (d1, d2, r) = (sub(q1, p1), sub(q2, p2), sub(p1, p2));
    let (a, e, f) = (dot(d1, d1), dot(d2, d2), dot(d2, r));
    let (s, t);
    if a <= EPS * EPS && e <= EPS * EPS {
        return (p1, p2);
    }
    if a <= EPS * EPS {
        s = 0.0;
        t = (f / e).clamp(0.0, 1.0);
    } else {
        let c = dot(d1, r);
        if e <= EPS * EPS {
            t = 0.0;
            s = (-c / a).clamp(0.0, 1.0);
        } else {
            let b = dot(d1, d2);
            let denom = a * e - b * b;
            let mut s0 = if denom > EPS * a * e { ((b * f - c * e) / denom).clamp(0.0, 1.0) } else { 0.0 };
            let mut t0 = (b * s0 + f) / e;
            if t0 < 0.0 {
                t0 = 0.0;
                s0 = (-c / a).clamp(0.0, 1.0);
            } else if t0 > 1.0 {
                t0 = 1.0;
                s0 = ((b - c) / a).clamp(0.0, 1.0);
            }
            s = s0;
            t = t0;
        }
    }
    (add(p1, mul(d1, s)), add(p2, mul(d2, t)))
}

fn segment_distance3d(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 4)?;
    let (a1, a2, b1, b2) = (vec3(&args[0])?, vec3(&args[1])?, vec3(&args[2])?, vec3(&args[3])?);
    let (pa, pb) = closest_segments(a1, a2, b1, b2);
    let dist = norm(sub(pa, pb));
    if !dist.is_finite() {
        return Err("NONFINITE");
    }
    Ok(json!({ "distance": dist, "point_a": pa, "point_b": pb }))
}

// ---------------------------------------------------------------- rotation

/// Rodrigues rotation of points about the axis through `axis_point` along
/// `axis_dir`, counter-clockwise looking against the axis direction.
fn rotate_points3d(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 4)?;
    let pts = vec3s(&args[0])?;
    let origin = vec3(&args[1])?;
    let axis = vec3(&args[2])?;
    let angle = number(&args[3])?;
    let len = norm(axis);
    if len == 0.0 {
        return Err("DOMAIN");
    }
    let k = mul(axis, 1.0 / len);
    let (s, c) = angle.sin_cos();
    let mut result = Vec::with_capacity(pts.len());
    for p in pts {
        let v = sub(p, origin);
        let rotated = add(add(mul(v, c), mul(cross(k, v), s)), mul(k, dot(k, v) * (1.0 - c)));
        let q = add(origin, rotated);
        if !q.iter().all(|x| x.is_finite()) {
            return Err("NONFINITE");
        }
        result.push(q);
    }
    Ok(json!(result))
}

// ---------------------------------------------------------------- meshes

fn faces(v: &Value, vertex_count: usize) -> Result<Vec<[usize; 3]>, &'static str> {
    let a = v.as_array().ok_or("TYPE")?;
    if a.len() > 2 * MAX_POINTS {
        return Err("LIMIT");
    }
    let mut out = Vec::with_capacity(a.len());
    for f in a {
        let idx = f.as_array().ok_or("TYPE")?;
        if idx.len() != 3 {
            return Err("SHAPE");
        }
        let mut tri = [0usize; 3];
        for (slot, i) in tri.iter_mut().zip(idx) {
            let n = i.as_u64().ok_or("TYPE")? as usize;
            if n >= vertex_count {
                return Err("DOMAIN");
            }
            *slot = n;
        }
        out.push(tri);
    }
    if out.is_empty() {
        return Err("SHAPE");
    }
    Ok(out)
}

/// True when every edge is used by exactly two faces in opposite directions.
fn closed_and_oriented(tris: &[[usize; 3]]) -> bool {
    let mut directed: Vec<(usize, usize)> = Vec::with_capacity(tris.len() * 3);
    for t in tris {
        for k in 0..3 {
            directed.push((t[k], t[(k + 1) % 3]));
        }
    }
    directed.sort_unstable();
    if directed.windows(2).any(|w| w[0] == w[1]) || directed.iter().any(|e| e.0 == e.1) {
        return false;
    }
    directed.iter().all(|&(a, b)| directed.binary_search(&(b, a)).is_ok())
}

/// Area, bounding box and, for a closed consistently oriented mesh, volume,
/// centroid and the inertia tensor about the centroid at unit density.
fn mesh_properties(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let verts = vec3s(&args[0])?;
    if verts.is_empty() {
        return Err("SHAPE");
    }
    let tris = faces(&args[1], verts.len())?;
    let mut lo = verts[0];
    let mut hi = verts[0];
    for v in &verts {
        for k in 0..3 {
            lo[k] = lo[k].min(v[k]);
            hi[k] = hi[k].max(v[k]);
        }
    }
    // Work relative to the box centre to keep the integrals well conditioned.
    let r = mul(add(lo, hi), 0.5);
    let mut area = 0.0;
    let mut volume = 0.0;
    let mut first = [0.0; 3];
    let mut cov = [[0.0; 3]; 3];
    for t in &tris {
        let (a, b, c) = (sub(verts[t[0]], r), sub(verts[t[1]], r), sub(verts[t[2]], r));
        area += 0.5 * norm(cross(sub(b, a), sub(c, a)));
        let det = dot(a, cross(b, c));
        volume += det / 6.0;
        for k in 0..3 {
            first[k] += det / 24.0 * (a[k] + b[k] + c[k]);
        }
        // Covariance of the tetrahedron (r, a, b, c): det * A C A^T with the
        // canonical C = [[2,1,1],[1,2,1],[1,1,2]] / 120.
        for i in 0..3 {
            for j in 0..3 {
                let s = a[i] * a[j] + b[i] * b[j] + c[i] * c[j];
                let sum_i = a[i] + b[i] + c[i];
                let sum_j = a[j] + b[j] + c[j];
                cov[i][j] += det / 120.0 * (s + sum_i * sum_j);
            }
        }
    }
    let closed = closed_and_oriented(&tris);
    let scale = norm(sub(hi, lo));
    let solid = closed && volume.abs() > EPS * scale.powi(3).max(f64::MIN_POSITIVE);
    let mut out = serde_json::Map::new();
    out.insert("triangles".into(), json!(tris.len()));
    out.insert("closed".into(), json!(closed));
    out.insert("area".into(), json!(area));
    out.insert("bbox_min".into(), json!(lo));
    out.insert("bbox_max".into(), json!(hi));
    if solid {
        let sign = volume.signum();
        let v = volume.abs();
        let c = [first[0] * sign / v, first[1] * sign / v, first[2] * sign / v];
        let mut cc = [[0.0; 3]; 3];
        for i in 0..3 {
            for j in 0..3 {
                cc[i][j] = sign * cov[i][j] - v * c[i] * c[j];
            }
        }
        let trace = cc[0][0] + cc[1][1] + cc[2][2];
        let mut inertia = [[0.0; 3]; 3];
        for i in 0..3 {
            for j in 0..3 {
                inertia[i][j] = if i == j { trace - cc[i][j] } else { -cc[i][j] };
            }
        }
        out.insert("volume".into(), json!(v));
        out.insert("centroid".into(), json!(add(c, r)));
        out.insert("inertia".into(), json!(inertia));
    } else {
        out.insert("volume".into(), Value::Null);
        out.insert("centroid".into(), Value::Null);
        out.insert("inertia".into(), Value::Null);
    }
    let value = Value::Object(out);
    if finite_tree(&value) { Ok(value) } else { Err("NONFINITE") }
}

fn finite_tree(v: &Value) -> bool {
    match v {
        Value::Number(n) => n.as_f64().is_some_and(f64::is_finite),
        Value::Array(xs) => xs.iter().all(finite_tree),
        Value::Object(m) => m.values().all(finite_tree),
        _ => true,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::f64::consts::FRAC_PI_2;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("dispatched")
    }

    fn close_v(v: &Value, want: &[f64], tol: f64) -> bool {
        let got: Vec<f64> = v.as_array().unwrap().iter().map(|x| x.as_f64().unwrap()).collect();
        got.len() == want.len() && got.iter().zip(want).all(|(g, w)| (g - w).abs() <= tol)
    }

    /// Unit cube [0,1]^3 as 12 outward triangles.
    fn cube() -> (Value, Value) {
        let v = json!([[0,0,0],[1,0,0],[1,1,0],[0,1,0],[0,0,1],[1,0,1],[1,1,1],[0,1,1]]);
        let f = json!([[0,2,1],[0,3,2],[4,5,6],[4,6,7],[0,1,5],[0,5,4],
                       [1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]]);
        (v, f)
    }

    #[test]
    fn planes() {
        let p = run("geo.plane_from_3_points", json!([[0, 0, 2], [1, 0, 2], [0, 1, 2]])).unwrap();
        assert_eq!(p, json!([0.0, 0.0, 1.0, 2.0]));
        assert_eq!(run("geo.plane_from_3_points", json!([[0, 0, 0], [1, 1, 1], [2, 2, 2]])), Err("DOMAIN"));
        assert_eq!(run("geo.point_plane_distance", json!([[3, 4, 5], [0, 0, 2, 4]])).unwrap(), json!(3.0));
        assert_eq!(run("geo.project_point_plane", json!([[3, 4, 5], [0, 0, 1, 2]])).unwrap(), json!([3.0, 4.0, 2.0]));
        assert_eq!(
            run("geo.line_plane_intersection", json!([[1, 1, 0], [1, 1, 4], [0, 0, 1, 2]])).unwrap(),
            json!([1.0, 1.0, 2.0])
        );
        assert_eq!(run("geo.line_plane_intersection", json!([[0, 0, 0], [1, 0, 0], [0, 0, 1, 2]])), Err("DOMAIN"));
        let line = run("geo.plane_plane_intersection", json!([[1, 0, 0, 2], [0, 1, 0, 3]])).unwrap();
        assert!(close_v(&line[0], &[2.0, 3.0, 0.0], 1e-12));
        assert!(close_v(&line[1], &[0.0, 0.0, 1.0], 1e-12));
        assert_eq!(run("geo.plane_plane_intersection", json!([[0, 0, 1, 0], [0, 0, 2, 5]])), Err("DOMAIN"));
        assert_eq!(run("geo.point_plane_distance", json!([[0, 0, 0], [0, 0, 0, 1]])), Err("DOMAIN"));
    }

    #[test]
    fn segments_and_rotation() {
        // Skew perpendicular segments one unit apart.
        let s = run("geo.segment_distance3d", json!([[-1, 0, 0], [1, 0, 0], [0, -1, 1], [0, 1, 1]])).unwrap();
        assert_eq!(s["distance"], json!(1.0));
        assert!(close_v(&s["point_a"], &[0.0, 0.0, 0.0], 1e-12));
        // Parallel overlapping and end-to-end cases.
        let p = run("geo.segment_distance3d", json!([[0, 0, 0], [2, 0, 0], [1, 1, 0], [3, 1, 0]])).unwrap();
        assert_eq!(p["distance"], json!(1.0));
        let e = run("geo.segment_distance3d", json!([[0, 0, 0], [1, 0, 0], [3, 0, 0], [4, 0, 0]])).unwrap();
        assert_eq!(e["distance"], json!(2.0));
        let d = run("geo.segment_distance3d", json!([[0, 0, 0], [0, 0, 0], [1, 1, 0], [1, 1, 0]])).unwrap();
        assert!((d["distance"].as_f64().unwrap() - 2f64.sqrt()).abs() < 1e-15);
        // A quarter turn about +z through (1, 0, 0).
        let r = run("geo.rotate_points3d", json!([[[2, 0, 5]], [1, 0, 0], [0, 0, 1], FRAC_PI_2])).unwrap();
        assert!(close_v(&r[0], &[1.0, 1.0, 5.0], 1e-12));
        assert_eq!(run("geo.rotate_points3d", json!([[[1, 2, 3]], [0, 0, 0], [0, 0, 0], 1])), Err("DOMAIN"));
    }

    #[test]
    fn mesh_of_a_cube() {
        let (v, f) = cube();
        let m = run("geo.mesh_properties", json!([v, f])).unwrap();
        assert_eq!(m["closed"], json!(true));
        assert!((m["volume"].as_f64().unwrap() - 1.0).abs() < 1e-12);
        assert!((m["area"].as_f64().unwrap() - 6.0).abs() < 1e-12);
        assert!(close_v(&m["centroid"], &[0.5, 0.5, 0.5], 1e-12));
        // Unit cube about its centroid: I = m (a^2 + a^2) / 12 = 1/6, no products.
        for i in 0..3 {
            let row: Vec<f64> = (0..3).map(|j| if i == j { 1.0 / 6.0 } else { 0.0 }).collect();
            assert!(close_v(&m["inertia"][i], &row, 1e-12), "{}", m["inertia"]);
        }
        // Inward winding gives the same solid.
        let flipped: Vec<Value> = f.as_array().unwrap().iter().map(|t| json!([t[0], t[2], t[1]])).collect();
        let n = run("geo.mesh_properties", json!([v, flipped])).unwrap();
        assert!((n["volume"].as_f64().unwrap() - 1.0).abs() < 1e-12);
        assert!(close_v(&n["inertia"][0], &[1.0 / 6.0, 0.0, 0.0], 1e-12));
        // An open mesh reports area only.
        let open: Vec<Value> = f.as_array().unwrap()[..10].to_vec();
        let o = run("geo.mesh_properties", json!([v, open])).unwrap();
        assert_eq!(o["closed"], json!(false));
        assert_eq!(o["volume"], Value::Null);
        assert_eq!(run("geo.mesh_properties", json!([v, [[0, 1, 9]]])), Err("DOMAIN"));
        assert_eq!(run("geo.mesh_properties", json!([v, [[0, 1]]])), Err("SHAPE"));
    }
}
