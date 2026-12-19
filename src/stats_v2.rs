//! Theme v2.3 Statistics and probability: operations the registry lacked
//! (`docs/THEME_STATS.md`).
//!
//! - `stat.quantile_method`: the nine Hyndman-Fan sample quantiles under
//!   numpy's names (`linear`, type 7, is numpy's and R's default).
//! - `stat.weighted_variance`: population, frequency or reliability weights.
//! - `stat.bootstrap_ci`: percentile bootstrap interval with a fixed seed
//!   (SplitMix64), reproducible on every platform.
//! - `test.shapiro_wilk`: Royston's (1995, AS R94) W statistic and p-value.
//! - distribution functions scipy has and the registry lacked: gamma and beta
//!   survival and quantile functions, exponential, lognormal and Weibull
//!   quantiles, binomial and Poisson survival functions.
//!
//! Errors: `ARG` arity, `TYPE` wrong kind, `SHAPE` mismatched lists,
//! `DOMAIN` invalid parameters, `LIMIT` above the stated limits.

use serde_json::{json, Value};

use crate::advanced_probability::{normal_cdf_std, normal_ppf_std};
use crate::special_functions::{beta_inc, gamma_p, gamma_q};

/// Largest number of values for the list operations.
pub const MAX_VALUES: usize = 1_000_000;
/// Largest number of bootstrap resamples, and of resampled values in all.
pub const MAX_RESAMPLES: u64 = 100_000;
pub const MAX_BOOTSTRAP_DRAWS: u64 = 20_000_000;
/// Shapiro-Wilk sample sizes (the range of Royston's approximation).
pub const SHAPIRO_MIN: usize = 3;
pub const SHAPIRO_MAX: usize = 5_000;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "stat.quantile_method" => quantile_method(args),
        "stat.weighted_variance" => weighted_variance(args),
        "stat.bootstrap_ci" => bootstrap_ci(args),
        "test.shapiro_wilk" => shapiro_wilk(args),
        "prob.gamma_sf" => three(args).and_then(|(x, k, t)| {
            positive(k)?;
            positive(t)?;
            prob(if x <= 0.0 { 1.0 } else { gamma_q(k, x / t) })
        }),
        "prob.gamma_ppf" => three(args).and_then(|(p, k, t)| {
            positive(k)?;
            positive(t)?;
            probability(p)?;
            Ok(json!(t * invert(p, |x| gamma_p(k, x), |x| gamma_q(k, x), 0.0, f64::INFINITY)?))
        }),
        "prob.beta_sf" => three(args).and_then(|(x, a, b)| {
            positive(a)?;
            positive(b)?;
            if !(0.0..=1.0).contains(&x) {
                return Err("DOMAIN");
            }
            // I_{1-x}(b, a) keeps the relative accuracy of a small tail.
            prob(beta_inc(b, a, 1.0 - x))
        }),
        "prob.beta_ppf" => three(args).and_then(|(p, a, b)| {
            positive(a)?;
            positive(b)?;
            probability(p)?;
            Ok(json!(invert(p, |x| beta_inc(a, b, x), |x| beta_inc(b, a, 1.0 - x), 0.0, 1.0)?))
        }),
        "prob.exponential_ppf" => two(args).and_then(|(p, rate)| {
            positive(rate)?;
            probability(p)?;
            finite(-(-p).ln_1p() / rate)
        }),
        "prob.lognormal_ppf" => three(args).and_then(|(p, mu, sigma)| {
            positive(sigma)?;
            probability(p)?;
            finite((mu + sigma * normal_ppf_std(p)).exp())
        }),
        "prob.weibull_ppf" => three(args).and_then(|(p, k, lambda)| {
            positive(k)?;
            positive(lambda)?;
            probability(p)?;
            finite(lambda * (-(-p).ln_1p()).powf(1.0 / k))
        }),
        "prob.poisson_sf" => poisson_sf(args),
        "prob.binomial_sf" => binomial_sf(args),
        _ => return None,
    };
    Some(result)
}

// ---------------------------------------------------------------- helpers

