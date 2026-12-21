//! Theme v2.13: CAD standards and mechanical design (`cad.*`).
//!
//! Gear geometry follows ISO 21771 with the ISO 53 basic rack profile A
//! (addendum 1.0 m, dedendum 1.25 m, root radius 0.38 m). Table-driven
//! operations read `crate::cad_tables_v2`, generated from the reconciled,
//! cited transcriptions in `full_audit/standards/` (see docs/THEME_CAD_STANDARDS.md).

use serde_json::{json, Map, Value};
use std::f64::consts::PI;

/// ISO 53 basic rack profile A, in multiples of the module.
const RACK_ADDENDUM: f64 = 1.0;
const RACK_DEDENDUM: f64 = 1.25;
const MAX_TEETH: f64 = 100_000.0;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "cad.gear_geometry" => gear_geometry(args),
        "cad.gear_center_distance" => gear_center_distance(args),
        _ => return None,
    };
    Some(result)
}

fn num(v: &Value) -> Result<f64, &'static str> {
    let x = v.as_f64().ok_or("TYPE")?;
    if x.is_finite() { Ok(x) } else { Err("NONFINITE") }
}

fn positive(v: &Value) -> Result<f64, &'static str> {
    let x = num(v)?;
    if x > 0.0 { Ok(x) } else { Err("DOMAIN") }
}

fn finite(x: f64) -> Result<f64, &'static str> {
    if x.is_finite() { Ok(x) } else { Err("NONFINITE") }
}

fn object(fields: Vec<(&str, Value)>) -> Value {
    let mut m = Map::new();
    for (k, v) in fields {
        m.insert(k.to_string(), v);
    }
    Value::Object(m)
}

/// A tooth count: a whole number from 1 to 100,000 (TYPE for a non-number,
/// DOMAIN for a fraction or out of range).
fn teeth(v: &Value) -> Result<f64, &'static str> {
    let z = num(v)?;
    if z.fract() != 0.0 || !(1.0..=MAX_TEETH).contains(&z) {
        return Err("DOMAIN");
    }
    Ok(z)
}

/// Pressure angle in degrees, default 20; accepted in (0, 45].
fn pressure_angle(args: &[Value], i: usize) -> Result<f64, &'static str> {
    let deg = match args.get(i) {
        None | Some(Value::Null) => 20.0,
        Some(v) => num(v)?,
    };
    if !(deg > 0.0 && deg <= 45.0) {
        return Err("DOMAIN");
    }
    Ok(deg.to_radians())
}

/// Profile shift coefficient x, default 0; accepted in [-5, 5].
fn shift(args: &[Value], i: usize) -> Result<f64, &'static str> {
    let x = match args.get(i) {
        None | Some(Value::Null) => 0.0,
        Some(v) => num(v)?,
    };
    if !(-5.0..=5.0).contains(&x) {
        return Err("DOMAIN");
    }
    Ok(x)
}

/// inv a = tan a - a, by its series where the difference cancels.
fn involute(a: f64) -> f64 {
    if a < 1e-2 {
        let a2 = a * a;
        // tan a - a = a^3/3 + 2a^5/15 + 17a^7/315 + 62a^9/2835
        a * a2 * (1.0 / 3.0 + a2 * (2.0 / 15.0 + a2 * (17.0 / 315.0 + a2 * 62.0 / 2835.0)))
    } else {
        a.tan() - a
    }
}

/// The angle in (0, pi/2) whose involute is v (v > 0), by bisection.
fn inverse_involute(v: f64) -> f64 {
    let (mut lo, mut hi) = (0.0f64, PI / 2.0);
    for _ in 0..200 {
        let mid = 0.5 * (lo + hi);
        if mid == lo || mid == hi {
            break;
        }
        if involute(mid) < v { lo = mid } else { hi = mid }
    }
    0.5 * (lo + hi)
}

