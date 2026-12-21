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
        "control.first_order_step" => first_order_step(args),
        "control.second_order_step" => second_order_step(args),
        "control.second_order_metrics" => second_order_metrics(args),
        "control.pid_step" => pid_step(args),
        "control.bode" => bode(args),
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
    if args[0].as_i64().is_some_and(|v| v < 0) {
        return Err("DOMAIN");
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
    if args[0].as_i64().is_some_and(|v| v < 0) {
        return Err("DOMAIN");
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

// ---------------------------------------------------------------- control

/// K (1 - e^{-t/tau}) for a unit step at t = 0.
fn first_order_step(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 3 {
        return Err("ARG");
    }
    let k = num(&args[0])?;
    let tau = positive(&args[1])?;
    let t = nonneg(&args[2])?;
    Ok(json!(finite(-k * (-t / tau).exp_m1())?))
}

/// sin(u)/u, sinh(u)/u by series near 0.
fn sinc_t(u: f64, hyperbolic: bool) -> f64 {
    if u.abs() < 1e-4 {
        let u2 = u * u;
        if hyperbolic { 1.0 + u2 / 6.0 + u2 * u2 / 120.0 } else { 1.0 - u2 / 6.0 + u2 * u2 / 120.0 }
    } else if hyperbolic {
        u.sinh() / u
    } else {
        u.sin() / u
    }
}

/// Unit step response of wn^2 / (s^2 + 2 zeta wn s + wn^2).
fn step2(zeta: f64, wn: f64, t: f64) -> f64 {
    if t == 0.0 {
        return 0.0;
    }
    // near t = 0 the closed form cancels (1 - (1 - x^2/2 ...)); its Taylor
    // series in x = wn t: x^2/2 - zeta x^3/3 + (4 zeta^2 - 1) x^4/24
    // + zeta (1 - 2 zeta^2) x^5/30
    let x = wn * t;
    if x * zeta.max(1.0) < 1e-4 {
        return x * x * (0.5 + x * (-zeta / 3.0 + x * ((4.0 * zeta * zeta - 1.0) / 24.0 + x * zeta * (1.0 - 2.0 * zeta * zeta) / 30.0)));
    }
    if zeta < 1.0 {
        let wd = wn * ((1.0 - zeta) * (1.0 + zeta)).sqrt();
        let u = wd * t;
        // 1 - e^{-zeta wn t} (cos u + zeta wn t sin(u)/u)
        1.0 - (-zeta * wn * t).exp() * (u.cos() + zeta * wn * t * sinc_t(u, false))
    } else if zeta == 1.0 {
        1.0 - (-wn * t).exp() * (1.0 + wn * t)
    } else {
        // sqrt(zeta^2 - 1) without squaring zeta (1e200 overflowed)
        let q = zeta * ((1.0 - 1.0 / zeta) * (1.0 + 1.0 / zeta)).sqrt();
        let u = wn * q * t;
        if u < 1.0 {
            1.0 - (-zeta * wn * t).exp() * (u.cosh() + zeta * wn * t * sinc_t(u, true))
        } else {
            // e^{-zeta wn t} cosh, sinh as sums of decaying exponentials (no overflow);
            // slow pole -wn / (zeta + q) without cancellation
            let slow = (-wn * t / (zeta + q)).exp();
            let fast = (-wn * (zeta + q) * t).exp();
            1.0 - 0.5 * (slow + fast) - 0.5 * zeta / q * (slow - fast)
        }
    }
}

fn second_order_args(args: &[Value]) -> Result<(f64, f64), &'static str> {
    Ok((nonneg(&args[0])?, positive(&args[1])?))
}

fn second_order_step(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 3 {
        return Err("ARG");
    }
    let (zeta, wn) = second_order_args(args)?;
    let t = nonneg(&args[2])?;
    Ok(json!(finite(step2(zeta, wn, t))?))
}

/// First t in [lo, hi] with f(t) = level, f increasing through it (bisection).
fn crossing(f: &dyn Fn(f64) -> f64, level: f64, mut lo: f64, mut hi: f64) -> f64 {
    let rising = f(hi) > f(lo);
    for _ in 0..200 {
        let mid = 0.5 * (lo + hi);
        if (f(mid) < level) == rising { lo = mid } else { hi = mid }
    }
    0.5 * (lo + hi)
}

/// {overshoot_pct, peak_time, rise_time, settling_time} of the unit step response:
/// rise 10 % -> 90 %, settling into +-2 % for good (null when it never settles).
/// Computed in normalised time x = wn t (every time scales as 1/wn).
fn second_order_metrics(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 2 {
        return Err("ARG");
    }
    let (zeta, wn) = second_order_args(args)?;
    let y = |x: f64| step2(zeta, 1.0, x);
    let s = ((1.0 - zeta) * (1.0 + zeta)).max(0.0).sqrt();
    let peak = if zeta < 1.0 { PI / s } else { f64::INFINITY };
    // first passage through a level: bracket by doubling, then bisect on the
    // increasing part before the first peak
    let first_above = |level: f64| -> f64 {
        let mut hi = 1.0f64;
        while y(hi) < level {
            hi *= 2.0;
            if !hi.is_finite() {
                return f64::NAN;
            }
        }
        crossing(&y, level, 0.0, hi.min(peak))
    };
    let per = |x: f64| -> Result<Value, &'static str> {
        let t = x / wn;
        if t.is_finite() { Ok(json!(t)) } else { Err("NONFINITE") }
    };
    let rise = per(first_above(0.9) - first_above(0.1))?;
    let (overshoot, peak_time) = if zeta < 1.0 {
        (json!(100.0 * (-zeta * PI / s).exp()), per(PI / s)?)
    } else {
        (json!(0.0), Value::Null)
    };
    let settling = if zeta == 0.0 {
        Value::Null
    } else if zeta < 1.0 {
        // extrema at x_k = k pi / s with |y - 1| = M^k, ln M = -zeta pi / s
        // (formed directly: exp then ln lost digits near zeta = 0)
        let ln_m = -zeta * PI / s;
        let k = (0.02f64.ln() / ln_m).floor(); // largest k with M^k >= 0.02 (an f64: k can exceed i64)
        if k < 1.0 {
            per(first_above(0.98))?
        } else {
            // within (x_k, x_k+1): y - 1 = -(-1)^k e^{-zeta x} (cos(s d) + zeta/s sin(s d)),
            // d = x - x_k, with the parity taken exactly instead of cos of a huge phase
            let xk = k * PI / s;
            let dev = |d: f64| {
                let (sn, cs) = (s * d).sin_cos();
                (-zeta * (xk + d)).exp() * (cs + zeta / s * sn) // |y - 1| up to sign
            };
            let (mut lo, mut hi) = (0.0f64, PI / s);
            for _ in 0..200 {
                let mid = 0.5 * (lo + hi);
                if dev(mid).abs() >= 0.02 && dev(mid) > 0.0 { lo = mid } else { hi = mid }
            }
            per(xk + 0.5 * (lo + hi))?
        }
    } else {
        per(first_above(0.98))?
    };
    Ok(object(vec![
        ("overshoot_pct", overshoot),
        ("peak_time", peak_time),
        ("rise_time", rise),
        ("settling_time", settling),
    ]))
}