fn num(v: &Value) -> Result<f64, &'static str> {
    let x = v.as_f64().ok_or("TYPE")?;
    if x.is_finite() { Ok(x) } else { Err("NONFINITE") }
}

fn finite(x: f64) -> Result<Value, &'static str> {
    if x.is_finite() { Ok(json!(x)) } else { Err("NONFINITE") }
}

fn prob(x: f64) -> Result<Value, &'static str> {
    if x.is_nan() { Err("DOMAIN") } else { finite(x) }
}

fn positive(x: f64) -> Result<(), &'static str> {
    if x > 0.0 { Ok(()) } else { Err("DOMAIN") }
}

fn probability(p: f64) -> Result<(), &'static str> {
    if (0.0..=1.0).contains(&p) { Ok(()) } else { Err("DOMAIN") }
}

fn two(args: &[Value]) -> Result<(f64, f64), &'static str> {
    if args.len() != 2 {
        return Err("ARG");
    }
    Ok((num(&args[0])?, num(&args[1])?))
}

fn three(args: &[Value]) -> Result<(f64, f64, f64), &'static str> {
    if args.len() != 3 {
        return Err("ARG");
    }
    Ok((num(&args[0])?, num(&args[1])?, num(&args[2])?))
}

fn values(v: &Value) -> Result<Vec<f64>, &'static str> {
    let a = v.as_array().ok_or("TYPE")?;
    if a.len() > MAX_VALUES {
        return Err("LIMIT");
    }
    a.iter().map(num).collect()
}

/// The quantile for p: by the cdf for p <= 1/2, by the survival function for
/// p > 1/2 (near 1 the cdf cannot resolve x: beta_ppf(1 - 1e-9, 2, 5) was off
/// by 1.2e-10 relative).
pub(crate) fn invert(p: f64, cdf: impl Fn(f64) -> f64, sf: impl Fn(f64) -> f64, lo: f64, hi: f64) -> Result<f64, &'static str> {
    if p <= 0.5 || p == 1.0 {
        return invert_increasing(p, cdf, lo, hi);
    }
    let q = 1.0 - p; // exact for p in (1/2, 1)
    invert_increasing(-q, |x| -sf(x), lo, hi)
}

/// x in [lo, hi] with cdf(x) = p for an increasing cdf: bracket, then
/// bisection to the last bit (each step halves the bracket; at most ~2100
/// steps from the full f64 range, usually ~60).
pub(crate) fn invert_increasing(p: f64, cdf: impl Fn(f64) -> f64, lo: f64, hi: f64) -> Result<f64, &'static str> {
    if p == 0.0 {
        return Ok(lo);
    }
    if p == 1.0 {
        return if hi.is_finite() { Ok(hi) } else { Err("NONFINITE") };
    }
    let (mut a, mut b) = (lo, hi);
    if !b.is_finite() {
        b = 1.0;
        while cdf(b) < p {
            a = b;
            b *= 2.0;
            if !b.is_finite() {
                return Err("NONFINITE");
            }
        }
    }
    for _ in 0..4_000 {
        // Bisect in value, or geometrically while the bracket spans decades.
        let m = if a > 0.0 && b / a > 4.0 { (a * b).sqrt() } else if a == 0.0 && b > 1e-300 { b * 1e-3 } else { 0.5 * (a + b) };
        if m <= a || m >= b {
            break;
        }
        let c = cdf(m);
        if c.is_nan() {
            return Err("DOMAIN");
        }
        if c < p { a = m } else { b = m }
    }
    Ok(if (cdf(a) - p).abs() <= (cdf(b) - p).abs() { a } else { b })
}

// ---------------------------------------------------------------- quantiles

/// numpy's `_lerp`: a + (b - a) t, from b's side for t >= 0.5.
fn lerp(a: f64, b: f64, t: f64) -> f64 {
    let d = b - a;
    if t >= 0.5 { b - d * (1.0 - t) } else { a + d * t }
}

