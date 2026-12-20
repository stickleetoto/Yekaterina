"""Theme v2.4 Linear algebra - the linalg.* (21) and vec.* (22) operations.

Covers every visible operation of the two families declared in src/registry.rs
(lines 95-116 for vec, 1373-1392 plus linalg.solve in src/registry_v14.rs).
Implementations: src/vector.rs (vec.*), src/deep_linalg.rs (linalg.* except
solve), src/math_v14.rs linear_solve (linalg.solve).

Argument order and output conventions (read from the implementation):
- vec.*: vectors are JSON number arrays (at most 100,000 entries, LIMIT above).
  Binary ops need equal lengths (SHAPE); a non-number element is TYPE; a wrong
  argument count is ARG. lerp(a, b, t) = a + (b - a) t; minkowski(a, b, p)
  needs p >= 1 (DOMAIN); reflect(v, n) reflects v in the hyperplane with normal
  n; reject(a, b) = a - (a.b / b.b) b; rotate2d(v, rad) is counter-clockwise;
  triple3(a, b, c) = a . (b x c). Zero vectors in cosine / angle / normalize /
  reject / reflect are DOMAIN; normalize([]) is EMPTY. The empty vector is
  accepted elsewhere: norm([]) = sum([]) = dot([], []) = -0.0 (Rust's f64 Sum
  starts at -0.0), chebyshev([], []) = 0.0, angle([], []) = DOMAIN.
- linalg.*: matrices are row lists, 1..64 rows and columns (SHAPE otherwise,
  also for ragged rows); non-numbers are TYPE.
  * solve(A, b): Gaussian elimination with partial pivoting, square A only.
    Singular contract: DOMAIN when a pivot satisfies
    |pivot| <= 64 * n * eps * max(||A||_inf, 1). It is RELATIVE to the
    infinity norm for ||A||_inf >= 1 and ABSOLUTE (64 n eps) below; a result
    that overflows is NONFINITE. Hilbert(10) (cond 1.6e13) still solves to
    within eps * cond; Hilbert(11) (cond 5.2e14, numpy still returns ~3
    correct digits) and Hilbert(12) (1.7e16 > 1/eps) are DOMAIN, so in
    practice the cut-off is cond ~ 1e14 for n ~ 10.
  * eigen_symmetric(A, tol=1e-12, max_iter=10000): cyclic-max Jacobi;
    {"values" descending, "vectors" (columns, sign arbitrary), "iterations"}.
    A non-symmetric A (|a_ij - a_ji| > max(tol, 1e-10), absolute) is DOMAIN;
    tol <= 0 or max_iter = 0 is DOMAIN; running out of sweeps is NO_CONVERGE.
    The stopping test max|offdiag| <= tol is ABSOLUTE (see KNOWN_DEFECTS).
  * svd(A, tol=1e-10): eigen-decomposition of (A/max|a|)^T (A/max|a|) (normal
    equations), {"u" m x n, "s" n values descending, "vt" n x n, "residual"
    relative Frobenius}. s always has n = column-count entries (a wide matrix
    gets trailing zeros) and the u columns of singular values <= tol*s_max are
    zero vectors. singular_values returns s only.
  * pinv / rank / nullity: singular values <= tol * s_max (relative, default
    1e-10) are dropped. condition_number (tol 1e-12) is s_max/s_min, or null
    when the matrix is zero or any singular value is <= tol * s_max.
  * pca(samples, k=cols): covariance (n-1) then Jacobi; {"values" top-k
    descending, "ratio" values/sum(clipped >= 0), "components" k unit vectors
    (rows), sign arbitrary}. k = 0 or > cols is SHAPE, non-integer k TYPE,
    fewer than 2 rows SHAPE.
  * least_squares(A, b, tol=1e-10) = pinv(A) b (minimum-norm solution for
    rank-deficient A, like numpy.linalg.lstsq), {"x", "residual" = ||Ax-b||_2}.
  * project(x, b) = (x.b / b.b) b, DIV0 when b.b <= 1e-12 (absolute);
    rayleigh_quotient(A, x) = x^T A x / x^T x, DIV0 when x.x <= 1e-12.
  * gram(A) = A^T A; orthogonality_error(Q) = ||Q^T Q - I||_F (any m x n);
    reconstruction_error(R, X) = ||R - X||_F / max(||R||_F, 1e-12) (a zero
    reference gives ||X||_F * 1e12, an arbitrary sentinel - left out of CASES).
  * moore_penrose_error(A, tol) = Frobenius residuals {"a_pa", "p_ap",
    "ap_sym", "pa_sym"} of the four Penrose identities for P = pinv(A).
  * power_iteration(A, tol=1e-10, max_iter): a symmetric A goes through Jacobi
    and returns the eigenvalue of largest |value| (NO_CONVERGE when two
    eigenvalues tie in modulus, e.g. +-2 or the zero matrix); otherwise power
    iteration from x0 = (1..n)/||.||, stopping at ||Ax - lx|| <= tol (1 + |l|);
    complex dominant pairs never converge (NO_CONVERGE), A x = 0 is DOMAIN.
  * spectral_norm(A) = largest singular value; center_columns(A) =
    {"data" centred, "mean" column means}.

References: exact fractions for rational systems, mpmath (mp.lu_solve,
mp.eigsy, mp.svd_r at 60 digits) on the exact float inputs for Hilbert and
Vandermonde systems, numpy.linalg (lstsq, pinv, eigvalsh, svd) for random
property sweeps. Nothing is copied from the engine.

Tolerances. Solve / inverse / least-squares results use the normwise forward
error bound of a backward-stable algorithm, tol = c * eps * cond_2(A) * ||x||_inf
with c = 8 * n (stated per helper); least squares adds the residual term
eps * cond^2 * ||r|| / ||A||. Eigenvalues and singular values use the
Weyl/Mirsky bound tol = c * eps * ||A||_2 with c = 16 n. Eigenvectors and
singular vectors are checked only through sign-free invariants (A V = V L,
V^T V = I, U S V^T = A). The engine's normal-equation SVD squares the
condition number; where that breaks the bound the case is in KNOWN_DEFECTS,
never loosened.
"""
from __future__ import annotations

import math
import random
from fractions import Fraction

import mpmath
import numpy as np

mp = mpmath.mp
mp.dps = 60

EPS = 2.0 ** -52


# --------------------------------------------------------------------------
# reference helpers
# --------------------------------------------------------------------------

def F(x):
    return Fraction(x)


def hilbert(n):
    return [[1.0 / (i + j + 1) for j in range(n)] for i in range(n)]


def vander(xs, d):
    return [[float(x) ** k for k in range(d)] for x in xs]


def mpm(a):
    return mpmath.matrix([[mpmath.mpf(x) for x in row] for row in a])


def svals(a):
    """Singular values of the exact float matrix, descending, high precision."""
    s = mpmath.svd_r(mpm(a), compute_uv=False)
    return sorted((float(x) for x in s), reverse=True)


def cond2(a):
    s = svals(a)
    return s[0] / s[-1]


def mp_solve(a, b):
    x = mpmath.lu_solve(mpm(a), mpmath.matrix([mpmath.mpf(v) for v in b]))
    return [float(v) for v in x]


def eig_desc(a):
    e = mpmath.eigsy(mpm(a), eigvals_only=True)
    return sorted((float(v) for v in e), reverse=True)


def solve_tol(a, x, c=None):
    """c * eps * cond_2(A) * ||x||_inf with c = 8 n."""
    n = len(a)
    c = 8 * n if c is None else c
    return c * EPS * cond2(a) * max(abs(v) for v in x)


def eig_tol(a):
    """16 n eps ||A||_2 (Weyl bound for a backward-stable symmetric solver)."""
    return 16 * len(a) * EPS * svals(a)[0]


def fr_solve(a, b):
    """Exact Gauss-Jordan on Fractions."""
    n = len(a)
    m = [[F(v) for v in row] + [F(b[i])] for i, row in enumerate(a)]
    for k in range(n):
        p = next(i for i in range(k, n) if m[i][k] != 0)
        m[k], m[p] = m[p], m[k]
        for i in range(n):
            if i != k and m[i][k] != 0:
                f = m[i][k] / m[k][k]
                m[i] = [u - f * w for u, w in zip(m[i], m[k])]
    return [float(m[i][n] / m[i][i]) for i in range(n)]


