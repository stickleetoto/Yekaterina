use serde_json::{json, Value};
use crate::dist_large_v2;
use std::f64::consts::{E, PI};

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    if op.starts_with("special.") { Some(run(op, args)) } else { None }
}

fn run(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    match op {
        "special.gamma" => unary(args, gamma),
        "special.log_gamma" => unary(args, log_gamma),
        "special.beta" => beta(args, false),
        "special.log_beta" => beta(args, true),
        "special.erf" => unary(args, libm::erf),
        "special.erfc" => unary(args, libm::erfc),
        "special.digamma" => unary(args, digamma),
        "special.trigamma" => unary(args, trigamma),
        "special.bessel_j0" => unary(args, |x| libm::j0(x)),
        "special.bessel_j1" => unary(args, |x| libm::j1(x)),
        "special.bessel_jn" => jn(args),
        "special.bessel_i0" => unary(args, |x| bessel_in(0, x)),
        "special.bessel_i1" => unary(args, |x| bessel_in(1, x)),
        "special.zeta" => unary(args, zeta),
        "special.eta" => unary(args, eta),
        "special.lambert_w0" => unary(args, |x| lambert_w(x, 0)),
        "special.lambert_wm1" => unary(args, |x| lambert_w(x, -1)),
        "special.sinc" => unary(args, |x| if x.abs() < 1e-15 { 1.0 } else { x.sin() / x }),
        "special.gamma_p" => binary_dom(args, gamma_p),
        "special.gamma_q" => binary_dom(args, gamma_q),
        "special.beta_inc" => {
            if args.len() != 3 { return Err("ARG"); }
            let v = beta_inc(num(&args[0])?, num(&args[1])?, num(&args[2])?);
            if v.is_nan() { Err("DOMAIN") } else { finite(v) }
        }
        _ => Err("OP"),
    }
}

fn num(v: &Value) -> Result<f64, &'static str> {
    let x = v.as_f64().ok_or("TYPE")?;
    if x.is_finite() { Ok(x) } else { Err("NONFINITE") }
}
fn unary<F: FnOnce(f64) -> f64>(a: &[Value], f: F) -> Result<Value, &'static str> {
    if a.len() != 1 { return Err("ARG"); }
    finite(f(num(&a[0])?))
}
fn finite(x: f64) -> Result<Value, &'static str> { if x.is_finite() { Ok(json!(x)) } else { Err("DOMAIN") } }
fn binary_dom<F: FnOnce(f64, f64) -> f64>(a: &[Value], f: F) -> Result<Value, &'static str> {
    if a.len() != 2 { return Err("ARG"); }
    let v = f(num(&a[0])?, num(&a[1])?);
    if v.is_nan() { Err("DOMAIN") } else { finite(v) }
}

fn gamma(x: f64) -> f64 { libm::tgamma(x) }
fn log_gamma(x: f64) -> f64 { if x <= 0.0 { f64::NAN } else { libm::lgamma(x) } }

fn beta(args: &[Value], log: bool) -> Result<Value, &'static str> {
    if args.len() != 2 { return Err("ARG"); }
    let a = num(&args[0])?;
    let b = num(&args[1])?;
    if a <= 0.0 || b <= 0.0 { return Err("DOMAIN"); }
    let lb = log_beta_accurate(a, b);
    finite(if log { lb } else { lb.exp() })
}

/// Stirling series tail S(z) with ln Gamma(z) = (z - 1/2) ln z - z + ln(2 pi)/2 + S(z),
/// accurate to f64 for z >= 1000.
fn stirling_tail(z: f64) -> f64 {
    let r = 1.0 / z;
    let r2 = r * r;
    r * (1.0 / 12.0 - r2 * (1.0 / 360.0 - r2 * (1.0 / 1260.0 - r2 / 1680.0)))
}

