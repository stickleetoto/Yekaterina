//! Defect fixes for frozen linear-algebra operations, found by the v2.4 theme
//! references (`verify/themes/linalg_*.py`, `docs/THEME_LINALG.md`).
//!
//! The frozen matrix routines test pivots against absolute thresholds
//! (1e-15, f64::EPSILON, 1e-12), so a well-conditioned matrix with small
//! entries was SINGULAR or had determinant 0. Here the matrix is first scaled
//! by an exact power of two to max |a_ij| in [1/2, 1): floating-point
//! arithmetic commutes with such a scaling, so every result that did not
//! depend on a threshold is bit-for-bit unchanged, and the thresholds become
//! relative. The result is then scaled back by its degree.

use serde_json::{json, Value};

use crate::engine_v14;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "mat.det" | "mat.inverse" | "mat.solve" | "mat.condition_inf" | "mat.power" | "mat.lu" | "mat.adjugate"
        | "mat.minor" | "mat.cofactor" | "mat.rank" | "mat.frobenius" | "mat.mean" | "mat.row_mean"
        | "linalg.solve" => scaled_matrix(op, args),
        "mat.qr" => qr(args),
        _ if op.starts_with("frame.") => no_null(op, args),
        _ => return None,
    };
    Some(result)
}

type Mat = Vec<Vec<f64>>;

fn matrix(v: &Value) -> Option<Mat> {
    v.as_array()?.iter().map(|r| r.as_array()?.iter().map(Value::as_f64).collect()).collect()
}

fn ldexp(x: f64, k: i32) -> f64 {
    let half = k / 2;
    x * 2f64.powi(half) * 2f64.powi(k - half)
}

fn has_null(v: &Value) -> bool {
    match v {
        Value::Null => true,
        Value::Array(a) => a.iter().any(has_null),
        Value::Object(o) => o.values().any(has_null),
        _ => false,
    }
}

/// Numbers in a result times 2^k, recursively; `skip` names object keys
/// left unscaled (the L and the permutation of an LU factorisation).
fn scale_value(v: Value, k: i32, skip: &[&str]) -> Result<Value, &'static str> {
    Ok(match v {
        Value::Number(n) if n.is_f64() || k != 0 => {
            let y = ldexp(n.as_f64().ok_or("TYPE")?, k);
            if !y.is_finite() {
                return Err("NONFINITE");
            }
            json!(y)
        }
        Value::Array(a) => Value::Array(a.into_iter().map(|x| scale_value(x, k, skip)).collect::<Result<_, _>>()?),
        Value::Object(o) => {
            let mut out = serde_json::Map::new();
            for (key, x) in o {
                let y = if skip.contains(&key.as_str()) { x } else { scale_value(x, k, skip)? };
                out.insert(key, y);
            }
            Value::Object(out)
        }
        other => other,
    })
}

/// The degree of the result in the matrix entries.
fn degree(op: &str, n: i32, args: &[Value]) -> Option<i32> {
    Some(match op {
        "mat.det" => n,
        "mat.inverse" | "mat.solve" | "linalg.solve" => -1,
        "mat.condition_inf" | "mat.rank" => 0,
        "mat.power" => args.get(1)?.as_i64()? as i32,
        "mat.adjugate" | "mat.minor" | "mat.cofactor" => n - 1,
        _ => 1, // lu (U), frobenius, mean, row_mean
    })
}

fn scaled_matrix(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    // A frozen result with null inside (an overflowed entry) is NONFINITE.
    let frozen = match engine_v14::execute(op, args) {
        Ok(r) if has_null(&r) => Err("NONFINITE"),
        other => other,
    };
    if frozen.as_ref().is_err_and(|e| !matches!(*e, "SINGULAR" | "DOMAIN" | "NONFINITE")) {
        return frozen;
    }
    let Some(a) = args.first().and_then(matrix) else { return frozen };
    let m = a.iter().flatten().fold(0.0f64, |m, x| m.max(x.abs()));
    if m == 0.0 || !m.is_finite() {
        return frozen;
    }
    let e = m.log2().floor() as i32 + 1;
    let n = a.len() as i32;
    let Some(d) = degree(op, n, args) else { return frozen };
    let mut scaled = args.to_vec();
    scaled[0] = json!(a.iter().map(|r| r.iter().map(|x| ldexp(*x, -e)).collect::<Vec<_>>()).collect::<Vec<_>>());
    let r = match engine_v14::execute(op, &scaled) {
        Ok(r) => r,
        // Scaled data cannot make a genuine error disappear; keep the frozen one.
        Err(_) => return frozen,
    };
    if has_null(&r) {
        return Err("NONFINITE");
    }
    let skip: &[&str] = if op == "mat.lu" { &["l", "p"] } else { &[] };
    let mut out = scale_value(r, d * e, skip)?;
    if op == "mat.lu" {
        // Exact zeros below the diagonal of U (rounding residue such as
        // 1.1e-16 was left there).
        if let Some(u) = out.get_mut("u").and_then(Value::as_array_mut) {
            for (i, row) in u.iter_mut().enumerate() {
                if let Some(row) = row.as_array_mut() {
                    for x in row.iter_mut().take(i) {
                        *x = json!(0.0);
                    }
                }
            }
        }
    }
    Ok(out)
}

