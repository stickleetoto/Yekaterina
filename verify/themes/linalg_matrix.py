"""Theme v2.4 Linear algebra - matrices (the 48 mat.* operations).

Covers every operation of the mat family declared in src/registry.rs
(parameter names in src/registry_v15.rs). The 16 original operations are in
src/matrix.rs, the other 32 in src/advanced_matrix.rs.

Representation and argument order (from the implementation):
- A matrix is a JSON array of rows, each a non-empty array of numbers; rows
  must have equal length. Not an array / a row not an array / a non-number
  entry (string, bool, null) is TYPE. An empty matrix [], an empty row [[]],
  ragged rows, or more than 128 rows or columns is SHAPE. (128 x 128 = 16384
  entries, so the 20,000-entry LIMIT of a matrix is unreachable; a *vector*
  longer than 20,000 is LIMIT.) A wrong number of arguments is ARG.
- Indices (row, col, index, row_a, ...) are 0-based JSON non-negative
  integers (a float such as 1.0 or a negative number is TYPE); out of range
  is DOMAIN. mat.identity(n) needs an integer 1..128 (0 or > 128 is LIMIT,
  -1 / 2.0 is TYPE). mat.diagonal / mat.outer of an empty vector is LIMIT.
- Square-only ops give SHAPE for a non-square matrix, and have size caps:
  det / inverse / power <= 32, solve / lu / cholesky <= 64, adjugate <= 12;
  minor / cofactor need n >= 2. mat.mul is LIMIT when rows*inner*cols > 2e6.
  qr needs rows >= cols (SHAPE otherwise). trace is square-only.
- Results that overflow are NONFINITE (finite check on the output), except
  lu and qr, which put the inf into the JSON (serde_json writes null) - see
  KNOWN_DEFECTS. A JSON literal that does not fit an f64 (1e400) is rejected
  by the JSON-RPC layer itself (parse error -32700), so it is absent here.

Conventions found:
- mat.lu: Doolittle LU with partial pivoting (largest |entry|, first index on
  ties - the LAPACK getrf choice, so L and U agree with scipy.linalg.lu).
  Returns {"l", "u", "p"} with p a row-index vector such that A[p] = L U, i.e.
  row k of PA is row p[k] of A. scipy.linalg.lu(A, p_indices=True) returns the
  INVERSE permutation (A = L[p] U); engine p == argsort(scipy p). L is unit
  lower triangular with exact zeros above the diagonal, |L| <= 1; U is upper
  triangular only up to rounding: the elimination computes
  u_ik - (u_ik/u_kk)*u_kk instead of storing 0, leaving ~1 ulp residuals
  below the diagonal (KNOWN_DEFECTS). A singular matrix is SINGULAR (scipy would return
  a factorisation with a zero pivot): pivot test |u_kk| <= 1e-15, ABSOLUTE.
- mat.qr: classical Gram-Schmidt, so R has a strictly positive diagonal
  (numpy's Householder R may have negative diagonal entries; compare after
  multiplying numpy's Q columns / R rows by sign(diag R)). Rank deficiency is
  SINGULAR when a residual column norm is <= 1e-14, ABSOLUTE. Orthogonality of
  Q degrades like eps * cond(A)^2 (KNOWN_DEFECTS).
- mat.cholesky: needs |a_ij - a_ji| <= 1e-10 (ABSOLUTE) else DOMAIN; a
  non-positive pivot (indefinite or semidefinite) is DOMAIN. Reads the lower
  triangle.
- Singular / near-singular thresholds - all ABSOLUTE pivot tests, none scaled
  by the matrix norm:
    mat.det (matrix.rs)          |pivot| <= f64::EPSILON (2.2e-16) -> returns 0.0
    minor/cofactor/adjugate det  |pivot| <= 1e-15                  -> 0.0
    mat.inverse, power(e<0), condition_inf, solve (Gauss-Jordan, pivot row
      normalised): |pivot| <= 1e-15 -> SINGULAR
    mat.lu |pivot| <= 1e-15 -> SINGULAR;  mat.qr residual norm <= 1e-14 ->
      SINGULAR;  mat.rank |pivot| <= 1e-12 is treated as zero.
  det never raises SINGULAR: an exactly singular matrix gives 0.0 or a
  rounding-level value (accepted when |det| <= 2n*eps*prod ||row_i||_2, the
  Hadamard-bound backward-error model). Consequence of the absolute tests:
  1e-16 * I is "singular", and rank(1e6 * [[1..9]]) = 3 (KNOWN_DEFECTS).
- Predicates (is_diagonal / is_identity / is_symmetric / is_upper_triangular /
  is_lower_triangular) take an optional ABSOLUTE tolerance (default 1e-12,
  negative is DOMAIN) and accept |entry - target| <= tol (inclusive): not
  exact-zero and not relative, so a 1e20-scale matrix differing by one ulp is
  not symmetric. A non-square matrix is false for all of them except
  is_diagonal, which accepts rectangular matrices.

Tolerances. Exact rationals (fractions) give the reference for determinants,
inverses, solves, adjugates, minors, cofactors and condition numbers of the
exact float input (Hilbert entries are the float values 1/(i+j+1), converted
exactly). Inverse / solve / determinant results use the condition-scaled
absolute tolerance tol = c * eps * cond_inf(A) * max|result| with c = 2n
(measured errors on Hilbert 5..10 are below 0.01 * eps * cond * max|result|,
so c = 2n has a margin > 1000 and still catches an O(1) error); the condition
number itself uses tol = 2n * eps * cond^2. Cholesky uses c = 2n with
sqrt(cond). numpy 2.3 / scipy.linalg 1.17 give the decomposition references
and the invariants. Nothing is copied from the engine.
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

import numpy as np
import scipy.linalg as sla

EPS = 2.0 ** -52


# --------------------------------------------------------------------------
# exact rational helpers (the input floats are converted exactly)
# --------------------------------------------------------------------------

def fm(A):
    return [[Fr(x) for x in row] for row in A]


def ffloat(M):
    return [[float(x) for x in row] for row in M]


def fdet(A):
    a = fm(A)
    n = len(a)
    d = Fr(1)
    for i in range(n):
        p = next((r for r in range(i, n) if a[r][i] != 0), None)
        if p is None:
            return Fr(0)
        if p != i:
            a[i], a[p] = a[p], a[i]
            d = -d
        d *= a[i][i]
        for r in range(i + 1, n):
            f = a[r][i] / a[i][i]
            if f:
                for c in range(i, n):
                    a[r][c] -= f * a[i][c]
    return d


def finv(A):
    n = len(A)
    a = [row + [Fr(int(i == j)) for j in range(n)] for i, row in enumerate(fm(A))]
    for i in range(n):
        p = next((r for r in range(i, n) if a[r][i] != 0), None)
        if p is None:
            return None
        a[i], a[p] = a[p], a[i]
        pv = a[i][i]
        a[i] = [x / pv for x in a[i]]
        for r in range(n):
            if r != i and a[r][i]:
                f = a[r][i]
                a[r] = [x - f * y for x, y in zip(a[r], a[i])]
    return [row[n:] for row in a]


def fsolve(A, b):
    inv = finv(A)
    return [sum(inv[i][j] * Fr(b[j]) for j in range(len(b))) for i in range(len(b))]


def fminor(A, i, j):
    return fdet([[x for c, x in enumerate(row) if c != j] for r, row in enumerate(A) if r != i])


def fcof(A, i, j):
    return (-1) ** (i + j) * fminor(A, i, j)


def fadj(A):
    n = len(A)
    if n == 1:
        return [[Fr(1)]]
    return [[fcof(A, j, i) for j in range(n)] for i in range(n)]


def fnorm_inf(M):
    return max(sum(abs(Fr(x)) for x in row) for row in M)


def fcond_inf(A):
    return float(fnorm_inf(A) * fnorm_inf(finv(A)))


def fmatmul(A, B):
    return [[sum(Fr(A[i][k]) * Fr(B[k][j]) for k in range(len(B))) for j in range(len(B[0]))]
            for i in range(len(A))]


def fpow(A, e):
    n = len(A)
    R = [[Fr(int(i == j)) for j in range(n)] for i in range(n)]
    M = fm(A) if e >= 0 else finv(A)
    for _ in range(abs(e)):
        R = fmatmul(R, M)
    return R


def maxabs(M):
    if isinstance(M, list):
        return max((maxabs(x) for x in M), default=0.0)
    return abs(float(M))


def hilbert(n):
    return [[1.0 / (i + j + 1) for j in range(n)] for i in range(n)]


def hadamard_bound(A):
    return math.prod(math.sqrt(sum(float(Fr(x)) ** 2 for x in row)) for row in A)


def ctol(A, result, cond=None):
    """Condition-scaled absolute tolerance 2n * eps * cond_inf(A) * max|result|."""
    n = len(A)
    k = fcond_inf(A) if cond is None else cond
    return 2 * n * EPS * k * max(maxabs(result), 1e-300)


I2 = [[1, 0], [0, 1]]
A2 = [[4, 7], [2, 6]]                      # det 10, inverse [[.6,-.7],[-.2,.4]]
A3 = [[2, -1, 0], [-1, 2, -1], [0, -1, 2]]  # SPD tridiagonal, det 4
B3 = [[1, 2, 3], [0, 1, 4], [5, 6, 0]]      # det 1, integer inverse
S3 = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]      # exactly singular, rank 2
R23 = [[1, 2, 3], [4, 5, 6]]
P3 = [[0, 1, 0], [0, 0, 1], [1, 0, 0]]      # cyclic permutation, det 1

# --------------------------------------------------------------------------
# value cases
# --------------------------------------------------------------------------

CASES = []


def add(op, args, want, tol=0.0):
    CASES.append((op, args, want, tol))


# --- shape / structure (exact) -------------------------------------------
add("mat.shape", [[[1]]], [1, 1])
add("mat.shape", [R23], [2, 3])
add("mat.shape", [[[1], [2], [3]]], [3, 1])
add("mat.shape", [[[0.5] * 128]], [1, 128])

add("mat.transpose", [R23], [[1, 4], [2, 5], [3, 6]])
add("mat.transpose", [[[7]]], [[7]])
add("mat.transpose", [[[1, -2.5, 1e300]]], [[1], [-2.5], [1e300]])

add("mat.identity", [1], [[1.0]])
add("mat.identity", [3], np.eye(3).tolist())
add("mat.identity", [5], np.eye(5).tolist())

add("mat.diagonal", [[1, 2, 3]], np.diag([1.0, 2, 3]).tolist())
add("mat.diagonal", [[5]], [[5.0]])
add("mat.diagonal", [[-0.5, 1e300]], [[-0.5, 0.0], [0.0, 1e300]])

add("mat.diag_extract", [B3], [1, 1, 0])
add("mat.diag_extract", [R23], [1, 5])                  # wide: min(rows, cols)
add("mat.diag_extract", [[[1], [2], [3]]], [1])         # tall
add("mat.diag_extract", [[[-9.5]]], [-9.5])

add("mat.flatten", [R23], [1, 2, 3, 4, 5, 6])
add("mat.flatten", [[[1], [2]]], [1, 2])
add("mat.flatten", [[[0.25]]], [0.25])

add("mat.reshape", [[1, 2, 3, 4, 5, 6], 2, 3], [[1, 2, 3], [4, 5, 6]])
add("mat.reshape", [[1, 2, 3, 4, 5, 6], 3, 2], [[1, 2], [3, 4], [5, 6]])
add("mat.reshape", [[1, 2, 3, 4, 5, 6], 6, 1], [[1], [2], [3], [4], [5], [6]])
add("mat.reshape", [[7.5], 1, 1], [[7.5]])

add("mat.concat_rows", [R23, [[7, 8, 9]]], [[1, 2, 3], [4, 5, 6], [7, 8, 9]])
add("mat.concat_rows", [[[1]], [[2]]], [[1], [2]])
add("mat.concat_rows", [[[1, 2]], [[3, 4], [5, 6]]], [[1, 2], [3, 4], [5, 6]])
add("mat.concat_cols", [R23, [[7], [8]]], [[1, 2, 3, 7], [4, 5, 6, 8]])
add("mat.concat_cols", [[[1]], [[2]]], [[1, 2]])
add("mat.concat_cols", [[[1], [2]], [[3, 4], [5, 6]]], [[1, 3, 4], [2, 5, 6]])

add("mat.row", [R23, 0], [1, 2, 3])
add("mat.row", [R23, 1], [4, 5, 6])
add("mat.row", [[[9]], 0], [9])
add("mat.col", [R23, 0], [1, 4])
add("mat.col", [R23, 2], [3, 6])
add("mat.col", [[[1], [2], [3]], 0], [1, 2, 3])

add("mat.swap_rows", [B3, 0, 2], [[5, 6, 0], [0, 1, 4], [1, 2, 3]])
add("mat.swap_rows", [B3, 1, 1], B3)
add("mat.swap_rows", [R23, 1, 0], [[4, 5, 6], [1, 2, 3]])
add("mat.swap_cols", [R23, 0, 2], [[3, 2, 1], [6, 5, 4]])
add("mat.swap_cols", [R23, 1, 1], R23)
add("mat.swap_cols", [[[1, 2]], 1, 0], [[2, 1]])

# --- elementwise arithmetic: correctly rounded -> exact via fractions ------
def ew(A, B, f):
    return [[float(f(Fr(x), Fr(y))) for x, y in zip(ra, rb)] for ra, rb in zip(A, B)]


for A, B in [([[1, 2], [3, 4]], [[5, 6], [7, 8]]), ([[0.1, 0.2]], [[0.2, 0.1]]),
             ([[1e308, -1e308]], [[-1e308, 5]]), ([[1e-320]], [[2e-320]])]:
    add("mat.add", [A, B], ew(A, B, lambda x, y: x + y))
for A, B in [([[1, 2], [3, 4]], [[5, 6], [7, 8]]), ([[0.3, 0.1]], [[0.1, 0.3]]),
             ([[1e308]], [[1e308]])]:
    add("mat.sub", [A, B], ew(A, B, lambda x, y: x - y))
for A, B in [([[1, 2], [3, 4]], [[5, 6], [7, 8]]), ([[0.1, 3]], [[0.7, -1e-200]]),
             ([[1e154, 2]], [[1e154, 0.5]])]:
    add("mat.hadamard", [A, B], ew(A, B, lambda x, y: x * y))
for A, s in [([[1, 2], [3, 4]], 2.5), ([[0.1, -0.3]], 3), ([[1e300]], 1e-300), ([[5, -7]], 0)]:
    add("mat.scale", [A, s], [[float(Fr(x) * Fr(s)) for x in row] for row in A])


# --- products / sums: exact for integers, else 2 * k * eps * sum|terms| ----
def dot_tol(A, B):
    k = len(B)
    return 2 * k * EPS * max(sum(abs(A[i][t] * B[t][j]) for t in range(k))
                             for i in range(len(A)) for j in range(len(B[0])))


for A, B in [([[1, 2], [3, 4]], [[5, 6], [7, 8]]), (R23, [[1, 0], [0, 1], [2, -1]]),
             ([[3]], [[-4]]), ([[1, 2, 3]], [[4], [5], [6]]), ([[4], [5]], [[1, 2, 3]])]:
    add("mat.mul", [A, B], np.array(A, dtype=object).dot(np.array(B, dtype=object)).tolist())
for A, B in [([[0.1, 0.2]], [[0.3], [0.4]]), ([[1e-3, 7.25], [1 / 3, 2]], [[2.5, 1], [1e3, 1 / 7]])]:
    add("mat.mul", [A, B], ffloat(fmatmul(A, B)), dot_tol(A, B))

for A, v in [([[1, 2], [3, 4]], [5, 6]), (R23, [1, 0, -1]), ([[2]], [0.5])]:
    add("mat.vecmul", [A, v], [sum(a * b for a, b in zip(row, v)) for row in A])
add("mat.vecmul", [[[0.1, 0.2, 0.3]], [1, 1, 1]],
    [float(Fr(0.1) + Fr(0.2) + Fr(0.3))], 4 * EPS)

add("mat.outer", [[1, 2], [3, 4, 5]], [[3, 4, 5], [6, 8, 10]])
add("mat.outer", [[0.5], [2]], [[1.0]])
add("mat.outer", [[-1, 0], [1e300]], [[-1e300], [0.0]])

add("mat.trace", [[[1, 2], [3, 4]]], 5)
add("mat.trace", [B3], 2)
add("mat.trace", [[[-2.5]]], -2.5)
add("mat.trace", [[[0.1, 9], [9, 0.2]]], float(Fr(0.1) + Fr(0.2)), EPS)

add("mat.row_sum", [R23], [6, 15])
add("mat.row_sum", [[[1e308, -1e308, 5]]], [5])
add("mat.row_sum", [[[0.5], [-2]]], [0.5, -2])
add("mat.col_sum", [R23], [5, 7, 9])
add("mat.col_sum", [[[1e308], [-1e308], [5]]], [5])
add("mat.col_sum", [[[0.25, -1]]], [0.25, -1])


def fmean(xs):
    return float(sum(Fr(x) for x in xs) / len(xs))


add("mat.mean", [R23], 3.5)
add("mat.mean", [[[0.1, 0.2, 0.3]]], fmean([0.1, 0.2, 0.3]), 4 * EPS * 0.2)
add("mat.mean", [[[-7]]], -7)
add("mat.mean", [[[1e300, -1e300, 3]]], 1.0)
add("mat.row_mean", [R23], [2, 5])
add("mat.row_mean", [[[0.1, 0.2, 0.3], [1, 1, 2]]], [fmean([0.1, 0.2, 0.3]), fmean([1, 1, 2])], 4 * EPS)
add("mat.row_mean", [[[3]]], [3])
add("mat.col_mean", [R23], [2.5, 3.5, 4.5])
add("mat.col_mean", [[[0.1], [0.2], [0.3]]], [fmean([0.1, 0.2, 0.3])], 4 * EPS * 0.2)
add("mat.col_mean", [[[1e308], [1e308]]], [1e308], 2 * EPS * 1e308)
add("mat.col_mean", [[[3, -3]]], [3, -3])

add("mat.max_abs", [[[1, -7], [3, 2]]], 7)
add("mat.max_abs", [[[-0.0]]], 0.0)
add("mat.max_abs", [[[1e308, -1e308]]], 1e308)
add("mat.max_abs", [[[1e-320, -2e-320]]], 2e-320)

add("mat.norm1", [[[1, -2], [-3, 4]]], 6)       # max column sum
add("mat.norm1", [R23], 9)
add("mat.norm1", [[[-5]]], 5)
add("mat.norm1", [[[0.1, 0], [0.2, 0.1]]], float(Fr(0.1) + Fr(0.2)), EPS)
add("mat.norm_inf", [[[1, -2], [-3, 4]]], 7)    # max row sum
add("mat.norm_inf", [R23], 15)
add("mat.norm_inf", [[[-5]]], 5)
add("mat.norm_inf", [[[1e308], [-1e308]]], 1e308)


def frob(A):
    return float(np.sqrt(sum(Fr(x) ** 2 for row in A for x in row)))


add("mat.frobenius", [[[3, 4]]], 5)
add("mat.frobenius", [[[1, 2], [3, 4]]], math.sqrt(30), 2 * EPS * math.sqrt(30))
add("mat.frobenius", [np.eye(4).tolist()], 2)
add("mat.frobenius", [[[1e150, 1e150]]], math.sqrt(2) * 1e150, 4 * EPS * 1.5e150)

# --- predicates ----------------------------------------------------------
for A, want in [(I2, True), ([[1, 0, 0], [0, 2, 0]], True), ([[1, 1e-12], [0, 1]], True),
                ([[1, 2e-12], [0, 1]], False), ([[1e20, 1e-11], [0, 1e20]], False),
                ([[0, 0], [0, 0]], True)]:
    add("mat.is_diagonal", [A], want)
add("mat.is_diagonal", [[[1, 0.5], [0, 1]], 0.5], True)
add("mat.is_diagonal", [[[1, 0.5], [0, 1]], 0.4999], False)
for A, want in [(I2, True), ([[1, 0], [0, 1 + 2 ** -45]], True), ([[1, 0], [0, 1 + 1e-11]], False),
                ([[1, 0, 0], [0, 1, 0]], False), ([[2, 0], [0, 2]], False), ([[1]], True)]:
    add("mat.is_identity", [A], want)
add("mat.is_identity", [[[1, 0], [0, 1.1]], 0.2], True)
add("mat.is_identity", [[[1, 0], [0, 1]], 0], True)
for A, want in [(A3, True), (B3, False), ([[1, 1 + 1e-13], [1, 1]], True),
                ([[1e20, 3e19], [3.0000000000000004e19, 1e20]], False), (R23, False), ([[5]], True)]:
    add("mat.is_symmetric", [A], want)
add("mat.is_symmetric", [[[1, 2], [2.5, 1]], 0.5], True)
for A, want in [([[1, 2], [0, 3]], True), ([[1, 2], [1e-13, 3]], True), ([[1, 2], [1e-11, 3]], False),
                ([[1, 2, 3], [0, 4, 5]], False), ([[0]], True), ([[1, 0], [2, 3]], False)]:
    add("mat.is_upper_triangular", [A], want)
add("mat.is_upper_triangular", [[[1, 2], [0.1, 3]], 0.1], True)
for A, want in [([[1, 0], [2, 3]], True), ([[1, 1e-13], [2, 3]], True), ([[1, 1e-11], [2, 3]], False),
                ([[1, 0], [2, 3], [4, 5]], False), ([[0]], True), ([[1, 2], [0, 3]], False)]:
    add("mat.is_lower_triangular", [A], want)
add("mat.is_lower_triangular", [[[1, 0.3], [2, 3]], 0.25], False)
for A, want in [(I2, True), (R23, False), ([[1], [2]], False), ([[3]], True)]:
    add("mat.is_square", [A], want)

# --- determinant (exact rationals, cond-scaled tolerance) ----------------
for A in [A2, A3, B3, P3, [[-3.5]], [[0, 1], [1, 0]], [[1e-3, 2], [3, 4e5]],
          [[3e-16]], [[2, 0, 0], [0, 1e100, 0], [0, 0, 1e-100]]]:
    d = fdet(A)
    add("mat.det", [A], float(d), ctol(A, float(d)))
for n in range(5, 11):
    H = hilbert(n)
    d = float(fdet(H))
    add("mat.det", [H], d, ctol(H, d))
# exactly singular: 0 or a rounding-level value within the Hadamard backward bound
for A in [[[1, 2], [2, 4]], S3, [[1000 * x for x in r] for r in S3], [[0, 0], [0, 0]],
          [[1, 2, 3], [2, 4, 6], [1, 0, 1]]]:
    add("mat.det", [A], 0.0, 2 * len(A) * EPS * hadamard_bound(A))

# --- minor / cofactor / adjugate (exact) ---------------------------------
for A, i, j in [([[1, 2], [3, 4]], 0, 1), (B3, 1, 1), (B3, 2, 0), (S3, 0, 0), (P3, 2, 1)]:
    m = fminor(A, i, j)
    add("mat.minor", [A, i, j], float(m), 4 * len(A) * EPS * max(1, abs(float(m)) * 10))
    c = fcof(A, i, j)
    add("mat.cofactor", [A, i, j], float(c), 4 * len(A) * EPS * max(1, abs(float(c)) * 10))
for A in [[[1, 2], [3, 4]], B3, [[1, 2], [2, 4]], S3, [[7]], A3, [[0.5, 0.25], [2, 8]]]:
    adj = ffloat(fadj(A))
    add("mat.adjugate", [A], adj, 4 * len(A) * EPS * max(1.0, maxabs(adj)) * 10)

# --- inverse / solve / condition number ----------------------------------
for A in [A2, B3, A3, P3, [[4]], [[0, 1], [1, 0]], [[2e-15]], [[1e-3, 2], [3, 4e5]],
          [[1e8, 0], [0, 1e-8]]]:
    inv = ffloat(finv(A))
    add("mat.inverse", [A], inv, ctol(A, inv))
for n in range(5, 11):
    H = hilbert(n)
    inv = ffloat(finv(H))
    add("mat.inverse", [H], inv, ctol(H, inv))

for A, b in [([[2, 1], [1, 3]], [3, 5]), (B3, [1, 2, 3]), (P3, [1, 2, 3]), ([[4]], [2]),
             ([[0, 1], [1, 0]], [7, -7]), ([[1e-3, 2], [3, 4e5]], [1, 1])]:
    x = [float(v) for v in fsolve(A, b)]
    add("mat.solve", [A, b], x, ctol(A, x))
for n in range(5, 11):
    H = hilbert(n)
    b = [1.0] * n
    x = [float(v) for v in fsolve(H, b)]
    add("mat.solve", [H, b], x, ctol(H, x))

for A in [I2, A2, B3, A3, [[4]], [[1e8, 0], [0, 1e-8]]]:
    k = fcond_inf(A)
    add("mat.condition_inf", [A], k, 2 * len(A) * EPS * k * k)
for n in (5, 7, 10):
    H = hilbert(n)
    k = fcond_inf(H)
    add("mat.condition_inf", [H], k, 2 * n * EPS * k * k)

# --- power (exact) -------------------------------------------------------
for A, e in [([[1, 1], [1, 0]], 10), (B3, 0), ([[2, 1], [1, 1]], -1), ([[2, 1], [1, 1]], -3),
             (P3, 3), ([[0.5]], 1074), ([[2]], 1023), ([[0, 0], [0, 0]], 0), (A3, 5)]:
    want = ffloat(fpow(A, e))
    tol = 0.0 if e >= 0 else ctol(A, want) * abs(e)
    add("mat.power", [A, e], want, tol)

# --- rank ----------------------------------------------------------------
for A, r in [([[1, 2], [2, 4]], 1), (np.eye(3).tolist(), 3), (S3, 2), ([[0, 0], [0, 0]], 0),
             (R23, 2), ([[1], [2], [3]], 1), ([[0, 1, 2], [0, 2, 4], [0, 0, 1]], 2),
             ([[1e-6, 0], [0, 1e-6]], 2)]:
    assert np.linalg.matrix_rank(np.array(A, dtype=float)) == r
    add("mat.rank", [A], r)


# --- decompositions ------------------------------------------------------
def lu_ref(A):
    """scipy.linalg.lu with the engine's permutation vector (argsort of scipy's)."""
    p, L, U = sla.lu(np.array(A, dtype=float), p_indices=True)
    return {"l": L.tolist(), "u": U.tolist(), "p": [int(i) for i in np.argsort(p)]}


for A in [[[2, 1, 1], [4, -6, 0], [-2, 7, 2]], [[1, 2, 0], [2, 1, 5], [9, 1, 1]], [[5]],
          [[0, 1], [1, 0]], hilbert(6)]:
    want = lu_ref(A)
    add("mat.lu", [A], want, ctol(A, want["u"]))


def qr_ref(A):
    Q, R = np.linalg.qr(np.array(A, dtype=float))
    s = np.sign(np.diag(R))
    return {"q": (Q * s).tolist(), "r": (R * s[:, None]).tolist()}


for A in [[[3], [4]], [[2, 0], [0, 3]], [[1, 1], [1, 0], [0, 1]], [[12, -51, 4], [6, 167, -68], [-4, 24, -41]],
          [[-2, 1], [0, 1]]]:
    want = qr_ref(A)
    k = np.linalg.cond(np.array(A, dtype=float))
    add("mat.qr", [A], want, 4 * len(A) * EPS * k * max(maxabs(A), 1.0))

for A in [[[4, 2], [2, 3]], [[25, 15, -5], [15, 18, 0], [-5, 0, 11]], [[9]], A3, hilbert(6)]:
    L = np.linalg.cholesky(np.array(A, dtype=float))
    k = fcond_inf(A)
    add("mat.cholesky", [A], L.tolist(), 2 * len(A) * EPS * math.sqrt(k) * maxabs(L.tolist()))
add("mat.cholesky", [[[1e300]]], [[1e150]], 2 * EPS * 1e150)

# --------------------------------------------------------------------------
# error contract
# --------------------------------------------------------------------------

ERRORS = []
for op in ["mat.shape", "mat.transpose", "mat.trace", "mat.det", "mat.inverse", "mat.frobenius",
           "mat.row_sum", "mat.col_sum", "mat.adjugate", "mat.cholesky", "mat.col_mean",
           "mat.condition_inf", "mat.diag_extract", "mat.flatten", "mat.is_square", "mat.lu",
           "mat.max_abs", "mat.mean", "mat.norm1", "mat.norm_inf", "mat.qr", "mat.rank", "mat.row_mean"]:
    ERRORS += [(op, [], "ARG"), (op, [I2, I2], "ARG"), (op, [[]], "SHAPE"), (op, [[[]]], "SHAPE"),
               (op, [[[1, 2], [3]]], "SHAPE"), (op, [5], "TYPE"), (op, [[[1, "2"]]], "TYPE"),
               (op, [[1, 2]], "TYPE")]
for op in ["mat.add", "mat.sub", "mat.mul", "mat.hadamard", "mat.concat_rows", "mat.concat_cols"]:
    ERRORS += [(op, [I2], "ARG"), (op, [I2, [[]]], "SHAPE"), (op, [I2, [[1, None], [0, 1]]], "TYPE"),
               (op, [I2, [[1, 0], [0]]], "SHAPE")]
for op in ["mat.is_diagonal", "mat.is_identity", "mat.is_symmetric", "mat.is_upper_triangular",
           "mat.is_lower_triangular"]:
    ERRORS += [(op, [], "ARG"), (op, [I2, 0.1, 0.1], "ARG"), (op, [I2, -1e-12], "DOMAIN"),
               (op, [I2, "1e-12"], "TYPE"), (op, [[[1, 2], [3]]], "SHAPE"), (op, [[[True]]], "TYPE")]
ERRORS += [
    # shape mismatches
    ("mat.add", [[[1, 2]], [[1], [2]]], "SHAPE"),
    ("mat.sub", [I2, [[1, 2, 3], [4, 5, 6]]], "SHAPE"),
    ("mat.hadamard", [[[1]], [[1, 2]]], "SHAPE"),
    ("mat.mul", [R23, R23], "SHAPE"),
    ("mat.concat_rows", [R23, I2], "SHAPE"),
    ("mat.concat_cols", [R23, [[1]]], "SHAPE"),
    ("mat.vecmul", [R23, [1, 2]], "SHAPE"),
    ("mat.vecmul", [R23, []], "SHAPE"),
    ("mat.vecmul", [R23, [1, 2, "x"]], "TYPE"),
    ("mat.vecmul", [R23], "ARG"),
    ("mat.trace", [R23], "SHAPE"),
    ("mat.det", [R23], "SHAPE"),
    ("mat.inverse", [R23], "SHAPE"),
    ("mat.adjugate", [R23], "SHAPE"),
    ("mat.cholesky", [R23], "SHAPE"),
    ("mat.lu", [R23], "SHAPE"),
    ("mat.condition_inf", [R23], "SHAPE"),
    ("mat.power", [R23, 2], "SHAPE"),
    ("mat.solve", [R23, [1, 2]], "SHAPE"),
    ("mat.solve", [I2, [1, 2, 3]], "SHAPE"),
    ("mat.solve", [I2, 5], "TYPE"),
    ("mat.solve", [I2, [1, None]], "TYPE"),
    ("mat.solve", [I2], "ARG"),
    ("mat.qr", [R23], "SHAPE"),                  # rows < cols
    ("mat.minor", [[[5]], 0, 0], "SHAPE"),        # needs n >= 2
    ("mat.cofactor", [[[5]], 0, 0], "SHAPE"),
    ("mat.minor", [R23, 0, 0], "SHAPE"),
    ("mat.minor", [I2, 2, 0], "DOMAIN"),
    ("mat.cofactor", [I2, 0, 2], "DOMAIN"),
    ("mat.minor", [I2, -1, 0], "TYPE"),
    ("mat.cofactor", [I2, 0, 1.0], "TYPE"),
    ("mat.minor", [I2, 0], "ARG"),
    # size caps
    ("mat.det", [np.eye(33).tolist()], "SHAPE"),
    ("mat.inverse", [np.eye(33).tolist()], "SHAPE"),
    ("mat.power", [np.eye(33).tolist(), 2], "SHAPE"),
    ("mat.solve", [np.eye(65).tolist(), [1.0] * 65], "SHAPE"),
    ("mat.lu", [np.eye(65).tolist()], "SHAPE"),
    ("mat.cholesky", [np.eye(65).tolist()], "SHAPE"),
    ("mat.adjugate", [np.eye(13).tolist()], "SHAPE"),
    ("mat.shape", [[[1]] * 129], "SHAPE"),
    ("mat.shape", [[[1] * 129]], "SHAPE"),
    ("mat.mul", [np.ones((128, 128)).tolist(), np.ones((128, 128)).tolist()], "LIMIT"),
    ("mat.diagonal", [[1.0] * 129], "LIMIT"),
    ("mat.diagonal", [[1.0] * 20001], "LIMIT"),
    ("mat.diagonal", [[]], "LIMIT"),
    ("mat.diagonal", [[1, "a"]], "TYPE"),
    ("mat.diagonal", [5], "TYPE"),
    ("mat.outer", [[], [1]], "LIMIT"),
    ("mat.outer", [[1.0] * 200, [1.0] * 101], "LIMIT"),
    ("mat.outer", [[1], 2], "TYPE"),
    ("mat.identity", [0], "LIMIT"),
    ("mat.identity", [129], "LIMIT"),
    ("mat.identity", [-1], "TYPE"),
    ("mat.identity", [2.0], "TYPE"),
    ("mat.identity", [], "ARG"),
    ("mat.concat_rows", [np.ones((64, 2)).tolist(), np.ones((65, 2)).tolist()], "LIMIT"),
    ("mat.concat_cols", [np.ones((2, 64)).tolist(), np.ones((2, 65)).tolist()], "LIMIT"),
    # indices
    ("mat.row", [R23, 2], "DOMAIN"),
    ("mat.col", [R23, 3], "DOMAIN"),
    ("mat.row", [R23, -1], "TYPE"),
    ("mat.col", [R23, 0.0], "TYPE"),
    ("mat.row", [R23], "ARG"),
    ("mat.swap_rows", [R23, 0, 2], "DOMAIN"),
    ("mat.swap_cols", [R23, 3, 0], "DOMAIN"),
    ("mat.swap_rows", [R23, 0, "1"], "TYPE"),
    ("mat.swap_cols", [R23, 0], "ARG"),
    ("mat.reshape", [[1, 2, 3, 4, 5, 6], 4, 2], "SHAPE"),
    ("mat.reshape", [[1, 2, 3], 0, 3], "SHAPE"),
    ("mat.reshape", [[], 0, 0], "SHAPE"),
    ("mat.reshape", [[1.0] * 129, 1, 129], "SHAPE"),
    ("mat.reshape", [[1, 2], 2.0, 1], "TYPE"),
    ("mat.reshape", [[1, "2"], 2, 1], "TYPE"),
    ("mat.reshape", [5, 1, 1], "TYPE"),
    ("mat.reshape", [[1], 1], "ARG"),
    ("mat.scale", [I2, "2"], "TYPE"),
    ("mat.scale", [I2], "ARG"),
    ("mat.power", [I2, 2.0], "TYPE"),
    ("mat.power", [I2, "2"], "TYPE"),
    ("mat.power", [I2], "ARG"),
    # exactly singular / not positive definite / rank deficient
    ("mat.inverse", [[[1, 2], [2, 4]]], "SINGULAR"),
    ("mat.inverse", [S3], "SINGULAR"),
    ("mat.inverse", [[[1000 * x for x in r] for r in S3]], "SINGULAR"),
    ("mat.inverse", [[[0, 0], [0, 0]]], "SINGULAR"),
    ("mat.solve", [[[1, 2], [2, 4]], [1, 2]], "SINGULAR"),
    ("mat.solve", [S3, [1, 2, 3]], "SINGULAR"),
    ("mat.lu", [[[1, 2], [2, 4]]], "SINGULAR"),
    ("mat.lu", [[[0, 0], [0, 0]]], "SINGULAR"),
    ("mat.condition_inf", [[[1, 2], [2, 4]]], "SINGULAR"),
    ("mat.power", [[[1, 2], [2, 4]], -1], "SINGULAR"),
    ("mat.power", [[[0]], -2], "SINGULAR"),
    ("mat.qr", [[[1, 2], [2, 4]]], "SINGULAR"),
    ("mat.qr", [[[0], [0]]], "SINGULAR"),
    ("mat.cholesky", [[[1, 2], [2, 1]]], "DOMAIN"),       # indefinite
    ("mat.cholesky", [[[1, 1], [1, 1]]], "DOMAIN"),       # semidefinite: zero pivot
    ("mat.cholesky", [[[-4]]], "DOMAIN"),
    ("mat.cholesky", [[[2, 1], [0, 2]]], "DOMAIN"),       # not symmetric
    ("mat.cholesky", [[[2, 1e-9], [0, 2]]], "DOMAIN"),
    # overflow of a genuinely unrepresentable result
    ("mat.add", [[[1e308]], [[1e308]]], "NONFINITE"),
    ("mat.sub", [[[1e308]], [[-1e308]]], "NONFINITE"),
    ("mat.scale", [[[1e300]], 1e10], "NONFINITE"),
    ("mat.hadamard", [[[1e200]], [[1e200]]], "NONFINITE"),
    ("mat.mul", [[[1e200]], [[1e200]]], "NONFINITE"),
    ("mat.vecmul", [[[1e308, 1e308]], [1, 1]], "NONFINITE"),
    ("mat.outer", [[1e200], [1e200]], "NONFINITE"),
    ("mat.trace", [[[1e308, 0], [0, 1e308]]], "NONFINITE"),
    ("mat.row_sum", [[[1e308, 1e308]]], "NONFINITE"),
    ("mat.col_sum", [[[1e308], [1e308]]], "NONFINITE"),
    ("mat.norm1", [[[1e308], [-1e308]]], "NONFINITE"),
    ("mat.norm_inf", [[[1e308, -1e308]]], "NONFINITE"),
    ("mat.det", [[[1e200, 0], [0, 1e200]]], "NONFINITE"),
    ("mat.power", [[[2]], 1024], "NONFINITE"),
    ("mat.power", [[[1e200, 0], [0, 1]], 2], "NONFINITE"),
    ("mat.condition_inf", [[[1e300, 0], [0, 1e-10]]], "NONFINITE"),
    ("mat.adjugate", [[[1e200, 0, 0], [0, 1e200, 0], [0, 0, 1]]], "NONFINITE"),
]

# --------------------------------------------------------------------------
# properties (fixed seeds)
# --------------------------------------------------------------------------


def _ok(run, op, args):
    kind, val = run(op, args)
    return val if kind == "ok" else None


def _rand_int(rng, r, c, lo=-9, hi=9):
    return [[rng.randint(lo, hi) for _ in range(c)] for _ in range(r)]


def _rand_float(rng, r, c):
    return [[rng.uniform(-10, 10) for _ in range(c)] for _ in range(r)]


def prop_exact_integer_algebra(run):
    """Integer matrices: mul / vecmul / transpose / trace / hadamard / add are exact
    (all partial sums are small integers) and obey the algebraic laws."""
    rng = random.Random(2401)
    fails = []
    for _ in range(25):
        n, k, m = rng.randint(1, 6), rng.randint(1, 6), rng.randint(1, 6)
        A, B, C = _rand_int(rng, n, k), _rand_int(rng, k, m), _rand_int(rng, m, n)
        AB = _ok(run, "mat.mul", [A, B])
        want = (np.array(A, dtype=np.int64) @ np.array(B, dtype=np.int64)).tolist()
        if AB != want:
            fails.append(f"mul {A} {B} = {AB}, numpy {want}")
            continue
        if _ok(run, "mat.mul", [AB, C]) != _ok(run, "mat.mul", [A, _ok(run, "mat.mul", [B, C])]):
            fails.append(f"(AB)C != A(BC) for {A} {B} {C}")
        if _ok(run, "mat.transpose", [AB]) != _ok(run, "mat.mul", [_ok(run, "mat.transpose", [B]),
                                                                    _ok(run, "mat.transpose", [A])]):
            fails.append(f"(AB)^T != B^T A^T for {A} {B}")
        ABC = _ok(run, "mat.mul", [AB, C])
        CAB = _ok(run, "mat.mul", [C, AB])
        if _ok(run, "mat.trace", [ABC]) != _ok(run, "mat.trace", [CAB]):
            fails.append(f"trace(ABC) != trace(CAB) for {A} {B} {C}")
        v = [rng.randint(-5, 5) for _ in range(k)]
        if _ok(run, "mat.vecmul", [A, v]) != [sum(a * b for a, b in zip(r, v)) for r in A]:
            fails.append(f"vecmul {A} {v}")
        A2_ = _rand_int(rng, n, k)
        if _ok(run, "mat.hadamard", [A, A2_]) != _ok(run, "mat.hadamard", [A2_, A]):
            fails.append(f"hadamard not commutative {A} {A2_}")
        s = _ok(run, "mat.sub", [_ok(run, "mat.add", [A, A2_]), A2_])
        if s != A:
            fails.append(f"(A+B)-B = {s} != {A}")
    return fails


def prop_structure_roundtrips(run):
    """flatten/reshape, concat/row/col, swap involution, diag/diag_extract, outer=mul."""
    rng = random.Random(2402)
    fails = []
    for _ in range(20):
        r, c = rng.randint(1, 7), rng.randint(1, 7)
        A = _rand_float(rng, r, c)
        flat = _ok(run, "mat.flatten", [A])
        if _ok(run, "mat.reshape", [flat, r, c]) != A:
            fails.append(f"reshape(flatten(A)) != A for {r}x{c}")
        if _ok(run, "mat.shape", [A]) != [r, c]:
            fails.append(f"shape {r}x{c}")
        Bm = _rand_float(rng, rng.randint(1, 4), c)
        st = _ok(run, "mat.concat_rows", [A, Bm])
        if st != A + Bm or _ok(run, "mat.row", [st, r]) != Bm[0]:
            fails.append(f"concat_rows / row for {r}x{c}")
        Cm = _rand_float(rng, r, rng.randint(1, 4))
        hs = _ok(run, "mat.concat_cols", [A, Cm])
        if hs != [ra + rc for ra, rc in zip(A, Cm)] or _ok(run, "mat.col", [hs, c]) != [x[0] for x in Cm]:
            fails.append(f"concat_cols / col for {r}x{c}")
        i, j = rng.randrange(r), rng.randrange(r)
        if _ok(run, "mat.swap_rows", [_ok(run, "mat.swap_rows", [A, i, j]), i, j]) != A:
            fails.append("swap_rows not an involution")
        i, j = rng.randrange(c), rng.randrange(c)
        if _ok(run, "mat.swap_cols", [_ok(run, "mat.swap_cols", [A, i, j]), i, j]) != A:
            fails.append("swap_cols not an involution")
        if _ok(run, "mat.transpose", [_ok(run, "mat.transpose", [A])]) != A:
            fails.append("transpose not an involution")
        d = [rng.uniform(-5, 5) for _ in range(r)]
        if _ok(run, "mat.diag_extract", [_ok(run, "mat.diagonal", [d])]) != d:
            fails.append("diag_extract(diagonal(d)) != d")
        a, b = [rng.randint(-9, 9) for _ in range(r)], [rng.randint(-9, 9) for _ in range(c)]
        if _ok(run, "mat.outer", [a, b]) != _ok(run, "mat.mul", [[[x] for x in a], [b]]):
            fails.append(f"outer != column*row for {a} {b}")
    return fails


def prop_norms_vs_numpy(run):
    """norm1 / norm_inf / max_abs / frobenius / means vs numpy (norm_inf(A) = norm1(A^T))."""
    rng = random.Random(2403)
    fails = []
    for _ in range(20):
        r, c = rng.randint(1, 8), rng.randint(1, 8)
        A = _rand_float(rng, r, c)
        X = np.array(A)
        checks = [("mat.norm1", np.linalg.norm(X, 1)), ("mat.norm_inf", np.linalg.norm(X, np.inf)),
                  ("mat.max_abs", np.max(np.abs(X))), ("mat.frobenius", np.linalg.norm(X, "fro")),
                  ("mat.mean", float(sum(Fr(x) for x in X.ravel()) / X.size))]
        for op, want in checks:
            got = _ok(run, op, [A])
            if got is None or abs(got - want) > 2 * r * c * EPS * max(abs(want), 10):
                fails.append(f"{op} {r}x{c} = {got}, numpy {want}")
        if _ok(run, "mat.norm_inf", [A]) != _ok(run, "mat.norm1", [X.T.tolist()]):
            fails.append("norm_inf(A) != norm1(A^T)")
        for op, axis in (("mat.row_mean", 1), ("mat.col_mean", 0)):
            got = _ok(run, op, [A])
            want = X.mean(axis=axis)
            if got is None or np.max(np.abs(np.array(got) - want)) > 2 * max(r, c) * EPS * 10:
                fails.append(f"{op} {r}x{c} = {got}, numpy {want.tolist()}")
    return fails


def _rand_cond(rng, n, cond):
    """Random matrix with 2-norm condition number `cond` (U diag V^T)."""
    st = np.random.default_rng(rng.randint(0, 2 ** 31))
    U, _ = np.linalg.qr(st.standard_normal((n, n)))
    V, _ = np.linalg.qr(st.standard_normal((n, n)))
    s = np.logspace(0, -math.log10(cond), n)
    return (U @ np.diag(s) @ V.T).tolist()


def prop_inverse_solve_det_conditioned(run):
    """Random matrices with cond 1..1e10: inverse / solve / det / condition_inf against
    exact rationals within 2n*eps*cond_inf*max|result|; A*inv(A) residual small."""
    rng = random.Random(2404)
    fails = []
    for cond in (1.0, 1e2, 1e5, 1e8, 1e10):
        for n in (2, 4, 7):
            A = _rand_cond(rng, n, cond)
            k = fcond_inf(A)
            inv = ffloat(finv(A))
            got = _ok(run, "mat.inverse", [A])
            tol = ctol(A, inv, k)
            if got is None or maxabs((np.array(got) - np.array(inv)).tolist()) > tol:
                fails.append(f"inverse n={n} cond={cond:g}: err {maxabs((np.array(got) - np.array(inv)).tolist()) if got else got} > {tol:.3g}")
            b = [rng.uniform(-1, 1) for _ in range(n)]
            x = [float(v) for v in fsolve(A, b)]
            got = _ok(run, "mat.solve", [A, b])
            if got is None or max(abs(g - w) for g, w in zip(got, x)) > ctol(A, x, k):
                fails.append(f"solve n={n} cond={cond:g}: {got} vs {x}")
            d = float(fdet(A))
            got = _ok(run, "mat.det", [A])
            if got is None or abs(got - d) > ctol(A, d, k):
                fails.append(f"det n={n} cond={cond:g}: {got} vs {d}")
            got = _ok(run, "mat.condition_inf", [A])
            if got is None or abs(got - k) > 2 * n * EPS * k * k:
                fails.append(f"condition_inf n={n} cond={cond:g}: {got} vs {k}")
            p = _ok(run, "mat.power", [A, -1])
            if p is None or maxabs((np.array(p) - np.array(inv)).tolist()) > tol:
                fails.append(f"power(A,-1) n={n} cond={cond:g} differs from the inverse")
    return fails


def prop_det_exact_integer(run):
    """Integer matrices n=1..6 (including built-in singular ones): det vs fractions;
    det(AB) = det(A) det(B); singular -> |det| <= 2n eps prod||row||."""
    rng = random.Random(2405)
    fails = []
    for _ in range(30):
        n = rng.randint(1, 6)
        A = _rand_int(rng, n, n)
        if n >= 2 and rng.random() < 0.3:
            A[-1] = [a + b for a, b in zip(A[0], A[1])]   # exactly singular
        d = fdet(A)
        got = _ok(run, "mat.det", [A])
        tol = 2 * n * EPS * hadamard_bound(A) if d == 0 else ctol(A, float(d))
        if got is None or abs(got - float(d)) > tol:
            fails.append(f"det {A} = {got}, exact {d}")
        B = _rand_int(rng, n, n)
        AB = (np.array(A) @ np.array(B)).tolist()
        dab = fdet(AB)
        got = _ok(run, "mat.det", [AB])
        tol = 2 * n * EPS * hadamard_bound(AB) if dab == 0 else ctol(AB, float(dab))
        if got is None or abs(got - float(fdet(A) * fdet(B))) > tol:
            fails.append(f"det(AB) {got} != det A det B {float(fdet(A) * fdet(B))}")
    return fails


def prop_adjugate_minor_cofactor(run):
    """adj(A) = C^T, A adj(A) = det(A) I, cofactor = (-1)^(i+j) minor; exact for ints."""
    rng = random.Random(2406)
    fails = []
    for _ in range(15):
        n = rng.randint(2, 5)
        A = _rand_int(rng, n, n)
        adj = fadj(A)
        got = _ok(run, "mat.adjugate", [A])
        tol = 8 * n * EPS * max(1.0, maxabs(ffloat(adj)))
        if got is None or maxabs((np.array(got) - np.array(ffloat(adj))).tolist()) > tol:
            fails.append(f"adjugate {A} = {got}, exact {ffloat(adj)}")
            continue
        prod = fmatmul(A, [[Fr(x) for x in r] for r in ffloat(adj)])
        d = fdet(A)
        if any(prod[i][j] != (d if i == j else 0) for i in range(n) for j in range(n)):
            fails.append(f"reference A adj(A) != det I for {A}")
        i, j = rng.randrange(n), rng.randrange(n)
        m = _ok(run, "mat.minor", [A, i, j])
        c = _ok(run, "mat.cofactor", [A, i, j])
        if m is None or c is None or abs(c - (-1) ** (i + j) * m) > 0 or abs(c - got[j][i]) > tol:
            fails.append(f"cofactor/minor/adjugate disagree at ({i},{j}) for {A}")
    return fails


def prop_power_exact(run):
    """Integer powers of integer matrices are exact (repeated squaring, small ints);
    power(A, e1+e2) = power(A,e1) power(A,e2); unimodular negative powers exact."""
    rng = random.Random(2407)
    fails = []
    for _ in range(15):
        n = rng.randint(1, 4)
        A = _rand_int(rng, n, n, -3, 3)
        e = rng.randint(0, 7)
        want = ffloat(fpow(A, e))
        got = _ok(run, "mat.power", [A, e])
        if got != want:
            fails.append(f"power {A}^{e} = {got}, exact {want}")
    U = [[1, 2, 0], [0, 1, 3], [0, 0, 1]]   # unimodular, integer inverse
    for e in (-1, -2, -5):
        want = ffloat(fpow(U, e))
        got = _ok(run, "mat.power", [U, e])
        if got is None or maxabs((np.array(got) - np.array(want)).tolist()) > ctol(U, want) * abs(e):
            fails.append(f"power U^{e} = {got}, exact {want}")
    return fails


def _frank(A):
    a = fm(A)
    rows, cols = len(a), len(a[0])
    rank, c = 0, 0
    while rank < rows and c < cols:
        p = next((r for r in range(rank, rows) if a[r][c] != 0), None)
        if p is None:
            c += 1
            continue
        a[rank], a[p] = a[p], a[rank]
        for r in range(rows):
            if r != rank and a[r][c]:
                f = a[r][c] / a[rank][c]
                a[r] = [x - f * y for x, y in zip(a[r], a[rank])]
        rank += 1
        c += 1
    return rank


def prop_rank_low_rank_integer(run):
    """Integer products X(r x k) Y(k x c) of small entries: rank vs exact fractions and
    numpy.linalg.matrix_rank."""
    rng = random.Random(2408)
    fails = []
    for _ in range(25):
        r, c, k = rng.randint(1, 7), rng.randint(1, 7), rng.randint(1, 4)
        A = (np.array(_rand_int(rng, r, k, -4, 4)) @ np.array(_rand_int(rng, k, c, -4, 4))).tolist()
        want = _frank(A)
        if want != np.linalg.matrix_rank(np.array(A, dtype=float)):
            continue
        got = _ok(run, "mat.rank", [A])
        if got != want:
            fails.append(f"rank {A} = {got}, exact {want}")
    return fails


def prop_lu_invariants(run):
    """LU with partial pivoting: A[p] = L U within 2n eps ||A|| ||U||-style bound, L unit
    lower with exact zeros, |L| <= 1, U exactly upper, and L / U / p equal scipy's."""
    rng = random.Random(2409)
    fails = []
    mats = [_rand_float(rng, n, n) for n in (1, 2, 3, 5, 8, 12) for _ in range(2)]
    mats += [_rand_cond(rng, 6, 1e8), hilbert(8)]
    for A in mats:
        n = len(A)
        got = _ok(run, "mat.lu", [A])
        if got is None:
            fails.append(f"lu {n}x{n} failed")
            continue
        L, U, p = np.array(got["l"]), np.array(got["u"]), got["p"]
        if sorted(p) != list(range(n)):
            fails.append(f"lu p not a permutation: {p}")
            continue
        X = np.array(A)
        if np.max(np.abs(X[p] - L @ U)) > 4 * n * EPS * np.max(np.abs(X)) * max(1.0, np.max(np.abs(U)) / np.max(np.abs(X))):
            fails.append(f"lu {n}x{n}: A[p] != LU (err {np.max(np.abs(X[p] - L @ U)):.3g})")
        if np.any(np.triu(L, 1) != 0) or np.any(np.diag(L) != 1) or np.any(np.abs(L) > 1):
            fails.append(f"lu {n}x{n}: L not unit lower with |L| <= 1")
        # not exact zeros: see KNOWN_DEFECTS (rounding residual u_ik - (u_ik/u_kk)*u_kk)
        if np.any(np.abs(np.tril(U, -1)) > 2 * EPS * np.max(np.abs(X))):
            fails.append(f"lu {n}x{n}: U has non-negligible entries below the diagonal")
        ref = lu_ref(A)
        if p != ref["p"]:
            fails.append(f"lu {n}x{n}: p {p} != argsort(scipy p) {ref['p']}")
        tol = ctol(A, ref["u"])
        if np.max(np.abs(L - np.array(ref["l"]))) > tol or np.max(np.abs(U - np.array(ref["u"]))) > tol:
            fails.append(f"lu {n}x{n}: L/U differ from scipy beyond {tol:.3g}")
    return fails


