//! Theme v2.2 Numerical methods: solvers the registry lacked
//! (`docs/THEME_NUMERIC.md`).
//!
//! - `num.root_brent`: Brent-Dekker root finding on a bracket (inverse
//!   quadratic interpolation, secant and bisection; never slower than
//!   bisection).
//! - `num.integrate_adaptive`: globally adaptive Gauss-Kronrod (7/15 points)
//!   quadrature with an error estimate; endpoints may be "inf" / "-inf".
//! - `alg.poly_roots`, `cplx.poly_roots`: all complex roots of a polynomial by
//!   the Aberth-Ehrlich iteration, polished by Newton steps.
//! - `cplx.poly_eval`: Horner evaluation with complex coefficients.
//!
//! Expressions are `{"e": "...", "v": {...}}` objects in the variable `x`, as
//! for `num.bisect`, in the v2 expression language (`src/expr_v2.rs`), which
//! adds functions (`sin`, `exp`, `sqrt` ...) and constants (`pi`, `e`). Polynomial coefficients are listed highest degree first,
//! as for `alg.poly_eval`; complex numbers are `[re, im]`.
//!
//! Errors: `ARG` arity, `TYPE` wrong kind, `SHAPE` malformed complex number,
//! `DOMAIN` invalid interval or tolerance or the zero polynomial, `BRACKET`
//! no sign change, `NO_CONVERGE` tolerance not reached within the limits,
//! `LIMIT` above the stated limits, plus the expression evaluator's errors.

use std::collections::HashMap;

use serde_json::{json, Value};

use crate::{expr_v2, formula};

/// Largest `max_iter` for `num.root_brent`.
pub const MAX_BRENT_ITER: u64 = 10_000;
/// Largest number of subintervals for `num.integrate_adaptive`.
pub const MAX_INTERVALS: u64 = 10_000;
/// Largest polynomial degree for the root finders.
pub const MAX_DEGREE: usize = 200;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "num.root_brent" => root_brent(args),
        "num.integrate_adaptive" => integrate_adaptive(args),
        "alg.poly_roots" => poly_roots(args, false),
        "cplx.poly_roots" => poly_roots(args, true),
        "cplx.poly_eval" => cplx_poly_eval(args),
        _ => return None,
    };
    Some(result)
}

// ---------------------------------------------------------------- helpers

fn number(v: &Value) -> Result<f64, &'static str> {
    let x = v.as_f64().ok_or("TYPE")?;
    if x.is_finite() { Ok(x) } else { Err("NONFINITE") }
}

fn finite(x: f64) -> Result<Value, &'static str> {
    if x.is_finite() { Ok(json!(x)) } else { Err("NONFINITE") }
}

/// `{"e": expression, "v": {name: number}}`, as the other expression solvers.
fn expression(v: &Value) -> Result<(String, HashMap<String, f64>), &'static str> {
    let o = v.as_object().ok_or("TYPE")?;
    let e = o.get("e").and_then(Value::as_str).ok_or("ARG")?;
    let mut vars = HashMap::new();
    if let Some(map) = o.get("v") {
        let map = map.as_object().ok_or("TYPE")?;
        if map.len() > formula::MAX_PARAMS {
            return Err("LIMIT");
        }
        for (k, x) in map {
            vars.insert(k.clone(), number(x)?);
        }
    }
    Ok((e.to_owned(), vars))
}

/// An expression in `x`, compiled once (`src/expr_v2.rs`: functions such as
/// `sin` and `exp`, constants `pi` and `e`).
struct Function {
    compiled: expr_v2::Compiled,
    calls: u64,
}

impl Function {
    fn new(v: &Value) -> Result<Function, &'static str> {
        let (expr, vars) = expression(v)?;
        Ok(Function { compiled: expr_v2::Compiled::new(&expr, &["x"], &vars)?, calls: 0 })
    }

    fn at(&mut self, x: f64) -> Result<f64, &'static str> {
        self.calls += 1;
        self.compiled.eval(&[x])
    }
}

fn opt_tol(args: &[Value], i: usize, default: f64) -> Result<f64, &'static str> {
    let t = if args.len() > i { number(&args[i])? } else { default };
    if t > 0.0 { Ok(t) } else { Err("DOMAIN") }
}

