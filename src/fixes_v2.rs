//! Defect fixes for frozen operations, found by the v2 theme reference files
//! (`verify/themes/`). The frozen implementations stay untouched: the live
//! engine routes these opcodes here first, and each fix either validates the
//! input strictly, recomputes exactly, or corrects the frozen result. Every
//! fix has a test with the old and the new value (`docs/THEME_MATH.md`).

use bigdecimal::BigDecimal;
use num_bigint::{BigInt, BigUint};
use serde_json::{json, Value};
use std::str::FromStr;

use crate::engine_v14;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    if (op.starts_with("int.") || op.starts_with("dec.")) && args.iter().any(has_underscore) {
        return Some(Err("TYPE"));
    }
    let result = match op {
        "math.round" => round(args),
        "math.lerp" => lerp(args),
        "base.to10" | "base.convert" | "base.from10" | "base.is_valid" => base(op, args),
        "int.mod_inverse" => mod_inverse(args),
        "alg.floor_div" | "alg.ceil_div" => div_i64(op, args),
        "alg.mod_pow" => mod_pow(args),
        "alg.square_pyramidal" => square_pyramidal(args),
        "disc.triangular" | "disc.tetrahedral" | "disc.pentagonal" | "disc.hexagonal" | "disc.sum_squares"
        | "disc.sum_cubes" | "disc.sum_n" => figurate(op, args),
        _ if op.starts_with("dec.") => decimal(op, args),
        _ => return None,
    };
    Some(result)
}

/// num-bigint and bigdecimal skip '_' between digits, so "1__0" and "1_"
/// were read as 10 and 1 by `int.*` and `dec.*`. Python rejects both.
fn has_underscore(v: &Value) -> bool {
    match v {
        Value::String(s) => s.contains('_'),
        Value::Array(items) => items.iter().any(has_underscore),
        _ => false,
    }
}

fn need(args: &[Value], n: usize) -> Result<(), &'static str> {
    if args.len() == n { Ok(()) } else { Err("ARG") }
}

fn number(v: &Value) -> Result<f64, &'static str> {
    let x = v.as_f64().ok_or("TYPE")?;
    if x.is_finite() { Ok(x) } else { Err("NONFINITE") }
}

// ---------------------------------------------------------------- math.round

/// The exact value of a finite double as m / 2^k or m * 2^k.
fn exact(x: f64) -> (BigInt, i64) {
    let bits = x.to_bits();
    let exponent = ((bits >> 52) & 0x7ff) as i64;
    let fraction = bits & 0x000f_ffff_ffff_ffff;
    let (mantissa, exp) = if exponent == 0 { (fraction, -1074) } else { (fraction | (1u64 << 52), exponent - 1075) };
    let m = BigInt::from(mantissa);
    (if bits >> 63 == 1 { -m } else { m }, exp)
}

/// Round half away from zero at `digits` decimal places (-12..=12, as
/// before), on the exact value of `x`. The frozen version computed
/// `(x * 10^d).round() / 10^d`, so 2.675 (stored as 2.67499999999999982236431605997495353221893310546875)
/// became 2.68, and x * 10^12 overflowed for x near 1e308.
fn round(args: &[Value]) -> Result<Value, &'static str> {
    if args.is_empty() || args.len() > 2 {
        return Err("ARG");
    }
    let x = number(&args[0])?;
    let digits = if args.len() == 2 { args[1].as_i64().ok_or("TYPE")?.clamp(-12, 12) } else { 0 };
    if x == 0.0 {
        return Ok(json!(x));
    }
    let (m, e) = exact(x);
    // value = m * 2^e; scaled = value * 10^digits = num / den exactly.
    let ten = BigInt::from(10u8);
    let (mut num, mut den) = (m, BigInt::from(1u8));
    if e >= 0 { num <<= e as usize } else { den <<= (-e) as usize }
    if digits >= 0 { num *= ten.pow(digits as u32) } else { den *= ten.pow((-digits) as u32) }
    let negative = num < BigInt::from(0u8);
    let a = if negative { -num } else { num };
    let (q, r) = (&a / &den, &a % &den);
    let rounded = if &r * 2u8 >= den { q + 1u8 } else { q };
    let text = if digits >= 0 {
        format!("{}{}e-{}", if negative { "-" } else { "" }, rounded, digits)
    } else {
        format!("{}{}e{}", if negative { "-" } else { "" }, rounded, -digits)
    };
    let y: f64 = text.parse().map_err(|_| "NONFINITE")?;
    if y.is_finite() { Ok(json!(y)) } else { Err("NONFINITE") }
}