/// One sample quantile of sorted data by numpy's method name.
fn quantile_sorted(x: &[f64], q: f64, method: &str) -> Result<f64, &'static str> {
    let n = x.len();
    let nf = n as f64;
    let last = n - 1;
    let at = |i: f64| -> usize { if i < 0.0 { 0 } else if i >= last as f64 { last } else { i as usize } };
    // Discrete methods pick an order statistic.
    let pick = |index: f64, take_next: &dyn Fn(f64, f64) -> bool| -> f64 {
        let prev = index.floor();
        let g = index - prev;
        let i = if take_next(g, index) { prev + 1.0 } else { prev };
        x[at(i)]
    };
    // numpy `_compute_virtual_index`, with its order of operations.
    let continuous = |alpha: f64, beta: f64| -> f64 {
        let v = nf * q + (alpha + q * (1.0 - alpha - beta)) - 1.0;
        interpolate(x, v, v - v.floor())
    };
    Ok(match method {
        "inverted_cdf" => pick(nf * q - 1.0, &|g, _| g > 0.0),
        "averaged_inverted_cdf" => {
            let v = nf * q - 1.0;
            let g = v - v.floor();
            interpolate(x, v, if g == 0.0 { 0.5 } else { 1.0 })
        }
        // numpy keeps the lower order statistic only at g == 0 with an odd
        // (0-based) floor index: the nearest even 1-based order statistic.
        "closest_observation" => pick(nf * q - 1.0 - 0.5, &|g, index| !(g == 0.0 && index.floor().rem_euclid(2.0) == 1.0)),
        "interpolated_inverted_cdf" => continuous(0.0, 1.0),
        "hazen" => continuous(0.5, 0.5),
        "weibull" => continuous(0.0, 0.0),
        "linear" => {
            let v = (nf - 1.0) * q;
            interpolate(x, v, v - v.floor())
        }
        "median_unbiased" => continuous(1.0 / 3.0, 1.0 / 3.0),
        "normal_unbiased" => continuous(3.0 / 8.0, 3.0 / 8.0),
        _ => return Err("DOMAIN"),
    })
}

/// Between x[floor(v)] and the next order statistic, both clipped to the
/// data, with weight g (numpy `_get_indexes` / `_lerp`).
fn interpolate(x: &[f64], v: f64, g: f64) -> f64 {
    let last = x.len() - 1;
    if v < 0.0 {
        return x[0];
    }
    if v >= last as f64 {
        return x[last];
    }
    let i = v.floor() as usize;
    lerp(x[i], x[i + 1], g)
}

/// (values, q or [q...], method = "linear").
fn quantile_method(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() < 2 || args.len() > 3 {
        return Err("ARG");
    }
    let mut x = values(&args[0])?;
    if x.is_empty() {
        return Err("ARG");
    }
    let method = if args.len() == 3 { args[2].as_str().ok_or("TYPE")? } else { "linear" };
    x.sort_by(f64::total_cmp);
    let one = |q: f64| -> Result<f64, &'static str> {
        if !(0.0..=1.0).contains(&q) {
            return Err("DOMAIN");
        }
        quantile_sorted(&x, q, method)
    };
    match &args[1] {
        Value::Array(qs) => Ok(json!(qs.iter().map(|q| one(num(q)?)).collect::<Result<Vec<_>, _>>()?)),
        q => Ok(json!(one(num(q)?)?)),
    }
}

// ---------------------------------------------------------------- weighted variance

/// (values, weights, kind = "population"). With W = sum w and the weighted
/// mean m, S = sum w (x - m)^2 is divided by W (population), W - 1
/// (frequency weights) or W - sum w^2 / W (reliability weights).
fn weighted_variance(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() < 2 || args.len() > 3 {
        return Err("ARG");
    }
    let x = values(&args[0])?;
    let w = values(&args[1])?;
    if x.len() != w.len() {
        return Err("SHAPE");
    }
    if x.is_empty() {
        return Err("ARG");
    }
    if w.iter().any(|&v| v < 0.0) {
        return Err("DOMAIN");
    }
    let kind = if args.len() == 3 { args[2].as_str().ok_or("TYPE")? } else { "population" };
    let total: f64 = w.iter().sum();
    if total <= 0.0 {
        return Err("DOMAIN");
    }
    let mean = x.iter().zip(&w).map(|(a, b)| a * b).sum::<f64>() / total;
    let s: f64 = x.iter().zip(&w).map(|(a, b)| b * (a - mean) * (a - mean)).sum();
    let denominator = match kind {
        "population" => total,
        "frequency" => total - 1.0,
        "reliability" => total - w.iter().map(|v| v * v).sum::<f64>() / total,
        _ => return Err("DOMAIN"),
    };
    if denominator <= 0.0 {
        return Err("DOMAIN");
    }
    finite(s / denominator)
}

