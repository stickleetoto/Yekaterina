//! Theme v2.6 Mechanics and materials: beams, plane stress, buckling, helical
//! springs and fatigue (`docs/THEME_PHYSICS.md`).
//!
//! Conventions, stated once:
//! - SI, unit-free numerically (N, m, Pa, m^4); angles in radians.
//! - Beams are prismatic and linear elastic (Euler-Bernoulli). `case` is one of
//!   `simply_center_point` (point load P at midspan), `simply_uniform`
//!   (w per unit length over the span), `cantilever_end_point` (P at the free
//!   end), `cantilever_uniform` (w over the length); x is measured from the
//!   left support, or from the fixed end of a cantilever. Deflection, moment
//!   and shear carry the sign of the load and are positive in the load's
//!   direction (sagging for a simply supported beam).
//! - Plane stress: tension positive, tau_xy positive on the +x face in +y.
//!   theta is measured counterclockwise from x (Gere, Mechanics of Materials 7.2).
//! - Buckling: K is the effective-length factor (1 pinned-pinned, 0.5
//!   fixed-fixed, 0.699 fixed-pinned, 2 fixed-free).
//! - Springs: C = D / d, D the mean coil diameter; shear stress with the Wahl
//!   factor (Shigley, Mechanical Engineering Design 10-2).
//! - Fatigue: alternating and mean stress amplitudes (sigma_a >= 0, sigma_m >= 0);
//!   Goodman and Gerber use the ultimate strength, Soderberg the yield strength
//!   (Shigley 6-12).

use serde_json::{json, Map, Value};
use std::f64::consts::PI;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "mech.beam_max" => beam_max(args),
        "mech.beam_deflection_at" => beam_deflection_at(args),
        "mech.mohr_circle" => mohr_circle(args),
        "mech.stress_transform" => stress_transform(args),
        "mech.euler_buckling" => euler_buckling(args),
        "mech.johnson_buckling" => johnson_buckling(args),
        "mech.helical_spring_rate" => spring_rate(args),
        "mech.wahl_factor" => wahl(args),
        "mech.spring_shear_stress" => spring_stress(args),
        "mech.fatigue_safety_factor" => fatigue(args),
        _ => return None,
    };
    Some(result)
}

fn arity(args: &[Value], n: usize) -> Result<(), &'static str> {
    if args.len() == n { Ok(()) } else { Err("ARG") }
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

#[derive(Clone, Copy)]
enum Beam {
    SimplyCenterPoint,
    SimplyUniform,
    CantileverEndPoint,
    CantileverUniform,
}

fn beam_case(v: &Value) -> Result<Beam, &'static str> {
    match v.as_str().ok_or("TYPE")? {
        "simply_center_point" => Ok(Beam::SimplyCenterPoint),
        "simply_uniform" => Ok(Beam::SimplyUniform),
        "cantilever_end_point" => Ok(Beam::CantileverEndPoint),
        "cantilever_uniform" => Ok(Beam::CantileverUniform),
        _ => Err("DOMAIN"),
    }
}

/// (case, load, L, E, I) with L, E, I > 0 and a finite signed load.
fn beam_args(args: &[Value]) -> Result<(Beam, f64, f64, f64, f64), &'static str> {
    Ok((beam_case(&args[0])?, num(&args[1])?, positive(&args[2])?, positive(&args[3])?, positive(&args[4])?))
}

/// Maximum deflection, bending moment and shear (Gere, Appendix G).
fn beam_max(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 5)?;
    let (case, q, l, e, i) = beam_args(args)?;
    let (deflection, moment, shear) = match case {
        Beam::SimplyCenterPoint => (scaled_product(&[q, l, l, l, 1.0 / 48.0], &[e, i]), q * l / 4.0, q / 2.0),
        Beam::SimplyUniform => (scaled_product(&[q, l, l, l, l, 5.0 / 384.0], &[e, i]), q * l * l / 8.0, q * l / 2.0),
        Beam::CantileverEndPoint => (scaled_product(&[q, l, l, l, 1.0 / 3.0], &[e, i]), q * l, q),
        Beam::CantileverUniform => (scaled_product(&[q, l, l, l, l, 1.0 / 8.0], &[e, i]), q * l * l / 2.0, q * l),
    };
    let mut m = Map::new();
    m.insert("deflection".into(), json!(finite(deflection)?));
    m.insert("moment".into(), json!(finite(moment)?));
    m.insert("shear".into(), json!(finite(shear)?));
    Ok(Value::Object(m))
}

