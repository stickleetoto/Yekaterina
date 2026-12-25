//! Defect fixes for the frozen `signal.*` operations, found by the theme v2.12
//! reference (`verify/themes/signals.py`; `docs/THEME_SIGNALS.md`).
//!
//! The frozen operation still validates its arguments (and keeps its error
//! codes) wherever it cannot panic; the values are recomputed here. For the
//! transforms the frozen validation is reproduced without computing
//! (`frozen_check`, v2.15), since the frozen value was discarded anyway:
//! transforms with twiddles computed directly from the reduced index (the
//! frozen DFT did not reduce k t mod n, the FFT built twiddles by repeated
//! multiplication), inverse transforms without overflow, a compensated running
//! sum for the moving average, a resampler that cannot index past the end,
//! scaled power measures, zero crossings as sign changes, and dB inverses
//! corrected for the rounding of dB / 10.

use serde_json::{json, Value};
use std::borrow::Cow;
use std::f64::consts::{LN_10, PI};
use std::sync::OnceLock;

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
        "signal.moving_avg" => moving_avg(args),
        "signal.diff" => diff(args),
        "signal.resample_linear" => resample(args),
        "signal.mean" => mean(args),
        "signal.crest_factor" => crest(args),
        "signal.snr" => snr(args),
        "signal.energy" => engine_v14::execute(op, args).map(|v| if v.as_f64() == Some(0.0) { json!(0.0) } else { v }),
        "signal.window_hann" | "signal.window_hamming" | "signal.window_blackman" | "signal.window_bartlett"
            if args.len() == 1 && args[0].as_u64() == Some(0) => Err("DOMAIN"),
        "signal.zero_crossings" => crossings(op, args).map(|(n, _)| json!(n)),
        "signal.zcr_rate" => crossings(op, args).map(|(n, len)| json!(if len < 2 { 0.0 } else { n as f64 / (len - 1) as f64 })),
        "signal.from_db10" => from_db(op, args, 10.0),
        "signal.from_db20" => from_db(op, args, 20.0),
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

/// FFT lengths whose twiddle tables are kept: every power of two up to 4096,
/// the frozen input limit (2 x 8191 entries, 256 KB in all).
const CACHED_FFT_LOG2_MAX: usize = 12;

/// One table per (direction, log2 n), each built once on first use by
/// `twiddles`, so a cached table is the same bits `twiddles` returns. OnceLock
/// makes the first build race-free under the parallel batch workers.
static FFT_TWIDDLES: [[OnceLock<Vec<C>>; CACHED_FFT_LOG2_MAX + 1]; 2] =
    [const { [const { OnceLock::new() }; CACHED_FFT_LOG2_MAX + 1] }; 2];

/// The FFT twiddles of length n: from the cache for a power of two up to
/// 4096, computed otherwise (not reached: the frozen checks admit no other
/// length). v2.15: recomputing them was n sine / cosine pairs per call.
fn fft_twiddles(n: usize, inverse: bool) -> Cow<'static, [C]> {
    let sign = if inverse { 1.0 } else { -1.0 };
    let log2 = n.trailing_zeros() as usize;
    if n.is_power_of_two() && log2 <= CACHED_FFT_LOG2_MAX {
        Cow::Borrowed(FFT_TWIDDLES[usize::from(inverse)][log2].get_or_init(|| twiddles(n, sign)).as_slice())
    } else {
        Cow::Owned(twiddles(n, sign))
    }
}

fn fft(a: &mut [C], inverse: bool) {
    let tw = fft_twiddles(a.len(), inverse);
    fft_with(a, &tw);
}

