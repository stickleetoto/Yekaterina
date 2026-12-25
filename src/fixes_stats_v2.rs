//! Defect fixes for frozen statistics and probability operations, found by
//! the v2.3 theme references (`verify/themes/stats_*.py`,
//! `docs/THEME_STATS.md`). Same principle as `fixes_v2`: the frozen
//! implementation stays untouched.

use serde_json::{json, Value};

use crate::advanced_probability::{normal_cdf_std, normal_sf_std};
use crate::dist_v2::{dbinom_raw, dgamma, dpois_raw};
use crate::engine_v14;
use crate::dist_large_v2::{f_tails, t_tail_large};
use crate::special_functions::{beta_inc_xy, gamma_p, gamma_q, log_beta_accurate};
use crate::stats_v2::{invert, invert_increasing};

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "prob.normal_cdf" => normal_cdf(args),
        "stat.sum" => sum(args),
        "stat.mean" => mean(args),
        "stat.hmean" => hmean(args),
        "stat.unique_count" | "stat.ranks" | "stat.mode" | "stat.entropy" | "stat.frequency" | "stat.gini_impurity"
        | "stat.spearman" => engine_v14::execute(op, &without_negative_zero(args)),
        "reg.kendall_tau" => kendall_tau(args),
        "test.mann_whitney_u" | "test.wilcoxon_signed_rank" => rank_test(op, args),
        "test.ks_normal" => ks_normal(args),
        "reg.sse" | "reg.residuals" | "reg.mse" | "reg.rmse" | "reg.mae" | "reg.standard_error" | "reg.slope_se"
        | "reg.slope_t" | "reg.slope_p" | "reg.slope_ci" | "reg.f_test" | "reg.linear_r2" => shifted_fit(op, args),
        "reg.polynomial" => polynomial(args),
        "reg.multiple" => multiple(args),
        "info.binary_entropy" => binary_entropy(args),
        "info.channel_capacity_bsc" => bsc_capacity(args),
        "info.shannon_capacity" => shannon_capacity(args),
        "prob.normal_interval" => normal_interval(args),
        "prob.t_pdf" | "prob.t_cdf" | "prob.t_sf" => t_dist(op, args),
        "prob.t_ppf" => t_ppf(args),
        "prob.chi2_ppf" => chi2_ppf(args),
        "prob.f_cdf" | "prob.f_sf" | "prob.f_ppf" => f_large(op, args)?,
        "prob.normal_ppf" => normal_ppf(args),
        "prob.exponential_cdf" => exponential_cdf(args),
        "prob.geometric_pmf" | "prob.geometric_cdf" => geometric(op, args),
        "prob.binary_entropy" => {
            engine_v14::execute(op, args).and_then(|_| Ok(json!(entropy_bits(one_number(args)?))))
        }
        "prob.binary_cross_entropy" => cross_entropy(args),
        "prob.kl_bernoulli" | "prob.js_bernoulli" => kl_js(op, args),
        "prob.binomial_pmf" | "prob.binomial_cdf" | "prob.poisson_pmf" | "prob.poisson_cdf"
        | "prob.negative_binomial_pmf" | "prob.hypergeometric_pmf" => discrete(op, args),
        "prob.gamma_pdf" | "prob.chi2_pdf" => gamma_pdf(op, args),
        "prob.weibull_pdf" => weibull_pdf(args),
        "prob.normalize_weights" => normalize_weights(args),
        "prob.uniform_mean" => uniform_mean(args),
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

// ---------------------------------------------------------------- tests and regression

/// Kendall's tau-b: (C - D) / sqrt((n0 - n1)(n0 - n2)), where n1 and n2 count
/// the pairs tied in x and in y. Pairs tied in both belong to both n1 and n2,
/// so they leave both factors; the frozen code added them to both
/// (tau_b([1,1,2,3],[1,1,2,2]) was 0.7303, scipy 0.8944).
fn kendall_tau(args: &[Value]) -> Result<Value, &'static str> {
    engine_v14::execute("reg.kendall_tau", args)?; // validation as before
    let (x, y) = (list(&args[0]).ok_or("TYPE")?, list(&args[1]).ok_or("TYPE")?);
    let n = x.len();
    let (mut c, mut d, mut tx, mut ty) = (0.0f64, 0.0f64, 0.0f64, 0.0f64);
    for i in 0..n {
        for j in i + 1..n {
            let (dx, dy) = (x[i] - x[j], y[i] - y[j]);
            if dx == 0.0 && dy == 0.0 {
                continue;
            }
            match (dx == 0.0, dy == 0.0) {
                (true, _) => tx += 1.0,
                (_, true) => ty += 1.0,
                _ if (dx > 0.0) == (dy > 0.0) => c += 1.0,
                _ => d += 1.0,
            }
        }
    }
    let den = ((c + d + tx) * (c + d + ty)).sqrt();
    if den == 0.0 {
        return Err("DEGENERATE");
    }
    Ok(json!((c - d) / den))
}

