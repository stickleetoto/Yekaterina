//! Theme v2.4.1: matrix exponential and 3D rotation helpers
//! (`docs/THEME_LINALG.md`).
//!
//! Conventions, stated once:
//! - quaternions are `[w, x, y, z]` (scalar first, Hamilton product), unit
//!   length; inputs are normalised, outputs have w >= 0;
//! - rotations are active and right-handed, angles in radians, matrices act
//!   on column vectors;
//! - Euler sequences follow scipy: lowercase (`"xyz"`) is extrinsic (fixed
//!   axes, R = Rz Ry Rx for "xyz"), uppercase (`"XYZ"`) intrinsic (moving
//!   axes, R = Rx Ry Rz); all 12 Tait-Bryan and proper sequences; at gimbal
//!   lock the third angle is 0, as scipy does.

use serde_json::{json, Value};

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "mat.expm" => expm(args),
        "rot.quat_to_matrix" => quat_to_matrix(args),
        "rot.matrix_to_quat" => matrix_to_quat(args),
        "rot.euler_to_matrix" => euler_to_matrix(args),
        "rot.matrix_to_euler" => matrix_to_euler(args),
        "rot.quat_multiply" => quat_multiply(args),
        _ => return None,
    };
    Some(result)
}

type M = Vec<Vec<f64>>;
type M3 = [[f64; 3]; 3];

fn num(v: &Value) -> Result<f64, &'static str> {
    let x = v.as_f64().ok_or("TYPE")?;
    if x.is_finite() { Ok(x) } else { Err("NONFINITE") }
}

fn matrix(v: &Value) -> Result<M, &'static str> {
    let rows = v.as_array().ok_or("TYPE")?;
    if rows.is_empty() {
        return Err("SHAPE");
    }
    let m: M = rows.iter().map(|r| r.as_array().ok_or("TYPE")?.iter().map(num).collect()).collect::<Result<_, _>>()?;
    if m.iter().any(|r| r.len() != m[0].len()) {
        return Err("SHAPE");
    }
    Ok(m)
}

fn finite_matrix(m: &[Vec<f64>]) -> Result<Value, &'static str> {
    if m.iter().flatten().all(|x| x.is_finite()) { Ok(json!(m)) } else { Err("NONFINITE") }
}

fn mul(a: &M, b: &M) -> M {
    let n = a.len();
    let p = b[0].len();
    let mut c = vec![vec![0.0; p]; n];
    for i in 0..n {
        for k in 0..b.len() {
            let aik = a[i][k];
            for j in 0..p {
                c[i][j] += aik * b[k][j];
            }
        }
    }
    c
}

// ---------------------------------------------------------------- expm

/// Solve A X = B by Gaussian elimination with partial pivoting.
fn solve(mut a: M, mut b: M) -> Result<M, &'static str> {
    let n = a.len();
    for c in 0..n {
        let p = (c..n).max_by(|&i, &j| a[i][c].abs().total_cmp(&a[j][c].abs())).expect("rows");
        if a[p][c] == 0.0 {
            return Err("SINGULAR");
        }
        a.swap(c, p);
        b.swap(c, p);
        for r in c + 1..n {
            let f = a[r][c] / a[c][c];
            if f != 0.0 {
                let (top, bottom) = a.split_at_mut(r);
                for (x, y) in bottom[0][c..n].iter_mut().zip(&top[c][c..n]) {
                    *x -= f * y;
                }
                let (btop, bbottom) = b.split_at_mut(r);
                for (x, y) in bbottom[0].iter_mut().zip(&btop[c]) {
                    *x -= f * y;
                }
            }
        }
    }
    for c in (0..n).rev() {
        for k in 0..b[0].len() {
            let mut s = b[c][k];
            for j in c + 1..n {
                s -= a[c][j] * b[j][k];
            }
            b[c][k] = s / a[c][c];
        }
    }
    Ok(b)
}

