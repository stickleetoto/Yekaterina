//! Theme v2.19 Colour 2 (`docs/THEME_GEODESY2.md`): CIE LCh, XYZ and CIELUV,
//! and the CMC l:c colour difference. D65 as the white of the sRGB matrix, in
//! `data_v2`, which all `color.` operations share.

use serde_json::{json, Value};

use crate::data_v2::{arity, mul, rgb, to_linear, triple, white, xyz_to_srgb, EPS_LAB, KAPPA, M};

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "color.lab_to_lch" => lab_to_lch(args),
        "color.lch_to_lab" => lch_to_lab(args),
        "color.rgb_to_xyz" => rgb_to_xyz(args),
        "color.xyz_to_rgb" => xyz_to_rgb(args),
        "color.xyz_to_luv" => xyz_to_luv(args),
        "color.luv_to_xyz" => luv_to_xyz(args),
        "color.delta_e_cmc" => delta_e_cmc(args),
        _ => return None,
    };
    Some(result)
}

fn out(v: [f64; 3]) -> Result<Value, &'static str> {
    if v.iter().all(|x| x.is_finite()) { Ok(json!(v)) } else { Err("NONFINITE") }
}

/// Hue angle in degrees, [0, 360); 0 for a neutral colour.
fn hue(a: f64, b: f64) -> f64 {
    if a == 0.0 && b == 0.0 {
        return 0.0;
    }
    let h = b.atan2(a).to_degrees().rem_euclid(360.0);
    if h >= 360.0 { 0.0 } else { h + 0.0 }
}

fn lab_to_lch(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 1)?;
    let [l, a, b] = triple(&args[0])?;
    out([l, a.hypot(b), hue(a, b)])
}

fn lch_to_lab(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 1)?;
    let [l, c, h] = triple(&args[0])?;
    if c < 0.0 {
        return Err("DOMAIN");
    }
    // Quarter turns are taken out in degrees, so that hue 90 has a = 0.
    let r = h % 360.0;
    let q = (r / 90.0).round();
    let (s, k) = (r - 90.0 * q).to_radians().sin_cos();
    let (s, k) = match (q as i64).rem_euclid(4) {
        0 => (s, k),
        1 => (k, -s),
        2 => (-s, -k),
        _ => (-k, s),
    };
    out([l, c * k + 0.0, c * s + 0.0])
}

fn rgb_to_xyz(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 1)?;
    out(mul(&M, rgb(&args[0])?.map(to_linear)))
}

fn xyz_to_rgb(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 1)?;
    out(xyz_to_srgb(triple(&args[0])?)?)
}

/// The white point given last, or the default, with its u', v'.
fn reference(args: &[Value]) -> Result<([f64; 3], f64, f64), &'static str> {
    let w = match args {
        [_] => white(),
        [_, w] => triple(w)?,
        _ => return Err("ARG"),
    };
    if w.iter().any(|&x| x <= 0.0) {
        return Err("DOMAIN");
    }
    let (u, v) = chromaticity(w);
    Ok((w, u, v))
}

/// CIE 1976 u', v'.
fn chromaticity([x, y, z]: [f64; 3]) -> (f64, f64) {
    let d = x + 15.0 * y + 3.0 * z;
    (4.0 * x / d, 9.0 * y / d)
}

fn xyz_to_luv(args: &[Value]) -> Result<Value, &'static str> {
    let (w, un, vn) = reference(args)?;
    let xyz = triple(&args[0])?;
    if xyz.iter().any(|&x| x < 0.0) {
        return Err("DOMAIN");
    }
    if xyz == [0.0; 3] {
        return out([0.0; 3]);
    }
    let y = xyz[1] / w[1];
    let l = if y > EPS_LAB { 116.0 * y.cbrt() - 16.0 } else { KAPPA * y };
    let (u, v) = chromaticity(xyz);
    out([l, 13.0 * l * (u - un), 13.0 * l * (v - vn)])
}

fn luv_to_xyz(args: &[Value]) -> Result<Value, &'static str> {
    let (w, un, vn) = reference(args)?;
    let [l, u, v] = triple(&args[0])?;
    if l < 0.0 {
        return Err("DOMAIN");
    }
    if l == 0.0 {
        return out([0.0; 3]);
    }
    let (u, v) = (u / (13.0 * l) + un, v / (13.0 * l) + vn);
    if v <= 0.0 {
        return Err("DOMAIN");
    }
    let y = w[1] * if l > 8.0 { ((l + 16.0) / 116.0).powi(3) } else { l / KAPPA };
    out([y * 9.0 * u / (4.0 * v), y, y * (12.0 - 3.0 * u - 20.0 * v) / (4.0 * v)])
}