/// The continuity correction moves |U - mu| toward 0 by 1/2 and must stop
/// at 0: with U = mu the frozen z became +0.5/sigma (p 0.88 for identical
/// samples). The statistic is the smaller of the two, so z <= 0.
fn rank_test(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    let mut r = engine_v14::execute(op, args)?;
    if r.get("z").and_then(Value::as_f64).is_some_and(|z| z > 0.0) {
        r["z"] = json!(0.0);
        r["p"] = json!(1.0);
    }
    Ok(r)
}

/// For small lambda = sqrt(n) D the alternating Kolmogorov series converges
/// too slowly (100 terms gave p 0.867 where it is 1.0); below 1 the
/// theta-function form 1 - sqrt(2 pi)/lambda sum exp(-(2k-1)^2 pi^2 / (8
/// lambda^2)) converges in a few terms.
fn ks_normal(args: &[Value]) -> Result<Value, &'static str> {
    let mut r = engine_v14::execute("test.ks_normal", args)?;
    let n = args[0].as_array().map_or(0, Vec::len) as f64;
    let d = r.get("d").and_then(Value::as_f64).ok_or("TYPE")?;
    let lambda = n.sqrt() * d;
    if lambda < 1.0 {
        let p = if lambda <= 0.0 {
            1.0
        } else {
            let pi = std::f64::consts::PI;
            let cdf: f64 = (1..=20)
                .map(|k| {
                    let m = (2 * k - 1) as f64;
                    (-(m * m) * pi * pi / (8.0 * lambda * lambda)).exp()
                })
                .sum::<f64>()
                * (2.0 * pi).sqrt()
                / lambda;
            (1.0 - cdf).clamp(0.0, 1.0)
        };
        r["p"] = json!(p);
    }
    Ok(r)
}

fn mean_of(x: &[f64]) -> f64 {
    neumaier(x) / x.len() as f64
}

/// True when the values sit far from zero relative to their spread, where
/// y - (a + b x) cancels: x = 1e9 + i gave sse 0.16875008 instead of 0.16875.
fn offset(x: &[f64]) -> bool {
    let (lo, hi) = x.iter().fold((f64::INFINITY, f64::NEG_INFINITY), |(a, b), v| (a.min(*v), b.max(*v)));
    !x.is_empty() && lo.is_finite() && hi.is_finite() && lo.abs().max(hi.abs()) > 1e4 * (hi - lo)
}

/// Residual statistics of the fitted line do not change when x and y are
/// shifted, so far from zero they are computed on centred data.
fn shifted_fit(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute(op, args);
    let (Some(x), Some(y)) = (args.first().and_then(list), args.get(1).and_then(list)) else {
        return frozen;
    };
    if frozen.is_err() || !(offset(&x) || offset(&y)) {
        return frozen;
    }
    let (cx, cy) = (mean_of(&x), mean_of(&y));
    let mut shifted = args.to_vec();
    shifted[0] = json!(x.iter().map(|v| v - cx).collect::<Vec<_>>());
    shifted[1] = json!(y.iter().map(|v| v - cy).collect::<Vec<_>>());
    engine_v14::execute(op, &shifted)
}

