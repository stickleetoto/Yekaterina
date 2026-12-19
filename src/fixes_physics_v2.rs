//! Defect fixes for frozen physics and engineering operations, found by the
//! v2.6+ theme references (`verify/themes/mechanics.py`, ...;
//! `docs/THEME_PHYSICS.md`).
//!
//! Almost every defect is an intermediate result that overflows or underflows
//! although the answer is an ordinary double (v*v/r with v = r = 1e200, or
//! 2*pi*sqrt(m/k) with m/k = 1e-600). The frozen formula runs first; only when
//! it returns NONFINITE, or 0 for non-zero inputs, is the same quantity
//! evaluated in an order that keeps the intermediates in range. Every result
//! the frozen code got right is unchanged.

use serde_json::{json, Value};

use crate::engine_v14;

const TAU: f64 = std::f64::consts::TAU;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let alt: fn(&[f64]) -> Option<f64> = match op {
        // mechanics (theme v2.6)
        "mech.spring_period" | "mech.pendulum_period" => |a| Some(TAU * (a[0].sqrt() / a[1].sqrt())),
        "mech.centripetal_accel" | "eng.power_vr" => |a| Some(a[0] * (a[0] / a[1])),
        "mech.centripetal_force" => |a| Some(a[0] * (a[1] * (a[1] / a[2]))),
        "mech.rpm_to_rad_s" => |a| Some(a[0] * (TAU / 60.0)),
        "mech.rad_s_to_rpm" => |a| Some(a[0] * (60.0 / TAU)),
        "mech.rolling_rpm" => |a| Some((a[0] / a[1]) * (60.0 / TAU)),
        "phys.kinematic_v2" => |a| {
            // sqrt(u^2 + 2 a s) with the terms scaled by their size
            let t = 2.0 * a[1] * a[2];
            let m = a[0].abs().max(t.abs().sqrt());
            if !m.is_finite() || m == 0.0 {
                return None;
            }
            let v = (a[0] / m) * (a[0] / m) + 2.0 * (a[1] / m) * (a[2] / m);
            (v >= 0.0).then(|| m * v.sqrt())
        },
        "eng.current_divider_two" => |a| Some(a[0] * ((a[2] / 2.0) / (a[1] / 2.0 + a[2] / 2.0))),
        "eng.resistance_parallel" | "eng.capacitance_series" => return Some(reciprocal_sum(op, args)),
        "eng.resistance_series" | "eng.capacitance_parallel" => return Some(sized(op, args)),
        // electrical (theme v2.7)
        "elec.parallel_two" => return Some(nonneg_then(op, args, &[0, 1], |a| {
            let (lo, hi) = (a[0].min(a[1]), a[0].max(a[1]));
            Some(lo / (1.0 + lo / hi))
        })),
        "elec.current_divider_r1" => return Some(nonneg_then(op, args, &[1, 2], |a| Some(a[0] * ((a[2] / 2.0) / (a[1] / 2.0 + a[2] / 2.0))))),
        "elec.voltage_divider" => |a| Some(a[0] * ((a[2] / 2.0) / (a[1] / 2.0 + a[2] / 2.0))),
        "elec.transformer_voltage" => |a| [a[0] * (a[2] / a[1]), (a[0] / a[1]) * a[2]].into_iter().find(|y| y.is_finite() && *y != 0.0),
        "elec.resonant_frequency" => |a| Some((1.0 / TAU) / a[0].sqrt() / a[1].sqrt()),
        "elec.wire_area" => |a| Some(std::f64::consts::PI * (a[0] / 2.0) * (a[0] / 2.0)),
        "elec.coulomb_force" => return Some(inverse_square(op, args, 2, |a| Some(COULOMB_K * (a[0] / a[2]) * (a[1] / a[2])))),
        "elec.electric_field_point" => return Some(inverse_square(op, args, 1, |a| Some(COULOMB_K * (a[0] / a[1]) / a[1]))),
        "xfmr.rogowski_factor" => return Some(rogowski(op, args)),
        "xfmr.dowell_foil_ac_factor" => return Some(dowell(op, args)),
        // heat, fluids and chemistry (theme v2.8)
        "thermo.wien_peak" => return Some(recompute(op, args, |a| Some(WIEN_B / a[0]))),
        "thermo.stefan_flux" => return Some(recompute(op, args, |a| Some(fourth_power(a[0] * SIGMA, a[1])))),
        "thermo.blackbody_power" => return Some(recompute(op, args, |a| Some(fourth_power(SIGMA * a[0], a[1])))),
        "thermo.radiation" => return Some(recompute(op, args, |a| Some(radiation(a[0] * SIGMA * a[1], a[2], a[3])))),
        "thermo.fourier_number" => return Some(fourier(op, args)),
        "thermo.celsius_to_rankine" => |a| Some(((a[0] + 273.15) / 5.0) * 9.0),
        "thermo.rankine_to_celsius" => |a| Some((a[0] / 9.0) * 5.0 - 273.15),
        "fluid.orifice_flow" => return Some(refuse_negative(op, args, &[2, 3])),
        "fluid.terminal_velocity_stokes" => return Some(refuse_negative(op, args, &[0])),
        "fluid.area" => return Some(refuse_negative(op, args, &[0, 1])),
        "thermo.thermal_resistance" => return Some(refuse_negative(op, args, &[0])),
        "chem.moles_from_mass" => return Some(refuse_negative(op, args, &[0])),
        "chem.dilution_v2" | "chem.dilution_c2" => return Some(refuse_negative(op, args, &[0, 1])),
        _ => return None,
    };
    Some(with_fallback(op, args, alt))
}

