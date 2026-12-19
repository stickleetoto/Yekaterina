"""Theme v2.4 Linear algebra - coordinate frames (the 20 frame.* operations).

Covers every operation of the frame family declared in src/registry.rs
(lines "frame.vec3" .. "frame.same") and implemented in src/frame.rs.

Conventions (read from src/frame.rs and pinned by the cases below)
------------------------------------------------------------------
Tagged values
- A vector is {"f": frame, "t": "v", "v": [x, y, z]}; a point is the same with
  "t": "p". frame.vec3(xyz, frame) / frame.point3(xyz, frame) build them.
  Extra keys are ignored. A missing "f" or "v" is ARG; "t" absent or of the
  wrong kind (a point where a vector is required and vice versa) is TYPE.
- A frame name is a non-empty JSON string of at most 128 *bytes* of UTF-8
  (so 128 'a' is accepted, 65 'e-acute' = 130 bytes is NAME). Names are
  compared byte-for-byte: case-sensitive, no normalisation.
- Coordinates are JSON numbers (integers accepted, returned as floats);
  bool / null / string is TYPE, a list of length != 3 is SHAPE.

Transforms
- A transform is {"from": A, "to": B, "r": R, "p": p} with R a 3x3 list of
  ROWS (r[i][j] = row i, column j) and p a 3-vector. It maps the coordinates
  of a point expressed in frame A to its coordinates in frame B:
      x_B = R x_A + p              (column vectors, R applied on the left)
  Vectors (directions/displacements) ignore p:  v_B = R v_A.
  Equivalently R's columns are A's unit axes written in B coordinates and p
  is A's origin written in B coordinates (the pose of A in B, "T_B_A").
  frame.basis returns exactly those columns: {"x": R e1, "y": R e2,
  "z": R e3}; p is ignored. There is no Gram-Schmidt anywhere: the engine
  never orthonormalises, it only accepts or rejects R.
- Every transform argument is validated as a proper rotation: each column has
  |norm^2 - 1| <= 1e-8, each pair of columns |dot| <= 1e-8, and
  |det - 1| <= 1e-8. Otherwise FRAME. So reflections (det = -1), shears,
  scalings, zero / parallel / degenerate axes are all FRAME. A matrix inside
  the 1e-8 band (e.g. diag(1+1e-9, 1, 1)) is accepted *as is* and is not
  re-orthonormalised; inverse then returns its plain transpose.
- Angles are in RADIANS. Rotations are right-handed and ACTIVE in the
  sense that rot_z(a).r = [[c,-s,0],[s,c,0],[0,0,1]], identical to
  scipy.spatial.transform.Rotation.from_euler("z", a).as_matrix(); applied to
  e_x it gives (cos a, sin a, 0) (counter-clockwise seen from +z). As a frame
  transform this means the `from` frame is the `to` frame rotated by +a about
  the shared axis. rot_x: [[1,0,0],[0,c,-s],[0,s,c]];
  rot_y: [[c,0,s],[0,1,0],[-s,0,c]]. p = 0. Signature (radians, from, to).
- frame.translate(xyz, from, to): R = I, p = xyz.
- frame.identity(f): from = to = f, R = I, p = 0.
- frame.compose(T_ab, T_bc): T_ab is applied FIRST. Requires T_ab.to ==
  T_bc.from (else FRAME). Result from = T_ab.from, to = T_bc.to,
  R = R_bc R_ab, p = R_bc p_ab + p_bc.
- frame.inverse(T): from/to swapped, R^T, -R^T p (needs a rigid R; see above).
- transform_vec / transform_point require the tagged value's frame ==
  T.from (else FRAME) and return a value tagged with T.to.
- add_vec, sub_vec, dot, cross take two vectors; point_plus_vec(point,
  vector) -> point; point_minus_point(p, q) -> vector p - q; distance(p, q)
  -> |p - q|. All require one frame (else FRAME). cross is the right-handed
  e_x x e_y = e_z product.
- frame.same(a, b) compares ONLY the "f" field of two objects: kind ("t")
  and coordinates are ignored (a vector and a point of one frame are "same"),
  no numeric tolerance is involved. An object without "f" (a transform) is
  ARG; a non-object is TYPE.
- Exact right angles: the float pi/2 is not pi/2, so cos(fl(pi/2)) is
  6.123233995736766e-17, not 0; the engine returns that (correct for its
  input), sin is exactly 1.0. Angles are taken as given: argument reduction
  for 1e20 and 1e300 rad is correct to the last bit (checked with mpmath).

Error codes: ARG (wrong argument count, missing key), TYPE, SHAPE, NAME,
NONFINITE (non-finite input), FRAME (frame mismatch or non-rigid R).

References: mpmath at high precision on the exact float inputs (rounded
once), exact integer arithmetic for 90-degree matrices, scipy Rotation and
numpy for the rotation conventions. Nothing is copied from the engine.

Known defects (KNOWN_DEFECTS, not in CASES): overflowing results are emitted
as JSON null instead of a NONFINITE error, and frame.distance squares without
scaling, so it underflows to 0 / overflows to null for representable answers.
"""
from __future__ import annotations

import math
import random

import mpmath
import numpy as np
from scipy.spatial.transform import Rotation

mpmath.mp.prec = 300
mpf = mpmath.mpf

PI = math.pi
I3 = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
Z3 = [0.0, 0.0, 0.0]
EPS = 2.220446049250313e-16

# exact 90-degree rotations (integer entries)
RZ90 = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]
RX90 = [[1, 0, 0], [0, 0, -1], [0, 1, 0]]
RY90 = [[0, 0, 1], [0, 1, 0], [-1, 0, 0]]


