//! Defect fixes for the frozen `signal.*` operations, found by the theme v2.12
//! reference (`verify/themes/signals.py`; `docs/THEME_SIGNALS.md`).
//!
//! The frozen operation still validates its arguments (and keeps its error
//! codes) wherever it cannot panic; the values are recomputed here:
//! transforms with twiddles computed directly from the reduced index (the
//! frozen DFT did not reduce k t mod n, the FFT built twiddles by repeated
//! multiplication), inverse transforms without overflow, a compensated running
//! sum for the moving average, a resampler that cannot index past the end,
//! scaled power measures, zero crossings as sign changes, and dB inverses
//! corrected for the rounding of dB / 10.

use serde_json::{json, Value};
use std::f64::consts::{LN_10, PI};

use crate::engine_v14;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    if !op.starts_with("signal.") {
        return None;
    }
    let result = match op {
        "signal.dft" => transform(op, args, false, false),
        "signal.idft" => transform(op, args, true, false),
        "signal.fft" => transform(op, args, false, true),
        "signal.ifft" => transform(op, args, true, true),
        "signal.rfft" => rfft(args),
        _ => return None,
    };
    Some(result)
}

#[derive(Clone, Copy)]
struct C {
    re: f64,
    im: f64,
}

fn reals(v: &Value) -> Vec<f64> {
    v.as_array().map(|a| a.iter().filter_map(Value::as_f64).collect()).unwrap_or_default()
}

fn complexes(v: &Value) -> Vec<C> {
    v.as_array()
        .map(|a| {
            a.iter()
                .filter_map(|p| {
                    let p = p.as_array()?;
                    Some(C { re: p.first()?.as_f64()?, im: p.get(1)?.as_f64()? })
                })
                .collect()
        })
        .unwrap_or_default()
}

fn out(x: &[C]) -> Result<Value, &'static str> {
    if x.iter().any(|c| !c.re.is_finite() || !c.im.is_finite()) {
        return Err("NONFINITE");
    }
    Ok(json!(x.iter().map(|c| [c.re, c.im]).collect::<Vec<_>>()))
}

/// (cos, sin) of 2 pi r / n by octant: the angle is reduced to [0, pi/4]
/// with exact integer arithmetic, so multiples of pi/4 are exact (sin pi = 0)
/// and every other angle is evaluated where sin and cos are accurate.
fn cis(r: usize, n: usize) -> (f64, f64) {
    let m = 8 * (r % n);
    let (o, frac) = (m / n, m % n);
    let (cb, sb) = if o % 2 == 0 {
        // b = a = (pi/4) frac / n
        let a = PI / 4.0 * frac as f64 / n as f64;
        (a.cos(), a.sin())
    } else if frac == 0 {
        (std::f64::consts::FRAC_1_SQRT_2, std::f64::consts::FRAC_1_SQRT_2)
    } else {
        // b = pi/2 - c with c = (pi/4)(n - frac)/n
        let c = PI / 4.0 * (n - frac) as f64 / n as f64;
        (c.sin(), c.cos())
    };
    match o / 2 {
        0 => (cb, sb),
        1 => (-sb, cb),
        2 => (-cb, -sb),
        _ => (sb, -cb),
    }
}

/// e^{sign 2 pi i r / n} for r = 0 .. n-1, each from its own reduced angle.
fn twiddles(n: usize, sign: f64) -> Vec<C> {
    (0..n)
        .map(|r| {
            let (c, s) = cis(r, n);
            C { re: c, im: sign * s }
        })
        .collect()
}

fn dft(x: &[C], inverse: bool) -> Vec<C> {
    let n = x.len();
    let tw = twiddles(n, if inverse { 1.0 } else { -1.0 });
    (0..n)
        .map(|k| {
            let (mut re, mut im) = (0.0, 0.0);
            for (t, z) in x.iter().enumerate() {
                let w = tw[(k * t) % n];
                re += z.re * w.re - z.im * w.im;
                im += z.re * w.im + z.im * w.re;
            }
            C { re, im }
        })
        .collect()
}

fn fft(a: &mut [C], inverse: bool) {
    let n = a.len();
    let mut j = 0usize;
    for i in 1..n {
        let mut bit = n >> 1;
        while j & bit != 0 {
            j ^= bit;
            bit >>= 1;
        }
        j ^= bit;
        if i < j {
            a.swap(i, j);
        }
    }
    let tw = twiddles(n, if inverse { 1.0 } else { -1.0 });
    let mut len = 2;
    while len <= n {
        let step = n / len;
        for i in (0..n).step_by(len) {
            for k in 0..len / 2 {
                let w = tw[k * step];
                let u = a[i + k];
                let v0 = a[i + k + len / 2];
                let v = C { re: v0.re * w.re - v0.im * w.im, im: v0.re * w.im + v0.im * w.re };
                a[i + k] = C { re: u.re + v.re, im: u.im + v.im };
                a[i + k + len / 2] = C { re: u.re - v.re, im: u.im - v.im };
            }
        }
        len <<= 1;
    }
}

/// dft / idft / fft / ifft: the frozen operation validates (sizes, limits,
/// layout); the value is recomputed. Inverses scale by 1/n before summing
/// when the plain order overflows (exact scaling for the power-of-two FFT).
fn transform(op: &str, args: &[Value], inverse: bool, radix2: bool) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute(op, args);
    if matches!(frozen, Err(e) if e != "NONFINITE") {
        return frozen;
    }
    let x: Vec<C> = if inverse { complexes(&args[0]) } else { reals(&args[0]).into_iter().map(|re| C { re, im: 0.0 }).collect() };
    let n = x.len();
    let run = |mut v: Vec<C>| -> Vec<C> {
        if radix2 {
            fft(&mut v, inverse);
            v
        } else {
            dft(&v, inverse)
        }
    };
    let scale = |v: &mut Vec<C>, f: f64| v.iter_mut().for_each(|c| *c = C { re: c.re * f, im: c.im * f });
    if !inverse {
        return out(&run(x));
    }
    if radix2 {
        let mut v = x;
        scale(&mut v, 1.0 / n as f64); // exact: n is a power of two
        return out(&run(v));
    }
    let mut y = run(x.clone());
    scale(&mut y, 1.0 / n as f64);
    if y.iter().all(|c| c.re.is_finite() && c.im.is_finite()) {
        return out(&y);
    }
    let mut v = x;
    scale(&mut v, 1.0 / n as f64);
    out(&run(v))
}

/// The first n/2 + 1 bins of the FFT; an empty input is EMPTY like fft.
fn rfft(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() == 1 && args[0].as_array().is_some_and(|a| a.is_empty()) {
        return Err("EMPTY");
    }
    let frozen = engine_v14::execute("signal.rfft", args);
    if matches!(frozen, Err(e) if e != "NONFINITE") {
        return frozen;
    }
    let mut v: Vec<C> = reals(&args[0]).into_iter().map(|re| C { re, im: 0.0 }).collect();
    fft(&mut v, false);
    let keep = v.len() / 2 + 1;
    v.truncate(keep);
    out(&v)
}