/// e^A by scaling and squaring with the [13/13] Pade approximant (Higham
/// 2005, as scipy.linalg.expm): A is halved s times until its 1-norm is at
/// most theta_13 = 5.37, r13(A / 2^s) is formed, then squared s times.
fn expm(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 1 {
        return Err("ARG");
    }
    let a = matrix(&args[0])?;
    let n = a.len();
    if n != a[0].len() {
        return Err("SHAPE");
    }
    if n > 64 {
        return Err("LIMIT");
    }
    const B: [f64; 14] = [
        64764752532480000.0, 32382376266240000.0, 7771770303897600.0, 1187353796428800.0, 129060195264000.0,
        10559470521600.0, 670442572800.0, 33522128640.0, 1323241920.0, 40840800.0, 960960.0, 16380.0, 182.0, 1.0,
    ];
    const THETA13: f64 = 5.371920351148152;
    let norm1 = (0..n).map(|j| (0..n).map(|i| a[i][j].abs()).sum::<f64>()).fold(0.0, f64::max);
    let s = if norm1 > THETA13 { (norm1 / THETA13).log2().ceil() as i32 } else { 0 };
    if s > 1100 {
        return Err("NONFINITE");
    }
    let scale = 2f64.powi(-s);
    let a: M = a.iter().map(|r| r.iter().map(|x| x * scale).collect()).collect();
    let id: M = (0..n).map(|i| (0..n).map(|j| if i == j { 1.0 } else { 0.0 }).collect()).collect();
    let a2 = mul(&a, &a);
    let a4 = mul(&a2, &a2);
    let a6 = mul(&a2, &a4);
    let lin = |terms: &[(f64, &M)]| -> M {
        (0..n).map(|i| (0..n).map(|j| terms.iter().map(|(c, m)| c * m[i][j]).sum()).collect()).collect()
    };
    let u_inner = lin(&[(B[13], &a6), (B[11], &a4), (B[9], &a2)]);
    let u_tail = lin(&[(B[7], &a6), (B[5], &a4), (B[3], &a2), (B[1], &id)]);
    let u_sum = mul(&a6, &u_inner);
    let u_full: M = (0..n).map(|i| (0..n).map(|j| u_sum[i][j] + u_tail[i][j]).collect()).collect();
    let u = mul(&a, &u_full);
    let v_inner = lin(&[(B[12], &a6), (B[10], &a4), (B[8], &a2)]);
    let v_tail = lin(&[(B[6], &a6), (B[4], &a4), (B[2], &a2), (B[0], &id)]);
    let v_sum = mul(&a6, &v_inner);
    let v: M = (0..n).map(|i| (0..n).map(|j| v_sum[i][j] + v_tail[i][j]).collect()).collect();
    let p: M = (0..n).map(|i| (0..n).map(|j| v[i][j] + u[i][j]).collect()).collect();
    let q: M = (0..n).map(|i| (0..n).map(|j| v[i][j] - u[i][j]).collect()).collect();
    let mut r = solve(q, p)?;
    for _ in 0..s {
        r = mul(&r, &r);
        if r.iter().flatten().any(|x| !x.is_finite()) {
            return Err("NONFINITE");
        }
    }
    finite_matrix(&r)
}

// ---------------------------------------------------------------- rotations

fn quat(v: &Value) -> Result<[f64; 4], &'static str> {
    let q = v.as_array().ok_or("TYPE")?;
    if q.len() != 4 {
        return Err("SHAPE");
    }
    let q = [num(&q[0])?, num(&q[1])?, num(&q[2])?, num(&q[3])?];
    let m = q.iter().fold(0.0f64, |m, x| m.max(x.abs()));
    if m == 0.0 {
        return Err("DOMAIN");
    }
    let s: Vec<f64> = q.iter().map(|x| x / m).collect();
    let n = s.iter().map(|x| x * x).sum::<f64>().sqrt();
    Ok([s[0] / n, s[1] / n, s[2] / n, s[3] / n])
}

fn to_matrix(q: [f64; 4]) -> M3 {
    let [w, x, y, z] = q;
    [
        [1.0 - 2.0 * (y * y + z * z), 2.0 * (x * y - z * w), 2.0 * (x * z + y * w)],
        [2.0 * (x * y + z * w), 1.0 - 2.0 * (x * x + z * z), 2.0 * (y * z - x * w)],
        [2.0 * (x * z - y * w), 2.0 * (y * z + x * w), 1.0 - 2.0 * (x * x + y * y)],
    ]
}

fn canonical(q: [f64; 4]) -> [f64; 4] {
    if q[0] < 0.0 || (q[0] == 0.0 && (q[1], q[2], q[3]) < (0.0, 0.0, 0.0)) { [-q[0], -q[1], -q[2], -q[3]] } else { q }
}

