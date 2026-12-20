# Theme v2.4: Linear algebra and vectors

> 2026-12-20. Families `mat`, `linalg`, `vec`, `frame`. Reference files:
> `verify/themes/linalg_*.py`. Fixes: `src/fixes_linalg_v2.rs` and, in place,
> `src/deep_linalg.rs`, `src/vector.rs`, `src/frame.rs`, `src/matrix.rs`,
> `src/advanced_matrix.rs` (integrity file regenerated).

## Coverage

Every visible operation of the four families is value-checked: `mat` 48/48,
`linalg` 21/21, `vec` 22/22, `frame` 20/20.

| File | Value cases | Error cases | Properties | Reference |
|---|---|---|---|---|
| `linalg_matrix.py` (mat) | 254 | 352 | 12 | exact Fractions, scipy LU, numpy QR / Cholesky; tolerances 2n eps cond |
| `linalg_solvers.py` (linalg, vec) | 199 | 90 | 7 | mpmath at 60 digits, numpy lstsq / pinv; tolerances 8n eps cond |
| `linalg_frames.py` (frame) | 96 | 72 | 8 | scipy Rotation, exact right angles, mpmath |
| `linalg_fixes.py` | 44 | 10 | 2 | the defects below, as cases |

## Conventions (recorded by the reference files)

- **LU**: partial pivoting on the largest |entry| (first on ties, as LAPACK);
  `p` satisfies A[p] = L U; L unit lower; U has exact zeros below the diagonal.
- **QR**: thin, R with a positive diagonal; rows >= columns.
- **Cholesky**: symmetric to 1e-10 absolute, positive pivots.
- **Singular**: since v2.4 every pivot threshold is relative (the matrix is
  scaled to max |a| in [1/2, 1) first); `linalg.solve` additionally refuses a
  pivot below 64 n eps |A| (Hilbert(11) and beyond).
- **SVD**: `s` has as many entries as A has columns; `rank`, `pinv`,
  `nullity` drop singular values below tol * s_max (default 1e-10).
- **Eigen (Jacobi)**: values descending, vectors as columns with arbitrary
  sign; stops when the largest off-diagonal is below tol * min(max |a|, 1).
- **Frames**: tagged values `{"f", "t": "v"|"p", "v"}`; a transform
  `{"from", "to", "r", "p"}` is the pose of `from` in `to` (x_to = R x_from +
  p); rotations in radians, right-handed, active; `compose(T_ab, T_bc)`
  applies T_ab first; rigid transforms are checked to 1e-8, never
  orthonormalised.

## Defects found and fixed (62)

**SVD from the normal equations.** The singular value decomposition used the
eigenvalues of A^T A, squaring the condition number: Hilbert(6) lost its two
smallest singular values, the singular [[1,2,3],[4,5,6],[7,8,9]] had rank 3,
nullity 0, condition number 1.3e8 and a wrong pseudoinverse, and the
pseudoinverse of a wide matrix had entries of 1e4. It is now a one-sided
Jacobi SVD on A itself; rank, nullity, pinv, condition number, least squares,
spectral norm and PCA follow. Hilbert(8)'s condition number was 1.30e7 for
1.53e10; it is now within eps * cond.

**Absolute thresholds.** det, inverse, solve, lu, qr, condition_inf, power,
adjugate, minor, cofactor and rank treated small but well-conditioned
matrices (1e-16 I) as singular or zero, and rank(1e6 [[1..9]]) was 3. The
matrix is now scaled by an exact power of two before the frozen routine,
which leaves every threshold-independent result bit-for-bit unchanged; a
determinant is 0 only for an exactly zero pivot, as in numpy. Jacobi stopped
on an absolute off-diagonal (a 1e-12-scale matrix was never rotated);
project, rayleigh_quotient and reconstruction_error had absolute floors.

**Overflow, underflow, null.** Vector norms, distances, cosine, normalize
(gave [0, 0] at 1e200), projections, reflections, Minkowski distances and
frame distances are scaled; the angle between vectors uses Kahan's
2 atan2(|u - v|, |u + v|) (angle([1,0],[1,1e-8]) was 0); vec.sum is
compensated; lerp is exact at its endpoints. Results that overflowed inside
lu, qr, cross3 and eight frame operations came back as null; they are
NONFINITE.

**Accuracy.** QR is classical Gram-Schmidt with one reorthogonalisation:
Q^T Q = I to 1e-14 on Hilbert(10) (was 1.8e-4). The eigenvalues of
[[2,1],[1,2]] are 3 and 1 exactly (were 3.000000000000001), from the stable
rotation update. power_iteration tries further start vectors when A maps the
first to zero.

## Known limits

- Graded matrices such as diag(1e100, 1e-100): one power-of-two scale cannot
  bring both entries near 1, so the frozen relative-to-scale pivot test still
  calls them singular.
- condition_number is accurate to about eps * cond (the singular values come
  from f64 arithmetic on A); numpy agrees to the same order.

## Discovery

36 held-out requests written before the theme
(`full_audit/discovery_v24_linalg_holdout.json`): top-1 72.2 %, top-5 86.1 %
(sentences 66.7 %, keywords 100 %). Gated at this level.

## v2.4.1: matrix exponential and rotations (6 operations)

- `mat.expm(A)`: scaling and squaring with the [13/13] Pade approximant
  (Higham 2005, as scipy.linalg.expm); matches mpmath at 50 digits to 1e-13.
- `rot.quat_to_matrix(q)`, `rot.matrix_to_quat(R)`, `rot.quat_multiply(q1,
  q2)`: quaternions are `[w, x, y, z]` (scalar first; scipy uses scalar last),
  normalised on input, w >= 0 on output; q1 q2 is q2 followed by q1.
- `rot.euler_to_matrix(angles, seq)`, `rot.matrix_to_euler(R, seq)`: radians,
  active rotations; `seq` as scipy: lowercase extrinsic (`"xyz"`: R = Rz Ry
  Rx), uppercase intrinsic (`"XYZ"`: R = Rx Ry Rz), all 12 axis orders; at
  gimbal lock the third angle is 0 (scipy's rule). Matrices must be rotations
  (orthonormal, det +1, to 1e-8).

Reference file `verify/themes/linalg_rotations.py`: all 24 sequences against
scipy's Rotation, gimbal lock for each, expm against mpmath and scipy.
Held-out discovery (`full_audit/discovery_v241_holdout.json`, 10 requests):
top-1 50.0 %, top-5 80.0 %; gated.
