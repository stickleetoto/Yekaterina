//! Theme v2.18 Finance 2: dated cash flows, day counts, annuities due and
//! bond yield, duration and convexity (`docs/THEME_FINANCE2.md`).
//!
//! Conventions, stated once:
//! - Rates are percent, in and out. A growth factor 1 + r is formed as
//!   (100 + rate) / 100, which keeps its digits for rates near -100 %.
//! - Dates are `YYYY-MM-DD`, proleptic Gregorian, years 0001-9999; anything
//!   else is `DATE`. Day counts follow the 2006 ISDA definitions, section
//!   4.16, plus the February rule for `30/360 US`.
//! - Dated flows are discounted from the first date of the list by
//!   (1 + r)^(days/365), as spreadsheets do.
//! - Bond arguments are those of `fin.bond_price`: rates per period, coupons
//!   at period end.

use serde_json::{json, Value};

const MAX_FLOWS: usize = 100_000;
const MAX_PERIODS: f64 = 1_000_000.0;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "fin.day_count" => days_and_fraction(args).map(|(days, _)| json!(days)),
        "fin.year_fraction" => days_and_fraction(args).map(|(_, years)| json!(years)),
        "fin.xnpv" => xnpv(args),
        "fin.xirr" => xirr(args),
        "fin.annuity_due_pv" => annuity_due(args, true),
        "fin.annuity_due_fv" => annuity_due(args, false),
        "fin.accrued_interest" => accrued_interest(args),
        "fin.bond_ytm" => bond_ytm(args),
        "fin.bond_duration" => bond_duration(args),
        "fin.bond_convexity" => bond_convexity(args),
        _ => return None,
    };
    Some(result)
}

fn arity(args: &[Value], n: usize) -> Result<(), &'static str> {
    if args.len() == n { Ok(()) } else { Err("ARG") }
}

fn num(v: &Value) -> Result<f64, &'static str> {
    v.as_f64().ok_or("TYPE")
}

fn finite(x: f64) -> Result<Value, &'static str> {
    if x.is_finite() { Ok(json!(x)) } else { Err("NONFINITE") }
}

/// ln(1 + rate/100); the rate must be above -100.
fn log_growth(rate: f64) -> Result<f64, &'static str> {
    if rate <= -100.0 {
        return Err("DOMAIN");
    }
    Ok(if rate < -50.0 { ((100.0 + rate) / 100.0).ln() } else { (rate / 100.0).ln_1p() })
}

/// Sum with Neumaier's correction.
fn sum(terms: impl Iterator<Item = f64>) -> f64 {
    let (mut s, mut c) = (0.0f64, 0.0f64);
    for x in terms {
        let t = s + x;
        c += if s.abs() >= x.abs() { (s - t) + x } else { (x - t) + s };
        s = t;
    }
    if c.is_finite() { s + c } else { s }
}

// ---------------------------------------------------------------------------
// Dates and day counts
// ---------------------------------------------------------------------------

#[derive(Clone, Copy, PartialEq, PartialOrd)]
struct Date {
    y: i64,
    m: i64,
    d: i64,
}

fn leap(y: i64) -> bool {
    y % 4 == 0 && (y % 100 != 0 || y % 400 == 0)
}

fn month_days(y: i64, m: i64) -> i64 {
    match m {
        2 => 28 + i64::from(leap(y)),
        4 | 6 | 9 | 11 => 30,
        _ => 31,
    }
}

impl Date {
    fn parse(v: &Value) -> Result<Date, &'static str> {
        let b = v.as_str().ok_or("TYPE")?.as_bytes();
        if b.len() != 10 || b[4] != b'-' || b[7] != b'-' {
            return Err("DATE");
        }
        let part = |r: std::ops::Range<usize>| {
            b[r].iter().try_fold(0i64, |n, c| c.is_ascii_digit().then(|| n * 10 + i64::from(c - b'0'))).ok_or("DATE")
        };
        let (y, m, d) = (part(0..4)?, part(5..7)?, part(8..10)?);
        if y < 1 || !(1..=12).contains(&m) || d < 1 || d > month_days(y, m) {
            return Err("DATE");
        }
        Ok(Date { y, m, d })
    }

    /// Days since 0000-12-31.
    fn number(self) -> i64 {
        const BEFORE: [i64; 12] = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334];
        let p = self.y - 1;
        365 * p + p / 4 - p / 100 + p / 400 + BEFORE[self.m as usize - 1] + i64::from(self.m > 2 && leap(self.y)) + self.d
    }
}

