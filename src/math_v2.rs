//! Theme v2.1 Math: operations a common math request needs and the registry
//! lacked (`docs/THEME_MATH.md`).
//!
//! - Inverse hyperbolic functions and the small-argument pair `log1p`/`expm1`.
//! - Real n-th roots, negative radicands allowed for odd n.
//! - Prime lists and the n-th prime by a sieve, with explicit limits.
//! - Exact rational numbers (`frac.*`): arbitrary-precision numerator and
//!   denominator, written "p/q" (or "p" when q = 1), always reduced, the sign on
//!   the numerator. Inputs may be "p/q", an integer, or a decimal string such as
//!   "0.75"; a JSON number is read by its decimal text (0.1 is 1/10).
//!
//! Errors: `ARG` arity, `TYPE` wrong kind, `NONFINITE`, `DOMAIN` outside the
//! domain, `DIV0` division by zero, `LIMIT` above the stated size limits.

use num_bigint::{BigInt, Sign};
use num_integer::Integer;
use num_traits::{One, Signed, ToPrimitive, Zero};
use serde_json::{json, Value};

/// Largest `n` for `alg.primes_up_to`.
pub const MAX_SIEVE: u64 = 2_000_000;
/// Largest `n` for `alg.nth_prime` (the 200,000th prime is 2,750,159).
pub const MAX_NTH_PRIME: u64 = 200_000;
/// Largest number of decimal digits in a fraction's numerator or denominator.
pub const MAX_DIGITS: usize = 4_096;
/// Largest number of digits after the point for `frac.to_decimal`.
pub const MAX_DECIMALS: u64 = 1_000;
/// Largest number of continued-fraction terms.
pub const MAX_TERMS: usize = 10_000;
/// Largest |exponent| for `frac.pow`.
pub const MAX_POW: i64 = 100_000;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "math.asinh" => unary(args, |x| Ok(x.asinh())),
        "math.acosh" => unary(args, |x| if x >= 1.0 { Ok(x.acosh()) } else { Err("DOMAIN") }),
        "math.atanh" => unary(args, atanh),
        "math.log1p" => unary(args, |x| if x > -1.0 { Ok(x.ln_1p()) } else { Err("DOMAIN") }),
        "math.expm1" => unary(args, |x| Ok(x.exp_m1())),
        "math.nth_root" => nth_root(args),
        "alg.primes_up_to" => primes_up_to(args),
        "alg.nth_prime" => nth_prime(args),
        "frac.simplify" => frac_unary(args, Ok),
        "frac.add" => frac_binary(args, |a, b| a.add(&b)),
        "frac.sub" => frac_binary(args, |a, b| a.add(&b.neg())),
        "frac.mul" => frac_binary(args, |a, b| a.mul(&b)),
        "frac.div" => frac_binary(args, |a, b| a.div(&b)),
        "frac.to_decimal" => frac_to_decimal(args),
        "frac.from_float" => frac_from_float(args),
        "frac.continued_fraction" => continued_fraction(args),
        "frac.from_continued_fraction" => from_continued_fraction(args),
        "frac.pow" => frac_pow(args),
        "frac.cmp" => frac_cmp(args),
        "base.convert_fraction" => convert_fraction(args),
        _ => return None,
    };
    Some(result)
}

// ---------------------------------------------------------------- helpers

fn need(args: &[Value], n: usize) -> Result<(), &'static str> {
    if args.len() == n { Ok(()) } else { Err("ARG") }
}

fn number(v: &Value) -> Result<f64, &'static str> {
    let x = v.as_f64().ok_or("TYPE")?;
    if x.is_finite() { Ok(x) } else { Err("NONFINITE") }
}

fn finite(x: f64) -> Result<Value, &'static str> {
    if x.is_finite() { Ok(json!(x)) } else { Err("NONFINITE") }
}