def fr_cov(rows):
    n, d = len(rows), len(rows[0])
    mean = [sum(F(r[j]) for r in rows) / n for j in range(d)]
    return [[float(sum((F(r[i]) - mean[i]) * (F(r[j]) - mean[j]) for r in rows) / (n - 1))
             for j in range(d)] for i in range(d)]


def fr_gram(a):
    m, n = len(a), len(a[0])
    return [[float(sum(F(a[k][i]) * F(a[k][j]) for k in range(m))) for j in range(n)] for i in range(n)]


def m_norm(v):
    return float(mpmath.sqrt(mpmath.fsum(mpmath.mpf(x) ** 2 for x in v)))


def m_dot(a, b):
    return float(mpmath.fsum(mpmath.mpf(x) * mpmath.mpf(y) for x, y in zip(a, b)))


def m_angle(a, b):
    """atan2(|a x b|, a.b) through the Lagrange identity, at 60 digits."""
    a = [mpmath.mpf(x) for x in a]
    b = [mpmath.mpf(x) for x in b]
    d = mpmath.fsum(x * y for x, y in zip(a, b))
    na2 = mpmath.fsum(x * x for x in a)
    nb2 = mpmath.fsum(x * x for x in b)
    cr = mpmath.sqrt(max(na2 * nb2 - d * d, 0))
    return float(mpmath.atan2(cr, d))


def m_cos(a, b):
    a = [mpmath.mpf(x) for x in a]
    b = [mpmath.mpf(x) for x in b]
    return float(mpmath.fsum(x * y for x, y in zip(a, b))
                 / mpmath.sqrt(mpmath.fsum(x * x for x in a) * mpmath.fsum(x * x for x in b)))


def m_mink(a, b, p):
    s = mpmath.fsum(abs(mpmath.mpf(x) - mpmath.mpf(y)) ** p for x, y in zip(a, b))
    return float(s ** (mpmath.mpf(1) / p))


def fr_reject(a, b):
    k = sum(F(x) * F(y) for x, y in zip(a, b)) / sum(F(y) ** 2 for y in b)
    return [float(F(x) - k * F(y)) for x, y in zip(a, b)]


def fr_project(a, b):
    k = sum(F(x) * F(y) for x, y in zip(a, b)) / sum(F(y) ** 2 for y in b)
    return [float(k * F(y)) for y in b]


def fr_reflect(v, n):
    k = 2 * sum(F(x) * F(y) for x, y in zip(v, n)) / sum(F(y) ** 2 for y in n)
    return [float(F(x) - k * F(y)) for x, y in zip(v, n)]


def fr_cross(a, b):
    a, b = [F(x) for x in a], [F(x) for x in b]
    return [float(a[1] * b[2] - a[2] * b[1]), float(a[2] * b[0] - a[0] * b[2]),
            float(a[0] * b[1] - a[1] * b[0])]


def fr_triple(a, b, c):
    a, b, c = ([F(x) for x in v] for v in (a, b, c))
    return float(a[0] * (b[1] * c[2] - b[2] * c[1]) + a[1] * (b[2] * c[0] - b[0] * c[2])
                 + a[2] * (b[0] * c[1] - b[1] * c[0]))


def m_rot(v, t):
    t = mpmath.mpf(t)
    c, s = mpmath.cos(t), mpmath.sin(t)
    x, y = mpmath.mpf(v[0]), mpmath.mpf(v[1])
    return [float(x * c - y * s), float(x * s + y * c)]


def lstsq_ref(a, b):
    """numpy.linalg.lstsq (SVD, minimum norm) and the LS forward-error tolerance."""
    A = np.array(a, float)
    bb = np.array(b, float)
    x, *_ = np.linalg.lstsq(A, bb, rcond=None)
    s = np.linalg.svd(A, compute_uv=False)
    r = float(np.linalg.norm(A @ x - bb))
    rank = int((s > s[0] * max(A.shape) * EPS).sum())
    k = s[0] / s[rank - 1]
    xn = float(np.linalg.norm(x))
    tol = 8 * max(A.shape) * EPS * (k * xn + k * k * r / s[0])
    return x.tolist(), r, tol


def _ok(run, op, args):
    kind, val = run(op, args)
    return val if kind == "ok" else None


# --------------------------------------------------------------------------
# value cases
# --------------------------------------------------------------------------

CASES = []

# ---- vec: exact elementwise ops (dyadic inputs: results are exact) ---------
CASES += [
    ("vec.add", [[1, 2.5, -3], [4, -0.5, 3]], [5.0, 2.0, 0.0], 0.0),
    ("vec.add", [[0.1], [0.2]], [0.1 + 0.2], 0.0),  # one IEEE rounding, as in numpy
    ("vec.add", [[1e308, -1e308], [-1e308, 1e308]], [0.0, 0.0], 0.0),
    ("vec.sub", [[1, 2, 3], [4, 6, 3]], [-3.0, -4.0, 0.0], 0.0),
    ("vec.sub", [[1e-300], [1e-300]], [0.0], 0.0),
    ("vec.sub", [[0.75, -2], [0.25, 2]], [0.5, -4.0], 0.0),
    ("vec.scale", [[1, -2, 3], 2.5], [2.5, -5.0, 7.5], 0.0),
    ("vec.scale", [[1e300, 1], 1e-300], [1e300 * 1e-300, 1e-300], 0.0),
    ("vec.scale", [[4, 8], 0], [0.0, 0.0], 0.0),
    ("vec.hadamard", [[1, 2, 3], [4, 5, 6]], [4.0, 10.0, 18.0], 0.0),
    ("vec.hadamard", [[0.5, -1], [0.5, -1]], [0.25, 1.0], 0.0),
    ("vec.hadamard", [[1e200, 1e-200], [1e-200, 1e200]], [1e200 * 1e-200, 1e-200 * 1e200], 0.0),
    ("vec.negate", [[1, -2, 3.5]], [-1.0, 2.0, -3.5], 0.0),
    ("vec.negate", [[1e308]], [-1e308], 0.0),
    ("vec.negate", [[0]], [0.0], 0.0),
    ("vec.abs", [[1, -2, -3.5]], [1.0, 2.0, 3.5], 0.0),
    ("vec.abs", [[-1e-320]], [1e-320], 0.0),
    ("vec.abs", [[-1e308, 0]], [1e308, 0.0], 0.0),
    ("vec.sum", [[1, 2, 3, 4]], 10.0, 0.0),
    ("vec.sum", [[0.5, 0.25, -0.125]], 0.625, 0.0),
    ("vec.sum", [[1e308, -1e308, 5]], 5.0, 0.0),
    ("vec.dot", [[1, 2, 3], [4, 5, 6]], 32.0, 0.0),
    ("vec.dot", [[1, 0], [0, 1]], 0.0, 0.0),
    ("vec.dot", [[1.5, -2], [2, 0.75]], 1.5, 0.0),
    ("vec.cross3", [[1, 0, 0], [0, 1, 0]], [0.0, 0.0, 1.0], 0.0),
    ("vec.cross3", [[1, 2, 3], [4, 5, 6]], fr_cross([1, 2, 3], [4, 5, 6]), 0.0),
    ("vec.cross3", [[2, 4, 6], [1, 2, 3]], [0.0, 0.0, 0.0], 0.0),
    ("vec.cross3", [[0.5, -1.5, 2], [3, 0.25, -1]], fr_cross([0.5, -1.5, 2], [3, 0.25, -1]), 0.0),
    ("vec.triple3", [[1, 0, 0], [0, 1, 0], [0, 0, 1]], 1.0, 0.0),
    ("vec.triple3", [[2, 0, 0], [0, 3, 0], [0, 0, 4]], 24.0, 0.0),
    ("vec.triple3", [[1, 2, 0], [3, 4, 0], [5, 6, 0]], 0.0, 0.0),
    ("vec.triple3", [[1, 2, 3], [4, 5, 6], [7, 8, 10]], fr_triple([1, 2, 3], [4, 5, 6], [7, 8, 10]), 0.0),
    ("vec.manhattan", [[1, 2, 3], [4, 6, 3]], 7.0, 0.0),
    ("vec.manhattan", [[0, 0], [-3, 4]], 7.0, 0.0),
    ("vec.manhattan", [[1.5, -2.5], [0.5, 2.5]], 6.0, 0.0),
    ("vec.chebyshev", [[1, 2, 3], [4, 6, 3]], 4.0, 0.0),
    ("vec.chebyshev", [[0, 0], [-3, 4]], 4.0, 0.0),
    ("vec.chebyshev", [[], []], 0.0, 0.0),
    ("vec.lerp", [[0, 0], [10, 20], 0.25], [2.5, 5.0], 0.0),
    ("vec.lerp", [[1, 2], [3, 6], -1], [-1.0, -2.0], 0.0),
    ("vec.lerp", [[1, 2], [3, 6], 2], [5.0, 10.0], 0.0),
    ("vec.lerp", [[1, -1], [5, 3], 0], [1.0, -1.0], 0.0),
]