/// One step of a discrete PID (parallel form): integral += e dt; output =
/// kp e + ki integral + kd (e - prev_e) / dt (derivative 0 on the first step,
/// when state is null). Returns {output, state: {integral, prev_error}}.
fn pid_step(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 6 {
        return Err("ARG");
    }
    let (kp, ki, kd) = (num(&args[0])?, num(&args[1])?, num(&args[2])?);
    let dt = positive(&args[3])?;
    let e = num(&args[4])?;
    let (integral, prev) = match &args[5] {
        Value::Null => (0.0, None),
        Value::Object(o) => {
            let i = num(o.get("integral").ok_or("ARG")?)?;
            let p = num(o.get("prev_error").ok_or("ARG")?)?;
            (i, Some(p))
        }
        _ => return Err("TYPE"),
    };
    let integral = integral + e * dt;
    let derivative = prev.map_or(0.0, |p| (e - p) / dt);
    let out = finite(kp * e + ki * integral + kd * derivative)?;
    Ok(object(vec![
        ("output", json!(out)),
        ("state", object(vec![("integral", json!(finite(integral)?)), ("prev_error", json!(e))])),
    ]))
}

/// x = m 2^e with |m| in [0.5, 1) (0 for 0).
fn frexp(x: f64) -> (f64, i32) {
    if x == 0.0 || !x.is_finite() {
        return (x, 0);
    }
    let (x, shift) = if x.abs() < f64::MIN_POSITIVE { (x * 2f64.powi(64), -64) } else { (x, 0) };
    let bits = x.to_bits();
    let e = ((bits >> 52) & 0x7ff) as i32 - 1022;
    (f64::from_bits((bits & !(0x7ffu64 << 52)) | (1022u64 << 52)), e + shift)
}

/// m 2^e without overflow of the intermediate powers.
fn ldexp(m: f64, e: i32) -> f64 {
    let mut v = m;
    let mut e = e;
    while e > 1000 {
        v *= 2f64.powi(1000);
        e -= 1000;
    }
    while e < -1000 {
        v *= 2f64.powi(-1000);
        e += 1000;
    }
    v * 2f64.powi(e)
}