# --------------------------------------------------------------------------
# constructors and references
# --------------------------------------------------------------------------

def V(f, v):
    return {"f": f, "t": "v", "v": v}


def P(f, v):
    return {"f": f, "t": "p", "v": v}


def T(frm, to, r, p):
    return {"from": frm, "to": to, "r": r, "p": p}


def mrot(axis: str, a: float):
    """Textbook right-handed rotation matrix, cos/sin by mpmath at the exact float a."""
    x = mpf(a)
    c, s = float(mpmath.cos(x)), float(mpmath.sin(x))
    if axis == "x":
        return [[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]]
    if axis == "y":
        return [[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]]
    return [[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]]


def srot(axis: str, a: float):
    """Independent reference: scipy's active rotation matrix."""
    return Rotation.from_euler(axis, a).as_matrix().tolist()


def mmul(A, B):
    """A @ B exactly (mpmath), rounded once."""
    return [[float(mpmath.fsum(mpf(A[i][k]) * mpf(B[k][j]) for k in range(3)))
             for j in range(3)] for i in range(3)]


def mvec(A, v):
    return [float(mpmath.fsum(mpf(A[i][k]) * mpf(v[k]) for k in range(3))) for i in range(3)]


def mvec_aff(A, v, p):
    return [float(mpmath.fsum([mpf(A[i][k]) * mpf(v[k]) for k in range(3)] + [mpf(p[i])]))
            for i in range(3)]


def transpose(A):
    return [[A[j][i] for j in range(3)] for i in range(3)]


def ref_compose(ab, bc):
    r = mmul(bc["r"], ab["r"])
    p = mvec_aff(bc["r"], ab["p"], bc["p"])
    return T(ab["from"], bc["to"], r, p)


def ref_inverse(t):
    rt = transpose(t["r"])
    p = [float(-mpmath.fsum(mpf(rt[i][k]) * mpf(t["p"][k]) for k in range(3))) for i in range(3)]
    return T(t["to"], t["from"], rt, p)


def fl(v):
    return [float(x) for x in v]


# a few generic rigid transforms with float entries (inputs, built by scipy)
R_A = Rotation.from_euler("zyx", [0.3, -0.7, 1.1]).as_matrix().tolist()
R_B = Rotation.from_rotvec([0.2, 0.5, -0.4]).as_matrix().tolist()
TA = T("w", "b", R_A, [1.5, -2.0, 0.25])
TB = T("b", "c", R_B, [-3.0, 0.5, 7.0])

R14 = 1e-15        # absolute tol for unit-scale entries (a few ulps)

# --------------------------------------------------------------------------
# CASES
# --------------------------------------------------------------------------

CASES = []

# ---- vec3 / point3 -------------------------------------------------------
for xyz, f in [([1, 2, 3], "world"), ([-0.5, 0.0, 2.5e-310], "w"),
               ([1e300, -1e300, 0.1], "\ucc55\uc0c1"), ([0, 0, 0], "a" * 128)]:
    CASES.append(("frame.vec3", [xyz, f], V(f, fl(xyz)), 0.0))
    CASES.append(("frame.point3", [xyz, f], P(f, fl(xyz)), 0.0))

# ---- identity ------------------------------------------------------------
for f in ["world", "B", "\u00e9" * 64]:     # 64 x 2 bytes = 128 bytes, the limit
    CASES.append(("frame.identity", [f], T(f, f, I3, Z3), 0.0))

# ---- rotations -----------------------------------------------------------
for axis in "xyz":
    op = f"frame.rot_{axis}"
    CASES.append((op, [0.0, "a", "b"], T("a", "b", I3, Z3), 0.0))
    # moderate angles: scipy reference (quaternion route, a few ulps)
    for a in [PI / 6, -PI / 3, 2.5]:
        CASES.append((op, [a, "a", "b"], T("a", "b", srot(axis, a), Z3), R14))
    # right angle: fl(pi/2) != pi/2, cos is 6.123233995736766e-17 exactly
    # (mpmath), sin is 1.0; pin both to the last bit (tol 0)
    CASES.append((op, [PI / 2, "a", "b"], T("a", "b", mrot(axis, PI / 2), Z3), 0.0))
    CASES.append((op, [PI, "a", "b"], T("a", "b", mrot(axis, PI), Z3), 0.0))
    # argument reduction for huge angles (mpmath at 300 bits, 1 ulp allowed)
    for a in [1e20, 1e300, -12345.678]:
        CASES.append((op, [a, "a", "b"], T("a", "b", mrot(axis, a), Z3), EPS))

# ---- translate -----------------------------------------------------------
for xyz in [[1, 2, 3], [-0.5, 1e-300, 0], [1e300, 1e300, -1e300]]:
    CASES.append(("frame.translate", [xyz, "a", "b"], T("a", "b", I3, fl(xyz)), 0.0))
CASES.append(("frame.translate", [[1, 2, 3], "a", "a"], T("a", "a", I3, [1.0, 2.0, 3.0]), 0.0))

# ---- compose -------------------------------------------------------------
# pure translations add
CASES.append(("frame.compose", [T("a", "b", I3, [1, 2, 3]), T("b", "c", I3, [4, 5, 6])],
              T("a", "c", I3, [5.0, 7.0, 9.0]), 0.0))
# exact 90-degree case: R = RX90 @ RZ90, p = RX90 [1,2,3] + [4,5,6] = [5, 2, 8]
CASES.append(("frame.compose", [T("a", "b", RZ90, [1, 2, 3]), T("b", "c", RX90, [4, 5, 6])],
              T("a", "c", [[0, -1, 0], [0, 0, -1], [1, 0, 0]], [5.0, 2.0, 8.0]), 0.0))
