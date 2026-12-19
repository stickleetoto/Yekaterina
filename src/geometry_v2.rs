//! Theme v2.5 CAD geometry: exact predicates and curve evaluation
//! (`docs/THEME_GEOMETRY.md`).
//!
//! - `predicate.orient2d`, `predicate.incircle`: the sign of the orientation
//!   and in-circle determinants, decided exactly. A floating-point filter with
//!   Shewchuk's error bound answers almost every call; only when the computed
//!   determinant is within the bound is it recomputed exactly, on the inputs'
//!   binary values scaled to big integers.
//! - `predicate.point_in_polygon_exact`: "inside", "outside" or "boundary",
//!   exact (crossing number with exact orientations and on-segment tests), so
//!   the caller chooses the boundary policy.
//! - `geo.bezier_point`: de Casteljau evaluation, any dimension.
//! - `geo.bspline_point`: de Boor evaluation for a given knot vector.
//! - `geo.polygon_with_holes`: area and centroid of an outer ring minus hole
//!   rings, whatever their orientation.

use num_bigint::BigInt;
use num_traits::{Signed, Zero};
use serde_json::{json, Value};

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "predicate.orient2d" => orient2d_op(args),
        "predicate.incircle" => incircle_op(args),
        "predicate.point_in_polygon_exact" => point_in_polygon(args),
        "geo.bezier_point" => bezier(args),
        "geo.bspline_point" => bspline(args),
        "geo.polygon_with_holes" => polygon_with_holes(args),
        _ => return None,
    };
    Some(result)
}

type P = [f64; 2];

fn num(v: &Value) -> Result<f64, &'static str> {
    let x = v.as_f64().ok_or("TYPE")?;
    if x.is_finite() { Ok(x) } else { Err("NONFINITE") }
}

fn point(v: &Value) -> Result<P, &'static str> {
    let a = v.as_array().ok_or("TYPE")?;
    if a.len() != 2 {
        return Err("SHAPE");
    }
    Ok([num(&a[0])?, num(&a[1])?])
}

fn points(v: &Value) -> Result<Vec<P>, &'static str> {
    let a = v.as_array().ok_or("TYPE")?;
    if a.len() > 100_000 {
        return Err("LIMIT");
    }
    a.iter().map(point).collect()
}

// ---------------------------------------------------------------- exact arithmetic

/// Every value as an integer times 2^e for a common e (the smallest exponent),
/// so sums and products are exact in big integers.
fn exact(values: &[f64]) -> Vec<BigInt> {
    let parts: Vec<(BigInt, i64)> = values
        .iter()
        .map(|&x| {
            if x == 0.0 {
                return (BigInt::zero(), i64::MAX);
            }
            let bits = x.to_bits();
            let exp = ((bits >> 52) & 0x7ff) as i64;
            let frac = bits & 0x000f_ffff_ffff_ffff;
            let (m, e) = if exp == 0 { (frac, -1074) } else { (frac | (1u64 << 52), exp - 1075) };
            let m = BigInt::from(m);
            (if x < 0.0 { -m } else { m }, e)
        })
        .collect();
    let emin = parts.iter().map(|p| p.1).min().unwrap_or(0);
    parts.into_iter().map(|(m, e)| if e == i64::MAX { m } else { m << ((e - emin) as usize) }).collect()
}

fn sign(x: &BigInt) -> i64 {
    if x.is_positive() { 1 } else if x.is_negative() { -1 } else { 0 }
}

fn fsign(x: f64) -> i64 {
    if x > 0.0 { 1 } else if x < 0.0 { -1 } else { 0 }
}

const EPS: f64 = f64::EPSILON / 2.0; // unit roundoff

/// Sign of det [[ax - cx, ay - cy], [bx - cx, by - cy]]: +1 counterclockwise.
pub(crate) fn orient2d(a: P, b: P, c: P) -> i64 {
    let detl = (a[0] - c[0]) * (b[1] - c[1]);
    let detr = (a[1] - c[1]) * (b[0] - c[0]);
    let det = detl - detr;
    let bound = (3.0 * EPS + 16.0 * EPS * EPS) * (detl.abs() + detr.abs());
    if det.abs() > bound && det.is_finite() {
        return fsign(det);
    }
    let v = exact(&[a[0], a[1], b[0], b[1], c[0], c[1]]);
    let (ax, ay, bx, by, cx, cy) = (&v[0], &v[1], &v[2], &v[3], &v[4], &v[5]);
    sign(&((ax - cx) * (by - cy) - (ay - cy) * (bx - cx)))
}