/// Shepperd's method: the largest of w, x, y, z is taken from the diagonal,
/// the others from off-diagonal sums, so no square root of a small number.
fn from_matrix(r: &M3) -> [f64; 4] {
    let tr = r[0][0] + r[1][1] + r[2][2];
    let q = if tr >= r[0][0].max(r[1][1]).max(r[2][2]) {
        let s = 2.0 * (1.0 + tr).sqrt();
        [0.25 * s, (r[2][1] - r[1][2]) / s, (r[0][2] - r[2][0]) / s, (r[1][0] - r[0][1]) / s]
    } else if r[0][0] >= r[1][1] && r[0][0] >= r[2][2] {
        let s = 2.0 * (1.0 + r[0][0] - r[1][1] - r[2][2]).sqrt();
        [(r[2][1] - r[1][2]) / s, 0.25 * s, (r[0][1] + r[1][0]) / s, (r[0][2] + r[2][0]) / s]
    } else if r[1][1] >= r[2][2] {
        let s = 2.0 * (1.0 + r[1][1] - r[0][0] - r[2][2]).sqrt();
        [(r[0][2] - r[2][0]) / s, (r[0][1] + r[1][0]) / s, 0.25 * s, (r[1][2] + r[2][1]) / s]
    } else {
        let s = 2.0 * (1.0 + r[2][2] - r[0][0] - r[1][1]).sqrt();
        [(r[1][0] - r[0][1]) / s, (r[0][2] + r[2][0]) / s, (r[1][2] + r[2][1]) / s, 0.25 * s]
    };
    let n = q.iter().map(|x| x * x).sum::<f64>().sqrt();
    canonical([q[0] / n, q[1] / n, q[2] / n, q[3] / n])
}

/// A 3x3 rotation: orthonormal columns and det +1, each to 1e-8 (as the
/// frame operations check).
fn rotation(v: &Value) -> Result<M3, &'static str> {
    let m = matrix(v)?;
    if m.len() != 3 || m[0].len() != 3 {
        return Err("SHAPE");
    }
    let r: M3 = [[m[0][0], m[0][1], m[0][2]], [m[1][0], m[1][1], m[1][2]], [m[2][0], m[2][1], m[2][2]]];
    for i in 0..3 {
        for j in 0..3 {
            let d: f64 = (0..3).map(|k| r[k][i] * r[k][j]).sum();
            if (d - if i == j { 1.0 } else { 0.0 }).abs() > 1e-8 {
                return Err("DOMAIN");
            }
        }
    }
    let det = r[0][0] * (r[1][1] * r[2][2] - r[1][2] * r[2][1]) - r[0][1] * (r[1][0] * r[2][2] - r[1][2] * r[2][0])
        + r[0][2] * (r[1][0] * r[2][1] - r[1][1] * r[2][0]);
    if (det - 1.0).abs() > 1e-8 {
        return Err("DOMAIN");
    }
    Ok(r)
}

fn quat_to_matrix(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 1 {
        return Err("ARG");
    }
    Ok(json!(to_matrix(quat(&args[0])?)))
}

fn matrix_to_quat(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 1 {
        return Err("ARG");
    }
    Ok(json!(from_matrix(&rotation(&args[0])?)))
}

fn hamilton(a: [f64; 4], b: [f64; 4]) -> [f64; 4] {
    [
        a[0] * b[0] - a[1] * b[1] - a[2] * b[2] - a[3] * b[3],
        a[0] * b[1] + a[1] * b[0] + a[2] * b[3] - a[3] * b[2],
        a[0] * b[2] - a[1] * b[3] + a[2] * b[0] + a[3] * b[1],
        a[0] * b[3] + a[1] * b[2] - a[2] * b[1] + a[3] * b[0],
    ]
}

/// q1 q2: the rotation q2 followed by q1 (Hamilton product).
fn quat_multiply(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 2 {
        return Err("ARG");
    }
    Ok(json!(hamilton(quat(&args[0])?, quat(&args[1])?)))
}

fn sequence(v: &Value) -> Result<(Vec<usize>, bool), &'static str> {
    let s = v.as_str().ok_or("TYPE")?;
    let extrinsic = s.chars().all(|c| matches!(c, 'x' | 'y' | 'z'));
    let intrinsic = s.chars().all(|c| matches!(c, 'X' | 'Y' | 'Z'));
    if s.len() != 3 || !(extrinsic || intrinsic) {
        return Err("DOMAIN");
    }
    let axes: Vec<usize> = s.to_ascii_lowercase().bytes().map(|b| (b - b'x') as usize).collect();
    if axes[0] == axes[1] || axes[1] == axes[2] {
        return Err("DOMAIN");
    }
    Ok((axes, extrinsic))
}

fn axis_quat(axis: usize, angle: f64) -> [f64; 4] {
    let (s, c) = (0.5 * angle).sin_cos();
    let mut q = [c, 0.0, 0.0, 0.0];
    q[1 + axis] = s;
    q
}

/// (angles [a, b, c], sequence) -> 3x3 matrix.
fn euler_to_matrix(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 2 {
        return Err("ARG");
    }
    let ang = args[0].as_array().ok_or("TYPE")?;
    if ang.len() != 3 {
        return Err("SHAPE");
    }
    let a = [num(&ang[0])?, num(&ang[1])?, num(&ang[2])?];
    let (axes, extrinsic) = sequence(&args[1])?;
    let qs: Vec<[f64; 4]> = (0..3).map(|i| axis_quat(axes[i], a[i])).collect();
    // extrinsic: first rotation applied first, about fixed axes: q3 q2 q1;
    // intrinsic: q1 q2 q3.
    let q = if extrinsic { hamilton(qs[2], hamilton(qs[1], qs[0])) } else { hamilton(qs[0], hamilton(qs[1], qs[2])) };
    Ok(json!(to_matrix(q)))
}

