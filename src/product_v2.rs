//! Products and quotients whose partial results leave the range of a double
//! although the answer does not (theme v2.16).
//!
//! `h A dT` with 1e200, 1e200 and 1e-200 is 1e200, but the first product
//! overflows; with 1e-200, 1e-200 and 1e300 it underflows and the frozen
//! formula answered 0. When no partial product can leave the range the frozen
//! result stands; otherwise the same factors are multiplied in the same order
//! with their exponents kept apart, so each step rounds as it would with an
//! unlimited exponent.

use serde_json::{json, Value};

use crate::engine::uncorrected;

/// One factor of a formula: an argument or a constant.
#[derive(Clone, Copy)]
pub enum F {
    A(usize),
    C(f64),
}

/// `prod(num) / prod(den)`, each multiplied left to right.
pub struct Form {
    pub num: &'static [F],
    pub den: &'static [F],
}

/// The one geometry operation of this kind; the others are listed in
/// `fixes_physics_v2`, which owns their families.
pub fn geometry(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    (op == "geo.box_volume").then(|| execute(op, args, &Form { num: &[F::A(0), F::A(1), F::A(2)], den: &[] }))
}

/// Validation and ordinary values by the frozen code.
pub fn execute(op: &str, args: &[Value], form: &Form) -> Result<Value, &'static str> {
    let frozen = uncorrected(op, args);
    if matches!(frozen, Err(e) if e != "NONFINITE") {
        return frozen;
    }
    let factor = |f: &F| match f {
        F::A(i) => args.get(*i).and_then(Value::as_f64),
        F::C(c) => Some(*c),
    };
    let (Some(num), Some(den)) = (Scaled::product(form.num, factor), Scaled::product(form.den, factor)) else {
        return frozen;
    };
    if num.in_range && den.in_range {
        return frozen;
    }
    if den.m == 0.0 {
        return frozen;
    }
    let y = ldexp(num.m / den.m, num.e - den.e);
    if y.is_finite() { Ok(json!(y)) } else { Err("NONFINITE") }
}

/// m 2^e with |m| in [0.5, 1) (or 0), and whether every partial product of the
/// factors, in any order, is surely an ordinary double.
struct Scaled {
    m: f64,
    e: i32,
    in_range: bool,
}

impl Scaled {
    fn product(factors: &[F], value: impl Fn(&F) -> Option<f64>) -> Option<Scaled> {
        let (mut m, mut e, mut up, mut down) = (1.0f64, 0i32, 0i32, 0i32);
        for f in factors {
            let (fm, fe) = frexp(value(f)?);
            let (pm, pe) = frexp(m * fm);
            m = pm;
            e += fe + pe;
            up += fe.max(0);
            down += fe.min(0);
        }
        Some(Scaled { m, e, in_range: up < 1000 && down > -1000 })
    }
}

/// x = m 2^e with |m| in [0.5, 1); (0, 0) for 0. x is finite.
fn frexp(x: f64) -> (f64, i32) {
    if x == 0.0 {
        return (x, 0);
    }
    let (x, shift) = if x.abs() < f64::MIN_POSITIVE { (x * 2f64.powi(64), -64) } else { (x, 0) };
    let bits = x.to_bits();
    let e = ((bits >> 52) & 0x7ff) as i32 - 1022;
    (f64::from_bits((bits & !(0x7ff << 52)) | (1022 << 52)), e + shift)
}

/// m 2^e for |m| < 2, rounded once.
fn ldexp(m: f64, e: i32) -> f64 {
    match e {
        1025.. => if m == 0.0 { m } else { m * f64::INFINITY },
        -1000..=1024 => m * 2f64.powi(e / 2) * 2f64.powi(e - e / 2),
        -1100..=-1001 => m * 2f64.powi(e + 1000) * 2f64.powi(-1000),
        _ => m * 0.0,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn frexp_and_ldexp_round_trip() {
        for x in [1.0, -3.5, 0.0, f64::MAX, f64::MIN_POSITIVE, 5e-324, 1e-310, 2.2e-308, 1e300, -7e-320] {
            let (m, e) = frexp(x);
            assert!(x == 0.0 || (0.5..1.0).contains(&m.abs()), "{x}: {m}");
            assert_eq!(ldexp(m, e), x, "{x}");
        }
        assert_eq!(ldexp(0.5, 1025), f64::INFINITY);
        assert_eq!(ldexp(1.5, 1023), 1.5 * 2f64.powi(1023));
        assert_eq!(ldexp(0.75, -1200), 0.0);
        // one rounding: 0.5 + 2^-53 is above half of the smallest subnormal
        assert_eq!(ldexp(0.5 + f64::EPSILON / 2.0, -1074), 5e-324);
        assert_eq!(ldexp(0.5, -1074), 0.0);
    }

    fn run(op: &str, args: &[f64]) -> Result<f64, &'static str> {
        let args: Vec<Value> = args.iter().map(|x| json!(x)).collect();
        crate::engine::execute(op, &args).map(|v| v.as_f64().unwrap())
    }

    #[test]
    fn partial_products_out_of_range_give_the_product() {
        let (big, small) = (2f64.powi(600), 2f64.powi(-600));
        for op in ["thermo.convection", "thermo.thermal_stress", "thermo.heat", "eng.thermal_energy", "mech.output_torque",
                   "phys.potential_energy", "fluid.buoyant_force", "optics.beer_lambert", "chem.beer_lambert", "geo.box_volume"] {
            for p in [[0, 1, 2], [0, 2, 1], [2, 0, 1]] {
                let pick = |v: [f64; 3]| [v[p[0]], v[p[1]], v[p[2]]];
                assert_eq!(run(op, &pick([3.0 * big, big, 2f64.powi(-1000)])), Ok(3.0 * 2f64.powi(200)), "{op} {p:?}");
                assert_eq!(run(op, &pick([3.0 * small, small, 2f64.powi(1000)])), Ok(3.0 * 2f64.powi(-200)), "{op} {p:?}");
                assert_eq!(run(op, &pick([big, big, 0.0])), Ok(0.0), "{op} {p:?}");
                assert_eq!(run(op, &pick([big, big, 1.0])), Err("NONFINITE"), "{op} {p:?}");
            }
            assert_eq!(run(op, &[0.1, 0.2, 0.3]), Ok(0.1 * 0.2 * 0.3), "{op}");
        }
        assert_eq!(run("thermo.thermal_resistance", &[2f64.powi(-1000), small, small]), Ok(2f64.powi(200)));
        assert_eq!(run("thermo.conduction", &[big, big, 1.0, 2f64.powi(1000)]), Ok(2f64.powi(200)));
        assert_eq!(run("elec.resistivity", &[small, small, 2f64.powi(-1000)]), Ok(2f64.powi(-200)));
        assert_eq!(run("thermo.convection", &[-1.0, big, big]), Err("DOMAIN"));
    }
}
