//! Defect fixes for frozen numerical operations, found by the v2.2 theme
//! references (`verify/themes/numeric_*.py`, `docs/THEME_NUMERIC.md`).
//!
//! The principle is the same as `fixes_v2`: the frozen implementation stays
//! untouched and keeps every result it got right. Each fix here either
//! computes the frozen formula first and only takes a scaled path when that
//! formula overflowed or lost its digits, or replaces an algorithm whose
//! result was wrong (complex division without scaling, complex square root
//! by cancellation).

use serde_json::{json, Value};

use crate::engine_v14;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "num.forward_diff" | "num.backward_diff" => diff(args, false),
        "num.central_diff" => diff(args, true),
        "num.cumulative_trapezoid" => cumulative_trapezoid(args),
        "num.linspace" => linspace(args),
        "num.logspace" | "cplx.to_polar" | "cplx.to_polar_deg" => all_finite(op, args),
        "num.geomspace" => geomspace(args),
        "num.inv_lerp" => inv_lerp(args),
        "num.map_range" => map_range(args),
        "num.interpolate_linear" => interpolate_linear(args),
        "num.derivative3" => derivative3(args),
        "num.derivative5" => derivative5(args),
        "series.geometric_sum" => geometric_sum(args),
        "series.aitken" => aitken(args),
        "series.chebyshev_eval" => chebyshev_eval(args),
        "optimize.gradient_descent1d" | "optimize.newton" | "optimize.gradient_descent2d" | "optimize.bfgs2d" => {
            false_convergence(op, args)
        }
        "cplx.div" => cdiv_op(args),
        "cplx.recip" => recip(args),
        "cplx.tan" | "cplx.tanh" => tan(op, args),
        "cplx.sqrt" => csqrt(args),
        "cplx.ln" => cln(args),
        "cplx.normalize" => normalize(args),
        "cplx.pow_int" => pow_int(args),
        "cplx.pow_real" => pow_real(args),
        "cplx.from_polar_deg" => from_polar_deg(args),
        "cplx.rotate_deg" => rotate_deg(args),
        _ => return None,
    };
    Some(result)
}

fn need(args: &[Value], n: usize) -> Result<(), &'static str> {
    if args.len() == n { Ok(()) } else { Err("ARG") }
}

fn num(v: &Value) -> Result<f64, &'static str> {
    v.as_f64().ok_or("TYPE")
}

fn finite(x: f64) -> Result<Value, &'static str> {
    if x.is_finite() { Ok(json!(x)) } else { Err("NONFINITE") }
}

fn vec_of(v: &Value) -> Result<Vec<f64>, &'static str> {
    v.as_array().ok_or("TYPE")?.iter().map(num).collect()
}

/// A list result whose elements must all be finite (serde_json writes inf as
/// null, which is how `[null]` reached clients).
fn finite_list(xs: Vec<f64>) -> Result<Value, &'static str> {
    if xs.iter().all(|x| x.is_finite()) { Ok(json!(xs)) } else { Err("NONFINITE") }
}

fn contains_null(v: &Value) -> bool {
    match v {
        Value::Null => true,
        Value::Array(a) => a.iter().any(contains_null),
        _ => false,
    }
}

/// Frozen result, refused when it carries a null produced from inf.
fn all_finite(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    let r = engine_v14::execute(op, args)?;
    if contains_null(&r) { Err("NONFINITE") } else { Ok(r) }
}

/// (b - a) / h, or b / h - a / h when b - a overflows but the quotient does not.
fn scaled_diff(b: f64, a: f64, h: f64) -> f64 {
    let d = (b - a) / h;
    if d.is_finite() { d } else { b / h - a / h }
}

// ---------------------------------------------------------------- num

fn diff(args: &[Value], central: bool) -> Result<Value, &'static str> {
    need(args, 2)?;
    let y = vec_of(&args[0])?;
    let h = num(&args[1])?;
    if y.len() < if central { 3 } else { 2 } || h == 0.0 {
        return Err("SHAPE");
    }
    let out: Vec<f64> = if central {
        (1..y.len() - 1).map(|i| scaled_diff(y[i + 1], y[i - 1], 2.0 * h)).collect()
    } else {
        y.windows(2).map(|w| scaled_diff(w[1], w[0], h)).collect()
    };
    finite_list(out)
}