/// Sign of the in-circle determinant: +1 when d is inside the circle through
/// a, b, c taken counterclockwise (-1 outside, 0 on it).
fn incircle(a: P, b: P, c: P, d: P) -> i64 {
    let (adx, ady) = (a[0] - d[0], a[1] - d[1]);
    let (bdx, bdy) = (b[0] - d[0], b[1] - d[1]);
    let (cdx, cdy) = (c[0] - d[0], c[1] - d[1]);
    let alift = adx * adx + ady * ady;
    let blift = bdx * bdx + bdy * bdy;
    let clift = cdx * cdx + cdy * cdy;
    let det = alift * (bdx * cdy - cdx * bdy) + blift * (cdx * ady - adx * cdy) + clift * (adx * bdy - bdx * ady);
    let permanent = alift * ((bdx * cdy).abs() + (cdx * bdy).abs())
        + blift * ((cdx * ady).abs() + (adx * cdy).abs())
        + clift * ((adx * bdy).abs() + (bdx * ady).abs());
    let bound = (10.0 * EPS + 96.0 * EPS * EPS) * permanent;
    if det.abs() > bound && det.is_finite() {
        return fsign(det);
    }
    let v = exact(&[a[0], a[1], b[0], b[1], c[0], c[1], d[0], d[1]]);
    let (adx, ady) = (&v[0] - &v[6], &v[1] - &v[7]);
    let (bdx, bdy) = (&v[2] - &v[6], &v[3] - &v[7]);
    let (cdx, cdy) = (&v[4] - &v[6], &v[5] - &v[7]);
    let alift = &adx * &adx + &ady * &ady;
    let blift = &bdx * &bdx + &bdy * &bdy;
    let clift = &cdx * &cdx + &cdy * &cdy;
    let det = alift * (&bdx * &cdy - &cdx * &bdy) + blift * (&cdx * &ady - &adx * &cdy) + clift * (&adx * &bdy - &bdx * &ady);
    sign(&det)
}

/// |p - c| <= r, decided exactly.
pub(crate) fn within_exact(p: P, c: P, r: f64) -> bool {
    let v = exact(&[p[0], p[1], c[0], c[1], r]);
    let (dx, dy) = (&v[0] - &v[2], &v[1] - &v[3]);
    &dx * &dx + &dy * &dy <= &v[4] * &v[4]
}

fn orient2d_op(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 3 {
        return Err("ARG");
    }
    Ok(json!(orient2d(point(&args[0])?, point(&args[1])?, point(&args[2])?)))
}

fn incircle_op(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 4 {
        return Err("ARG");
    }
    let (a, b, c, d) = (point(&args[0])?, point(&args[1])?, point(&args[2])?, point(&args[3])?);
    // the circle through a, b, c is oriented counterclockwise
    let o = orient2d(a, b, c);
    if o == 0 {
        return Err("DOMAIN"); // collinear: no circle
    }
    Ok(json!(incircle(a, b, c, d) * o))
}

/// p on the closed segment ab, exactly.
fn on_segment(p: P, a: P, b: P) -> bool {
    orient2d(a, b, p) == 0 && p[0] >= a[0].min(b[0]) && p[0] <= a[0].max(b[0]) && p[1] >= a[1].min(b[1]) && p[1] <= a[1].max(b[1])
}

fn point_in_polygon(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 2 {
        return Err("ARG");
    }
    let p = point(&args[0])?;
    let poly = points(&args[1])?;
    if poly.len() < 3 {
        return Err("SHAPE");
    }
    let n = poly.len();
    let mut inside = false;
    for i in 0..n {
        let (a, b) = (poly[i], poly[(i + 1) % n]);
        if on_segment(p, a, b) {
            return Ok(json!("boundary"));
        }
        // crossing number with the half-open rule, orientation decided exactly
        if (a[1] > p[1]) != (b[1] > p[1]) {
            let o = orient2d(a, b, p);
            let upward = b[1] > a[1];
            if (upward && o > 0) || (!upward && o < 0) {
                inside = !inside;
            }
        }
    }
    Ok(json!(if inside { "inside" } else { "outside" }))
}

// ---------------------------------------------------------------- curves