/// Polynomial fit far from zero: the normal equations on raw x cancelled to
/// SINGULAR (x = 1e9 + i). Fit in t = x - c, then expand the polynomial in
/// (x - c) back to powers of x by repeated synthetic division (Taylor shift).
fn polynomial(args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute("reg.polynomial", args);
    let Some(x) = args.first().and_then(list) else { return frozen };
    if !offset(&x) || args.len() != 3 {
        return frozen;
    }
    let c = mean_of(&x);
    let mut shifted = args.to_vec();
    shifted[0] = json!(x.iter().map(|v| v - c).collect::<Vec<_>>());
    let r = engine_v14::execute("reg.polynomial", &shifted)?;
    let t: Vec<f64> = r.as_array().ok_or("TYPE")?.iter().map(|v| v.as_f64().ok_or("TYPE")).collect::<Result<_, _>>()?;
    // p(x) = sum t_k (x - c)^k, highest first; shift by -c.
    let mut a = t.clone();
    let n = a.len();
    for i in 0..n {
        for j in 1..n - i {
            a[j] -= c * a[j - 1];
        }
    }
    if a.iter().all(|v| v.is_finite()) { Ok(json!(a)) } else { Err("NONFINITE") }
}

/// Householder QR rank test on centred, unit-norm columns: a column whose
/// residual norm is below 1e-12 of the largest is a linear combination of the
/// others (condition number above 1e12). The frozen absolute pivot test
/// (1e-300) let a column three times another through with arbitrary
/// coefficients, and cancelled genuine columns far from zero to SINGULAR.
fn collinear(cols: &[Vec<f64>]) -> bool {
    let p = cols.len();
    let m = cols.first().map_or(0, Vec::len);
    let mut a: Vec<Vec<f64>> = cols.to_vec();
    for col in a.iter_mut() {
        let norm = col.iter().map(|v| v * v).sum::<f64>().sqrt();
        if norm == 0.0 {
            return true;
        }
        col.iter_mut().for_each(|v| *v /= norm);
    }
    for k in 0..p {
        // the largest remaining column norm below row k
        let norm = a[k][k..].iter().map(|v| v * v).sum::<f64>().sqrt();
        if norm < 1e-12 || k >= m {
            return true;
        }
        let alpha = if a[k][k] > 0.0 { -norm } else { norm };
        let mut v: Vec<f64> = a[k][k..].to_vec();
        v[0] -= alpha;
        let vn = v.iter().map(|x| x * x).sum::<f64>();
        if vn == 0.0 {
            continue;
        }
        for col in a.iter_mut().skip(k) {
            let dot: f64 = col[k..].iter().zip(&v).map(|(x, y)| x * y).sum();
            let f = 2.0 * dot / vn;
            for (x, y) in col[k..].iter_mut().zip(&v) {
                *x -= f * y;
            }
        }
    }
    false
}

/// Multiple regression on centred columns (coefficients, r2, sse and the
/// standard errors are unchanged by centring; the intercept is moved back).
fn multiple(args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute("reg.multiple", args);
    if args.len() != 2 {
        return frozen;
    }
    let Some(rows) = args[0].as_array() else { return frozen };
    let Some(y) = list(&args[1]) else { return frozen };
    let rows: Option<Vec<Vec<f64>>> = rows.iter().map(list).collect();
    let Some(rows) = rows else { return frozen };
    let p = rows.first().map_or(0, Vec::len);
    if p == 0 || rows.iter().any(|r| r.len() != p) || rows.len() != y.len() {
        return frozen;
    }
    let cols: Vec<Vec<f64>> = (0..p).map(|j| rows.iter().map(|r| r[j]).collect()).collect();
    let means: Vec<f64> = cols.iter().map(|c| mean_of(c)).collect();
    let centred: Vec<Vec<f64>> = cols.iter().zip(&means).map(|(c, m)| c.iter().map(|v| v - m).collect()).collect();
    if matches!(frozen, Err(e) if e != "SINGULAR") {
        return frozen;
    }
    if collinear(&centred) {
        return Err("SINGULAR");
    }
    let cy = mean_of(&y);
    let shifted_rows: Vec<Vec<f64>> = (0..rows.len()).map(|i| centred.iter().map(|c| c[i]).collect()).collect();
    let shifted_y: Vec<f64> = y.iter().map(|v| v - cy).collect();
    let mut r = engine_v14::execute("reg.multiple", &[json!(shifted_rows), json!(shifted_y)])?;
    let b: Vec<f64> = r["coefficients"].as_array().ok_or("TYPE")?.iter().filter_map(Value::as_f64).collect();
    let a0 = r["intercept"].as_f64().ok_or("TYPE")?;
    let intercept = a0 + cy - b.iter().zip(&means).map(|(b, m)| b * m).sum::<f64>();
    r["intercept"] = json!(intercept);
    Ok(r)
}