fn cumulative_trapezoid(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let x = vec_of(&args[0])?;
    let y = vec_of(&args[1])?;
    if x.len() != y.len() || x.len() < 2 {
        return Err("SHAPE");
    }
    let mut s = 0.0;
    let mut out = vec![0.0];
    for i in 1..x.len() {
        let mut term = (x[i] - x[i - 1]) * (y[i] + y[i - 1]) / 2.0;
        if !term.is_finite() {
            term = (x[i] / 2.0 - x[i - 1] / 2.0) * (y[i] + y[i - 1]);
            if !term.is_finite() {
                term = (x[i] - x[i - 1]) * (y[i] / 2.0 + y[i - 1] / 2.0);
            }
        }
        s += term;
        out.push(s);
    }
    finite_list(out)
}

fn count_arg(v: &Value) -> Result<usize, &'static str> {
    Ok(v.as_u64().ok_or("TYPE")? as usize)
}

fn linspace(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let (a, b) = (num(&args[0])?, num(&args[1])?);
    let n = count_arg(&args[2])?;
    if n == 0 || n > 100_000 {
        return Err("LIMIT");
    }
    if n == 1 {
        return finite_list(vec![a]);
    }
    let m = (n - 1) as f64;
    let h = (b - a) / m;
    if h.is_finite() {
        return finite_list((0..n).map(|i| a + i as f64 * h).collect());
    }
    // b - a overflowed: interpolate with weights instead of a step.
    finite_list((0..n).map(|i| {
        let t = i as f64 / m;
        a * (1.0 - t) + b * t
    }).collect())
}

/// numpy's geomspace: the endpoints are exactly a and b.
fn geomspace(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let (a, b) = (num(&args[0])?, num(&args[1])?);
    let n = count_arg(&args[2])?;
    if a <= 0.0 || b <= 0.0 || n == 0 || n > 100_000 {
        return Err("DOMAIN");
    }
    if n == 1 {
        return finite_list(vec![a]);
    }
    let r = (b / a).powf(1.0 / (n - 1) as f64);
    let mut out: Vec<f64> = if r.is_finite() && r > 0.0 {
        (0..n).map(|i| a * r.powf(i as f64)).collect()
    } else {
        // b / a overflowed or underflowed: interpolate the logarithms.
        let (la, lb) = (a.ln(), b.ln());
        (0..n).map(|i| (la + (lb - la) * i as f64 / (n - 1) as f64).exp()).collect()
    };
    out[0] = a;
    out[n - 1] = b;
    finite_list(out)
}

/// t = (x - a) / (b - a), with halves when b - a overflows.
fn fraction(x: f64, a: f64, b: f64) -> f64 {
    let d = b - a;
    if d.is_finite() { (x - a) / d } else { (x / 2.0 - a / 2.0) / (b / 2.0 - a / 2.0) }
}

/// c + (d - c) t, or c (1 - t) + d t when d - c overflows.
fn between(c: f64, d: f64, t: f64) -> f64 {
    let w = d - c;
    if w.is_finite() { c + w * t } else { c * (1.0 - t) + d * t }
}

fn inv_lerp(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let (a, b, x) = (num(&args[0])?, num(&args[1])?, num(&args[2])?);
    if a == b {
        return Err("DIV0");
    }
    finite(fraction(x, a, b))
}

fn map_range(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 5)?;
    let x = num(&args[0])?;
    let (a, b, c, d) = (num(&args[1])?, num(&args[2])?, num(&args[3])?, num(&args[4])?);
    if a == b {
        return Err("DIV0");
    }
    let naive = c + (x - a) * (d - c) / (b - a);
    if (b - a).is_finite() && (x - a).is_finite() && (d - c).is_finite() && ((x - a) * (d - c)).is_finite() {
        return finite(naive);
    }
    finite(between(c, d, fraction(x, a, b)))
}

fn interpolate_linear(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let x = vec_of(&args[0])?;
    let y = vec_of(&args[1])?;
    let q = num(&args[2])?;
    if x.len() != y.len() || x.len() < 2 {
        return Err("SHAPE");
    }
    if x.windows(2).any(|w| w[1] <= w[0]) || q < x[0] || q > x[x.len() - 1] {
        return Err("DOMAIN");
    }
    let hi = x.iter().position(|&v| v >= q).unwrap_or(x.len() - 1).max(1);
    let lo = hi - 1;
    if x[hi] == q && hi == x.len() - 1 {
        return finite(y[hi]);
    }
    finite(between(y[lo], y[hi], fraction(q, x[lo], x[hi])))
}

