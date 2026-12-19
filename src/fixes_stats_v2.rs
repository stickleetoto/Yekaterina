//! Defect fixes for frozen statistics and probability operations, found by
//! the v2.3 theme references (`verify/themes/stats_*.py`,
//! `docs/THEME_STATS.md`). Same principle as `fixes_v2`: the frozen
//! implementation stays untouched.

use serde_json::{json, Value};

use crate::advanced_probability::normal_cdf_std;
use crate::engine_v14;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "prob.normal_cdf" => normal_cdf(args),
        "stat.sum" => sum(args),
        "stat.mean" => mean(args),
        "stat.hmean" => hmean(args),
        "stat.unique_count" | "stat.ranks" | "stat.mode" | "stat.entropy" | "stat.frequency" | "stat.gini_impurity"
        | "stat.spearman" => engine_v14::execute(op, &without_negative_zero(args)),
        _ => scaled(op, args, scaling(op)?),
    };
    Some(result)
}

// ---------------------------------------------------------------- scaling

/// How an operation's result scales when its data list(s) are multiplied by
/// a power of two s (exact, so the frozen code computes the same value on
/// scaled data). `Degree(d)`: result x s^d for one list; `Each`: per-list
/// degrees for two independent lists; `Same(d)`: two lists scaled together.
#[derive(Clone, Copy)]
enum Rule {
    Degree(i32),
    Each(i32, i32),
    Same(i32),
}

fn scaling(op: &str) -> Option<Rule> {
    Some(match op {
        "stat.median" | "stat.percentile" | "stat.quantile" | "stat.q1" | "stat.q3" | "stat.iqr" | "stat.quartiles"
        | "stat.five_number" | "stat.mad" | "stat.median_abs_deviation" | "stat.std" | "stat.sample_std"
        | "stat.rms" | "stat.stderr" | "stat.center" | "stat.trimmed_mean" | "stat.winsorized_mean" => Rule::Degree(1),
        "stat.variance" | "stat.sample_variance" => Rule::Degree(2),
        "stat.zscore" | "stat.standardize_sample" | "stat.cv" | "stat.skewness" | "stat.kurtosis" | "stat.minmax" => {
            Rule::Degree(0)
        }
        "stat.correlation" => Rule::Each(0, 0),
        "stat.covariance" | "stat.sample_covariance" => Rule::Each(1, 1),
        "stat.residuals" => Rule::Same(1),
        _ => return None,
    })
}

/// Operations that divide by the spread: undefined for constant data. The
/// frozen code tested sd == 0.0 after an inexact mean, so [0.1, 0.1, 0.1] had
/// skewness -1 and z-scores of -1.
fn needs_spread(op: &str) -> bool {
    matches!(op, "stat.zscore" | "stat.standardize_sample" | "stat.skewness" | "stat.kurtosis" | "stat.correlation")
}

fn list(v: &Value) -> Option<Vec<f64>> {
    v.as_array()?.iter().map(Value::as_f64).collect()
}

/// x * 2^k without overflow in the factor.
fn ldexp(x: f64, k: i32) -> f64 {
    let half = k / 2;
    x * 2f64.powi(half) * 2f64.powi(k - half)
}

/// The exponent e with 2^(e-1) <= m < 2^e, for finite m > 0.
fn exponent(m: f64) -> i32 {
    m.log2().floor() as i32 + 1
}

fn largest(x: &[f64]) -> f64 {
    x.iter().fold(0.0f64, |a, v| a.max(v.abs()))
}

/// Outside 2^-500 .. 2^500 squares and sums overflow or underflow.
fn extreme(m: f64) -> bool {
    m > 2f64.powi(500) || (m > 0.0 && m < 2f64.powi(-500))
}

fn has_null(v: &Value) -> bool {
    match v {
        Value::Null => true,
        Value::Array(a) => a.iter().any(has_null),
        Value::Object(o) => o.values().any(has_null),
        _ => false,
    }
}

fn map_numbers(v: Value, f: &dyn Fn(f64) -> f64) -> Result<Value, &'static str> {
    Ok(match v {
        Value::Number(n) => {
            let y = f(n.as_f64().ok_or("TYPE")?);
            if !y.is_finite() {
                return Err("NONFINITE");
            }
            json!(y)
        }
        Value::Array(a) => Value::Array(a.into_iter().map(|x| map_numbers(x, f)).collect::<Result<_, _>>()?),
        other => other,
    })
}

