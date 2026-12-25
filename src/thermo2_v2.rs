//! Theme v2.20 Thermodynamics 2 (`docs/THEME_THERMO2.md`): ideal gas by mass,
//! vapour pressure and moist air.
//!
//! Saturation over water and ice is the Magnus form of the WMO Guide
//! (WMO-No. 8), without the enhancement factor of moist air (0.4 % at sea
//! level). Relative humidity is always over liquid water.

use serde_json::{json, Value};

use crate::thermo_v2::{arity, finite, nonneg, num, positive};

const R: f64 = 8.31446261815324;
const M_AIR: f64 = 28.966;
const M_WATER: f64 = 18.015268;
const SEA_LEVEL: f64 = 101_325.0;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "thermo.ideal_gas_mass" => ideal_gas_mass(args),
        "thermo.clausius_clapeyron" => clausius_clapeyron(args),
        "thermo.antoine_pressure" => antoine_pressure(args),
        "thermo.antoine_temperature" => antoine_temperature(args),
        "thermo.saturation_vapor_pressure" => saturation_op(args),
        "thermo.dew_point" => dew_point(args),
        "thermo.relative_humidity" => relative_humidity(args),
        "thermo.humidity_ratio" => humidity_ratio(args),
        "thermo.moist_air_density" => moist_air_density(args),
        "thermo.wet_bulb" => wet_bulb(args),
        _ => return None,
    };
    Some(result.and_then(finite).map(|x| json!(x)))
}

/// a b / c (and more factors) without losing a product at the edge of the range:
/// the factors are kept as mantissa and exponent.
fn ratio(above: &[f64], below: &[f64]) -> f64 {
    let split = |x: f64| -> (f64, i32) {
        if x == 0.0 {
            return (0.0, 0);
        }
        let (x, shift) = if x.abs() < f64::MIN_POSITIVE { (x * 2f64.powi(64), -64) } else { (x, 0) };
        let e = ((x.to_bits() >> 52) & 0x7ff) as i32 - 1023;
        (x / 2f64.powi(e), e + shift)
    };
    let (mut m, mut e) = (1.0, 0);
    for &x in above {
        let (a, b) = split(x);
        (m, e) = (m * a, e + b);
    }
    for &x in below {
        let (a, b) = split(x);
        (m, e) = (m / a, e - b);
    }
    // two steps, so that a result near the ends is rounded once
    let half = (e / 2).clamp(-1000, 1000);
    m * 2f64.powi(half) * 2f64.powi((e - half).clamp(-1074, 1023))
}

fn ideal_gas_mass(args: &[Value]) -> Result<f64, &'static str> {
    arity(args, 4)?;
    let (p, v, t, m) = (nonneg(&args[0])?, nonneg(&args[1])?, positive(&args[2])?, positive(&args[3])?);
    Ok(ratio(&[p, v, m], &[R * 1000.0, t]))
}

fn clausius_clapeyron(args: &[Value]) -> Result<f64, &'static str> {
    arity(args, 4)?;
    let (p1, t1, t2, l) = (nonneg(&args[0])?, positive(&args[1])?, positive(&args[2])?, num(&args[3])?);
    if p1 == 0.0 {
        return Ok(0.0);
    }
    // 1/t1 - 1/t2 as one quotient: exact difference for close temperatures
    let x = ratio(&[l, t2 - t1], &[R, t1, t2]);
    // p1 e^x, also where e^x alone leaves the range
    Ok(p1 * (x / 2.0).exp() * (x / 2.0).exp())
}

fn antoine_pressure(args: &[Value]) -> Result<f64, &'static str> {
    arity(args, 4)?;
    let [a, b, c, t] = four(args)?;
    let s = c + t;
    if s <= 0.0 {
        return Err("DOMAIN");
    }
    Ok(10f64.powf(a - b / s))
}