/// Radix-2 FFT with the given twiddles (tw[r] = e^{sign 2 pi i r / n}).
fn fft_with(a: &mut [C], tw: &[C]) {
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

/// The length rule a frozen transform applies after reading its input.
#[derive(Clone, Copy, PartialEq, Debug)]
enum Length {
    /// fft, ifft: EMPTY, then SHAPE unless a power of two
    PowerOfTwo,
    /// dft, idft: EMPTY, then LIMIT above 2048
    AtMost2048,
    /// rfft: SHAPE when empty or not a power of two
    RfftPowerOfTwo,
}

/// The error the frozen transform (`advanced_signal::fft_op`, `dft_op`,
/// `idft_op`, `rfft`) returns for these arguments before it computes
/// anything, in its order: arity (ARG), the input not a list (TYPE), more
/// than 4096 entries (LIMIT), the first bad entry (TYPE; for complex input an
/// entry that is not a list is TYPE, a list not of length 2 is SHAPE, a
/// non-number part is TYPE), then the length rule. After that the frozen
/// code can only answer a value or NONFINITE, which the fixes here replace,
/// so calling it just to validate (v2.12 - v2.14) computed every transform
/// twice (v2.15).
fn frozen_check(args: &[Value], complex: bool, length: Length) -> Result<(), &'static str> {
    if args.len() != 1 {
        return Err("ARG");
    }
    let a = args[0].as_array().ok_or("TYPE")?;
    if a.len() > 4096 {
        return Err("LIMIT");
    }
    for v in a {
        if complex {
            let q = v.as_array().ok_or("TYPE")?;
            if q.len() != 2 {
                return Err("SHAPE");
            }
            q[0].as_f64().ok_or("TYPE")?;
            q[1].as_f64().ok_or("TYPE")?;
        } else {
            v.as_f64().ok_or("TYPE")?;
        }
    }
    let n = a.len();
    match length {
        Length::PowerOfTwo if n == 0 => Err("EMPTY"),
        Length::PowerOfTwo if !n.is_power_of_two() => Err("SHAPE"),
        Length::AtMost2048 if n == 0 => Err("EMPTY"),
        Length::AtMost2048 if n > 2048 => Err("LIMIT"),
        Length::RfftPowerOfTwo if n == 0 || !n.is_power_of_two() => Err("SHAPE"),
        _ => Ok(()),
    }
}

/// dft / idft / fft / ifft: the frozen operation's validation (sizes, limits,
/// layout) is kept by `frozen_check`; the value is recomputed. Inverses scale
/// by 1/n before summing when the plain order overflows (exact scaling for
/// the power-of-two FFT).
fn transform(op: &str, args: &[Value], inverse: bool, radix2: bool) -> Result<Value, &'static str> {
    debug_assert!(matches!(op, "signal.dft" | "signal.idft" | "signal.fft" | "signal.ifft"));
    frozen_check(args, inverse, if radix2 { Length::PowerOfTwo } else { Length::AtMost2048 })?;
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
    frozen_check(args, false, Length::RfftPowerOfTwo)?;
    let mut v: Vec<C> = reals(&args[0]).into_iter().map(|re| C { re, im: 0.0 }).collect();
    fft(&mut v, false);
    let keep = v.len() / 2 + 1;
    v.truncate(keep);
    out(&v)
}

#[derive(Default)]
struct Neumaier {
    s: f64,
    c: f64,
}

impl Neumaier {
    fn add(&mut self, v: f64) {
        let t = self.s + v;
        self.c += if self.s.abs() >= v.abs() { (self.s - t) + v } else { (v - t) + self.s };
        self.s = t;
    }
    fn value(&self) -> f64 {
        self.s + self.c
    }
}

/// Window sums by a compensated (Neumaier) running sum: the plain running sum
/// lost the small samples after a large one left the window.
fn moving_avg(args: &[Value]) -> Result<Value, &'static str> {
    engine_v14::execute("signal.moving_avg", args)?;
    let x = reals(&args[0]);
    let w = args[1].as_u64().unwrap_or(1) as usize;
    let averages = |f: f64| -> Vec<f64> {
        let mut acc = Neumaier::default();
        let mut out = Vec::with_capacity(x.len() + 1 - w);
        for (i, v) in x.iter().enumerate() {
            acc.add(v * f);
            if i >= w {
                acc.add(-x[i - w] * f);
            }
            if i + 1 >= w {
                out.push(acc.value());
            }
        }
        out
    };
    let y: Vec<f64> = averages(1.0).into_iter().map(|s| s / w as f64).collect();
    if y.iter().all(|v| v.is_finite()) {
        return Ok(json!(y));
    }
    let y = averages(1.0 / w as f64); // window sums of x / w: no overflow
    if y.iter().all(|v| v.is_finite()) { Ok(json!(y)) } else { Err("NONFINITE") }
}

