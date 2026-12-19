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
        _ => return None,
    };
    Some(with_fallback(op, args, alt))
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
        // ordinary inputs: the frozen value
        assert_eq!(run("mech.centripetal_accel", json!([3, 2])).unwrap(), engine_v14::execute("mech.centripetal_accel", &[json!(3), json!(2)]).unwrap());
    }
}