// ---------------------------------------------------------------- math.lerp

/// a + (b - a) t as before; when b - a overflows although the answer is
/// finite (lerp(-1e308, 1e308, 0.5)), the equivalent (1 - t) a + t b.
fn lerp(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let (a, b, t) = (number(&args[0])?, number(&args[1])?, number(&args[2])?);
    let y = a + (b - a) * t;
    if y.is_finite() {
        return Ok(json!(y));
    }
    let z = (1.0 - t) * a + t * b;
    if z.is_finite() { Ok(json!(z)) } else { Err("NONFINITE") }
}

// ---------------------------------------------------------------- base.*

/// Radix 2..=36 read from the full integer: 2^32 + 10 used to be cut to 10.
fn radix(v: &Value) -> Result<u32, &'static str> {
    let r = v.as_u64().ok_or("TYPE")?;
    if (2..=36).contains(&r) { Ok(r as u32) } else { Err("DOMAIN") }
}

/// One optional sign, then at least one digit of the radix: "--5", "-+5" and
/// "1__0" were accepted before.
fn strict_digits(s: &str, r: u32) -> bool {
    let t = s.trim();
    let digits = t.strip_prefix(['-', '+']).unwrap_or(t);
    !digits.is_empty() && digits.chars().all(|c| c.is_digit(r))
}

fn base(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    let (text, r) = match op {
        "base.convert" => {
            need(args, 3)?;
            radix(&args[2])?;
            (args[0].as_str().ok_or("TYPE")?, radix(&args[1])?)
        }
        "base.from10" => {
            need(args, 2)?;
            radix(&args[1])?;
            match &args[0] {
                Value::String(s) => (s.as_str(), 10),
                _ => return engine_v14::execute(op, args),
            }
        }
        _ => {
            need(args, 2)?;
            (args[0].as_str().ok_or("TYPE")?, radix(&args[1])?)
        }
    };
    if text.trim().len() <= 100_000 && !strict_digits(text, r) {
        return if op == "base.is_valid" { Ok(json!(false)) } else { Err("TYPE") };
    }
    engine_v14::execute(op, args)
}

// ---------------------------------------------------------------- int / alg

fn is_one(v: &Value) -> bool {
    match v {
        Value::String(s) => BigInt::from_str(s.trim()).map(|n| n == BigInt::from(1u8)).unwrap_or(false),
        Value::Number(n) => n.as_i64() == Some(1),
        _ => false,
    }
}

/// Every integer is its own inverse class mod 1: the answer is 0. A negative
/// operand used to give 1, outside [0, m).
fn mod_inverse(args: &[Value]) -> Result<Value, &'static str> {
    let result = engine_v14::execute("int.mod_inverse", args)?;
    if args.len() == 2 && is_one(&args[1]) { Ok(json!("0")) } else { Ok(result) }
}

/// Floor and ceiling division of i64 values, computed in i128: (-2^63) / -1
/// panicked inside the worker and the request never answered. A quotient
/// outside i64 is LIMIT.
fn div_i64(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let a = args[0].as_i64().ok_or("TYPE")? as i128;
    let b = args[1].as_i64().ok_or("TYPE")? as i128;
    if b == 0 {
        return Err("DIV0");
    }
    let (q, r) = (a / b, a % b);
    let q = if r != 0 && ((r < 0) != (b < 0)) {
        if op == "alg.floor_div" { q - 1 } else { q }
    } else {
        q
    };
    let q = if op == "alg.ceil_div" && r != 0 && ((r < 0) == (b < 0)) { q + 1 } else { q };
    i64::try_from(q).map(|v| json!(v)).map_err(|_| "LIMIT")
}

/// x^0 mod m is 1 mod m, so 0 when m = 1 (it returned 1).
fn mod_pow(args: &[Value]) -> Result<Value, &'static str> {
    let result = engine_v14::execute("alg.mod_pow", args)?;
    if args.len() == 3 && args[2].as_u64() == Some(1) { Ok(json!(0)) } else { Ok(result) }
}

/// n (n + 1) (2n + 1) / 6 in big integers; LIMIT above u64. The frozen
/// version wrapped in u128 for n near 2^64 and returned a meaningless value.
fn square_pyramidal(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 1)?;
    let n = BigUint::from(args[0].as_u64().ok_or("TYPE")?);
    let x: BigUint = &n * (&n + 1u8) * (&n * 2u8 + 1u8) / 6u8;
    u64::try_from(&x).map(|v| json!(v)).map_err(|_| "LIMIT")
}