# order matters: the other way round, R = RZ90 @ RX90
CASES.append(("frame.compose", [T("a", "b", RX90, [0, 0, 0]), T("b", "c", RZ90, [0, 0, 0])],
              T("a", "c", [[0, 0, 1], [1, 0, 0], [0, 1, 0]], Z3), 0.0))
# generic float rotations
CASES.append(("frame.compose", [TA, TB], ref_compose(TA, TB), 4 * R14))
# identity is neutral
CASES.append(("frame.compose", [T("w", "w", I3, Z3), TA], TA, 0.0))

# ---- inverse -------------------------------------------------------------
CASES.append(("frame.inverse", [T("a", "b", I3, [1, -2, 3])], T("b", "a", I3, [-1.0, 2.0, -3.0]), 0.0))
# RZ90 with p=[1,2,3]: R^T = RZ(-90), -R^T p = -[2,-1,3]
CASES.append(("frame.inverse", [T("a", "b", RZ90, [1, 2, 3])],
              T("b", "a", [[0, 1, 0], [-1, 0, 0], [0, 0, 1]], [-2.0, 1.0, -3.0]), 0.0))
CASES.append(("frame.inverse", [TA], ref_inverse(TA), 4 * R14))
CASES.append(("frame.inverse", [T("a", "b", I3, [1e300, 0, -1e300])], T("b", "a", I3, [-1e300, 0.0, 1e300]), 0.0))
# inside the 1e-8 rigidity band: accepted, NOT re-orthonormalised, R^T returned
CASES.append(("frame.inverse", [T("a", "b", [[1 + 1e-9, 0, 0], [0, 1, 0], [0, 0, 1]], [0, 0, 0])],
              T("b", "a", [[1 + 1e-9, 0, 0], [0, 1, 0], [0, 0, 1]], Z3), 0.0))

# ---- transform_vec / transform_point ---------------------------------------
TZ = T("a", "b", RZ90, [5, 5, 5])
CASES.append(("frame.transform_vec", [TZ, V("a", [1, 0, 0])], V("b", [0.0, 1.0, 0.0]), 0.0))
CASES.append(("frame.transform_vec", [TZ, V("a", [1, 2, 3])], V("b", [-2.0, 1.0, 3.0]), 0.0))
CASES.append(("frame.transform_vec", [TA, V("w", [0.3, -4.0, 2.0])], V("b", mvec(R_A, [0.3, -4.0, 2.0])), 4 * R14 * 4))
CASES.append(("frame.transform_vec", [T("a", "b", I3, [1, 1, 1]), V("a", [1e300, -1e300, 0])],
              V("b", [1e300, -1e300, 0.0]), 0.0))
CASES.append(("frame.transform_point", [TZ, P("a", [1, 0, 0])], P("b", [5.0, 6.0, 5.0]), 0.0))
CASES.append(("frame.transform_point", [TZ, P("a", [1, 2, 3])], P("b", [3.0, 6.0, 8.0]), 0.0))
CASES.append(("frame.transform_point", [TA, P("w", [0.3, -4.0, 2.0])],
              P("b", mvec_aff(R_A, [0.3, -4.0, 2.0], TA["p"])), 4 * R14 * 4))
CASES.append(("frame.transform_point", [T("a", "b", RX90, [0, 0, 0]), P("a", [0, 1, 0])], P("b", [0.0, 0.0, 1.0]), 0.0))

# ---- add / sub -------------------------------------------------------------
CASES += [
    ("frame.add_vec", [V("a", [1, 2, 3]), V("a", [4, 5, 6])], V("a", [5.0, 7.0, 9.0]), 0.0),
    ("frame.add_vec", [V("a", [0.1, -1, 1e300]), V("a", [0.2, 1, 1e300])],
     V("a", [0.1 + 0.2, 0.0, 2e300]), 0.0),   # IEEE sums are correctly rounded
    ("frame.add_vec", [V("q", [1e-310, 0, -0.0]), V("q", [1e-310, 0, 0])], V("q", [2e-310, 0.0, 0.0]), 0.0),
    ("frame.sub_vec", [V("a", [1, 2, 3]), V("a", [4, 5, 6])], V("a", [-3.0, -3.0, -3.0]), 0.0),
    ("frame.sub_vec", [V("a", [0.3, 1e300, 5]), V("a", [0.1, 1e300, -5])], V("a", [0.3 - 0.1, 0.0, 10.0]), 0.0),
    ("frame.sub_vec", [V("a", [7, 7, 7]), V("a", [7, 7, 7])], V("a", Z3), 0.0),
    ("frame.point_plus_vec", [P("a", [1, 2, 3]), V("a", [-1, -2, -3])], P("a", Z3), 0.0),
    ("frame.point_plus_vec", [P("a", [0.5, 0, 1e300]), V("a", [0.25, 2, -1e300])], P("a", [0.75, 2.0, 0.0]), 0.0),
    ("frame.point_plus_vec", [P("w", [1, 1, 1]), V("w", [0, 0, 0])], P("w", [1.0, 1.0, 1.0]), 0.0),
    ("frame.point_minus_point", [P("a", [5, 7, 9]), P("a", [1, 2, 3])], V("a", [4.0, 5.0, 6.0]), 0.0),
    ("frame.point_minus_point", [P("a", [1, 2, 3]), P("a", [1, 2, 3])], V("a", Z3), 0.0),
    ("frame.point_minus_point", [P("a", [1e300, 0.3, 0]), P("a", [-1e300, 0.1, 0])], V("a", [2e300, 0.3 - 0.1, 0.0]), 0.0),
]