/// cad.gear_geometry(module, teeth, [pressure_angle_deg = 20], [profile_shift = 0]):
/// external spur gear on the ISO 53 profile A rack.
fn gear_geometry(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() < 2 || args.len() > 4 {
        return Err("ARG");
    }
    let m = positive(&args[0])?;
    let z = teeth(&args[1])?;
    let alpha = pressure_angle(args, 2)?;
    let x = shift(args, 3)?;
    let d = finite(m * z)?;
    let ha = m * (RACK_ADDENDUM + x);
    let hf = m * (RACK_DEDENDUM - x);
    let df = d - 2.0 * hf;
    if df <= 0.0 || ha <= 0.0 {
        return Err("DOMAIN");
    }
    let (sa, ca) = alpha.sin_cos();
    // fewest teeth without undercut for this shift: z >= 2 (1 - x) / sin^2 a
    let z_min = 2.0 * (1.0 - x) / (sa * sa);
    Ok(object(vec![
        ("pitch_diameter", json!(d)),
        ("base_diameter", json!(finite(d * ca)?)),
        ("tip_diameter", json!(finite(d + 2.0 * ha)?)),
        ("root_diameter", json!(df)),
        ("addendum", json!(ha)),
        ("dedendum", json!(hf)),
        ("whole_depth", json!(m * (RACK_ADDENDUM + RACK_DEDENDUM))),
        ("circular_pitch", json!(finite(PI * m)?)),
        ("base_pitch", json!(finite(PI * m * ca)?)),
        ("tooth_thickness", json!(finite(m * (PI / 2.0 + 2.0 * x * alpha.tan()))?)),
        ("undercut", json!(z < z_min)),
    ]))
}

/// cad.gear_center_distance(module, z1, z2, [pressure_angle_deg = 20], [x1 = 0], [x2 = 0]):
/// working centre distance of an external pair from inv a_w = inv a + 2 (x1 + x2) tan a / (z1 + z2).
fn gear_center_distance(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() < 3 || args.len() > 6 {
        return Err("ARG");
    }
    let m = positive(&args[0])?;
    let z1 = teeth(&args[1])?;
    let z2 = teeth(&args[2])?;
    let alpha = pressure_angle(args, 3)?;
    let x1 = shift(args, 4)?;
    let x2 = shift(args, 5)?;
    let zs = z1 + z2;
    let a0 = finite(m * zs / 2.0)?;
    let (alpha_w, a) = if x1 + x2 == 0.0 {
        (alpha, a0)
    } else {
        let inv_w = involute(alpha) + 2.0 * (x1 + x2) * alpha.tan() / zs;
        if inv_w <= 0.0 {
            return Err("DOMAIN");
        }
        let aw = inverse_involute(inv_w);
        (aw, finite(a0 * alpha.cos() / aw.cos())?)
    };
    Ok(object(vec![
        ("reference_center_distance", json!(a0)),
        ("center_distance", json!(a)),
        ("working_pressure_angle", json!(alpha_w.to_degrees())),
        ("center_distance_modification", json!((a - a0) / m)),
    ]))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).unwrap()
    }

    #[test]
    fn spur_gear_standard_values() {
        let g = run("cad.gear_geometry", json!([2, 20])).unwrap();
        assert_eq!(g["pitch_diameter"], json!(40.0));
        assert_eq!(g["tip_diameter"], json!(44.0));
        assert_eq!(g["root_diameter"], json!(35.0));
        assert_eq!(g["undercut"], json!(false));
        let small = run("cad.gear_geometry", json!([1, 12])).unwrap();
        assert_eq!(small["undercut"], json!(true)); // z_min = 17.1 at 20 deg
        assert_eq!(run("cad.gear_geometry", json!([1, 2.5])), Err("DOMAIN"));
    }

    #[test]
    fn center_distance_with_shift() {
        let c = run("cad.gear_center_distance", json!([2, 20, 40])).unwrap();
        assert_eq!(c["center_distance"], json!(60.0));
        let s = run("cad.gear_center_distance", json!([2, 20, 40, 20, 0.5, 0.0])).unwrap();
        let a = s["center_distance"].as_f64().unwrap();
        assert!(a > 60.0 && a < 61.0, "{a}");
    }
}
