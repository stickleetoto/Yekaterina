"""Theme Mechanics and materials (mech.*, phys.*, eng.*; 63 visible ops).

Scope: every operation of the three families that `yk.find` shows, i.e. not
listed in V15_HIDDEN (src/registry_v15.rs):
- mech.* 40 ops, declared in src/registry.rs (argument names there), summaries
  in V15_SUMMARIES, implemented in src/mechanics.rs;
- phys.* 13 ops (de_broglie, kinematic_s/v/v2, mass_energy, photon_energy,
  potential_energy, projectile_max_height, projectile_time, speed, torque,
  weight, work), argument names in V15_SIGNATURES, src/physics.rs;
- eng.* 10 ops (capacitance_parallel/series, current_divider_two, heat_power,
  hydraulic_power, power_vr, resistance_parallel/series, spring_constant,
  thermal_energy), V15_SIGNATURES, src/engineering.rs.
The v1.5 negative-argument guards (src/guards_v15.rs, applied before dispatch)
cover mech.velocity[time], mech.projectile_range[speed], mech.spring_force[k]
and eng.power_vr[R].

References, never copied from the engine: each formula is evaluated with
mpmath at 50 digits on the exact value of the input doubles (or with
fractions.Fraction where it is rational), so the expected double is the
correctly rounded true value of the textbook formula. Physical constants are
the exact SI 2019 values: h = 6.62607015e-34 J s, c = 299792458 m/s, and
standard gravity g0 = 9.80665 m/s^2 (CGPM 1901). Sources: Halliday-Resnick-
Krane (HRK) "Physics" for kinematics/dynamics/rotation/oscillation; Gere &
Goodno "Mechanics of Materials" for stress, strain and elastic moduli;
Shigley "Mechanical Engineering Design" ch. 13 for gear trains; Hibbeler
"Engineering Mechanics" for friction and inclines; Nilsson & Riedel "Electric
Circuits" for the R/C networks; Cengel "Heat Transfer"/"Fluid Mechanics" for
Q = m c dT and P = rho g Q h.

Conventions found in the implementation:
- Everything is SI and unit-free numerically: metres, seconds, kilograms,
  newtons, pascals, joules, watts, radians (never degrees), rad/s; rpm only in
  rpm_to_rad_s / rad_s_to_rpm / output_rpm / rolling_rpm (1 rev = 2 pi rad).
- Signs are kept, not taken as magnitudes: velocity, distance, work, power,
  torque, impulse, angular quantities, stress (tension positive, compression
  negative), strain, pressure, heat_power and thermal_energy (dT < 0 gives
  negative heat) are signed. mech.spring_force is the RESTORING force F = -k x
  (Hooke, HRK 7-8); eng.spring_constant is k = F / x with F the APPLIED force,
  so spring_constant(spring_force(k, x), x) = -k. bulk_modulus K = -dP/(dV/V)
  and poisson_ratio nu = -eps_lat/eps_axial carry the minus sign (Gere 1.6,
  Gere 7.5). kinematic_v2 and de_broglie return magnitudes (sqrt, h/|p|).
- mech.efficiency is a PERCENT (out/in x 100, no cap at 100); output_torque
  takes efficiency as a FRACTION and does not validate it (passing 90 means
  90x). gear_ratio = driven/driver teeth; output_rpm = n_in / ratio;
  output_torque = T_in x ratio x eta (Shigley 13-5 power balance).
- phys.projectile_time / projectile_max_height take an OPTIONAL third
  argument g (default g0 = 9.80665); 2 or 3 args, otherwise ARG.
  mech.projectile_range needs g. Level ground, no drag: R = v^2 sin 2t / g,
  T = 2 v sin t / g, H = v^2 sin^2 t / (2 g). Angles are not range-checked: a
  negative launch angle gives a negative range/time and a positive "height".
- Pendulum: small-angle T = 2 pi sqrt(L/g); spring-mass T = 2 pi sqrt(m/k).
- phys.torque = r F sin(theta), phys.work = F d cos(theta) (theta in rad);
  mech.torque = F x arm, mech.work = F x d (already perpendicular/parallel).
- eng.capacitance_series uses the reciprocal sum and capacitance_parallel the
  plain sum (the reverse of resistors), as physics requires. Arrays: empty is
  EMPTY, a non-array TYPE, a non-number element TYPE, more than 100000
  elements EMPTY (see KNOWN_DEFECTS). resistance_parallel / capacitance_series
  need every value > 0 (a 0-ohm short is DOMAIN, not 0); the plain sums need
  every value >= 0.
- current_divider_two(I, R1, R2) is the current through R1 = I R2 / (R1 + R2).

Error contract: wrong arity ARG; non-number (string, bool) TYPE; a zero
divisor DIV0 (including -0.0); a non-finite result NONFINITE (never null, never
inf). DOMAIN for: negative mass (force, kinetic_energy, momentum,
centripetal_force, potential_energy, weight), negative inertia
(rotational_energy), negative k (spring_force, spring_energy), non-positive
radius/area (centripetal_*, pressure, stress, rolling_rpm), non-positive m, k,
L, g (spring_period, pendulum_period), negative speed or non-positive g
(projectile ops), negative time (mech.velocity only), negative mass/frequency
(mass_energy, photon_energy), u^2 + 2 a s < 0 (kinematic_v2), negative R
(power_vr), negative/zero network values, negative rho (hydraulic_power),
negative m or c (thermal_energy).
NOT guarded (physically impossible negatives accepted, not promised by any
summary): mech.strain (L < 0), angular_momentum (I < 0), incline_force (m < 0),
friction_force (mu, N < 0), wheel_linear_speed / rolling_rpm speed sign,
phys.torque (r < 0), eng.spring_constant (k < 0 result), negative time in
mech.time/acceleration/power/angular_speed, phys.speed, eng.heat_power (only
mech.velocity rejects a negative time - an inconsistency, not pinned here).

Defects (KNOWN_DEFECTS at the end): the formulas are evaluated in a naive
order, so an intermediate overflows or underflows although the true result is
an ordinary double: sqrt(m/k), v*v/r, V*V/R, u*u + 2as, x*TAU/60,
v/(TAU*r)*60, 1/sum(1/x), I*R2/(R1+R2). Underflow gives a silently WRONG
finite value (0.0); overflow gives a spurious NONFINITE. Only at extreme
magnitudes (|x| beyond ~1e150 or below ~1e-150).
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

import mpmath

mpmath.mp.dps = 50
mp = mpmath


def M(x):
    """Exact value of the double (or rational) as an mpmath number."""
    q = Fr(x)
    return mp.mpf(q.numerator) / q.denominator


PI = mp.pi
TAU = 2 * mp.pi
H_PLANCK = M(Fr("6.62607015e-34"))      # exact SI 2019
C_LIGHT = mp.mpf(299792458)             # exact SI
G0 = M(Fr("9.80665"))                   # standard gravity, exact by definition

REL = 1e-15        # about 4.5 ulp: every op is at most a few roundings + libm
CASES = []
ERRORS = []


def add(op, fn, argsets, rel=REL):
    """Append value cases; fn maps exact mpmath args to the exact result."""
    for args in argsets:
        exact = fn(*[([M(v) for v in a] if isinstance(a, list) else M(a)) for a in args])
        want = float(exact)
        CASES.append((op, list(args), want, rel * abs(want)))


def guards(op, n, div0=(), domain=(), extra=()):
    """ARG for n-1 and n+1 args, TYPE for a string / bool in each slot."""
    base = [1.5] * n
    ERRORS.append((op, base[:-1], "ARG"))
    ERRORS.append((op, base + [1.0], "ARG"))
    for i in range(n):
        ERRORS.append((op, base[:i] + ["2"] + base[i + 1:], "TYPE"))
    ERRORS.append((op, [True] + base[1:], "TYPE"))
    for args in div0:
        ERRORS.append((op, list(args), "DIV0"))
    for args in domain:
        ERRORS.append((op, list(args), "DOMAIN"))
    for args, code in extra:
        ERRORS.append((op, list(args), code))


HALF_PI = math.pi / 2          # doubles: sin(HALF_PI) == 1.0, cos(HALF_PI) ~ 6.1e-17
QUARTER_PI = math.pi / 4
SIXTH_PI = math.pi / 6
THIRD_PI = math.pi / 3

# ---------------------------------------------------------------- mech.* ----
# Linear kinematics (HRK ch. 2): v = d/t, d = v t, t = d/v, a = dv/dt.
add("mech.velocity", lambda d, t: d / t, [(10, 4), (-10, 4), (0, 3), (7, 3), (1e300, 1e-5), (1e-300, 1e300)])
guards("mech.velocity", 2, div0=[(5, 0), (5, -0.0)], domain=[(10, -4), (0, -1e-300)],
       extra=[((1e300, 1e-300), "NONFINITE")])
add("mech.distance", lambda v, t: v * t, [(3, 4), (-2.5, 4), (0, 1e300), (0.1, 0.3), (1e150, 1e150)])
guards("mech.distance", 2, extra=[((1e300, 1e300), "NONFINITE"), ((-1e300, 1e300), "NONFINITE")])
add("mech.time", lambda d, v: d / v, [(100, 4), (1, 3), (0, 5), (-10, 2), (1e-300, 1e300)])
guards("mech.time", 2, div0=[(1, 0)], extra=[((1e300, 1e-300), "NONFINITE")])
add("mech.acceleration", lambda dv, t: dv / t, [(20, 4), (-9.81, 1), (0, 2), (1, 3), (1e-200, 1e100)])
guards("mech.acceleration", 2, div0=[(1, 0)])
# Newton's second law F = m a (HRK 5-1); m >= 0 guarded.
add("mech.force", lambda m, a: m * a, [(2, 9.81), (0, 100), (3, -4), (1e-150, 1e-150), (1e150, 1e150)])
guards("mech.force", 2, domain=[(-1, 2), (-1e-300, 0)], extra=[((1e200, 1e200), "NONFINITE")])
add("mech.mass_from_force", lambda f, a: f / a, [(19.62, 9.81), (10, -2), (0, 5), (1, 3)])
guards("mech.mass_from_force", 2, div0=[(1, 0)])
# Work W = F d and power P = W / t (HRK 7-1, 7-9).
add("mech.work", lambda f, d: f * d, [(10, 5), (-3, 2), (0, 1e300), (0.1, 0.2)])
guards("mech.work", 2, extra=[((1e200, 1e200), "NONFINITE")])
add("mech.power", lambda w, t: w / t, [(100, 4), (1, 3), (0, 2), (-6, 2)])
guards("mech.power", 2, div0=[(1, 0)])
# Kinetic energy KE = m v^2 / 2, momentum p = m v, impulse J = F t (HRK 7-6, 9-1).
add("mech.kinetic_energy", lambda m, v: m * v * v / 2, [(2, 3), (1, -4), (0, 1e100), (0.1, 0.3), (1e-300, 1e150)])
guards("mech.kinetic_energy", 2, domain=[(-2, 3)], extra=[((1e300, 1e300), "NONFINITE")])
add("mech.momentum", lambda m, v: m * v, [(2, 3), (2, -3), (0, 5), (1e-200, 1e200), (0.1, 0.7)])
guards("mech.momentum", 2, domain=[(-2, 3)])
add("mech.impulse", lambda f, t: f * t, [(10, 0.5), (-3, 2), (0, 9), (0.1, 0.7)])
guards("mech.impulse", 2)
# Moment of a force about a point, perpendicular arm: tau = F r (HRK 11-2).
add("mech.torque", lambda f, r: f * r, [(10, 0.3), (-5, 2), (0, 4), (1e200, 1e100)])
guards("mech.torque", 2)
# Rotation (HRK ch. 10-12): omega = theta/t, 1 rev/min = 2 pi / 60 rad/s,
# K = I omega^2 / 2, L = I omega.
add("mech.angular_speed", lambda a, t: a / t, [(2 * math.pi, 1), (math.pi, 2), (0, 3), (-1, 4)])
guards("mech.angular_speed", 2, div0=[(1, 0)])
add("mech.rpm_to_rad_s", lambda n: n * TAU / 60, [(60,), (0,), (-30,), (3000,), (1e-300,), (1e300,)])
guards("mech.rpm_to_rad_s", 1)
add("mech.rad_s_to_rpm", lambda w: w * 60 / TAU, [(2 * math.pi,), (0,), (1,), (-100,), (1e300,), (1e-300,)])
guards("mech.rad_s_to_rpm", 1)
add("mech.rotational_energy", lambda i, w: i * w * w / 2, [(2, 3), (0.5, -4), (0, 1e10), (1e-10, 1e5)])
guards("mech.rotational_energy", 2, domain=[(-2, 3)])
add("mech.angular_momentum", lambda i, w: i * w, [(2, 3), (2, -3), (0, 5), (0.1, 0.3)])
guards("mech.angular_momentum", 2)
# Uniform circular motion a = v^2 / r, F = m v^2 / r (HRK 4-6, 6-3); r > 0.
add("mech.centripetal_accel", lambda v, r: v * v / r, [(10, 5), (-10, 5), (0, 1), (3, 0.7), (1e100, 1e50)])
guards("mech.centripetal_accel", 2, domain=[(1, 0), (1, -2)], extra=[((1e200, 1e-200), "NONFINITE")])
add("mech.centripetal_force", lambda m, v, r: m * v * v / r,
    [(2, 10, 5), (0, 3, 1), (1.5, -3, 0.7), (1e-100, 1e100, 1e50)])
guards("mech.centripetal_force", 3, domain=[(-1, 2, 3), (1, 2, 0), (1, 2, -3)])
# Hooke's law (HRK 7-8): restoring force F = -k x, energy k x^2 / 2;
# oscillators T = 2 pi sqrt(m/k), small-angle pendulum T = 2 pi sqrt(L/g) (HRK 15).
add("mech.spring_force", lambda k, x: -k * x, [(100, 0.1), (100, -0.1), (0, 5), (250, 0.02)])
guards("mech.spring_force", 2, domain=[(-1, 2)])
add("mech.spring_energy", lambda k, x: k * x * x / 2, [(100, 0.1), (100, -0.2), (0, 3), (1e-300, 1e150)])
guards("mech.spring_energy", 2, domain=[(-1, 2)])
add("mech.spring_period", lambda m, k: TAU * mp.sqrt(m / k), [(1, 1), (4, 1), (0.5, 200), (1e-6, 1e6), (1e100, 1e-100)])
guards("mech.spring_period", 2, domain=[(0, 1), (1, 0), (-1, 1), (1, -1)])
add("mech.pendulum_period", lambda l, g: TAU * mp.sqrt(l / g),
    [(9.80665, 9.80665), (1, 9.81), (0.25, 9.80665), (1e-10, 1), (1e100, 1e-100)])
guards("mech.pendulum_period", 2, domain=[(0, 9.81), (1, 0), (-1, 9.81), (1, -9.81)])
# Stress and pressure sigma = F / A (Gere 1.2), tension positive; A > 0.
add("mech.pressure", lambda f, a: f / a, [(100, 2), (-100, 2), (0, 1), (1, 3)])
guards("mech.pressure", 2, domain=[(1, 0), (1, -2)])
add("mech.stress", lambda f, a: f / a, [(1000, 0.01), (-500, 0.02), (0, 1), (1e6, 1e-6)])
guards("mech.stress", 2, domain=[(1, 0), (1, -2)], extra=[((1e300, 1e-300), "NONFINITE")])
# Engineering strain eps = dL / L0 (Gere 1.2); moduli E = sigma/eps,
# G = tau/gamma (Gere 1.6), K = -dP/(dV/V), nu = -eps_lat/eps_axial (Gere 1.5).
add("mech.strain", lambda dl, l: dl / l, [(0.002, 2), (-0.001, 1), (0, 5), (1, 3)])
guards("mech.strain", 2, div0=[(1, 0)])
add("mech.young_modulus", lambda s, e: s / e, [(2e8, 0.001), (-2e8, -0.001), (0, 0.5), (1, 3)])
guards("mech.young_modulus", 2, div0=[(1, 0)])
add("mech.shear_modulus", lambda s, g: s / g, [(8e7, 0.001), (0, 1), (1, 3), (-1, -2)])
guards("mech.shear_modulus", 2, div0=[(1, 0)])
add("mech.bulk_modulus", lambda dp, ev: -dp / ev, [(1e6, -0.001), (1e6, 0.001), (0, 0.1), (1, 3)])
guards("mech.bulk_modulus", 2, div0=[(1, 0)])
add("mech.poisson_ratio", lambda lat, ax: -lat / ax, [(-0.0003, 0.001), (0.0003, -0.001), (0, 0.1), (1, 3)])
guards("mech.poisson_ratio", 2, div0=[(1, 0)])
# Machines (Hibbeler; Shigley 13): MA = F_out/F_in, eta% = 100 out/in.
add("mech.mechanical_advantage", lambda o, i: o / i, [(100, 25), (1, 3), (0, 5), (-4, 2)])
guards("mech.mechanical_advantage", 2, div0=[(1, 0)])
add("mech.efficiency", lambda o, i: 100 * o / i, [(80, 100), (1, 3), (0, 5), (120, 100)])
guards("mech.efficiency", 2, div0=[(1, 0)], extra=[((1e307, 1e-3), "NONFINITE")])
# Gear train (Shigley 13-5): ratio = N_driven / N_driver, n_out = n_in / ratio,
# T_out = T_in ratio eta (eta as a fraction).
add("mech.gear_ratio", lambda a, b: a / b, [(40, 10), (10, 40), (0, 10), (7, 3)])
guards("mech.gear_ratio", 2, div0=[(1, 0)])
add("mech.output_rpm", lambda n, r: n / r, [(1000, 4), (1000, 0.25), (0, 3), (100, 3)])
guards("mech.output_rpm", 2, div0=[(1, 0)])
add("mech.output_torque", lambda t, r, e: t * r * e, [(10, 4, 0.9), (10, 4, 1), (0, 3, 0.9), (1, 3, 0.7)])
guards("mech.output_torque", 3)
# Rolling wheel (HRK 12-1): v = omega r, rpm = 60 v / (2 pi r).
add("mech.wheel_linear_speed", lambda r, w: r * w, [(0.5, 10), (0.3, -2), (0, 5), (0.1, 0.7)])
guards("mech.wheel_linear_speed", 2)
add("mech.rolling_rpm", lambda v, r: 60 * v / (TAU * r), [(1, 1), (10, 0.5), (0, 1), (-5, 0.3), (1e300, 1e-5)])
guards("mech.rolling_rpm", 2, domain=[(1, 0), (1, -1)])
# Coulomb friction F = mu N; incline component m g sin(theta) (Hibbeler 8).
add("mech.friction_force", lambda mu, n: mu * n, [(0.3, 100), (0, 100), (0.5, 0.1), (1e-10, 1e10)])
guards("mech.friction_force", 2)
add("mech.incline_force", lambda m, g, a: m * g * mp.sin(a),
    [(10, 9.81, SIXTH_PI), (10, 9.81, 0), (2, 9.80665, HALF_PI), (1, 9.8, -0.3)])
guards("mech.incline_force", 3)
# Level-ground projectile range R = v^2 sin(2 theta) / g (HRK 4-4).
add("mech.projectile_range", lambda v, a, g: v * v * mp.sin(2 * a) / g,
    [(10, QUARTER_PI, 9.81), (10, 0, 9.81), (20, 0.3, 9.80665), (10, HALF_PI, 9.81), (0, 0.5, 9.81)])
guards("mech.projectile_range", 3, domain=[(-1, 0.5, 9.8), (1, 0.5, 0), (1, 0.5, -9.8)])

# ---------------------------------------------------------------- phys.* ----
# de Broglie lambda = h / |p| (HRK 45-1).
add("phys.de_broglie", lambda p: H_PLANCK / abs(p), [(1e-24,), (-1e-24,), (6.62607015e-34,), (1.5e-27,)])
guards("phys.de_broglie", 1, div0=[(0,), (-0.0,)])
# Constant-acceleration kinematics (HRK 2-6): s = u t + a t^2/2, v = u + a t,
# v^2 = u^2 + 2 a s (magnitude returned).
_KS = [(0, 9.81, 2), (10, -2, 3), (5, 0, 4), (0, 0, 0), (1.5, 0.3, 0.7), (-3, 1, 8)]
for u, a, t in _KS:
    want = float(M(u) * M(t) + M(a) * M(t) ** 2 / 2)
    scale = float(abs(M(u) * M(t)) + abs(M(a) * M(t) ** 2 / 2))   # cancellation-aware
    CASES.append(("phys.kinematic_s", [u, a, t], want, REL * scale))
guards("phys.kinematic_s", 3)
add("phys.kinematic_v", lambda u, a, t: u + a * t, [(0, 9.81, 2), (10, -2, 3), (5, 0, 4), (0.5, 0.25, 4)])
guards("phys.kinematic_v", 3)
add("phys.kinematic_v2", lambda u, a, s: mp.sqrt(u * u + 2 * a * s),
    [(0, 9.81, 10), (3, 2, 4), (10, -2, 25), (-4, 0, 0), (1.5, 0.3, 0.7)])
guards("phys.kinematic_v2", 3, domain=[(1, -1, 1), (0, 1, -1)])
# Rest energy E = m c^2 and photon energy E = h f (HRK 21-1, 44-2).
add("phys.mass_energy", lambda m: m * C_LIGHT ** 2, [(1,), (0,), (1e-30,), (1e280,)])
guards("phys.mass_energy", 1, domain=[(-1,)], extra=[((1e300,), "NONFINITE")])
add("phys.photon_energy", lambda f: H_PLANCK * f, [(1,), (5e14,), (0,), (1e300,)])
guards("phys.photon_energy", 1, domain=[(-1,)])
# Gravitational potential energy U = m g h (HRK 8-2); h and g signed, m >= 0.
add("phys.potential_energy", lambda m, g, h: m * g * h, [(2, 9.81, 10), (0, 9.81, 10), (1, 9.80665, -5), (3, 1.62, 2)])
guards("phys.potential_energy", 3, domain=[(-1, 9.8, 2)])
# Projectile on level ground (HRK 4-4), g optional (default g0).
add("phys.projectile_max_height", lambda v, a, g=G0: v * v * mp.sin(a) ** 2 / (2 * g),
    [(10, HALF_PI), (10, 0), (10, 0.5, 9.81), (20, QUARTER_PI, 1.62), (10, 0.5)])
add("phys.projectile_time", lambda v, a, g=G0: 2 * v * mp.sin(a) / g,
    [(10, HALF_PI), (10, 0), (10, 0.5, 9.81), (20, SIXTH_PI, 1.62), (10, 0.5), (10, -0.5)])
for _op in ("phys.projectile_max_height", "phys.projectile_time"):
    ERRORS += [(_op, [10], "ARG"), (_op, [10, 0.5, 9.81, 1], "ARG"), (_op, ["10", 0.5], "TYPE"),
               (_op, [10, "0.5"], "TYPE"), (_op, [10, 0.5, "9.81"], "TYPE"),
               (_op, [-1, 0.5], "DOMAIN"), (_op, [1, 0.5, 0], "DOMAIN"), (_op, [1, 0.5, -9.81], "DOMAIN")]
ERRORS.append(("phys.projectile_max_height", [1e200, 1, 1e-200], "NONFINITE"))
# Average speed d / t (HRK 2-2); signed, negative time accepted.
add("phys.speed", lambda d, t: d / t, [(100, 9.58), (0, 1), (1, 3), (-10, 2)])
guards("phys.speed", 2, div0=[(1, 0)])
# tau = r F sin(theta) (HRK 11-2), W = F d cos(theta) (HRK 7-1), W = m g.
add("phys.torque", lambda r, f, a: r * f * mp.sin(a),
    [(0.5, 10, HALF_PI), (0.5, 10, 0), (2, 3, SIXTH_PI), (1, 1, -HALF_PI)])
guards("phys.torque", 3)
add("phys.weight", lambda m, g: m * g, [(10, 9.80665), (0, 9.81), (70, 1.62), (2, -9.81)])
guards("phys.weight", 2, domain=[(-1, 9.81)])
add("phys.work", lambda f, d, a: f * d * mp.cos(a),
    [(10, 5, 0), (10, 5, HALF_PI), (10, 5, math.pi), (3, 4, THIRD_PI)])
guards("phys.work", 3)

# ----------------------------------------------------------------- eng.* ----
# Capacitors (Nilsson 6.3): parallel C = sum C_i, series 1/C = sum 1/C_i.
_sum = lambda xs: mp.fsum(xs)
_rec = lambda xs: 1 / mp.fsum(1 / x for x in xs)
add("eng.capacitance_parallel", _sum, [([1e-6, 2e-6, 3e-6],), ([0],), ([5],), ([1e-12] * 7,), ([1e300, 1e300],)])
add("eng.capacitance_series", _rec, [([1e-6, 1e-6],), ([2, 3, 6],), ([5],), ([1e-12, 2e-12],), ([1e300, 1e300],)])
# Resistors (Nilsson 3.1-3.2): series R = sum R_i, parallel 1/R = sum 1/R_i.
add("eng.resistance_series", _sum, [([1, 2, 3],), ([0],), ([0.1, 0.2],), ([1e-300, 1e-300],)])
add("eng.resistance_parallel", _rec, [([100, 100],), ([2, 3, 6],), ([5],), ([1, 1, 1, 1],), ([1e300, 1e300],), ([1e-300, 3e-300],)])
for _op in ("eng.capacitance_parallel", "eng.capacitance_series", "eng.resistance_series", "eng.resistance_parallel"):
    ERRORS += [(_op, [], "ARG"), (_op, [[1], [2]], "ARG"), (_op, [5], "TYPE"), (_op, ["1,2"], "TYPE"),
               (_op, [[1, "2"]], "TYPE"), (_op, [[1, True]], "TYPE"), (_op, [[]], "EMPTY"),
               (_op, [[1, -1]], "DOMAIN")]
for _op in ("eng.capacitance_series", "eng.resistance_parallel"):
    ERRORS += [(_op, [[0]], "DOMAIN"), (_op, [[1, 0]], "DOMAIN")]
for _op in ("eng.capacitance_parallel", "eng.resistance_series"):
    ERRORS += [(_op, [[1e308, 1e308]], "NONFINITE")]
# Current divider (Nilsson 3.4): I_1 = I R_2 / (R_1 + R_2).
add("eng.current_divider_two", lambda i, r1, r2: i * r2 / (r1 + r2), [(1, 100, 100), (2, 100, 300), (0, 1, 2), (-3, 1, 2), (1, 1e-300, 1e300)])
guards("eng.current_divider_two", 3, domain=[(1, 0, 1), (1, 1, 0), (1, -1, 2), (1, 2, -1)])
# Heat rate P = Q / t; Q = m c dT (Cengel 1-3); hydraulic power P = rho g Q h.
add("eng.heat_power", lambda q, t: q / t, [(1000, 10), (0, 5), (1, 3), (-500, 10)])
guards("eng.heat_power", 2, div0=[(1, 0)])
add("eng.hydraulic_power", lambda r, g, q, h: r * g * q * h,
    [(1000, 9.81, 0.1, 10), (0, 9.81, 1, 1), (998.2, 9.80665, 0.05, 25), (1000, 9.81, 0.1, -2)])
guards("eng.hydraulic_power", 4, domain=[(-1, 9.8, 1, 1)])
add("eng.thermal_energy", lambda m, c, dt: m * c * dt, [(1, 4186, 10), (0, 4186, 10), (2, 900, -5), (0.5, 385, 0.3)])
guards("eng.thermal_energy", 3, domain=[(-1, 4186, 1), (1, -1, 1)])
# Joule power P = V^2 / R (Nilsson 1.6); R > 0.
add("eng.power_vr", lambda v, r: v * v / r, [(10, 5), (-10, 5), (0, 5), (1, 3), (1e100, 1e50)])
guards("eng.power_vr", 2, div0=[(10, 0)], domain=[(10, -5)], extra=[((1e200, 1e-200), "NONFINITE")])
# Spring constant k = F / x with F the applied force (Hooke).
add("eng.spring_constant", lambda f, x: f / x, [(10, 0.02), (0, 1), (-10, -0.02), (1, 3)])
guards("eng.spring_constant", 2, div0=[(1, 0)])


# ------------------------------------------------------------ properties ----
def _ok(run, op, args, fails):
    kind, v = run(op, args)
    if kind != "ok":
        fails.append(f"{op}{args} -> {kind} {v}")
        return None
    return v


def _close(a, b, rel=1e-14, ab=0.0):
    return a is not None and b is not None and abs(a - b) <= rel * max(abs(a), abs(b)) + ab


def _mag(rng, lo=-3, hi=3):
    return 10 ** rng.uniform(lo, hi)


def prop_scaling_laws(run):
    """Dimensional scaling: KE ~ v^2, a ~ 1/r, T ~ sqrt(L), R ~ v^2 and 1/g, sigma ~ 1/A."""
    rng, fails = random.Random(4101), []
    laws = [
        ("mech.kinetic_energy", lambda x: [x[0], 2 * x[1]], 4.0, 2),
        ("mech.spring_energy", lambda x: [x[0], 2 * x[1]], 4.0, 2),
        ("mech.rotational_energy", lambda x: [x[0], 2 * x[1]], 4.0, 2),
        ("mech.centripetal_accel", lambda x: [x[0], 2 * x[1]], 0.5, 2),
        ("mech.centripetal_force", lambda x: [3 * x[0], x[1], x[2]], 3.0, 3),
        ("mech.pendulum_period", lambda x: [4 * x[0], x[1]], 2.0, 2),
        ("mech.spring_period", lambda x: [x[0], 4 * x[1]], 0.5, 2),
        ("mech.projectile_range", lambda x: [2 * x[0], x[1], x[2]], 4.0, 3),
        ("mech.projectile_range", lambda x: [x[0], x[1], 2 * x[2]], 0.5, 3),
        ("mech.stress", lambda x: [x[0], 2 * x[1]], 0.5, 2),
        ("phys.projectile_max_height", lambda x: [2 * x[0], x[1]], 4.0, 2),
        ("phys.projectile_time", lambda x: [2 * x[0], x[1]], 2.0, 2),
        ("phys.kinematic_s", lambda x: [2 * x[0], 2 * x[1], x[2]], 2.0, 3),
        ("eng.power_vr", lambda x: [2 * x[0], x[1]], 4.0, 2),
        ("eng.hydraulic_power", lambda x: [x[0], x[1], 3 * x[2], x[3]], 3.0, 4),
        ("eng.thermal_energy", lambda x: [x[0], x[1], -2 * x[2]], -2.0, 3),
    ]
    for op, scale, factor, n in laws:
        for _ in range(25):
            x = [_mag(rng) for _ in range(n)]
            if "projectile" in op:
                x[1] = rng.uniform(0.05, 1.5)
            a, b = _ok(run, op, x, fails), _ok(run, op, scale(x), fails)
            if a is not None and b is not None and not _close(b, factor * a, 4e-15):
                fails.append(f"{op}: f(scaled {x}) = {b}, expected {factor} x {a}")
    return fails


def prop_symmetry_and_signs(run):
    """Odd/even laws and the minus-sign conventions."""
    rng, fails = random.Random(4102), []
    for _ in range(40):
        k, x, m, v, r = _mag(rng), _mag(rng), _mag(rng), _mag(rng), _mag(rng)
        pairs = [
            (("mech.spring_force", [k, x]), ("mech.spring_force", [k, -x]), -1.0),
            (("mech.spring_energy", [k, x]), ("mech.spring_energy", [k, -x]), 1.0),
            (("mech.kinetic_energy", [m, v]), ("mech.kinetic_energy", [m, -v]), 1.0),
            (("mech.centripetal_accel", [v, r]), ("mech.centripetal_accel", [-v, r]), 1.0),
            (("eng.power_vr", [v, r]), ("eng.power_vr", [-v, r]), 1.0),
            (("phys.de_broglie", [x * 1e-27]), ("phys.de_broglie", [-x * 1e-27]), 1.0),
            (("phys.kinematic_v2", [v, k, x]), ("phys.kinematic_v2", [-v, k, x]), 1.0),
            (("mech.projectile_range", [v, 0.3 * k / (1 + k), 9.81]), ("mech.projectile_range", [v, -0.3 * k / (1 + k), 9.81]), -1.0),
            (("mech.stress", [m, r]), ("mech.stress", [-m, r]), -1.0),
        ]
        for (op1, a1), (op2, a2), sign in pairs:
            p, q = _ok(run, op1, a1, fails), _ok(run, op2, a2, fails)
            if p is not None and q is not None and q != sign * p:
                fails.append(f"{op1}{a1}={p} vs {op2}{a2}={q}, expected factor {sign}")
        if _ok(run, "mech.spring_force", [k, x], fails) is not None and run("mech.spring_force", [k, x])[1] >= 0:
            fails.append(f"spring_force({k},{x}) must oppose a positive displacement")
        nu, eps = rng.uniform(0.0, 0.5), rng.choice([-1, 1]) * _mag(rng, -5, -2)
        got = _ok(run, "mech.poisson_ratio", [-nu * eps, eps], fails)
        if got is not None and not _close(got, nu, 1e-15, 1e-17):
            fails.append(f"poisson_ratio(-{nu}*{eps}, {eps}) = {got}, expected {nu}")
        bk, ev = _mag(rng, 8, 11), -_mag(rng, -5, -2)
        got = _ok(run, "mech.bulk_modulus", [-bk * ev, ev], fails)
        if got is not None and not _close(got, bk, 1e-15):
            fails.append(f"bulk_modulus(-{bk}*{ev}, {ev}) = {got}, expected {bk} (compression gives K > 0)")
        th, sp = rng.uniform(0.05, 1.5), _mag(rng, 0, 2)
        r1 = _ok(run, "mech.projectile_range", [sp, th, 9.81], fails)
        r2 = _ok(run, "mech.projectile_range", [sp, math.pi / 2 - th, 9.81], fails)
        if not _close(r1, r2, 1e-13):
            fails.append(f"projectile_range complementary angles {th}: {r1} vs {r2}")
    return fails


def prop_roundtrips(run):
    """Inverse pairs and formula consistency across ops."""
    rng, fails = random.Random(4103), []
    for _ in range(40):
        x, d, t, m, a = (rng.choice([-1, 1]) * _mag(rng), _mag(rng), _mag(rng), _mag(rng), _mag(rng))
        w = _ok(run, "mech.rpm_to_rad_s", [x], fails)
        back = _ok(run, "mech.rad_s_to_rpm", [w], fails) if w is not None else None
        if not _close(back, x, 1e-15):
            fails.append(f"rad_s_to_rpm(rpm_to_rad_s({x})) = {back}")
        v = _ok(run, "mech.velocity", [d, t], fails)
        if not _close(_ok(run, "mech.distance", [v, t], fails), d, 5e-16):
            fails.append(f"distance(velocity({d},{t}),{t}) != {d}")
        if not _close(_ok(run, "mech.time", [d, v], fails), t, 5e-16):
            fails.append(f"time({d}, velocity({d},{t})) != {t}")
        f = _ok(run, "mech.force", [m, a], fails)
        if not _close(_ok(run, "mech.mass_from_force", [f, a], fails), m, 5e-16):
            fails.append(f"mass_from_force(force({m},{a}),{a}) != {m}")
        F, A, dl, L = _mag(rng), _mag(rng), _mag(rng, -4, -2), _mag(rng, 0, 1)
        s, e = _ok(run, "mech.stress", [F, A], fails), _ok(run, "mech.strain", [dl, L], fails)
        E = _ok(run, "mech.young_modulus", [s, e], fails)
        if not _close(E, float(M(F) * M(L) / (M(A) * M(dl))), 2e-15):
            fails.append(f"young_modulus(stress({F},{A}), strain({dl},{L})) = {E}")
        k, xx = _mag(rng), rng.choice([-1, 1]) * _mag(rng)
        sf = _ok(run, "mech.spring_force", [k, xx], fails)
        kk = _ok(run, "eng.spring_constant", [-sf, xx], fails)
        if not _close(kk, k, 5e-16):
            fails.append(f"spring_constant(-spring_force({k},{xx}),{xx}) = {kk}, expected {k}")
        c, dT = _mag(rng, 2, 4), rng.uniform(-50, 50)
        q = _ok(run, "eng.thermal_energy", [m, c, dT], fails)
        p = _ok(run, "eng.heat_power", [q, t], fails)
        if not _close(p, float(M(m) * M(c) * M(dT) / M(t)), 2e-15):
            fails.append(f"heat_power(thermal_energy({m},{c},{dT}),{t}) = {p}")
    return fails


def prop_drivetrain(run):
    """Gear train power balance T_out n_out = eta T_in n_in; rolling wheel v = omega r."""
    rng, fails = random.Random(4104), []
    for _ in range(40):
        z1, z2 = rng.randint(8, 120), rng.randint(8, 120)
        n, T, eta = _mag(rng, 1, 4), _mag(rng, -1, 3), rng.uniform(0.5, 1.0)
        ratio = _ok(run, "mech.gear_ratio", [z2, z1], fails)
        n_out = _ok(run, "mech.output_rpm", [n, ratio], fails)
        t_out = _ok(run, "mech.output_torque", [T, ratio, eta], fails)
        if n_out is not None and t_out is not None and not _close(n_out * t_out, n * T * eta, 4e-15):
            fails.append(f"gear {z2}/{z1}: n_out T_out = {n_out * t_out}, expected {n * T * eta}")
        if not _close(n_out, n * z1 / z2, 4e-15):
            fails.append(f"output_rpm({n}, {z2}/{z1}) = {n_out}")
        v, r = _mag(rng), _mag(rng, -2, 0)
        rpm = _ok(run, "mech.rolling_rpm", [v, r], fails)
        w = _ok(run, "mech.rpm_to_rad_s", [rpm], fails) if rpm is not None else None
        back = _ok(run, "mech.wheel_linear_speed", [r, w], fails) if w is not None else None
        if not _close(back, v, 4e-15):
            fails.append(f"wheel_linear_speed(r, rpm_to_rad_s(rolling_rpm({v},{r}))) = {back}")
        fo, fi = _mag(rng), _mag(rng)
        ma = _ok(run, "mech.mechanical_advantage", [fo, fi], fails)
        ef = _ok(run, "mech.efficiency", [fo, fi], fails)
        if not _close(ef, 100 * ma, 4e-16):
            fails.append(f"efficiency({fo},{fi}) = {ef} is not 100 x mechanical_advantage {ma}")
    return fails


def prop_kinematics_energy(run):
    """v^2 = u^2 + 2as on the path of s(t), v(t); energy conservation; projectile identities."""
    rng, fails = random.Random(4105), []
    for _ in range(40):
        u, a, t = _mag(rng, -1, 2), _mag(rng, -1, 2), _mag(rng, -1, 2)
        s = _ok(run, "phys.kinematic_s", [u, a, t], fails)
        v2 = _ok(run, "phys.kinematic_v2", [u, a, s], fails) if s is not None else None
        v1 = _ok(run, "phys.kinematic_v", [u, a, t], fails)
        if not _close(v2, abs(v1), 4e-15):
            fails.append(f"kinematic_v2(u,a,s(t)) = {v2} vs kinematic_v = {v1} for {u},{a},{t}")
        m, g, h = _mag(rng), _mag(rng, 0, 1.5), _mag(rng)
        pe = _ok(run, "phys.potential_energy", [m, g, h], fails)
        ke = _ok(run, "mech.kinetic_energy", [m, math.sqrt(2 * g * h)], fails)
        if not _close(pe, ke, 4e-15):
            fails.append(f"m g h = {pe} vs 1/2 m (2gh) = {ke}")
        if not _close(_ok(run, "phys.weight", [m, g], fails), _ok(run, "mech.force", [m, g], fails), 0):
            fails.append(f"weight({m},{g}) != force({m},{g})")
        sp, th = _mag(rng, 0, 2), rng.uniform(0.05, 1.5)
        R = _ok(run, "mech.projectile_range", [sp, th, 9.80665], fails)
        T = _ok(run, "phys.projectile_time", [sp, th], fails)
        H = _ok(run, "phys.projectile_max_height", [sp, th], fails)
        if R is not None and T is not None and not _close(R, sp * math.cos(th) * T, 4e-15):
            fails.append(f"range {R} != v cos(t) T = {sp * math.cos(th) * T}")
        if R is not None and H is not None and not _close(4 * H, R * math.tan(th), 4e-15):
            fails.append(f"4 H = {4 * H} != R tan(t) = {R * math.tan(th)}")
        T2 = _ok(run, "phys.projectile_time", [sp, th, 9.80665], fails)
        if T != T2:
            fails.append(f"projectile_time default g {T} != explicit 9.80665 {T2}")
        F, r = _mag(rng), _mag(rng)
        if _ok(run, "phys.torque", [r, F, HALF_PI], fails) != _ok(run, "mech.torque", [F, r], fails):
            fails.append(f"phys.torque(r,F,pi/2) != mech.torque(F,r) for {r},{F}")
        if _ok(run, "phys.work", [F, r, 0], fails) != _ok(run, "mech.work", [F, r], fails):
            fails.append(f"phys.work(F,d,0) != mech.work(F,d) for {F},{r}")
        if not _close(_ok(run, "phys.speed", [F, r], fails), _ok(run, "mech.velocity", [F, r], fails), 0):
            fails.append(f"phys.speed != mech.velocity for {F},{r}")
        p = _mag(rng, -30, -20)
        lam = _ok(run, "phys.de_broglie", [p], fails)
        if lam is not None and not _close(lam * p, float(H_PLANCK), 4e-16):
            fails.append(f"de_broglie({p}) x p = {lam * p}, expected h")
        f = _mag(rng, 10, 20)
        e = _ok(run, "phys.photon_energy", [f], fails)
        if e is not None and not _close(e / f, float(H_PLANCK), 4e-16):
            fails.append(f"photon_energy({f}) / f = {e / f}, expected h")
    return fails


def prop_networks(run):
    """Series/parallel bounds, permutation invariance, n equal values, R/C duality, KCL."""
    rng, fails = random.Random(4106), []
    for _ in range(40):
        xs = [_mag(rng) for _ in range(rng.randint(1, 8))]
        par = _ok(run, "eng.resistance_parallel", [xs], fails)
        ser = _ok(run, "eng.resistance_series", [xs], fails)
        if par is None or ser is None:
            continue
        if par > min(xs) * (1 + 1e-15) or ser < max(xs) * (1 - 1e-15):
            fails.append(f"bounds: parallel {par} > min or series {ser} < max for {xs}")
        ys = xs[:]
        rng.shuffle(ys)
        if not _close(_ok(run, "eng.resistance_parallel", [ys], fails), par, 2e-15):
            fails.append(f"resistance_parallel not permutation invariant: {xs}")
        if not _close(_ok(run, "eng.resistance_series", [ys], fails), ser, 2e-15):
            fails.append(f"resistance_series not permutation invariant: {xs}")
        if _ok(run, "eng.capacitance_series", [xs], fails) != par:
            fails.append(f"capacitance_series != resistance_parallel formula for {xs}")
        if _ok(run, "eng.capacitance_parallel", [xs], fails) != ser:
            fails.append(f"capacitance_parallel != resistance_series formula for {xs}")
        n, R = len(xs), xs[0]
        if not _close(_ok(run, "eng.resistance_parallel", [[R] * n], fails), R / n, 2e-15):
            fails.append(f"parallel of {n} x {R} != {R / n}")
        I, r1, r2 = rng.uniform(-10, 10), _mag(rng), _mag(rng)
        i1 = _ok(run, "eng.current_divider_two", [I, r1, r2], fails)
        i2 = _ok(run, "eng.current_divider_two", [I, r2, r1], fails)
        if i1 is not None and i2 is not None and not _close(i1 + i2, I, 2e-15, 1e-15 * abs(I)):
            fails.append(f"KCL: {i1} + {i2} != {I}")
        if i1 is not None and not _close(i1 * r1, I * float(M(r1) * M(r2) / (M(r1) + M(r2))), 3e-15):
            fails.append(f"divider: I1 R1 = {i1 * r1} != I R1||R2")
    return fails


def prop_guards_and_zero_load(run):
    """Physically impossible negatives give DOMAIN, the positive mirror is ok; zero load gives 0."""
    rng, fails = random.Random(4107), []
    guarded = [  # (op, n args, guarded position)
        ("mech.velocity", 2, 1), ("mech.force", 2, 0), ("mech.kinetic_energy", 2, 0), ("mech.momentum", 2, 0),
        ("mech.rotational_energy", 2, 0), ("mech.centripetal_accel", 2, 1), ("mech.centripetal_force", 3, 0),
        ("mech.centripetal_force", 3, 2), ("mech.spring_force", 2, 0), ("mech.spring_energy", 2, 0),
        ("mech.spring_period", 2, 0), ("mech.spring_period", 2, 1), ("mech.pendulum_period", 2, 0),
        ("mech.pendulum_period", 2, 1), ("mech.pressure", 2, 1), ("mech.stress", 2, 1), ("mech.rolling_rpm", 2, 1),
        ("mech.projectile_range", 3, 0), ("mech.projectile_range", 3, 2), ("phys.mass_energy", 1, 0),
        ("phys.photon_energy", 1, 0), ("phys.potential_energy", 3, 0), ("phys.weight", 2, 0),
        ("phys.projectile_time", 2, 0), ("phys.projectile_max_height", 2, 0), ("eng.power_vr", 2, 1),
        ("eng.current_divider_two", 3, 1), ("eng.current_divider_two", 3, 2), ("eng.hydraulic_power", 4, 0),
        ("eng.thermal_energy", 3, 0), ("eng.thermal_energy", 3, 1),
    ]
    for op, n, pos in guarded:
        for _ in range(3):
            args = [_mag(rng, -1, 1) for _ in range(n)]
            if "projectile" in op:
                args[1] = rng.uniform(0.1, 1.4)
            neg = args[:]
            neg[pos] = -neg[pos]
            if run(op, neg) != ("err", "DOMAIN"):
                fails.append(f"{op}{neg}: negative argument {pos} must be DOMAIN, got {run(op, neg)}")
            if run(op, args)[0] != "ok":
                fails.append(f"{op}{args}: positive mirror must be ok, got {run(op, args)}")
    zero_load = [  # (op, args with the load set to 0)
        ("mech.force", [5, 0]), ("mech.work", [0, 3]), ("mech.torque", [0, 2]), ("mech.kinetic_energy", [3, 0]),
        ("mech.spring_force", [100, 0]), ("mech.spring_energy", [100, 0]), ("mech.stress", [0, 0.01]),
        ("mech.strain", [0, 2]), ("mech.friction_force", [0.3, 0]), ("mech.incline_force", [10, 9.81, 0]),
        ("mech.projectile_range", [0, 0.5, 9.81]), ("mech.output_torque", [0, 4, 0.9]),
        ("phys.torque", [0.5, 0, 1]), ("phys.work", [0, 5, 0.3]), ("phys.kinematic_s", [0, 0, 5]),
        ("phys.projectile_time", [0, 0.7]), ("phys.potential_energy", [5, 9.81, 0]),
        ("eng.thermal_energy", [1, 4186, 0]), ("eng.hydraulic_power", [1000, 9.81, 0, 10]),
        ("eng.current_divider_two", [0, 3, 4]), ("eng.power_vr", [0, 7]),
    ]
    for op, args in zero_load:
        got = run(op, args)
        if got[0] != "ok" or got[1] != 0:
            fails.append(f"{op}{args}: zero load must give 0, got {got}")
    return fails


PROPERTIES = [prop_scaling_laws, prop_symmetry_and_signs, prop_roundtrips, prop_drivetrain,
              prop_kinematics_energy, prop_networks, prop_guards_and_zero_load]


# --------------------------------------------------------- known defects ----
# (op, args, (kind, engine value), correct value, explanation). Not in CASES.
# The correct values are the true results (mpmath above), all ordinary doubles.
def _f(x):
    return float(x)


# Found by this file, fixed in v2.6 and now checked by verify/themes/mechanics_fixes.py.
# Kept as the record.
FIXED_IN_V2_6 = [
    ("mech.spring_period", [1e-300, 1e300], ("ok", 0.0), _f(TAU * mp.sqrt(M(1e-300) / M(1e300))),
     "src/mechanics.rs: TAU*(m/k).sqrt(); m/k = 1e-600 underflows to 0, so a wrong finite 0.0. Use sqrt(m)/sqrt(k)."),
    ("mech.spring_period", [1e300, 1e-300], ("err", "NONFINITE"), _f(TAU * mp.sqrt(M(1e300) / M(1e-300))),
     "src/mechanics.rs: m/k = 1e600 overflows before the sqrt although T = 6.28e300 is finite."),
    ("mech.pendulum_period", [1e-300, 1e300], ("ok", 0.0), _f(TAU * mp.sqrt(M(1e-300) / M(1e300))),
     "src/mechanics.rs: same TAU*(L/g).sqrt() order as spring_period; the quotient underflows to 0."),
    ("mech.centripetal_accel", [1e200, 1e200], ("err", "NONFINITE"), 1e200,
     "src/mechanics.rs: v*v/r; v*v overflows although v^2/r = 1e200. Use v*(v/r)."),
    ("mech.centripetal_accel", [1e-200, 1e-200], ("ok", 0.0), 1e-200,
     "src/mechanics.rs: v*v = 1e-400 underflows to 0, so a wrong finite 0.0 for a true 1e-200."),
    ("mech.centripetal_force", [1, 1e200, 1e200], ("err", "NONFINITE"), 1e200,
     "src/mechanics.rs: m*v*v/r evaluated left to right; m*v*v overflows."),
    ("mech.rpm_to_rad_s", [1e308], ("err", "NONFINITE"), _f(M(1e308) * TAU / 60),
     "src/mechanics.rs: x*TAU/60.0 multiplies first; x*TAU overflows. Use x*(TAU/60)."),
    ("mech.rad_s_to_rpm", [1e307], ("err", "NONFINITE"), _f(M(1e307) * 60 / TAU),
     "src/mechanics.rs: x*60.0/TAU; x*60 overflows. Use x*(60/TAU)."),
    ("mech.rolling_rpm", [1e308, 1e308], ("ok", 0.0), _f(60 / TAU),
     "src/mechanics.rs: v/(TAU*r)*60; TAU*r overflows to inf and v/inf gives a wrong finite 0.0 (true 9.549)."),
    ("phys.kinematic_v2", [1e200, 0, 0], ("err", "NONFINITE"), 1e200,
     "src/physics.rs: q = u*u + 2*a*s overflows before the sqrt; |u| = 1e200 is the answer."),
    ("phys.kinematic_v2", [1e-200, 0, 0], ("ok", 0.0), 1e-200,
     "src/physics.rs: u*u underflows to 0, so sqrt gives a wrong finite 0.0."),
    ("eng.power_vr", [1e200, 1e200], ("err", "NONFINITE"), 1e200,
     "src/engineering.rs: v*v/r; v*v overflows. Use v*(v/r)."),
    ("eng.power_vr", [1e-200, 1e-200], ("ok", 0.0), 1e-200,
     "src/engineering.rs: v*v underflows to 0, a wrong finite 0.0."),
    ("eng.resistance_parallel", [[5e-324]], ("ok", 0.0), 5e-324,
     "src/engineering.rs parallel(): 1/x overflows to inf for a subnormal x, 1/inf = 0.0. A single resistor must return itself."),
    ("eng.capacitance_series", [[1e-310, 1e-310]], ("ok", 0.0), _f(1 / (2 / M(1e-310))),
     "src/engineering.rs parallel() (shared with capacitance_series): reciprocals overflow, result 0.0 instead of 5e-311."),
    ("eng.current_divider_two", [1, 1e308, 1e308], ("ok", 0.0), 0.5,
     "src/engineering.rs current_divider(): it*r2/(r1+r2); r1+r2 overflows to inf so the current through R1 is a wrong finite 0.0 instead of I/2. Use it/(1 + r1/r2)."),
    ("eng.resistance_series", [[1.0] * 100001], ("err", "EMPTY"), ("err", "LIMIT"),
     "src/engineering.rs array(): a.len() > 100_000 returns EMPTY, which misnames an oversize array; the size cap is a LIMIT. Same for the other three network ops."),
]