fn scaled(op: &str, args: &[Value], rule: Rule) -> Result<Value, &'static str> {
    let lists: Vec<Option<Vec<f64>>> = args.iter().take(2).map(list).collect();
    let first = match lists.first() {
        Some(Some(x)) => x.clone(),
        _ => return engine_v14::execute(op, args),
    };
    let second = if matches!(rule, Rule::Each(..) | Rule::Same(_)) {
        match lists.get(1) {
            Some(Some(y)) => Some(y.clone()),
            _ => return engine_v14::execute(op, args),
        }
    } else {
        None
    };
    let frozen = engine_v14::execute(op, args);
    // Arity, type, size and EMPTY errors exactly as before.
    if frozen.as_ref().is_err_and(|e| *e != "NONFINITE" && *e != "DOMAIN") {
        return frozen;
    }
    if needs_spread(op) && !first.is_empty() {
        let constant = |x: &[f64]| x.iter().all(|v| *v == x[0]);
        if constant(&first) || second.as_ref().is_some_and(|y| !y.is_empty() && constant(y)) {
            return Err("DOMAIN");
        }
    }
    let (m1, m2) = (largest(&first), second.as_ref().map_or(0.0, |y| largest(y)));
    let broken = matches!(frozen, Err("NONFINITE")) || frozen.as_ref().is_ok_and(has_null);
    if !broken && !extreme(m1) && !extreme(m2) {
        return frozen;
    }
    if m1 == 0.0 && m2 == 0.0 {
        return frozen;
    }
    let e1 = if m1 > 0.0 { exponent(m1) } else { 0 };
    let e2 = match rule {
        Rule::Same(_) => e1.max(if m2 > 0.0 { exponent(m2) } else { 0 }),
        _ if m2 > 0.0 => exponent(m2),
        _ => 0,
    };
    let e1 = if let Rule::Same(_) = rule { e2 } else { e1 };
    let mut new_args = args.to_vec();
    new_args[0] = json!(first.iter().map(|v| ldexp(*v, -e1)).collect::<Vec<_>>());
    if let Some(y) = &second {
        new_args[1] = json!(y.iter().map(|v| ldexp(*v, -e2)).collect::<Vec<_>>());
    }
    let r = engine_v14::execute(op, &new_args)?;
    let k = match rule {
        Rule::Degree(d) | Rule::Same(d) => d * e1,
        Rule::Each(d1, d2) => d1 * e1 + d2 * e2,
    };
    map_numbers(r, &|v| ldexp(v, k))
}

// ---------------------------------------------------------------- sums and means

/// Neumaier's compensated sum: the frozen left-to-right sum gave 0 for
/// [1e16, 1, -1e16].
fn neumaier(x: &[f64]) -> f64 {
    let (mut s, mut c) = (0.0f64, 0.0f64);
    for &v in x {
        let t = s + v;
        c += if s.abs() >= v.abs() { (s - t) + v } else { (v - t) + s };
        s = t;
    }
    s + c
}

fn one_list(args: &[Value]) -> Result<Vec<f64>, &'static str> {
    if args.len() != 1 {
        return Err("ARG");
    }
    let x = list(&args[0]).ok_or("TYPE")?;
    if x.iter().any(|v| !v.is_finite()) {
        return Err("NONFINITE");
    }
    Ok(x)
}

fn sum(args: &[Value]) -> Result<Value, &'static str> {
    // Arity, types and limits exactly as before.
    let frozen = engine_v14::execute("stat.sum", args);
    if frozen.as_ref().is_err_and(|e| *e != "NONFINITE") {
        return frozen;
    }
    let s = neumaier(&one_list(args)?);
    if s.is_finite() { Ok(json!(s)) } else { Err("NONFINITE") }
}

/// Compensated mean; terms x / n when the sum itself would overflow
/// (mean([1e308, 1e308]) was NONFINITE).
fn mean(args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute("stat.mean", args);
    if frozen.as_ref().is_err_and(|e| *e != "NONFINITE") {
        return frozen;
    }
    let x = one_list(args)?;
    let n = x.len() as f64;
    let s = neumaier(&x);
    let m = if s.is_finite() { s / n } else { neumaier(&x.iter().map(|v| v / n).collect::<Vec<_>>()) };
    if m.is_finite() { Ok(json!(m)) } else { Err("NONFINITE") }
}