# ---- vec: rounded ops (references at 60 digits) ----------------------------
for v in ([3, 4], [1, 2, 3, 4, 5], [0.1, 0.2, 0.3], [1e150, 1e150], [1e-150, 2e-150]):
    CASES.append(("vec.norm", [v], m_norm(v), 4 * EPS * m_norm(v)))
for a, b in (([1, 2, 3], [4, 6, 3]), ([0, 0], [-3, 4]), ([0.1, 0.7], [0.3, -0.2]), ([1e150], [-1e150])):
    d = m_norm([x - y for x, y in zip(a, b)])
    CASES.append(("vec.distance", [a, b], d, 4 * EPS * d))
for a, b in (([1, 2, 3], [4, 5, 6]), ([1, 0], [0, 1]), ([1, 0], [-1, 0]), ([0.3, -0.7, 2], [1, 1, 1])):
    CASES.append(("vec.cosine", [a, b], m_cos(a, b), 4 * EPS))
for v in ([3, 4], [1, 1, 1], [-2, 0, 0, 5], [1e150, 1e150]):
    n = m_norm(v)
    CASES.append(("vec.normalize", [v], [x / n for x in v], 4 * EPS))
for a, b in (([1, 0], [0, 1]), ([1, 1], [1, 0]), ([1, 2, 3], [4, 5, 6]), ([1, 0], [-1, 1]), ([2, 0], [-1, 0])):
    # angles well away from 0 and pi, where acos is well conditioned
    CASES.append(("vec.angle", [a, b], m_angle(a, b), 4 * EPS))
for a, b in (([3, 4], [1, 0]), ([1, 2, 3], [1, 1, 1]), ([1, 2], [3, 4]), ([5, 0], [2, 0])):
    CASES.append(("vec.reject", [a, b], fr_reject(a, b), 4 * EPS * m_norm(a)))
for v, n in (([1, -1], [0, 1]), ([2, 3, 4], [1, 1, 0]), ([-5, 0.5, 2, 7], [1, 2, 3, 4]), ([1, 2], [1, 2])):
    CASES.append(("vec.reflect", [v, n], fr_reflect(v, n), 8 * EPS * m_norm(v)))
for a, b, p in (([1, 2, 3], [4, 6, 3], 1), ([0, 0], [-3, 4], 2), ([1, 2, 3], [4, 6, 3], 3),
                ([1.5, -2.5, 0.25, 9], [0.5, 2.5, 0.25, -1], 2.5)):
    w = m_mink(a, b, p)
    CASES.append(("vec.minkowski", [a, b, p], w, 16 * EPS * w))
for v, t in (([1, 0], math.pi / 2), ([3, -7], 1.234), ([1, 1], -math.pi / 4), ([2, 0], math.pi)):
    CASES.append(("vec.rotate2d", [v, t], m_rot(v, t), 4 * EPS * m_norm(v)))

# ---- linalg.solve: well-, ill-conditioned (Hilbert, Vandermonde) ----------
_SOLVE = [
    ([[2, 1], [1, -1]], [5, 1]),
    ([[0, 1], [2, 3]], [1, 5]),                          # needs a row swap
    ([[4, -2, 1], [-2, 4, -2], [1, -2, 4]], [11, -16, 17]),
    ([[1e20, 0], [0, 1e20]], [1e20, 2e20]),            # large scale, cond 1
    ([[3, 1, 0, 0], [1, 3, 1, 0], [0, 1, 3, 1], [0, 0, 1, 3]], [1, 2, 3, 4]),
]
for a, b in _SOLVE:
    x = fr_solve(a, b)
    CASES.append(("linalg.solve", [a, b], x, solve_tol(a, x)))
for n in (6, 8, 10):                                    # cond 1.5e7 .. 1.6e13
    a = hilbert(n)
    b = [1.0] * n
    x = mp_solve(a, b)
    CASES.append(("linalg.solve", [a, b], x, solve_tol(a, x)))
for nodes in ([1, 2, 3, 4, 5, 6], [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7]):
    a = vander(nodes, len(nodes))
    b = [math.sin(i + 1) for i in range(len(nodes))]
    x = mp_solve(a, b)
    CASES.append(("linalg.solve", [a, b], x, solve_tol(a, x)))

# ---- symmetric eigenvalues (descending order) ------------------------------
_SYM = [
    [[2, 1], [1, 2]],
    [[2, -1, 0], [-1, 2, -1], [0, -1, 2]],
    [[2, 0, 0], [0, 2, 0], [0, 0, 1]],                  # repeated eigenvalue
    [[1, 1, 1], [1, 1, 1], [1, 1, 1]],                  # 3, 0, 0
    [[1e10, 3e9, 0], [3e9, 2e10, 1e9], [0, 1e9, 5e9]],  # large scale
    [[4, 1, -2, 2], [1, 2, 0, 1], [-2, 0, 3, -2], [2, 1, -2, -1]],
    hilbert(5),
]
for a in _SYM:
    CASES.append(("linalg.eigenvalues_symmetric", [a], eig_desc(a), eig_tol(a)))
for a in _SYM[:4]:
    CASES.append(("linalg.eigen_symmetric", [a], {"values": eig_desc(a)}, eig_tol(a)))

# ---- singular values / svd / spectral norm / pinv ---------------------------
_SV = [
    [[3, 0], [4, 5]],                                   # sqrt 45, sqrt 5
    [[1, 2], [3, 4]],
    [[1, 2], [2, 4], [3, 6]],                           # rank 1: sqrt 70, 0
    [[1, 2, 3], [4, 5, 6]],                             # wide: third value 0
    [[1e-200, 0], [0, 2e-200]],                         # tiny scale (scaled by max|a|)
    [[1e150, 2e150], [3e150, 4e150]],                   # huge scale
]
for a in _SV:
    s = svals(a)
    s = s + [0.0] * (len(a[0]) - len(s))
    tol = 16 * len(a[0]) * EPS * s[0]
    CASES.append(("linalg.singular_values", [a], s, tol))
    CASES.append(("linalg.svd", [a], {"s": s, "residual": 0.0}, max(tol, 16 * len(a[0]) * EPS)))
    CASES.append(("linalg.spectral_norm", [a], s[0], tol))
CASES.append(("linalg.spectral_norm", [[[0, 0], [0, 0]]], 0.0, 0.0))

for a in ([[1, 2], [3, 4]], [[2, 0], [0, 1e-3]], [[4, -2, 1], [-2, 4, -2], [1, -2, 4]]):
    inv = [[float(v) for v in row] for row in (mpm(a) ** -1).tolist()]
    flat = [v for r in inv for v in r]
    # tol 1e-14 makes the Jacobi sweep converge fully (see KNOWN_DEFECTS for the default 1e-10)
    CASES.append(("linalg.pinv", [a, 1e-14], inv, solve_tol(a, flat)))
    if a != [[4, -2, 1], [-2, 4, -2], [1, -2, 4]]:
        CASES.append(("linalg.pinv", [a], inv, solve_tol(a, flat)))
