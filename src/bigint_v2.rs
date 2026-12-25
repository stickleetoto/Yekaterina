//! Exact products by balanced trees (v2.21, `docs/THEME_HARDENING.md`).
//!
//! The frozen versions multiply (and for binomials divide) one factor at a
//! time, which is quadratic: `alg.factorial(100000)` took about a second.
//! The values are the same integers.

use num_bigint::BigUint;
use num_traits::One;
use serde_json::{json, Value};

/// The limit of the frozen operations.
const MAX_N: u64 = 100_000;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "alg.factorial" => one(args).and_then(limited).map(|n| product(&(2..=n).collect::<Vec<_>>())),
        "alg.double_factorial" => {
            one(args).and_then(limited).map(|n| product(&(2..=n).rev().step_by(2).collect::<Vec<_>>()))
        }
        "alg.combination_exact" => two(args).and_then(|(n, k)| Ok(binomial(limited(n)?, k))),
        "alg.permutation_exact" => two(args).and_then(|(n, k)| {
            if k > n {
                return Err("DOMAIN");
            }
            Ok(product(&(limited(n)? - k + 1..=n).collect::<Vec<_>>()))
        }),
        "disc.lattice_paths" => two(args).and_then(|(x, y)| Ok(binomial(limited(x.checked_add(y).ok_or("LIMIT")?)?, x))),
        "disc.ncr" => two(args).and_then(|(n, k)| choose(n, k)),
        "disc.central_binomial" => one(args).and_then(|n| choose(n.checked_mul(2).ok_or("LIMIT")?, n)),
        "disc.multiset" => two(args).and_then(|(n, k)| {
            if n == 0 { if k > 0 { Err("DOMAIN") } else { Ok(BigUint::one()) } } else { choose((n - 1).checked_add(k).ok_or("LIMIT")?, k) }
        }),
        "disc.weak_compositions" => two(args).and_then(|(n, k)| {
            if k == 0 { Err("DOMAIN") } else { choose(n.checked_add(k - 1).ok_or("LIMIT")?, k - 1) }
        }),
        "disc.compositions" => two(args).and_then(|(n, k)| if n == 0 || k == 0 { Err("DOMAIN") } else { choose(n - 1, k - 1) }),
        "disc.bell" => one(args).and_then(|n| if n > 300 { Err("LIMIT") } else { Ok(bell(n)) }),
        _ => return None,
    };
    Some(result.map(|n| json!(n.to_string())))
}

/// n over k as `disc.ncr` states it: k > n is DOMAIN, not 0.
fn choose(n: u64, k: u64) -> Result<BigUint, &'static str> {
    if k > n { Err("DOMAIN") } else { Ok(binomial(limited(n)?, k)) }
}

fn count(v: &Value) -> Result<u64, &'static str> {
    v.as_u64().ok_or("TYPE")
}

fn one(args: &[Value]) -> Result<u64, &'static str> {
    if args.len() == 1 { count(&args[0]) } else { Err("ARG") }
}

fn two(args: &[Value]) -> Result<(u64, u64), &'static str> {
    if args.len() == 2 { Ok((count(&args[0])?, count(&args[1])?)) } else { Err("ARG") }
}

fn limited(n: u64) -> Result<u64, &'static str> {
    if n > MAX_N { Err("LIMIT") } else { Ok(n) }
}

/// The product of the factors, halves multiplied together.
fn product(factors: &[u64]) -> BigUint {
    if factors.len() <= 16 {
        let mut out = BigUint::one();
        let mut word = 1u64;
        for &f in factors {
            word = match word.checked_mul(f) {
                Some(w) => w,
                None => {
                    out *= word;
                    f
                }
            };
        }
        return out * word;
    }
    let (a, b) = factors.split_at(factors.len() / 2);
    product(a) * product(b)
}

/// n over k from its prime factors: the exponent of p is the number of
/// carries when k and n - k are added in base p (Kummer). No division.
fn binomial(n: u64, k: u64) -> BigUint {
    if k > n {
        return BigUint::default();
    }
    let size = n as usize + 1;
    let mut composite = vec![false; size];
    let mut factors = Vec::new();
    for p in 2..size {
        if composite[p] {
            continue;
        }
        for multiple in (p * p..size).step_by(p) {
            composite[multiple] = true;
        }
        let p = p as u64;
        let (mut a, mut b, mut carry, mut power) = (k, n - k, 0, 1);
        while a > 0 || b > 0 || carry > 0 {
            carry = u64::from(a % p + b % p + carry >= p);
            if carry == 1 {
                power *= p;
            }
            (a, b) = (a / p, b / p);
        }
        if power > 1 {
            factors.push(power);
        }
    }
    product(&factors)
}

/// Bell numbers by the Bell triangle: each row starts with the last entry of
/// the row before it.
fn bell(n: u64) -> BigUint {
    let mut row = vec![BigUint::one()];
    for _ in 1..n.max(1) {
        let mut next = Vec::with_capacity(row.len() + 1);
        next.push(row[row.len() - 1].clone());
        for (i, above) in row.iter().enumerate() {
            next.push(&next[i] + above);
        }
        row = next;
    }
    row.pop().unwrap_or_default()
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::engine_v14;

    #[test]
    fn a_sum_beyond_64_bits_is_a_limit() {
        // was DOMAIN: the sum wrapped or saturated
        for op in ["disc.multiset", "disc.weak_compositions"] {
            assert_eq!(execute(op, &[json!(u64::MAX), json!(u64::MAX)]).unwrap(), Err("LIMIT"));
        }
    }

    #[test]
    fn same_integers_and_errors_as_the_frozen_operations() {
        let ns = [0u64, 1, 2, 3, 5, 16, 17, 18, 33, 34, 100, 171, 300, 301, 1000, 2047, 100_001];
        for n in ns {
            for op in ["alg.factorial", "alg.double_factorial", "disc.bell", "disc.central_binomial"] {
                let args = [json!(n)];
                assert_eq!(execute(op, &args).unwrap(), engine_v14::execute(op, &args), "{op} {n}");
            }
            for k in ns {
                for op in ["alg.combination_exact", "alg.permutation_exact", "disc.lattice_paths", "disc.ncr", "disc.multiset", "disc.compositions", "disc.weak_compositions"] {
                    let args = [json!(n), json!(k)];
                    assert_eq!(execute(op, &args).unwrap(), engine_v14::execute(op, &args), "{op} {n} {k}");
                }
            }
        }
        for args in [vec![], vec![json!(-1)], vec![json!(2.5)], vec![json!("3")], vec![json!(1), json!(-1)], vec![json!(1), json!(u64::MAX)], vec![json!(1); 3]] {
            for op in ["alg.factorial", "alg.double_factorial", "disc.bell", "alg.combination_exact", "alg.permutation_exact", "disc.lattice_paths", "disc.ncr", "disc.multiset", "disc.compositions", "disc.weak_compositions", "disc.central_binomial"] {
                if matches!(op, "disc.multiset" | "disc.weak_compositions") && args.last() == Some(&json!(u64::MAX)) {
                    continue; // LIMIT since v2.21, see the test above
                }
                assert_eq!(execute(op, &args).unwrap(), engine_v14::execute(op, &args), "{op} {args:?}");
            }
        }
    }
}
