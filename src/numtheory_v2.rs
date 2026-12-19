//! Theme v2.1.1 Math, number theory (`docs/THEME_MATH.md`).
//!
//! - Fast u64 primality and factoring: deterministic Miller-Rabin (bases the
//!   first twelve primes, exact for every u64) and Pollard-Brent rho. The
//!   frozen `alg.*` prime operations used trial division and took 3-5 s for a
//!   prime near 2^64; they are routed here with identical results.
//! - Modular arithmetic on big integers: `int.mod_add`, `int.mod_sub`,
//!   `int.mod_mul`, `int.mod_sqrt` (Tonelli-Shanks), `int.crt` (general
//!   Chinese remainder theorem, moduli need not be coprime).
//! - `alg.carmichael`: the Carmichael function lambda(n).
//!
//! Errors: `ARG` arity, `TYPE` wrong kind, `DOMAIN` outside the domain,
//! `LIMIT` above the stated size limits.

use num_bigint::BigInt;
use num_integer::Integer;
use num_traits::{One, Signed, Zero};
use serde_json::{json, Value};

/// Largest number of decimal digits of a big-integer argument.
pub const MAX_DIGITS: usize = 4_096;
/// `int.mod_sqrt` proves primality of p deterministically below this bound
/// (Miller-Rabin with the primes up to 41 is exact below 3.317e24).
pub const MAX_SQRT_PRIME: &str = "3317044064679887385961981";
/// Largest number of congruences for `int.crt`.
pub const MAX_CRT: usize = 1_000;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "alg.is_prime" => u64_op(args, |n| Ok(json!(is_prime(n)))),
        "alg.next_prime" => u64_op(args, next_prime),
        "alg.prev_prime" => u64_op(args, prev_prime),
        "alg.prime_factors" => u64_op(args, |n| {
            nonzero(n)?;
            Ok(json!(factor(n).into_iter().map(|(p, e)| json!([p, e])).collect::<Vec<_>>()))
        }),
        "alg.divisor_count" => u64_op(args, |n| {
            nonzero(n)?;
            Ok(json!(factor(n).into_iter().fold(1u64, |a, (_, e)| a * (e as u64 + 1))))
        }),
        "alg.divisor_sum" => u64_op(args, divisor_sum),
        "alg.totient" => u64_op(args, |n| {
            nonzero(n)?;
            Ok(json!(factor(n).into_iter().fold(n, |r, (p, _)| r / p * (p - 1))))
        }),
        "alg.mobius" => u64_op(args, |n| {
            nonzero(n)?;
            let fs = factor(n);
            Ok(json!(if fs.iter().any(|&(_, e)| e > 1) { 0 } else if fs.len().is_multiple_of(2) { 1 } else { -1 }))
        }),
        "alg.carmichael" => u64_op(args, carmichael),
        "int.mod_add" => modular(args, |a, b, m| (a + b).mod_floor(m)),
        "int.mod_sub" => modular(args, |a, b, m| (a - b).mod_floor(m)),
        "int.mod_mul" => modular(args, |a, b, m| (a * b).mod_floor(m)),
        "int.mod_sqrt" => mod_sqrt(args),
        "int.crt" => crt(args),
        _ => return None,
    };
    Some(result)
}

// ---------------------------------------------------------------- u64 primes

fn u64_op(args: &[Value], f: impl Fn(u64) -> Result<Value, &'static str>) -> Result<Value, &'static str> {
    if args.len() != 1 {
        return Err("ARG");
    }
    f(args[0].as_u64().ok_or("TYPE")?)
}

fn nonzero(n: u64) -> Result<(), &'static str> {
    if n == 0 { Err("DOMAIN") } else { Ok(()) }
}

fn mul_mod(a: u64, b: u64, m: u64) -> u64 {
    ((a as u128 * b as u128) % m as u128) as u64
}

fn pow_mod(mut b: u64, mut e: u64, m: u64) -> u64 {
    let mut r = 1 % m;
    b %= m;
    while e > 0 {
        if e & 1 == 1 {
            r = mul_mod(r, b, m);
        }
        b = mul_mod(b, b, m);
        e >>= 1;
    }
    r
}

const SMALL_PRIMES: [u64; 12] = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37];