CASES += [
    ("linalg.pinv", [[[1, 2], [2, 4]]], [[0.04, 0.08], [0.08, 0.16]], 64 * EPS),  # A/||A||_F^2
    ("linalg.pinv", [[[1, 0], [0, 1], [1, 1]]],
     [[2 / 3, -1 / 3, 1 / 3], [-1 / 3, 2 / 3, 1 / 3]], 64 * EPS),
    ("linalg.pinv", [[[0, 0], [0, 0]]], [[0.0, 0.0], [0.0, 0.0]], 0.0),
    ("linalg.pinv", [[[2, 0, 0], [0, 0, 0]]], [[0.5, 0.0], [0.0, 0.0], [0.0, 0.0]], 4 * EPS),
]

# ---- condition number, rank, nullity ----------------------------------------
for a in ([[1, 2], [3, 4]], [[1, 0], [0, 1]], [[1, 0], [0, 1e-11]], [[3, 0], [4, 5]], hilbert(3),
          [[1, 0], [0, 1], [1, 1]]):
    k = cond2(a)
    CASES.append(("linalg.condition_number", [a], k, 16 * EPS * k * k))
CASES += [
    ("linalg.condition_number", [[[1, 2], [2, 4]]], None, 0),          # rank-deficient -> null
    ("linalg.condition_number", [[[0, 0], [0, 0]]], None, 0),
    ("linalg.condition_number", [[[1, 0], [0, 1e-13]]], None, 0),      # s_min <= 1e-12 s_max -> null
    ("linalg.condition_number", [[[1, 0], [0, 1e-13]], 1e-14], 1e13, 1e13 * 1e-15),
]
_Q3 = np.linalg.qr(np.random.default_rng(1).standard_normal((3, 3)))[0]
A9 = (_Q3 @ np.diag([1, 1e-9, 0.5]) @ _Q3.T).tolist()   # singular values 1, 0.5, 1e-9
CASES += [
    ("linalg.rank", [[[1, 2], [2, 4]]], 1, 0),
    ("linalg.rank", [[[1, 0, 0], [0, 1, 0], [0, 0, 1]]], 3, 0),
    ("linalg.rank", [[[0, 0], [0, 0]]], 0, 0),
    ("linalg.rank", [[[1, 2, 3], [4, 5, 6], [7, 8, 9]], 1e-7], 2, 0),
    ("linalg.rank", [A9], 3, 0),                        # 1e-9 > 1e-10 relative cut
    ("linalg.rank", [A9, 1e-8], 2, 0),
    ("linalg.rank", [hilbert(4)], 4, 0),
    ("linalg.nullity", [[[1, 2, 3], [2, 4, 6]]], 2, 0),
    ("linalg.nullity", [[[1, 0], [0, 1]]], 0, 0),
    ("linalg.nullity", [[[0, 0, 0], [0, 0, 0]]], 3, 0),
    ("linalg.nullity", [[[1, 2, 3], [4, 5, 6], [7, 8, 9]], 1e-7], 1, 0),
]

# ---- covariance, centring, gram, PCA ----------------------------------------
for rows in ([[1, 2], [3, 4], [5, 7]], [[1, 2, 3], [2, 4, 7], [0, 1, 1], [5, 5, 5]], [[0.1, 1e3], [0.2, 2e3]]):
    cov = fr_cov(rows)
    CASES.append(("linalg.covariance", [rows], cov, 8 * EPS * max(abs(v) for r in cov for v in r)))
for rows in ([[1, 2], [3, 6]], [[5]], [[1, 2, 3], [2, 4, 7], [0, 1, 1], [5, 5, 5]]):
    d = len(rows[0])
    mean = [float(sum(F(r[j]) for r in rows) / len(rows)) for j in range(d)]
    data = [[float(F(r[j]) - sum(F(q[j]) for q in rows) / len(rows)) for j in range(d)] for r in rows]
    CASES.append(("linalg.center_columns", [rows], {"mean": mean, "data": data}, 8 * EPS * 10))
for a in ([[1, 2], [3, 4], [5, 6]], [[1, 0], [0, 1]], [[0.5, -1, 2]], [[1e100, 1], [1, 1e-100]]):
    g = fr_gram(a)
    CASES.append(("linalg.gram", [a], g, 4 * EPS * max(abs(v) for r in g for v in r)))
for rows in ([[1, 2], [3, 4], [5, 7]], [[1e6, 2e6], [3e6, 1e6], [5e6, 7e6]],
             [[1, 2, 3], [2, 4, 7], [0, 1, 1], [5, 5, 5]]):
    ev = eig_desc(fr_cov(rows))
    tol = eig_tol(fr_cov(rows))
    tot = sum(max(v, 0) for v in ev)
    CASES.append(("linalg.pca", [rows], {"values": ev, "ratio": [max(v, 0) / tot for v in ev]}, tol))
    CASES.append(("linalg.pca", [rows, 1], {"values": ev[:1]}, tol))

# ---- least squares (numpy.linalg.lstsq parity) ------------------------------
_LS = [
    ([[1, 0], [0, 1], [1, 1]], [1, 2, 4]),              # overdetermined, x = [4/3, 7/3]
    ([[1, 1], [1, 1], [1, 1]], [1, 2, 3]),              # rank-deficient: min-norm [1, 1]
    ([[1, 2], [2, 4]], [1, 1]),                         # singular square, inconsistent
    ([[2, 1], [1, -1]], [5, 1]),                        # square full rank = solve
    ([[1, 1], [1, 2], [1, 3], [1, 4]], [6, 5, 7, 10]),  # line fit: 3.5 + 1.4 t
    (vander([i / 10 for i in range(11)], 6), [1, 2, 0, 3, 1, 4, 2, 5, 3, 1, 2]),  # cond 3.1e3
]
for a, b in _LS:
    x, r, tol = lstsq_ref(a, b)
    CASES.append(("linalg.least_squares", [a, b], {"x": x, "residual": r}, tol))

# ---- projections and quotients ----------------------------------------------
for x, b in (([3, 4], [1, 0]), ([1, 2, 3], [1, 1, 1]), ([1, 2], [3, 4]), ([2, 0], [0, 5])):
    CASES.append(("linalg.project", [x, b], fr_project(x, b), 4 * EPS * m_norm(x)))
for a, x, w in (([[2, 1], [1, 3]], [1, 1], 3.5), ([[2, 0], [0, 3]], [1, 0], 2.0),
                ([[1, 2], [3, 4]], [1, 1], 5.0), ([[2, 1], [1, 3]], [1, -2], 2.0)):
    CASES.append(("linalg.rayleigh_quotient", [a, x], w, 4 * EPS * abs(w)))
_R = [[math.cos(0.3), -math.sin(0.3)], [math.sin(0.3), math.cos(0.3)]]
CASES += [
    ("linalg.orthogonality_error", [[[1, 0], [0, 1]]], 0.0, 0.0),
    ("linalg.orthogonality_error", [[[1, 0], [0, 1], [0, 0]]], 0.0, 0.0),
    ("linalg.orthogonality_error", [[[1, 1], [0, 1]]], math.sqrt(3), 4 * EPS),
    ("linalg.orthogonality_error", [[[2, 0], [0, 2]]], 3 * math.sqrt(2), 8 * EPS),
    ("linalg.orthogonality_error", [_R], 0.0, 4 * EPS),
    ("linalg.reconstruction_error", [[[1, 2], [3, 4]], [[1, 2], [3, 5]]], 1 / math.sqrt(30), 4 * EPS),
    ("linalg.reconstruction_error", [[[1, 2], [3, 4]], [[1, 2], [3, 4]]], 0.0, 0.0),
    ("linalg.reconstruction_error", [[[3, 4]], [[0, 0]]], 1.0, 0.0),
    ("linalg.reconstruction_error", [[[1e200, 0]], [[0, 1e200]]], math.sqrt(2), 4 * EPS),
]
for a in ([[1, 2], [3, 4], [5, 6]], [[1, 2], [2, 4]], [[2, 1], [1, 3]]):
    zero = {"a_pa": 0.0, "p_ap": 0.0, "ap_sym": 0.0, "pa_sym": 0.0}
    k = cond2(a) if svals(a)[-1] > 1e-12 else 1.0
    CASES.append(("linalg.moore_penrose_error", [a], zero, 64 * EPS * k * svals(a)[0] ** 2))