/// Days and year fraction from `a` to `b` under a named convention.
fn count(a: Date, b: Date, convention: &str) -> Result<(i64, f64), &'static str> {
    let actual = b.number() - a.number();
    let thirty = |d1: i64, d2: i64| {
        let days = 360 * (b.y - a.y) + 30 * (b.m - a.m) + (d2 - d1);
        (days, days as f64 / 360.0)
    };
    let result = match convention {
        "30/360" => {
            let d1 = a.d.min(30);
            thirty(d1, if d1 == 30 { b.d.min(30) } else { b.d })
        }
        "30/360 US" => {
            let end_of_february = |x: Date| x.m == 2 && x.d == month_days(x.y, 2);
            let (mut d1, mut d2) = (a.d, b.d);
            if end_of_february(a) {
                if end_of_february(b) {
                    d2 = 30;
                }
                d1 = 30;
            }
            if d2 == 31 && d1 >= 30 {
                d2 = 30;
            }
            thirty(d1.min(30), d2)
        }
        "30E/360" => thirty(a.d.min(30), b.d.min(30)),
        "ACT/360" => (actual, actual as f64 / 360.0),
        "ACT/365F" => (actual, actual as f64 / 365.0),
        "ACT/ACT" => {
            // Days in leap years / 366 + days in other years / 365, as one
            // quotient of integers.
            let new_year = |y: i64| Date { y, m: 1, d: 1 }.number();
            let in_leap = |d: Date| {
                let y = d.y - 1;
                366 * (y / 4 - y / 100 + y / 400) + if leap(d.y) { d.number() - new_year(d.y) } else { 0 }
            };
            let l = in_leap(b) - in_leap(a);
            (actual, (l * 365 + (actual - l) * 366) as f64 / (365.0 * 366.0))
        }
        _ => return Err("NAME"),
    };
    if actual < 0 { Err("DOMAIN") } else { Ok(result) }
}

fn days_and_fraction(args: &[Value]) -> Result<(i64, f64), &'static str> {
    arity(args, 3)?;
    count(Date::parse(&args[0])?, Date::parse(&args[1])?, args[2].as_str().ok_or("TYPE")?)
}

fn accrued_interest(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 5)?;
    let (face, coupon) = (num(&args[0])?, num(&args[1])?);
    let (_, years) = days_and_fraction(&args[2..])?;
    finite(face * (coupon / 100.0 * years))
}

// ---------------------------------------------------------------------------
// Dated cash flows
// ---------------------------------------------------------------------------

/// (years from the first date, amount) of every flow.
fn dated(flows: &Value, dates: &Value) -> Result<Vec<(f64, f64)>, &'static str> {
    let (flows, dates) = (flows.as_array().ok_or("TYPE")?, dates.as_array().ok_or("TYPE")?);
    if flows.is_empty() {
        return Err("EMPTY");
    }
    if flows.len() != dates.len() {
        return Err("SHAPE");
    }
    if flows.len() > MAX_FLOWS {
        return Err("LIMIT");
    }
    let first = Date::parse(&dates[0])?.number();
    let list: Vec<(f64, f64)> = flows
        .iter()
        .zip(dates)
        .map(|(f, d)| Ok(((Date::parse(d)?.number() - first) as f64 / 365.0, num(f)?)))
        .collect::<Result<_, &'static str>>()?;
    if list.iter().any(|(t, _)| *t < 0.0) { Err("DOMAIN") } else { Ok(list) }
}

fn xnpv(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 3)?;
    let rate = num(&args[0])?;
    let flows = dated(&args[1], &args[2])?;
    let l = log_growth(rate)?;
    // The factor is applied in halves: it may leave the range where the
    // discounted flow does not.
    finite(sum(flows.iter().filter(|(_, c)| *c != 0.0).map(|(t, c)| {
        let half = (-t * l / 2.0).exp();
        c * half * half
    })))
}