/// An overflowed difference is NONFINITE, never a null inside a success.
fn diff(args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute("signal.diff", args)?;
    let x = reals(&args[0]);
    let d: Vec<f64> = x.windows(2).map(|w| w[1] - w[0]).collect();
    if d.iter().any(|v| !v.is_finite()) {
        return Err("NONFINITE");
    }
    Ok(frozen)
}

/// Linear resampling onto n points spanning both end points: the position is
/// i (len - 1) / (n - 1) computed from integers, the index is clamped (the
/// frozen ceil could index past the end and panic), the last point is the last
/// sample, and the interpolation cannot overflow.
fn resample(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 2 {
        return Err("ARG");
    }
    // the frozen code validates safely with n = 1
    engine_v14::execute("signal.resample_linear", &[args[0].clone(), json!(1)])?;
    let x = reals(&args[0]);
    let n = args[1].as_u64().ok_or("TYPE")? as usize;
    if n == 0 || n > 100_000 {
        return Err("DOMAIN");
    }
    if n == 1 {
        return Ok(json!([x[0]]));
    }
    let len = x.len();
    if len == 1 {
        return Ok(json!(vec![x[0]; n]));
    }
    let mut o = Vec::with_capacity(n);
    for i in 0..n {
        if i == n - 1 {
            o.push(x[len - 1]);
            continue;
        }
        let num = (i as u128) * ((len - 1) as u128);
        let den = (n - 1) as u128;
        let lo = ((num / den) as usize).min(len - 2);
        let t = (num - lo as u128 * den) as f64 / den as f64;
        let (a, b) = (x[lo], x[lo + 1]);
        let d = b - a;
        let v = if t == 0.0 { a } else if d.is_finite() { a + d * t } else { a * (1.0 - t) + b * t };
        o.push(v);
    }
    Ok(json!(o))
}

/// The mean as stat.mean computes it (no overflow, compensated).
fn mean(args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute("signal.mean", args);
    if matches!(frozen, Err(e) if e != "NONFINITE") {
        return frozen;
    }
    crate::fixes_stats_v2::execute("stat.mean", args).unwrap_or(frozen)
}

/// (max |x|, sum (x / max)^2 / n): the mean square scaled so it cannot overflow
/// or underflow.
fn scaled_ms(x: &[f64]) -> (f64, f64) {
    let m = x.iter().fold(0.0f64, |m, v| m.max(v.abs()));
    if m == 0.0 {
        return (0.0, 0.0);
    }
    (m, x.iter().map(|v| (v / m) * (v / m)).sum::<f64>() / x.len() as f64)
}

/// peak / RMS = 1 / sqrt(mean((x / peak)^2)).
fn crest(args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute("signal.crest_factor", args);
    if matches!(frozen, Err(e) if e != "DOMAIN" && e != "NONFINITE") {
        return frozen;
    }
    let (m, a) = scaled_ms(&reals(&args[0]));
    if m == 0.0 {
        return Err("DOMAIN");
    }
    Ok(json!(1.0 / a.sqrt()))
}

/// 10 log10(Ps / Pn) = 20 log10(ms / mn) + 10 log10(As / An) on scaled powers.
fn snr(args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute("signal.snr", args);
    if matches!(frozen, Err(e) if e != "DIV0" && e != "DOMAIN" && e != "NONFINITE") {
        return frozen;
    }
    let (ms, a_s) = scaled_ms(&reals(&args[0]));
    let (mn, a_n) = scaled_ms(&reals(&args[1]));
    if mn == 0.0 {
        return Err("DIV0");
    }
    if ms == 0.0 {
        return Err("DOMAIN");
    }
    let y = 20.0 * (ms.log10() - mn.log10()) + 10.0 * (a_s / a_n).log10();
    if y.is_finite() { Ok(json!(y)) } else { Err("NONFINITE") }
}