fn control(v: &Value) -> Result<Vec<Vec<f64>>, &'static str> {
    let a = v.as_array().ok_or("TYPE")?;
    if a.is_empty() {
        return Err("ARG");
    }
    if a.len() > 10_000 {
        return Err("LIMIT");
    }
    let pts: Vec<Vec<f64>> = a.iter().map(|p| p.as_array().ok_or("TYPE")?.iter().map(num).collect()).collect::<Result<_, _>>()?;
    let d = pts[0].len();
    if d == 0 || pts.iter().any(|p| p.len() != d) {
        return Err("SHAPE");
    }
    Ok(pts)
}

fn finite_point(p: Vec<f64>) -> Result<Value, &'static str> {
    if p.iter().all(|x| x.is_finite()) { Ok(json!(p)) } else { Err("NONFINITE") }
}

/// (control points, t in [0, 1]) -> point, by de Casteljau (convex
/// combinations only: stable for any degree).
fn bezier(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 2 {
        return Err("ARG");
    }
    let mut pts = control(&args[0])?;
    let t = num(&args[1])?;
    if !(0.0..=1.0).contains(&t) {
        return Err("DOMAIN");
    }
    let n = pts.len();
    for r in 1..n {
        for i in 0..n - r {
            let next = pts[i + 1].clone();
            for (x, y) in pts[i].iter_mut().zip(next) {
                *x = (1.0 - t) * *x + t * y;
            }
        }
    }
    finite_point(pts.swap_remove(0))
}

/// (control points, knots, degree, t) -> point, by de Boor. The knot vector
/// has len(control) + degree + 1 non-decreasing entries; t lies in
/// [knots[degree], knots[len(control)]] (the valid span; t at the end uses the
/// last non-empty span).
fn bspline(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 4 {
        return Err("ARG");
    }
    let pts = control(&args[0])?;
    let knots: Vec<f64> = args[1].as_array().ok_or("TYPE")?.iter().map(num).collect::<Result<_, _>>()?;
    let p = args[2].as_u64().ok_or("TYPE")? as usize;
    let t = num(&args[3])?;
    let n = pts.len();
    if p >= n || knots.len() != n + p + 1 {
        return Err("SHAPE");
    }
    if knots.windows(2).any(|w| w[1] < w[0]) {
        return Err("DOMAIN");
    }
    let (lo, hi) = (knots[p], knots[n]);
    if lo >= hi || t < lo || t > hi {
        return Err("DOMAIN");
    }
    // span k with knots[k] <= t < knots[k + 1], p <= k <= n - 1
    let mut k = p;
    while k + 1 < n && knots[k + 1] <= t {
        k += 1;
    }
    let mut d: Vec<Vec<f64>> = (0..=p).map(|j| pts[j + k - p].clone()).collect();
    for r in 1..=p {
        for j in (r..=p).rev() {
            let i = j + k - p;
            let den = knots[i + p + 1 - r] - knots[i];
            let alpha = if den == 0.0 { 0.0 } else { (t - knots[i]) / den };
            let prev = d[j - 1].clone();
            for (x, y) in d[j].iter_mut().zip(prev) {
                *x = (1.0 - alpha) * y + alpha * *x;
            }
        }
    }
    finite_point(d.swap_remove(p))
}

/// Signed area and first moments of a ring (shoelace).
fn ring(r: &[P]) -> (f64, f64, f64) {
    let n = r.len();
    let (mut a, mut cx, mut cy) = (0.0, 0.0, 0.0);
    // shift to the first vertex: smaller cross products, less cancellation
    let o = r[0];
    for i in 0..n {
        let (x0, y0) = (r[i][0] - o[0], r[i][1] - o[1]);
        let (x1, y1) = (r[(i + 1) % n][0] - o[0], r[(i + 1) % n][1] - o[1]);
        let c = x0 * y1 - x1 * y0;
        a += c;
        cx += (x0 + x1) * c;
        cy += (y0 + y1) * c;
    }
    let area = a / 2.0;
    if area == 0.0 {
        return (0.0, o[0], o[1]);
    }
    (area, cx / (6.0 * area) + o[0], cy / (6.0 * area) + o[1])
}