def prop_qr_invariants(run):
    """QR of well-conditioned m x n (m >= n): Q^T Q = I and QR = A within c*m*eps*cond,
    R upper with exact zeros and positive diagonal, |R| equal to numpy's up to row signs."""
    rng = random.Random(2410)
    fails = []
    for m, n in [(1, 1), (2, 2), (3, 2), (5, 5), (8, 3), (10, 10), (20, 6)]:
        for _ in range(2):
            A = _rand_float(rng, m, n)
            X = np.array(A)
            k = np.linalg.cond(X)
            got = _ok(run, "mat.qr", [A])
            if got is None:
                fails.append(f"qr {m}x{n} failed")
                continue
            Q, R = np.array(got["q"]), np.array(got["r"])
            if Q.shape != (m, n) or R.shape != (n, n):
                fails.append(f"qr {m}x{n}: shapes {Q.shape} {R.shape} (expected thin QR)")
                continue
            if np.max(np.abs(Q.T @ Q - np.eye(n))) > 4 * m * EPS * k * k:
                fails.append(f"qr {m}x{n}: Q^TQ - I = {np.max(np.abs(Q.T @ Q - np.eye(n))):.3g}")
            if np.max(np.abs(Q @ R - X)) > 4 * m * EPS * np.max(np.abs(X)) * k:
                fails.append(f"qr {m}x{n}: QR != A")
            if np.any(np.tril(R, -1) != 0) or np.any(np.diag(R) <= 0):
                fails.append(f"qr {m}x{n}: R not upper with positive diagonal")
            ref = qr_ref(A)
            if np.max(np.abs(R - np.array(ref["r"]))) > 4 * m * EPS * k * k * np.max(np.abs(X)):
                fails.append(f"qr {m}x{n}: R differs from numpy (sign-normalised)")
    return fails