fn derivative3(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let (fm, fp, h) = (num(&args[0])?, num(&args[1])?, num(&args[2])?);
    if h == 0.0 {
        return Err("DIV0");
    }
    finite(scaled_diff(fp, fm, 2.0 * h))
}

fn derivative5(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 5)?;
    let (fm2, fm1, fp1, fp2, h) = (num(&args[0])?, num(&args[1])?, num(&args[2])?, num(&args[3])?, num(&args[4])?);
    if h == 0.0 {
        return Err("DIV0");
    }
    let d = (fm2 - 8.0 * fm1 + 8.0 * fp1 - fp2) / (12.0 * h);
    if d.is_finite() {
        return Ok(json!(d));
    }
    let k = 12.0 * h;
    finite(fm2 / k - 8.0 * (fm1 / k) + 8.0 * (fp1 / k) - fp2 / k)
}

// ---------------------------------------------------------------- series

/// a (1 - r^n) / (1 - r) loses about -log10|1 - r| digits as r -> 1
/// (geometric_sum(1, 0.9999999999, 10) gave 10.0). Within 1e-3 of 1 the
/// sum is a expm1(n log1p(r - 1)) / (r - 1); r - 1 is exact there.
fn geometric_sum(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() == 3 {
        let a = num(&args[0])?;
        let r = num(&args[1])?;
        let n = args[2].as_u64().ok_or("TYPE")?;
        let e = r - 1.0;
        if e.abs() >= 1e-15 && e.abs() < 1e-3 {
            // Limits and errors exactly as before.
            engine_v14::execute("series.geometric_sum", args)?;
            return finite(a * (n as f64 * e.ln_1p()).exp_m1() / e);
        }
    }
    engine_v14::execute("series.geometric_sum", args)
}

/// The singularity test |c - 2b + a| < 1e-15 was absolute, so a sequence of
/// small terms (1e-20, 2e-20, 2.5e-20) was SINGULAR; it is now relative.
fn aitken(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 1)?;
    let x = vec_of(&args[0])?;
    if x.len() < 3 {
        return Err("ARG");
    }
    let n = x.len();
    let (a, b, c) = (x[n - 3], x[n - 2], x[n - 1]);
    let d = c - 2.0 * b + a;
    let scale = a.abs().max(b.abs()).max(c.abs());
    if d == 0.0 || d.abs() < 1e-15 * scale {
        return Err("SINGULAR");
    }
    finite(a - (b - a) * (b - a) / d)
}

/// No coefficients used to panic (index out of bounds).
fn chebyshev_eval(args: &[Value]) -> Result<Value, &'static str> {
    if args.first().and_then(|v| v.get("c")).and_then(Value::as_array).is_some_and(|c| c.is_empty()) {
        return Err("ARG");
    }
    engine_v14::execute("series.chebyshev_eval", args)
}

// ---------------------------------------------------------------- optimize

/// The frozen solvers differentiate with an absolute step h = 1e-5. Once
/// |x| is so large that x + h == x the gradient is exactly 0 and a diverged
/// iteration reported `converged: true` (gradient_descent1d((x-3)^2, 0, 1.5)
/// ended at x = -3.8e11). Such a result is NO_CONVERGE.
fn false_convergence(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    let r = engine_v14::execute(op, args)?;
    let unresolvable = |x: f64| x + 1e-5 == x || x - 1e-5 == x;
    let xs: Vec<f64> = match r.get("x") {
        Some(Value::Array(a)) => a.iter().filter_map(Value::as_f64).collect(),
        Some(v) => v.as_f64().into_iter().collect(),
        None => Vec::new(),
    };
    if xs.iter().any(|&x| unresolvable(x)) {
        return Err("NO_CONVERGE");
    }
    Ok(r)
}

// ---------------------------------------------------------------- complex

#[derive(Clone, Copy)]
struct C {
    re: f64,
    im: f64,
}