/// ln B(a, b). v2.2: lgamma(a) + lgamma(b) - lgamma(a + b) cancels about
/// log10(lgamma(max)) digits once an argument is large (B(1e-5, 1e5) was off
/// by 6.8e-11 relative); above 1000 the difference is taken in closed form.
pub(crate) fn log_beta_accurate(a: f64, b: f64) -> f64 {
    let (s, l) = if a < b { (a, b) } else { (b, a) };
    if l < 1000.0 {
        return libm::lgamma(a) + libm::lgamma(b) - libm::lgamma(a + b);
    }
    if s >= 1000.0 {
        let t = a + b;
        return (a - 0.5) * (a / t).ln() + (b - 0.5) * (b / t).ln() - 0.5 * t.ln()
            + 0.5 * (2.0 * std::f64::consts::PI).ln()
            + stirling_tail(a) + stirling_tail(b) - stirling_tail(t);
    }
    // ln Gamma(l + s) - ln Gamma(l)
    let d = (l - 0.5) * (s / l).ln_1p() + s * (l + s).ln() - s + stirling_tail(l + s) - stirling_tail(l);
    libm::lgamma(s) - d
}

/// The positive root of digamma as a double-double, and the Taylor
/// coefficients psi^(k)(x0) / k! (k = 1..26, mpmath at 50 digits).
const DIGAMMA_ROOT: (f64, f64) = (1.4616321449683622, 9.549995429965697e-17);
const DIGAMMA_ROOT_TAYLOR: [f64; 26] = [
    0.9676722454476212, -0.4427631689835921, 0.258499760955651, -0.16394270544240652,
    0.10782405069126237, -0.07219956125645471, 0.04880428816414311, -0.03316112647484736,
    0.022597648232218104, -0.01542476590494896, 0.010538791616612175, -0.007204534386356869,
    0.004926781395729853, -0.003369801655439328, 0.002305126326734928, -0.0015769367714301972,
    0.0010788252019162967, -0.0007380709389960052, 0.000504953265834602, -0.0003454680251063077,
    0.00023635601564027053, -0.00016170622091974803, 0.0001106337276874741, -7.569179582195066e-05,
    5.178575795222081e-05, -3.5430070947659604e-05,
];

/// v2.2: the asymptotic series used to start at x >= 8 and stop at the
/// 1/(252 x^6) term, so every x below about 100 was off by about 1e-10
/// (digamma(1) = -0.5772156651431194). It now starts at x >= 10 with terms
/// through x^-14, and a Taylor series around the positive root keeps the
/// relative accuracy where the value goes through zero.
fn digamma(mut x: f64) -> f64 {
    if x <= 0.0 { return f64::NAN; }
    let d = (x - DIGAMMA_ROOT.0) - DIGAMMA_ROOT.1;
    if d.abs() < 0.25 {
        return DIGAMMA_ROOT_TAYLOR.iter().rev().fold(0.0, |acc, c| acc * d + c) * d;
    }
    let mut r = 0.0;
    while x < 10.0 { r -= 1.0 / x; x += 1.0; }
    let inv = 1.0 / x; let inv2 = inv * inv;
    let tail = inv2 * (1.0 / 12.0 - inv2 * (1.0 / 120.0 - inv2 * (1.0 / 252.0 - inv2 * (1.0 / 240.0
        - inv2 * (1.0 / 132.0 - inv2 * (691.0 / 32760.0 - inv2 / 12.0))))));
    r + x.ln() - 0.5 * inv - tail
}
/// v2.2: same truncation as digamma (trigamma(1) was off by 2.4e-10); now
/// x >= 10 with terms through x^-15.
fn trigamma(mut x: f64) -> f64 {
    if x <= 0.0 { return f64::NAN; }
    let mut r = 0.0;
    while x < 10.0 { r += 1.0 / (x * x); x += 1.0; }
    let inv = 1.0 / x; let inv2 = inv * inv;
    let tail = inv2 * inv * (1.0 / 6.0 - inv2 * (1.0 / 30.0 - inv2 * (1.0 / 42.0 - inv2 * (1.0 / 30.0
        - inv2 * (5.0 / 66.0 - inv2 * (691.0 / 2730.0 - inv2 * 7.0 / 6.0))))));
    r + inv + 0.5 * inv2 + tail
}

