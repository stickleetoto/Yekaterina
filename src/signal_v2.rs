//! Theme v2.12 Signals and control: biquad design (RBJ cookbook), IIR filtering,
//! digital frequency response, windowed-sinc FIR design, the Kaiser window,
//! first- and second-order step responses and metrics, a discrete PID step and
//! the Bode response of a continuous transfer function (`docs/THEME_SIGNALS.md`).
//!
//! Conventions, stated once:
//! - Frequencies in Hz with a sampling rate `fs` in Hz; angular frequencies
//!   (`control.bode`) in rad/s; phases in radians except `bode` (degrees).
//! - Filter coefficients are `b` (numerator) and `a` (denominator) with
//!   a[0] = 1 after normalisation, as scipy.signal; `iir_filter` is
//!   scipy.signal.lfilter with zero initial state (transposed direct form II).
//! - `fir_design` is scipy.signal.firwin with a symmetric window and scale=True;
//!   highpass and bandstop need an odd number of taps.
//! - Control: unit step inputs at t = 0; damping ratio zeta >= 0, natural
//!   frequency wn > 0; settling band 2 %, rise time 10 % -> 90 %.
//! - Transfer-function polynomials (`bode`) list coefficients from the highest
//!   power, as scipy.signal and MATLAB.

use serde_json::{json, Map, Value};
use std::f64::consts::PI;

const MAX_LEN: usize = 100_000;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "signal.biquad_design" => biquad_design(args),
        "signal.iir_filter" => iir_filter(args),
        "signal.freq_response" => freq_response(args),
        "signal.fir_design" => fir_design(args),
        "signal.window_kaiser" => window_kaiser(args),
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

fn nonneg(v: &Value) -> Result<f64, &'static str> {
    let x = num(v)?;
    if x >= 0.0 { Ok(x) } else { Err("DOMAIN") }
}

fn finite(x: f64) -> Result<f64, &'static str> {
    if x.is_finite() { Ok(x) } else { Err("NONFINITE") }
}

fn array(v: &Value) -> Result<Vec<f64>, &'static str> {
    let a = v.as_array().ok_or("TYPE")?;
    if a.is_empty() {
        return Err("EMPTY");
    }
    if a.len() > MAX_LEN {
        return Err("LIMIT");
    }
    a.iter().map(num).collect()
}

fn object(pairs: Vec<(&str, Value)>) -> Value {
    let mut m = Map::new();
    for (k, v) in pairs {
        m.insert(k.into(), v);
    }
    Value::Object(m)
}

// ---------------------------------------------------------------- filters

/// RBJ Audio EQ Cookbook biquad: (type, fs, f0, Q[, gain_db]) -> {b, a}, a[0] = 1.
/// 1 - cos w0 and 1 + cos w0 are formed as 2 sin^2(w0/2) and 2 cos^2(w0/2).
fn biquad_design(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 4 && args.len() != 5 {
        return Err("ARG");
    }
    let kind = args[0].as_str().ok_or("TYPE")?;
    let fs = positive(&args[1])?;
    let f0 = positive(&args[2])?;
    let q = positive(&args[3])?;
    if f0 >= fs / 2.0 {
        return Err("DOMAIN");
    }
    let needs_gain = matches!(kind, "peaking" | "lowshelf" | "highshelf");
    let gain_db = if args.len() == 5 { num(&args[4])? } else if needs_gain { return Err("ARG") } else { 0.0 };
    let w0 = 2.0 * PI * f0 / fs;
    let (s, c) = w0.sin_cos();
    let half = w0 / 2.0;
    let one_minus_c = 2.0 * half.sin().powi(2);
    let one_plus_c = 2.0 * half.cos().powi(2);
    let alpha = s / (2.0 * q);
    let a_lin = 10f64.powf(gain_db / 40.0);
    let (b, a) = match kind {
        "lowpass" => ([one_minus_c / 2.0, one_minus_c, one_minus_c / 2.0], [1.0 + alpha, -2.0 * c, 1.0 - alpha]),
        "highpass" => ([one_plus_c / 2.0, -one_plus_c, one_plus_c / 2.0], [1.0 + alpha, -2.0 * c, 1.0 - alpha]),
        "bandpass" => ([alpha, 0.0, -alpha], [1.0 + alpha, -2.0 * c, 1.0 - alpha]),
        "notch" => ([1.0, -2.0 * c, 1.0], [1.0 + alpha, -2.0 * c, 1.0 - alpha]),
        "allpass" => ([1.0 - alpha, -2.0 * c, 1.0 + alpha], [1.0 + alpha, -2.0 * c, 1.0 - alpha]),
        "peaking" => (
            [1.0 + alpha * a_lin, -2.0 * c, 1.0 - alpha * a_lin],
            [1.0 + alpha / a_lin, -2.0 * c, 1.0 - alpha / a_lin],
        ),
        "lowshelf" | "highshelf" => {
            let (ap, am) = (a_lin + 1.0, a_lin - 1.0);
            let k = 2.0 * a_lin.sqrt() * alpha;
            let sign = if kind == "lowshelf" { 1.0 } else { -1.0 };
            (
                [
                    a_lin * (ap - sign * am * c + k),
                    sign * 2.0 * a_lin * (am - sign * ap * c),
                    a_lin * (ap - sign * am * c - k),
                ],
                [ap + sign * am * c + k, -sign * 2.0 * (am + sign * ap * c), ap + sign * am * c - k],
            )
        }
        _ => return Err("DOMAIN"),
    };
    let a0 = a[0];
    let nb: Vec<f64> = b.iter().map(|x| x / a0).collect();
    let na: Vec<f64> = a.iter().map(|x| x / a0).collect();
    if nb.iter().chain(&na).any(|x| !x.is_finite()) {
        return Err("NONFINITE");
    }
    Ok(object(vec![("b", json!(nb)), ("a", json!(na))]))
}