/// Figurate numbers and power sums in big integers. The frozen versions
/// computed n + 1, 3n - 1, 2n + 1 ... in u64 first, so they wrapped for n
/// near 2^64 (sum_squares(2^63) gave a 38-digit wrong value, and several
/// returned "0" at 2^64 - 1).
fn figurate(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    need(args, 1)?;
    let n = BigUint::from(args[0].as_u64().ok_or("TYPE")?);
    let one = || BigUint::from(1u8);
    let x: BigUint = match op {
        "disc.triangular" | "disc.sum_n" => &n * (&n + one()) / 2u8,
        "disc.tetrahedral" => &n * (&n + one()) * (&n + 2u8) / 6u8,
        "disc.pentagonal" => {
            if n == BigUint::from(0u8) { BigUint::from(0u8) } else { &n * (&n * 3u8 - one()) / 2u8 }
        }
        "disc.hexagonal" => {
            if n == BigUint::from(0u8) { BigUint::from(0u8) } else { &n * (&n * 2u8 - one()) }
        }
        "disc.sum_squares" => &n * (&n + one()) * (&n * 2u8 + one()) / 6u8,
        _ => {
            let t = &n * (&n + one()) / 2u8;
            &t * &t
        }
    };
    Ok(json!(x.to_string()))
}

// ---------------------------------------------------------------- dec.*

/// A decimal argument written with an exponent ("1e150") rewritten in plain
/// notation, so dec.div depends only on the value: "1e150" / 3 used to give
/// 100 significant digits in exponent form while the same number written out
/// gave 150 digits.
fn plain_arg(v: &Value) -> Value {
    match v {
        Value::String(s) if s.contains(['e', 'E']) => match BigDecimal::from_str(s.trim()) {
            Ok(d) => json!(d.to_plain_string()),
            Err(_) => v.clone(),
        },
        _ => v.clone(),
    }
}

/// Exact decimal results in plain notation, as documented: bigdecimal printed
/// "1E-7" and "1e+20".
fn plain_result(v: Value) -> Value {
    match &v {
        Value::String(s) if s.contains(['e', 'E']) => match BigDecimal::from_str(s) {
            Ok(d) => {
                let text = d.normalized().to_plain_string();
                json!(if text == "-0" { "0".to_owned() } else { text })
            }
            Err(_) => v,
        },
        _ => v,
    }
}