// ---------------------------------------------------------------- information

fn one_number(args: &[Value]) -> Result<f64, &'static str> {
    if args.len() != 1 {
        return Err("ARG");
    }
    num(&args[0])
}

/// H(p) in bits with ln(1 - p) by ln_1p (binary_entropy(1e-20) was 2 % off).
fn entropy_bits(p: f64) -> f64 {
    let ln2 = std::f64::consts::LN_2;
    let a = if p > 0.0 { -p * p.ln() } else { 0.0 };
    let b = if p < 1.0 { -(1.0 - p) * (-p).ln_1p() } else { 0.0 };
    (a + b) / ln2
}

fn binary_entropy(args: &[Value]) -> Result<Value, &'static str> {
    engine_v14::execute("info.binary_entropy", args)?;
    Ok(json!(entropy_bits(one_number(args)?)))
}

/// B (1 - H(p)). Near p = 1/2, with p = 1/2 + d, 1 - H is computed as
/// ((1/2 + d) ln(1 + 2d) + (1/2 - d) ln(1 - 2d)) / ln 2 without cancellation
/// (it was 0 for p = 0.500000001).
fn bsc_capacity(args: &[Value]) -> Result<Value, &'static str> {
    engine_v14::execute("info.channel_capacity_bsc", args)?;
    let (b, p) = (num(&args[0])?, num(&args[1])?);
    let d = p - 0.5;
    let c = if d.abs() < 0.25 {
        ((0.5 + d) * (2.0 * d).ln_1p() + (0.5 - d) * (-2.0 * d).ln_1p()) / std::f64::consts::LN_2
    } else {
        1.0 - entropy_bits(p)
    };
    Ok(json!(b * c.max(0.0)))
}

/// B log2(1 + snr) by ln_1p (shannon_capacity(1, 1e-10) was 8e-8 off).
fn shannon_capacity(args: &[Value]) -> Result<Value, &'static str> {
    engine_v14::execute("info.shannon_capacity", args)?;
    let (b, snr) = (num(&args[0])?, num(&args[1])?);
    let c = b * snr.ln_1p() / std::f64::consts::LN_2;
    if c.is_finite() { Ok(json!(c)) } else { Err("NONFINITE") }
}

// ---------------------------------------------------------------- probability

fn frozen_error(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    match engine_v14::execute(op, args) {
        Err(e) if !matches!(e, "NONFINITE" | "LIMIT") => Some(Err(e)),
        _ => None,
    }
}

fn out(x: f64) -> Result<Value, &'static str> {
    if x.is_finite() { Ok(json!(x)) } else { Err("NONFINITE") }
}

/// P(a < X < b): erf for an interval near the mean, erfc on the side of a
/// tail, so neither a tiny interval nor a far one cancels
/// ([10, 20] standard deviations gave 0; [0, 1e-9] lost 5 digits).
fn normal_interval(args: &[Value]) -> Result<Value, &'static str> {
    if let Some(e) = frozen_error("prob.normal_interval", args) {
        return e;
    }
    let (a, b, mu, s) = (num(&args[0])?, num(&args[1])?, num(&args[2])?, num(&args[3])?);
    let (za, zb) = ((a - mu) / s, (b - mu) / s);
    let r2 = std::f64::consts::SQRT_2;
    let p = if za.abs() < 0.5 && zb.abs() < 0.5 {
        0.5 * (libm::erf(zb / r2) - libm::erf(za / r2))
    } else if za >= 0.0 {
        normal_sf_std(za) - normal_sf_std(zb)
    } else if zb <= 0.0 {
        normal_cdf_std(zb) - normal_cdf_std(za)
    } else {
        1.0 - normal_cdf_std(za) - normal_sf_std(zb)
    };
    out(p.max(0.0))
}

