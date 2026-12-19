# Yekaterina v2.4.1 — Release Notes

Completes theme **v2.4 Linear algebra** with the two items the roadmap named
and v2.4.0 deferred: the matrix exponential and 3D rotation helpers.

## Highlights

- **`mat.expm`**: e^A by scaling and squaring with the [13/13] Pade
  approximant, the algorithm of scipy.linalg.expm; agrees with mpmath at 50
  digits to about 1e-13 relative, including defective and badly scaled
  matrices.
- **Rotations with stated conventions**:
  - quaternions `[w, x, y, z]` (scalar first), normalised on input, w >= 0 on
    output: `rot.quat_to_matrix`, `rot.matrix_to_quat`, `rot.quat_multiply`;
  - Euler angles in radians, `rot.euler_to_matrix` / `rot.matrix_to_euler`,
    with scipy's sequences: lowercase `"xyz"` is extrinsic (fixed axes),
    uppercase `"XYZ"` intrinsic (moving axes), all 12 axis orders; at gimbal
    lock the third angle is 0, as scipy.
- 1,530 -> **1,536** operations; still **3 MCP tools**, schema unchanged.

## Examples

```text
mat.expm([[0, -1], [1, 0]])                      -> [[cos 1, -sin 1], [sin 1, cos 1]]
rot.euler_to_matrix([0.1, 0.2, 0.3], "ZYX")      -> R = Rz(0.1) Ry(0.2) Rx(0.3)
rot.matrix_to_euler(R, "ZYX")                    -> [0.1, 0.2, 0.3]
rot.matrix_to_quat([[0, -1, 0], [1, 0, 0], [0, 0, 1]])  -> [0.7071, 0, 0, 0.7071]
```

## Verification

All CI gates on the release commit, including `verify/themes/linalg_rotations.py`
(every Euler sequence on random rotations against scipy's Rotation, gimbal
lock for each, expm against mpmath and scipy) and nine discovery gates.

Details: `docs/THEME_LINALG.md` in the source repository.

## License

Apache License 2.0.