fn opt_count(args: &[Value], i: usize, default: u64, max: u64) -> Result<u64, &'static str> {
    let n = if args.len() > i { args[i].as_u64().ok_or("TYPE")? } else { default };
    if n == 0 {
        return Err("DOMAIN");
    }
    if n > max { Err("LIMIT") } else { Ok(n) }
}

// ---------------------------------------------------------------- Brent root

/// Brent's method (Brent 1973, as in Numerical Recipes `zbrent`). `tol` is the
/// absolute tolerance on x (default 1e-12); the result is within
/// tol + 4 eps |x| of a sign change of f.
fn root_brent(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() < 3 || args.len() > 5 {
        return Err("ARG");
    }
    let mut f = Function::new(&args[0])?;
    let (lo, hi) = (number(&args[1])?, number(&args[2])?);
    let tol = opt_tol(args, 3, 1e-12)?;
    let max_iter = opt_count(args, 4, 200, MAX_BRENT_ITER)?;
    if lo >= hi {
        return Err("DOMAIN");
    }
    let (mut a, mut b) = (lo, hi);
    let (mut fa, mut fb) = (f.at(a)?, f.at(b)?);
    if fa == 0.0 {
        return finite(a);
    }
    if fb == 0.0 {
        return finite(b);
    }
    if fa.signum() == fb.signum() {
        return Err("BRACKET");
    }
    let (mut c, mut fc) = (b, fb);
    let (mut d, mut e) = (b - a, b - a);
    for _ in 0..max_iter {
        if fb.signum() == fc.signum() {
            c = a;
            fc = fa;
            d = b - a;
            e = d;
        }
        if fc.abs() < fb.abs() {
            a = b;
            b = c;
            c = a;
            fa = fb;
            fb = fc;
            fc = fa;
        }
        let tol1 = 2.0 * f64::EPSILON * b.abs() + 0.5 * tol;
        let xm = 0.5 * (c - b);
        if xm.abs() <= tol1 || fb == 0.0 {
            return finite(b);
        }
        if e.abs() >= tol1 && fa.abs() > fb.abs() {
            let s = fb / fa;
            let (mut p, mut q);
            if a == c {
                p = 2.0 * xm * s;
                q = 1.0 - s;
            } else {
                let qq = fa / fc;
                let r = fb / fc;
                p = s * (2.0 * xm * qq * (qq - r) - (b - a) * (r - 1.0));
                q = (qq - 1.0) * (r - 1.0) * (s - 1.0);
            }
            if p > 0.0 {
                q = -q;
            }
            p = p.abs();
            let min1 = 3.0 * xm * q - (tol1 * q).abs();
            let min2 = (e * q).abs();
            if 2.0 * p < min1.min(min2) {
                e = d;
                d = p / q;
            } else {
                d = xm;
                e = d;
            }
        } else {
            d = xm;
            e = d;
        }
        a = b;
        fa = fb;
        b += if d.abs() > tol1 { d } else { tol1.copysign(xm) };
        fb = f.at(b)?;
    }
    Err("NO_CONVERGE")
}

// ---------------------------------------------------------------- Gauss-Kronrod

/// Kronrod 15-point abscissae (descending, last is 0) and weights; the Gauss
/// 7-point rule uses the odd-indexed abscissae. Values from QUADPACK `qk15`.
#[allow(clippy::excessive_precision)] // QUADPACK's digits, kept as published
const XGK: [f64; 8] = [
    0.991_455_371_120_812_639_206_854_697_526_329,
    0.949_107_912_342_758_524_526_189_684_047_851,
    0.864_864_423_359_769_072_789_712_788_640_926,
    0.741_531_185_599_394_439_863_864_773_280_788,
    0.586_087_235_467_691_130_294_144_845_693_013,
    0.405_845_151_377_397_166_906_606_412_076_961,
    0.207_784_955_007_898_467_600_689_403_773_245,
    0.0,
];
#[allow(clippy::excessive_precision)] // QUADPACK's digits, kept as published
const WGK: [f64; 8] = [
    0.022_935_322_010_529_224_963_732_008_058_970,
    0.063_092_092_629_978_553_290_700_663_189_204,
    0.104_790_010_322_250_183_839_876_322_541_518,
    0.140_653_259_715_525_918_745_189_590_510_238,
    0.169_004_726_639_267_902_826_583_426_598_550,
    0.190_350_578_064_785_409_913_256_402_421_014,
    0.204_432_940_075_298_892_414_161_999_234_649,
    0.209_482_141_084_727_828_012_999_174_891_714,
];
#[allow(clippy::excessive_precision)] // QUADPACK's digits, kept as published
const WG: [f64; 4] = [
    0.129_484_966_168_869_693_270_611_432_679_082,
    0.279_705_391_489_276_667_901_467_771_423_780,
    0.381_830_050_505_118_944_950_369_775_488_975,
    0.417_959_183_673_469_387_755_102_040_816_327,
];