# ---- dot / cross / distance --------------------------------------------------
CASES += [
    ("frame.dot", [V("a", [1, 2, 3]), V("a", [4, 5, 6])], 32.0, 0.0),
    ("frame.dot", [V("a", [1, 0, 0]), V("a", [0, 1, 0])], 0.0, 0.0),
    ("frame.dot", [V("a", [0.1, 0.2, 0.3]), V("a", [0.4, 0.5, 0.6])],
     float(mpf(0.1) * mpf(0.4) + mpf(0.2) * mpf(0.5) + mpf(0.3) * mpf(0.6)), 2 * EPS * 0.32),
    ("frame.dot", [V("a", [1e150, 0, 0]), V("a", [1e150, 0, 0])], 1e300, 1e300 * EPS),
    # 1e-400 is below the subnormal range: 0 is the correctly rounded answer
    ("frame.dot", [V("a", [1e-200, 0, 0]), V("a", [1e-200, 0, 0])], 0.0, 0.0),
    ("frame.cross", [V("a", [1, 0, 0]), V("a", [0, 1, 0])], V("a", [0.0, 0.0, 1.0]), 0.0),   # right-handed
    ("frame.cross", [V("a", [0, 1, 0]), V("a", [0, 0, 1])], V("a", [1.0, 0.0, 0.0]), 0.0),
    ("frame.cross", [V("a", [1, 2, 3]), V("a", [4, 5, 6])], V("a", [-3.0, 6.0, -3.0]), 0.0),
    ("frame.cross", [V("a", [2, 4, 6]), V("a", [1, 2, 3])], V("a", Z3), 0.0),             # parallel
    ("frame.cross", [V("a", [0, 0, 0]), V("a", [1, 2, 3])], V("a", Z3), 0.0),             # zero vector
    ("frame.distance", [P("a", [3, 4, 0]), P("a", [0, 0, 0])], 5.0, 0.0),
    ("frame.distance", [P("a", [1, 1, 1]), P("a", [0, 0, 0])], math.sqrt(3), EPS),
    ("frame.distance", [P("a", [1, 2, 3]), P("a", [1, 2, 3])], 0.0, 0.0),
    ("frame.distance", [P("a", [3e150, 0, 0]), P("a", [0, -4e150, 0])], 5e150, 5e150 * EPS),
    ("frame.distance", [P("a", [-1.5, 2, 0.5]), P("a", [2.5, -1, 0.5])], 5.0, 0.0),
]

# ---- basis ---------------------------------------------------------------
CASES += [
    ("frame.basis", [T("a", "b", I3, [9, 9, 9])], {"x": [1.0, 0, 0], "y": [0, 1.0, 0], "z": [0, 0, 1.0]}, 0.0),
    ("frame.basis", [T("a", "b", RZ90, [1, 2, 3])], {"x": [0, 1.0, 0], "y": [-1.0, 0, 0], "z": [0, 0, 1.0]}, 0.0),
    ("frame.basis", [T("a", "b", RY90, [0, 0, 0])], {"x": [0, 0, -1.0], "y": [0, 1.0, 0], "z": [1.0, 0, 0]}, 0.0),
    ("frame.basis", [TA], {k: [R_A[i][j] for i in range(3)] for j, k in enumerate("xyz")}, 0.0),
]

# ---- same ----------------------------------------------------------------
CASES += [
    ("frame.same", [V("a", [1, 2, 3]), V("a", [4, 5, 6])], True, 0),
    ("frame.same", [V("a", [1, 2, 3]), V("b", [1, 2, 3])], False, 0),
    ("frame.same", [V("a", [1, 2, 3]), P("a", [9, 9, 9])], True, 0),   # kind is ignored
    ("frame.same", [V("A", [1, 2, 3]), V("a", [1, 2, 3])], False, 0),  # case-sensitive
    ("frame.same", [{"f": "w"}, {"f": "w", "anything": 1}], True, 0),
]

# --------------------------------------------------------------------------
# ERRORS
# --------------------------------------------------------------------------

REFL = [[-1, 0, 0], [0, 1, 0], [0, 0, 1]]
SHEAR = [[1, 1, 0], [0, 1, 0], [0, 0, 1]]
PARALLEL = [[1, 1, 0], [0, 0, 0], [0, 0, 1]]       # columns x and y parallel
ZERO = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]
SCALED = [[2, 0, 0], [0, 2, 0], [0, 0, 2]]
OFF_BAND = [[1 + 1e-7, 0, 0], [0, 1, 0], [0, 0, 1]]  # outside the 1e-8 band
GOOD = T("a", "b", I3, [0, 0, 0])