fn fact(n: u32) -> f64 { (1..=n).fold(1.0, |a, b| a * b as f64) }
fn bessel_in(n: u32, x: f64) -> f64 {
    let h = x / 2.0;
    let mut sum = 0.0;
    let mut term = h.powi(n as i32) / fact(n);
    for k in 0..512 {
        if k > 0 { term *= h * h / ((k as f64) * (n as f64 + k as f64)); }
        sum += term;
        if !sum.is_finite() || !term.is_finite() { return f64::NAN; }
        if term.abs() <= 2.0 * f64::EPSILON * sum.abs().max(f64::MIN_POSITIVE) { break; }
    }
    sum
}
fn jn(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 2 { return Err("ARG"); }
    let n = args[0].as_u64().ok_or("TYPE")?;
    if n > 64 { return Err("LIMIT"); }
    finite(libm::jn(n as i32, num(&args[1])?))
}

// Euler transform of the alternating Dirichlet series.  A small, fixed
// difference table converges rapidly across s>0 and avoids the old 200k-term
// slow/low-accuracy path for small s.
fn eta(s: f64) -> f64 {
    if s <= 0.0 { return f64::NAN; }
    const N: usize = 128;
    let mut a = (0..N).map(|n| ((n + 1) as f64).powf(-s)).collect::<Vec<_>>();
    let mut sum = 0.0;
    let mut factor = 0.5;
    for len in (1..=N).rev() {
        sum += factor * a[0];
        if len == 1 { break; }
        for i in 0..len - 1 { a[i] -= a[i + 1]; }
        factor *= 0.5;
    }
    sum
}
fn zeta(s: f64) -> f64 {
    if s <= 0.0 || (s - 1.0).abs() <= 8.0 * f64::EPSILON { return f64::NAN; }
    let den = -((1.0 - s) * std::f64::consts::LN_2).exp_m1();
    eta(s) / den
}

/// 1/e as a double-double.
const INV_E: (f64, f64) = (0.36787944117144233, -1.2428753672788363e-17);

fn lambert_w(x: f64, branch: i8) -> f64 {
    let min = -1.0 / E;
    if x < min || (branch == -1 && !(x < 0.0 && x >= min)) { return f64::NAN; }
    // v2.2: within 1e-6 of the branch point use the series in
    // p = sqrt(2 (1 + e x)), with 1 + e x formed from a double-double 1/e.
    // The old snap to -1 over a 32-ulp window was off by up to 1e-7.
    let d = (x + INV_E.0) + INV_E.1;
    if d >= 0.0 && d < 1e-7 {
        let p = (2.0 * E * d).sqrt() * if branch == 0 { 1.0 } else { -1.0 };
        let p2 = p * p;
        return -1.0 + p - p2 / 3.0 + 11.0 / 72.0 * p2 * p - 43.0 / 540.0 * p2 * p2
            + 769.0 / 17280.0 * p2 * p2 * p - 221.0 / 8505.0 * p2 * p2 * p2;
    }
    if (x - min).abs() <= 8.0 * f64::EPSILON { return -1.0; }
    if x == 0.0 { return if branch == 0 { 0.0 } else { f64::NAN }; }

    let q2 = 2.0 * (E * x + 1.0);
    let mut w = if q2 >= 0.0 && q2 < 0.04 {
        let q = q2.sqrt();
        if branch == 0 { -1.0 + q - q*q/3.0 + 11.0*q*q*q/72.0 }
        else { -1.0 - q - q*q/3.0 - 11.0*q*q*q/72.0 }
    } else if branch == 0 {
        // The asymptotic log(x)-log(log(x)) seed is undefined at x=1
        // and poor for moderate positive x.  log1p(x) is finite across this
        // transition and gives Halley a robust principal-branch seed.
        if x < 3.0 { x.ln_1p() } else { let l = x.ln(); l - l.ln() }
    } else {
        let l1 = (-x).ln(); l1 - (-l1).ln()
    };

    for _ in 0..100 {
        let ew = w.exp();
        let f = w * ew - x;
        let wp = w + 1.0;
        if wp.abs() < 1e-14 { break; }
        let den = ew * wp - (wp + 1.0) * f / (2.0 * wp);
        if !den.is_finite() || den == 0.0 { break; }
        let nw = w - f / den;
        if !nw.is_finite() { return f64::NAN; }
        if (nw - w).abs() < 1e-14 * (1.0 + nw.abs()) { return nw; }
        w = nw;
    }
    let residual = w * w.exp() - x;
    if residual.abs() <= 1e-12 * (1.0 + x.abs()) { w } else { f64::NAN }
}