/// Student t with exact 1 - x: P(|T| < |t|) = I_{t^2/(df+t^2)}(1/2, df/2)
/// near the centre, the tail 1/2 I_{df/(df+t^2)}(df/2, 1/2) outside, both
/// with the complementary argument formed exactly; the density by
/// ln B(df/2, 1/2) without lgamma cancellation. (t_cdf(-1e-8, 4) was 0.5,
/// t_pdf(1, 1e15) was 4.97, t_cdf(-1.5, 1e10) 1.2e-7 off.)
fn t_cdf_value(t: f64, df: f64) -> f64 {
    let t2 = t * t;
    let (x, y) = (t2 / (df + t2), df / (df + t2));
    if t.abs() < 1.0 {
        let central = beta_inc_xy(0.5, df / 2.0, x, y);
        0.5 + 0.5 * central.copysign(t)
    } else {
        let tail = if df > 1e6 { t_tail_large(t.abs(), df) } else { 0.5 * beta_inc_xy(df / 2.0, 0.5, y, x) };
        if t < 0.0 { tail } else { 1.0 - tail }
    }
}

fn t_sf_value(t: f64, df: f64) -> f64 {
    t_cdf_value(-t, df)
}

fn t_dist(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    if let Some(e) = frozen_error(op, args) {
        return e;
    }
    let (t, df) = (num(&args[0])?, num(&args[1])?);
    out(match op {
        "prob.t_pdf" => {
            let ln = -(df + 1.0) / 2.0 * (t * t / df).ln_1p() - 0.5 * df.ln() - log_beta_accurate(df / 2.0, 0.5);
            ln.exp()
        }
        "prob.t_cdf" => t_cdf_value(t, df),
        _ => t_sf_value(t, df),
    })
}

/// Quantile by bracketing without a cap (t_ppf(1e-100, 1) = -3.2e99 was
/// DOMAIN), on the tail it belongs to.
fn t_ppf(args: &[Value]) -> Result<Value, &'static str> {
    // The frozen DOMAIN also meant "outside my bracket"; validate here.
    if args.len() != 2 {
        return Err("ARG");
    }
    let (p, df) = (num(&args[0])?, num(&args[1])?);
    if !(0.0..=1.0).contains(&p) || df.is_nan() || df <= 0.0 || !df.is_finite() {
        return engine_v14::execute("prob.t_ppf", args);
    }
    if p == 0.0 || p == 1.0 {
        return engine_v14::execute("prob.t_ppf", args);
    }
    if p == 0.5 {
        return Ok(json!(0.0));
    }
    let q = if p < 0.5 { p } else { 1.0 - p };
    // sf(t) = q on t >= 0, as an increasing function -sf (1 - q would round to 1).
    let t = invert_increasing(-q, |x| -t_sf_value(x, df), 0.0, f64::INFINITY)?;
    out(if p < 0.5 { -t } else { t })
}

/// The F distribution with a large degree of freedom (v2.21): from 1e4 up the
/// frozen code loses digits to 1 - x, and from about 1e17 its values mean
/// nothing. None: the frozen operation answers.
fn f_large(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let [first, d1, d2] = args else { return None };
    let (first, d1, d2) = (first.as_f64()?, d1.as_f64()?, d2.as_f64()?);
    if !(d1 > 0.0 && d2 > 0.0 && d1.max(d2) > 1e4 && first > 0.0) {
        return None;
    }
    if op != "prob.f_ppf" {
        let (cdf, sf) = f_tails(first, d1, d2);
        return Some(out_or_domain(if op == "prob.f_cdf" { cdf } else { sf }));
    }
    if first >= 1.0 {
        return None;
    }
    let quantile = invert(first, |f| f_tails(f, d1, d2).0, |f| f_tails(f, d1, d2).1, 0.0, f64::INFINITY);
    Some(quantile.and_then(out_or_domain))
}

fn out_or_domain(x: f64) -> Result<Value, &'static str> {
    if x.is_nan() { Err("DOMAIN") } else { out(x) }
}

/// 2 x the gamma(df/2) quantile, bisected to the last bit (the frozen fixed
/// 200 steps on [0, 25] could not go below 1.6e-59: chi2_ppf(1e-30, 1) was
/// 7.8e-60, true 1.6e-60).
fn chi2_ppf(args: &[Value]) -> Result<Value, &'static str> {
    if let Some(e) = frozen_error("prob.chi2_ppf", args) {
        return e;
    }
    let (p, df) = (num(&args[0])?, num(&args[1])?);
    if p == 0.0 || p == 1.0 {
        return engine_v14::execute("prob.chi2_ppf", args);
    }
    let k = df / 2.0;
    out(2.0 * invert(p, |x| gamma_p(k, x), |x| gamma_q(k, x), 0.0, f64::INFINITY)?)
}