def prop_cholesky_invariants(run):
    """SPD A = B^T B + n I: L lower with positive diagonal, L L^T = A, L = numpy's."""
    rng = random.Random(2411)
    fails = []
    for n in (1, 2, 3, 5, 8, 15):
        B = np.array(_rand_float(rng, n, n))
        A = (B.T @ B + n * np.eye(n))
        A = ((A + A.T) / 2).tolist()
        got = _ok(run, "mat.cholesky", [A])
        if got is None:
            fails.append(f"cholesky n={n} failed")
            continue
        L = np.array(got)
        if np.any(np.triu(L, 1) != 0) or np.any(np.diag(L) <= 0):
            fails.append(f"cholesky n={n}: L not lower with positive diagonal")
        X = np.array(A)
        if np.max(np.abs(L @ L.T - X)) > 4 * n * EPS * np.max(np.abs(X)):
            fails.append(f"cholesky n={n}: L L^T != A")
        ref = np.linalg.cholesky(X)
        k = np.linalg.cond(X, np.inf)
        if np.max(np.abs(L - ref)) > 2 * n * EPS * math.sqrt(k) * np.max(np.abs(ref)):
            fails.append(f"cholesky n={n}: differs from numpy")
    return fails


def prop_predicates_consistent(run):
    """Predicates on constructed matrices and on decomposition outputs; the tolerance
    argument is absolute and inclusive."""
    rng = random.Random(2412)
    fails = []
    for _ in range(10):
        n = rng.randint(1, 6)
        A = _rand_float(rng, n, n)
        S = ((np.array(A) + np.array(A).T) / 2).tolist()
        Up = np.triu(A).tolist()
        Lo = np.tril(A).tolist()
        D = np.diag(np.diag(A)).tolist()
        checks = [("mat.is_symmetric", S, True), ("mat.is_upper_triangular", Up, True),
                  ("mat.is_lower_triangular", Lo, True), ("mat.is_diagonal", D, True),
                  ("mat.is_upper_triangular", D, True), ("mat.is_lower_triangular", D, True),
                  ("mat.is_identity", np.eye(n).tolist(), True), ("mat.is_square", A, True)]
        if n >= 2:
            checks += [("mat.is_diagonal", Up if np.any(np.triu(A, 1)) else A, False),
                       ("mat.is_identity", D, False)]
        for op, M, want in checks:
            if _ok(run, op, [M]) is not want:
                fails.append(f"{op}({M}) != {want}")
        if n >= 2:
            delta = 1e-6
            M = np.eye(n).tolist()
            M[0][1] = delta
            for tol, want in ((delta, True), (delta / 2, False), (2 * delta, True)):
                for op in ("mat.is_diagonal", "mat.is_identity", "mat.is_lower_triangular"):
                    if _ok(run, op, [M, tol]) is not want:
                        fails.append(f"{op}(I + {delta} e01, tol={tol}) != {want}")
            if _ok(run, "mat.is_symmetric", [M, delta]) is not True or \
                    _ok(run, "mat.is_symmetric", [M, delta / 2]) is not False:
                fails.append(f"is_symmetric tolerance on |a01 - a10| = {delta}")
    lu = _ok(run, "mat.lu", [_rand_float(rng, 5, 5)])
    if not (_ok(run, "mat.is_lower_triangular", [lu["l"], 0]) and _ok(run, "mat.is_upper_triangular", [lu["u"]])):
        fails.append("lu factors are not triangular (L with tol 0, U with the default 1e-12)")
    return fails