ERRORS = [
    # argument counts
    ("frame.vec3", [[1, 2, 3]], "ARG"),
    ("frame.point3", [[1, 2, 3], "a", "b"], "ARG"),
    ("frame.identity", [], "ARG"),
    ("frame.identity", ["a", "b"], "ARG"),
    ("frame.rot_x", [0.5, "a"], "ARG"),
    ("frame.rot_y", [0.5], "ARG"),
    ("frame.rot_z", [0.5, "a", "b", "c"], "ARG"),
    ("frame.translate", [[1, 2, 3], "a"], "ARG"),
    ("frame.compose", [GOOD], "ARG"),
    ("frame.inverse", [GOOD, GOOD], "ARG"),
    ("frame.transform_vec", [GOOD], "ARG"),
    ("frame.transform_point", [GOOD], "ARG"),
    ("frame.dot", [V("a", [1, 2, 3])] * 3, "ARG"),
    ("frame.basis", [], "ARG"),
    ("frame.same", [{"f": "a"}], "ARG"),
    # types / shapes / names
    ("frame.vec3", [[1, 2], "a"], "SHAPE"),
    ("frame.vec3", [[1, 2, 3, 4], "a"], "SHAPE"),
    ("frame.vec3", [[1, 2, "x"], "a"], "TYPE"),
    ("frame.vec3", [[True, 2, 3], "a"], "TYPE"),
    ("frame.point3", [[None, 2, 3], "a"], "TYPE"),
    ("frame.vec3", [{"x": 1}, "a"], "TYPE"),
    ("frame.vec3", [[1, 2, 3], 5], "TYPE"),
    ("frame.vec3", [[1, 2, 3], ""], "NAME"),
    ("frame.vec3", [[1, 2, 3], "a" * 129], "NAME"),
    ("frame.point3", [[1, 2, 3], "\u00e9" * 65], "NAME"),   # 130 bytes
    ("frame.identity", [""], "NAME"),
    ("frame.rot_z", ["1", "a", "b"], "TYPE"),
    ("frame.rot_x", [0.5, "a", ""], "NAME"),
    ("frame.translate", [[1, 2], "a", "b"], "SHAPE"),
    ("frame.inverse", [[1, 2]], "TYPE"),
    ("frame.inverse", [{"from": "a", "to": "b", "r": I3}], "ARG"),
    ("frame.inverse", [T("a", "b", I3, [0, 0])], "SHAPE"),
    ("frame.inverse", [T("a", "b", [[1, 0, 0], [0, 1, 0]], [0, 0, 0])], "SHAPE"),
    ("frame.inverse", [T("a", "", I3, [0, 0, 0])], "NAME"),
    ("frame.same", ["a", "a"], "TYPE"),
    ("frame.same", [GOOD, GOOD], "ARG"),          # transforms carry no "f"
    ("frame.same", [{"f": ""}, {"f": "a"}], "NAME"),
    ("frame.dot", [{"t": "v", "v": [1, 2, 3]}, V("a", [1, 2, 3])], "ARG"),
    ("frame.dot", [{"f": "a", "t": "v"}, V("a", [1, 2, 3])], "ARG"),
    ("frame.dot", [{"f": "a", "v": [1, 2, 3]}, V("a", [1, 2, 3])], "TYPE"),
    # point / vector discipline (TYPE)
    ("frame.dot", [P("a", [1, 2, 3]), V("a", [1, 2, 3])], "TYPE"),
    ("frame.cross", [V("a", [1, 2, 3]), P("a", [1, 2, 3])], "TYPE"),
    ("frame.add_vec", [P("a", [1, 2, 3]), P("a", [1, 2, 3])], "TYPE"),   # point + point
    ("frame.sub_vec", [P("a", [1, 2, 3]), P("a", [1, 2, 3])], "TYPE"),   # use point_minus_point
    ("frame.point_plus_vec", [V("a", [1, 2, 3]), P("a", [1, 2, 3])], "TYPE"),
    ("frame.point_plus_vec", [P("a", [1, 2, 3]), P("a", [1, 2, 3])], "TYPE"),
    ("frame.point_minus_point", [P("a", [1, 2, 3]), V("a", [1, 2, 3])], "TYPE"),
    ("frame.distance", [V("a", [1, 2, 3]), V("a", [1, 2, 3])], "TYPE"),
    ("frame.transform_vec", [GOOD, P("a", [1, 2, 3])], "TYPE"),
    ("frame.transform_point", [GOOD, V("a", [1, 2, 3])], "TYPE"),
    # frame mismatch (FRAME)
    ("frame.add_vec", [V("a", [1, 2, 3]), V("b", [1, 2, 3])], "FRAME"),
    ("frame.sub_vec", [V("a", [1, 2, 3]), V("A", [1, 2, 3])], "FRAME"),
    ("frame.dot", [V("a", [1, 2, 3]), V("b", [1, 2, 3])], "FRAME"),
    ("frame.cross", [V("a", [1, 2, 3]), V("b", [1, 2, 3])], "FRAME"),
    ("frame.point_plus_vec", [P("a", [1, 2, 3]), V("b", [1, 2, 3])], "FRAME"),
    ("frame.point_minus_point", [P("a", [1, 2, 3]), P("b", [1, 2, 3])], "FRAME"),
    ("frame.distance", [P("a", [1, 2, 3]), P("b", [1, 2, 3])], "FRAME"),
    ("frame.transform_vec", [GOOD, V("b", [1, 2, 3])], "FRAME"),      # must be in T.from
    ("frame.transform_point", [GOOD, P("b", [1, 2, 3])], "FRAME"),
    ("frame.compose", [T("a", "b", I3, Z3), T("c", "d", I3, Z3)], "FRAME"),
    ("frame.compose", [T("b", "c", I3, Z3), T("a", "b", I3, Z3)], "FRAME"),  # order is (ab, bc)
    # non-rigid R (FRAME), on every op that takes a transform
    ("frame.inverse", [T("a", "b", REFL, Z3)], "FRAME"),       # det = -1
    ("frame.inverse", [T("a", "b", SHEAR, Z3)], "FRAME"),
    ("frame.inverse", [T("a", "b", PARALLEL, Z3)], "FRAME"),   # degenerate axes
    ("frame.inverse", [T("a", "b", ZERO, Z3)], "FRAME"),
    ("frame.inverse", [T("a", "b", SCALED, Z3)], "FRAME"),
    ("frame.inverse", [T("a", "b", OFF_BAND, Z3)], "FRAME"),
    ("frame.inverse", [T("a", "b", [[1e300, 0, 0], [0, 1, 0], [0, 0, 1]], Z3)], "FRAME"),
    ("frame.compose", [T("a", "b", REFL, Z3), GOOD], "FRAME"),
    ("frame.transform_vec", [T("a", "b", SCALED, Z3), V("a", [1, 2, 3])], "FRAME"),
    ("frame.transform_point", [T("a", "b", SHEAR, Z3), P("a", [1, 2, 3])], "FRAME"),
    ("frame.basis", [T("a", "b", PARALLEL, Z3)], "FRAME"),
]