/// Deterministic for every u64: the first twelve primes are witnesses for
/// all n < 3.317e24.
pub fn is_prime(n: u64) -> bool {
    if n < 2 {
        return false;
    }
    for p in SMALL_PRIMES {
        if n.is_multiple_of(p) {
            return n == p;
        }
    }
    let s = (n - 1).trailing_zeros();
    let d = (n - 1) >> s;
    'witness: for a in SMALL_PRIMES {
        let mut x = pow_mod(a, d, n);
        if x == 1 || x == n - 1 {
            continue;
        }
        for _ in 1..s {
            x = mul_mod(x, x, n);
            if x == n - 1 {
                continue 'witness;
            }
        }
        return false;
    }
    true
}

/// A nontrivial factor of an odd composite n (Pollard rho, Brent's cycle
/// search with batched gcds).
fn rho(n: u64) -> u64 {
    let mut c = 1u64;
    loop {
        let f = |x: u64| ((x as u128 * x as u128 + c as u128) % n as u128) as u64;
        let (mut x, mut y, mut ys) = (0u64, 2u64, 2u64);
        let (mut g, mut r, mut q) = (1u64, 1u64, 1u64);
        const M: u64 = 128;
        while g == 1 {
            x = y;
            for _ in 0..r {
                y = f(y);
            }
            let mut k = 0;
            while k < r && g == 1 {
                ys = y;
                for _ in 0..M.min(r - k) {
                    y = f(y);
                    q = mul_mod(q, x.abs_diff(y), n);
                }
                g = q.gcd(&n);
                k += M;
            }
            r *= 2;
        }
        if g == n {
            loop {
                ys = f(ys);
                g = x.abs_diff(ys).gcd(&n);
                if g > 1 {
                    break;
                }
            }
        }
        if g != n {
            return g;
        }
        c += 1;
    }
}

/// Prime factorization, primes ascending with exponents.
pub fn factor(mut n: u64) -> Vec<(u64, u32)> {
    let mut primes: Vec<u64> = Vec::new();
    for p in [2u64, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47] {
        while n.is_multiple_of(p) {
            primes.push(p);
            n /= p;
        }
    }
    let mut stack = if n > 1 { vec![n] } else { Vec::new() };
    while let Some(m) = stack.pop() {
        if is_prime(m) {
            primes.push(m);
        } else {
            let d = rho(m);
            stack.push(d);
            stack.push(m / d);
        }
    }
    primes.sort_unstable();
    let mut out: Vec<(u64, u32)> = Vec::new();
    for p in primes {
        match out.last_mut() {
            Some((q, e)) if *q == p => *e += 1,
            _ => out.push((p, 1)),
        }
    }
    out
}

fn next_prime(n: u64) -> Result<Value, &'static str> {
    let mut m = n.saturating_add(1).max(2);
    while !is_prime(m) {
        m = m.checked_add(1).ok_or("LIMIT")?;
    }
    Ok(json!(m))
}

fn prev_prime(n: u64) -> Result<Value, &'static str> {
    if n <= 2 {
        return Err("DOMAIN");
    }
    let mut m = n - 1;
    while !is_prime(m) {
        m -= 1;
    }
    Ok(json!(m))
}

fn divisor_sum(n: u64) -> Result<Value, &'static str> {
    nonzero(n)?;
    let mut total = BigInt::one();
    for (p, e) in factor(n) {
        let (mut s, mut pe) = (BigInt::one(), BigInt::one());
        for _ in 0..e {
            pe *= p;
            s += &pe;
        }
        total *= s;
    }
    Ok(json!(total.to_string()))
}

/// lambda(n): the least m with a^m = 1 (mod n) for every a coprime to n.
fn carmichael(n: u64) -> Result<Value, &'static str> {
    nonzero(n)?;
    let mut l = 1u64;
    for (p, e) in factor(n) {
        let pk1 = p.pow(e - 1);
        let part = if p == 2 && e >= 3 { pk1 / 2 } else { pk1 * (p - 1) };
        l = l.lcm(&part);
    }
    Ok(json!(l))
}

// ---------------------------------------------------------------- big integers

/// An integer: a JSON integer, or a decimal string with an optional sign
/// (no '_', no exponent, at most `MAX_DIGITS` digits).
fn big(v: &Value) -> Result<BigInt, &'static str> {
    match v {
        Value::String(s) => {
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
        Value::Number(n) => {
            if let Some(i) = n.as_i64() {
                Ok(BigInt::from(i))
            } else if let Some(u) = n.as_u64() {
                Ok(BigInt::from(u))
            } else {
                Err("TYPE")
            }
        }
        _ => Err("TYPE"),
    }
}

fn modulus(v: &Value) -> Result<BigInt, &'static str> {
    let m = big(v)?;
    if m.is_positive() { Ok(m) } else { Err("DOMAIN") }
}