# ---- power iteration (dominant eigenvalue) ----------------------------------
# value is accurate to the residual guard tol (1 + |l|) times the eigenvalue
# condition number; 1e-10 default tol, so 1e-8 absolute is honest.
CASES += [
    ("linalg.power_iteration", [[[2, 1], [1, 2]]], {"value": 3.0}, 1e-12),        # symmetric: Jacobi
    ("linalg.power_iteration", [[[-5, 0], [0, 1]]], {"value": -5.0}, 1e-12),
    ("linalg.power_iteration", [[[1, 0, 0], [0, 5, 0], [0, 0, 3]]], {"value": 5.0}, 1e-12),
    ("linalg.power_iteration", [[[4, 1], [2, 3]]], {"value": 5.0}, 1e-8),          # non-symmetric
    ("linalg.power_iteration", [[[2, 1], [0, 1]]], {"value": 2.0}, 1e-8),
    ("linalg.power_iteration", [[[4, 1], [2, 3]], 1e-13], {"value": 5.0}, 1e-11),
    # nilpotent: x1 = e1 is an exact eigenvector of the (only) eigenvalue 0
    ("linalg.power_iteration", [[[0, 1], [0, 0]]], {"value": 0.0, "residual": 0.0}, 0.0),
]

# --------------------------------------------------------------------------
# error contract
# --------------------------------------------------------------------------

ERRORS = [
    # vec
    ("vec.add", [[1], [1, 2]], "SHAPE"),
    ("vec.add", [[1, "a"], [1, 2]], "TYPE"),
    ("vec.add", [[1, 2]], "ARG"),
    ("vec.add", [[1e308], [1e308]], "NONFINITE"),
    ("vec.sub", [[-1e308], [1e308]], "NONFINITE"),
    ("vec.scale", [[1], "x"], "TYPE"),
    ("vec.scale", [[1e300], 1e10], "NONFINITE"),
    ("vec.dot", [[1e200], [1e200]], "NONFINITE"),       # 1e400 is not representable
    ("vec.dot", [[1, 2], [1]], "SHAPE"),
    ("vec.norm", [[1], [2]], "ARG"),
    ("vec.norm", [{"x": 1}], "TYPE"),
    ("vec.sum", [[1e308, 1e308]], "NONFINITE"),
    ("vec.sum", [[0] * 100_001], "LIMIT"),
    ("vec.cosine", [[0, 0], [1, 0]], "DOMAIN"),
    ("vec.angle", [[0, 0], [1, 0]], "DOMAIN"),
    ("vec.angle", [[], []], "DOMAIN"),
    ("vec.normalize", [[0, 0]], "DOMAIN"),
    ("vec.normalize", [[]], "EMPTY"),
    ("vec.reject", [[1, 2], [0, 0]], "DOMAIN"),
    ("vec.reflect", [[1, 2], [0, 0]], "DOMAIN"),
    ("vec.cross3", [[1, 2], [3, 4]], "SHAPE"),
    ("vec.cross3", [[1, 2, 3], [3, 4]], "SHAPE"),
    ("vec.triple3", [[1, 0], [0, 1], [0, 0]], "SHAPE"),
    ("vec.triple3", [[1, 0, 0], [0, 1, 0]], "ARG"),
    ("vec.minkowski", [[1], [2], 0.5], "DOMAIN"),
    ("vec.minkowski", [[1], [2]], "ARG"),
    ("vec.lerp", [[1], [2, 3], 0.5], "SHAPE"),
    ("vec.lerp", [[1], [2], "t"], "TYPE"),
    ("vec.rotate2d", [[1, 2, 3], 1], "SHAPE"),
    ("vec.rotate2d", [[1, 2]], "ARG"),
    ("vec.manhattan", [[1, 2], [1]], "SHAPE"),
    ("vec.chebyshev", [[1, 2], [1]], "SHAPE"),
    ("vec.hadamard", [[1e200], [1e200]], "NONFINITE"),
    ("vec.negate", [[1, None]], "TYPE"),
    ("vec.abs", [[], []], "ARG"),
    ("vec.distance", [[1, 2], [1]], "SHAPE"),
    # linalg.solve: singular / near-singular contract
    ("linalg.solve", [[[1, 2], [2, 4]], [3, 6]], "DOMAIN"),             # exactly singular
    ("linalg.solve", [[[0, 0], [0, 0]], [0, 0]], "DOMAIN"),
    ("linalg.solve", [hilbert(11), [1] * 11], "DOMAIN"),              # cond 5.2e14: pivot test fires
    ("linalg.solve", [hilbert(12), [1] * 12], "DOMAIN"),              # cond 1.7e16 > 1/eps
    ("linalg.solve", [[[1, 1e-15], [1e-15, 1e-14]], [1, 1]], "DOMAIN"),  # pivot 1e-14 <= 128 eps
    ("linalg.solve", [[[1e-10]], [1e300]], "NONFINITE"),
    ("linalg.solve", [[[1, 2, 3]], [1]], "SHAPE"),
    ("linalg.solve", [[[1, 2], [3, 4]], [1, 2, 3]], "SHAPE"),
    ("linalg.solve", [[[1, 2], [3, 4]]], "ARG"),
    ("linalg.solve", [[[1, "a"], [3, 4]], [1, 2]], "TYPE"),
    ("linalg.solve", [[], []], "SHAPE"),
    # eigen
    ("linalg.eigen_symmetric", [[[1, 2], [3, 4]]], "DOMAIN"),
    ("linalg.eigen_symmetric", [[[1, 2, 3], [2, 1, 3]]], "SHAPE"),
    ("linalg.eigen_symmetric", [[[1, 2], [2, 1]], 0], "DOMAIN"),
    ("linalg.eigen_symmetric", [[[1, 2], [2, 1]], 1e-12, 0], "DOMAIN"),
    ("linalg.eigen_symmetric", [[[1, 2], [2, 1]], 1e-12, 1], "NO_CONVERGE"),
    ("linalg.eigen_symmetric", [[[1, 2], [2, 1]], 1e-12, 1.5], "TYPE"),
    ("linalg.eigenvalues_symmetric", [[[1, 2], [3, 4]]], "DOMAIN"),
    ("linalg.eigenvalues_symmetric", [], "ARG"),
    # svd family
    ("linalg.svd", [[[1]], -1], "DOMAIN"),
    ("linalg.svd", [[[1, 2], [3]]], "SHAPE"),
    ("linalg.svd", [[]], "SHAPE"),
    ("linalg.svd", [[[1, None]]], "TYPE"),
    ("linalg.svd", [[[0] * 65]], "SHAPE"),
    ("linalg.singular_values", [[[1]], 0], "DOMAIN"),
    ("linalg.pinv", [[[1]], 0], "DOMAIN"),
    ("linalg.pinv", [[[1]], 1, 2], "ARG"),
    ("linalg.condition_number", [[[1]], -1], "DOMAIN"),
    ("linalg.rank", [[[1]], 0], "DOMAIN"),
    ("linalg.nullity", [[[1]], 0], "DOMAIN"),
    ("linalg.spectral_norm", [[[1, 2], [3, 4]], 1], "ARG"),
    ("linalg.moore_penrose_error", [[[1]], 0], "DOMAIN"),
    # statistics shape
    ("linalg.covariance", [[[1, 2]]], "SHAPE"),
    ("linalg.pca", [[[1, 2], [3, 4]], 3], "SHAPE"),
    ("linalg.pca", [[[1, 2], [3, 4]], 0], "SHAPE"),
    ("linalg.pca", [[[1, 2], [3, 4]], 1.5], "TYPE"),
    ("linalg.pca", [[[1, 2]]], "SHAPE"),
    ("linalg.center_columns", [[[1, 2], [3]]], "SHAPE"),
    ("linalg.gram", ["x"], "TYPE"),
    # least squares / projections
    ("linalg.least_squares", [[[1, 0], [0, 1]], [1, 2, 3]], "SHAPE"),
    ("linalg.least_squares", [[[1, 0], [0, 1]]], "ARG"),
    ("linalg.least_squares", [[[1, 0], [0, 1]], []], "SHAPE"),
    ("linalg.project", [[3, 4], [1, 0, 0]], "SHAPE"),
    ("linalg.project", [[3, 4], [0, 0]], "DIV0"),
    ("linalg.rayleigh_quotient", [[[2, 1], [1, 3]], [0, 0]], "DIV0"),
    ("linalg.rayleigh_quotient", [[[2, 1], [1, 3]], [1, 1, 1]], "SHAPE"),
    ("linalg.rayleigh_quotient", [[[1, 2, 3], [4, 5, 6]], [1, 1]], "SHAPE"),
    ("linalg.orthogonality_error", [[[1, 0], [0, 1]], 1], "ARG"),
    ("linalg.reconstruction_error", [[[1, 2]], [[1, 2], [3, 4]]], "SHAPE"),
    # power iteration
    ("linalg.power_iteration", [[[2, 0], [0, -2]]], "NO_CONVERGE"),     # |l| tie
    ("linalg.power_iteration", [[[0, 0], [0, 0]]], "NO_CONVERGE"),
    ("linalg.power_iteration", [[[0, 1], [-1, 0]]], "NO_CONVERGE"),     # complex pair
    ("linalg.power_iteration", [[[1, 2, 3], [4, 5, 6]]], "SHAPE"),
    ("linalg.power_iteration", [[[1, 2], [2, 1]], 0], "DOMAIN"),
]


