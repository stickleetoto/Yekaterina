//! Defect fixes for frozen statistics and probability operations, found by
//! the v2.3 theme references (`verify/themes/stats_*.py`,
//! `docs/THEME_STATS.md`). Same principle as `fixes_v2`: the frozen
//! implementation stays untouched.

use serde_json::{json, Value};

use crate::advanced_probability::normal_cdf_std;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "prob.normal_cdf" => normal_cdf(args),
        _ => return None,
    };
    Some(result)
}

fn num(v: &Value) -> Result<f64, &'static str> {
    v.as_f64().ok_or("TYPE")
}

/// The frozen version used the Abramowitz-Stegun 7.1.26 erf (error ~1e-7),
/// so it disagreed with `prob.normal_sf` and lost the lower tail entirely
/// (normal_cdf(-10) was 0). Now 0.5 erfc(-z / sqrt 2), as `normal_sf` and the
/// inference operations already use.
fn normal_cdf(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 3 {
        return Err("ARG");
    }
    let (x, mu, sd) = (num(&args[0])?, num(&args[1])?, num(&args[2])?);
    if sd <= 0.0 {
        return Err("DOMAIN");
    }
    let p = normal_cdf_std((x - mu) / sd);
    if p.is_finite() { Ok(json!(p)) } else { Err("NONFINITE") }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn cdf(x: f64) -> f64 {
        normal_cdf(&[json!(x), json!(0), json!(1)]).unwrap().as_f64().unwrap()
    }

    #[test]
    fn normal_cdf_is_accurate_in_both_tails() {
        // scipy.stats.norm.cdf
        assert!((cdf(1.96) - 0.9750021048517795).abs() < 1e-16);
        // mpmath: 7.619853024160526e-24; erfc in the far tail is good to ~1e-14
        assert!((cdf(-10.0) / 7.619853024160526e-24 - 1.0).abs() < 2e-14); // was 0
        assert!((cdf(-1.0) - 0.15865525393145707).abs() < 1e-16);
        assert_eq!(cdf(0.0), 0.5);
        assert_eq!(normal_cdf(&[json!(0), json!(0), json!(0)]), Err("DOMAIN"));
    }
}