/// Below 1e-290 the frozen Halley step overflowed (normal_ppf(5e-324) was
/// DOMAIN, true -38.47); there the quantile is bisected on the cdf.
fn normal_ppf(args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute("prob.normal_ppf", args);
    if args.len() != 3 {
        return frozen;
    }
    let (p, mu, s) = (num(&args[0])?, num(&args[1])?, num(&args[2])?);
    let tail = if p > 0.0 && p < 1e-290 {
        Some(-1.0)
    } else if p < 1.0 && 1.0 - p < 1e-290 && 1.0 - p > 0.0 {
        Some(1.0)
    } else {
        None
    };
    let (Some(sign), true) = (tail, s > 0.0) else { return frozen };
    let q = if sign < 0.0 { p } else { 1.0 - p };
    // Newton on ln Phi(z) = ln q with the asymptotic series
    // ln Phi(z) = -z^2/2 - ln(-z) - ln sqrt(2 pi) + ln(1 - 1/z^2 + 3/z^4 - 15/z^6 + 105/z^8)
    // (z < -37 here, so the series is exact to f64).
    let lq = q.ln();
    let ln_phi = |z: f64| {
        let w = 1.0 / (z * z);
        -0.5 * z * z - (-z).ln() - 0.918_938_533_204_672_8 + (w * (-1.0 + w * (3.0 + w * (-15.0 + w * 105.0)))).ln_1p()
    };
    let mut z = -(-2.0 * lq).sqrt();
    for _ in 0..50 {
        let f = ln_phi(z) - lq;
        let h = 1e-6;
        let d = (ln_phi(z + h) - ln_phi(z - h)) / (2.0 * h);
        let step = f / d;
        z -= step;
        if step.abs() < 1e-15 * z.abs() {
            break;
        }
    }
    out(mu + s * sign * -z)
}

fn exponential_cdf(args: &[Value]) -> Result<Value, &'static str> {
    if let Some(e) = frozen_error("prob.exponential_cdf", args) {
        return e;
    }
    let (x, rate) = (num(&args[0])?, num(&args[1])?);
    out(if x < 0.0 { 0.0 } else { -(-rate * x).exp_m1() }) // 1 - e^-rx lost 1e-300
}

fn geometric(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    if let Some(e) = frozen_error(op, args) {
        return e;
    }
    let k = args[0].as_u64().ok_or("TYPE")? as f64;
    let p = num(&args[1])?;
    let l = (-p).ln_1p();
    out(if op == "prob.geometric_cdf" { -(k * l).exp_m1() } else { p * ((k - 1.0) * l).exp() })
}

fn cross_entropy(args: &[Value]) -> Result<Value, &'static str> {
    if let Some(e) = frozen_error("prob.binary_cross_entropy", args) {
        return e;
    }
    let (y, p) = (num(&args[0])?, num(&args[1])?);
    let a = if y > 0.0 { y * p.ln() } else { 0.0 };
    let b = if y < 1.0 { (1.0 - y) * (-p).ln_1p() } else { 0.0 };
    out(-(a + b))
}

/// (1 + u) ln(1 + u) - u, accurate for small u (u^2/2 - u^3/6 + ...).
fn g(u: f64) -> f64 {
    if u == -1.0 {
        return 1.0;
    }
    if u.abs() < 0.1 {
        let (mut term, mut sum, mut k) = (u * u, 0.0f64, 2.0f64);
        loop {
            let add = term / (k * (k - 1.0));
            sum += if (k as i64) % 2 == 0 { add } else { -add };
            if add.abs() <= f64::EPSILON * 0.25 * sum.abs() || k > 60.0 {
                return sum;
            }
            term *= u;
            k += 1.0;
        }
    }
    (1.0 + u) * u.ln_1p() - u
}

/// KL(p || q) = q g(p/q - 1) + (1 - q) g((1-p)/(1-q) - 1) in nats: the two
/// first-order terms cancel exactly, so p close to q keeps its digits
/// (kl_bernoulli(0.3, 0.3000001) was 0.2 % off, js 1 %).
fn kl(p: f64, q: f64) -> f64 {
    let a = if q > 0.0 { q * g((p - q) / q) } else if p == 0.0 { 0.0 } else { f64::INFINITY };
    let b = if q < 1.0 { (1.0 - q) * g((q - p) / (1.0 - q)) } else if p == 1.0 { 0.0 } else { f64::INFINITY };
    a + b
}