fn unary(args: &[Value], f: impl Fn(f64) -> Result<f64, &'static str>) -> Result<Value, &'static str> {
    need(args, 1)?;
    finite(f(number(&args[0])?)?)
}

/// A non-negative whole number given as a JSON integer (or a float with no
/// fractional part).
fn count(v: &Value) -> Result<u64, &'static str> {
    if let Some(n) = v.as_u64() {
        return Ok(n);
    }
    let x = v.as_f64().ok_or("TYPE")?;
    if !x.is_finite() {
        return Err("NONFINITE");
    }
    if x < 0.0 {
        return Err("DOMAIN");
    }
    if x.fract() != 0.0 || x > u64::MAX as f64 {
        return Err("TYPE");
    }
    Ok(x as u64)
}

/// atanh(x) = (ln(1 + x) - ln(1 - x)) / 2. For 0.5 <= |x| < 1 both 1 + x and
/// 1 - x are exact (Sterbenz), so this keeps full precision where the usual
/// 0.5 log1p(2x / (1 - x)) loses about ten digits near +/-1
/// (atanh(-0.999999): -7.254328619281081 against -7.254328619247669).
fn atanh(x: f64) -> Result<f64, &'static str> {
    if x.abs() >= 1.0 {
        return Err("DOMAIN");
    }
    if x.abs() >= 0.5 {
        Ok(0.5 * ((1.0 + x).ln() - (1.0 - x).ln()))
    } else {
        Ok(x.atanh())
    }
}

// ---------------------------------------------------------------- roots

/// Real n-th root: `n` a positive integer; a negative radicand needs odd `n`.
/// The `powf` estimate is refined by Newton steps so exact roots come out
/// exact (32^(1/5) = 2).
fn nth_root(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let x = number(&args[0])?;
    let n = count(&args[1])?;
    if n == 0 || n > i32::MAX as u64 {
        return Err("DOMAIN");
    }
    if x < 0.0 && n % 2 == 0 {
        return Err("DOMAIN");
    }
    if x == 0.0 || n == 1 {
        return finite(x);
    }
    let a = x.abs();
    let k = n as i32;
    let mut r = a.powf(1.0 / n as f64);
    for _ in 0..3 {
        let rk1 = r.powi(k - 1);
        let next = r - (r * rk1 - a) / (n as f64 * rk1);
        if !next.is_finite() || next == r {
            break;
        }
        r = next;
    }
    finite(if x < 0.0 { -r } else { r })
}

// ---------------------------------------------------------------- primes

fn sieve(limit: usize) -> Vec<bool> {
    let mut is = vec![true; limit + 1];
    is[0] = false;
    if limit >= 1 {
        is[1] = false;
    }
    let mut i = 2;
    while i * i <= limit {
        if is[i] {
            let mut j = i * i;
            while j <= limit {
                is[j] = false;
                j += i;
            }
        }
        i += 1;
    }
    is
}

fn primes_up_to(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 1)?;
    let n = count(&args[0])?;
    if n > MAX_SIEVE {
        return Err("LIMIT");
    }
    let is = sieve(n as usize);
    let primes: Vec<u64> = (0..=n as usize).filter(|&i| is[i]).map(|i| i as u64).collect();
    Ok(json!(primes))
}

fn nth_prime(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 1)?;
    let n = count(&args[0])?;
    if n == 0 {
        return Err("DOMAIN");
    }
    if n > MAX_NTH_PRIME {
        return Err("LIMIT");
    }
    // Rosser's bound: p_n < n (ln n + ln ln n) for n >= 6.
    let bound = if n < 6 { 15 } else {
        let f = n as f64;
        (f * (f.ln() + f.ln().ln())).ceil() as usize + 1
    };
    let is = sieve(bound);
    let mut seen = 0u64;
    for (i, &p) in is.iter().enumerate() {
        if p {
            seen += 1;
            if seen == n {
                return Ok(json!(i as u64));
            }
        }
    }
    Err("LIMIT")
}

// ---------------------------------------------------------------- fractions