// ---------------------------------------------------------------------------
// Regularized incomplete gamma and beta.
//
// These are the foundation the t, chi-square and F distributions are built on,
// and without them the engine could produce a test statistic but never a
// p-value. Both use the standard series/continued-fraction pair, with a fixed
// iteration cap and a fixed tolerance: the loop count must not depend on the
// input in a way that could differ between runs or platforms, because this
// engine's contract is byte-identical output.

/// Iterations are capped so the loop is bounded. v2.2: the cap was 300 and
/// was reached silently for large parameters (gamma_p(1e4, 1e4) needs about
/// 850 terms and returned 0.49994 instead of 0.50133; beta_inc(1e6, 1e6, 0.5)
/// returned 0.4999996). The loops still stop as soon as they converge, so
/// every result that converged before is unchanged; one that does not
/// converge within the cap is NaN (`DOMAIN`), never a truncated value.
const INC_MAX_ITER: usize = 1_000_000;
const INC_EPS: f64 = 3.0e-16;
/// Guards the continued fractions against a zero denominator.
const INC_TINY: f64 = 1.0e-300;

/// Series expansion for P(a, x), used where it converges fastest: x < a + 1.
fn gamma_p_series(a: f64, x: f64) -> f64 {
    let mut ap = a;
    let mut del = 1.0 / a;
    let mut sum = del;
    let mut converged = false;
    for _ in 0..INC_MAX_ITER {
        ap += 1.0;
        del *= x / ap;
        sum += del;
        if del.abs() < sum.abs() * INC_EPS { converged = true; break; }
    }
    if !converged { return f64::NAN; }
    sum * gamma_prefix(a, x).exp()
}

/// a ln x - x - ln Gamma(a). v2.2: for a >= 1000 in closed form, with
/// x = a (1 + t): a (ln(1 + t) - t) + ln(a / 2 pi) / 2 - S(a), which avoids
/// cancelling terms of size a ln a (1e-11 relative at a = 1e4, 3e-9 at 1e6).
fn gamma_prefix(a: f64, x: f64) -> f64 {
    if a < 1000.0 {
        return -x + a * x.ln() - libm::lgamma(a);
    }
    let t = (x - a) / a;
    a * log1p_minus(t) + 0.5 * (a / (2.0 * std::f64::consts::PI)).ln() - stirling_tail(a)
}

/// ln(1 + t) - t, accurate for small t.
pub(crate) fn log1p_minus(t: f64) -> f64 {
    if t.abs() >= 0.25 {
        return t.ln_1p() - t;
    }
    // -t^2/2 + t^3/3 - t^4/4 + ...
    let mut term = t * t;
    let mut sum = 0.0;
    let mut k = 2.0;
    loop {
        let add = term / k;
        sum += if (k as i64) % 2 == 0 { -add } else { add };
        if add.abs() <= f64::EPSILON * 0.5 * sum.abs() || k > 60.0 { break; }
        term *= t;
        k += 1.0;
    }
    sum
}