/// The harmonic mean is defined for positive values: [1, -2] gave 4, outside
/// the data. Tiny values whose reciprocals overflow are scaled.
fn hmean(args: &[Value]) -> Result<Value, &'static str> {
    let x = match one_list(args) {
        Ok(x) => x,
        Err(_) => return engine_v14::execute("stat.hmean", args),
    };
    if x.iter().any(|v| *v < 0.0) {
        return Err("DOMAIN");
    }
    let frozen = engine_v14::execute("stat.hmean", args);
    // The smallest value dominates a harmonic mean: when its reciprocal
    // overflows (frozen result 0 for positive data), scale by it.
    let smallest = x.iter().copied().fold(f64::INFINITY, f64::min);
    if !(frozen == Ok(json!(0.0)) && smallest > 0.0) {
        return frozen;
    }
    let e = exponent(smallest);
    let scaled_args = [json!(x.iter().map(|v| ldexp(*v, -e)).collect::<Vec<_>>())];
    let r = engine_v14::execute("stat.hmean", &scaled_args)?;
    map_numbers(r, &|v| ldexp(v, e))
}

/// -0.0 and 0.0 are one value (the frozen tables keyed on the bit pattern:
/// unique_count([0.0, -0.0]) was 2).
fn without_negative_zero(args: &[Value]) -> Vec<Value> {
    fn fix(v: &Value) -> Value {
        match v {
            Value::Number(n) if n.as_f64() == Some(0.0) && n.as_f64().is_some_and(|x| x.is_sign_negative()) => json!(0.0),
            Value::Array(a) => Value::Array(a.iter().map(fix).collect()),
            other => other.clone(),
        }
    }
    args.iter().map(fix).collect()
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

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("routed")
    }

    #[test]
    fn extreme_data_are_scaled() {
        // were NONFINITE, NONFINITE, NONFINITE, [null, null, null], NONFINITE
        assert_eq!(run("stat.mean", json!([[1e308, 1e308]])).unwrap(), json!(1e308));
        assert_eq!(run("stat.median", json!([[1e308, 1e308]])).unwrap(), json!(1e308));
        assert_eq!(run("stat.percentile", json!([[-1e308, 1e308], 50])).unwrap(), json!(0.0));
        assert_eq!(run("stat.quartiles", json!([[-1e308, 1e308]])).unwrap(), json!([-5e307, 0.0, 5e307]));
        assert_eq!(run("stat.std", json!([[1e200, -1e200]])).unwrap(), json!(1e200));
        // were [0, -0], 0, 0
        assert_eq!(run("stat.zscore", json!([[1e200, -1e200]])).unwrap(), json!([1.0, -1.0]));
        let sd = run("stat.std", json!([[1e-200, 2e-200, 3e-200, 4e-200]])).unwrap().as_f64().unwrap();
        assert!((sd / 1.118033988749895e-200 - 1.0).abs() < 1e-15, "{sd}");
        let cv = run("stat.cv", json!([[1e-320, 2e-320]])).unwrap().as_f64().unwrap();
        assert!((cv - 1.0 / 3.0).abs() < 1e-3, "{cv}"); // subnormal inputs carry few bits
        // overflowing true results stay errors
        assert_eq!(run("stat.variance", json!([[1e200, -1e200]])), Err("NONFINITE"));
        // ordinary data: the frozen result unchanged
        assert_eq!(run("stat.std", json!([[2, 4, 4, 4, 5, 5, 7, 9]])).unwrap(), json!(2.0));
    }

    #[test]
    fn constant_data_have_no_spread() {
        // were -1, -2 and [-1, -1, -1]
        assert_eq!(run("stat.skewness", json!([[0.1, 0.1, 0.1]])), Err("DOMAIN"));
        assert_eq!(run("stat.kurtosis", json!([[0.1, 0.1, 0.1]])), Err("DOMAIN"));
        assert_eq!(run("stat.zscore", json!([[0.1, 0.1, 0.1]])), Err("DOMAIN"));
        assert_eq!(run("stat.correlation", json!([[0.1, 0.1, 0.1], [1, 2, 3]])), Err("DOMAIN"));
    }

    #[test]
    fn sums_means_and_zeros() {
        assert_eq!(run("stat.sum", json!([[1e16, 1, -1e16]])).unwrap(), json!(1.0)); // was 0
        assert_eq!(run("stat.sum", json!([[1e308, 1e308]])), Err("NONFINITE"));
        assert_eq!(run("stat.hmean", json!([[1, -2]])), Err("DOMAIN")); // was 4
        assert_eq!(run("stat.hmean", json!([[5e-324]])).unwrap(), json!(5e-324)); // was 0
        assert_eq!(run("stat.unique_count", json!([[0.0, -0.0]])).unwrap(), json!(1)); // was 2
        assert_eq!(run("stat.ranks", json!([[0.0, -0.0]])).unwrap(), json!([1.5, 1.5]));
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