/// Deflection at x in [0, L] (Gere, Appendix G, cases 1, 4 and 6 of tables G-1, G-2).
fn beam_deflection_at(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 6)?;
    let (case, q, l, e, i) = beam_args(args)?;
    let x = num(&args[5])?;
    if !(0.0..=l).contains(&x) {
        return Err("DOMAIN");
    }
    // The elastic curves in u = x / L (and w = (L - x) / L), times load L^n / (E I).
    let (u, w) = (x / l, (l - x) / l);
    let v = match case {
        Beam::SimplyCenterPoint => {
            let u = u.min(w); // symmetric about midspan
            scaled_product(&[q, l, l, l, u * (3.0 - 4.0 * u * u) / 48.0], &[e, i])
        }
        Beam::SimplyUniform => scaled_product(&[q, l, l, l, l, u * w * (1.0 + u * w) / 24.0], &[e, i]),
        Beam::CantileverEndPoint => scaled_product(&[q, l, l, l, u * u * (3.0 - u) / 6.0], &[e, i]),
        Beam::CantileverUniform => scaled_product(&[q, l, l, l, l, u * u * (6.0 - 4.0 * u + u * u) / 24.0], &[e, i]),
    };
    Ok(json!(finite(v)?))
}

/// Mantissa and exponent: x = m 2^e with |m| in [0.5, 1) (frexp); 0 for 0.
fn frexp(x: f64) -> (f64, i32) {
    if x == 0.0 || !x.is_finite() {
        return (x, 0);
    }
    let (x, shift) = if x.abs() < f64::MIN_POSITIVE { (x * 2f64.powi(64), -64) } else { (x, 0) };
    let bits = x.to_bits();
    let e = ((bits >> 52) & 0x7ff) as i32 - 1022;
    (f64::from_bits((bits & !(0x7ffu64 << 52)) | (1022u64 << 52)), e + shift)
}

/// m 2^e, with the final scaling split so no step overflows early.
fn ldexp(mut m: f64, mut e: i32) -> f64 {
    while e > 1000 {
        m *= 2f64.powi(1000);
        e -= 1000;
    }
    while e < -1000 {
        m *= 2f64.powi(-1000);
        e += 1000;
        if m == 0.0 {
            return m;
        }
    }
    if e < -1021 {
        // reach the subnormal range in one rounding
        return m * 2f64.powi(e + 100) * 2f64.powi(-100);
    }
    m * 2f64.powi(e)
}

/// prod(num) / prod(den) on mantissas and exponents, so intermediate
/// quotients such as load / (E I) cannot overflow or underflow
/// (deflection of a 1e-150 load on E = I = 1e150 was 0).
fn scaled_product(num: &[f64], den: &[f64]) -> f64 {
    let (mut m, mut e) = (1.0f64, 0i32);
    for &x in num {
        let (a, b) = frexp(x);
        m *= a;
        e += b;
        let (a, b) = frexp(m);
        m = a;
        e += b;
    }
    for &x in den {
        let (a, b) = frexp(x);
        m /= a;
        e -= b;
        let (a, b) = frexp(m);
        m = a;
        e += b;
    }
    ldexp(m, e)
}

fn plane_stress(args: &[Value]) -> Result<(f64, f64, f64), &'static str> {
    Ok((num(&args[0])?, num(&args[1])?, num(&args[2])?))
}

/// Principal stresses, in-plane maximum shear and the principal angle.
fn mohr_circle(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 3)?;
    let (sx, sy, txy) = plane_stress(args)?;
    let c = sx / 2.0 + sy / 2.0;
    let d = sx / 2.0 - sy / 2.0;
    let r = d.hypot(txy);
    let mut m = Map::new();
    m.insert("sigma1".into(), json!(finite(c + r)?));
    m.insert("sigma2".into(), json!(finite(c - r)?));
    m.insert("tau_max".into(), json!(finite(r)?));
    m.insert("center".into(), json!(finite(c)?));
    // Angle from x to the plane of sigma1, in (-pi/2, pi/2].
    let theta = if r == 0.0 { 0.0 } else { 0.5 * txy.atan2(d) };
    m.insert("theta_p".into(), json!(theta));
    Ok(Value::Object(m))
}

/// Stresses on a plane rotated by theta: [sigma_x', sigma_y', tau_x'y'].
fn stress_transform(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 4)?;
    let (sx, sy, txy) = plane_stress(args)?;
    let theta = num(&args[3])?;
    let (s2, c2) = (2.0 * theta).sin_cos();
    let c = sx / 2.0 + sy / 2.0;
    let d = sx / 2.0 - sy / 2.0;
    let a = d * c2 + txy * s2;
    let t = -d * s2 + txy * c2;
    Ok(json!([finite(c + a)?, finite(c - a)?, finite(t)?]))
}

/// Euler critical load pi^2 E I / (K L)^2.
fn euler_buckling(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 4)?;
    let (e, i, l, k) = (positive(&args[0])?, positive(&args[1])?, positive(&args[2])?, positive(&args[3])?);
    let kl = k * l;
    Ok(json!(finite(PI * PI * (e / kl) * (i / kl))?))
}