# --------------------------------------------------------------------------
# PROPERTIES
# --------------------------------------------------------------------------


class _Fail(Exception):
    pass


def _ok(run, op, args):
    kind, val = run(op, args)
    if kind != "ok":
        raise _Fail(f"{op}{args} -> err {val}")
    return val


def _close(a, b, tol):
    if isinstance(a, list):
        return isinstance(b, list) and len(a) == len(b) and all(_close(x, y, tol) for x, y in zip(a, b))
    return isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= tol


def _rand_rigid(rng, frm, to):
    q = [rng.gauss(0, 1) for _ in range(4)]
    r = Rotation.from_quat(q).as_matrix().tolist()
    p = [rng.uniform(-100, 100) for _ in range(3)]
    return T(frm, to, r, p)


def _guard(fn):
    def wrapper(run):
        try:
            return fn(run)
        except _Fail as e:
            return [str(e)]
    wrapper.__name__ = fn.__name__
    wrapper.__doc__ = fn.__doc__
    return wrapper


@_guard
def prop_rotation_matches_scipy_and_is_proper(run):
    """rot_x/y/z equal scipy's active from_euler matrix; R^T R = I, det = +1."""
    fails = []
    rng = random.Random(24)
    for _ in range(25):
        a = rng.uniform(-50, 50)
        for axis in "xyz":
            t = _ok(run, f"frame.rot_{axis}", [a, "a", "b"])
            r = np.array(t["r"])
            if not np.allclose(r, srot(axis, a), rtol=0, atol=2e-15):
                fails.append(f"rot_{axis}({a}) != scipy")
            if abs(np.linalg.det(r) - 1) > 1e-14 or not np.allclose(r.T @ r, np.eye(3), atol=1e-15):
                fails.append(f"rot_{axis}({a}) not a proper rotation")
            if t["p"] != Z3 or t["from"] != "a" or t["to"] != "b":
                fails.append(f"rot_{axis}({a}) frame/p wrong: {t}")
    return fails


@_guard
def prop_rotation_angle_addition(run):
    """rot(a) then rot(b) about one axis = rot(a+b) (compose, same axis)."""
    fails = []
    rng = random.Random(7)
    for _ in range(20):
        a, b = rng.uniform(-10, 10), rng.uniform(-10, 10)
        for axis in "xyz":
            op = f"frame.rot_{axis}"
            ra = _ok(run, op, [a, "a", "b"])
            rb = _ok(run, op, [b, "b", "c"])
            c = _ok(run, "frame.compose", [ra, rb])
            ref = srot(axis, a + b)
            if not _close(c["r"], ref, 1e-14) or c["from"] != "a" or c["to"] != "c":
                fails.append(f"rot_{axis}({a}) o rot_{axis}({b}) != rot_{axis}(a+b)")
    return fails


@_guard
def prop_compose_with_inverse_is_identity(run):
    """compose(f, inverse(f)) = id_from and compose(inverse(f), f) = id_to."""
    fails = []
    rng = random.Random(11)
    for _ in range(30):
        f = _rand_rigid(rng, "a", "b")
        inv = _ok(run, "frame.inverse", [f])
        c1 = _ok(run, "frame.compose", [f, inv])
        c2 = _ok(run, "frame.compose", [inv, f])
        for c, fr in [(c1, "a"), (c2, "b")]:
            if c["from"] != fr or c["to"] != fr:
                fails.append(f"compose with inverse has frames {c['from']}->{c['to']}")
            if not _close(c["r"], I3, 1e-14) or not _close(c["p"], Z3, 1e-12):
                fails.append(f"compose(f, inverse f) not identity: {c}")
    return fails


@_guard
def prop_inverse_involution(run):
    """inverse(inverse(f)) = f (bit-exact: transpose twice, p up to rounding)."""
    fails = []
    rng = random.Random(12)
    for _ in range(30):
        f = _rand_rigid(rng, "a", "b")
        g = _ok(run, "frame.inverse", [_ok(run, "frame.inverse", [f])])
        if g["from"] != "a" or g["to"] != "b" or g["r"] != f["r"] or not _close(g["p"], f["p"], 1e-12):
            fails.append(f"inverse(inverse(f)) != f: {g} vs {f}")
    return fails