fn normalised(b: Vec<f64>, a: Vec<f64>) -> Result<(Vec<f64>, Vec<f64>), &'static str> {
    if a[0] == 0.0 {
        return Err("DOMAIN");
    }
    let a0 = a[0];
    Ok((b.iter().map(|x| x / a0).collect(), a.iter().map(|x| x / a0).collect()))
}

/// y = lfilter(b, a, x) with zero initial state (transposed direct form II).
fn iir_filter(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 3 {
        return Err("ARG");
    }
    let (b, a) = normalised(array(&args[0])?, array(&args[1])?)?;
    let x = array(&args[2])?;
    let n = b.len().max(a.len());
    let coef = |v: &Vec<f64>, i: usize| v.get(i).copied().unwrap_or(0.0);
    let mut z = vec![0.0f64; n];
    let mut y = Vec::with_capacity(x.len());
    for &xi in &x {
        let yi = coef(&b, 0) * xi + z[0];
        for k in 1..n {
            z[k - 1] = coef(&b, k) * xi + z[k] - coef(&a, k) * yi;
        }
        if n >= 1 {
            z[n - 1] = 0.0;
        }
        y.push(finite(yi)?);
    }
    Ok(json!(y))
}

/// H(e^{jw}) = sum b_k e^{-jwk} / sum a_k e^{-jwk} at w = 2 pi f / fs.
fn response(b: &[f64], a: &[f64], w: f64) -> (f64, f64) {
    let eval = |c: &[f64]| {
        let (mut re, mut im) = (0.0, 0.0);
        for (k, v) in c.iter().enumerate() {
            let (s, co) = (w * k as f64).sin_cos();
            re += v * co;
            im -= v * s;
        }
        (re, im)
    };
    let (br, bi) = eval(b);
    let (ar, ai) = eval(a);
    let den = ar * ar + ai * ai;
    ((br * ar + bi * ai) / den, (bi * ar - br * ai) / den)
}

fn db(mag: f64) -> Value {
    if mag > 0.0 { json!(20.0 * mag.log10()) } else { Value::Null }
}

/// {magnitude, magnitude_db, phase} at the given frequencies (Hz).
fn freq_response(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 4 {
        return Err("ARG");
    }
    let (b, a) = normalised(array(&args[0])?, array(&args[1])?)?;
    let freqs = array(&args[2])?;
    let fs = positive(&args[3])?;
    let (mut mag, mut mdb, mut ph) = (Vec::new(), Vec::new(), Vec::new());
    for f in freqs {
        if f < 0.0 || f > fs / 2.0 {
            return Err("DOMAIN");
        }
        let (re, im) = response(&b, &a, 2.0 * PI * f / fs);
        let m = re.hypot(im);
        if !m.is_finite() {
            return Err("NONFINITE"); // a pole on the unit circle
        }
        mag.push(json!(m));
        mdb.push(db(m));
        ph.push(json!(im.atan2(re)));
    }
    Ok(object(vec![("magnitude", json!(mag)), ("magnitude_db", json!(mdb)), ("phase", json!(ph))]))
}

fn sinc(x: f64) -> f64 {
    if x == 0.0 { 1.0 } else { (PI * x).sin() / (PI * x) }
}

fn window(name: &str, n: usize) -> Result<Vec<f64>, &'static str> {
    if n == 1 {
        return Ok(vec![1.0]);
    }
    let m = (n - 1) as f64;
    let w = |f: &dyn Fn(f64) -> f64| (0..n).map(|k| f(2.0 * PI * k as f64 / m)).collect::<Vec<_>>();
    Ok(match name {
        "hamming" => w(&|x| 0.54 - 0.46 * x.cos()),
        "hann" => w(&|x| 0.5 - 0.5 * x.cos()),
        "blackman" => w(&|x| 0.42 - 0.5 * x.cos() + 0.08 * (2.0 * x).cos()),
        "rectangular" | "boxcar" => vec![1.0; n],
        _ => return Err("DOMAIN"),
    })
}

