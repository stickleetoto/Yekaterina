"""Theme v2.4.1: matrix exponential and rotation helpers.

References: scipy.linalg.expm and mpmath's expm at 50 digits; scipy's
Rotation for every Euler sequence (all 12 axis orders, extrinsic and
intrinsic), quaternion <-> matrix and composition. Quaternions here are
[w, x, y, z]; scipy's are [x, y, z, w] and are reordered. Never engine output.
"""
import math
import random

import mpmath as mp
import numpy as np
from scipy.linalg import expm as sp_expm
from scipy.spatial.transform import Rotation

mp.mp.dps = 50

SEQS = [a + b + c for a in "xyz" for b in "xyz" for c in "xyz" if a != b and b != c]
SEQS = SEQS + [s.upper() for s in SEQS]          # 12 extrinsic + 12 intrinsic


def wxyz(r):
    x, y, z, w = r.as_quat()
    q = [float(w), float(x), float(y), float(z)]
    if q[0] < 0 or (q[0] == 0 and (q[1], q[2], q[3]) < (0, 0, 0)):
        q = [-v for v in q]
    return q


def mexp(a):
    return [[float(v) for v in row] for row in mp.expm(mp.matrix(a)).tolist()]


CASES = []
for a in [
    [[0, 0], [0, 0]],
    [[0, -1], [1, 0]],
    [[1, 2], [3, 4]],
    [[-49, 24], [-64, 31]],                      # classic ill-conditioned example (Moler & Van Loan)
    [[10, 0], [0, -3]],
    [[0.1, 0.2, 0.0], [0.0, -0.3, 0.5], [0.4, 0.0, 0.25]],
    [[1, 1], [0, 1]],                            # defective (Jordan block)
    [[25, 0], [0, 0]],                           # needs scaling (|A| > theta_13)
]:
    want = mexp(a)
    tol = 1e-13 * max(abs(v) for row in want for v in row)
    CASES.append(("mat.expm", [a], want, tol))

_rnd = random.Random(241)
ROTS = [Rotation.from_quat([_rnd.gauss(0, 1) for _ in range(4)]) for _ in range(12)]
ROTS += [Rotation.from_euler("z", 0.0), Rotation.from_euler("x", math.pi / 2), Rotation.from_euler("y", math.pi)]

for r in ROTS:
    m = r.as_matrix().tolist()
    CASES.append(("rot.matrix_to_quat", [m], wxyz(r), 1e-14))
    CASES.append(("rot.quat_to_matrix", [wxyz(r)], m, 1e-14))

for seq in SEQS:
    for r in ROTS[:6]:
        ang = r.as_euler(seq).tolist()
        CASES.append(("rot.matrix_to_euler", [r.as_matrix().tolist(), seq], ang, 1e-12))
        CASES.append(("rot.euler_to_matrix", [ang, seq], Rotation.from_euler(seq, ang).as_matrix().tolist(), 1e-14))

for r1, r2 in zip(ROTS[:6], ROTS[6:12]):
    CASES.append(("rot.quat_multiply", [wxyz(r1), wxyz(r2)], None, 0))
CASES = [c for c in CASES if c[2] is not None]   # products are checked by a property (sign freedom)


def quat_product_is_composition(run):
    bad = []
    for r1, r2 in zip(ROTS[:6], ROTS[6:12]):
        kind, q = run("rot.quat_multiply", [wxyz(r1), wxyz(r2)])
        want = (r1 * r2).as_matrix()
        kind2, m = run("rot.quat_to_matrix", [q]) if kind == "ok" else ("err", None)
        if kind2 != "ok" or np.abs(np.array(m) - want).max() > 1e-14:
            bad.append(f"quat_multiply != composition: {q}")
    return bad