fn antoine_temperature(args: &[Value]) -> Result<f64, &'static str> {
    arity(args, 4)?;
    let [a, b, c, p] = four(args)?;
    if p <= 0.0 {
        return Err("DOMAIN");
    }
    let s = a - p.log10();
    if s == 0.0 || b == 0.0 || (s > 0.0) != (b > 0.0) {
        return Err("DOMAIN");
    }
    Ok(b / s - c)
}

fn four(args: &[Value]) -> Result<[f64; 4], &'static str> {
    Ok([num(&args[0])?, num(&args[1])?, num(&args[2])?, num(&args[3])?])
}

// --------------------------------------------------------------- moist air

const WATER: (f64, f64) = (17.62, 243.12);
const ICE: (f64, f64) = (22.46, 272.62);

fn saturation((b, c): (f64, f64), t: f64) -> f64 {
    611.2 * (b * t / (c + t)).exp()
}

fn air_temperature(v: &Value) -> Result<f64, &'static str> {
    let t = num(v)?;
    if (-45.0..=60.0).contains(&t) { Ok(t) } else { Err("DOMAIN") }
}

fn humidity(v: &Value) -> Result<f64, &'static str> {
    let rh = num(v)?;
    if (0.0..=100.0).contains(&rh) { Ok(rh) } else { Err("DOMAIN") }
}

/// temperature, relative humidity, pressure (default sea level), vapour pressure
fn air(args: &[Value]) -> Result<(f64, f64, f64, f64), &'static str> {
    if !(2..=3).contains(&args.len()) {
        return Err("ARG");
    }
    let (t, rh) = (air_temperature(&args[0])?, humidity(&args[1])?);
    let p = args.get(2).map_or(Ok(SEA_LEVEL), positive)?;
    Ok((t, rh, p, rh / 100.0 * saturation(WATER, t)))
}

fn saturation_op(args: &[Value]) -> Result<f64, &'static str> {
    if !(1..=2).contains(&args.len()) {
        return Err("ARG");
    }
    let t = num(&args[0])?;
    let over = args.get(1).map_or(Ok("water"), |v| v.as_str().ok_or("TYPE"))?;
    let (formula, low, high) = match over {
        "water" => (WATER, -45.0, 60.0),
        "ice" => (ICE, -65.0, 0.0),
        _ => return Err("NAME"),
    };
    if (low..=high).contains(&t) { Ok(saturation(formula, t)) } else { Err("DOMAIN") }
}

fn dew_point(args: &[Value]) -> Result<f64, &'static str> {
    arity(args, 2)?;
    let (t, rh) = (air_temperature(&args[0])?, humidity(&args[1])?);
    if rh == 0.0 {
        return Err("DOMAIN");
    }
    let (b, c) = WATER;
    // With y = b t / (c + t) and l = ln(rh / 100), the answer c (y + l) / (b - y - l)
    // is t less a term that vanishes with l: no rounding left at saturation.
    let l = if rh > 50.0 { ((rh - 100.0) / 100.0).ln_1p() } else { rh.ln() - 100f64.ln() };
    let y = b * t / (c + t);
    Ok(t + l * (c + t) / (b - y - l))
}

fn relative_humidity(args: &[Value]) -> Result<f64, &'static str> {
    arity(args, 2)?;
    let (t, d) = (air_temperature(&args[0])?, air_temperature(&args[1])?);
    if d > t {
        return Err("DOMAIN");
    }
    let (b, c) = WATER;
    Ok(100.0 * (b * c * (d - t) / ((c + d) * (c + t))).exp())
}

fn humidity_ratio(args: &[Value]) -> Result<f64, &'static str> {
    let (_, _, p, e) = air(args)?;
    if p <= e {
        return Err("DOMAIN");
    }
    Ok(M_WATER / M_AIR * e / (p - e))
}

fn moist_air_density(args: &[Value]) -> Result<f64, &'static str> {
    let (t, _, p, e) = air(args)?;
    if p <= e {
        return Err("DOMAIN");
    }
    Ok(((p - e) * (M_AIR / 1000.0) + e * (M_WATER / 1000.0)) / (R * (t + 273.15)))
}