/// A reduced rational p/q with q > 0.
#[derive(Clone, Debug, PartialEq)]
struct Frac {
    p: BigInt,
    q: BigInt,
}

impl Frac {
    fn new(p: BigInt, q: BigInt) -> Result<Frac, &'static str> {
        if q.is_zero() {
            return Err("DIV0");
        }
        let g = p.gcd(&q);
        let (mut p, mut q) = if g.is_zero() { (p, q) } else { (p / &g, q / &g) };
        if q.is_negative() {
            p = -p;
            q = -q;
        }
        let f = Frac { p, q };
        if f.p.to_string().trim_start_matches('-').len() > MAX_DIGITS || f.q.to_string().len() > MAX_DIGITS {
            return Err("LIMIT");
        }
        Ok(f)
    }

    fn add(&self, o: &Frac) -> Result<Frac, &'static str> {
        Frac::new(&self.p * &o.q + &o.p * &self.q, &self.q * &o.q)
    }

    fn neg(&self) -> Frac {
        Frac { p: -self.p.clone(), q: self.q.clone() }
    }

    fn mul(&self, o: &Frac) -> Result<Frac, &'static str> {
        Frac::new(&self.p * &o.p, &self.q * &o.q)
    }

    fn div(&self, o: &Frac) -> Result<Frac, &'static str> {
        if o.p.is_zero() {
            return Err("DIV0");
        }
        Frac::new(&self.p * &o.q, &self.q * &o.p)
    }

    fn text(&self) -> String {
        if self.q.is_one() { self.p.to_string() } else { format!("{}/{}", self.p, self.q) }
    }
}

fn parse_int(s: &str) -> Result<BigInt, &'static str> {
    let t = s.trim();
    let digits = t.strip_prefix(['-', '+']).unwrap_or(t);
    if digits.is_empty() || !digits.bytes().all(|b| b.is_ascii_digit()) {
        return Err("TYPE");
    }
    if digits.len() > MAX_DIGITS {
        return Err("LIMIT");
    }
    t.parse::<BigInt>().map_err(|_| "TYPE")
}

/// "p/q", "p", or a decimal "12.5" / "-0.75" read exactly.
fn parse_frac_text(s: &str) -> Result<Frac, &'static str> {
    let t = s.trim();
    if let Some((a, b)) = t.split_once('/') {
        return Frac::new(parse_int(a)?, parse_int(b)?);
    }
    if let Some((whole, part)) = t.split_once('.') {
        let negative = whole.trim_start().starts_with('-');
        let whole_digits = whole.trim().trim_start_matches(['-', '+']);
        if part.is_empty() || !part.bytes().all(|b| b.is_ascii_digit()) {
            return Err("TYPE");
        }
        if part.len() > MAX_DIGITS {
            return Err("LIMIT");
        }
        let int_part = if whole_digits.is_empty() { BigInt::zero() } else { parse_int(whole_digits)? };
        let scale = BigInt::from(10u8).pow(part.len() as u32);
        let mut p = int_part * &scale + parse_int(part)?;
        if negative {
            p = -p;
        }
        return Frac::new(p, scale);
    }
    Frac::new(parse_int(t)?, BigInt::one())
}

fn frac_arg(v: &Value) -> Result<Frac, &'static str> {
    match v {
        Value::String(s) => parse_frac_text(s),
        Value::Number(n) => {
            if n.as_f64().is_some_and(|f| !f.is_finite()) {
                return Err("NONFINITE");
            }
            parse_frac_text(&n.to_string())
        }
        _ => Err("TYPE"),
    }
}