/// Critical load with the Johnson parabola below the transition slenderness
/// sqrt(2 pi^2 E / Sy) and Euler above it (Shigley 4-13).
fn johnson_buckling(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 6)?;
    let sy = positive(&args[0])?;
    let e = positive(&args[1])?;
    let a = positive(&args[2])?;
    let r = positive(&args[3])?;
    let l = positive(&args[4])?;
    let k = positive(&args[5])?;
    let slender = k * l / r;
    let transition = (2.0 * PI * PI * (e / sy)).sqrt();
    let (stress, regime) = if slender < transition {
        let u = sy * slender / (2.0 * PI);
        (sy - (u / e) * u, "johnson")
    } else {
        (PI * PI * e / slender / slender, "euler")
    };
    let mut m = Map::new();
    m.insert("critical_load".into(), json!(finite(stress * a)?));
    m.insert("critical_stress".into(), json!(finite(stress)?));
    m.insert("slenderness".into(), json!(finite(slender)?));
    m.insert("transition".into(), json!(finite(transition)?));
    m.insert("regime".into(), json!(regime));
    Ok(Value::Object(m))
}

/// k = G d^4 / (8 D^3 Na).
fn spring_rate(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 4)?;
    let (g, d, dm, na) = (positive(&args[0])?, positive(&args[1])?, positive(&args[2])?, positive(&args[3])?);
    let ratio = d / dm;
    Ok(json!(finite(g * d * ratio * ratio * ratio / (8.0 * na))?))
}

fn wahl_of(c: f64) -> f64 {
    (4.0 * c - 1.0) / (4.0 * c - 4.0) + 0.615 / c
}

/// The Wahl factor from D and d directly: (4D - d) / (4 (D - d)) + 0.615 d / D
/// (rounding C = D/d first was amplified by C/(C - 1) near C = 1).
fn wahl_of_diameters(dm: f64, d: f64) -> f64 {
    (4.0 * dm - d) / (4.0 * (dm - d)) + 0.615 * (d / dm)
}

/// Wahl factor (4C - 1)/(4C - 4) + 0.615/C for spring index C > 1.
fn wahl(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 1)?;
    let c = num(&args[0])?;
    if c <= 1.0 {
        return Err("DOMAIN");
    }
    Ok(json!(finite(wahl_of(c))?))
}

/// Corrected shear stress K_W 8 F D / (pi d^3), C = D/d > 1.
fn spring_stress(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 3)?;
    let f = num(&args[0])?;
    let dm = positive(&args[1])?;
    let d = positive(&args[2])?;
    let c = dm / d;
    if c <= 1.0 {
        return Err("DOMAIN");
    }
    Ok(json!(finite(wahl_of_diameters(dm, d) * 8.0 * f * c / (PI * d * d))?))
}

/// Safety factor against fatigue failure, criterion goodman, soderberg or gerber;
/// `strength` is Sut for goodman and gerber and Sy for soderberg.
fn fatigue(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 5)?;
    let sa = num(&args[0])?;
    let sm = num(&args[1])?;
    let se = positive(&args[2])?;
    let su = positive(&args[3])?;
    let criterion = args[4].as_str().ok_or("TYPE")?;
    if sa < 0.0 || sm < 0.0 || (sa == 0.0 && sm == 0.0) {
        return Err("DOMAIN");
    }
    let n = match criterion {
        "goodman" | "soderberg" => 1.0 / (sa / se + sm / su),
        "gerber" => {
            if sm == 0.0 {
                se / sa
            } else if sa == 0.0 {
                su / sm
            } else {
                // Shigley 6-47, n = (Sut/sm)^2 (sa/Se)/2 (-1 + sqrt(1 + q^2)) with
                // q = 2 sm Se / (Sut sa), in the cancellation-free form below.
                let q = 2.0 * (sm / su) * (se / sa);
                (se / sa) * 2.0 / (1.0 + (1.0 + q * q).sqrt())
            }
        }
        _ => return Err("DOMAIN"),
    };
    Ok(json!(finite(n)?))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("routed")
    }

    #[test]
    fn textbook_values() {
        // Simply supported, P = 1000 N at midspan, L = 2 m, E = 200 GPa, I = 1e-6 m^4.
        let b = run("mech.beam_max", json!(["simply_center_point", 1000, 2, 200e9, 1e-6])).unwrap();
        assert!((b["deflection"].as_f64().unwrap() - 1000.0 * 8.0 / (48.0 * 200e9 * 1e-6)).abs() < 1e-15);
        assert_eq!(b["moment"], json!(500.0));
        let mid = run("mech.beam_deflection_at", json!(["simply_center_point", 1000, 2, 200e9, 1e-6, 1])).unwrap();
        assert!((mid.as_f64().unwrap() - b["deflection"].as_f64().unwrap()).abs() < 1e-18);
        let m = run("mech.mohr_circle", json!([80, -40, 30])).unwrap();
        assert!((m["sigma1"].as_f64().unwrap() - (20.0 + 60f64.hypot(30.0))).abs() < 1e-12);
        assert_eq!(run("mech.wahl_factor", json!([1])), Err("DOMAIN"));
        // Gerber equals Goodman's limits at the axes.
        assert_eq!(run("mech.fatigue_safety_factor", json!([100, 0, 200, 400, "gerber"])).unwrap(), json!(2.0));
        assert_eq!(run("mech.fatigue_safety_factor", json!([0, 100, 200, 400, "gerber"])).unwrap(), json!(4.0));
    }
}