fn wet_bulb(args: &[Value]) -> Result<f64, &'static str> {
    let (t, rh, p, e) = air(args)?;
    if p < e {
        return Err("DOMAIN");
    }
    if rh == 100.0 {
        return Ok(t);
    }
    // excess(x) grows with x from below 0 to es(t) - e >= 0 at x = t.
    let slope = 6.53e-4 * p;
    let excess = |x: f64| saturation(WATER, x) - slope * (1.0 + 0.000944 * x) * (t - x) - e;
    let (mut low, mut high) = (-WATER.1, t);
    let mut x = t;
    for step in 0..200 {
        let y = excess(x);
        if y == 0.0 {
            return Ok(x);
        }
        if y > 0.0 { high = x } else { low = x }
        let rise = saturation(WATER, x) * WATER.0 * WATER.1 / (WATER.1 + x).powi(2)
            + slope * (1.0 + 0.000944 * (2.0 * x - t));
        let newton = x - y / rise;
        // Near a vacuum Newton creeps along the exponential: halve instead.
        let next = if step < 20 && newton > low && newton < high { newton } else { low + (high - low) / 2.0 };
        if (next - x).abs() <= 1e-14 * t.abs().max(1.0) || next == low || next == high {
            return Ok(next);
        }
        x = next;
    }
    Ok(x)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<f64, &'static str> {
        execute(op, args.as_array().unwrap()).unwrap().map(|v| v.as_f64().unwrap())
    }

    fn near(a: Result<f64, &'static str>, b: f64, tol: f64) {
        assert!((a.unwrap() - b).abs() <= tol, "{a:?} {b}");
    }

    #[test]
    fn known_values() {
        near(run("thermo.ideal_gas_mass", json!([101325, 2, 288.15, 28.9644])), 2.45, 2e-4);
        near(run("thermo.saturation_vapor_pressure", json!([20])), 2333.0, 5.0);
        near(run("thermo.saturation_vapor_pressure", json!([-10, "ice"])), 259.9, 0.5);
        // water, 1 to 100 C, mmHg
        near(run("thermo.antoine_pressure", json!([8.07131, 1730.63, 233.426, 100])), 760.0, 0.2);
        near(run("thermo.antoine_temperature", json!([8.07131, 1730.63, 233.426, 760])), 100.0, 0.01);
        assert!(run("thermo.moist_air_density", json!([20, 100])).unwrap() < run("thermo.moist_air_density", json!([20, 0])).unwrap());
    }

    #[test]
    fn humidity_operations_agree() {
        for t in [-45.0, -10.0, 0.0, 20.0, 60.0] {
            assert_eq!(run("thermo.dew_point", json!([t, 100])), Ok(t));
            assert_eq!(run("thermo.wet_bulb", json!([t, 100])), Ok(t));
            for rh in [60.0, 99.9999999] {
                let d = run("thermo.dew_point", json!([t, rh])).unwrap();
                if d >= -45.0 {
                    near(run("thermo.relative_humidity", json!([t, d])), rh, 1e-11);
                }
                let w = run("thermo.wet_bulb", json!([t, rh])).unwrap();
                assert!(w <= t && (t < 0.0 || w >= d), "{t} {rh}: {d} {w}");
            }
        }
        assert_eq!(run("thermo.dew_point", json!([20, 0])), Err("DOMAIN"));
        assert_eq!(run("thermo.humidity_ratio", json!([60, 100, 1000])), Err("DOMAIN"));
    }

    #[test]
    fn products_at_the_edge_of_the_range() {
        near(run("thermo.ideal_gas_mass", json!([1e300, 1e300, 1e300, 1e-290])), 1e10 / 8314.46261815324, 1e-3);
        assert_eq!(run("thermo.ideal_gas_mass", json!([0, 1, 1, 1])), Ok(0.0));
        assert_eq!(run("thermo.ideal_gas_mass", json!([1e300, 1e300, 1, 1])), Err("NONFINITE"));
    }
}