# --------------------------------------------------------------------------
# properties
# --------------------------------------------------------------------------

def _rand_mat(rng, m, n, scale=1.0):
    return [[rng.uniform(-1, 1) * scale for _ in range(n)] for _ in range(m)]


def prop_solve_random(run):
    """Random well-conditioned systems: forward error <= 8 n eps cond ||x||."""
    rng = random.Random(24)
    fails = []
    for n in (2, 3, 5, 8, 12):
        for _ in range(3):
            a = _rand_mat(rng, n, n)
            b = [rng.uniform(-1, 1) for _ in range(n)]
            want = np.linalg.solve(np.array(a), np.array(b)).tolist()
            k = float(np.linalg.cond(np.array(a)))
            if k > 1e6:
                continue
            got = _ok(run, "linalg.solve", [a, b])
            tol = 8 * n * EPS * k * max(abs(v) for v in want) * 2  # numpy is itself off by <= the bound
            if got is None or max(abs(g - w) for g, w in zip(got, want)) > tol:
                fails.append(f"solve n={n}: {got} vs {want} tol {tol:.3g}")
    return fails


def prop_eigen_decomposition(run):
    """A V = V diag(values), V^T V = I, values = numpy eigvalsh (descending)."""
    rng = random.Random(7)
    fails = []
    for n in (2, 3, 5, 8):
        for scale in (1.0, 1e3):
            m = np.array(_rand_mat(rng, n, n, scale))
            a = ((m + m.T) / 2).tolist()
            got = _ok(run, "linalg.eigen_symmetric", [a])
            if got is None:
                fails.append(f"eigen n={n} scale={scale}: error")
                continue
            A = np.array(a)
            vals = np.array(got["values"])
            V = np.array(got["vectors"])
            nrm = np.linalg.norm(A, 2)
            want = np.sort(np.linalg.eigvalsh(A))[::-1]
            if np.max(np.abs(vals - want)) > 16 * n * EPS * nrm:
                fails.append(f"eigvals n={n}: {vals} vs {want}")
            if list(vals) != sorted(vals, reverse=True):
                fails.append(f"eigvals not descending: {vals}")
            # Jacobi stops at max|offdiag| <= tol = 1e-12 (absolute): residual <= n tol on top of rounding
            if np.linalg.norm(A @ V - V * vals) > 16 * n * EPS * nrm + n * 1e-12:
                fails.append(f"AV-VL n={n}: {np.linalg.norm(A @ V - V * vals):.3g}")
            if np.linalg.norm(V.T @ V - np.eye(n)) > 16 * n * EPS:
                fails.append(f"V^T V n={n}: {np.linalg.norm(V.T @ V - np.eye(n)):.3g}")
    return fails


def prop_svd_invariants(run):
    """U S V^T = A, V orthogonal, U columns orthonormal, s = numpy s.

    Full-column-rank inputs with cond <= 1e3, tol = 1e-14 so that the Jacobi
    sweep converges. The bound is the engine's algorithmic one: an SVD built from
    the eigenvectors of A^T A has U errors ~ eps cond^2 (normal equations), not
    the eps cond of numpy's bidiagonal SVD; the cases where that difference is
    large are in KNOWN_DEFECTS."""
    rng = random.Random(11)
    fails = []
    for m, n in ((3, 3), (5, 3), (4, 2), (6, 4)):
        for _ in range(3):
            a = _rand_mat(rng, m, n)
            A = np.array(a)
            s_np = np.linalg.svd(A, compute_uv=False)
            if s_np[0] / s_np[-1] > 1e3:
                continue
            got = _ok(run, "linalg.svd", [a, 1e-14])
            if got is None:
                fails.append(f"svd {m}x{n}: error")
                continue
            U, s, Vt = np.array(got["u"]), np.array(got["s"]), np.array(got["vt"])
            # normal-equation SVD: singular values accurate to eps s_max^2 / s_i
            k = s_np[0] / s_np[-1]
            tol = 16 * n * EPS * s_np[0] * k
            if np.max(np.abs(s - s_np)) > tol:
                fails.append(f"s {m}x{n}: {s} vs {s_np}")
            if np.linalg.norm(U @ np.diag(s) @ Vt - A) > tol * 4:
                fails.append(f"USV^T {m}x{n}: {np.linalg.norm(U @ np.diag(s) @ Vt - A):.3g}")
            if np.linalg.norm(Vt @ Vt.T - np.eye(n)) > 16 * n * EPS:
                fails.append(f"V orth {m}x{n}")
            if np.linalg.norm(U.T @ U - np.eye(n)) > 16 * n * EPS * k * k:
                fails.append(f"U orth {m}x{n}: {np.linalg.norm(U.T @ U - np.eye(n)):.3g}")
            if got["residual"] > 16 * n * EPS:
                fails.append(f"residual {m}x{n}: {got['residual']}")
    return fails


def prop_pinv_least_squares(run):
    """pinv = numpy.linalg.pinv and least_squares = lstsq on full-column-rank inputs.

    tol = 1e-14 (Jacobi fully converged) and the normal-equation bound eps cond^2;
    wide matrices and the default tol are KNOWN_DEFECTS."""
    rng = random.Random(5)
    fails = []
    for m, n in ((4, 2), (6, 3), (3, 3), (5, 5)):
        for _ in range(3):
            a = _rand_mat(rng, m, n)
            A = np.array(a)
            k = np.linalg.cond(A)
            if k > 100:
                continue
            P = np.linalg.pinv(A)
            got = _ok(run, "linalg.pinv", [a, 1e-14])
            tol = 16 * max(m, n) * EPS * k * k * np.max(np.abs(P))
            if got is None or np.max(np.abs(np.array(got) - P)) > tol:
                fails.append(f"pinv {m}x{n}: diff {None if got is None else np.max(np.abs(np.array(got) - P)):.3g} tol {tol:.3g}")
            b = [rng.uniform(-1, 1) for _ in range(m)]
            x, r, ltol = lstsq_ref(a, b)
            ltol = max(ltol, 16 * max(m, n) * EPS * k * k * max(abs(v) for v in x))
            got = _ok(run, "linalg.least_squares", [a, b, 1e-14])
            if got is None or max(abs(g - w) for g, w in zip(got["x"], x)) > ltol or abs(got["residual"] - r) > ltol:
                fails.append(f"lstsq {m}x{n}: {got} vs {x}, {r}")
    return fails