fn decimal(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    let result = if op == "dec.div" {
        let plain: Vec<Value> = args.iter().map(plain_arg).collect();
        engine_v14::execute(op, &plain)?
    } else {
        engine_v14::execute(op, args)?
    };
    Ok(match result {
        Value::Array(items) => Value::Array(items.into_iter().map(plain_result).collect()),
        other => plain_result(other),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("routed")
    }

    #[test]
    fn round_uses_the_exact_value() {
        // was 2.68: 2.675 is stored as 2.67499999999999982...
        assert_eq!(run("math.round", json!([2.675, 2])).unwrap(), json!(2.67));
        // exact ties still go away from zero
        assert_eq!(run("math.round", json!([0.125, 2])).unwrap(), json!(0.13));
        assert_eq!(run("math.round", json!([-2.5])).unwrap(), json!(-3.0));
        assert_eq!(run("math.round", json!([1234.5678, -2])).unwrap(), json!(1200.0));
        // was NONFINITE
        assert_eq!(run("math.round", json!([1e307, 12])).unwrap(), json!(1e307));
        assert_eq!(run("math.round", json!([1.005, 2])).unwrap(), json!(1.0));
        assert_eq!(run("math.round", json!([1.0, 2.5])), Err("TYPE"));
    }

    #[test]
    fn lerp_survives_an_overflowing_difference() {
        // was NONFINITE
        assert_eq!(run("math.lerp", json!([-1e308, 1e308, 0.5])).unwrap(), json!(0.0));
        assert_eq!(run("math.lerp", json!([1, 3, 0.25])).unwrap(), json!(1.5));
    }

    #[test]
    fn base_inputs_are_strict() {
        // were "5", "10", "-5" and "10"
        assert_eq!(run("base.to10", json!(["--5", 10])), Err("TYPE"));
        assert_eq!(run("base.to10", json!(["1__0", 10])), Err("TYPE"));
        assert_eq!(run("base.to10", json!(["-+5", 10])), Err("TYPE"));
        assert_eq!(run("base.to10", json!(["10", 4294967306u64])), Err("DOMAIN"));
        assert_eq!(run("base.is_valid", json!(["--5", 10])).unwrap(), json!(false));
        assert_eq!(run("base.to10", json!(["ff", 16])).unwrap(), json!("255"));
        assert_eq!(run("base.to10", json!(["-FF", 16])).unwrap(), json!("-255"));
        assert_eq!(run("base.convert", json!(["255", 10, 4294967298u64])), Err("DOMAIN"));
        assert_eq!(run("base.from10", json!([255, 16])).unwrap(), json!("ff"));
    }

    #[test]
    fn integer_fixes() {
        // was "1"
        assert_eq!(run("int.mod_inverse", json!(["-5", "1"])).unwrap(), json!("0"));
        assert_eq!(run("int.mod_inverse", json!(["3", "7"])).unwrap(), json!("5"));
        // were a panic with no answer
        assert_eq!(run("alg.floor_div", json!([i64::MIN, -1])), Err("LIMIT"));
        assert_eq!(run("alg.ceil_div", json!([i64::MIN, -1])), Err("LIMIT"));
        assert_eq!(run("alg.floor_div", json!([-7, 2])).unwrap(), json!(-4));
        assert_eq!(run("alg.ceil_div", json!([-7, 2])).unwrap(), json!(-3));
        assert_eq!(run("alg.ceil_div", json!([7, 2])).unwrap(), json!(4));
        assert_eq!(run("alg.floor_div", json!([7, -2])).unwrap(), json!(-4));
        assert_eq!(run("alg.ceil_div", json!([7, -2])).unwrap(), json!(-3));
        // was 1
        assert_eq!(run("alg.mod_pow", json!([5, 0, 1])).unwrap(), json!(0));
        assert_eq!(run("alg.mod_pow", json!([5, 0, 7])).unwrap(), json!(1));
        // was 3074457345618258602
        assert_eq!(run("alg.square_pyramidal", json!([u64::MAX])), Err("LIMIT"));
        assert_eq!(run("alg.square_pyramidal", json!([10])).unwrap(), json!(385));
    }

    #[test]
    fn figurate_numbers_do_not_wrap() {
        let n = BigUint::from(1u64 << 63);
        // was "14178431955039102645844503982466138112"
        let want: BigUint = &n * (&n + 1u8) * (&n * 2u8 + 1u8) / 6u8;
        assert_eq!(run("disc.sum_squares", json!([1u64 << 63])).unwrap(), json!(want.to_string()));
        // were "0"
        assert_ne!(run("disc.triangular", json!([u64::MAX])).unwrap(), json!("0"));
        assert_eq!(run("disc.pentagonal", json!([0])).unwrap(), json!("0"));
        assert_eq!(run("disc.pentagonal", json!([4])).unwrap(), json!("22"));
        assert_eq!(run("disc.hexagonal", json!([3])).unwrap(), json!("15"));
        assert_eq!(run("disc.tetrahedral", json!([4])).unwrap(), json!("20"));
        assert_eq!(run("disc.sum_cubes", json!([3])).unwrap(), json!("36"));
    }

    #[test]
    fn underscores_are_not_digits() {
        // were "10", "1" and "10"
        assert_eq!(run("int.add", json!(["1__0", "0"])), Err("TYPE"));
        assert_eq!(run("int.add", json!(["1_", "0"])), Err("TYPE"));
        assert_eq!(run("dec.add", json!(["1_0", "0"])), Err("TYPE"));
        assert_eq!(run("int.sum", json!([["1", "2_0"]])), Err("TYPE"));
        // anything else goes on to the frozen implementation
        assert!(execute("int.add", &[json!("+5"), json!(" 7 ")]).is_none());
    }

    #[test]
    fn decimals_print_plainly() {
        // were "1E-7" and "1e+20"
        assert_eq!(run("dec.mul", json!(["0.001", "0.0001"])).unwrap(), json!("0.0000001"));
        assert_eq!(run("dec.mul", json!(["1e10", "1e10"])).unwrap(), json!("100000000000000000000"));
        // "1e150" / 3 now equals the same number written out
        let written = format!("1{}", "0".repeat(150));
        assert_eq!(run("dec.div", json!(["1e150", "3"])).unwrap(), run("dec.div", json!([written, "3"])).unwrap());
        assert_eq!(run("dec.add", json!(["0.1", "0.2"])).unwrap(), json!("0.3"));
    }
}