// ---------------------------------------------------------------- bootstrap

/// SplitMix64 (Steele, Lea, Flood 2014): a fixed, portable sequence per seed.
struct SplitMix64(u64);

impl SplitMix64 {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }

    /// Uniform index in 0..n (Lemire's multiply-shift; the bias is below
    /// n / 2^64, immaterial for n <= 1e6).
    fn index(&mut self, n: usize) -> usize {
        ((self.next() as u128 * n as u128) >> 64) as usize
    }
}

fn statistic(name: &str, x: &mut [f64]) -> Result<f64, &'static str> {
    let n = x.len() as f64;
    let mean = x.iter().sum::<f64>() / n;
    Ok(match name {
        "mean" => mean,
        "median" => {
            x.sort_by(f64::total_cmp);
            quantile_sorted(x, 0.5, "linear")?
        }
        "variance" | "std" => {
            if x.len() < 2 {
                return Err("ARG");
            }
            let v = x.iter().map(|a| (a - mean) * (a - mean)).sum::<f64>() / (n - 1.0);
            if name == "std" { v.sqrt() } else { v }
        }
        _ => return Err("DOMAIN"),
    })
}

/// (values, statistic = "mean", confidence = 0.95, resamples = 2000,
/// seed = 0) -> {estimate, low, high, confidence, resamples, seed}. Percentile
/// interval: the linear quantiles (1 - c)/2 and (1 + c)/2 of the resampled
/// statistics. `std` and `variance` are the sample (n - 1) versions.
fn bootstrap_ci(args: &[Value]) -> Result<Value, &'static str> {
    if args.is_empty() || args.len() > 5 {
        return Err("ARG");
    }
    let x = values(&args[0])?;
    if x.is_empty() {
        return Err("ARG");
    }
    let name = match args.get(1) {
        Some(v) => v.as_str().ok_or("TYPE")?,
        None => "mean",
    };
    let confidence = match args.get(2) {
        Some(v) => num(v)?,
        None => 0.95,
    };
    if !(confidence > 0.0 && confidence < 1.0) {
        return Err("DOMAIN");
    }
    let resamples = match args.get(3) {
        Some(v) => v.as_u64().ok_or("TYPE")?,
        None => 2_000,
    };
    let seed = match args.get(4) {
        Some(v) => v.as_u64().ok_or("TYPE")?,
        None => 0,
    };
    if resamples < 10 {
        return Err("DOMAIN");
    }
    if resamples > MAX_RESAMPLES || resamples.saturating_mul(x.len() as u64) > MAX_BOOTSTRAP_DRAWS {
        return Err("LIMIT");
    }
    let estimate = statistic(name, &mut x.clone())?;
    let mut rng = SplitMix64(seed);
    let mut sample = vec![0.0; x.len()];
    let mut stats = Vec::with_capacity(resamples as usize);
    for _ in 0..resamples {
        for s in sample.iter_mut() {
            *s = x[rng.index(x.len())];
        }
        stats.push(statistic(name, &mut sample)?);
    }
    stats.sort_by(f64::total_cmp);
    let low = quantile_sorted(&stats, (1.0 - confidence) / 2.0, "linear")?;
    let high = quantile_sorted(&stats, (1.0 + confidence) / 2.0, "linear")?;
    Ok(json!({
        "estimate": estimate,
        "low": low,
        "high": high,
        "confidence": confidence,
        "resamples": resamples,
        "seed": seed,
    }))
}