/// The Coulomb constant of the frozen code (src/electrical.rs).
const COULOMB_K: f64 = 8.9875517923e9;

/// Resistances must be >= 0 (a negative one passed when the sum was positive).
fn nonneg_then(op: &str, args: &[Value], idx: &[usize], alt: fn(&[f64]) -> Option<f64>) -> Result<Value, &'static str> {
    if let Some(a) = numbers(args) {
        if a.len() > *idx.iter().max().unwrap() && idx.iter().any(|&i| a[i] < 0.0) {
            return Err("DOMAIN");
        }
    }
    with_fallback(op, args, alt)
}

/// k q / r^n with r > 0: a negative distance passed through r^2, and r^2
/// underflowed to 0 (DOMAIN) for a valid r near 1e-170.
fn inverse_square(op: &str, args: &[Value], r_at: usize, alt: fn(&[f64]) -> Option<f64>) -> Result<Value, &'static str> {
    let Some(a) = numbers(args) else { return engine_v14::execute(op, args) };
    if a.len() != r_at + 1 {
        return engine_v14::execute(op, args);
    }
    if a[r_at] < 0.0 {
        return Err("DOMAIN");
    }
    match engine_v14::execute(op, args) {
        Err("DOMAIN") if a[r_at] > 0.0 && a.iter().all(|x| x.is_finite()) => match alt(&a) {
            Some(y) if y.is_finite() => Ok(json!(y)),
            _ => Err("NONFINITE"),
        },
        _ => with_fallback(op, args, alt),
    }
}

/// Rogowski factor 1 - (1 - e^-r)/r, r = pi h / w: below r = 1 by its
/// alternating series sum (-1)^(n+1) r^n / (n+1)! (the closed form cancelled:
/// h/w = 1e-17 was NONFINITE, 1e-8 lost 9 digits).
fn rogowski(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute(op, args);
    if matches!(frozen, Err(e) if e != "NONFINITE") {
        return frozen;
    }
    let (Some(h), Some(w)) = (args[0].as_f64(), args[1].as_f64()) else { return frozen };
    let r = std::f64::consts::PI * h / w;
    if !(r < 1.0) || r <= 0.0 {
        return frozen;
    }
    let (mut term, mut sum, mut n) = (r / 2.0, 0.0f64, 1.0f64);
    while term != 0.0 && term.abs() > f64::EPSILON * sum.abs() * 0.25 {
        sum += term;
        n += 1.0;
        term *= -r / (n + 1.0);
    }
    Ok(json!(sum))
}