/// Windowed-sinc FIR taps, as scipy.signal.firwin (symmetric window, scale=True):
/// (numtaps, cutoff Hz or [f1, f2], fs, window, type).
fn fir_design(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 5 {
        return Err("ARG");
    }
    let taps = args[0].as_u64().ok_or("TYPE")? as usize;
    if taps == 0 {
        return Err("DOMAIN");
    }
    if taps > 10_001 {
        return Err("LIMIT");
    }
    let cut: Vec<f64> = match &args[1] {
        Value::Array(_) => array(&args[1])?,
        v => vec![num(v)?],
    };
    let fs = positive(&args[2])?;
    let win = window(args[3].as_str().ok_or("TYPE")?, taps)?;
    let kind = args[4].as_str().ok_or("TYPE")?;
    let nyq = fs / 2.0;
    let c: Vec<f64> = cut.iter().map(|f| f / nyq).collect();
    if c.iter().any(|x| !(*x > 0.0 && *x < 1.0)) || c.windows(2).any(|p| p[0] >= p[1]) {
        return Err("DOMAIN");
    }
    let bands: Vec<(f64, f64)> = match (kind, c.len()) {
        ("lowpass", 1) => vec![(0.0, c[0])],
        ("highpass", 1) => vec![(c[0], 1.0)],
        ("bandpass", 2) => vec![(c[0], c[1])],
        ("bandstop", 2) => vec![(0.0, c[0]), (c[1], 1.0)],
        ("lowpass" | "highpass" | "bandpass" | "bandstop", _) => return Err("ARG"),
        _ => return Err("DOMAIN"),
    };
    let passes_nyquist = bands.last().is_some_and(|b| b.1 == 1.0);
    if passes_nyquist && taps % 2 == 0 {
        return Err("DOMAIN"); // a symmetric even-length filter is zero at Nyquist
    }
    let alpha = (taps - 1) as f64 / 2.0;
    let mut h: Vec<f64> = (0..taps)
        .map(|k| {
            let m = k as f64 - alpha;
            bands.iter().map(|&(l, r)| r * sinc(r * m) - l * sinc(l * m)).sum::<f64>() * win[k]
        })
        .collect();
    let (l, r) = bands[0];
    let scale_f = if l == 0.0 { 0.0 } else if r == 1.0 { 1.0 } else { 0.5 * (l + r) };
    let s: f64 = h.iter().enumerate().map(|(k, v)| v * (PI * (k as f64 - alpha) * scale_f).cos()).sum();
    if s == 0.0 {
        return Err("DOMAIN");
    }
    for v in &mut h {
        *v /= s;
    }
    Ok(json!(h))
}

/// Modified Bessel function I0 by its power series.
fn bessel_i0(x: f64) -> f64 {
    let q = x * x / 4.0;
    let (mut term, mut sum, mut k) = (1.0f64, 1.0f64, 0.0f64);
    loop {
        k += 1.0;
        term *= q / (k * k);
        sum += term;
        if term <= f64::EPSILON * sum * 0.25 {
            break;
        }
    }
    sum
}

/// numpy.kaiser(n, beta).
fn window_kaiser(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 2 {
        return Err("ARG");
    }
    let n = args[0].as_u64().ok_or("TYPE")? as usize;
    if n == 0 {
        return Err("DOMAIN");
    }
    if n > MAX_LEN {
        return Err("LIMIT");
    }
    let beta = nonneg(&args[1])?;
    if beta > 700.0 {
        return Err("DOMAIN"); // I0(beta) overflows
    }
    if n == 1 {
        return Ok(json!([1.0]));
    }
    let i0b = bessel_i0(beta);
    let m = (n - 1) as f64;
    let w: Vec<f64> = (0..n)
        .map(|k| {
            let r = 2.0 * k as f64 / m - 1.0;
            bessel_i0(beta * ((1.0 - r) * (1.0 + r)).max(0.0).sqrt()) / i0b
        })
        .collect();
    Ok(json!(w))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("routed")
    }

    #[test]
    fn worked_values() {
        // a lowpass biquad has unit gain at DC
        let f = run("signal.biquad_design", json!(["lowpass", 48000, 1000, 0.7071])).unwrap();
        let b: Vec<f64> = f["b"].as_array().unwrap().iter().map(|v| v.as_f64().unwrap()).collect();
        let a: Vec<f64> = f["a"].as_array().unwrap().iter().map(|v| v.as_f64().unwrap()).collect();
        assert!((b.iter().sum::<f64>() / a.iter().sum::<f64>() - 1.0).abs() < 1e-12);
        // lfilter of an impulse is the impulse response
        let y = run("signal.iir_filter", json!([[1, 0.5], [1, -0.5], [1, 0, 0]])).unwrap();
        assert_eq!(y, json!([1.0, 1.0, 0.5]));
        // firwin lowpass is symmetric and sums to 1
        let h = run("signal.fir_design", json!([31, 1000, 8000, "hamming", "lowpass"])).unwrap();
        let h: Vec<f64> = h.as_array().unwrap().iter().map(|v| v.as_f64().unwrap()).collect();
        assert!((h.iter().sum::<f64>() - 1.0).abs() < 1e-12 && (h[0] - h[30]).abs() < 1e-15);
    }
}