/// The integration variable: either x itself on [a, b], or a substitution
/// mapping t in (lo, hi) onto an infinite range.
#[derive(Clone, Copy)]
enum Map {
    Finite,
    /// [a, inf): x = a + t / (1 - t), t in [0, 1)
    Upper(f64),
    /// (-inf, b]: x = b - (1 - t) / t, t in (0, 1]
    Lower(f64),
    /// (-inf, inf): x = t / (1 - t^2), t in (-1, 1)
    Both,
}

impl Map {
    fn eval(self, f: &mut Function, t: f64) -> Result<f64, &'static str> {
        let (x, w) = match self {
            Map::Finite => (t, 1.0),
            Map::Upper(a) => (a + t / (1.0 - t), 1.0 / ((1.0 - t) * (1.0 - t))),
            Map::Lower(b) => (b - (1.0 - t) / t, 1.0 / (t * t)),
            Map::Both => {
                let d = 1.0 - t * t;
                (t / d, (1.0 + t * t) / (d * d))
            }
        };
        if w == 0.0 {
            return Ok(0.0);
        }
        let y = f.at(x)?;
        if !(y * w).is_finite() {
            return Err("NONFINITE");
        }
        Ok(y * w)
    }
}

/// (Kronrod estimate, |Kronrod - Gauss|) on [lo, hi].
fn kronrod(f: &mut Function, map: Map, lo: f64, hi: f64) -> Result<(f64, f64), &'static str> {
    let center = 0.5 * (lo + hi);
    let half = 0.5 * (hi - lo);
    let fc = map.eval(f, center)?;
    let mut k = fc * WGK[7];
    let mut g = fc * WG[3];
    for j in 0..7 {
        let dx = half * XGK[j];
        let s = map.eval(f, center - dx)? + map.eval(f, center + dx)?;
        k += WGK[j] * s;
        if j % 2 == 1 {
            g += WG[j / 2] * s;
        }
    }
    Ok((k * half, ((k - g) * half).abs()))
}

fn bound(v: &Value) -> Result<f64, &'static str> {
    match v {
        Value::String(s) => match s.trim() {
            "inf" | "+inf" | "infinity" => Ok(f64::INFINITY),
            "-inf" | "-infinity" => Ok(f64::NEG_INFINITY),
            _ => Err("TYPE"),
        },
        _ => number(v),
    }
}

/// Globally adaptive Gauss-Kronrod quadrature: the subinterval with the
/// largest error estimate is halved until the summed estimate is at most
/// max(tol, tol * |integral|). Returns {value, error, intervals, evaluations}.
fn integrate_adaptive(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() < 3 || args.len() > 5 {
        return Err("ARG");
    }
    let mut f = Function::new(&args[0])?;
    let (a, b) = (bound(&args[1])?, bound(&args[2])?);
    let tol = opt_tol(args, 3, 1e-10)?;
    let max_intervals = opt_count(args, 4, 2_000, MAX_INTERVALS)? as usize;
    if a.is_nan() || b.is_nan() || (a.is_infinite() && a == b) {
        return Err("DOMAIN");
    }
    if a == b {
        return Ok(json!({"value": 0.0, "error": 0.0, "intervals": 0, "evaluations": 0}));
    }
    let (sign, a, b) = if a > b { (-1.0, b, a) } else { (1.0, a, b) };
    let (map, lo, hi) = match (a.is_infinite(), b.is_infinite()) {
        (false, false) => (Map::Finite, a, b),
        (false, true) => (Map::Upper(a), 0.0, 1.0),
        (true, false) => (Map::Lower(b), 0.0, 1.0),
        (true, true) => (Map::Both, -1.0, 1.0),
    };
    let mut parts: Vec<(f64, f64, f64, f64)> = Vec::new(); // (lo, hi, value, error)
    let (v, e) = kronrod(&mut f, map, lo, hi)?;
    parts.push((lo, hi, v, e));
    loop {
        let value: f64 = parts.iter().map(|p| p.2).sum();
        let error: f64 = parts.iter().map(|p| p.3).sum();
        if error <= tol.max(tol * value.abs()) {
            if !value.is_finite() {
                return Err("NONFINITE");
            }
            return Ok(json!({
                "value": sign * value,
                "error": error,
                "intervals": parts.len(),
                "evaluations": f.calls,
            }));
        }
        if parts.len() >= max_intervals {
            return Err("NO_CONVERGE");
        }
        let (i, _) = parts
            .iter()
            .enumerate()
            .max_by(|x, y| x.1.3.total_cmp(&y.1.3))
            .expect("at least one part");
        let (l, h, _, _) = parts.swap_remove(i);
        let m = 0.5 * (l + h);
        if m <= l || m >= h {
            // The interval cannot be split further in f64.
            return Err("NO_CONVERGE");
        }
        let (v1, e1) = kronrod(&mut f, map, l, m)?;
        let (v2, e2) = kronrod(&mut f, map, m, h)?;
        parts.push((l, m, v1, e1));
        parts.push((m, h, v2, e2));
    }
}