/// Dowell's foil factor below x = 2 from the power series of its four
/// hyperbolic-trigonometric combinations, whose terms are all positive
/// (the closed form cancelled between x = 1e-3 and about 0.01).
fn dowell(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute(op, args);
    if matches!(frozen, Err(e) if e != "NONFINITE") {
        return frozen;
    }
    let (Some(t), Some(d), Some(m)) = (args[0].as_f64(), args[1].as_f64(), args[2].as_u64()) else { return frozen };
    let x = t / d;
    if !(x < 2.0) || x <= 0.0 {
        return frozen;
    }
    // sum over k of y^(4k + p) / (4k + p)!
    let series = |y: f64, p: i32| {
        let mut term = 1.0;
        for j in 1..=p {
            term *= y / j as f64;
        }
        let (mut sum, mut k) = (0.0f64, p);
        while term != 0.0 && term > f64::EPSILON * sum * 0.25 {
            sum += term;
            for _ in 0..4 {
                k += 1;
                term *= y / k as f64;
            }
        }
        sum
    };
    let m = m as f64;
    let skin = x * series(2.0 * x, 1) / series(2.0 * x, 2);
    let proximity = (2.0 / 3.0) * (m * m - 1.0) * x * series(x, 3) / series(x, 0);
    let factor = skin + proximity;
    if factor.is_finite() && factor >= 1.0 { Ok(json!(factor)) } else { frozen }
}

/// Exact SI 2019 values (h, c, k exact): sigma = 2 pi^5 k^4 / (15 h^3 c^2) and
/// Wien's b = h c / (k x), x = 5 (1 - e^-x). The frozen code used 10-digit
/// truncations (relative errors 3.3e-11 and 6.4e-11).
const SIGMA: f64 = 5.670374419184429e-8;
const WIEN_B: f64 = 2.8977719551851727e-3;

/// Validation by the frozen code, value by `alt`.
fn recompute(op: &str, args: &[Value], alt: fn(&[f64]) -> Option<f64>) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute(op, args);
    if matches!(frozen, Err(e) if e != "NONFINITE") {
        return frozen;
    }
    let Some(a) = numbers(args) else { return frozen };
    match alt(&a) {
        Some(y) if y.is_finite() => Ok(json!(y)),
        Some(_) => Err("NONFINITE"),
        None => frozen,
    }
}

/// c t^4 multiplied in an order that keeps the partial products in range.
fn fourth_power(c: f64, t: f64) -> f64 {
    let t2 = t * t;
    if t2.is_finite() && (c * t2).is_finite() && c * t2 != 0.0 { c * t2 * t2 } else { c * t * t * t * t }
}

/// c (t^4 - s^4) as c (t - s)(t + s)(t^2 + s^2) on values scaled by max(t, s)
/// (t = s = 1e80 was inf - inf).
fn radiation(c: f64, t: f64, s: f64) -> f64 {
    let m = t.max(s);
    if m == 0.0 {
        return 0.0;
    }
    let (x, y) = (t / m, s / m);
    let d = (x - y) * (x + y) * (x * x + y * y);
    if d == 0.0 {
        return 0.0;
    }
    fourth_power(c * d, m)
}

/// alpha t / L^2 with L^2 not formed (L = 1e-170 underflowed to a DOMAIN error).
fn fourier(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute(op, args);
    let Some(a) = numbers(args) else { return frozen };
    let underflow = a.len() == 3 && a[0] >= 0.0 && a[1] >= 0.0 && a[2] > 0.0 && a.iter().all(|x| x.is_finite());
    match frozen {
        Err("DOMAIN") | Err("NONFINITE") if underflow => {
            let y = [(a[0] / a[2]) * (a[1] / a[2]), a[0] * a[1] / a[2] / a[2]].into_iter().find(|y| y.is_finite() && *y != 0.0);
            y.map(|y| json!(y)).ok_or("NONFINITE")
        }
        _ => frozen,
    }
}

/// Physical magnitudes the frozen code let through negative (a length, a mass,
/// a concentration, a head) while its siblings refuse them.
fn refuse_negative(op: &str, args: &[Value], idx: &[usize]) -> Result<Value, &'static str> {
    if let Some(a) = numbers(args) {
        if a.len() > *idx.iter().max().unwrap() && idx.iter().any(|&i| a[i] < 0.0) {
            return Err("DOMAIN");
        }
    }
    engine_v14::execute(op, args)
}

fn numbers(args: &[Value]) -> Option<Vec<f64>> {
    args.iter().map(Value::as_f64).collect()
}