/// CMC l:c (Clarke, McDonald and Rigg 1984) of a sample against a standard.
fn delta_e_cmc(args: &[Value]) -> Result<Value, &'static str> {
    if !(2..=4).contains(&args.len()) {
        return Err("ARG");
    }
    let ([l1, a1, b1], [l2, a2, b2]) = (triple(&args[0])?, triple(&args[1])?);
    let weight = |i: usize, default: f64| args.get(i).map_or(Ok(default), |v| v.as_f64().ok_or("TYPE"));
    let (l, c) = (weight(2, 2.0)?, weight(3, 1.0)?);
    if l1 < 0.0 || l2 < 0.0 || l <= 0.0 || c <= 0.0 {
        return Err("DOMAIN");
    }
    let (c1, c2) = (a1.hypot(b1), a2.hypot(b2));
    let (da, db) = (a2 - a1, b2 - b1);
    // Chroma and hue differences without cancellation for nearly equal colours.
    let dc = if c1 + c2 == 0.0 { 0.0 } else { (da * ((a1 + a2) / (c1 + c2))) + (db * ((b1 + b2) / (c1 + c2))) };
    let dh = if c1 == 0.0 || c2 == 0.0 {
        0.0
    } else {
        // |difference of the unit vectors| x sqrt(C1 C2)
        let (x, y) = (a1 / c1, b1 / c1);
        let cross = (x * db - y * da) / c2; // sin of the hue difference
        let dot = x * (a2 / c2) + y * (b2 / c2);
        let chord = if dot >= 0.0 { cross.abs() * (2.0 / (1.0 + dot)).sqrt() } else { (2.0 - 2.0 * dot).sqrt() };
        (c1.sqrt() * c2.sqrt()) * chord
    };
    let h = hue(a1, b1);
    let sl = if l1 < 16.0 { 0.511 } else { 0.040975 * l1 / (1.0 + 0.01765 * l1) };
    let sc = 0.0638 * c1 / (1.0 + 0.0131 * c1) + 0.638;
    let t = if (164.0..=345.0).contains(&h) {
        0.56 + (0.2 * (h + 168.0).to_radians().cos()).abs()
    } else {
        0.36 + (0.4 * (h + 35.0).to_radians().cos()).abs()
    };
    let f = if c1 == 0.0 { 0.0 } else { 1.0 / (1.0 + 1900.0 / c1.powi(4)).sqrt() };
    let sh = sc * (f * t + 1.0 - f);
    let e = ((l2 - l1) / (l * sl)).hypot(dc / (c * sc)).hypot(dh / sh);
    if e.is_finite() { Ok(json!(e)) } else { Err("NONFINITE") }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).unwrap()
    }

    fn close(a: &Value, b: [f64; 3], tol: f64) -> bool {
        a.as_array().unwrap().iter().zip(b).all(|(x, y)| (x.as_f64().unwrap() - y).abs() <= tol)
    }

    #[test]
    fn spaces_round_trip() {
        for c in [[0.0, 0.0, 0.0], [255.0, 255.0, 255.0], [255.0, 0.0, 0.0], [1.0, 2.0, 3.0], [12.5, 200.0, 99.0]] {
            let xyz = run("color.rgb_to_xyz", json!([c])).unwrap();
            assert!(close(&run("color.xyz_to_rgb", json!([xyz])).unwrap(), c, 1e-10));
            let luv = run("color.xyz_to_luv", json!([xyz])).unwrap();
            let back = run("color.luv_to_xyz", json!([luv])).unwrap();
            assert!(close(&back, triple(&xyz).unwrap(), 1e-14), "{c:?} {luv} {back}");
        }
        assert_eq!(run("color.lab_to_lch", json!([[50, 0, -20]])), Ok(json!([50.0, 20.0, 270.0])));
        assert_eq!(run("color.lch_to_lab", json!([[50, 20, -90]])), Ok(json!([50.0, 0.0, -20.0])));
        assert!(close(&run("color.xyz_to_luv", json!([[0.9505, 1, 1.089]])).unwrap(), [100.0, 0.0, 0.0], 1e-12));
        assert_eq!(run("color.luv_to_xyz", json!([[50, 0, -400]])), Err("DOMAIN"));
    }

    #[test]
    fn cmc_is_zero_for_equal_colours_and_smooth_near_them() {
        let e = |a: Value, b: Value| run("color.delta_e_cmc", json!([a, b])).unwrap().as_f64().unwrap();
        assert_eq!(e(json!([50, 10, 20]), json!([50, 10, 20])), 0.0);
        let (one, two) = (e(json!([50, 10, 20]), json!([50, 10, 20.000001])), e(json!([50, 10, 20]), json!([50, 10, 20.000002])));
        assert!((two / one - 2.0).abs() < 1e-6, "{one} {two}");
        assert!(e(json!([50, 0, 0]), json!([50, 3, 4])) > 5.0);
    }
}