// ---------------------------------------------------------------- Shapiro-Wilk

fn poly(c: &[f64], x: f64) -> f64 {
    c.iter().rev().fold(0.0, |acc, k| acc * x + k)
}

/// Royston (1995), algorithm AS R94, as in scipy.stats.shapiro: W and its
/// p-value for 3 <= n <= 5000. The normal scores use the engine's f64 normal
/// quantile (AS R94 used a 7-digit one), so W can differ from scipy in the
/// seventh digit.
fn shapiro_wilk(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 1 {
        return Err("ARG");
    }
    let mut x = values(&args[0])?;
    let n = x.len();
    if n < SHAPIRO_MIN {
        return Err("ARG");
    }
    if n > SHAPIRO_MAX {
        return Err("LIMIT");
    }
    x.sort_by(f64::total_cmp);
    let range = x[n - 1] - x[0];
    if range <= 0.0 || !range.is_finite() {
        return Err("DOMAIN");
    }
    const C1: [f64; 6] = [0.0, 0.221157, -0.147981, -2.07119, 4.434685, -2.706056];
    const C2: [f64; 6] = [0.0, 0.042981, -0.293762, -1.752461, 5.682633, -3.582633];
    const C3: [f64; 4] = [0.544, -0.39978, 0.025054, -6.714e-4];
    const C4: [f64; 4] = [1.3822, -0.77857, 0.062767, -0.0020322];
    const C5: [f64; 4] = [-1.5861, -0.31082, -0.083751, 0.0038915];
    const C6: [f64; 3] = [-0.4803, -0.082676, 0.0030302];
    const G: [f64; 2] = [-2.273, 0.459];
    let nn2 = n / 2;
    let an = n as f64;
    // Coefficients a[0..nn2] for the lower half, positive.
    let mut a = vec![0.0; nn2];
    if n == 3 {
        a[0] = std::f64::consts::FRAC_1_SQRT_2;
    } else {
        let an25 = an + 0.25;
        let m: Vec<f64> = (1..=nn2).map(|i| normal_ppf_std((i as f64 - 0.375) / an25)).collect();
        let summ2 = 2.0 * m.iter().map(|v| v * v).sum::<f64>();
        let ssumm2 = summ2.sqrt();
        let rsn = 1.0 / an.sqrt();
        let a1 = poly(&C1, rsn) - m[0] / ssumm2;
        let (i1, fac) = if n > 5 {
            let a2 = -m[1] / ssumm2 + poly(&C2, rsn);
            a[1] = a2;
            (2, ((summ2 - 2.0 * m[0] * m[0] - 2.0 * m[1] * m[1]) / (1.0 - 2.0 * a1 * a1 - 2.0 * a2 * a2)).sqrt())
        } else {
            (1, ((summ2 - 2.0 * m[0] * m[0]) / (1.0 - 2.0 * a1 * a1)).sqrt())
        };
        a[0] = a1;
        for i in i1..nn2 {
            a[i] = -m[i] / fac;
        }
    }
    // W = (sum a_i (x_(n+1-i) - x_(i)))^2 / sum (x - mean)^2, on data scaled
    // by the range as AS R94 does.
    let xs: Vec<f64> = x.iter().map(|v| v / range).collect();
    let mean = xs.iter().sum::<f64>() / an;
    let ssq: f64 = xs.iter().map(|v| (v - mean) * (v - mean)).sum();
    let num: f64 = (0..nn2).map(|i| a[i] * (xs[n - 1 - i] - xs[i])).sum();
    let mut w = num * num / ssq;
    if w > 1.0 {
        w = 1.0;
    }
    let p = if n == 3 {
        let pi6 = 6.0 / std::f64::consts::PI;
        (pi6 * (w.sqrt().asin() - std::f64::consts::FRAC_PI_3)).clamp(0.0, 1.0)
    } else {
        let w1 = (1.0 - w).ln();
        let xx = an.ln();
        let (y, m, s) = if n <= 11 {
            let gamma = poly(&G, an);
            if w1 >= gamma {
                return Ok(json!({"w": w, "p": 1e-99}));
            }
            (-(gamma - w1).ln(), poly(&C3, an), poly(&C4, an).exp())
        } else {
            (w1, poly(&C5, xx), poly(&C6, xx).exp())
        };
        1.0 - normal_cdf_std((y - m) / s)
    };
    Ok(json!({"w": w, "p": p}))
}