def prop_scale_invariance(run):
    """rank and condition number are invariant under exact power-of-two scaling."""
    fails = []
    for a in ([[1, 2], [3, 4]], [[1, 2], [2, 4]], [[2, -1, 0], [-1, 2, -1], [0, -1, 2]]):
        base_r = _ok(run, "linalg.rank", [a])
        base_c = _ok(run, "linalg.condition_number", [a])
        for e in (-600, -40, 40, 600):
            s = [[math.ldexp(v, e) for v in row] for row in a]
            if _ok(run, "linalg.rank", [s]) != base_r:
                fails.append(f"rank 2^{e}*{a}")
            c = _ok(run, "linalg.condition_number", [s])
            if (c is None) != (base_c is None) or (c is not None and abs(c - base_c) > 1e-12 * base_c):
                fails.append(f"cond 2^{e}*{a}: {c} vs {base_c}")
    return fails


def prop_vec_laws(run):
    """cross is orthogonal to its inputs, triple3 = det, minkowski p=1/2 = manhattan/distance,
    angle and cosine agree, reflect is an isometric involution, lerp endpoints."""
    rng = random.Random(3)
    fails = []
    for _ in range(20):
        a = [rng.randint(-50, 50) for _ in range(3)]
        b = [rng.randint(-50, 50) for _ in range(3)]
        c = [rng.randint(-50, 50) for _ in range(3)]
        cr = _ok(run, "vec.cross3", [a, b])
        if cr != fr_cross(a, b) or m_dot(cr, a) != 0 or m_dot(cr, b) != 0:
            fails.append(f"cross3 {a} {b} -> {cr}")
        if _ok(run, "vec.triple3", [a, b, c]) != fr_triple(a, b, c):
            fails.append(f"triple3 {a} {b} {c}")
        x = [rng.uniform(-10, 10) for _ in range(5)]
        y = [rng.uniform(-10, 10) for _ in range(5)]
        man = _ok(run, "vec.manhattan", [x, y])
        dis = _ok(run, "vec.distance", [x, y])
        if abs(_ok(run, "vec.minkowski", [x, y, 1]) - man) > 8 * EPS * man:
            fails.append(f"minkowski p=1 {x} {y}")
        if abs(_ok(run, "vec.minkowski", [x, y, 2]) - dis) > 8 * EPS * dis:
            fails.append(f"minkowski p=2 {x} {y}")
        ang = _ok(run, "vec.angle", [x, y])
        if abs(ang - m_angle(x, y)) > 1e-15 / max(math.sin(m_angle(x, y)), 1e-3):
            fails.append(f"angle {x} {y}: {ang} vs {m_angle(x, y)}")
        once = _ok(run, "vec.reflect", [x, y])
        twice = _ok(run, "vec.reflect", [once, y])
        if abs(m_norm(once) - m_norm(x)) > 16 * EPS * m_norm(x) or \
                max(abs(p - q) for p, q in zip(twice, x)) > 32 * EPS * m_norm(x):
            fails.append(f"reflect {x} {y}")
        rej = _ok(run, "vec.reject", [x, y])
        if abs(m_dot(rej, y)) > 16 * EPS * m_norm(x) * m_norm(y):
            fails.append(f"reject not orthogonal {x} {y}")
    return fails


PROPERTIES = [
    prop_solve_random,
    prop_eigen_decomposition,
    prop_svd_invariants,
    prop_pinv_least_squares,
    prop_scale_invariance,
    prop_vec_laws,
]


# --------------------------------------------------------------------------
# confirmed engine defects (not in CASES)
# --------------------------------------------------------------------------

_TINY_ROWS = [[1e-7, 2e-7], [3e-7, 1e-7], [5e-7, 7e-7]]
_SING3 = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
_WIDE = [[1, 2, 3, 4], [2, 3, 4, 6]]
_SPD3 = [[4, -2, 1], [-2, 4, -2], [1, -2, 4]]