/// (outer ring, [hole rings]) -> {area, centroid}: |outer| minus each |hole|,
/// whatever the ring orientations; rings are closed implicitly.
fn polygon_with_holes(args: &[Value]) -> Result<Value, &'static str> {
    if args.is_empty() || args.len() > 2 {
        return Err("ARG");
    }
    let outer = points(&args[0])?;
    if outer.len() < 3 {
        return Err("SHAPE");
    }
    let holes: Vec<Vec<P>> = match args.get(1) {
        Some(h) => h.as_array().ok_or("TYPE")?.iter().map(points).collect::<Result<_, _>>()?,
        None => Vec::new(),
    };
    if holes.iter().any(|h| h.len() < 3) {
        return Err("SHAPE");
    }
    let (ao, xo, yo) = ring(&outer);
    let (mut area, mut mx, mut my) = (ao.abs(), ao.abs() * xo, ao.abs() * yo);
    for h in &holes {
        let (ah, xh, yh) = ring(h);
        area -= ah.abs();
        mx -= ah.abs() * xh;
        my -= ah.abs() * yh;
    }
    if area <= 0.0 {
        return Err("DOMAIN"); // holes cover the outer ring
    }
    let c = [mx / area, my / area];
    if !area.is_finite() || !c[0].is_finite() || !c[1].is_finite() {
        return Err("NONFINITE");
    }
    Ok(json!({"area": area, "centroid": c}))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("routed")
    }

    #[test]
    fn exact_orientation() {
        assert_eq!(run("predicate.orient2d", json!([[0, 0], [1, 0], [0, 1]])).unwrap(), json!(1));
        assert_eq!(run("predicate.orient2d", json!([[0, 0], [1, 1], [2, 2]])).unwrap(), json!(0));
        // nearly collinear: the float determinant is 0 or has the wrong sign
        let e = f64::EPSILON;
        assert_eq!(run("predicate.orient2d", json!([[0.5, 0.5], [12.0, 12.0], [24.0, 24.0 + 24.0 * e]])).unwrap(), json!(1));
        assert_eq!(run("predicate.orient2d", json!([[0.1, 0.1], [0.2, 0.2], [0.30000000000000004, 0.3]])).unwrap(), json!(-1));
    }

    #[test]
    fn exact_incircle() {
        assert_eq!(run("predicate.incircle", json!([[0, 0], [1, 0], [0, 1], [0.5, 0.5]])).unwrap(), json!(1));
        assert_eq!(run("predicate.incircle", json!([[0, 0], [1, 0], [0, 1], [1, 1]])).unwrap(), json!(0)); // cocircular
        assert_eq!(run("predicate.incircle", json!([[0, 0], [0, 1], [1, 0], [2, 2]])).unwrap(), json!(-1)); // clockwise input
        assert_eq!(run("predicate.incircle", json!([[0, 0], [1, 1], [2, 2], [0, 1]])), Err("DOMAIN"));
    }

    #[test]
    fn polygon_membership() {
        let sq = json!([[0, 0], [2, 0], [2, 2], [0, 2]]);
        assert_eq!(run("predicate.point_in_polygon_exact", json!([[1, 1], sq])).unwrap(), json!("inside"));
        assert_eq!(run("predicate.point_in_polygon_exact", json!([[2, 1], sq])).unwrap(), json!("boundary"));
        assert_eq!(run("predicate.point_in_polygon_exact", json!([[0, 0], sq])).unwrap(), json!("boundary"));
        assert_eq!(run("predicate.point_in_polygon_exact", json!([[3, 1], sq])).unwrap(), json!("outside"));
        assert_eq!(run("predicate.point_in_polygon_exact", json!([[1, 2.0000000000000004], sq])).unwrap(), json!("outside"));
    }

    #[test]
    fn curves() {
        // quadratic Bezier (0,0) (1,2) (2,0) at 0.5 = (1, 1)
        assert_eq!(run("geo.bezier_point", json!([[[0, 0], [1, 2], [2, 0]], 0.5])).unwrap(), json!([1.0, 1.0]));
        // clamped quadratic B-spline with knots [0,0,0,1,1,1] is the same Bezier
        assert_eq!(run("geo.bspline_point", json!([[[0, 0], [1, 2], [2, 0]], [0, 0, 0, 1, 1, 1], 2, 0.5])).unwrap(), json!([1.0, 1.0]));
        assert_eq!(run("geo.bspline_point", json!([[[0, 0], [1, 2], [2, 0]], [0, 0, 0, 1, 1, 1], 2, 1.0])).unwrap(), json!([2.0, 0.0]));
        // square 4x4 with a 2x2 hole: area 12
        let r = run("geo.polygon_with_holes", json!([[[0, 0], [4, 0], [4, 4], [0, 4]], [[[1, 1], [1, 3], [3, 3], [3, 1]]]])).unwrap();
        assert_eq!(r["area"], json!(12.0));
        assert_eq!(r["centroid"], json!([2.0, 2.0]));
    }
}