fn c(v: &Value) -> Result<C, &'static str> {
    let a = v.as_array().ok_or("TYPE")?;
    if a.len() != 2 {
        return Err("SHAPE");
    }
    Ok(C { re: num(&a[0])?, im: num(&a[1])? })
}

fn out(z: C) -> Result<Value, &'static str> {
    if z.re.is_finite() && z.im.is_finite() { Ok(json!([z.re, z.im])) } else { Err("NONFINITE") }
}

fn mul(a: C, b: C) -> C {
    C { re: a.re * b.re - a.im * b.im, im: a.re * b.im + a.im * b.re }
}

/// Smith's division: no |b|^2, so no spurious overflow or underflow
/// (recip(1e-170) was DIV0, recip(1e170) was 0, [1e300,1e300]/[1e300,1e300]
/// was NONFINITE).
fn cdiv(a: C, b: C) -> Result<C, &'static str> {
    if b.re == 0.0 && b.im == 0.0 {
        return Err("DIV0");
    }
    Ok(if b.re.abs() >= b.im.abs() {
        let r = b.im / b.re;
        let d = b.re + b.im * r;
        C { re: (a.re + a.im * r) / d, im: (a.im - a.re * r) / d }
    } else {
        let r = b.re / b.im;
        let d = b.re * r + b.im;
        C { re: (a.re * r + a.im) / d, im: (a.im * r - a.re) / d }
    })
}

fn cdiv_op(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    out(cdiv(c(&args[0])?, c(&args[1])?)?)
}

fn recip(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 1)?;
    out(cdiv(C { re: 1.0, im: 0.0 }, c(&args[0])?)?)
}

/// tan z for |Im z| > 20 (tanh z for |Re z| > 20), where sin/cos overflowed:
/// tan(x + iy) = [2 sin 2x e^{-2|y|} + i sign(y)] to f64 precision.
fn tan(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    need(args, 1)?;
    let z = c(&args[0])?;
    if op == "cplx.tan" && z.im.abs() > 20.0 {
        return out(C { re: 2.0 * (2.0 * z.re).sin() * (-2.0 * z.im.abs()).exp(), im: 1.0f64.copysign(z.im) });
    }
    if op == "cplx.tanh" && z.re.abs() > 20.0 {
        return out(C { re: 1.0f64.copysign(z.re), im: 2.0 * (2.0 * z.im).sin() * (-2.0 * z.re.abs()).exp() });
    }
    // Moderate arguments: the frozen sin/cos quotient, with Smith's division.
    let (s, co) = if op == "cplx.tan" {
        (
            C { re: z.re.sin() * z.im.cosh(), im: z.re.cos() * z.im.sinh() },
            C { re: z.re.cos() * z.im.cosh(), im: -z.re.sin() * z.im.sinh() },
        )
    } else {
        (
            C { re: z.re.sinh() * z.im.cos(), im: z.re.cosh() * z.im.sin() },
            C { re: z.re.cosh() * z.im.cos(), im: z.re.sinh() * z.im.sin() },
        )
    };
    out(cdiv(s, co)?)
}

/// Principal square root without cancellation or overflow: t = sqrt((|x| +
/// |z|) / 2) carries the large part, the other part is |y| / 2t (sqrt(1 +
/// 1e-8 i) had lost its imaginary part; sqrt(1e308 + 1e308 i) overflowed).
/// The branch cut and signed zeros follow C99 csqrt, as before.
fn csqrt(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 1)?;
    let z = c(&args[0])?;
    if z.re == 0.0 && z.im == 0.0 {
        return engine_v14::execute("cplx.sqrt", args);
    }
    let big = z.re.abs().max(z.im.abs());
    let (x, y, k) = if big > 1e300 {
        (z.re / 4.0, z.im / 4.0, 2.0)
    } else if big < 1e-300 {
        (z.re * 2f64.powi(600), z.im * 2f64.powi(600), 2f64.powi(-300))
    } else {
        (z.re, z.im, 1.0)
    };
    let t = ((x.abs() + x.hypot(y)) / 2.0).sqrt();
    let r = if x >= 0.0 {
        C { re: t * k, im: y / (2.0 * t) * k }
    } else {
        C { re: y.abs() / (2.0 * t) * k, im: t.copysign(y) * k }
    };
    out(r)
}