fn frac_unary(args: &[Value], f: impl Fn(Frac) -> Result<Frac, &'static str>) -> Result<Value, &'static str> {
    need(args, 1)?;
    Ok(json!(f(frac_arg(&args[0])?)?.text()))
}

fn frac_binary(args: &[Value], f: impl Fn(Frac, Frac) -> Result<Frac, &'static str>) -> Result<Value, &'static str> {
    need(args, 2)?;
    Ok(json!(f(frac_arg(&args[0])?, frac_arg(&args[1])?)?.text()))
}

/// Decimal text with exactly `digits` places, rounded half to even.
fn frac_to_decimal(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let f = frac_arg(&args[0])?;
    let digits = count(&args[1])?;
    if digits > MAX_DECIMALS {
        return Err("LIMIT");
    }
    let scale = BigInt::from(10u8).pow(digits as u32);
    let negative = f.p.is_negative();
    let num = f.p.abs() * &scale;
    let (mut q, r) = num.div_rem(&f.q);
    let twice = &r * 2u8;
    if twice > f.q || (twice == f.q && q.is_odd()) {
        q += 1u8;
    }
    let mut s = q.to_string();
    if digits > 0 {
        let d = digits as usize;
        if s.len() <= d {
            s = format!("{}{}", "0".repeat(d + 1 - s.len()), s);
        }
        s.insert(s.len() - d, '.');
    }
    if negative && q.sign() != Sign::NoSign {
        s.insert(0, '-');
    }
    Ok(json!(s))
}

/// The exact value of a finite f64 as a fraction.
fn exact_float(x: f64) -> Result<Frac, &'static str> {
    if x == 0.0 {
        return Frac::new(BigInt::zero(), BigInt::one());
    }
    let bits = x.to_bits();
    let negative = bits >> 63 == 1;
    let exponent = ((bits >> 52) & 0x7ff) as i64;
    let fraction = bits & 0x000f_ffff_ffff_ffff;
    let (mantissa, exp) = if exponent == 0 {
        (fraction, -1074)
    } else {
        (fraction | (1u64 << 52), exponent - 1075)
    };
    let mut p = BigInt::from(mantissa);
    let mut q = BigInt::one();
    if exp >= 0 {
        p <<= exp as usize;
    } else {
        q <<= (-exp) as usize;
    }
    if negative {
        p = -p;
    }
    Frac::new(p, q)
}

/// Closest fraction with denominator at most `max_denominator` to the exact
/// binary value of `x` (the algorithm of Python's `Fraction.limit_denominator`).
fn frac_from_float(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let x = number(&args[0])?;
    let max_den = count(&args[1])?;
    if max_den == 0 {
        return Err("DOMAIN");
    }
    let exact = exact_float(x)?;
    let max_den = BigInt::from(max_den);
    if exact.q <= max_den {
        return Ok(json!(exact.text()));
    }
    let (mut p0, mut q0, mut p1, mut q1) = (BigInt::zero(), BigInt::one(), BigInt::one(), BigInt::zero());
    let (mut n, mut d) = (exact.p.clone(), exact.q.clone());
    loop {
        let a = n.div_floor(&d);
        let q2 = &q0 + &a * &q1;
        if q2 > max_den {
            break;
        }
        let p2 = &p0 + &a * &p1;
        p0 = p1;
        q0 = q1;
        p1 = p2;
        q1 = q2;
        let next_d = &n - &a * &d;
        n = d;
        d = next_d;
    }
    let k = (&max_den - &q0).div_floor(&q1);
    let r = if BigInt::from(2u8) * &d * (&q0 + &k * &q1) <= exact.q {
        Frac::new(p1, q1)?
    } else {
        Frac::new(&p0 + &k * &p1, &q0 + &k * &q1)?
    };
    Ok(json!(r.text()))
}

/// Simple continued fraction [a0; a1, a2, ...] of an exact rational, with
/// a0 = floor(p/q) and every later term positive.
fn continued_fraction(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 1)?;
    let f = frac_arg(&args[0])?;
    let (mut n, mut d) = (f.p, f.q);
    let mut terms: Vec<i64> = Vec::new();
    while !d.is_zero() {
        if terms.len() >= MAX_TERMS {
            return Err("LIMIT");
        }
        let a = n.div_floor(&d);
        terms.push(a.to_i64().ok_or("LIMIT")?);
        let r = &n - &a * &d;
        n = d;
        d = r;
    }
    Ok(json!(terms))
}