fn xirr(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 2)?;
    let mut flows = dated(&args[0], &args[1])?;
    if flows.len() < 2 {
        return Err("DOMAIN");
    }
    flows.retain(|(_, c)| *c != 0.0);
    let largest = flows.iter().fold(0.0f64, |m, (_, c)| m.max(c.abs()));
    if largest == 0.0 {
        return Err("DOMAIN");
    }
    // Flows of one date act as one.
    flows.sort_by(|a, b| a.0.total_cmp(&b.0));
    let mut merged: Vec<(f64, f64)> = Vec::with_capacity(flows.len());
    for group in flows.chunk_by(|a, b| a.0 == b.0) {
        let c = sum(group.iter().map(|(_, c)| c / largest));
        if c != 0.0 {
            merged.push((group[0].0, c));
        }
    }
    let (Some(&(early, _)), Some(&(late, _))) = (merged.first(), merged.last()) else { return Err("NO_CONVERGE") };
    if early == late || !merged.iter().any(|(_, c)| *c > 0.0) || !merged.iter().any(|(_, c)| *c < 0.0) {
        return Err("NO_CONVERGE");
    }
    // Only the sign of the sum matters, so it is taken relative to the flow
    // that weighs most: no term overflows.
    let value = |l: f64| {
        let origin = if l < 0.0 { late } else { early };
        sum(merged.iter().map(|(t, c)| c * (-(t - origin) * l).exp()))
    };
    let mut best: Option<f64> = None;
    let mut offer = |rate: f64| {
        if best.is_none_or(|b| (rate - 10.0).abs() < (b - 10.0).abs()) {
            best = Some(rate);
        }
    };
    let mut previous: Option<(f64, f64)> = None;
    for rate in search_grid() {
        let l = log_growth(rate)?;
        let v = value(l);
        if v == 0.0 {
            offer(rate);
            previous = None;
            continue;
        }
        if let Some((l0, v0)) = previous
            && (v0 < 0.0) != (v < 0.0)
        {
            let (mut lo, mut hi) = (l0, l);
            for _ in 0..120 {
                let mid = lo + (hi - lo) / 2.0;
                if mid <= lo || mid >= hi {
                    break;
                }
                if (value(mid) < 0.0) == (v0 < 0.0) { lo = mid } else { hi = mid }
            }
            offer((lo + (hi - lo) / 2.0).exp_m1() * 100.0);
        }
        previous = Some((l, v));
    }
    best.ok_or("NO_CONVERGE").and_then(finite)
}

/// Rates between which a change of sign is looked for: -99.9 % to 1000 %.
fn search_grid() -> impl Iterator<Item = f64> {
    let steps = |from: i32, to: i32, unit: f64| (from..to).map(move |k| f64::from(k) * unit);
    [-99.9, -99.75].into_iter().chain(steps(-199, -190, 0.5)).chain(steps(-38, -2, 2.5)).chain(steps(-10, 10, 0.5)).chain(steps(2, 80, 2.5)).chain(steps(40, 201, 5.0))
}

// ---------------------------------------------------------------------------
// Annuities due
// ---------------------------------------------------------------------------

fn annuity_due(args: &[Value], present: bool) -> Result<Value, &'static str> {
    arity(args, 3)?;
    let (payment, rate, n) = (num(&args[0])?, num(&args[1])?, num(&args[2])?);
    let l = log_growth(rate)?;
    if n < 0.0 {
        return Err("DOMAIN");
    }
    if rate == 0.0 {
        return finite(payment * n);
    }
    if payment == 0.0 {
        return Ok(json!(0.0));
    }
    let r = rate / 100.0;
    // (1 - (1+r)^-n) (1+r) / r and ((1+r)^n - 1) (1+r) / r
    let factor = if present { -(-n * l).exp_m1() } else { (n * l).exp_m1() } / r * ((100.0 + rate) / 100.0);
    // At a subnormal r both parts of the quotient lose digits; the limit is n.
    finite(payment * if r.abs() < 1e-290 { n } else { factor })
}

