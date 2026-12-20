//! `yekaterina selftest`: a fixed set of operations with values known from
//! their definitions, run in-process through the live engine.
//!
//! It answers "does this binary compute correctly on this machine" without an
//! MCP client: every check names the operation, its arguments and the value
//! it must return, written from the mathematics (not copied from the engine).
//! The set spans the layers (frozen v1.2, v1.3, v1.4, v1.5 CAD) and value
//! kinds (floats, exact integers and decimals, vectors, objects).

use serde_json::{json, Value};

/// One check: operation, arguments, a JSON pointer into the result ("" for the
/// whole value), the expected value and the absolute tolerance for numbers.
struct Check {
    op: &'static str,
    args: fn() -> Value,
    pointer: &'static str,
    expect: fn() -> Value,
    tol: f64,
}

const CHECKS: &[Check] = &[
    Check { op: "math.add", args: || json!([20, 22]), pointer: "", expect: || json!(42.0), tol: 0.0 },
    Check { op: "math.sqrt", args: || json!([2]), pointer: "", expect: || json!(std::f64::consts::SQRT_2), tol: 1e-15 },
    Check { op: "stat.mean", args: || json!([[1, 2, 3, 4]]), pointer: "", expect: || json!(2.5), tol: 0.0 },
    // Population standard deviation of the classic textbook sample is exactly 2.
    Check { op: "stat.std", args: || json!([[2, 4, 4, 4, 5, 5, 7, 9]]), pointer: "", expect: || json!(2.0), tol: 1e-15 },
    // Upper tail of the standard normal at 1.96: erfc(1.96 / sqrt 2) / 2.
    Check { op: "prob.normal_sf", args: || json!([1.96, 0, 1]), pointer: "", expect: || json!(0.024997895148220435), tol: 1e-15 },
    // 2x + y = 3, x + 3y = 5.
    Check { op: "linalg.solve", args: || json!([[[2, 1], [1, 3]], [3, 5]]), pointer: "", expect: || json!([0.8, 1.4]), tol: 1e-12 },
    Check { op: "geo.circle_area", args: || json!([1]), pointer: "", expect: || json!(std::f64::consts::PI), tol: 1e-15 },
    // Exact integer past 2^128.
    Check {
        op: "int.add",
        args: || json!(["340282366920938463463374607431768211456", "1"]),
        pointer: "",
        expect: || json!("340282366920938463463374607431768211457"),
        tol: 0.0,
    },
    Check { op: "dec.add", args: || json!(["0.1", "0.2"]), pointer: "", expect: || json!("0.3"), tol: 0.0 },
    Check { op: "vec.cross3", args: || json!([[1, 0, 0], [0, 1, 0]]), pointer: "", expect: || json!([0.0, 0.0, 1.0]), tol: 0.0 },
    Check { op: "special.gamma", args: || json!([5]), pointer: "", expect: || json!(24.0), tol: 1e-12 },
    // NPV at 10 %: -100 + 60/1.1 + 60/1.21.
    Check { op: "fin.npv", args: || json!([10, [-100, 60, 60]]), pointer: "", expect: || json!(4.132231404958677), tol: 1e-9 },
    Check { op: "unit.length", args: || json!([1, "in", "mm"]), pointer: "", expect: || json!(25.4), tol: 1e-12 },
    Check { op: "pct.change", args: || json!([50, 75]), pointer: "", expect: || json!(50.0), tol: 1e-12 },
    Check { op: "bit.popcount", args: || json!([255]), pointer: "", expect: || json!(8), tol: 0.0 },
    // v1.3 transformer layer: skin depth sqrt(rho / (pi f mu0 mu_r)) of copper
    // (1.724e-8 ohm m) at 60 Hz is 8.53 mm.
    Check { op: "xfmr.skin_depth", args: || json!([60.0, 1.724e-8, 1.0]), pointer: "", expect: || json!(0.008531259202666352), tol: 1e-12 },
    // v1.4 layer.
    Check { op: "alg.linear_root", args: || json!([2, -8]), pointer: "", expect: || json!(4.0), tol: 0.0 },
    // v1.5 CAD layer.
    Check { op: "geo.line_intersection", args: || json!([[0, 0], [2, 2], [0, 2], [2, 0]]), pointer: "", expect: || json!([1.0, 1.0]), tol: 1e-12 },
    Check { op: "cad.it_tolerance", args: || json!([25, 7]), pointer: "", expect: || json!(21.0), tol: 0.0 },
    // ISO 286 H7/g6 at 25 mm: hole +21/0, shaft -7/-20 -> clearance 7..41 um.
    Check { op: "cad.fit", args: || json!([25, "H7", "g6"]), pointer: "/max_clearance_um", expect: || json!(41.0), tol: 0.0 },
    Check { op: "cad.fit", args: || json!([25, "H7", "g6"]), pointer: "/min_clearance_um", expect: || json!(7.0), tol: 0.0 },
    Check { op: "unit.inch_fraction_to_mm", args: || json!(["1-3/16"]), pointer: "", expect: || json!(30.1625), tol: 1e-12 },
    // ISO 724: M10 x 1.5 pitch diameter d - 0.6495 P = 9.026 to three decimals.
    Check { op: "cad.metric_thread", args: || json!(["M10"]), pointer: "/pitch_diameter_mm", expect: || json!(9.0257), tol: 1e-3 },
    // Unit right tetrahedron: volume 1/6, centroid (1/4, 1/4, 1/4).
    Check {
        op: "geo.mesh_properties",
        args: || json!([[[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], [[0, 2, 1], [0, 1, 3], [1, 2, 3], [0, 3, 2]]]),
        pointer: "/volume",
        expect: || json!(1.0 / 6.0),
        tol: 1e-15,
    },
    // v2.1 and v2.2 layers: exact fractions, number theory, special functions,
    // the v2.2 solvers and the v2 expression language.
    Check { op: "frac.add", args: || json!(["1/3", "1/6"]), pointer: "", expect: || json!("1/2"), tol: 0.0 },
    Check { op: "alg.prime_factors", args: || json!([18446744030759878681u64]), pointer: "", expect: || json!([[4294967291u64, 2]]), tol: 0.0 },
    // digamma(1) = -Euler-Mascheroni constant.
    Check { op: "special.digamma", args: || json!([1]), pointer: "", expect: || json!(-0.5772156649015329), tol: 2e-15 },
    // The root of cos x = x (Dottie number).
    Check { op: "num.root_brent", args: || json!([{"e": "cos(x) - x"}, 0, 1]), pointer: "", expect: || json!(0.7390851332151607), tol: 1e-12 },
    // Gaussian integral over the real line: sqrt(pi).
    Check {
        op: "num.integrate_adaptive",
        args: || json!([{"e": "exp(-x^2)"}, "-inf", "inf"]),
        pointer: "/value",
        expect: || json!(1.772453850905516),
        tol: 1e-12,
    },
    Check { op: "cplx.sqrt", args: || json!([[-4, 0]]), pointer: "", expect: || json!([0.0, 2.0]), tol: 0.0 },
];

/// Outcome of one check: the operation, whether it passed, and the value got.
pub struct Outcome {
    pub op: &'static str,
    pub passed: bool,
    pub detail: String,
}

fn matches(got: &Value, want: &Value, tol: f64) -> bool {
    match (got, want) {
        (Value::Number(g), Value::Number(w)) => match (g.as_f64(), w.as_f64()) {
            (Some(g), Some(w)) => (g - w).abs() <= tol,
            _ => false,
        },
        (Value::Array(g), Value::Array(w)) => g.len() == w.len() && g.iter().zip(w).all(|(g, w)| matches(g, w, tol)),
        _ => got == want,
    }
}

/// Run every check through `engine::execute`.
pub fn run() -> Vec<Outcome> {
    CHECKS
        .iter()
        .map(|check| {
            let args = (check.args)();
            let want = (check.expect)();
            let argv: Vec<Value> = args.as_array().cloned().unwrap_or_default();
            match crate::engine::execute(check.op, &argv) {
                Ok(result) => {
                    let got = if check.pointer.is_empty() { Some(&result) } else { result.pointer(check.pointer) };
                    match got {
                        Some(got) if matches(got, &want, check.tol) => {
                            Outcome { op: check.op, passed: true, detail: format!("{got}") }
                        }
                        Some(got) => Outcome {
                            op: check.op,
                            passed: false,
                            detail: format!("got {got}, expected {want} (tolerance {})", check.tol),
                        },
                        None => Outcome { op: check.op, passed: false, detail: format!("no {} in {result}", check.pointer) },
                    }
                }
                Err(code) => Outcome { op: check.op, passed: false, detail: format!("error {code}") },
            }
        })
        .collect()
}

/// Number of checks in the fixed set.
pub fn len() -> usize {
    CHECKS.len()
}

#[cfg(test)]
mod tests {
    #[test]
    fn every_check_passes_in_process() {
        let outcomes = super::run();
        let failed: Vec<String> = outcomes.iter().filter(|o| !o.passed).map(|o| format!("{}: {}", o.op, o.detail)).collect();
        assert!(failed.is_empty(), "{failed:?}");
        assert_eq!(outcomes.len(), super::len());
        assert!(super::len() >= 20);
    }
}

#[cfg(test)]
mod json_numbers {
    /// JSON numbers must arrive as the nearest f64 (serde_json's
    /// `float_roundtrip`); without it these parse one unit in the last place off.
    #[test]
    fn json_floats_parse_exactly() {
        for text in ["91.63216723696891", "11.352874291354127", "-52.562394301822636", "0.1", "1e-300", "2.2250738585072014e-308"] {
            let json: f64 = serde_json::from_str(text).unwrap();
            let std: f64 = text.parse().unwrap();
            assert_eq!(json.to_bits(), std.to_bits(), "{text}");
        }
    }
}