/// The rational [a0; a1, ..., an]: a0 any integer, later terms positive.
fn from_continued_fraction(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 1)?;
    let terms = args[0].as_array().ok_or("TYPE")?;
    if terms.is_empty() {
        return Err("ARG");
    }
    if terms.len() > MAX_TERMS {
        return Err("LIMIT");
    }
    let mut a: Vec<BigInt> = Vec::with_capacity(terms.len());
    for (i, t) in terms.iter().enumerate() {
        let v = BigInt::from(t.as_i64().ok_or("TYPE")?);
        if i > 0 && !v.is_positive() {
            return Err("DOMAIN");
        }
        a.push(v);
    }
    // Convergent recurrence h_n = a_n h_{n-1} + h_{n-2}, k_n likewise.
    let (mut h0, mut h1) = (BigInt::zero(), BigInt::one());
    let (mut k0, mut k1) = (BigInt::one(), BigInt::zero());
    for v in &a {
        let h2 = v * &h1 + &h0;
        let k2 = v * &k1 + &k0;
        (h0, h1, k0, k1) = (h1, h2, k1, k2);
        if h1.to_string().len() > MAX_DIGITS + 1 || k1.to_string().len() > MAX_DIGITS + 1 {
            return Err("LIMIT");
        }
    }
    Ok(json!(Frac::new(h1, k1)?.text()))
}

/// f^n for an integer n (negative n inverts; 0^0 = 1).
fn frac_pow(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let f = frac_arg(&args[0])?;
    let n = args[1].as_i64().ok_or("TYPE")?;
    if n.unsigned_abs() > MAX_POW as u64 {
        return Err("LIMIT");
    }
    if n < 0 && f.p.is_zero() {
        return Err("DIV0");
    }
    let e = n.unsigned_abs() as usize;
    let digits = f.p.abs().to_string().len().max(f.q.to_string().len());
    if !(f.p.abs().is_one() && f.q.is_one()) && (digits.saturating_sub(1)) * e > MAX_DIGITS {
        return Err("LIMIT");
    }
    let (p, q) = (num_traits::pow(f.p.clone(), e), num_traits::pow(f.q.clone(), e));
    let r = if n < 0 { Frac::new(q, p)? } else { Frac::new(p, q)? };
    Ok(json!(r.text()))
}

/// -1, 0 or 1 as a < b, a = b, a > b, compared exactly.
fn frac_cmp(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let (a, b) = (frac_arg(&args[0])?, frac_arg(&args[1])?);
    Ok(json!(match (&a.p * &b.q).cmp(&(&b.p * &a.q)) {
        std::cmp::Ordering::Less => -1,
        std::cmp::Ordering::Equal => 0,
        std::cmp::Ordering::Greater => 1,
    }))
}

fn radix(v: &Value) -> Result<u32, &'static str> {
    let r = v.as_u64().ok_or("TYPE")?;
    if (2..=36).contains(&r) { Ok(r as u32) } else { Err("DOMAIN") }
}