/// Thin QR by classical Gram-Schmidt with one reorthogonalisation (CGS2),
/// on the scaled matrix: Q is orthogonal to working precision whatever the
/// condition (the frozen single pass lost 1e-4 of orthogonality on
/// Hilbert(10)); R has a positive diagonal and exact zeros below it, as
/// before. A column whose remainder is below 1e-14 of the largest column is
/// dependent: SINGULAR.
fn qr(args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute("mat.qr", args);
    if frozen.as_ref().is_err_and(|e| !matches!(*e, "SINGULAR" | "NONFINITE")) {
        return frozen;
    }
    let Some(a) = args.first().and_then(matrix) else { return frozen };
    let (rows, cols) = (a.len(), a[0].len());
    let m = a.iter().flatten().fold(0.0f64, |m, x| m.max(x.abs()));
    if m == 0.0 || !m.is_finite() {
        return frozen;
    }
    let e = m.log2().floor() as i32 + 1;
    let col = |j: usize| -> Vec<f64> { (0..rows).map(|i| ldexp(a[i][j], -e)).collect() };
    let norm = |v: &[f64]| v.iter().fold(0.0f64, |acc, x| acc.hypot(*x));
    let largest = (0..cols).map(|j| norm(&col(j))).fold(0.0f64, f64::max);
    let mut q: Vec<Vec<f64>> = Vec::with_capacity(cols);
    let mut r = vec![vec![0.0; cols]; cols];
    for j in 0..cols {
        let mut v = col(j);
        for _pass in 0..2 {
            for (i, qi) in q.iter().enumerate() {
                let c: f64 = qi.iter().zip(&v).map(|(x, y)| x * y).sum();
                r[i][j] += c;
                for (vk, qk) in v.iter_mut().zip(qi) {
                    *vk -= c * qk;
                }
            }
        }
        let nv = norm(&v);
        if nv <= 1e-14 * largest {
            return Err("SINGULAR");
        }
        r[j][j] = nv;
        q.push(v.iter().map(|x| x / nv).collect());
    }
    let qm: Vec<Vec<f64>> = (0..rows).map(|i| (0..cols).map(|j| q[j][i]).collect()).collect();
    let rm: Vec<Vec<f64>> = r.iter().map(|row| row.iter().map(|x| ldexp(*x, e)).collect()).collect();
    if rm.iter().flatten().any(|x| !x.is_finite()) {
        return Err("NONFINITE");
    }
    Ok(json!({"q": qm, "r": rm}))
}

/// Frame results that overflowed came back as null inside a success.
fn no_null(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    let r = engine_v14::execute(op, args)?;
    if has_null(&r) { Err("NONFINITE") } else { Ok(r) }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("routed")
    }

    #[test]
    fn small_matrices_are_not_singular() {
        // were 0, SINGULAR, SINGULAR, SINGULAR
        assert_eq!(run("mat.det", json!([[[1e-16]]])).unwrap(), json!(1e-16));
        assert_eq!(run("mat.inverse", json!([[[1e-16]]])).unwrap(), json!([[1e16]]));
        assert_eq!(run("mat.solve", json!([[[1e-16]], [1]])).unwrap(), json!([1e16]));
        assert_eq!(run("linalg.solve", json!([[[1e-20, 0], [0, 1e-20]], [1e-20, 1e-20]])).unwrap(), json!([1.0, 1.0]));
        assert_eq!(run("mat.rank", json!([[[1e-13]]])).unwrap(), json!(1));
        assert_eq!(run("mat.inverse", json!([[[1, 2], [2, 4]]])), Err("SINGULAR"));
        // ordinary matrices: the frozen result
        assert_eq!(run("mat.det", json!([[[1, 2], [3, 4]]])).unwrap(), engine_v14::execute("mat.det", &[json!([[1, 2], [3, 4]])]).unwrap());
    }

    #[test]
    fn lu_and_qr() {
        let lu = run("mat.lu", json!([[[49, 2], [1, 3]]])).unwrap();
        assert_eq!(lu["u"][1][0], json!(0.0));
        let qr = run("mat.qr", json!([[[1e200], [1e200]]])).unwrap(); // R was null
        assert!((qr["r"][0][0].as_f64().unwrap() / 1.4142135623730951e200 - 1.0).abs() < 1e-15);
        // Hilbert(10): Q orthogonal to working precision
        let h: Vec<Vec<f64>> = (0..10).map(|i| (0..10).map(|j| 1.0 / (i + j + 1) as f64).collect()).collect();
        let r = run("mat.qr", json!([h])).unwrap();
        let q: Vec<Vec<f64>> = r["q"].as_array().unwrap().iter().map(|row| row.as_array().unwrap().iter().map(|x| x.as_f64().unwrap()).collect()).collect();
        let mut worst = 0.0f64;
        for a in 0..10 {
            for b in 0..10 {
                let dot: f64 = (0..10).map(|k| q[k][a] * q[k][b]).sum();
                worst = worst.max((dot - if a == b { 1.0 } else { 0.0 }).abs());
            }
        }
        assert!(worst < 1e-14, "{worst}");
        assert_eq!(run("mat.qr", json!([[[1, 2], [2, 4]]])), Err("SINGULAR"));
    }
}