# Found by this file, fixed in v2.4 (src/fixes_linalg_v2.rs, src/deep_linalg.rs, src/vector.rs,
# src/frame.rs, src/matrix.rs, src/advanced_matrix.rs) and now checked by verify/themes/linalg_fixes.py.
FIXED_IN_V2_4 = [
    # ---- vec: unscaled sums of squares (no hypot-style scaling) -------------
    ("vec.norm", [[1e200, 1e200]], ("err", "NONFINITE"), m_norm([1e200, 1e200]),
     "vector.rs vec.norm: x.iter().map(|v| v*v).sum().sqrt() overflows (1e400) for a representable norm; "
     "scale by max|x| (or hypot fold, as deep_linalg::norm already does)."),
    ("vec.norm", [[1e-200, 1e-200]], ("ok", 0.0), m_norm([1e-200, 1e-200]),
     "vector.rs vec.norm: squares underflow to 0, so a nonzero vector has norm 0. Same fix (scaling)."),
    ("vec.distance", [[1e200], [-1e200]], ("err", "NONFINITE"), 2e200,
     "vector.rs vec.distance: sum of (x-y)^2 overflows; needs the same scaling."),
    ("vec.normalize", [[1e200, 1e200]], ("ok", [0.0, 0.0]), [math.sqrt(0.5), math.sqrt(0.5)],
     "vector.rs normalize: norm() = inf, x/inf = 0, and the finite check passes - a silently wrong zero vector."),
    ("vec.normalize", [[1e-200, 0]], ("err", "DOMAIN"), [1.0, 0.0],
     "vector.rs normalize: norm() underflows to exactly 0 and the zero-vector guard fires on a nonzero vector."),
    ("vec.cosine", [[1e200, 0], [1e200, 0]], ("err", "NONFINITE"), 1.0,
     "vector.rs cosine: d and na*nb overflow; normalise both vectors (divide by max|x|) first."),
    ("vec.cosine", [[1e-200, 0], [1e-200, 0]], ("err", "DOMAIN"), 1.0,
     "vector.rs cosine: na underflows to 0 and the zero-vector DOMAIN guard fires."),
    ("vec.reject", [[1, 1], [1e-200, 0]], ("err", "DOMAIN"), [0.0, 1.0],
     "vector.rs project: b.b underflows to 0 -> DOMAIN guard; rejection is scale-invariant in b."),
    ("vec.reflect", [[1, 1], [1e-200, 0]], ("err", "DOMAIN"), [-1.0, 1.0],
     "vector.rs reflect: n.n underflows to 0 -> DOMAIN; reflection is scale-invariant in n."),
    ("vec.minkowski", [[0], [2], 2000], ("err", "NONFINITE"), 2.0,
     "vector.rs minkowski: |d|^p overflows (2^2000); compute m * (sum (|d|/m)^p)^(1/p) with m = max|d|."),
    # ---- vec: cancellation ------------------------------------------------
    ("vec.angle", [[1, 0], [1, 1e-8]], ("ok", 0.0), m_angle([1, 0], [1, 1e-8]),
     "vector.rs angle: acos(a.b / (|a||b|)); the cosine rounds to 1 for angles below ~1.5e-8 (acos loses "
     "half the digits near 0 and pi). atan2(|a x b|, a.b) (or 2 atan2(|a/|a| - b/|b||, |a/|a| + b/|b||)) is accurate."),
    ("vec.angle", [[1, 0], [-1, 1e-8]], ("ok", math.pi), m_angle([1, 0], [-1, 1e-8]),
     "vector.rs angle: same acos cancellation at the antiparallel end (cosine rounds to -1)."),
    ("vec.sum", [[1e16, 1, -1e16]], ("ok", 0.0), 1.0,
     "vector.rs vec.sum: naive left-to-right sum; stat.sum was moved to Neumaier compensation "
     "(fixes_stats_v2.rs) for exactly this input, vec.sum was not."),
    ("vec.lerp", [[1e16], [1], 1], ("ok", [0.0]), [1.0],
     "vector.rs lerp: a + (b - a) t does not return b at t = 1 when b - a rounds (1 - 1e16 -> -1e16); "
     "(1 - t) a + t b, or the two-sided form, is exact at both endpoints."),
    ("vec.lerp", [[-1e308], [1e308], 0.5], ("err", "NONFINITE"), [0.0],
     "vector.rs lerp: b - a overflows although every point of the segment is representable."),
    ("vec.cross3", [[1e200, 0, 0], [0, 1e200, 0]], ("ok", [0.0, 0.0, None]), ("err", "NONFINITE"),
     "vector.rs cross3: no finite check on the products, so inf goes into json! and serde_json emits null; "
     "every other vec op reports NONFINITE."),
    # ---- linalg.solve -----------------------------------------------------
    ("linalg.solve", [[[1e-20, 0], [0, 1e-20]], [1e-20, 1e-20]], ("err", "DOMAIN"), [1.0, 1.0],
     "math_v14.rs linear_solve: pivot_tol = 64 n eps max(||A||_inf, 1.0); the max(.., 1.0) floor makes the "
     "singularity test absolute for small matrices, so a perfectly conditioned (cond 1) scaled identity is "
     "'singular'. The test should be relative: 64 n eps ||A||_inf."),
    # ---- Jacobi absolute stopping tolerance -------------------------------
    ("linalg.eigenvalues_symmetric", [[[2e-12, 1e-12], [1e-12, 2e-12]]], ("ok", [2e-12, 2e-12]), [3e-12, 1e-12],
     "deep_linalg.rs jacobi_eigen: stops when max|offdiag| <= tol (absolute, default 1e-12) and checks "
     "symmetry absolutely too; for a matrix of scale 1e-12 no rotation is ever done and the diagonal is "
     "returned. The test must be relative to ||A|| (or to sqrt(|a_pp a_qq|)). Same in eigen_symmetric."),
    ("linalg.pca", [_TINY_ROWS], ("ok", {"values": [1.0333333333333333e-13, 3.9999999999999994e-14]}),
     {"values": eig_desc(fr_cov(_TINY_ROWS))},
     "deep_linalg.rs pca_op: jacobi_eigen(cov, 1e-12) on a covariance of scale 1e-13 returns the unrotated "
     "diagonal (components = identity, values = variances); same absolute tolerance as above."),
    # ---- SVD from the normal equations A^T A ------------------------------
    ("linalg.singular_values", [hilbert(6)],
     ("ok", [1.6188998589243386, 0.2423608705752094, 0.01632152131987423, 0.0006157483541464707,
             9.473141533536477e-06, 8.264100378348434e-06]), svals(hilbert(6)),
     "deep_linalg.rs svd_core: s = sqrt(eig(A^T A)) with the Jacobi tol = rank tol 1e-10; eigenvalues of "
     "A^T A below ~1e-10 (s < 1e-5) are not resolved (true 1.26e-5, 1.08e-7). Normal equations square the "
     "condition number; numpy/LAPACK use a one-sided Jacobi or bidiagonal SVD of A itself."),
    ("linalg.condition_number", [hilbert(8)], ("ok", 13043888.735861925), cond2(hilbert(8)),
     "deep_linalg.rs condition_number via svd_core: s_min of A^T A is lost below sqrt(eps) s_max, so "
     "cond saturates near 1e7-1e8 (true 1.53e10). Hilbert(6): 1.4930e7 vs 1.4951e7."),
    ("linalg.rank", [_SING3], ("ok", 3), 2,
     "deep_linalg.rs rank_core: the zero singular value comes out as sqrt(rounding of eig(A^T A)) = "
     "1.29e-7 = 7.7e-9 s_max, far above the 1e-10 relative cut; any rank-deficient matrix whose null "
     "eigenvalue rounds positive is reported full rank (needs tol >~ sqrt(eps))."),
    ("linalg.nullity", [_SING3], ("ok", 0), 1, "deep_linalg.rs nullity_op = cols - rank_core: same cause."),
    ("linalg.condition_number", [_SING3], ("ok", 130317305.0372783), None,
     "deep_linalg.rs condition_number: same spurious s_min = 1.29e-7; a singular matrix gets a finite cond."),
    ("linalg.pinv", [_SING3],
     ("ok", [[-0.6815976827953774, -0.16666666666659732, 0.3543656057345418],
             [0.029862032257462964, 4.850286838831153e-15, -0.042064544802170804],
             [0.48506898387123853, 0.1666666666666083, -0.14563439426566346]]),
     np.linalg.pinv(np.array(_SING3, float)).tolist(),
     "deep_linalg.rs pinv_core: the spurious singular value 1.29e-7 is inverted (1/s = 7.7e6) times a "
     "garbage u column; the result is not the Moore-Penrose inverse."),
    ("linalg.least_squares", [_SING3, [1, 2, 3]],
     ("ok", {"x": [0.048165801075053416, -0.09633160214903974, 0.38149913440746475]}),
     {"x": [-1 / 18, 1 / 9, 5 / 18]},
     "deep_linalg.rs least_squares = pinv_core(A) b: inherits the spurious singular value; the residual is "
     "small but x is not the minimum-norm solution numpy.linalg.lstsq returns."),
    ("linalg.pinv", [_WIDE],
     ("ok", [[9733.477933299862, 14345.21396011369], [-863.8727279825985, -1272.507266854386],
             [9736.477933318056, 14343.2139601405], [-9303.541569236648, -13707.460326580538]]),
     np.linalg.pinv(np.array(_WIDE, float)).tolist(),
     "deep_linalg.rs svd_core always decomposes the n x n A^T A: a full-row-rank wide matrix has n - m zero "
     "singular values, one rounds to 3.5e-8 and is inverted. Wide pinv / least_squares are unreliable; "
     "decompose A A^T (or A itself) when m < n."),
    ("linalg.pinv", [_SPD3],
     ("ok", [[0.3333333333352606, 0.16666666666780972, -5.71515057501415e-13],
             [0.16666666666877322, 0.4166666666666668, 0.16666666666456037],
             [5.712930128964899e-13, 0.16666666666552393, 0.33333333333140647]]),
     [[float(v) for v in row] for row in (mpm(_SPD3) ** -1).tolist()],
     "deep_linalg.rs svd_core: jacobi_tol = tol.max(1e-14), so the rank-cut tol (default 1e-10) is also the "
     "Jacobi stopping tol; eigenvectors stop at ~1e-10/gap and pinv of a cond-2.6 matrix is off by 2e-12 "
     "(bound 8 n eps cond |X| = 5e-15). With tol = 1e-14 the error is 2e-16. Use a fixed eps-level Jacobi tol."),
    # ---- absolute 1e-12 thresholds on scale-invariant quantities -----------
    ("linalg.project", [[1, 0], [1e-7, 0]], ("err", "DIV0"), [1.0, 0.0],
     "deep_linalg.rs project: DIV0 when b.b <= EPS = 1e-12 (absolute); the projection is invariant under "
     "scaling b, only b = 0 is undefined."),
    ("linalg.rayleigh_quotient", [[[2, 0], [0, 3]], [1e-7, 0]], ("err", "DIV0"), 2.0,
     "deep_linalg.rs rayleigh_quotient: DIV0 when x.x <= 1e-12 (absolute); the quotient is scale-invariant in x."),
    ("linalg.reconstruction_error", [[[1e-13]], [[2e-13]]], ("ok", 0.1), 1.0,
     "deep_linalg.rs reconstruction_error divides by max(||R||_F, 1e-12): the relative error of a reference "
     "smaller than 1e-12 is understated (0.1 instead of 1); a zero reference gives ||X|| * 1e12."),
    # ---- power iteration start vector --------------------------------------
    ("linalg.power_iteration", [[[2, -1], [2, -1]]], ("err", "DOMAIN"), {"value": 1.0},
     "deep_linalg.rs power_iteration: the fixed start x0 = (1, 2)/sqrt 5 lies in the null space of this "
     "non-symmetric matrix (eigenvalues 1, 0), ||A x0|| <= 1e-12 and the op returns DOMAIN instead of "
     "restarting from another vector."),
]


def nilpotent_power_iteration(run):
    # Since v2.4 a start vector in the null space is replaced by the next one
    # (it was DOMAIN): the nilpotent [[2, -1], [4, -2]] has eigenvalue 0.
    kind, r = run("linalg.power_iteration", [[[2, -1], [4, -2]]])
    return [] if kind == "ok" and r["value"] == 0.0 else [f"power_iteration nilpotent: {kind} {r}"]


PROPERTIES.append(nilpotent_power_iteration)