// ---------------------------------------------------------------------------
// Bonds
// ---------------------------------------------------------------------------

fn periods(v: &Value) -> Result<f64, &'static str> {
    let n = num(v)?;
    if n < 1.0 || n.fract() != 0.0 {
        return Err("DOMAIN");
    }
    if n > MAX_PERIODS { Err("LIMIT") } else { Ok(n) }
}

/// The yield per period at which the bond is worth `price`.
fn bond_ytm(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 4)?;
    let (price, face, coupon) = (num(&args[0])?, num(&args[1])?, num(&args[2])?);
    let n = periods(&args[3])?;
    if price <= 0.0 || face <= 0.0 || coupon < 0.0 {
        return Err("DOMAIN");
    }
    let c = coupon / 100.0;
    let (p, premium) = (price / face, (price - face) / face);
    if !p.is_finite() || p == 0.0 {
        return Err("NO_CONVERGE");
    }
    // Value less price per unit of face, falling in l = ln(1 + y). Near par
    // it is 1 + (c - y) A - p, which keeps the digits of a small premium.
    let excess = |l: f64| {
        let y = l.exp_m1();
        let annuity = if y == 0.0 { n } else { -(-n * l).exp_m1() / y };
        let coupons = if c == 0.0 { 0.0 } else { c * annuity };
        if p < 0.5 { coupons + (-n * l).exp() - p } else { (c - y) * annuity - premium }
    };
    let (mut lo, mut hi) = (log_growth(-99.9999)?, log_growth(1e6)?);
    if excess(lo) < 0.0 || excess(hi) > 0.0 {
        return Err("NO_CONVERGE");
    }
    for _ in 0..200 {
        let mid = lo + (hi - lo) / 2.0;
        if mid <= lo || mid >= hi {
            break;
        }
        if excess(mid) > 0.0 { lo = mid } else { hi = mid }
    }
    finite((lo + (hi - lo) / 2.0).exp_m1() * 100.0)
}

struct Bond {
    face: f64,
    c: f64,
    l: f64,
    growth: f64,
    n: f64,
}

fn bond(args: &[Value]) -> Result<Bond, &'static str> {
    arity(args, 4)?;
    let (face, coupon, market) = (num(&args[0])?, num(&args[1])?, num(&args[2])?);
    let n = periods(&args[3])?;
    if face <= 0.0 || coupon < 0.0 {
        return Err("DOMAIN");
    }
    Ok(Bond { face, c: coupon / 100.0, l: log_growth(market)?, growth: (100.0 + market) / 100.0, n })
}

impl Bond {
    /// Sum of weight(t) c_t v^(t - origin) per unit of face, where `origin`
    /// is the payment that weighs most, so that nothing overflows.
    fn weighted(&self, origin: f64, weight: impl Fn(f64) -> f64) -> f64 {
        let last = weight(self.n) * (-(self.n - origin) * self.l).exp();
        if self.c == 0.0 {
            return last;
        }
        let coupons = (1..=self.n as u32).map(|t| weight(f64::from(t)) * (-(f64::from(t) - origin) * self.l).exp());
        self.c * sum(coupons) + last
    }

    fn origin(&self) -> f64 {
        if self.l < 0.0 || self.c == 0.0 { self.n } else { 1.0 }
    }
}

fn bond_duration(args: &[Value]) -> Result<Value, &'static str> {
    let b = bond(args)?;
    let o = b.origin();
    let unit = b.weighted(o, |_| 1.0);
    let macaulay = b.weighted(o, |t| t) / unit;
    let half = (-o * b.l / 2.0).exp();
    let price = b.face * half * unit * half;
    let modified = macaulay / b.growth;
    if !(price.is_finite() && modified.is_finite()) {
        return Err("NONFINITE");
    }
    Ok(json!({"macaulay": macaulay, "modified": modified, "price": price}))
}

