# Yekaterina v2.4.0 — Release Notes

Theme **v2.4 Linear algebra and vectors**. Every `mat`, `linalg`, `vec` and
`frame` operation is now checked against exact, mpmath and numpy references,
with tolerances scaled by the condition number, and 62 defects found that way
are fixed.

## Highlights

- **A correct SVD.** Singular values came from the eigenvalues of A^T A,
  which squares the condition number. The singular matrix
  [[1,2,3],[4,5,6],[7,8,9]] had rank 3 and a wrong pseudoinverse; the
  pseudoinverse of a wide matrix had entries of 1e4; Hilbert(8) had condition
  number 1.3e7 instead of 1.5e10. The SVD is now a one-sided Jacobi
  decomposition of A itself, and rank, nullity, pinv, condition number, least
  squares and PCA follow.
- **No absolute thresholds.** A well-conditioned matrix with small entries
  (1e-16 I) was SINGULAR or had determinant 0. Matrices are scaled by an exact
  power of two first, which leaves every other result bit-for-bit unchanged;
  a determinant is 0 only for an exactly zero pivot, as in numpy.
- **Vectors at any scale.** Norms, distances, cosine similarity, normalize
  (which returned [0, 0] for [1e200, 1e200]), projections and Minkowski
  distances are scaled; the angle between nearly parallel vectors is exact
  (Kahan's formula; it was 0 for 1e-8 rad); overflow is NONFINITE, never null.
- **Better factorisations.** QR stays orthogonal to 1e-14 on Hilbert(10)
  (was 1.8e-4); Jacobi eigenvalues of small symmetric matrices are exact.
- 1,530 operations; still **3 MCP tools**, schema unchanged.

## Behaviour changes

| Call | Before | Now |
|---|---|---|
| `linalg.rank([[1,2,3],[4,5,6],[7,8,9]])` | 3 | 2 |
| `mat.det([[1e-16]])` | 0 | 1e-16 |
| `mat.inverse([[1e-16]])` | SINGULAR | [[1e16]] |
| `vec.normalize([1e200, 1e200])` | [0, 0] | [0.7071, 0.7071] |
| `vec.angle([1, 0], [1, 1e-8])` | 0 | 1e-8 |
| `mat.det([[1,2,3],[4,5,6],[7,8,9]])` | 0 | 6.7e-16 (rounding, as numpy) |

## Verification

All CI gates on the release commit, including four new reference files
(`verify/themes/linalg_*.py`: 593 value cases, 524 error cases, 29
properties), golden 527/527, the frozen full audit, every theme file, the
statistics verifier, `selftest`, the transport check, value-coverage floors
(1,019 of 1,417) and eight discovery gates (linear algebra held-out top-1
72.2 %, top-5 86.1 %). Paired A/B against v2.3.0.

Details: `docs/THEME_LINALG.md` in the source repository.

## License

Apache License 2.0.