fn kl_js(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    if let Some(e) = frozen_error(op, args) {
        return e;
    }
    let (p, q) = (num(&args[0])?, num(&args[1])?);
    out(if op == "prob.kl_bernoulli" {
        kl(p, q)
    } else {
        let m = 0.5 * (p + q);
        0.5 * (kl(p, m) + kl(q, m))
    })
}

fn integer(v: &Value) -> Result<f64, &'static str> {
    v.as_u64().map(|n| n as f64).ok_or("TYPE")
}

/// Loader's algorithm (`dist_v2`), no factorials: binomial(2000, 1000, 0.5)
/// and Poisson(800, k = 170) no longer overflow, and poisson_cdf(800, 170) is
/// 2.2e-161, not 1.0. The k <= 170 and n <= 100,000 limits are gone; the cdfs
/// are regularized incomplete beta / gamma functions.
fn discrete(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute(op, args);
    let allowed = |e: &str| matches!(e, "NONFINITE" | "LIMIT")
        || (e == "DOMAIN" && matches!(op, "prob.poisson_cdf" | "prob.binomial_cdf"));
    if frozen.as_ref().is_err_and(|e| !allowed(e)) {
        return frozen;
    }
    // The frozen sums are exact to an ulp or two for moderate arguments; they
    // fail (or, for Poisson beyond lambda ~ 700, clamp a NaN to 1.0) only for
    // large ones.
    let large = match op {
        // lambda^k / k! in the frozen sum overflows once k ln(lambda) passes ~700
        // (poisson_cdf(100, 170) clamped inf to 1.0).
        "prob.poisson_pmf" | "prob.poisson_cdf" => match (num(&args[0]), integer(&args[1])) {
            (Ok(l), Ok(k)) => l > 600.0 || (l > 1.0 && k * l.ln() > 600.0),
            _ => false,
        },
        "prob.binomial_cdf" => integer(&args[0]).is_ok_and(|n| n > 1000.0),
        _ => false,
    };
    if frozen.is_ok() && !large {
        return frozen;
    }
    out(match op {
        "prob.binomial_pmf" | "prob.binomial_cdf" => {
            let (n, k, p) = (integer(&args[0])?, integer(&args[1])?, num(&args[2])?);
            if !(0.0..=1.0).contains(&p) || (op == "prob.binomial_pmf" && k > n) {
                return Err("DOMAIN");
            }
            if op == "prob.binomial_pmf" {
                dbinom_raw(k, n, p, 1.0 - p)
            } else if k >= n || p == 0.0 {
                1.0
            } else if p == 1.0 {
                0.0
            } else {
                // P(X <= k) = I_{1-p}(n - k, k + 1)
                beta_inc_xy(n - k, k + 1.0, 1.0 - p, p)
            }
        }
        "prob.poisson_pmf" | "prob.poisson_cdf" => {
            let (lambda, k) = (num(&args[0])?, integer(&args[1])?);
            if lambda < 0.0 {
                return Err("DOMAIN");
            }
            if op == "prob.poisson_pmf" {
                dpois_raw(k, lambda)
            } else if lambda == 0.0 {
                1.0
            } else {
                gamma_q(k + 1.0, lambda)
            }
        }
        "prob.negative_binomial_pmf" => {
            // trial k of the r-th success: C(k-1, r-1) p^r q^(k-r) = (r/k) b(r; k, p)
            let (k, r, p) = (integer(&args[0])?, integer(&args[1])?, num(&args[2])?);
            r / k * dbinom_raw(r, k, p, 1.0 - p)
        }
        _ => {
            // population n with k successes, `draws` drawn, x successes drawn
            let (n, k, draws, x) = (integer(&args[0])?, integer(&args[1])?, integer(&args[2])?, integer(&args[3])?);
            let p = draws / n;
            let q = (n - draws) / n;
            let p1 = dbinom_raw(x, k, p, q);
            let p2 = dbinom_raw(draws - x, n - k, p, q);
            let p3 = dbinom_raw(draws, n, p, q);
            if p3 == 0.0 {
                return frozen;
            }
            p1 * p2 / p3
        }
    })
}