/// Bernardes & Viollet (2022), "Quaternion to Euler angles conversion", as
/// scipy's Rotation.as_euler: angles in [-pi, pi], the middle one in [0, pi]
/// (proper) or [-pi/2, pi/2] (Tait-Bryan).
fn matrix_to_euler(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 2 {
        return Err("ARG");
    }
    let r = rotation(&args[0])?;
    let (mut axes, extrinsic) = sequence(&args[1])?;
    let q = from_matrix(&r);
    // the algorithm is for extrinsic sequences: an intrinsic one is the
    // reversed extrinsic sequence with reversed angles
    if !extrinsic {
        axes.reverse();
    }
    let (i, j) = (axes[0], axes[1]);
    let proper = axes[0] == axes[2];
    let k = if proper { 3 - i - j } else { axes[2] };
    let sign = ((i as i64 - j as i64) * (j as i64 - k as i64) * (k as i64 - i as i64) / 2) as f64;
    // quaternion as [x, y, z, w]
    let qv = [q[1], q[2], q[3], q[0]];
    let (a, b, c, d) = if proper {
        (qv[3], qv[i], qv[j], qv[k] * sign)
    } else {
        (qv[3] - qv[j], qv[i] + qv[k] * sign, qv[j] + qv[3], qv[k] * sign - qv[i])
    };
    let pi = std::f64::consts::PI;
    let mut ang = [0.0f64; 3];
    ang[1] = 2.0 * c.hypot(d).atan2(a.hypot(b));
    let eps = 1e-7;
    let case1 = ang[1].abs() <= eps;
    let case2 = (ang[1] - pi).abs() <= eps;
    let half_sum = b.atan2(a);
    let half_diff = d.atan2(c);
    if !(case1 || case2) {
        ang[0] = half_sum - half_diff;
        ang[2] = half_sum + half_diff;
    } else if extrinsic {
        // gimbal lock: the third angle of the sequence is 0 (scipy's rule)
        ang[2] = 0.0;
        ang[0] = if case1 { 2.0 * half_sum } else { -2.0 * half_diff };
    } else {
        // intrinsic: angles are reversed below, so the 0 goes first here
        ang[0] = 0.0;
        ang[2] = if case1 { 2.0 * half_sum } else { 2.0 * half_diff };
    }
    if !proper {
        ang[2] *= sign;
        ang[1] -= pi / 2.0;
    }
    if !extrinsic {
        ang.swap(0, 2);
    }
    for x in ang.iter_mut() {
        if *x < -pi {
            *x += 2.0 * pi;
        } else if *x > pi {
            *x -= 2.0 * pi;
        }
    }
    Ok(json!(ang))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("routed")
    }

    #[test]
    fn exponential() {
        // e^0 = I; e^[[0, -t], [t, 0]] is the rotation by t
        assert_eq!(run("mat.expm", json!([[[0, 0], [0, 0]]])).unwrap(), json!([[1.0, 0.0], [0.0, 1.0]]));
        let r = run("mat.expm", json!([[[0, -1], [1, 0]]])).unwrap();
        assert!((r[0][0].as_f64().unwrap() - 1f64.cos()).abs() < 1e-15);
        assert!((r[1][0].as_f64().unwrap() - 1f64.sin()).abs() < 1e-15);
        // diagonal: e^d
        let r = run("mat.expm", json!([[[10, 0], [0, -3]]])).unwrap();
        assert!((r[0][0].as_f64().unwrap() / 10f64.exp() - 1.0).abs() < 1e-14);
    }

    #[test]
    fn quaternions_and_matrices() {
        let q = json!([0.9238795325112867, 0.0, 0.0, 0.3826834323650898]); // 45 deg about z
        let r = run("rot.quat_to_matrix", json!([q])).unwrap();
        assert!((r[0][1].as_f64().unwrap() + std::f64::consts::FRAC_1_SQRT_2).abs() < 1e-15);
        let back = run("rot.matrix_to_quat", json!([r])).unwrap();
        assert!((back[3].as_f64().unwrap() - 0.3826834323650898).abs() < 1e-15);
        assert_eq!(run("rot.quat_to_matrix", json!([[0, 0, 0, 0]])), Err("DOMAIN"));
        assert_eq!(run("rot.matrix_to_quat", json!([[[1, 0, 0], [0, 1, 0], [0, 0, -1]]])), Err("DOMAIN"));
    }
}