def euler_round_trips_and_gimbal_lock(run):
    bad = []
    for seq in SEQS:
        for r in ROTS[6:]:
            kind, ang = run("rot.matrix_to_euler", [r.as_matrix().tolist(), seq])
            kind2, m = run("rot.euler_to_matrix", [ang, seq]) if kind == "ok" else ("err", None)
            if kind2 != "ok" or np.abs(np.array(m) - r.as_matrix()).max() > 1e-12:
                bad.append(f"{seq}: round trip failed {ang}")
        # gimbal lock: middle angle at its limit; the third angle is 0 (scipy's rule)
        mid = 0.0 if seq[0].lower() == seq[2].lower() else math.pi / 2
        lock = Rotation.from_euler(seq, [0.7, mid, 0.0])
        kind, ang = run("rot.matrix_to_euler", [lock.as_matrix().tolist(), seq])
        if kind != "ok" or abs(ang[2]) > 1e-12:
            bad.append(f"{seq} gimbal lock: {ang}")
            continue
        kind2, m = run("rot.euler_to_matrix", [ang, seq])
        if np.abs(np.array(m) - lock.as_matrix()).max() > 1e-9:
            bad.append(f"{seq} gimbal lock round trip: {ang}")
    return bad


def expm_matches_scipy(run):
    bad = []
    rnd = np.random.default_rng(7)
    for n in [3, 5, 8]:
        a = rnd.normal(size=(n, n)) * 3
        kind, got = run("mat.expm", [a.tolist()])
        want = sp_expm(a)
        if kind != "ok" or np.abs(np.array(got) - want).max() > 1e-12 * np.abs(want).max():
            bad.append(f"expm n={n}")
    # e^A e^-A = I and det e^A = e^tr A
    a = rnd.normal(size=(4, 4))
    _, e1 = run("mat.expm", [a.tolist()])
    _, e2 = run("mat.expm", [(-a).tolist()])
    if np.abs(np.array(e1) @ np.array(e2) - np.eye(4)).max() > 1e-12:
        bad.append("e^A e^-A != I")
    if abs(np.linalg.det(np.array(e1)) / math.exp(np.trace(a)) - 1) > 1e-12:
        bad.append("det e^A != e^tr A")
    return bad


PROPERTIES = [quat_product_is_composition, euler_round_trips_and_gimbal_lock, expm_matches_scipy]

ERRORS = [
    ("mat.expm", [[[1, 2]]], "SHAPE"),
    ("mat.expm", [[[1, 2], [3]]], "SHAPE"),
    ("mat.expm", [[[800, 0], [0, 0]]], "NONFINITE"),
    ("mat.expm", [[]], "SHAPE"),
    ("mat.expm", [[[1]], [[1]]], "ARG"),
    ("rot.quat_to_matrix", [[0, 0, 0, 0]], "DOMAIN"),
    ("rot.quat_to_matrix", [[1, 0, 0]], "SHAPE"),
    ("rot.quat_to_matrix", [[1, 0, 0, "a"]], "TYPE"),
    ("rot.matrix_to_quat", [[[1, 0, 0], [0, 1, 0], [0, 0, -1]]], "DOMAIN"),      # reflection
    ("rot.matrix_to_quat", [[[2, 0, 0], [0, 1, 0], [0, 0, 1]]], "DOMAIN"),       # not orthonormal
    ("rot.matrix_to_quat", [[[1, 0], [0, 1]]], "SHAPE"),
    ("rot.euler_to_matrix", [[0, 0, 0], "xxy"], "DOMAIN"),
    ("rot.euler_to_matrix", [[0, 0, 0], "xYz"], "DOMAIN"),
    ("rot.euler_to_matrix", [[0, 0, 0], "xy"], "DOMAIN"),
    ("rot.euler_to_matrix", [[0, 0], "xyz"], "SHAPE"),
    ("rot.euler_to_matrix", [[0, 0, 0], 3], "TYPE"),
    ("rot.matrix_to_euler", [[[1, 0, 0], [0, 1, 0], [0, 0, 1]], "abc"], "DOMAIN"),
    ("rot.quat_multiply", [[1, 0, 0, 0]], "ARG"),
]
CASES += [
    ("rot.quat_to_matrix", [[2, 0, 0, 0]], [[1, 0, 0], [0, 1, 0], [0, 0, 1]], 0),   # normalised
    ("rot.matrix_to_quat", [[[1, 0, 0], [0, 1, 0], [0, 0, 1]]], [1, 0, 0, 0], 0),
    ("rot.euler_to_matrix", [[0, 0, 0], "ZYX"], [[1, 0, 0], [0, 1, 0], [0, 0, 1]], 0),
]