/// A number with a fractional part, "[-]digits[.digits]", converted between
/// radixes 2..36. The result has at most `digits` places after the point,
/// rounded half to even, trailing zeros removed; it is exact whenever the
/// expansion in the target radix terminates within `digits` places.
fn convert_fraction(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 4 {
        return Err("ARG");
    }
    let text = args[0].as_str().ok_or("TYPE")?.trim();
    let (from, to) = (radix(&args[1])?, radix(&args[2])?);
    let places = count(&args[3])?;
    if places > MAX_DECIMALS {
        return Err("LIMIT");
    }
    if text.len() > MAX_DIGITS {
        return Err("LIMIT");
    }
    let (negative, body) = match text.strip_prefix('-') {
        Some(rest) => (true, rest),
        None => (false, text.strip_prefix('+').unwrap_or(text)),
    };
    let (whole, part) = body.split_once('.').unwrap_or((body, ""));
    let digit = |c: char| c.to_digit(from).ok_or("TYPE");
    if whole.is_empty() && part.is_empty() {
        return Err("TYPE");
    }
    if body.contains('.') && part.is_empty() {
        return Err("TYPE");
    }
    let base_from = BigInt::from(from);
    let mut num = BigInt::zero();
    for c in whole.chars().chain(part.chars()) {
        num = num * &base_from + digit(c)?;
    }
    let den = num_traits::pow(base_from, part.len());
    // Round num/den * to^places to an integer, half to even.
    let base_to = BigInt::from(to);
    let scale = num_traits::pow(base_to.clone(), places as usize);
    let (mut q, r) = (num * &scale).div_rem(&den);
    let twice = &r * 2u8;
    if twice > den || (twice == den && q.is_odd()) {
        q += 1u8;
    }
    let (int_part, frac_part) = q.div_rem(&scale);
    let mut out = int_part.to_str_radix(to);
    if places > 0 && !frac_part.is_zero() {
        let mut f = frac_part.to_str_radix(to);
        f = format!("{}{}", "0".repeat(places as usize - f.len()), f);
        out.push('.');
        out.push_str(f.trim_end_matches('0'));
    }
    if negative && !q.is_zero() {
        out.insert(0, '-');
    }
    Ok(json!(out))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("dispatched")
    }

    #[test]
    fn roots_and_hyperbolics() {
        assert_eq!(run("math.nth_root", json!([32, 5])).unwrap(), json!(2.0));
        assert_eq!(run("math.nth_root", json!([-27, 3])).unwrap(), json!(-3.0));
        assert_eq!(run("math.nth_root", json!([-16, 4])), Err("DOMAIN"));
        assert_eq!(run("math.nth_root", json!([2, 0])), Err("DOMAIN"));
        assert_eq!(run("math.acosh", json!([0.5])), Err("DOMAIN"));
        assert_eq!(run("math.atanh", json!([1])), Err("DOMAIN"));
        // Correct to the last digit near -1 (exact value -7.2543286192476693...).
        assert_eq!(run("math.atanh", json!([-0.999999])).unwrap(), json!(-7.254328619247669));
        assert_eq!(run("math.log1p", json!([-1])), Err("DOMAIN"));
        assert_eq!(run("math.log1p", json!([1e-20])).unwrap(), json!(1e-20));
        assert_eq!(run("math.expm1", json!([1e-20])).unwrap(), json!(1e-20));
    }

    #[test]
    fn primes() {
        assert_eq!(run("alg.primes_up_to", json!([20])).unwrap(), json!([2, 3, 5, 7, 11, 13, 17, 19]));
        assert_eq!(run("alg.primes_up_to", json!([1])).unwrap(), json!([]));
        assert_eq!(run("alg.nth_prime", json!([1])).unwrap(), json!(2));
        assert_eq!(run("alg.nth_prime", json!([1000])).unwrap(), json!(7919));
        assert_eq!(run("alg.nth_prime", json!([200000])).unwrap(), json!(2750159));
        assert_eq!(run("alg.nth_prime", json!([0])), Err("DOMAIN"));
        assert_eq!(run("alg.primes_up_to", json!([2000001])), Err("LIMIT"));
    }

    #[test]
    fn fraction_extras() {
        assert_eq!(run("frac.from_continued_fraction", json!([[4, 2, 6, 7]])).unwrap(), json!("415/93"));
        assert_eq!(run("frac.from_continued_fraction", json!([[-3, 1, 2]])).unwrap(), json!("-7/3"));
        assert_eq!(run("frac.from_continued_fraction", json!([[1, 0]])), Err("DOMAIN"));
        assert_eq!(run("frac.pow", json!(["-2/3", 3])).unwrap(), json!("-8/27"));
        assert_eq!(run("frac.pow", json!(["2/3", -2])).unwrap(), json!("9/4"));
        assert_eq!(run("frac.pow", json!(["0", 0])).unwrap(), json!("1"));
        assert_eq!(run("frac.pow", json!(["0", -1])), Err("DIV0"));
        assert_eq!(run("frac.pow", json!(["1", 100000])).unwrap(), json!("1"));
        assert_eq!(run("frac.pow", json!(["10", 5000])), Err("LIMIT"));
        assert_eq!(run("frac.cmp", json!(["1/3", "0.333"])).unwrap(), json!(1));
        assert_eq!(run("frac.cmp", json!(["2/4", 0.5])).unwrap(), json!(0));
        assert_eq!(run("base.convert_fraction", json!(["101.101", 2, 10, 10])).unwrap(), json!("5.625"));
        assert_eq!(run("base.convert_fraction", json!(["0.1", 10, 2, 8])).unwrap(), json!("0.00011010"
            .trim_end_matches('0')));
        assert_eq!(run("base.convert_fraction", json!(["-ff.8", 16, 10, 3])).unwrap(), json!("-255.5"));
        assert_eq!(run("base.convert_fraction", json!(["0.5", 10, 3, 4])).unwrap(), json!("0.1111"));
        assert_eq!(run("base.convert_fraction", json!(["12", 10, 2, 0])).unwrap(), json!("1100"));
        assert_eq!(run("base.convert_fraction", json!(["1.2", 2, 10, 3])), Err("TYPE"));
        assert_eq!(run("base.convert_fraction", json!(["1.", 10, 2, 3])), Err("TYPE"));
        assert_eq!(run("base.convert_fraction", json!(["1_0", 10, 2, 3])), Err("TYPE"));
    }

    #[test]
    fn fractions() {
        assert_eq!(run("frac.simplify", json!(["42/56"])).unwrap(), json!("3/4"));
        assert_eq!(run("frac.simplify", json!(["-6/-4"])).unwrap(), json!("3/2"));
        assert_eq!(run("frac.simplify", json!(["0.75"])).unwrap(), json!("3/4"));
        assert_eq!(run("frac.simplify", json!([0.1])).unwrap(), json!("1/10"));
        assert_eq!(run("frac.add", json!(["1/3", "1/6"])).unwrap(), json!("1/2"));
        assert_eq!(run("frac.sub", json!(["1/3", "1/3"])).unwrap(), json!("0"));
        assert_eq!(run("frac.mul", json!(["2/3", "-9/4"])).unwrap(), json!("-3/2"));
        assert_eq!(run("frac.div", json!(["1/2", "0"])), Err("DIV0"));
        assert_eq!(run("frac.simplify", json!(["1/0"])), Err("DIV0"));
        assert_eq!(run("frac.to_decimal", json!(["1/3", 5])).unwrap(), json!("0.33333"));
        assert_eq!(run("frac.to_decimal", json!(["5/2", 0])).unwrap(), json!("2"), "half to even");
        assert_eq!(run("frac.to_decimal", json!(["-1/8", 2])).unwrap(), json!("-0.12"));
        assert_eq!(run("frac.from_float", json!([std::f64::consts::PI, 1000])).unwrap(), json!("355/113"));
        assert_eq!(run("frac.from_float", json!([0.5, 10])).unwrap(), json!("1/2"));
        assert_eq!(run("frac.continued_fraction", json!(["415/93"])).unwrap(), json!([4, 2, 6, 7]));
        assert_eq!(run("frac.continued_fraction", json!(["-7/3"])).unwrap(), json!([-3, 1, 2]));
        let big = format!("1/{}", "9".repeat(4000));
        assert_eq!(run("frac.mul", json!([big, big])), Err("LIMIT"), "size limit is an error, not a wrong value");
    }
}