// ---------------------------------------------------------------- discrete tails

/// P(X > k) for Poisson(lambda) = P(k + 1, lambda) (regularized lower gamma),
/// accurate in the far tail where 1 - cdf is not.
fn poisson_sf(args: &[Value]) -> Result<Value, &'static str> {
    let (lambda, k) = two(args)?;
    positive(lambda)?;
    if k < 0.0 {
        return prob(1.0);
    }
    if k.fract() != 0.0 {
        return Err("TYPE");
    }
    prob(gamma_p(k + 1.0, lambda))
}

/// P(X > k) for Binomial(n, p) = I_p(k + 1, n - k).
fn binomial_sf(args: &[Value]) -> Result<Value, &'static str> {
    let (n, k, p) = three(args)?;
    if n < 0.0 || n.fract() != 0.0 || k.fract() != 0.0 {
        return Err("TYPE");
    }
    probability(p)?;
    if k < 0.0 {
        return prob(1.0);
    }
    if k >= n {
        return prob(0.0);
    }
    if p == 0.0 {
        return prob(0.0);
    }
    if p == 1.0 {
        return prob(1.0);
    }
    prob(beta_inc(k + 1.0, n - k, p))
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
    fn quantile_methods_match_numpy() {
        // numpy.quantile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.3, method=m)
        let x = json!([7, 1, 10, 3, 5, 2, 9, 4, 8, 6]);
        for (m, want) in [
            ("inverted_cdf", 3.0),
            ("averaged_inverted_cdf", 3.5),
            ("closest_observation", 3.0),
            ("interpolated_inverted_cdf", 3.0),
            ("hazen", 3.5),
            ("weibull", 3.3),
            ("linear", 3.6999999999999997),
            ("median_unbiased", 3.4333333333333336),
            ("normal_unbiased", 3.45),
        ] {
            let got = f(run("stat.quantile_method", json!([x, 0.3, m])));
            assert!((got - want).abs() < 1e-12, "{m}: {got} vs {want}");
        }
        assert_eq!(run("stat.quantile_method", json!([[1, 2], [0, 1]])).unwrap(), json!([1.0, 2.0]));
        assert_eq!(run("stat.quantile_method", json!([[1, 2], 0.5, "nope"])), Err("DOMAIN"));
        assert_eq!(run("stat.quantile_method", json!([[], 0.5])), Err("ARG"));
        assert_eq!(run("stat.quantile_method", json!([[1], 1.5])), Err("DOMAIN"));
    }

    #[test]
    fn weighted_variances() {
        let x = json!([1, 2, 3, 4]);
        let w = json!([1, 1, 1, 1]);
        assert_eq!(f(run("stat.weighted_variance", json!([x, w]))), 1.25);
        assert!((f(run("stat.weighted_variance", json!([x, w, "frequency"]))) - 5.0 / 3.0).abs() < 1e-15);
        assert!((f(run("stat.weighted_variance", json!([x, w, "reliability"]))) - 5.0 / 3.0).abs() < 1e-15);
        // frequency weights equal to repetition: [1, 2, 2, 3, 3, 3] has sample variance 2/3
        assert!((f(run("stat.weighted_variance", json!([[1, 2, 3], [1, 2, 3], "frequency"]))) - 2.0 / 3.0).abs() < 1e-15);
        assert_eq!(run("stat.weighted_variance", json!([[1, 2], [1]])), Err("SHAPE"));
        assert_eq!(run("stat.weighted_variance", json!([[1, 2], [1, -1]])), Err("DOMAIN"));
        assert_eq!(run("stat.weighted_variance", json!([[1, 2], [0, 0]])), Err("DOMAIN"));
    }

    #[test]
    fn bootstrap_is_reproducible() {
        let x = json!([2.1, 3.4, 1.9, 5.6, 4.4, 3.3, 2.8, 4.9, 3.0, 3.7]);
        let a = run("stat.bootstrap_ci", json!([x, "mean", 0.9, 500, 7])).unwrap();
        let b = run("stat.bootstrap_ci", json!([x, "mean", 0.9, 500, 7])).unwrap();
        assert_eq!(a, b);
        let (lo, hi, est) = (a["low"].as_f64().unwrap(), a["high"].as_f64().unwrap(), a["estimate"].as_f64().unwrap());
        assert!(lo < est && est < hi, "{a}");
        assert!((est - 3.51).abs() < 1e-15);
        assert_ne!(run("stat.bootstrap_ci", json!([x, "mean", 0.9, 500, 8])).unwrap(), a);
        assert_eq!(run("stat.bootstrap_ci", json!([x, "mode"])), Err("DOMAIN"));
        assert_eq!(run("stat.bootstrap_ci", json!([x, "mean", 1.0])), Err("DOMAIN"));
        assert_eq!(run("stat.bootstrap_ci", json!([x, "mean", 0.9, 100_001])), Err("LIMIT"));
    }

    #[test]
    fn shapiro_wilk_matches_scipy() {
        // scipy.stats.shapiro (1.17) on these 12 values (the n > 11 branch):
        // W = 0.8327675003544015, p = 0.022638742266538097.
        let x = json!([148, 154, 158, 160, 161, 162, 166, 170, 182, 195, 236, 140]);
        let r = run("test.shapiro_wilk", json!([x])).unwrap();
        assert!((r["w"].as_f64().unwrap() - 0.8327675003544015).abs() < 1e-6, "{r}");
        assert!((r["p"].as_f64().unwrap() - 0.022638742266538097).abs() < 1e-5, "{r}");
        assert_eq!(run("test.shapiro_wilk", json!([[1, 2]])), Err("ARG"));
        assert_eq!(run("test.shapiro_wilk", json!([[3, 3, 3]])), Err("DOMAIN"));
        let w = run("test.shapiro_wilk", json!([[1, 2, 3]])).unwrap();
        assert!((w["w"].as_f64().unwrap() - 1.0).abs() < 1e-12 && (w["p"].as_f64().unwrap() - 1.0).abs() < 1e-9, "{w}");
    }

    #[test]
    fn distribution_tails_and_quantiles() {
        // exponential median ln 2 / rate
        assert!((f(run("prob.exponential_ppf", json!([0.5, 2]))) - std::f64::consts::LN_2 / 2.0).abs() < 1e-16);
        // gamma(1, 1) is exponential(1)
        let q = f(run("prob.gamma_ppf", json!([0.5, 1, 1])));
        assert!((q - std::f64::consts::LN_2).abs() < 1e-15, "{q}");
        assert!((f(run("prob.gamma_sf", json!([2, 1, 1]))) - (-2.0f64).exp()).abs() < 1e-16);
        // beta(1, 1) is uniform
        assert!((f(run("prob.beta_ppf", json!([0.3, 1, 1]))) - 0.3).abs() < 1e-15);
        assert!((f(run("prob.beta_sf", json!([0.3, 1, 1]))) - 0.7).abs() < 1e-15);
        // Poisson(2): P(X > 1) = 1 - e^-2 (1 + 2)
        assert!((f(run("prob.poisson_sf", json!([2, 1]))) - (1.0 - 3.0 * (-2.0f64).exp())).abs() < 1e-15);
        // Binomial(4, 0.5): P(X > 2) = 5/16
        assert!((f(run("prob.binomial_sf", json!([4, 2, 0.5]))) - 5.0 / 16.0).abs() < 1e-15);
        assert_eq!(run("prob.gamma_ppf", json!([1.5, 1, 1])), Err("DOMAIN"));
        assert_eq!(run("prob.gamma_ppf", json!([1, 1, 1])), Err("NONFINITE"));
        assert_eq!(run("prob.beta_ppf", json!([1, 2, 3])).unwrap(), json!(1.0));
    }
}