/// Continued fraction for Q(a, x) by modified Lentz, used where the series is
/// slow: x >= a + 1.
fn gamma_q_cf(a: f64, x: f64) -> f64 {
    let mut b = x + 1.0 - a;
    let mut c = 1.0 / INC_TINY;
    let mut d = 1.0 / b;
    let mut h = d;
    let mut converged = false;
    for i in 1..=INC_MAX_ITER {
        let an = -(i as f64) * (i as f64 - a);
        b += 2.0;
        d = an * d + b;
        if d.abs() < INC_TINY { d = INC_TINY; }
        c = b + an / c;
        if c.abs() < INC_TINY { c = INC_TINY; }
        d = 1.0 / d;
        let del = d * c;
        h *= del;
        if (del - 1.0).abs() < INC_EPS { converged = true; break; }
    }
    if !converged { return f64::NAN; }
    gamma_prefix(a, x).exp() * h
}

/// Regularized lower incomplete gamma P(a, x). NaN outside the domain, which
/// the caller turns into DOMAIN.
pub(crate) fn gamma_p(a: f64, x: f64) -> f64 {
    if a <= 0.0 || x < 0.0 { return f64::NAN; }
    if x == 0.0 { return 0.0; }
    if a > dist_large_v2::LARGE { return dist_large_v2::gamma_large(a, x).0; }
    if x < a + 1.0 { gamma_p_series(a, x) } else { 1.0 - gamma_q_cf(a, x) }
}

/// Regularized upper incomplete gamma Q(a, x) = 1 - P(a, x). Computed on its
/// own branch rather than as 1 - P so the far tail keeps its relative accuracy;
/// subtracting a number very close to 1 would throw away the digits that matter
/// for a small p-value.
pub(crate) fn gamma_q(a: f64, x: f64) -> f64 {
    if a <= 0.0 || x < 0.0 { return f64::NAN; }
    if x == 0.0 { return 1.0; }
    if a > dist_large_v2::LARGE { return dist_large_v2::gamma_large(a, x).1; }
    if x < a + 1.0 {
        let p = gamma_p_series(a, x);
        // v2.2: when P is close to 1, 1 - P cancels the digits of Q
        // (gamma_q(0.001, 1) lost 12); the continued fraction, which converges
        // for every x > 0, gives Q directly.
        if p > 0.9 {
            if x < 0.5 { return dist_large_v2::gamma_q_small(a, x); }
            let q = gamma_q_cf(a, x);
            if q.is_finite() { return q; }
        }
        1.0 - p
    } else { gamma_q_cf(a, x) }
}

/// Continued fraction for the incomplete beta, by modified Lentz.
fn beta_cf(a: f64, b: f64, x: f64) -> f64 {
    let qab = a + b;
    let qap = a + 1.0;
    let qam = a - 1.0;
    let mut c = 1.0;
    let mut d = 1.0 - qab * x / qap;
    if d.abs() < INC_TINY { d = INC_TINY; }
    d = 1.0 / d;
    let mut h = d;
    let mut converged = false;
    for m in 1..=INC_MAX_ITER {
        let m = m as f64;
        let m2 = 2.0 * m;
        // Even step.
        let aa = m * (b - m) * x / ((qam + m2) * (a + m2));
        d = 1.0 + aa * d;
        if d.abs() < INC_TINY { d = INC_TINY; }
        c = 1.0 + aa / c;
        if c.abs() < INC_TINY { c = INC_TINY; }
        d = 1.0 / d;
        h *= d * c;
        // Odd step.
        let aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2));
        d = 1.0 + aa * d;
        if d.abs() < INC_TINY { d = INC_TINY; }
        c = 1.0 + aa / c;
        if c.abs() < INC_TINY { c = INC_TINY; }
        d = 1.0 / d;
        let del = d * c;
        h *= del;
        if (del - 1.0).abs() < INC_EPS { converged = true; break; }
    }
    if converged { h } else { f64::NAN }
}