fn with_fallback(op: &str, args: &[Value], alt: fn(&[f64]) -> Option<f64>) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute(op, args);
    let Some(a) = numbers(args) else { return frozen };
    let broken = match &frozen {
        Err("NONFINITE") => true,
        Ok(v) => v.as_f64() == Some(0.0) && a.iter().any(|x| *x != 0.0),
        _ => false,
    };
    if !broken {
        return frozen;
    }
    match alt(&a) {
        Some(y) if y.is_finite() => Ok(json!(y)),
        _ => frozen,
    }
}

/// More than 100,000 values was EMPTY; it is LIMIT, like every other list.
fn sized(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    if args.first().and_then(Value::as_array).is_some_and(|a| a.len() > 100_000) {
        return Err("LIMIT");
    }
    engine_v14::execute(op, args)
}

/// 1 / sum(1/x), scaled by the smallest value so 1/x cannot overflow
/// (resistance_parallel([5e-324]) was 0).
fn reciprocal_sum(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    let frozen = sized(op, args)?;
    if frozen.as_f64() != Some(0.0) {
        return Ok(frozen);
    }
    let Some(x) = args.first().and_then(Value::as_array).and_then(|a| a.iter().map(Value::as_f64).collect::<Option<Vec<f64>>>()) else {
        return Ok(frozen);
    };
    let m = x.iter().copied().fold(f64::INFINITY, f64::min);
    if !(m > 0.0) {
        return Ok(frozen);
    }
    let s: f64 = x.iter().map(|v| m / v).sum();
    let y = m / s;
    if y.is_finite() { Ok(json!(y)) } else { Ok(frozen) }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("routed")
    }

    fn f(v: Result<Value, &'static str>) -> f64 {
        v.unwrap().as_f64().unwrap()
    }

    #[test]
    fn extreme_magnitudes() {
        // were 0, NONFINITE, NONFINITE, 0
        assert!((f(run("mech.spring_period", json!([1e-300, 1e300]))) / (TAU * 1e-300) - 1.0).abs() < 1e-15);
        assert!((f(run("mech.spring_period", json!([1e300, 1e-300]))) / (TAU * 1e300) - 1.0).abs() < 1e-15);
        assert_eq!(f(run("mech.centripetal_accel", json!([1e200, 1e200]))), 1e200);
        assert_eq!(f(run("mech.centripetal_accel", json!([1e-200, 1e-200]))), 1e-200);
        assert!((f(run("mech.rolling_rpm", json!([1e308, 1e308]))) - 60.0 / TAU).abs() < 1e-14);
        assert_eq!(f(run("phys.kinematic_v2", json!([1e200, 0, 0]))), 1e200);
        assert_eq!(f(run("eng.resistance_parallel", json!([[5e-324]]))), 5e-324);
        assert_eq!(f(run("eng.capacitance_series", json!([[1e-310, 1e-310]]))), 5e-311);
        assert_eq!(f(run("eng.current_divider_two", json!([1, 1e308, 1e308]))), 0.5);
        assert_eq!(run("eng.resistance_series", json!([vec![1.0; 100_001]])), Err("LIMIT"));
        assert_eq!(f(run("elec.parallel_two", json!([1e200, 1e200]))), 5e199);
        assert_eq!(run("elec.parallel_two", json!([-1, 3])), Err("DOMAIN"));
        assert_eq!(run("elec.coulomb_force", json!([1, 1, -1])), Err("DOMAIN"));
        assert!((f(run("xfmr.rogowski_factor", json!([1, 1e17]))) / (std::f64::consts::PI * 1e-17 / 2.0) - 1.0).abs() < 1e-15);
        assert_eq!(f(run("thermo.radiation", json!([1, 1, 1e80, 1e80]))), 0.0);
        assert!((f(run("thermo.fourier_number", json!([1e-300, 1, 1e-170]))) / 1e40 - 1.0).abs() < 1e-15);
        assert_eq!(run("fluid.area", json!([2, -1])), Err("DOMAIN"));
        assert!((f(run("xfmr.dowell_foil_ac_factor", json!([0.001, 1, 1]))) - (1.0 + 4e-12 / 45.0)).abs() < 1e-15);
        // ordinary inputs: the frozen value
        assert_eq!(run("mech.centripetal_accel", json!([3, 2])).unwrap(), engine_v14::execute("mech.centripetal_accel", &[json!(3), json!(2)]).unwrap());
    }
}