fn bond_convexity(args: &[Value]) -> Result<Value, &'static str> {
    let b = bond(args)?;
    let o = b.origin();
    finite(b.weighted(o, |t| t * (t + 1.0)) / b.weighted(o, |_| 1.0) / b.growth / b.growth)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).unwrap()
    }
    fn close(op: &str, args: Value, want: f64, rel: f64) {
        let got = run(op, args).unwrap().as_f64().unwrap();
        assert!((got - want).abs() <= rel * want.abs(), "{op}: {got} != {want}");
    }

    #[test]
    fn day_numbers_and_leap_day_counts() {
        assert_eq!(run("fin.day_count", json!(["0001-01-01", "9999-12-31", "ACT/360"])).unwrap(), json!(3_652_058));
        assert_eq!(run("fin.day_count", json!(["2024-02-28", "2024-03-01", "ACT/ACT"])).unwrap(), json!(2));
        assert_eq!(run("fin.day_count", json!(["2100-02-28", "2100-03-01", "ACT/ACT"])).unwrap(), json!(1));
        assert_eq!(run("fin.year_fraction", json!(["2023-07-01", "2025-07-01", "ACT/ACT"])).unwrap(), json!((184.0 + 181.0) / 365.0 + 1.0));
    }

    #[test]
    fn thirty_day_conventions_differ_at_month_ends() {
        let count = |a: &str, b: &str, c: &str| run("fin.day_count", json!([a, b, c])).unwrap().as_i64().unwrap();
        for (a, b, bond, us, euro) in [
            ("2007-01-15", "2007-01-31", 16, 16, 15),
            ("2007-02-28", "2007-03-31", 33, 30, 32),
            ("2007-08-31", "2008-02-29", 179, 179, 179),
            ("2008-02-29", "2009-02-28", 359, 360, 359),
        ] {
            assert_eq!((count(a, b, "30/360"), count(a, b, "30/360 US"), count(a, b, "30E/360")), (bond, us, euro), "{a} {b}");
        }
    }

    #[test]
    fn dates_are_strict() {
        for bad in ["2023-02-29", "2023-2-01", "2023-13-01", "0000-01-01", "2023-00-10", "2023/01/01", "20230101", "2023-01-01 ", "+023-01-01", ""] {
            assert_eq!(run("fin.day_count", json!([bad, "2024-01-01", "ACT/360"])), Err("DATE"), "{bad}");
        }
        assert_eq!(run("fin.day_count", json!(["2024-01-02", "2024-01-01", "ACT/360"])), Err("DOMAIN"));
        assert_eq!(run("fin.day_count", json!(["2024-01-01", "2024-01-02", "act/360"])), Err("NAME"));
    }

    #[test]
    fn dated_flows() {
        close("fin.xnpv", json!([10, [-100, 110], ["2023-01-01", "2024-01-01"]]), 0.0 + 1e-300, 1e300);
        close("fin.xirr", json!([[-100, 110], ["2023-01-01", "2024-01-01"]]), 10.0, 1e-13);
        close("fin.xirr", json!([[-100, 230, -132], ["2021-01-01", "2022-01-01", "2023-01-01"]]), 10.0, 1e-12);
        assert_eq!(run("fin.xirr", json!([[-100, 100], ["2021-01-01", "2021-01-01"]])), Err("NO_CONVERGE"));
        assert_eq!(run("fin.xirr", json!([[100, 100], ["2021-01-01", "2022-01-01"]])), Err("NO_CONVERGE"));
    }

    #[test]
    fn search_grid_is_increasing_and_covers_the_range() {
        let grid: Vec<f64> = search_grid().collect();
        assert!(grid.windows(2).all(|w| w[0] < w[1] && w[1] - w[0] <= 5.0), "{grid:?}");
        assert_eq!((grid[0], grid[grid.len() - 1]), (-99.9, 1000.0));
    }

    #[test]
    fn bonds() {
        close("fin.bond_ytm", json!([1000, 1000, 5, 10]), 5.0, 1e-14);
        close("fin.bond_ytm", json!([25, 100, 0, 2]), 100.0, 1e-14);
        close("fin.bond_convexity", json!([100, 0, 0, 10]), 110.0, 1e-15);
        let d = run("fin.bond_duration", json!([100, 0, 25, 4])).unwrap();
        assert_eq!(d["macaulay"], json!(4.0));
        assert!((d["price"].as_f64().unwrap() - 100.0 / 1.25f64.powi(4)).abs() < 1e-12);
    }
}
