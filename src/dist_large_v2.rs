//! Chi-square, gamma and F probabilities at very large parameters (v2.21,
//! `docs/THEME_HARDENING.md`).
//!
//! The series and continued fractions of `special_functions` need about
//! sqrt(a) terms and lose digits to 1 - x: beyond 1e10 degrees of freedom the
//! F quantile drifted (1e-5 off at 1e13, 1e-2 at 1e15) and then gave numbers
//! that meant nothing (`prob.f_cdf(2, 10, 1e18)` was -8.3e285), and chi-square
//! had no answer from 1e11. Here the first term of the uniform asymptotic
//! expansions (DLMF 8.12.7 and 8.18.9) is used; the next one is smaller by
//! the parameter itself, more than 1e9.

use std::f64::consts::PI;

use crate::special_functions::{beta_front_xy, gamma_p, gamma_q, log1p_minus};

/// Parameters above which the expansions are used.
pub(crate) const LARGE: f64 = 1e9;

/// (P, Q) from the exponent h = r eta^2 / 2 >= 0, the side of the mean and
/// c0(eta) / sqrt(2 pi r).
fn tails(h: f64, above: bool, correction: f64) -> (f64, f64) {
    let near = 0.5 * libm::erfc(h.sqrt());
    let shift = (-h).exp() * correction;
    if above { (0.5 * libm::erfc(-h.sqrt()) - shift, near + shift) } else { (near - shift, 0.5 * libm::erfc(-h.sqrt()) + shift) }
}

/// Regularized incomplete gamma functions P(a, x) and Q(a, x) for a > LARGE.
pub(crate) fn gamma_large(a: f64, x: f64) -> (f64, f64) {
    let mu = (x - a) / a;
    let half_eta2 = -log1p_minus(mu);
    let h = half_eta2 * a;
    if h > 800.0 {
        return if mu > 0.0 { (1.0, 0.0) } else { (0.0, 1.0) };
    }
    // |eta| < 1.3e-3 here
    let eta = (2.0 * half_eta2).sqrt().copysign(mu);
    let c0 = -1.0 / 3.0 + eta * (1.0 / 12.0 - eta * (2.0 / 135.0 - eta / 864.0));
    tails(h, mu > 0.0, c0 / (2.0 * PI * a).sqrt())
}

/// Q(a, x) where it is small although x is small too: a near 0. The continued
/// fraction creeps there and stops too early (`special.gamma_q(1e-3, 1e-4)`
/// was 2e-9 off; at 1e-10 it ran a million terms). From
/// P = x^a / Gamma(1 + a) (1 + a sum (-x)^n / (n! (a + n))), x < 1/2.
pub(crate) fn gamma_q_small(a: f64, x: f64) -> f64 {
    let (mut sum, mut term, mut n) = (0.0f64, 1.0, 0.0);
    while n < 30.0 {
        n += 1.0;
        term *= -x / n;
        let add = term / (a + n);
        sum += add;
        if add.abs() < 1e-17 * sum.abs() {
            break;
        }
    }
    // ln Gamma(1 + a) by its series at 0: 1 + a would drop digits of a
    let ln_gamma = if a < 1e-3 {
        a * (-0.577_215_664_901_532_9 + a * (0.822_467_033_424_113_2 - a * (0.400_685_634_386_531_4 - a * (0.270_580_808_427_784_6 - a * 0.207_385_551_028_673_98))))
    } else {
        libm::lgamma(1.0 + a)
    };
    let l = a * x.ln() - ln_gamma;
    -l.exp_m1() - l.exp() * a * sum
}

/// F distribution with both degrees of freedom above 2 LARGE.
fn f_both_large(f: f64, d1: f64, d2: f64) -> (f64, f64) {
    // x = d1 f / (d1 f + d2) against x0 = d1 / (d1 + d2), as 1 + u and 1 + v
    // times x0 and 1 - x0
    let (big, w1, w2) = if d1 > d2 { (d1, 1.0, d2 / d1) } else { (d2, d1 / d2, 1.0) };
    let below = w1 * f + w2;
    let (u, v) = (w2 * (f - 1.0) / below, -w1 * (f - 1.0) / below);
    let (x0, y0) = (w1 / (w1 + w2), w2 / (w1 + w2));
    let half_eta2 = -(x0 * log1p_minus(u) + y0 * log1p_minus(v));
    let h = half_eta2 * big * (w1 + w2) / 2.0;
    if h.is_nan() || h > 800.0 {
        return if f > 1.0 { (1.0, 0.0) } else { (0.0, 1.0) };
    }
    let s = (x0 * y0).sqrt();
    let c0 = if u.abs().max(v.abs()) < 1e-9 {
        (1.0 - 2.0 * x0) / (3.0 * s)
    } else {
        1.0 / (2.0 * half_eta2).sqrt().copysign(u) - s / (x0 * u)
    };
    // sign: P = erfc(-eta..)/2 + front (c0), front = exp(-h) / sqrt(2 pi r)
    tails(h, f > 1.0, -c0 / (PI * (w1 + w2)).sqrt() / big.sqrt())
}