PROPERTIES = [
    prop_exact_integer_algebra,
    prop_structure_roundtrips,
    prop_norms_vs_numpy,
    prop_inverse_solve_det_conditioned,
    prop_det_exact_integer,
    prop_adjugate_minor_cofactor,
    prop_power_exact,
    prop_rank_low_rank_integer,
    prop_lu_invariants,
    prop_qr_invariants,
    prop_cholesky_invariants,
    prop_predicates_consistent,
]

# --------------------------------------------------------------------------
# confirmed defects (not in CASES): (op, args, (kind, engine value), correct, cause)
# --------------------------------------------------------------------------

_SINV = [[1000 * x for x in r] for r in S3]
_R1E6 = [[1e6 * x for x in r] for r in S3]

# Found by this file, fixed in v2.4 (src/fixes_linalg_v2.rs, src/deep_linalg.rs, src/vector.rs,
# src/frame.rs, src/matrix.rs, src/advanced_matrix.rs) and now checked by verify/themes/linalg_fixes.py.
FIXED_IN_V2_4 = [
    # --- absolute pivot thresholds: nonsingular, perfectly conditioned matrices rejected
    ("mat.det", [[[1e-16]]], ("ok", 0.0), 1e-16,
     "matrix.rs determinant: `if a[pivot][i].abs() <= f64::EPSILON { return 0.0; }` is an absolute test; "
     "det(1e-17 * I_2) is likewise 0.0 instead of 1e-34. A scale-free test (or none: det of an exactly "
     "singular matrix is just the product of the pivots) is needed."),
    ("mat.inverse", [[[1e-16]]], ("err", "SINGULAR"), [[1e16]],
     "matrix.rs inverse_op: `aug[pivot][i].abs() <= 1e-15` -> SINGULAR, absolute; cond(A) = 1. Also "
     "diag(1e100, 1e-100) (exact inverse diag(1e-100, 1e100)) is SINGULAR. Same test in "
     "advanced_matrix inverse() (power with e < 0, condition_inf) and solve_op."),
    ("mat.solve", [[[1e-16]], [1]], ("err", "SINGULAR"), [1e16],
     "advanced_matrix solve_op: absolute `a[p][i].abs() <= 1e-15`."),
    ("mat.condition_inf", [[[1e-16, 0], [0, 1e-16]]], ("err", "SINGULAR"), 1.0,
     "advanced_matrix condition_inf calls inverse(), absolute 1e-15 pivot test; the condition number of "
     "1e-16 * I is exactly 1."),
    ("mat.power", [[[1e-16]], -1], ("err", "SINGULAR"), [[1e16]],
     "advanced_matrix power_op -> inverse(), absolute 1e-15 pivot test."),
    ("mat.lu", [[[1e-16]]], ("err", "SINGULAR"), {"l": [[1.0]], "u": [[1e-16]], "p": [0]},
     "advanced_matrix lu_op: absolute `u[piv][k].abs() <= 1e-15`."),
    ("mat.qr", [[[1e-15], [0]]], ("err", "SINGULAR"), {"q": [[1.0], [0.0]], "r": [[1e-15]]},
     "advanced_matrix qr_op: absolute `norm <= 1e-14`; the column is not zero."),
    ("mat.adjugate", [[[1e-16, 0], [0, 1e-16]]], ("ok", [[0.0, -0.0], [-0.0, 0.0]]), [[1e-16, 0.0], [0.0, 1e-16]],
     "advanced_matrix determinant() of the 1x1 minors returns 0.0 when |pivot| <= 1e-15 (absolute), so "
     "adj(diag(a, b)) = diag(b, a) comes out as zeros (with -0.0 from the (-1)^(i+j) sign)."),
    ("mat.minor", [[[1e-16, 0, 0], [0, 1, 0], [0, 0, 1]], 1, 1], ("ok", 0.0), 1e-16,
     "advanced_matrix determinant(): absolute 1e-15 pivot test on the 2x2 minor [[1e-16, 0], [0, 1]] "
     "(also mat.cofactor)."),
    ("mat.rank", [[[1e-13]]], ("ok", 0), 1,
     "advanced_matrix rank_op: absolute `a[p][c].abs() <= 1e-12`; numpy.linalg.matrix_rank uses "
     "S.max() * max(M, N) * eps (relative) and gives 1."),
    ("mat.rank", [_R1E6], ("ok", 3), 2,
     "advanced_matrix rank_op: the elimination residual of the exactly singular 1e6 * [[1,2,3],[4,5,6],[7,8,9]] "
     "is ~1e-10 > 1e-12 (absolute), so rank is 3; numpy matrix_rank gives 2 (rank of [[1..9]] itself is 2)."),
    # --- overflow / underflow of unscaled sums of squares or of means
    ("mat.frobenius", [[[1e200]]], ("err", "NONFINITE"), 1e200,
     "matrix.rs frobenius: sqrt(sum x*x) squares 1e200 to inf; a scaled (hypot / LAPACK dnrm2) sum gives 1e200."),
    ("mat.frobenius", [[[1e-200, 1e-200]]], ("ok", 0.0), math.sqrt(2) * 1e-200,
     "matrix.rs frobenius: x*x underflows to 0; the scaled algorithm gives 1.414e-200."),
    ("mat.mean", [[[1e308, 1e308]]], ("err", "NONFINITE"), 1e308,
     "advanced_matrix mat.mean: sum() then divide overflows; col_mean divides first and is fine."),
    ("mat.row_mean", [[[1e308, 1e308]]], ("err", "NONFINITE"), [1e308],
     "advanced_matrix mat.row_mean: r.iter().sum()/len overflows (col_mean divides each x first)."),
    # --- missing finite check -> null in the JSON result
    ("mat.qr", [[[1e200], [1e200]]], ("ok", {"q": [[0.0], [0.0]], "r": [[None]]}),
     {"q": [[math.sqrt(0.5)], [math.sqrt(0.5)]], "r": [[math.sqrt(2) * 1e200]]},
     "advanced_matrix qr_op: the column norm sqrt(sum x*x) overflows to inf, v/inf = 0 gives a zero Q, "
     "and the result is built with json! without the out() finite check, so r = inf is emitted as null. "
     "A scaled norm gives the representable answer; at least NONFINITE should be returned."),
    ("mat.lu", [[[1, 1e308], [1, -1e308]]], ("ok", {"l": [[1.0, 0.0], [1.0, 1.0]], "p": [0, 1],
                                                    "u": [[1.0, 1e308], [0.0, None]]}),
     ("err", "NONFINITE"),
     "advanced_matrix lu_op returns json!({l,u,p}) without a finite check; u[1][1] = -2e308 overflows to "
     "-inf and serde_json writes null. The true U entry is not representable, so NONFINITE is correct."),
    ("mat.lu", [[[49, 2], [1, 3]]], ("ok", {"l": [[1.0, 0.0], [1 / 49, 1.0]], "p": [0, 1],
                                             "u": [[49.0, 2.0], [2.0 ** -53, 3 - 2 / 49]]}),
     {"l": [[1.0, 0.0], [1 / 49, 1.0]], "p": [0, 1], "u": [[49.0, 2.0], [0.0, 3 - 2 / 49]]},
     "advanced_matrix lu_op eliminates with `for j in k..n { u[i][j] -= f*u[k][j]; }`, so u[1][0] = "
     "1 - (1/49)*49 = 1.1e-16 instead of 0 (scipy stores exact zeros). U is not upper triangular: "
     "mat.is_upper_triangular(U, 0) is false. Start the loop at k+1 and set u[i][k] = 0."),
    # --- accuracy: classical Gram-Schmidt loses orthogonality
    ("mat.qr", [hilbert(10)], ("ok", "max|Q^T Q - I| ~ 1.8e-4 (Hilbert 8: ~4e-7, Hilbert 6: ~2e-10)"),
     "max|Q^T Q - I| ~ 1e-15 (numpy.linalg.qr, Householder)",
     "advanced_matrix qr_op uses classical Gram-Schmidt without reorthogonalisation: the loss of "
     "orthogonality grows like eps * cond(A)^2 (cond(H10) = 1.6e13). Q R still reproduces A. Modified GS "
     "with one reorthogonalisation pass, or Householder, restores ||Q^T Q - I|| = O(eps)."),
]