/// ln of x^a (1 - x)^b / B(a, b). v2.2: for a, b >= 1000 in closed form
/// (Stirling differences, logarithms of ratios near 1), which avoids
/// cancelling lgamma terms of size 1e5 and more (beta_inc(1e4, 1e4, 0.5)
/// was 0.5000000000141).
fn beta_front(a: f64, b: f64, x: f64) -> f64 {
    if a < 1000.0 && b < 1000.0 {
        return libm::lgamma(a + b) - libm::lgamma(a) - libm::lgamma(b) + a * x.ln() + b * (1.0 - x).ln();
    }
    if a < 1000.0 || b < 1000.0 {
        // v2.3: one parameter large, one small (the t and F distributions with
        // large degrees of freedom): ln B by the Stirling difference, not a
        // difference of lgamma values of size 1e6 (p_t(1.3, 1e6) was 1.6e-9 off).
        return a * x.ln() + b * (1.0 - x).ln() - log_beta_accurate(a, b);
    }
    let t = a + b;
    let u = (x * b - (1.0 - x) * a) / a; // x t / a - 1
    let v = ((1.0 - x) * a - x * b) / b; // (1 - x) t / b - 1
    a * u.ln_1p() + b * v.ln_1p() + 0.5 * (a * b / t).ln() - 0.5 * (2.0 * std::f64::consts::PI).ln()
        - (stirling_tail(a) + stirling_tail(b) - stirling_tail(t))
}

/// Regularized incomplete beta I_x(a, b).
pub(crate) fn beta_inc(a: f64, b: f64, x: f64) -> f64 {
    if a <= 0.0 || b <= 0.0 || !(0.0..=1.0).contains(&x) { return f64::NAN; }
    if x == 0.0 { return 0.0; }
    if x == 1.0 { return 1.0; }
    let front = beta_front(a, b, x).exp();
    // The fraction converges quickly only on one side of this point; the
    // symmetry I_x(a,b) = 1 - I_(1-x)(b,a) covers the other.
    if x < (a + 1.0) / (a + b + 2.0) {
        front * beta_cf(a, b, x) / a
    } else {
        1.0 - front * beta_cf(b, a, 1.0 - x) / b
    }
}

/// I_x(a, b) with y = 1 - x supplied exactly by the caller (v2.3): the t and
/// binomial distributions know 1 - x as t^2 / (df + t^2) or p, and forming it
/// as 1.0 - x loses the digits of a small y (t_cdf(-1.5, 1e10) was 1.2e-7
/// off).
pub(crate) fn beta_inc_xy(a: f64, b: f64, x: f64, y: f64) -> f64 {
    if a <= 0.0 || b <= 0.0 || !(0.0..=1.0).contains(&x) || !(0.0..=1.0).contains(&y) { return f64::NAN; }
    if x == 0.0 { return 0.0; }
    if y == 0.0 { return 1.0; }
    let front = beta_front_xy(a, b, x, y).exp();
    if x < (a + 1.0) / (a + b + 2.0) {
        front * beta_cf(a, b, x) / a
    } else {
        1.0 - front * beta_cf(b, a, y) / b
    }
}

/// beta_front with ln x and ln y each taken from the smaller of the two
/// (ln x = ln1p(-y) when x is near 1).
pub(crate) fn beta_front_xy(a: f64, b: f64, x: f64, y: f64) -> f64 {
    let lx = if x > 0.5 { (-y).ln_1p() } else { x.ln() };
    let ly = if y > 0.5 { (-x).ln_1p() } else { y.ln() };
    if a < 1000.0 && b < 1000.0 {
        return libm::lgamma(a + b) - libm::lgamma(a) - libm::lgamma(b) + a * lx + b * ly;
    }
    if a < 1000.0 || b < 1000.0 {
        return a * lx + b * ly - log_beta_accurate(a, b);
    }
    let t = a + b;
    let u = (x * b - y * a) / a;
    let v = (y * a - x * b) / b;
    a * u.ln_1p() + b * v.ln_1p() + 0.5 * (a * b / t).ln() - 0.5 * (2.0 * std::f64::consts::PI).ln()
        - (stirling_tail(a) + stirling_tail(b) - stirling_tail(t))
}