/// ln|z| by log1p near |z| = 1 (ln(1 + 1e-10 i) had real part 0 instead of
/// 5e-21); the imaginary part and the branch cut are unchanged.
fn cln(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 1)?;
    let z = c(&args[0])?;
    let (ax, ay) = if z.re.abs() >= z.im.abs() { (z.re.abs(), z.im.abs()) } else { (z.im.abs(), z.re.abs()) };
    if ax == 0.0 {
        return Err("DOMAIN");
    }
    let h = ax.hypot(ay);
    let re = if (0.5..=2.0).contains(&h) { 0.5 * ((ax - 1.0) * (ax + 1.0) + ay * ay).ln_1p() } else { h.ln() };
    out(C { re, im: z.im.atan2(z.re) })
}

/// z / |z| with scaling ([1.7e308, 1.7e308] gave [0, 0]; [5e-324, 5e-324]
/// gave [1, 1]).
fn normalize(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 1)?;
    let z = c(&args[0])?;
    let s = z.re.abs().max(z.im.abs());
    if s == 0.0 {
        return Err("DOMAIN");
    }
    let (x, y) = (z.re / s, z.im / s);
    let r = x.hypot(y);
    out(C { re: x / r, im: y / r })
}

/// For n < 0 where z^|n| overflows, (1/z)^|n| (pow_int(2, -1050) was
/// NONFINITE, the answer is 8.3e-317).
fn pow_int(args: &[Value]) -> Result<Value, &'static str> {
    let r = engine_v14::execute("cplx.pow_int", args);
    if r != Err("NONFINITE") {
        return r;
    }
    let n = args[1].as_i64().ok_or("TYPE")?;
    if n >= 0 {
        return r;
    }
    let mut base = cdiv(C { re: 1.0, im: 0.0 }, c(&args[0])?)?;
    let mut e = n.unsigned_abs();
    let mut acc = C { re: 1.0, im: 0.0 };
    while e > 0 {
        if e & 1 == 1 {
            acc = mul(acc, base);
        }
        base = mul(base, base);
        e >>= 1;
    }
    out(acc)
}

/// 0^p = 0 for p > 0 and 1 for p = 0 (both were DOMAIN through ln 0).
fn pow_real(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let z = c(&args[0])?;
    let p = num(&args[1])?;
    if z.re == 0.0 && z.im == 0.0 && p >= 0.0 {
        return out(if p == 0.0 { C { re: 1.0, im: 0.0 } } else { C { re: 0.0, im: 0.0 } });
    }
    engine_v14::execute("cplx.pow_real", args)
}

/// cos and sin of an angle in degrees, reduced modulo 360 first (exact), with
/// exact values at multiples of 90. Converting 1e20 degrees to radians first
/// lost the angle entirely.
fn cis_deg(deg: f64) -> C {
    // Reduce to r in [0, 360) and then to the nearest quadrant, both exactly,
    // so the radian conversion only ever sees |rest| <= 45 degrees.
    let r = deg.rem_euclid(360.0);
    let q = (r / 90.0).round();
    let rest = r - 90.0 * q;
    let (s, co) = if rest == 0.0 { (0.0, 1.0) } else { rest.to_radians().sin_cos() };
    match q as i64 % 4 {
        0 => C { re: co, im: s },
        1 => C { re: -s, im: co },
        2 => C { re: -co, im: -s },
        _ => C { re: s, im: -co },
    }
}

fn from_polar_deg(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let r = num(&args[0])?;
    let t = num(&args[1])?;
    if r < 0.0 {
        return Err("DOMAIN");
    }
    if !t.is_finite() {
        return Err("NONFINITE");
    }
    let u = cis_deg(t);
    out(C { re: r * u.re, im: r * u.im })
}