// ---------------------------------------------------------------- complex

#[derive(Clone, Copy, Debug, PartialEq)]
struct C {
    re: f64,
    im: f64,
}

impl C {
    const ZERO: C = C { re: 0.0, im: 0.0 };
    fn add(self, o: C) -> C {
        C { re: self.re + o.re, im: self.im + o.im }
    }
    fn sub(self, o: C) -> C {
        C { re: self.re - o.re, im: self.im - o.im }
    }
    fn mul(self, o: C) -> C {
        C { re: self.re * o.re - self.im * o.im, im: self.re * o.im + self.im * o.re }
    }
    /// Smith's algorithm, avoiding overflow in |o|^2.
    fn div(self, o: C) -> C {
        if o.re.abs() >= o.im.abs() {
            let r = o.im / o.re;
            let d = o.re + o.im * r;
            C { re: (self.re + self.im * r) / d, im: (self.im - self.re * r) / d }
        } else {
            let r = o.re / o.im;
            let d = o.re * r + o.im;
            C { re: (self.re * r + self.im) / d, im: (self.im * r - self.re) / d }
        }
    }
    fn abs(self) -> f64 {
        self.re.hypot(self.im)
    }
    fn is_finite(self) -> bool {
        self.re.is_finite() && self.im.is_finite()
    }
}

/// A complex number `[re, im]`, or a real number.
fn complex(v: &Value) -> Result<C, &'static str> {
    match v {
        Value::Array(a) => {
            if a.len() != 2 {
                return Err("SHAPE");
            }
            Ok(C { re: number(&a[0])?, im: number(&a[1])? })
        }
        _ => Ok(C { re: number(v)?, im: 0.0 }),
    }
}

fn coefficients(v: &Value, complex_allowed: bool) -> Result<Vec<C>, &'static str> {
    let a = v.as_array().ok_or("TYPE")?;
    if a.is_empty() {
        return Err("ARG");
    }
    if a.len() > MAX_DEGREE + 1 {
        return Err("LIMIT");
    }
    a.iter()
        .map(|x| if complex_allowed { complex(x) } else { Ok(C { re: number(x)?, im: 0.0 }) })
        .collect()
}

fn horner(c: &[C], z: C) -> (C, C) {
    let (mut p, mut dp) = (C::ZERO, C::ZERO);
    for &a in c {
        dp = dp.mul(z).add(p);
        p = p.mul(z).add(a);
    }
    (p, dp)
}

fn cplx_poly_eval(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 2 {
        return Err("ARG");
    }
    let c = coefficients(&args[0], true)?;
    let z = complex(&args[1])?;
    let (p, _) = horner(&c, z);
    if p.is_finite() { Ok(json!([p.re, p.im])) } else { Err("NONFINITE") }
}