@_guard
def prop_compose_is_sequential_application(run):
    """transform_point(compose(A,B), x) = transform_point(B, transform_point(A, x));
    compose is associative; the reference matrix is numpy's B.r @ A.r."""
    fails = []
    rng = random.Random(13)
    for _ in range(20):
        A = _rand_rigid(rng, "a", "b")
        B = _rand_rigid(rng, "b", "c")
        C = _rand_rigid(rng, "c", "d")
        AB = _ok(run, "frame.compose", [A, B])
        if not np.allclose(AB["r"], np.array(B["r"]) @ np.array(A["r"]), atol=1e-15, rtol=0):
            fails.append("compose(A,B).r != B.r @ A.r")
        x = P("a", [rng.uniform(-10, 10) for _ in range(3)])
        one = _ok(run, "frame.transform_point", [AB, x])
        two = _ok(run, "frame.transform_point", [B, _ok(run, "frame.transform_point", [A, x])])
        if one["f"] != "c" or not _close(one["v"], two["v"], 1e-11):
            fails.append(f"compose(A,B) x = {one} vs B(A x) = {two}")
        left = _ok(run, "frame.compose", [AB, C])
        right = _ok(run, "frame.compose", [A, _ok(run, "frame.compose", [B, C])])
        if not _close(left["r"], right["r"], 1e-14) or not _close(left["p"], right["p"], 1e-11):
            fails.append("compose not associative")
    return fails


@_guard
def prop_points_vs_vectors(run):
    """Translation acts on points only: T(p) - T(q) = T_vec(p - q); T_vec(v) =
    T_point(v) - T.p; a rigid map preserves lengths, distances and dots."""
    fails = []
    rng = random.Random(14)
    for _ in range(20):
        t = _rand_rigid(rng, "a", "b")
        p = [rng.uniform(-10, 10) for _ in range(3)]
        q = [rng.uniform(-10, 10) for _ in range(3)]
        tp = _ok(run, "frame.transform_point", [t, P("a", p)])
        tq = _ok(run, "frame.transform_point", [t, P("a", q)])
        d = _ok(run, "frame.point_minus_point", [P("a", p), P("a", q)])
        if d["t"] != "v" or d["f"] != "a":
            fails.append(f"point - point is not a vector of frame a: {d}")
        td = _ok(run, "frame.transform_vec", [t, d])
        dd = _ok(run, "frame.point_minus_point", [tp, tq])
        if td["f"] != "b" or td["t"] != "v" or not _close(td["v"], dd["v"], 1e-12):
            fails.append(f"T(p)-T(q) {dd} != T_vec(p-q) {td}")
        tv = _ok(run, "frame.transform_vec", [t, V("a", p)])
        if not _close(tv["v"], [tp["v"][i] - t["p"][i] for i in range(3)], 1e-12):
            fails.append("transform_vec should ignore the translation")
        # rigid invariants
        dist_a = _ok(run, "frame.distance", [P("a", p), P("a", q)])
        dist_b = _ok(run, "frame.distance", [tp, tq])
        if abs(dist_a - dist_b) > 1e-12 * max(1.0, dist_a):
            fails.append(f"distance not preserved {dist_a} vs {dist_b}")
        dot_a = _ok(run, "frame.dot", [V("a", p), V("a", q)])
        dot_b = _ok(run, "frame.dot", [tv, _ok(run, "frame.transform_vec", [t, V("a", q)])])
        if abs(dot_a - dot_b) > 1e-12 * 300:
            fails.append(f"dot not preserved {dot_a} vs {dot_b}")
        # p = q + (p - q)
        back = _ok(run, "frame.point_plus_vec", [P("a", q), d])
        if back["t"] != "p" or not _close(back["v"], p, 1e-13):
            fails.append(f"q + (p - q) != p: {back}")
    return fails


@_guard
def prop_cross_and_basis(run):
    """a x b is orthogonal to a and b, |a x b|^2 = |a|^2|b|^2 - (a.b)^2,
    rotations commute with cross (R(a x b) = Ra x Rb, det = +1), and basis is
    a right-handed orthonormal triple equal to the images of e1, e2, e3."""
    fails = []
    rng = random.Random(15)
    for _ in range(20):
        a = [rng.uniform(-5, 5) for _ in range(3)]
        b = [rng.uniform(-5, 5) for _ in range(3)]
        c = _ok(run, "frame.cross", [V("a", a), V("a", b)])["v"]
        ref = np.cross(a, b)
        if not np.allclose(c, ref, atol=1e-13, rtol=0):
            fails.append(f"cross {a} x {b} = {c}, numpy {ref.tolist()}")
        if abs(np.dot(c, a)) > 1e-12 or abs(np.dot(c, b)) > 1e-12:
            fails.append("cross not orthogonal to its factors")
        t = _rand_rigid(rng, "a", "b")
        ra = _ok(run, "frame.transform_vec", [t, V("a", a)])
        rb = _ok(run, "frame.transform_vec", [t, V("a", b)])
        rc = _ok(run, "frame.transform_vec", [t, V("a", c)])
        crc = _ok(run, "frame.cross", [ra, rb])
        if not _close(crc["v"], rc["v"], 1e-12):
            fails.append("R(a x b) != Ra x Rb (orientation not preserved)")
        bs = _ok(run, "frame.basis", [t])
        for j, k in enumerate("xyz"):
            e = [0.0, 0.0, 0.0]
            e[j] = 1.0
            img = _ok(run, "frame.transform_vec", [t, V("a", e)])["v"]
            if bs[k] != img:
                fails.append(f"basis.{k} != transform_vec(e{j + 1})")
        if not np.allclose(np.cross(bs["x"], bs["y"]), bs["z"], atol=1e-14):
            fails.append("basis is not right-handed")
    return fails