fn modular(args: &[Value], f: impl Fn(BigInt, BigInt, &BigInt) -> BigInt) -> Result<Value, &'static str> {
    if args.len() != 3 {
        return Err("ARG");
    }
    let (a, b, m) = (big(&args[0])?, big(&args[1])?, modulus(&args[2])?);
    Ok(json!(f(a, b, &m).to_string()))
}

/// Miller-Rabin with the primes up to 41: exact below 3.317e24.
fn is_prime_big(n: &BigInt) -> bool {
    let two = BigInt::from(2u8);
    if n < &two {
        return false;
    }
    let bases = [2u8, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41];
    for p in bases {
        let p = BigInt::from(p);
        if n == &p {
            return true;
        }
        if (n % &p).is_zero() {
            return false;
        }
    }
    let n1 = n - 1u8;
    let s = n1.trailing_zeros().unwrap_or(0);
    let d = &n1 >> s;
    'witness: for a in bases {
        let mut x = BigInt::from(a).modpow(&d, n);
        if x.is_one() || x == n1 {
            continue;
        }
        for _ in 1..s {
            x = x.modpow(&two, n);
            if x == n1 {
                continue 'witness;
            }
        }
        return false;
    }
    true
}

/// The smaller square root r of a modulo an odd prime p (the other is p - r);
/// `DOMAIN` when a is not a square mod p or p is not prime.
fn mod_sqrt(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 2 {
        return Err("ARG");
    }
    let a = big(&args[0])?;
    let p = modulus(&args[1])?;
    if p >= MAX_SQRT_PRIME.parse::<BigInt>().expect("constant") {
        return Err("LIMIT");
    }
    if !is_prime_big(&p) {
        return Err("DOMAIN");
    }
    let a = a.mod_floor(&p);
    if a.is_zero() || p == BigInt::from(2u8) {
        return Ok(json!(a.to_string()));
    }
    let one = BigInt::one();
    let p1 = &p - 1u8;
    if a.modpow(&(&p1 >> 1), &p) != one {
        return Err("DOMAIN");
    }
    // Tonelli-Shanks.
    let s = p1.trailing_zeros().unwrap_or(0);
    let q = &p1 >> s;
    let mut z = BigInt::from(2u8);
    while z.modpow(&(&p1 >> 1), &p) != p1 {
        z += 1u8;
    }
    let mut m = s;
    let mut c = z.modpow(&q, &p);
    let mut t = a.modpow(&q, &p);
    let mut r = a.modpow(&((&q + 1u8) >> 1), &p);
    while !t.is_one() {
        let mut i = 0u64;
        let mut t2 = t.clone();
        while !t2.is_one() {
            t2 = (&t2 * &t2) % &p;
            i += 1;
        }
        let b = c.modpow(&(BigInt::one() << (m - i - 1)), &p);
        m = i;
        c = (&b * &b) % &p;
        t = (&t * &c) % &p;
        r = (&r * &b) % &p;
    }
    let other = &p - &r;
    Ok(json!(r.min(other).to_string()))
}