/// All roots, with multiplicity, sorted by real then imaginary part.
fn poly_roots(args: &[Value], complex_allowed: bool) -> Result<Value, &'static str> {
    if args.len() != 1 {
        return Err("ARG");
    }
    let mut c = coefficients(&args[0], complex_allowed)?;
    // Leading zeros do not change the polynomial.
    let first = c.iter().position(|a| *a != C::ZERO).ok_or("DOMAIN")?;
    c.drain(..first);
    // Trailing zeros are exact roots at 0.
    let mut zeros = 0;
    while c.len() > 1 && *c.last().expect("nonempty") == C::ZERO {
        c.pop();
        zeros += 1;
    }
    let mut roots = aberth(&c)?;
    roots.extend(std::iter::repeat_n(C::ZERO, zeros));
    let real = !complex_allowed || c.iter().all(|a| a.im == 0.0);
    if real {
        // Real coefficients: an imaginary part at rounding level is a real
        // root, and the others come in exact conjugate pairs (each pair takes
        // the mean of its two estimates), so the listing is symmetric.
        for z in &mut roots {
            if z.im.abs() <= 4.0 * f64::EPSILON * z.abs().max(1.0) {
                z.im = 0.0;
            }
        }
        let upper: Vec<usize> = (0..roots.len()).filter(|&i| roots[i].im > 0.0).collect();
        let mut lower: Vec<usize> = (0..roots.len()).filter(|&i| roots[i].im < 0.0).collect();
        if upper.len() == lower.len() {
            for &u in &upper {
                let (k, _) = lower
                    .iter()
                    .enumerate()
                    .map(|(k, &l)| (k, roots[u].sub(C { re: roots[l].re, im: -roots[l].im }).abs()))
                    .min_by(|a, b| a.1.total_cmp(&b.1))
                    .expect("as many lower as upper");
                let l = lower.swap_remove(k);
                let re = 0.5 * (roots[u].re + roots[l].re);
                let im = 0.5 * (roots[u].im - roots[l].im);
                roots[u] = C { re, im };
                roots[l] = C { re, im: -im };
            }
        }
    }
    roots.sort_by(|x, y| x.re.total_cmp(&y.re).then(x.im.total_cmp(&y.im)));
    Ok(json!(roots.iter().map(|z| [z.re, z.im]).collect::<Vec<_>>()))
}