/// A complex number (re + i im) 2^e kept with max(|re|, |im|) in [0.5, 1).
#[derive(Clone, Copy)]
struct Scaled {
    re: f64,
    im: f64,
    e: i32,
}

impl Scaled {
    fn norm(re: f64, im: f64, e: i32) -> Scaled {
        let m = re.abs().max(im.abs());
        if m == 0.0 {
            return Scaled { re: 0.0, im: 0.0, e: 0 };
        }
        let (_, k) = frexp(m);
        Scaled { re: ldexp(re, -k), im: ldexp(im, -k), e: e + k }
    }
}

/// p(j w) for coefficients from the highest power, by Horner on scaled values:
/// neither w^n nor tiny coefficients overflow or underflow.
fn poly_jw(c: &[f64], w: f64) -> Scaled {
    let (mw, ew) = frexp(w);
    let mut acc = Scaled { re: 0.0, im: 0.0, e: 0 };
    for &v in c {
        // acc * (j w) = (-im w, re w)
        let prod = Scaled::norm(-acc.im * mw, acc.re * mw, acc.e + ew);
        if v == 0.0 {
            acc = prod; // a zero coefficient must not drag the scale to 2^0
            continue;
        }
        let (mv, ev) = frexp(v);
        let big = if prod.re == 0.0 && prod.im == 0.0 { ev } else { prod.e.max(ev) };
        let re = ldexp(prod.re, prod.e - big) + ldexp(mv, ev - big);
        let im = ldexp(prod.im, prod.e - big);
        acc = Scaled::norm(re, im, big);
    }
    acc
}

/// Bode response of num(s)/den(s) at angular frequencies w (rad/s):
/// {magnitude_db, phase_deg} with the phase unwrapped along w (as scipy.signal.bode).
/// Magnitudes in the log domain, so 1/(s + 1) at w = 1e300 is -6000 dB, -90 deg.
fn bode(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 3 {
        return Err("ARG");
    }
    let n = array(&args[0])?;
    let d = array(&args[1])?;
    if d.iter().all(|x| *x == 0.0) {
        return Err("DOMAIN");
    }
    let w = array(&args[2])?;
    let (mut mag, mut ph) = (Vec::new(), Vec::new());
    let mut prev: Option<f64> = None;
    for wv in w {
        if wv < 0.0 {
            return Err("DOMAIN");
        }
        let nn = poly_jw(&n, wv);
        let dd = poly_jw(&d, wv);
        if dd.re == 0.0 && dd.im == 0.0 {
            return Err("NONFINITE"); // a pole on the imaginary axis
        }
        if nn.re == 0.0 && nn.im == 0.0 {
            mag.push(Value::Null);
            ph.push(json!(prev.unwrap_or(0.0).to_degrees()));
            continue;
        }
        let db = 20.0 * (nn.re.hypot(nn.im).log10() - dd.re.hypot(dd.im).log10() + (nn.e - dd.e) as f64 * std::f64::consts::LOG10_2);
        mag.push(json!(db));
        let mut p = nn.im.atan2(nn.re) - dd.im.atan2(dd.re);
        while p > PI {
            p -= 2.0 * PI;
        }
        while p <= -PI {
            p += 2.0 * PI;
        }
        if let Some(q) = prev {
            while p - q > PI {
                p -= 2.0 * PI;
            }
            while p - q < -PI {
                p += 2.0 * PI;
            }
        }
        prev = Some(p);
        ph.push(json!(p.to_degrees()));
    }
    Ok(object(vec![("magnitude_db", json!(mag)), ("phase_deg", json!(ph))]))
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
        // second-order metrics: zeta 0.5 overshoot 16.3 %
        let m = run("control.second_order_metrics", json!([0.5, 1])).unwrap();
        assert!((m["overshoot_pct"].as_f64().unwrap() - 16.303353482158716).abs() < 1e-9);
        assert!(run("control.second_order_step", json!([2, 1, 1e6])).unwrap().as_f64().unwrap() <= 1.0);
        let p = run("control.pid_step", json!([1, 0.5, 0.1, 0.1, 2, null])).unwrap();
        assert!((p["output"].as_f64().unwrap() - 2.1).abs() < 1e-15);
        let bd = run("control.bode", json!([[1], [1, 1], [1]])).unwrap();
        assert!((bd["magnitude_db"][0].as_f64().unwrap() + 3.010299956639812).abs() < 1e-12);
        assert!((bd["phase_deg"][0].as_f64().unwrap() + 45.0).abs() < 1e-12);
    }
}