/// (P(F < f), P(F > f)) with f > 0 and at least one of the degrees of
/// freedom large (the caller decides; exact in the limit).
pub(crate) fn f_tails(f: f64, d1: f64, d2: f64) -> (f64, f64) {
    if d1.min(d2) > 2.0 * LARGE {
        return f_both_large(f, d1, d2);
    }
    // One is moderate, the other so large that it makes no difference.
    if d2 > 1e40 {
        let x = (d1 / 2.0 * f).min(1e300);
        return (gamma_p(d1 / 2.0, x), gamma_q(d1 / 2.0, x));
    }
    if d1 > 1e40 {
        let x = (d2 / 2.0 / f).min(1e300);
        return (gamma_q(d2 / 2.0, x), gamma_p(d2 / 2.0, x));
    }
    let ratio = d1 / d2 * f;
    let (x, y) = if ratio.is_finite() { (ratio / (1.0 + ratio), 1.0 / (1.0 + ratio)) } else { (1.0, d2 / d1 / f) };
    let (a, b) = (d1 / 2.0, d2 / 2.0);
    if a * y >= b * x {
        let p = beta_front_xy(a, b, x, y).exp() * beta_fraction(a, b, x, y);
        (p, 1.0 - p)
    } else {
        let q = beta_front_xy(b, a, y, x).exp() * beta_fraction(b, a, y, x);
        (1.0 - q, q)
    }
}

/// The continued fraction of the incomplete beta function in the contracted
/// form of DiDonato and Morris (ACM TOMS 18, 1992, eq. 9), below the mean and
/// with y = 1 - x given. Nothing cancels, however close x or y is to 1.
fn beta_fraction(a: f64, b: f64, x: f64, y: f64) -> f64 {
    let lambda = a * y - b * x;
    let beta = |n: f64| n + n * (b - n) * x / (a + 2.0 * n - 1.0) + (a + n) / (a + 2.0 * n + 1.0) * (lambda + 1.0 + n * (1.0 + y));
    // modified Lentz
    let mut f = a / (a + 1.0) * (lambda + 1.0);
    let (mut c, mut d) = (f, 0.0);
    for n in 1..200_000 {
        let n = f64::from(n);
        let w = a + 2.0 * n - 1.0;
        let alpha = (a + n - 1.0) / w * ((a + b + n - 1.0) / w) * n * (b - n) * x * x;
        let bn = beta(n);
        d = 1.0 / (bn + alpha * d);
        c = bn + alpha / c;
        let step = c * d;
        f *= step;
        if (step - 1.0).abs() < 3e-16 {
            return 1.0 / f;
        }
    }
    f64::NAN
}

/// P(T > t) for t >= 1 and more than 1e6 degrees of freedom. With
/// w^2 = df ln(1 + t^2 / df) the density of w is the normal one times
/// sqrt(r / (1 - e^-r)) = 1 + r/4 + r^2/96 - r^3/384 + ..., r = w^2 / df,
/// integrated term by term. (The continued fraction needs 1 - t^2 / df,
/// which keeps few digits: `prob.t_ppf(0.975, 1e15)` was 1.974, true 1.960.)
pub(crate) fn t_tail_large(t: f64, df: f64) -> f64 {
    let w2 = df * (t * t / df).ln_1p();
    let w = w2.sqrt();
    if w > 40.0 {
        return 0.0;
    }
    let (a, b, c) = (0.25 / df, 1.0 / 96.0 / df / df, -1.0 / 384.0 / df / df / df);
    let density = (-0.5 * w2).exp() / (2.0 * PI).sqrt();
    let series = w * (a + b * (w2 + 3.0) + c * (w2 * (w2 + 5.0) + 15.0));
    0.5 * libm::erfc(w * std::f64::consts::FRAC_1_SQRT_2) + density * series / (1.0 + a + 3.0 * b + 15.0 * c)
}