/// Aberth-Ehrlich simultaneous iteration for a polynomial with nonzero
/// leading and constant coefficients.
fn aberth(c: &[C]) -> Result<Vec<C>, &'static str> {
    let n = c.len() - 1;
    if n == 0 {
        return Ok(Vec::new());
    }
    if n == 1 {
        let r = C::ZERO.sub(c[1]).div(c[0]);
        return if r.is_finite() { Ok(vec![r]) } else { Err("NONFINITE") };
    }
    // Monic form; starting points on a circle of the geometric-mean radius.
    let lead = c[0];
    let m: Vec<C> = c.iter().map(|a| a.div(lead)).collect();
    if m.iter().any(|a| !a.is_finite()) {
        return Err("NONFINITE");
    }
    let radius = m[n].abs().powf(1.0 / n as f64).max(f64::MIN_POSITIVE);
    let mut z: Vec<C> = (0..n)
        .map(|k| {
            let t = 2.0 * std::f64::consts::PI * k as f64 / n as f64 + 0.4;
            C { re: radius * t.cos(), im: radius * t.sin() }
        })
        .collect();
    let mut converged = false;
    for _ in 0..1_000 {
        let mut largest = 0.0_f64;
        for k in 0..n {
            let (p, dp) = horner(&m, z[k]);
            if p == C::ZERO {
                continue;
            }
            let ratio = p.div(dp);
            let mut s = C::ZERO;
            for (j, zj) in z.iter().enumerate() {
                if j != k {
                    s = s.add(C { re: 1.0, im: 0.0 }.div(z[k].sub(*zj)));
                }
            }
            let w = ratio.div(C { re: 1.0, im: 0.0 }.sub(ratio.mul(s)));
            if !w.is_finite() {
                // A zero derivative or coincident estimates: nudge and retry.
                z[k] = z[k].add(C { re: radius * 1e-3, im: radius * 1e-3 });
                largest = f64::INFINITY;
                continue;
            }
            z[k] = z[k].sub(w);
            largest = largest.max(w.abs() / z[k].abs().max(f64::MIN_POSITIVE));
        }
        if largest <= 4.0 * f64::EPSILON {
            converged = true;
            break;
        }
    }
    if !converged {
        // Multiple roots converge linearly; accept when the residuals are at
        // rounding level.
        let scale: f64 = m.iter().map(|a| a.abs()).sum();
        let ok = z.iter().all(|&r| {
            let (p, _) = horner(&m, r);
            p.abs() <= 1e3 * f64::EPSILON * scale * r.abs().max(1.0).powi(n as i32)
        });
        if !ok {
            return Err("NO_CONVERGE");
        }
    }
    if z.iter().any(|r| !r.is_finite()) {
        return Err("NONFINITE");
    }
    // Polish: Newton steps on the polynomial itself, kept only while the
    // residual shrinks.
    for r in &mut z {
        for _ in 0..3 {
            let (p, dp) = horner(&m, *r);
            if p == C::ZERO || dp == C::ZERO {
                break;
            }
            let next = r.sub(p.div(dp));
            if !next.is_finite() || horner(&m, next).0.abs() >= p.abs() {
                break;
            }
            *r = next;
        }
    }
    Ok(z)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("routed")
    }

    fn close(a: f64, b: f64, tol: f64) -> bool {
        (a - b).abs() <= tol * b.abs().max(1.0)
    }

    #[test]
    fn brent_roots() {
        let r = run("num.root_brent", json!([{"e": "x*x - 2"}, 0, 2])).unwrap().as_f64().unwrap();
        assert!(close(r, 2f64.sqrt(), 1e-12), "{r}");
        let r = run("num.root_brent", json!([{"e": "cos(x) - x"}, 0, 1])).unwrap().as_f64().unwrap();
        assert!(close(r, 0.739_085_133_215_160_6, 1e-12), "{r}");
        let r = run("num.root_brent", json!([{"e": "x^3 - k", "v": {"k": 27}}, -10, 10])).unwrap().as_f64().unwrap();
        assert!(close(r, 3.0, 1e-12), "{r}");
        assert_eq!(run("num.root_brent", json!([{"e": "x - 1"}, 1, 2])).unwrap(), json!(1.0));
        assert_eq!(run("num.root_brent", json!([{"e": "x*x + 1"}, -1, 1])), Err("BRACKET"));
        assert_eq!(run("num.root_brent", json!([{"e": "x"}, 1, -1])), Err("DOMAIN"));
        assert_eq!(run("num.root_brent", json!([{"e": "x"}, -1, 1, 0])), Err("DOMAIN"));
        assert_eq!(run("num.root_brent", json!([{"e": "x - 0.3"}, -1, 1, 1e-15, 2])), Err("NO_CONVERGE"));
        assert_eq!(run("num.root_brent", json!([{"e": "x"}, -1])), Err("ARG"));
    }

    #[test]
    fn kronrod_constants() {
        let total = 2.0 * WGK[..7].iter().sum::<f64>() + WGK[7];
        assert!((total - 2.0).abs() < 1e-15, "{total}");
        let gauss = 2.0 * WG[..3].iter().sum::<f64>() + WG[3];
        assert!((gauss - 2.0).abs() < 1e-15, "{gauss}");
        // K15 is exact for degree 22, G7 for degree 13.
        // (Odd degrees vanish by symmetry.)
        for deg in [2i32, 10, 20, 22] {
            let mut k = 0.0;
            for j in 0..7 {
                k += 2.0 * WGK[j] * XGK[j].powi(deg);
            }
            let exact = 2.0 / (deg as f64 + 1.0);
            assert!((k - exact).abs() < 1e-14, "Kronrod degree {deg}: {k}");
        }
        for deg in [2i32, 6, 12] {
            let mut g = 0.0;
            for j in 0..3 {
                g += 2.0 * WG[j] * XGK[2 * j + 1].powi(deg);
            }
            let exact = 2.0 / (deg as f64 + 1.0);
            assert!((g - exact).abs() < 1e-14, "Gauss degree {deg}: {g}");
        }
    }

    #[test]
    fn adaptive_integration() {
        let v = |args: Value| run("num.integrate_adaptive", args).unwrap()["value"].as_f64().unwrap();
        assert!(close(v(json!([{"e": "sin(x)"}, 0, std::f64::consts::PI])), 2.0, 1e-12));
        assert!(close(v(json!([{"e": "1/sqrt(x)"}, 0, 1])), 2.0, 1e-9));
        assert!(close(v(json!([{"e": "exp(-x*x)"}, "-inf", "inf"])), std::f64::consts::PI.sqrt(), 1e-10));
        assert!(close(v(json!([{"e": "exp(-x)"}, 0, "inf"])), 1.0, 1e-10));
        assert!(close(v(json!([{"e": "1/(1+x*x)"}, "-inf", 0])), std::f64::consts::FRAC_PI_2, 1e-10));
        assert!(close(v(json!([{"e": "x^3"}, 2, 0])), -4.0, 1e-13));
        assert_eq!(v(json!([{"e": "x"}, 1, 1])), 0.0);
        assert_eq!(run("num.integrate_adaptive", json!([{"e": "1/x"}, 0, 1, 1e-10, 50])), Err("NO_CONVERGE"));
        assert_eq!(run("num.integrate_adaptive", json!([{"e": "x"}, "inf", "inf"])), Err("DOMAIN"));
        assert_eq!(run("num.integrate_adaptive", json!([{"e": "x"}, "up", 1])), Err("TYPE"));
        assert_eq!(run("num.integrate_adaptive", json!([{"e": "x"}, 0, 1, -1])), Err("DOMAIN"));
    }

    fn roots(op: &str, c: Value) -> Vec<(f64, f64)> {
        run(op, json!([c]))
            .unwrap()
            .as_array()
            .unwrap()
            .iter()
            .map(|z| (z[0].as_f64().unwrap(), z[1].as_f64().unwrap()))
            .collect()
    }

    #[test]
    fn polynomial_roots() {
        let r = roots("alg.poly_roots", json!([1, -6, 11, -6]));
        for (got, want) in r.iter().zip([1.0, 2.0, 3.0]) {
            assert!(close(got.0, want, 3e-16) && got.1 == 0.0, "{r:?}");
        }
        let r = roots("alg.poly_roots", json!([1, 0, 1]));
        assert!(close(r[0].1, -1.0, 1e-14) && close(r[1].1, 1.0, 1e-14) && r[0].0.abs() < 1e-15, "{r:?}");
        assert_eq!(roots("alg.poly_roots", json!([0, 0, 2, -4])), vec![(2.0, 0.0)]);
        assert_eq!(roots("alg.poly_roots", json!([1, 0, 0])), vec![(0.0, 0.0), (0.0, 0.0)]);
        assert_eq!(roots("alg.poly_roots", json!([5])), vec![]);
        assert_eq!(run("alg.poly_roots", json!([[0, 0]])), Err("DOMAIN"));
        assert_eq!(run("alg.poly_roots", json!([[]])), Err("ARG"));
        // Wilkinson-like: roots 1..10
        let mut c = vec![1.0f64];
        for k in 1..=10 {
            let mut next = vec![0.0; c.len() + 1];
            for (i, a) in c.iter().enumerate() {
                next[i] += a;
                next[i + 1] -= a * k as f64;
            }
            c = next;
        }
        let r = roots("alg.poly_roots", json!(c));
        for (k, z) in r.iter().enumerate() {
            assert!(close(z.0, (k + 1) as f64, 1e-8) && z.1.abs() < 1e-8, "{r:?}");
        }
        // double root
        let r = roots("alg.poly_roots", json!([1, -2, 1]));
        assert!(r.iter().all(|z| (z.0 - 1.0).abs() < 1e-7 && z.1.abs() < 1e-7), "{r:?}");
        // complex coefficients: (x - i)(x + 2) = x^2 + (2 - i) x - 2i
        let r = roots("cplx.poly_roots", json!([1, [2, -1], [0, -2]]));
        assert!(close(r[0].0, -2.0, 1e-14) && r[0].1.abs() < 1e-14, "{r:?}");
        assert!(r[1].0.abs() < 1e-14 && close(r[1].1, 1.0, 1e-14), "{r:?}");
        assert_eq!(run("alg.poly_roots", json!([[1, [2, 0]]])), Err("TYPE"));
    }

    #[test]
    fn complex_horner() {
        // (1 + i) z^2 + 2 at z = i: (1 + i)(-1) + 2 = 1 - i
        assert_eq!(run("cplx.poly_eval", json!([[[1, 1], 0, 2], [0, 1]])).unwrap(), json!([1.0, -1.0]));
        assert_eq!(run("cplx.poly_eval", json!([[3], 5])).unwrap(), json!([3.0, 0.0]));
        assert_eq!(run("cplx.poly_eval", json!([[[1, 2, 3]], 0])), Err("SHAPE"));
        assert_eq!(run("cplx.poly_eval", json!([[], 0])), Err("ARG"));
    }
}
