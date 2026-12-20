//! Theme v2.3: accurate probability mass and density functions
//! (`docs/THEME_STATS.md`).
//!
//! Catherine Loader's saddle-point algorithm ("Fast and accurate computation
//! of binomial probabilities", 2000), as used by R's `dbinom`, `dpois`,
//! `dgamma`, `dhyper` and `dnbinom`: the probability is exp of a small
//! deviance term plus Stirling's error, so nothing overflows and nothing
//! cancels. The frozen versions multiplied a binomial coefficient by powers
//! (binomial_pmf(2000, 1000, 0.5) overflowed to NONFINITE) or divided by a
//! factorial (Poisson limited to k <= 170).

const LN_SQRT_2PI: f64 = 0.918_938_533_204_672_8; // ln sqrt(2 pi)
const LN_2PI: f64 = 1.837_877_066_409_345_5;

/// Stirling's error: ln n! - ((n + 1/2) ln n - n + ln sqrt(2 pi)), for n >= 0
/// (not necessarily an integer).
pub(crate) fn stirlerr(n: f64) -> f64 {
    const S0: f64 = 1.0 / 12.0;
    const S1: f64 = 1.0 / 360.0;
    const S2: f64 = 1.0 / 1260.0;
    const S3: f64 = 1.0 / 1680.0;
    const S4: f64 = 1.0 / 1188.0;
    if n <= 15.0 {
        if n == 0.0 {
            // Unused: every caller handles x = 0 before (R's table holds 0 here too).
            return 0.0;
        }
        return libm::lgamma(n + 1.0) - (n + 0.5) * n.ln() + n - LN_SQRT_2PI;
    }
    let nn = n * n;
    // Seven Stirling terms for every n > 15: R's shorter series are good in
    // absolute terms but only to ~3e-14 / 7e-14 relative at n = 16 / 600.
    const S5: f64 = 691.0 / 360_360.0;
    const S6: f64 = 1.0 / 156.0;
    (S0 - (S1 - (S2 - (S3 - (S4 - (S5 - S6 / nn) / nn) / nn) / nn) / nn) / nn) / n
}

/// The deviance term x ln(x / np) + np - x, without cancellation near x = np.
pub(crate) fn bd0(x: f64, np: f64) -> f64 {
    if (x - np).abs() < 0.1 * (x + np) {
        let mut v = (x - np) / (x + np);
        let mut s = (x - np) * v;
        let mut ej = 2.0 * x * v;
        v *= v;
        for j in 1..1000 {
            ej *= v;
            let s1 = s + ej / (2 * j + 1) as f64;
            if s1 == s {
                return s1;
            }
            s = s1;
        }
        return s;
    }
    x * (x / np).ln() + np - x
}

/// P(X = x) for Binomial(n, p), q = 1 - p given separately; 0 <= x <= n.
pub(crate) fn dbinom_raw(x: f64, n: f64, p: f64, q: f64) -> f64 {
    if p == 0.0 {
        return if x == 0.0 { 1.0 } else { 0.0 };
    }
    if q == 0.0 {
        return if x == n { 1.0 } else { 0.0 };
    }
    if x == 0.0 {
        if n == 0.0 {
            return 1.0;
        }
        let lc = if p < 0.1 { -bd0(n, n * q) - n * p } else { n * q.ln() };
        return lc.exp();
    }
    if x == n {
        let lc = if q < 0.1 { -bd0(n, n * p) - n * q } else { n * p.ln() };
        return lc.exp();
    }
    if x < 0.0 || x > n {
        return 0.0;
    }
    let lc = stirlerr(n) - stirlerr(x) - stirlerr(n - x) - bd0(x, n * p) - bd0(n - x, n * q);
    let lf = LN_2PI + x.ln() + (-x / n).ln_1p();
    (lc - 0.5 * lf).exp()
}

/// P(X = x) for Poisson(lambda); x >= 0 need not be an integer (gamma density).
pub(crate) fn dpois_raw(x: f64, lambda: f64) -> f64 {
    if lambda == 0.0 {
        return if x == 0.0 { 1.0 } else { 0.0 };
    }
    if x == 0.0 {
        return (-lambda).exp();
    }
    if x < 0.0 {
        return 0.0;
    }
    (-stirlerr(x) - bd0(x, lambda)).exp() / (std::f64::consts::TAU * x).sqrt()
}

/// Gamma density with shape k and scale theta at x > 0 (R's dgamma).
pub(crate) fn dgamma(x: f64, k: f64, theta: f64) -> f64 {
    if x < 0.0 {
        return 0.0;
    }
    if x == 0.0 {
        return if k < 1.0 { f64::INFINITY } else if k > 1.0 { 0.0 } else { 1.0 / theta };
    }
    if k < 1.0 {
        dpois_raw(k, x / theta) * k / x
    } else {
        dpois_raw(k - 1.0, x / theta) / theta
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    #[allow(clippy::excessive_precision)] // mpmath's digits, kept as computed
    fn stirling_error_matches_mpmath() {
        // mpmath at 40 digits: lngamma(n + 1) - (n + 1/2) ln n + n - ln sqrt(2 pi)
        for (n, want) in [
            (16.0f64, 0.0052076559196096404407),
            (20.0, 0.0041663196919969224575),
            (50.0, 0.0016666444469833655099),
            (100.0, 0.00083333055563491468338),
            (600.0, 0.00013888887602881679076),
        ] {
            assert!((stirlerr(n) / want - 1.0).abs() < 1e-14, "{n}: {}", stirlerr(n));
        }
    }

    #[test]
    fn pmfs_agree_with_exact_values() {
        // C(10, 3) 0.3^3 0.7^7
        let want = 120.0 * 0.3f64.powi(3) * 0.7f64.powi(7);
        assert!((dbinom_raw(3.0, 10.0, 0.3, 0.7) / want - 1.0).abs() < 1e-14);
        // e^-2 2^3 / 3!
        let want = (-2.0f64).exp() * 8.0 / 6.0;
        assert!((dpois_raw(3.0, 2.0) / want - 1.0).abs() < 1e-14);
        // gamma(2, 1) density at 1: e^-1
        assert!((dgamma(1.0, 2.0, 1.0) / (-1.0f64).exp() - 1.0).abs() < 1e-15);
        // scipy.stats.binom.pmf(1000, 2000, 0.5)
        assert!((dbinom_raw(1000.0, 2000.0, 0.5, 0.5) / 0.01783901114585432 - 1.0).abs() < 1e-13);
    }
}