fn rotate_deg(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let z = c(&args[0])?;
    let t = num(&args[1])?;
    if !t.is_finite() {
        return Err("NONFINITE");
    }
    out(mul(z, cis_deg(t)))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("routed")
    }

    fn close(a: &Value, b: &[f64], rel: f64) -> bool {
        let a: Vec<f64> = a.as_array().unwrap().iter().map(|v| v.as_f64().unwrap()).collect();
        a.len() == b.len() && a.iter().zip(b).all(|(x, y)| (x - y).abs() <= rel * y.abs().max(f64::MIN_POSITIVE))
    }

    #[test]
    fn lists_never_carry_null() {
        // were [null] and lists of nulls
        assert_eq!(run("num.forward_diff", json!([[1e308, -1e308], 1])), Err("NONFINITE"));
        assert_eq!(run("num.backward_diff", json!([[-1e308, 1e308], 2])).unwrap(), json!([1e308]));
        assert_eq!(run("num.central_diff", json!([[1e308, 0, -1e308], 1])).unwrap(), json!([-1e308]));
        assert_eq!(run("num.cumulative_trapezoid", json!([[-1e308, 1e308], [0.5, 0.5]])).unwrap(), json!([0.0, 1e308]));
        assert_eq!(run("num.linspace", json!([-1e308, 1e308, 3])).unwrap(), json!([-1e308, 0.0, 1e308]));
        assert_eq!(run("num.logspace", json!([0, 400, 2])), Err("NONFINITE"));
        assert!(close(&run("num.geomspace", json!([1e-300, 1e300, 13])).unwrap(),
            &(0..13).map(|i| 10f64.powi(-300 + 50 * i)).collect::<Vec<_>>(), 1e-13));
        assert_eq!(run("num.geomspace", json!([1, 1000, 4])).unwrap().as_array().unwrap()[3], json!(1000.0));
        assert_eq!(run("cplx.to_polar", json!([[1.7e308, 1.7e308]])), Err("NONFINITE"));
        // unchanged where the frozen result was right
        assert_eq!(run("num.linspace", json!([0, 1, 5])).unwrap(), json!([0.0, 0.25, 0.5, 0.75, 1.0]));
        assert_eq!(run("num.forward_diff", json!([[1, 4, 9], 1])).unwrap(), json!([3.0, 5.0]));
    }

    #[test]
    fn no_intermediate_overflow() {
        // were 0.0, 0.0, 0.0, NONFINITE, NONFINITE
        assert_eq!(run("num.inv_lerp", json!([-1e308, 1e308, 0])).unwrap(), json!(0.5));
        assert_eq!(run("num.map_range", json!([0, -1e308, 1e308, 0, 1])).unwrap(), json!(0.5));
        assert_eq!(run("num.interpolate_linear", json!([[-1e308, 1e308], [0, 1], 0])).unwrap(), json!(0.5));
        assert_eq!(run("num.derivative3", json!([-1e308, 1e308, 1])).unwrap(), json!(1e308));
        let d5 = run("num.derivative5", json!([-1e308, -1e308, 1e308, 1e308, 1])).unwrap().as_f64().unwrap();
        assert!((d5 - 1.1666666666666667e308).abs() < 1e293, "{d5}");
        assert_eq!(run("num.inv_lerp", json!([10, 20, 12.5])).unwrap(), json!(0.25));
        assert_eq!(run("num.map_range", json!([5, 0, 10, 0, 100])).unwrap(), json!(50.0));
        assert_eq!(run("num.interpolate_linear", json!([[0, 1, 2], [0, 10, 20], 1.5])).unwrap(), json!(15.0));
        assert_eq!(run("num.interpolate_linear", json!([[0, 1, 2], [0, 10, 20], 2])).unwrap(), json!(20.0));
        assert_eq!(run("num.interpolate_linear", json!([[0, 1, 2], [0, 10, 20], 0])).unwrap(), json!(0.0));
    }

    #[test]
    fn series_fixes() {
        let g = run("series.geometric_sum", json!([1, 0.9999999999, 10])).unwrap().as_f64().unwrap();
        assert!((g - 9.9999999955).abs() < 1e-12, "{g}");
        assert_eq!(run("series.geometric_sum", json!([1, 0.5, 3])).unwrap(), json!(1.75));
        let a = run("series.aitken", json!([[1e-20, 2e-20, 2.5e-20]])).unwrap().as_f64().unwrap();
        assert!((a - 3e-20).abs() < 1e-34, "{a}");
        assert_eq!(run("series.aitken", json!([[1, 1.5, 1.75]])).unwrap(), json!(2.0));
        assert_eq!(run("series.aitken", json!([[1, 2, 3]])), Err("SINGULAR"));
        assert_eq!(run("series.chebyshev_eval", json!([{"c": [], "lo": -1, "hi": 1}, 0])), Err("ARG"));
    }

    #[test]
    fn diverged_descent_is_not_converged() {
        assert_eq!(run("optimize.gradient_descent1d", json!([{"e": "(x-3)*(x-3)"}, 0, 1.5])), Err("NO_CONVERGE"));
    }

    #[test]
    fn complex_fixes() {
        assert_eq!(run("cplx.recip", json!([[1e-170, 0]])).unwrap(), json!([1e170, 0.0]));
        assert_eq!(run("cplx.recip", json!([[1e170, 0]])).unwrap(), json!([1e-170, 0.0]));
        assert_eq!(run("cplx.recip", json!([[1e-160, 0]])).unwrap(), json!([1e160, 0.0]));
        assert_eq!(run("cplx.div", json!([[1, 0], [1e-170, 1e-170]])).unwrap(), json!([5e169, -5e169]));
        assert_eq!(run("cplx.div", json!([[1e300, 1e300], [1e300, 1e300]])).unwrap(), json!([1.0, 0.0]));
        assert_eq!(run("cplx.div", json!([[1, 2], [3, 4]])).unwrap(), json!([0.44, 0.08]));
        assert_eq!(run("cplx.div", json!([[1, 2], [0, 0]])), Err("DIV0"));
        assert_eq!(run("cplx.tan", json!([[0, 400]])).unwrap(), json!([0.0, 1.0]));
        assert_eq!(run("cplx.tanh", json!([[400, 0]])).unwrap(), json!([1.0, 0.0]));
        assert!(close(&run("cplx.sqrt", json!([[1e308, 1e308]])).unwrap(), &[1.09868411346781e154, 4.5508986056222734e153], 1e-15));
        assert!(close(&run("cplx.sqrt", json!([[1, 1e-8]])).unwrap(), &[1.0, 5e-9], 1e-15));
        assert!(close(&run("cplx.sqrt", json!([[-1, 1e-8]])).unwrap(), &[5e-9, 1.0], 1e-15));
        assert_eq!(run("cplx.sqrt", json!([[-4, 0]])).unwrap(), json!([0.0, 2.0]));
        assert_eq!(run("cplx.sqrt", json!([[-4, -0.0]])).unwrap(), json!([0.0, -2.0]));
        assert!(close(&run("cplx.ln", json!([[1, 1e-10]])).unwrap(), &[5.0000000000000005e-21, 1e-10], 1e-15));
        assert_eq!(run("cplx.ln", json!([[0, 0]])), Err("DOMAIN"));
        let pi = std::f64::consts::PI;
        assert_eq!(run("cplx.ln", json!([[-1, 0]])).unwrap(), json!([0.0, pi]));
        let h = std::f64::consts::FRAC_1_SQRT_2;
        assert!(close(&run("cplx.normalize", json!([[1.7e308, 1.7e308]])).unwrap(), &[h, h], 2e-16));
        assert!(close(&run("cplx.normalize", json!([[5e-324, 5e-324]])).unwrap(), &[h, h], 2e-16));
        // 2^-1050 is the subnormal with bit pattern 2^24 (2f64.powi(-1050) is 0 on
        // some targets: it inverts 2^1050 = inf).
        let want = f64::from_bits(1u64 << 24);
        assert_eq!(run("cplx.pow_int", json!([[2, 0], -1050])).unwrap(), json!([want, 0.0]));
        assert_eq!(run("cplx.pow_int", json!([[1, 1], 2])).unwrap(), json!([0.0, 2.0]));
        assert_eq!(run("cplx.pow_real", json!([[0, 0], 2.0])).unwrap(), json!([0.0, 0.0]));
        assert_eq!(run("cplx.pow_real", json!([[0, 0], 0.0])).unwrap(), json!([1.0, 0.0]));
        assert!(close(&run("cplx.from_polar_deg", json!([1, 1e20])).unwrap(), &[0.17364817766693036, -0.984807753012208], 1e-15));
        assert_eq!(run("cplx.from_polar_deg", json!([2, 90])).unwrap(), json!([0.0, 2.0]));
        assert_eq!(run("cplx.rotate_deg", json!([[1, 0], 90])).unwrap(), json!([0.0, 1.0]));
        assert!(close(&run("cplx.rotate_deg", json!([[1, 0], 1e20])).unwrap(), &[0.17364817766693036, -0.984807753012208], 1e-15));
    }
}