fn gamma_pdf(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    if let Some(e) = frozen_error(op, args) {
        return e;
    }
    let x = num(&args[0])?;
    let (k, theta) = if op == "prob.chi2_pdf" { (num(&args[1])? / 2.0, 2.0) } else { (num(&args[1])?, num(&args[2])?) };
    if x <= 0.0 {
        return engine_v14::execute(op, args);
    }
    out(dgamma(x, k, theta)) // lgamma cancellation at k = 1e6 was 6.8e-10
}

/// In logarithms: (x/scale)^shape overflowed into inf * 0 (weibull_pdf(3,
/// 1000, 1) was DOMAIN; it is 0).
fn weibull_pdf(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 3 {
        return Err("ARG");
    }
    let (x, k, l) = (num(&args[0])?, num(&args[1])?, num(&args[2])?);
    // The frozen DOMAIN also came from inf * 0; parameters are checked here.
    if !(k > 0.0 && l > 0.0) || x <= 0.0 {
        return engine_v14::execute("prob.weibull_pdf", args);
    }
    let z = x / l;
    let ln = (k / l).ln() + (k - 1.0) * z.ln() - z.powf(k);
    out(ln.exp())
}

fn normalize_weights(args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute("prob.normalize_weights", args);
    let Some(x) = args.first().and_then(list) else { return frozen };
    let m = largest(&x);
    if frozen.is_err() || m <= 2f64.powi(1000) {
        return frozen;
    }
    let e = exponent(m);
    let scaled = [json!(x.iter().map(|v| ldexp(*v, -e)).collect::<Vec<_>>())];
    engine_v14::execute("prob.normalize_weights", &scaled) // [1e308, 1e308] was [0, 0]
}

fn uniform_mean(args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute("prob.uniform_mean", args);
    if frozen != Err("NONFINITE") {
        return frozen;
    }
    let (a, b) = (num(&args[0])?, num(&args[1])?);
    out(a / 2.0 + b / 2.0)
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
    fn inference_fixes() {
        let t = run("reg.kendall_tau", json!([[1, 1, 2, 3], [1, 1, 2, 2]])).unwrap().as_f64().unwrap();
        assert!((t - 0.8944271909999159).abs() < 1e-15, "{t}"); // was 0.7303
        let m = run("test.mann_whitney_u", json!([[1, 2, 3, 4], [1, 2, 3, 4]])).unwrap();
        assert_eq!((m["z"].clone(), m["p"].clone()), (json!(0.0), json!(1.0)));
        let x: Vec<f64> = (0..8).map(|i| 1e9 + i as f64).collect();
        let y: Vec<f64> = x.iter().map(|v| 2.0 * v - 1999999999.0 + if (v - 1e9) as i64 % 2 == 0 { 0.1 } else { -0.1 }).collect();
        let p = run("reg.polynomial", json!([x, y, 1])).unwrap();
        // exact least squares (Fractions): slope 1.9904761904761905, intercept -1990476189.442857
        assert!((p[0].as_f64().unwrap() - 1.9904761904761905).abs() < 1e-12, "{p}"); // was SINGULAR
        assert!((p[1].as_f64().unwrap() / -1990476189.442857 - 1.0).abs() < 1e-12, "{p}");
        let rows: Vec<Vec<f64>> = (1..=6).map(|i| vec![0.1 * i as f64, 0.3 * i as f64]).collect();
        assert_eq!(run("reg.multiple", json!([rows, [1, 2, 3, 4, 5, 7]])), Err("SINGULAR")); // was arbitrary
        let h = run("info.binary_entropy", json!([1e-20])).unwrap().as_f64().unwrap();
        assert!((h / 6.788125693863621e-19 - 1.0).abs() < 1e-14, "{h}");
        let c = run("info.channel_capacity_bsc", json!([1, 0.500000001])).unwrap().as_f64().unwrap();
        assert!((c / 2.88538991856912e-18 - 1.0).abs() < 1e-6, "{c}");
        let s = run("info.shannon_capacity", json!([1, 1e-10])).unwrap().as_f64().unwrap();
        assert!((s / 1.4426950408168288e-10 - 1.0).abs() < 1e-15, "{s}");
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