/// Sign changes between successive non-zero samples: touching zero and
/// returning ([1, 0, 1]) is not a crossing. Returns (count, length).
fn crossings(op: &str, args: &[Value]) -> Result<(usize, usize), &'static str> {
    engine_v14::execute(op, args)?;
    let x = reals(&args[0]);
    let mut last: Option<bool> = None;
    let mut n = 0usize;
    for v in &x {
        if *v == 0.0 {
            continue;
        }
        let pos = *v > 0.0;
        if last.is_some_and(|l| l != pos) {
            n += 1;
        }
        last = Some(pos);
    }
    Ok((n, x.len()))
}

/// 10^(x / d) with the rounding of x / d corrected: hi = x / d,
/// lo = (x - hi d) / d exactly by fma, result 10^hi * 10^lo.
fn from_db(op: &str, args: &[Value], d: f64) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute(op, args);
    if matches!(frozen, Err(e) if e != "NONFINITE") {
        return frozen;
    }
    let x = args[0].as_f64().ok_or("TYPE")?;
    let hi = x / d;
    let lo = (-hi).mul_add(d, x) / d;
    let p = 10f64.powf(hi);
    let y = p + p * (lo * LN_10).exp_m1();
    if y.is_finite() { Ok(json!(y)) } else { Err("NONFINITE") }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("routed")
    }

    #[test]
    fn fixed_values() {
        assert_eq!(run("signal.moving_avg", json!([[1e16, 1, 1, 1], 2])).unwrap(), json!([5e15, 1.0, 1.0]));
        assert_eq!(run("signal.moving_avg", json!([[1e308, 1e308], 2])).unwrap(), json!([1e308]));
        assert_eq!(run("signal.diff", json!([[1e308, -1e308]])), Err("NONFINITE"));
        let r = run("signal.resample_linear", json!([[0, 1, 2, 3], 188])).unwrap();
        assert_eq!(r.as_array().unwrap().len(), 188);
        assert_eq!(r[187], json!(3.0));
        assert_eq!(run("signal.resample_linear", json!([[-1e308, 1e308], 3])).unwrap()[1], json!(0.0));
        assert_eq!(run("signal.crest_factor", json!([[1e200, 1e200]])).unwrap(), json!(1.0));
        assert_eq!(run("signal.snr", json!([[1e200], [1e199]])).unwrap(), json!(20.0));
        assert_eq!(run("signal.zero_crossings", json!([[1, 0, 1]])).unwrap(), json!(0));
        assert_eq!(run("signal.zero_crossings", json!([[1, 0, -1, 2]])).unwrap(), json!(2));
        assert_eq!(run("signal.ifft", json!([[[1e308, 0], [1e308, 0]]])).unwrap(), json!([[1e308, 0.0], [0.0, 0.0]]));
        assert_eq!(run("signal.window_hann", json!([0])), Err("DOMAIN"));
        assert_eq!(run("signal.rfft", json!([[]])), Err("EMPTY"));
    }

    /// Cached twiddles are the bits `twiddles` computes, and an FFT with them
    /// gives the bits of an FFT with freshly computed ones, for every cached n.
    #[test]
    fn cached_twiddles_are_bit_identical() {
        let bits = |v: &[C]| v.iter().map(|c| (c.re.to_bits(), c.im.to_bits())).collect::<Vec<_>>();
        for log2 in 0..=CACHED_FFT_LOG2_MAX {
            let n = 1usize << log2;
            for inverse in [false, true] {
                let fresh = twiddles(n, if inverse { 1.0 } else { -1.0 });
                assert_eq!(bits(&fft_twiddles(n, inverse)), bits(&fresh), "n = {n}");
                assert!(matches!(fft_twiddles(n, inverse), Cow::Borrowed(_)), "n = {n} not cached");
                let input: Vec<C> = (0..n).map(|i| C { re: ((i * 7919) % 101) as f64 / 7.0 - 3.0, im: (i % 13) as f64 * 0.25 }).collect();
                let (mut cached, mut uncached) = (input.clone(), input);
                fft(&mut cached, inverse);
                fft_with(&mut uncached, &fresh);
                assert_eq!(bits(&cached), bits(&uncached), "n = {n}, inverse {inverse}");
            }
        }
        assert!(matches!(fft_twiddles(8192, false), Cow::Owned(_)));
        assert!(matches!(fft_twiddles(6, false), Cow::Owned(_)));
    }

    /// `frozen_check` must answer exactly what the frozen transform answers
    /// before computing: its error, or nothing where the frozen code returns a
    /// value or NONFINITE (both replaced by the fixes).
    #[test]
    fn frozen_check_matches_the_frozen_transforms() {
        let reals = |n: usize| json!((0..n).map(|i| (i % 7) as f64 - 3.0).collect::<Vec<_>>());
        let pairs = |n: usize| json!((0..n).map(|i| [(i % 5) as f64, 1.0 - (i % 3) as f64]).collect::<Vec<_>>());
        let mut inputs: Vec<Vec<Value>> = vec![
            vec![],
            vec![reals(4), json!(1)],
            vec![json!(1)],
            vec![json!("x")],
            vec![json!(null)],
            vec![json!({"a": 1})],
            vec![json!([1, "x", 2])],
            vec![json!([1, null])],
            vec![json!([true])],
            vec![json!([[1, 2]])],
            vec![json!([1, 2, [1, 2], "x"])],
            vec![json!([[1, 2], 3])],
            vec![json!([[1, 2], [1]])],
            vec![json!([[1, 2], [1, 2, 3]])],
            vec![json!([[1, 2], ["a", 2]])],
            vec![json!([[1, 2], [1, null]])],
            vec![json!([[1], "x"])],
            vec![json!([[1, 2], [[1], 2]])],
            vec![json!([1e308, 1e308, 1e308, 1e308])],
            vec![json!([[1e308, 1e308], [1e308, -1e308]])],
            vec![json!([[1, "x"], [1]])],
        ];
        for n in [0, 1, 2, 3, 4, 5, 7, 8, 255, 256, 1024, 2047, 2048, 2049, 4095, 4096, 4097, 5000] {
            inputs.push(vec![reals(n)]);
            inputs.push(vec![pairs(n)]);
        }
        // a bad entry past the length limits: the limit is checked first
        let mut long = reals(4097);
        long[4000] = json!("x");
        inputs.push(vec![long]);
        let mut long_pairs = pairs(2049);
        long_pairs[2048] = json!([1]);
        inputs.push(vec![long_pairs]);
        let cases = [
            ("signal.fft", false, Length::PowerOfTwo),
            ("signal.ifft", true, Length::PowerOfTwo),
            ("signal.dft", false, Length::AtMost2048),
            ("signal.idft", true, Length::AtMost2048),
            ("signal.rfft", false, Length::RfftPowerOfTwo),
        ];
        let mut checked = 0;
        for (op, complex, length) in cases {
            for args in &inputs {
                // The frozen dft is O(n^2) trigonometry: valid inputs of 257 to
                // 2047 points are skipped (they only compute); 2048 and 2049, the
                // LIMIT boundary, are compared.
                let n = args.first().and_then(Value::as_array).map_or(0, Vec::len);
                let valid = if complex { pairs(n) } else { reals(n) };
                if length == Length::AtMost2048 && (257..2048).contains(&n) && args.len() == 1 && args[0] == valid {
                    continue;
                }
                let frozen = match engine_v14::execute(op, args) {
                    Ok(_) | Err("NONFINITE") => None,
                    Err(e) => Some(e),
                };
                assert_eq!(frozen_check(args, complex, length).err(), frozen, "{op} {:.80}", json!(args).to_string());
                checked += 1;
            }
        }
        assert!(checked > 200, "{checked}");
    }
}