@_guard
def prop_vector_space_laws(run):
    """add_vec is commutative, sub_vec(a,b) = -(sub_vec(b,a)), a - a = 0,
    dot symmetric, same() reflexive/symmetric on random names."""
    fails = []
    rng = random.Random(16)
    for i in range(15):
        f = f"frame{i}"
        a = [rng.uniform(-1e3, 1e3) for _ in range(3)]
        b = [rng.uniform(-1e3, 1e3) for _ in range(3)]
        if _ok(run, "frame.add_vec", [V(f, a), V(f, b)]) != _ok(run, "frame.add_vec", [V(f, b), V(f, a)]):
            fails.append("add_vec not commutative")
        s1 = _ok(run, "frame.sub_vec", [V(f, a), V(f, b)])["v"]
        s2 = _ok(run, "frame.sub_vec", [V(f, b), V(f, a)])["v"]
        if s1 != [-x for x in s2]:
            fails.append("sub_vec not antisymmetric")
        if _ok(run, "frame.dot", [V(f, a), V(f, b)]) != _ok(run, "frame.dot", [V(f, b), V(f, a)]):
            fails.append("dot not symmetric")
        g = f"frame{rng.randint(0, 3)}"
        same = _ok(run, "frame.same", [V(f, a), P(g, b)])
        if same != (f == g) or same != _ok(run, "frame.same", [P(g, b), V(f, a)]):
            fails.append(f"same({f},{g}) = {same}")
    return fails


PROPERTIES = [
    prop_rotation_matches_scipy_and_is_proper,
    prop_rotation_angle_addition,
    prop_compose_with_inverse_is_identity,
    prop_inverse_involution,
    prop_compose_is_sequential_application,
    prop_points_vs_vectors,
    prop_cross_and_basis,
    prop_vector_space_laws,
]

# --------------------------------------------------------------------------
# KNOWN_DEFECTS (confirmed against the binary; not part of CASES)
# --------------------------------------------------------------------------
# Cause A (src/frame.rs): no frame op checks its *result* for finiteness
# (unlike engine.rs's finite() helper used by other families). An overflow to
# +-inf is handed to serde_json, which serialises a non-finite f64 as null, so
# the caller gets a success whose number is null instead of NONFINITE.
# Cause B (src/frame.rs fn distance): sqrt(dx*dx + dy*dy + dz*dz) without
# scaling; the squares underflow to 0 below ~1.5e-154 and overflow above
# ~1.3e154 even when the distance itself is representable (a hypot-style
# scaled norm would be exact to an ulp).

# Found by this file, fixed in v2.4 (src/fixes_linalg_v2.rs, src/deep_linalg.rs, src/vector.rs,
# src/frame.rs, src/matrix.rs, src/advanced_matrix.rs) and now checked by verify/themes/linalg_fixes.py.
FIXED_IN_V2_4 = [
    ("frame.distance", [P("a", [1e-200, 0, 0]), P("a", [0, 0, 0])], ("ok", 0.0), 1e-200,
     "Cause B: (1e-200)^2 underflows to 0, sqrt(0) = 0; the distance is 1e-200."),
    ("frame.distance", [P("a", [3e-170, 4e-170, 0]), P("a", [0, 0, 0])], ("ok", 0.0), 5e-170,
     "Cause B: squares underflow; the 3-4-5 distance is 5e-170."),
    ("frame.distance", [P("a", [1e200, 1e200, 0]), P("a", [0, 0, 0])], ("ok", None),
     float(mpmath.sqrt(2) * mpf(1e200)),
     "Cause B then A: 2e400 overflows to inf (emitted as null); distance is sqrt(2)*1e200."),
    ("frame.dot", [V("a", [1e200, 0, 0]), V("a", [1e200, 0, 0])], ("ok", None), ("err", "NONFINITE"),
     "Cause A: 1e400 overflows; result null instead of NONFINITE."),
    ("frame.add_vec", [V("a", [1e308, 0, 0]), V("a", [1e308, 0, 0])],
     ("ok", {"f": "a", "t": "v", "v": [None, 0.0, 0.0]}), ("err", "NONFINITE"),
     "Cause A: 2e308 overflows; the vector carries a null component."),
    ("frame.sub_vec", [V("a", [1e308, 0, 0]), V("a", [-1e308, 0, 0])],
     ("ok", {"f": "a", "t": "v", "v": [None, 0.0, 0.0]}), ("err", "NONFINITE"),
     "Cause A: 2e308 overflows; null component."),
    ("frame.cross", [V("a", [1e200, 0, 0]), V("a", [0, 1e200, 0])],
     ("ok", {"f": "a", "t": "v", "v": [0.0, 0.0, None]}), ("err", "NONFINITE"),
     "Cause A: z = 1e400 overflows; null component."),
    ("frame.point_plus_vec", [P("a", [1e308, 0, 0]), V("a", [1e308, 0, 0])],
     ("ok", {"f": "a", "t": "p", "v": [None, 0.0, 0.0]}), ("err", "NONFINITE"),
     "Cause A: null component."),
    ("frame.point_minus_point", [P("a", [1e308, 0, 0]), P("a", [-1e308, 0, 0])],
     ("ok", {"f": "a", "t": "v", "v": [None, 0.0, 0.0]}), ("err", "NONFINITE"),
     "Cause A: null component."),
    ("frame.transform_point", [T("a", "b", I3, [1e308, 0, 0]), P("a", [1e308, 0, 0])],
     ("ok", {"f": "b", "t": "p", "v": [None, 0.0, 0.0]}), ("err", "NONFINITE"),
     "Cause A: R x + p overflows; null component."),
    ("frame.compose", [T("a", "b", I3, [1e308, 0, 0]), T("b", "c", I3, [1e308, 0, 0])],
     ("ok", {"from": "a", "to": "c", "r": I3, "p": [None, 0.0, 0.0]}), ("err", "NONFINITE"),
     "Cause A: p = R_bc p_ab + p_bc overflows; the transform carries a null translation."),
]