/// x with x = r_i (mod m_i) for every i, as [x, lcm(m)] with 0 <= x < lcm;
/// `DOMAIN` when the congruences contradict each other.
fn crt(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 2 {
        return Err("ARG");
    }
    let rs = args[0].as_array().ok_or("TYPE")?;
    let ms = args[1].as_array().ok_or("TYPE")?;
    if rs.is_empty() || rs.len() != ms.len() {
        return Err("ARG");
    }
    if rs.len() > MAX_CRT {
        return Err("LIMIT");
    }
    let mut x = BigInt::zero();
    let mut l = BigInt::one();
    for (r, m) in rs.iter().zip(ms) {
        let (r, m) = (big(r)?, modulus(m)?);
        let r = r.mod_floor(&m);
        let e = l.extended_gcd(&m);
        let g = e.gcd;
        let diff = &r - &x;
        if !(&diff % &g).is_zero() {
            return Err("DOMAIN");
        }
        let m_g = &m / &g;
        let k = ((&diff / &g) * e.x).mod_floor(&m_g);
        x += &l * k;
        l *= &m_g;
        x = x.mod_floor(&l);
        if l.to_string().len() > MAX_DIGITS {
            return Err("LIMIT");
        }
    }
    Ok(json!([x.to_string(), l.to_string()]))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("routed")
    }

    fn trial(n: u64) -> bool {
        n >= 2 && (2..).take_while(|d| d * d <= n).all(|d| !n.is_multiple_of(d))
    }

    #[test]
    fn primality_matches_trial_division() {
        for n in 0..20_000u64 {
            assert_eq!(is_prime(n), trial(n), "{n}");
        }
        // strong pseudoprimes to several bases
        for n in [3_215_031_751u64, 2_152_302_898_747, 3_474_749_660_383, 341_550_071_728_321, 3_825_123_056_546_413_051] {
            assert!(!is_prime(n), "{n}");
        }
        assert!(is_prime(18_446_744_073_709_551_557));
        assert!(!is_prime(u64::MAX));
    }

    #[test]
    fn factoring() {
        for n in 1..5_000u64 {
            let product: u64 = factor(n).iter().map(|&(p, e)| p.pow(e)).product();
            assert_eq!(product, n);
            assert!(factor(n).iter().all(|&(p, _)| is_prime(p)));
        }
        assert_eq!(factor(4_294_967_291 * 4_294_967_279), vec![(4_294_967_279, 1), (4_294_967_291, 1)]);
        assert_eq!(factor(u64::MAX), vec![(3, 1), (5, 1), (17, 1), (257, 1), (641, 1), (65_537, 1), (6_700_417, 1)]);
        assert_eq!(run("alg.totient", json!([18_446_744_073_709_551_557u64])).unwrap(), json!(18_446_744_073_709_551_556u64));
        assert_eq!(run("alg.divisor_sum", json!([12])).unwrap(), json!("28"));
        assert_eq!(run("alg.mobius", json!([30])).unwrap(), json!(-1));
        assert_eq!(run("alg.next_prime", json!([18_446_744_073_709_551_557u64])), Err("LIMIT"));
        assert_eq!(run("alg.prev_prime", json!([u64::MAX])).unwrap(), json!(18_446_744_073_709_551_557u64));
        assert_eq!(run("alg.prime_factors", json!([0])), Err("DOMAIN"));
    }

    #[test]
    fn carmichael_function() {
        // OEIS A002322
        let want = [1u64, 1, 2, 2, 4, 2, 6, 2, 6, 4, 10, 2, 12, 6, 4, 4, 16, 6, 18, 4];
        for (i, w) in want.iter().enumerate() {
            assert_eq!(run("alg.carmichael", json!([i + 1])).unwrap(), json!(w), "{}", i + 1);
        }
        assert_eq!(run("alg.carmichael", json!([561])).unwrap(), json!(80));
    }

    #[test]
    fn modular_arithmetic() {
        assert_eq!(run("int.mod_add", json!(["-7", 3, 5])).unwrap(), json!("1"));
        assert_eq!(run("int.mod_sub", json!([2, 9, 5])).unwrap(), json!("3"));
        assert_eq!(run("int.mod_mul", json!(["123456789123456789", "987654321987654321", "1000000007"])).unwrap(),
                   json!(((123456789123456789u128 % 1000000007) * (987654321987654321u128 % 1000000007) % 1000000007).to_string()));
        assert_eq!(run("int.mod_add", json!([1, 1, 0])), Err("DOMAIN"));
        assert_eq!(run("int.mod_add", json!(["1_0", 1, 7])), Err("TYPE"));
        assert_eq!(run("int.mod_sqrt", json!([10, 13])).unwrap(), json!("6"));
        assert_eq!(run("int.mod_sqrt", json!([5, 13])), Err("DOMAIN"));
        assert_eq!(run("int.mod_sqrt", json!([4, 15])), Err("DOMAIN"));
        assert_eq!(run("int.mod_sqrt", json!([0, 13])).unwrap(), json!("0"));
        // p = 1 mod 2^k exercises the Tonelli-Shanks loop
        let p = 998_244_353u64;
        for a in [2u64, 3, 5, 12345, 998_244_352] {
            if let Ok(r) = run("int.mod_sqrt", json!([a * a % p, p])) {
                let r: u64 = r.as_str().unwrap().parse().unwrap();
                assert_eq!(mul_mod(r, r, p), a * a % p);
                assert!(r <= p - r);
            } else {
                panic!("no root for a square");
            }
        }
        assert_eq!(run("int.crt", json!([[2, 3, 2], [3, 5, 7]])).unwrap(), json!(["23", "105"]));
        assert_eq!(run("int.crt", json!([[3, 6], [6, 15]])).unwrap(), json!(["21", "30"]));
        assert_eq!(run("int.crt", json!([[3, 7], [6, 15]])), Err("DOMAIN"));
        assert_eq!(run("int.crt", json!([[1, 2], [4, 6]])), Err("DOMAIN"));
        assert_eq!(run("int.crt", json!([[1], [4, 6]])), Err("ARG"));
    }
}
