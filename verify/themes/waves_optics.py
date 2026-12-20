"""Theme: waves, acoustics and optics (wave.* 34, optics.* 35 visible ops).

Declared in src/registry.rs (wave.speed .. wave.sound_speed_air,
optics.frequency .. optics.depth_of_field_hyperfocal); argument names from
src/registry.rs (V15_SIGNATURES has no overlay for these families), meanings
from V15_SUMMARIES in src/registry_v15.rs. Implemented in src/waves.rs and
src/optics.rs; the only extra layer is the v1.5 non-negative guard table in
src/guards_v15.rs (optics.beer_lambert positions 0, 1, 2), which runs BEFORE
the arity and type checks. Hidden (V15_HIDDEN) and not covered: wave.mach
(-> fluid.mach). phys.wave_speed, phys.frequency_from_period,
phys.period_from_frequency, time.hz_to_period and time.period_to_hz are hidden
aliases OF wave.speed / wave.frequency_from_period / wave.period.

References, never copied from the engine: every formula is evaluated with
mpmath at 50 digits on the exact binary value of each input (M below), so the
expected double is the correctly rounded value of the textbook definition.
Tolerances: a few ulps relative (1e-15 = 4.5 eps) for products / quotients /
roots; for sums of signed terms (Doppler c + v, 1 - v/c, sound speed
331.3 + 0.606 T, lens reciprocals 1/a +- 1/b, beat |f1 - f2|) a few ulps of
the LARGEST term; for 10^(x/10) and 10^(x/20) a few ulps times the condition
number 1 + ln(10)|x|/10 (the quotient x/10 is rounded before the power);
for asin of a quotient a few ulps times 1/sqrt(1 - s^2). Near-grazing asin,
near-focus lens and small-angle cone cases, where the engine loses many more
digits than that bound, are KNOWN_DEFECTS, not CASES.

Sources: Hecht, "Optics" 5th ed. (Snell 4.4, critical angle 4.7, Brewster
8.6, Fresnel normal-incidence reflectance 4.67, Malus 8.24, thin lens and
mirror Gaussian forms 5.17/5.49, grating equation 10.61, Airy disk 10.58-10.59,
Rayleigh criterion 10.60); Halliday-Resnick-Krane "Physics" 5th ed. (waves
on strings v = sqrt(T/mu), standing waves, pipes, beats, sound level 10 log10,
Doppler general form f' = f (v + vD)/(v - vS), sign
convention "toward is positive"); Kinsler-Frey-Coppens-
Sanders "Fundamentals of Acoustics" 4th ed. (SPL re 20 uPa, specific acoustic
impedance rho c, pressure reflection (Z2 - Z1)/(Z2 + Z1), intensity
transmission 4 Z1 Z2/(Z1 + Z2)^2, c = 331.3 sqrt(1 + T_C/273.15) whose
linearization is 331.3 + 0.6065 T_C); Bohren-Clothiaux for photon energy;
Abramowitz-Stegun 9.5 for j_{1,1} = 3.8317059702075123 (Airy coefficient
j_{1,1}/pi = 1.2196698912665045).

Constants (SI 2019 exact defining constants): c = 299792458 m/s and
h = 6.62607015e-34 J s, both used exactly by src/optics.rs (const C, H; H is
the nearest double of the exact value - correct). No other physical constant
is used. Mathematical constants: TAU and PI from std (correctly rounded).

CONVENTIONS found in the code (stated in the summaries, confirmed in source):
- Angles are RADIANS everywhere (snell_sin2, critical_angle, brewster_angle,
  diffraction_grating_angle, malus_intensity, solid_angle_cone, airy_angle,
  resolution_rayleigh). optics.snell_sin2 returns the SINE of the refraction
  angle, not the angle.
- Thin lens and mirror: Gaussian "real-is-positive" convention,
  1/f = 1/do + 1/di (NOT the Cartesian 1/f = 1/di - 1/do): real object and
  real image distances positive, converging lens / concave mirror f > 0,
  virtual image di < 0, magnification m = -di/do (negative = inverted).
  optics.mirror_f is literally the same formula as optics.thin_lens_f.
  Image at infinity (do = f) and f at infinity (do = -di) are NONFINITE;
  a zero distance or power is DIV0.
- Sound Doppler (wave.doppler_*): classical (Halliday) form
  f' = f (c + vo)/(c - vs), vo POSITIVE when the observer moves TOWARD the
  source, vs POSITIVE when the source moves TOWARD the observer.
  optics.doppler_light_approx: non-relativistic f' = f (1 - v/c) with the
  astronomical radial-velocity sign, v POSITIVE RECEDING (redshift). The
  two families therefore use opposite signs for "approaching"; this is the
  documented meaning of a radial velocity, so it is recorded as a convention,
  not a defect. No relativistic Doppler op exists.
- Decibels: power/intensity quantities 10 log10(x/ref), field/amplitude
  quantities (amplitude, sound pressure) 20 log10(x/ref); the reference is
  ALWAYS an argument (no built-in 1e-12 W/m^2 or 20 uPa). sound_pressure_level
  is the same code as db_amplitude; pressure_from_spl is p_ref 10^(SPL/20).
- Speed of sound in air: linear 331.3 + 0.606 T_C m/s (T in Celsius),
  the textbook linearization of 331.3 sqrt(1 + T/273.15) (convention).
- Airy / Rayleigh: coefficient 1.22 (declared in the summaries); the exact
  first-zero coefficient is j_{1,1}/pi = 1.2196698912665045 (rel 2.7e-4) -
  CASES check the declared 1.22 formula; CONVENTIONS (end of file) records the
  difference. Kept in v2.9: 1.22 is the textbook Rayleigh coefficient the
  summaries declare. optics.resolution_rayleigh is the same formula as
  optics.airy_angle.
- Fresnel reflection_normal is reflectance R (power), ((n1-n2)/(n1+n2))^2;
  wave.reflection_pressure is the signed AMPLITUDE coefficient, positive for
  a harder second medium; wave.transmission_intensity is power.
- optics.absorbance is decadic, -log10(It/I0); optics.transmittance It/I0;
  optics.beer_lambert A = eps c l (guarded: all three >= 0).
- Standing waves: harmonic n is a JSON non-negative INTEGER (as_u64): 3.0,
  2.5, -1, bools, strings are TYPE; nodes n + 1 (OUT_LIMIT at u64::MAX),
  antinodes n; results are JSON integers.
- Errors: wrong arity ARG; non-number TYPE; domain DOMAIN (positive()
  guards on divisors and on n2, wavelengths, frequencies, distances,
  diameters, f-numbers, tensions); divide by exact zero DIV0 only in
  wave.phase_velocity (k = 0), wave.reflection_pressure (Z1 + Z2 = 0) and the
  lens / mirror / magnification / diopter ops and optics.reflection_normal
  (n1 + n2 = 0); an overflowed or NaN result NONFINITE (finite check on the
  output - asin out of range in diffraction_grating_angle also lands here).

Unguarded signed inputs (accepted, formula applied; recorded as the observed
contract, only the clearest inconsistencies are KNOWN_DEFECTS): wave.speed
(both), wave.frequency / wavelength (speed), angular_frequency, phase_velocity,
intensity / sound_intensity_sphere / inverse_square_intensity (power),
doppler frequency f, beat_frequency, rms_sine / peak_sine,
mean_power_resistive, acoustic_impedance, reflection_pressure /
transmission_intensity (impedances), wavelength_temperature_air /
sound_speed_air (temperature below absolute zero), snell_sin2 (n1),
brewster_angle (n2), f_number / aperture_diameter (focal length), airy_angle
(wavelength), airy_radius (everything), diffraction_grating_angle (order,
non-integer orders too, and wavelength), malus_intensity (I0),
illuminance / luminous_intensity (lumens; solid angle > 4 pi accepted),
solid_angle_cone (any half-angle, periodic), optical_path, transmittance
(transmitted), reflection_normal (both indices), doppler_light_approx
(|v| >= c), depth_of_field_hyperfocal (focal length).
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

import mpmath

mpmath.mp.dps = 50
mp = mpmath.mpf


def M(x):
    """Exact value of a double / int / Fraction as an mpmath number."""
    q = Fr(x)
    return mp(q.numerator) / q.denominator


# --- exact SI constants ----------------------------------------------------
C_LIGHT = M(299792458)
H_PLANCK = M(Fr("6.62607015e-34"))
PI = mpmath.pi
LN10 = mpmath.log(10)
J11_OVER_PI = mpmath.besseljzero(1, 1) / PI          # 1.2196698912665045...
K122 = M(Fr("1.22"))                                 # declared coefficient
SA0, SA1 = M(Fr("331.3")), M(Fr("0.606"))            # declared sound-speed line
EPS = 2.220446049250313e-16
C = 299792458.0
P4, P3, P2 = math.pi / 4, math.pi / 3, math.pi / 2   # doubles; M() takes them exactly


def rel(x, r=1e-15):
    return r * abs(x)


CASES = []
ERRORS = []
ARITY = {}


def add(op, args, f, tol=None):
    """Append a case: expected = f(*exact args) rounded once to a double."""
    want = float(f(*[M(a) for a in args]))
    if tol is None:
        tol = rel(want)
    elif callable(tol):
        tol = tol(*[float(a) for a in args])
    CASES.append((op, args, want, tol))


def family(prefix):
    def reg(name, n, f, rows, tol=None):
        ARITY[prefix + name] = n
        for args in rows:
            add(prefix + name, args, f, tol)
    return reg


def arity_type(op, n):
    """ARG for one too few / one too many, TYPE for a string, bool and null."""
    good = [1.0] * n
    ERRORS.append((op, good[:-1], "ARG"))
    ERRORS.append((op, good + [1.0], "ARG"))
    for bad in ("1", True, None):
        ERRORS.append((op, [bad] + good[1:], "TYPE"))


def pow10_tol(scale):
    """|10^(x/scale)| ulps times the condition number 1 + ln10 |x| / scale."""
    return lambda x, *rest: 4 * EPS * abs(float(mpmath.power(10, M(x) / scale))) * (1 + 2.31 * abs(x) / scale) \
        * (abs(rest[0]) if rest else 1)


def db_tol(k):
    """k log10(q): a few ulps of the result plus the rounding of the ratio q."""
    return lambda a, b: 4 * EPS * abs(k * math.log10(a / b)) + k * EPS


# ===========================================================================
# wave.*  (src/waves.rs)
# ===========================================================================
W = "wave."
wave = family(W)

wave("speed", 2, lambda f, l: f * l,
     [[440, 0.78], [2.4e9, 0.125], [0, 5], [1e-3, 1e3], [5e14, 6e-7], [3, 7]])
wave("frequency", 2, lambda v, l: v / l,
     [[343, 0.78], [299792458, 5e-7], [0, 1], [1500, 1e-3], [3, 7]])
wave("wavelength", 2, lambda v, f: v / f,
     [[343, 440], [299792458, 1e8], [1500, 2e4], [0, 5], [1, 3]])
wave("period", 1, lambda f: 1 / f, [[50], [440], [3], [1e-300], [1e300], [2.4e9]])
wave("frequency_from_period", 1, lambda t: 1 / t, [[0.02], [1e-9], [3], [86400], [1e-300]])
wave("angular_frequency", 1, lambda f: 2 * PI * f, [[50], [60], [1], [0], [1e-10], [1e300]])
wave("wave_number", 1, lambda l: 2 * PI / l, [[0.78], [5e-7], [1], [3], [1e-300], [1e300]])
wave("phase_velocity", 2, lambda w, k: w / k,
     [[2764.6015351590177, 8.06], [1, 3], [-6, 2], [0, 5], [1e10, 1e-5]])
wave("intensity", 2, lambda p, a: p / a, [[100, 2], [1e-3, 0.5], [0, 1], [3, 7], [60, 1e-4]])

wave("db_intensity", 2, lambda i, r: 10 * mpmath.log10(i / r),
     [[1e-6, 1e-12], [1, 1e-12], [1e-12, 1e-12], [3e-5, 1e-12], [1e-15, 1e-12], [2, 1], [1e-300, 1]],
     tol=db_tol(10))
wave("db_amplitude", 2, lambda a, r: 20 * mpmath.log10(a / r),
     [[10, 1], [2, 1], [1, 1], [0.5, 1], [1e-3, 1e-6], [3.3, 0.775]], tol=db_tol(20))
wave("intensity_ratio_db", 1, lambda x: mpmath.power(10, x / 10),
     [[0], [3], [10], [-20], [60], [120], [-3], [3000], [-3000], [0.1]], tol=pow10_tol(10))
wave("amplitude_ratio_db", 1, lambda x: mpmath.power(10, x / 20),
     [[0], [6], [20], [-40], [94], [-3], [6000], [0.1]], tol=pow10_tol(20))
wave("sound_intensity_sphere", 2, lambda p, r: p / (4 * PI * r ** 2),
     [[1, 1], [100, 10], [0.01, 2.5], [0, 3], [1e3, 1e-3], [1e-3, 1e100]])
wave("sound_pressure_level", 2, lambda p, r: 20 * mpmath.log10(p / r),
     [[2e-5, 2e-5], [1, 2e-5], [20, 2e-5], [0.02, 2e-5], [2e-4, 2e-5], [101325, 2e-5]], tol=db_tol(20))
wave("pressure_from_spl", 2, lambda s, r: r * mpmath.power(10, s / 20),
     [[0, 2e-5], [94, 2e-5], [120, 2e-5], [60, 1e-6], [-20, 1], [194, 2e-5]], tol=pow10_tol(20))

wave("doppler_observer", 3, lambda f, c, vo: f * (c + vo) / c,
     [[440, 343, 10], [440, 343, -10], [1000, 343, 0], [500, 1500, 30], [440, 343, -343], [440, 343, 343]],
     tol=lambda f, c, vo: 4 * EPS * abs(f) * (c + abs(vo)) / c)
wave("doppler_source", 3, lambda f, c, vs: f * c / (c - vs),
     [[440, 343, 10], [440, 343, -10], [1000, 343, 0], [440, 343, 300], [500, 1500, -30]],
     tol=lambda f, c, vs: 4 * EPS * abs(f * c / (c - vs)) * (c + abs(vs)) / abs(c - vs))
wave("doppler_full", 4, lambda f, c, vo, vs: f * (c + vo) / (c - vs),
     [[440, 343, 10, 10], [440, 343, -10, 20], [1000, 343, 0, 0], [440, 343, 15, -15], [500, 1500, 30, -40]],
     tol=lambda f, c, vo, vs: 4 * EPS * abs(f) * (c + abs(vo)) / abs(c - vs) * (c + abs(vs)) / abs(c - vs))

wave("string_speed", 2, lambda t, mu: mpmath.sqrt(t / mu),
     [[100, 0.01], [500, 0.0059], [1, 4], [80, 0.00065], [1e-3, 1e3]])
wave("string_fundamental", 3, lambda L, t, mu: mpmath.sqrt(t / mu) / (2 * L),
     [[0.65, 70, 0.0006], [1, 100, 0.01], [0.33, 60.5, 0.00042], [2, 1, 1], [0.1, 1e3, 1e-4]],
     tol=lambda L, t, mu: 2e-15 * math.sqrt(t / mu) / (2 * L))
wave("open_pipe_fundamental", 2, lambda L, v: v / (2 * L),
     [[1, 343], [0.5, 343], [2.4, 340], [1e-3, 1500], [3, 0], [0.17, 343.2]])
wave("closed_pipe_fundamental", 2, lambda L, v: v / (4 * L),
     [[1, 343], [0.5, 343], [2.4, 340], [1e-3, 1500], [3, 0], [0.17, 343.2]])
wave("beat_frequency", 2, lambda a, b: abs(a - b),
     [[440, 442], [442, 440], [261.63, 261.63], [1e6, 1e-6], [0.1, 0.3], [329.63, 329.0]],
     tol=lambda a, b: EPS * (abs(a) + abs(b)))

for n, want in ((1, 2), (2, 3), (10, 11), (999, 1000), (18446744073709551614, 18446744073709551615)):
    CASES.append((W + "standing_nodes", [n], want, 0))
for n in (1, 2, 7, 1000, 18446744073709551615):
    CASES.append((W + "standing_antinodes", [n], n, 0))
ARITY[W + "standing_nodes"] = ARITY[W + "standing_antinodes"] = 1

wave("rms_sine", 1, lambda x: x / mpmath.sqrt(2), [[1], [170], [325.27], [1e-300], [0], [1e300]])
wave("peak_sine", 1, lambda x: x * mpmath.sqrt(2), [[120], [230], [1], [0], [1e300], [0.7071067811865476]])
wave("mean_power_resistive", 2, lambda v, i: v * i, [[120, 2], [230, 0.5], [0, 3], [1e-3, 1e3], [3, 7]])
wave("acoustic_impedance", 2, lambda r, c: r * c,
     [[1.204, 343.2], [998, 1482], [7850, 5960], [0, 343], [1.2, 343]])
wave("reflection_pressure", 2, lambda a, b: (b - a) / (b + a),
     [[413, 1.48e6], [1.48e6, 413], [413, 413], [1, 3], [4.6e7, 1.48e6], [0, 5]],
     tol=lambda a, b: 4 * EPS * (abs(a) + abs(b)) / abs(a + b))
wave("transmission_intensity", 2, lambda a, b: 4 * a * b / (a + b) ** 2,
     [[413, 1.48e6], [1, 1], [1, 3], [4.6e7, 1.48e6], [0, 5], [1.48e6, 413]],
     tol=lambda a, b: 2e-15 * 4 * a * b / (a + b) ** 2)
wave("wavelength_temperature_air", 2, lambda f, t: (SA0 + SA1 * t) / f,
     [[440, 20], [1000, 0], [100, -40], [20, 35], [20000, 15], [1, -273.15]],
     tol=lambda f, t: 4 * EPS * (331.3 + 0.606 * abs(t)) / f)
wave("sound_speed_air", 1, lambda t: SA0 + SA1 * t,
     [[20], [0], [-40], [100], [-273.15], [1e6], [37]],
     tol=lambda t: 4 * EPS * (331.3 + 0.606 * abs(t)))

# wave errors ------------------------------------------------------------------
for op, n in ARITY.items():
    if op.startswith(W):
        arity_type(op, n)
ERRORS += [
    (W + "speed", [1e200, 1e200], "NONFINITE"),
    (W + "frequency", [1, 0], "DOMAIN"), (W + "frequency", [1, -1], "DOMAIN"),
    (W + "frequency", [1e300, 1e-300], "NONFINITE"),
    (W + "wavelength", [1, 0], "DOMAIN"), (W + "wavelength", [1, -2], "DOMAIN"),
    (W + "period", [0], "DOMAIN"), (W + "period", [-1], "DOMAIN"), (W + "period", [1e-310], "NONFINITE"),
    (W + "frequency_from_period", [0], "DOMAIN"), (W + "frequency_from_period", [-2], "DOMAIN"),
    (W + "angular_frequency", [1.7e308], "NONFINITE"),
    (W + "wave_number", [0], "DOMAIN"), (W + "wave_number", [-1], "DOMAIN"),
    (W + "phase_velocity", [1, 0], "DIV0"), (W + "phase_velocity", [1e300, 1e-300], "NONFINITE"),
    (W + "intensity", [1, 0], "DOMAIN"), (W + "intensity", [1, -1], "DOMAIN"),
    (W + "db_intensity", [0, 1], "DOMAIN"), (W + "db_intensity", [1, 0], "DOMAIN"),
    (W + "db_intensity", [-1, 1], "DOMAIN"), (W + "db_intensity", [1, -1], "DOMAIN"),
    (W + "db_amplitude", [0, 1], "DOMAIN"), (W + "db_amplitude", [1, 0], "DOMAIN"),
    (W + "db_amplitude", [-1, 1], "DOMAIN"), (W + "db_amplitude", [1, -1], "DOMAIN"),
    (W + "intensity_ratio_db", [4000], "NONFINITE"), (W + "amplitude_ratio_db", [7000], "NONFINITE"),
    (W + "sound_intensity_sphere", [1, 0], "DOMAIN"), (W + "sound_intensity_sphere", [1, -2], "DOMAIN"),
    (W + "sound_pressure_level", [0, 2e-5], "DOMAIN"), (W + "sound_pressure_level", [1, 0], "DOMAIN"),
    (W + "sound_pressure_level", [-1, 2e-5], "DOMAIN"), (W + "sound_pressure_level", [1, -2e-5], "DOMAIN"),
    (W + "pressure_from_spl", [7000, 1], "NONFINITE"),
    (W + "doppler_observer", [440, 0, 1], "DOMAIN"), (W + "doppler_observer", [440, -343, 0], "DOMAIN"),
    (W + "doppler_source", [440, 343, 343], "DOMAIN"), (W + "doppler_source", [440, 343, 400], "DOMAIN"),
    (W + "doppler_full", [440, 343, 0, 343], "DOMAIN"), (W + "doppler_full", [440, 343, 0, 500], "DOMAIN"),
    (W + "string_speed", [0, 1], "DOMAIN"), (W + "string_speed", [1, 0], "DOMAIN"),
    (W + "string_speed", [-1, 1], "DOMAIN"), (W + "string_speed", [1, -1], "DOMAIN"),
    (W + "string_fundamental", [0, 1, 1], "DOMAIN"), (W + "string_fundamental", [1, 0, 1], "DOMAIN"),
    (W + "string_fundamental", [1, 1, 0], "DOMAIN"), (W + "string_fundamental", [-1, 1, 1], "DOMAIN"),
    (W + "string_fundamental", [1, -1, 1], "DOMAIN"), (W + "string_fundamental", [1, 1, -1], "DOMAIN"),
    (W + "open_pipe_fundamental", [0, 343], "DOMAIN"), (W + "open_pipe_fundamental", [-1, 343], "DOMAIN"),
    (W + "closed_pipe_fundamental", [0, 343], "DOMAIN"), (W + "closed_pipe_fundamental", [-1, 343], "DOMAIN"),
    (W + "beat_frequency", [1.7e308, -1.7e308], "NONFINITE"),
    (W + "standing_nodes", [-1], "TYPE"), (W + "standing_nodes", [2.5], "TYPE"),
    (W + "standing_nodes", [3.0], "TYPE"), (W + "standing_nodes", [18446744073709551615], "OUT_LIMIT"),
    (W + "standing_antinodes", [-1], "TYPE"), (W + "standing_antinodes", [2.5], "TYPE"),
    (W + "standing_antinodes", [18446744073709551616], "TYPE"),
    (W + "peak_sine", [1.7e308], "NONFINITE"),
    (W + "mean_power_resistive", [1e200, 1e200], "NONFINITE"),
    (W + "acoustic_impedance", [1e200, 1e200], "NONFINITE"),
    (W + "reflection_pressure", [1, -1], "DIV0"), (W + "reflection_pressure", [0, 0], "DIV0"),
    (W + "transmission_intensity", [1, -1], "DOMAIN"), (W + "transmission_intensity", [0, 0], "DOMAIN"),
    (W + "wavelength_temperature_air", [0, 20], "DOMAIN"), (W + "wavelength_temperature_air", [-1, 20], "DOMAIN"),
]

# ===========================================================================
# optics.*  (src/optics.rs)
# ===========================================================================
O = "optics."
optics = family(O)

optics("frequency", 1, lambda l: C_LIGHT / l, [[5e-7], [6.328e-7], [1], [1e-12], [299792458], [1e3]])
optics("wavelength", 1, lambda f: C_LIGHT / f, [[5.45e14], [1e9], [2.4e9], [299792458], [1], [1e-290]])
optics("photon_energy_frequency", 1, lambda f: H_PLANCK * f, [[5e14], [1e9], [0], [2.418e14], [1e20], [1]])
optics("photon_energy_wavelength", 1, lambda l: H_PLANCK * C_LIGHT / l,
       [[5e-7], [1.24e-6], [1e-10], [1], [2e-7], [1e-300]])

SIN_TOL = lambda n1, a, n2: 2e-15 * abs(n1 * math.sin(a) / n2) + 2 * EPS
optics("snell_sin2", 3, lambda n1, a, n2: n1 * mpmath.sin(a) / n2,
       [[1, 0.5, 1.5], [1.5, 0.3, 1], [1.33, 0, 1], [1, P4, 1.33], [2.42, 0.1, 1.0], [1, P2, 1.5], [1.5, -0.4, 1.33]],
       tol=SIN_TOL)


def asin_tol(s, w):
    """asin of a rounded quotient s: a few ulps of the angle plus eps s / sqrt(1 - s^2)."""
    if abs(s) == 1:          # quotient exactly +-1 (e.g. 2 x 5e-7 / 1e-6): asin is exact pi/2
        return 4 * EPS * abs(w)
    return 4 * EPS * abs(w) + 2 * EPS * abs(s) / math.sqrt(1 - s * s)


optics("critical_angle", 2, lambda n1, n2: mpmath.asin(n2 / n1),
       [[1.5, 1], [1.33, 1], [2.42, 1], [1.5, 1.33], [4, 1], [1e10, 1]],
       tol=lambda n1, n2: asin_tol(n2 / n1, math.asin(n2 / n1)))
optics("brewster_angle", 2, lambda n1, n2: mpmath.atan(n2 / n1),
       [[1, 1.5], [1, 1.33], [1.33, 1.5], [1, 1], [1.5, 1], [1, 0], [1e-300, 1e300]],
       tol=lambda n1, n2: 4 * EPS * math.atan(n2 / n1))


def recip_tol(sign):
    """1/(1/a + sign/b): a few ulps of the result times (|1/a|+|1/b|)/|1/a + sign/b|."""
    def tol(a, b):
        s = 1 / a + sign / b
        return 4 * EPS * abs(1 / s) * (abs(1 / a) + abs(1 / b)) / abs(s)
    return tol


optics("thin_lens_f", 2, lambda do, di: 1 / (1 / do + 1 / di),
       [[0.3, 0.15], [0.2, 0.2], [0.1, -0.05], [1e3, 0.05], [0.3, 0.6], [-0.2, -0.3]], tol=recip_tol(1))
optics("thin_lens_image", 2, lambda f, do: 1 / (1 / f - 1 / do),
       [[0.1, 0.3], [0.1, 0.05], [-0.1, 0.3], [0.05, 1e3], [0.2, 0.4], [0.035, 2.5]], tol=recip_tol(-1))
optics("thin_lens_object", 2, lambda f, di: 1 / (1 / f - 1 / di),
       [[0.1, 0.15], [0.1, -0.1], [-0.1, -0.075], [0.2, 0.4], [0.05, 0.051], [0.035, 1e-1]], tol=recip_tol(-1))
optics("magnification", 2, lambda di, do: -di / do,
       [[0.15, 0.3], [-0.1, 0.05], [0.4, 0.4], [0, 1], [3, -7], [1e-300, 1e300]])
optics("lens_power_diopter", 1, lambda f: 1 / f, [[0.5], [-0.25], [0.05], [3], [1e-300], [-1e300]])
optics("focal_length_from_power", 1, lambda p: 1 / p, [[2], [-4], [20], [3], [0.1], [60]])
optics("mirror_f", 2, lambda do, di: 1 / (1 / do + 1 / di),
       [[0.3, 0.15], [0.2, 0.2], [0.5, -0.25], [1e4, 0.1], [0.3, 0.6], [1.5, -0.3]], tol=recip_tol(1))
optics("f_number", 2, lambda f, d: f / d, [[0.05, 0.025], [0.05, 0.0125], [0.2, 0.0357], [0.6, 0.15], [0, 1]])
optics("aperture_diameter", 2, lambda f, n: f / n, [[0.05, 2], [0.05, 1.4], [0.6, 4], [0.2, 5.6], [0, 8]])
optics("airy_angle", 2, lambda l, d: K122 * l / d,
       [[5.5e-7, 0.1], [6.33e-7, 2.4], [0.21, 100], [5e-7, 1e-3], [0, 1], [1e-10, 1e-300]])
optics("airy_radius", 2, lambda l, n: K122 * l * n,
       [[5.5e-7, 8], [5e-7, 2.8], [6.33e-7, 16], [0, 5], [1e-6, 1], [550, 1.4]])
optics("diffraction_grating_angle", 3, lambda m, l, d: mpmath.asin(m * l / d),
       [[1, 5e-7, 1.6667e-6], [1, 6.328e-7, 1e-6], [2, 5e-7, 2e-6], [0, 5e-7, 1e-6], [-1, 5.5e-7, 1e-6],
        [3, 4e-7, 2e-6], [2, 5e-7, 1e-6]],
       tol=lambda m, l, d: asin_tol(m * l / d, math.asin(min(1.0, m * l / d))))
optics("grating_spacing", 1, lambda x: 1 / x, [[6e5], [1.2e6], [3e5], [1], [3], [1e-300]])
optics("malus_intensity", 2, lambda i0, a: i0 * mpmath.cos(a) ** 2,
       [[100, 0], [100, P4], [100, P3], [1, P2], [50, 1], [10, math.pi], [1, 1e-8]])
optics("inverse_square_intensity", 2, lambda p, d: p / (4 * PI * d ** 2),
       [[100, 2], [1, 1], [60, 0.5], [3.828e26, 1.496e11], [0, 5], [1e-3, 1e100]])
optics("illuminance", 2, lambda lm, a: lm / a, [[800, 4], [1000, 1], [3, 7], [0, 2], [1e5, 1e-4]])
optics("luminous_intensity", 2, lambda lm, sr: lm / sr,
       [[800, 4 * math.pi], [100, 1], [3, 7], [0, 1], [1700, 2 * math.pi]])
optics("solid_angle_cone", 1, lambda x: 2 * PI * (1 - mpmath.cos(x)),
       [[P2], [math.pi], [1], [0.5], [P3], [0], [2.5]],
       tol=lambda x: 4 * EPS * 2 * math.pi * (1 + abs(math.cos(x))))
optics("refractive_speed", 1, lambda n: C_LIGHT / n, [[1.5], [1.33], [1], [2.42], [1.000293], [0.9999]])
optics("refractive_index", 1, lambda v: C_LIGHT / v, [[2e8], [299792458], [2.25e8], [1.24e8], [3e8]])
optics("optical_path", 2, lambda n, d: n * d, [[1.5, 0.01], [1.33, 2.5], [1, 0], [1.000293, 1e3], [3, 7]])
optics("absorbance", 2, lambda i0, it: -mpmath.log10(it / i0),
       [[100, 10], [1, 0.5], [1, 1], [100, 1e-3], [5, 7], [1e3, 1e-3], [3, 1]],
       tol=lambda i0, it: 4 * EPS * abs(math.log10(it / i0)) + EPS)
optics("transmittance", 2, lambda i0, it: it / i0, [[100, 10], [1, 0.5], [3, 1], [5, 0], [2, 3]])
optics("beer_lambert", 3, lambda e, c, l: e * c * l,
       [[100, 0.01, 1], [6220, 1e-4, 1], [0, 5, 1], [1.5e4, 3e-5, 0.5], [3, 7, 11]])
optics("reflection_normal", 2, lambda a, b: ((a - b) / (a + b)) ** 2,
       [[1, 1.5], [1.5, 1], [1, 1.33], [1, 1], [1, 4], [1.5, 2.42], [1.000293, 1.52]],
       tol=lambda a, b: 2e-15 * ((a - b) / (a + b)) ** 2)
optics("doppler_light_approx", 2, lambda f, v: f * (1 - v / C_LIGHT),
       [[5e14, 3e4], [5e14, -3e4], [1e9, 0], [4.57e14, 3e6], [1e10, 1e5], [6e14, 2.9e8]],
       tol=lambda f, v: 4 * EPS * abs(f) * (1 + abs(v) / C))
optics("resolution_rayleigh", 2, lambda l, d: K122 * l / d,
       [[5.5e-7, 0.1], [5e-7, 2.4], [5e-7, 0.0024], [0, 1], [2.1e-1, 25]])
optics("depth_of_field_hyperfocal", 3, lambda f, n, c: f * f / (n * c) + f,
       [[0.05, 8, 3e-5], [0.035, 2.8, 3e-5], [0.1, 16, 3e-5], [50, 8, 0.03], [0.05, 1, 1], [0.024, 11, 2e-5]],
       tol=lambda f, n, c: 2e-15 * (f * f / (n * c) + f))

# optics errors ------------------------------------------------------------------
for op, n in ARITY.items():
    if op.startswith(O):
        arity_type(op, n)
ERRORS += [
    (O + "frequency", [0], "DOMAIN"), (O + "frequency", [-1], "DOMAIN"), (O + "frequency", [1e-310], "NONFINITE"),
    (O + "wavelength", [0], "DOMAIN"), (O + "wavelength", [-1], "DOMAIN"),
    (O + "wavelength", [1e-300], "NONFINITE"),
    (O + "photon_energy_frequency", [-1], "DOMAIN"),
    (O + "photon_energy_wavelength", [0], "DOMAIN"), (O + "photon_energy_wavelength", [-1], "DOMAIN"),
    (O + "snell_sin2", [1, 0.5, 0], "DOMAIN"), (O + "snell_sin2", [1, 0.5, -1], "DOMAIN"),
    (O + "critical_angle", [1, 1.5], "DOMAIN"), (O + "critical_angle", [1.5, 1.5], "DOMAIN"),
    (O + "critical_angle", [1.5, 0], "DOMAIN"), (O + "critical_angle", [1.5, -1], "DOMAIN"),
    (O + "critical_angle", [-1, -2], "DOMAIN"),
    (O + "brewster_angle", [0, 1], "DOMAIN"), (O + "brewster_angle", [-1, 1], "DOMAIN"),
    (O + "thin_lens_f", [0, 1], "DIV0"), (O + "thin_lens_f", [1, 0], "DIV0"),
    (O + "thin_lens_f", [0.3, -0.3], "NONFINITE"),
    (O + "thin_lens_image", [0, 1], "DIV0"), (O + "thin_lens_image", [1, 0], "DIV0"),
    (O + "thin_lens_image", [0.1, 0.1], "NONFINITE"),
    (O + "thin_lens_object", [0, 1], "DIV0"), (O + "thin_lens_object", [1, 0], "DIV0"),
    (O + "thin_lens_object", [0.1, 0.1], "NONFINITE"),
    (O + "magnification", [1, 0], "DIV0"),
    (O + "lens_power_diopter", [0], "DIV0"), (O + "lens_power_diopter", [1e-310], "NONFINITE"),
    (O + "focal_length_from_power", [0], "DIV0"),
    (O + "mirror_f", [0, 1], "DIV0"), (O + "mirror_f", [1, 0], "DIV0"), (O + "mirror_f", [0.5, -0.5], "NONFINITE"),
    (O + "f_number", [1, 0], "DOMAIN"), (O + "f_number", [1, -1], "DOMAIN"),
    (O + "aperture_diameter", [1, 0], "DOMAIN"), (O + "aperture_diameter", [1, -1], "DOMAIN"),
    (O + "airy_angle", [1, 0], "DOMAIN"), (O + "airy_angle", [1, -1], "DOMAIN"),
    (O + "airy_radius", [1e200, 1e200], "NONFINITE"),
    (O + "diffraction_grating_angle", [1, 5e-7, 0], "DOMAIN"),
    (O + "diffraction_grating_angle", [1, 5e-7, -1e-6], "DOMAIN"),
    (O + "grating_spacing", [0], "DOMAIN"), (O + "grating_spacing", [-1], "DOMAIN"),
    (O + "inverse_square_intensity", [1, 0], "DOMAIN"), (O + "inverse_square_intensity", [1, -1], "DOMAIN"),
    (O + "illuminance", [1, 0], "DOMAIN"), (O + "illuminance", [1, -1], "DOMAIN"),
    (O + "luminous_intensity", [1, 0], "DOMAIN"), (O + "luminous_intensity", [1, -1], "DOMAIN"),
    (O + "refractive_speed", [0], "DOMAIN"), (O + "refractive_speed", [-1.5], "DOMAIN"),
    (O + "refractive_index", [0], "DOMAIN"), (O + "refractive_index", [-2e8], "DOMAIN"),
    (O + "optical_path", [1e200, 1e200], "NONFINITE"),
    (O + "absorbance", [0, 1], "DOMAIN"), (O + "absorbance", [1, 0], "DOMAIN"),
    (O + "absorbance", [-1, 1], "DOMAIN"), (O + "absorbance", [1, -1], "DOMAIN"),
    (O + "transmittance", [0, 1], "DOMAIN"), (O + "transmittance", [-1, 1], "DOMAIN"),
    (O + "beer_lambert", [-1, 1, 1], "DOMAIN"), (O + "beer_lambert", [1, -1, 1], "DOMAIN"),
    (O + "beer_lambert", [1, 1, -1], "DOMAIN"),
    (O + "beer_lambert", [1, -1], "DOMAIN"),            # v1.5 guard precedes the arity check
    (O + "beer_lambert", ["x", 1, -1], "DOMAIN"),       # ... and the type check
    (O + "beer_lambert", [1e200, 1e200, 1], "NONFINITE"),
    (O + "reflection_normal", [1, -1], "DIV0"), (O + "reflection_normal", [0, 0], "DIV0"),
    (O + "doppler_light_approx", [1.7e308, -3e8], "NONFINITE"),
    (O + "resolution_rayleigh", [1, 0], "DOMAIN"), (O + "resolution_rayleigh", [1, -1], "DOMAIN"),
    (O + "depth_of_field_hyperfocal", [1, 0, 1], "DOMAIN"), (O + "depth_of_field_hyperfocal", [1, 1, 0], "DOMAIN"),
    (O + "depth_of_field_hyperfocal", [1, -1, 1], "DOMAIN"), (O + "depth_of_field_hyperfocal", [1, 1, -1], "DOMAIN"),
    (O + "depth_of_field_hyperfocal", [1e200, 1e-200, 1], "NONFINITE"),
]

# ===========================================================================
# PROPERTIES
# ===========================================================================


def _v(run, op, args, sink, tag):
    kind, v = run(op, args)
    if kind != "ok":
        sink.append(f"{tag}: {op}{args} -> {kind} {v}")
        return None
    return v


def _close(a, b, r=1e-14, ab=0.0):
    return abs(a - b) <= r * max(abs(a), abs(b)) + ab


def prop_frequency_wavelength(run):
    """v = f lambda round trips; T = 1/f round trip; omega / k = f lambda; optics c = f lambda;
    E = h f = h c / lambda; wave.frequency(c, l) == optics.frequency(l) bit for bit."""
    rng, bad = random.Random(201), []
    for _ in range(25):
        v, lam = rng.uniform(1, 3e8), 10 ** rng.uniform(-9, 3)
        f = _v(run, "wave.frequency", [v, lam], bad, "f")
        if f is None:
            continue
        for op, args, want in (("wave.wavelength", [v, f], lam), ("wave.speed", [f, lam], v)):
            got = _v(run, op, args, bad, "rt")
            if got is not None and not _close(got, want, 1e-15):
                bad.append(f"{op}{args} = {got}, want {want}")
        t = _v(run, "wave.period", [f], bad, "T")
        f2 = t is not None and _v(run, "wave.frequency_from_period", [t], bad, "fT")
        if f2 not in (None, False) and not _close(f2, f, 1e-15):
            bad.append(f"1/(1/f) = {f2} != {f}")
        w = _v(run, "wave.angular_frequency", [f], bad, "w")
        k = _v(run, "wave.wave_number", [lam], bad, "k")
        vp = None not in (w, k) and _v(run, "wave.phase_velocity", [w, k], bad, "vp")
        if vp not in (None, False) and not _close(vp, v):
            bad.append(f"omega/k = {vp} != v = {v}")
        lo = 10 ** rng.uniform(-12, 2)
        fo = _v(run, "optics.frequency", [lo], bad, "fo")
        if fo is None:
            continue
        lo2 = _v(run, "optics.wavelength", [fo], bad, "lo")
        if lo2 is not None and not _close(lo2, lo, 1e-15):
            bad.append(f"optics wavelength(frequency({lo})) = {lo2}")
        fw = _v(run, "wave.frequency", [C, lo], bad, "fw")
        if fw is not None and fw != fo:
            bad.append(f"wave.frequency(c, {lo}) = {fw} != optics.frequency = {fo}")
        e1 = _v(run, "optics.photon_energy_frequency", [fo], bad, "e1")
        e2 = _v(run, "optics.photon_energy_wavelength", [lo], bad, "e2")
        if None not in (e1, e2) and not _close(e1, e2):
            bad.append(f"h f = {e1} != h c / lambda = {e2}")
    return bad


def prop_decibels(run):
    """dB <-> ratio inverses for power (10) and field (20) quantities; amplitude ratio^2 = power ratio;
    db_amplitude = 2 db_intensity exactly; SPL == db_amplitude; SPL <-> pressure inverse."""
    rng, bad = random.Random(202), []
    for _ in range(30):
        x, ref = rng.uniform(-150, 150), 10 ** rng.uniform(-12, 0)
        r = _v(run, "wave.intensity_ratio_db", [x], bad, "r")
        if r is not None:
            d = _v(run, "wave.db_intensity", [r * ref, ref], bad, "d")
            if d is not None and abs(d - x) > 1e-12:
                bad.append(f"db_intensity(10^({x}/10)) = {d}")
        ra = _v(run, "wave.amplitude_ratio_db", [x], bad, "ra")
        if None not in (r, ra) and not _close(ra * ra, r, 1e-13):
            bad.append(f"amplitude ratio^2 {ra * ra} != power ratio {r} at {x} dB")
        if ra is not None:
            d2 = _v(run, "wave.db_amplitude", [ra * ref, ref], bad, "d2")
            if d2 is not None and abs(d2 - x) > 1e-12:
                bad.append(f"db_amplitude(10^({x}/20)) = {d2}")
        a, aref = 10 ** rng.uniform(-6, 6), 10 ** rng.uniform(-6, 6)
        da = _v(run, "wave.db_amplitude", [a, aref], bad, "da")
        di = _v(run, "wave.db_intensity", [a, aref], bad, "di")
        if None not in (da, di) and da != 2 * di:
            bad.append(f"20 log10 = {da} != 2 * 10 log10 = {2 * di}")
        p = 10 ** rng.uniform(-5, 3)
        s = _v(run, "wave.sound_pressure_level", [p, 2e-5], bad, "spl")
        s2 = _v(run, "wave.db_amplitude", [p, 2e-5], bad, "spl2")
        if None not in (s, s2) and s != s2:
            bad.append("sound_pressure_level != db_amplitude")
        p2 = s is not None and _v(run, "wave.pressure_from_spl", [s, 2e-5], bad, "p")
        if p2 not in (None, False) and not _close(p2, p, 1e-13):
            bad.append(f"pressure_from_spl(SPL({p})) = {p2}")
    for db, want in ((10, 10.0), (20, 100.0), (0, 1.0), (-10, 0.1)):
        got = _v(run, "wave.intensity_ratio_db", [db], bad, "pt")
        if got is not None and not _close(got, want, 1e-15):
            bad.append(f"10^({db}/10) = {got}")
    return bad


def prop_inverse_square(run):
    """Sound and light inverse-square ops agree bit for bit; doubling r quarters I exactly;
    P / (4 pi r^2) == intensity(P, 4 pi r^2)."""
    rng, bad = random.Random(203), []
    for _ in range(25):
        p, r = 10 ** rng.uniform(-3, 4), 10 ** rng.uniform(-3, 3)
        a = _v(run, "wave.sound_intensity_sphere", [p, r], bad, "a")
        b = _v(run, "optics.inverse_square_intensity", [p, r], bad, "b")
        if None not in (a, b) and a != b:
            bad.append(f"sphere {a} != inverse_square {b}")
        a2 = _v(run, "wave.sound_intensity_sphere", [p, 2 * r], bad, "a2")
        if None not in (a, a2) and a2 != a / 4:
            bad.append(f"I(2r) = {a2} != I(r)/4 = {a / 4}")
        i = _v(run, "wave.intensity", [p, 4 * math.pi * r * r], bad, "i")
        if None not in (a, i) and not _close(a, i):
            bad.append(f"P/(4 pi r^2) {a} != intensity {i}")
    return bad


def prop_doppler(run):
    """doppler_full reduces to observer / source (bit for bit); full = observer(source(f));
    approach raises, recession lowers the pitch; light approx = observer form with v -> -v."""
    rng, bad = random.Random(204), []
    for _ in range(25):
        f, c = rng.uniform(20, 2e4), rng.uniform(300, 1500)
        vo, vs = rng.uniform(-0.9, 0.9) * c, rng.uniform(-0.9, 0.9) * c
        full = _v(run, "wave.doppler_full", [f, c, vo, vs], bad, "full")
        ob = _v(run, "wave.doppler_observer", [f, c, vo], bad, "ob")
        so = _v(run, "wave.doppler_source", [f, c, vs], bad, "so")
        fo = _v(run, "wave.doppler_full", [f, c, vo, 0.0], bad, "fo")
        fs = _v(run, "wave.doppler_full", [f, c, 0.0, vs], bad, "fs")
        if None not in (ob, fo) and ob != fo:
            bad.append(f"full(vs=0) {fo} != observer {ob}")
        if None not in (so, fs) and so != fs:
            bad.append(f"full(vo=0) {fs} != source {so}")
        comp = so is not None and _v(run, "wave.doppler_observer", [so, c, vo], bad, "comp")
        if None not in (full,) and comp not in (None, False) and not _close(comp, full):
            bad.append(f"observer(source(f)) {comp} != full {full}")
        if full is not None and ((vo > 0 and vs > 0 and full <= f) or (vo < 0 and vs < 0 and full >= f)):
            bad.append(f"Doppler direction wrong: f={f} vo={vo} vs={vs} -> {full}")
        fl, v = rng.uniform(1e9, 1e15), rng.uniform(-1e7, 1e7)
        la = _v(run, "optics.doppler_light_approx", [fl, v], bad, "la")
        lo = _v(run, "wave.doppler_observer", [fl, C, -v], bad, "lo")
        if None not in (la, lo) and not _close(la, lo, 1e-15):
            bad.append(f"light approx {la} != f (c - v)/c {lo}")
        if la is not None and ((v > 0 and la >= fl) or (v < 0 and la <= fl)):
            bad.append(f"receding (v={v}) must redshift: {fl} -> {la}")
    return bad


def prop_strings_pipes(run):
    """f1 = v/(2L) for strings; open pipe = 2 x closed pipe = wave.frequency(v, 2L) exactly;
    nodes = antinodes + 1; beat frequency symmetric."""
    rng, bad = random.Random(205), []
    for _ in range(25):
        L, T, mu = rng.uniform(0.1, 3), rng.uniform(1, 2000), 10 ** rng.uniform(-5, -1)
        sf = _v(run, "wave.string_fundamental", [L, T, mu], bad, "sf")
        ss = _v(run, "wave.string_speed", [T, mu], bad, "ss")
        if None not in (sf, ss) and not _close(sf, ss / (2 * L)):
            bad.append(f"string f1 {sf} != v/(2L) {ss / (2 * L)}")
        T4 = _v(run, "wave.string_speed", [4 * T, mu], bad, "ss4")
        if None not in (ss, T4) and not _close(T4, 2 * ss, 1e-15):
            bad.append("v not ~ sqrt(T)")
        v = rng.uniform(300, 1500)
        op_ = _v(run, "wave.open_pipe_fundamental", [L, v], bad, "op")
        cl = _v(run, "wave.closed_pipe_fundamental", [L, v], bad, "cl")
        fr = _v(run, "wave.frequency", [v, 2 * L], bad, "fr")
        if None not in (op_, cl) and op_ != 2 * cl:
            bad.append(f"open {op_} != 2 closed {cl}")
        if None not in (op_, fr) and op_ != fr:
            bad.append(f"open pipe {op_} != v / 2L {fr}")
        n = rng.randrange(1, 10 ** 6)
        nd = _v(run, "wave.standing_nodes", [n], bad, "nd")
        an = _v(run, "wave.standing_antinodes", [n], bad, "an")
        if None not in (nd, an) and (nd != an + 1 or an != n):
            bad.append(f"harmonic {n}: nodes {nd}, antinodes {an}")
        f1, f2 = rng.uniform(20, 2000), rng.uniform(20, 2000)
        b1 = _v(run, "wave.beat_frequency", [f1, f2], bad, "b1")
        b2 = _v(run, "wave.beat_frequency", [f2, f1], bad, "b2")
        if None not in (b1, b2) and (b1 != b2 or b1 != abs(f1 - f2)):
            bad.append(f"beat {b1} {b2} != |{f1} - {f2}|")
    return bad


def prop_acoustic_interface(run):
    """Energy conservation R^2 + T = 1 for positive impedances; R antisymmetric (bit for bit);
    T symmetric; Z = rho c; matched impedances transmit everything."""
    rng, bad = random.Random(206), []
    for _ in range(30):
        z1, z2 = 10 ** rng.uniform(1, 8), 10 ** rng.uniform(1, 8)
        r = _v(run, "wave.reflection_pressure", [z1, z2], bad, "r")
        rb = _v(run, "wave.reflection_pressure", [z2, z1], bad, "rb")
        t = _v(run, "wave.transmission_intensity", [z1, z2], bad, "t")
        tb = _v(run, "wave.transmission_intensity", [z2, z1], bad, "tb")
        if None not in (r, t) and abs(r * r + t - 1) > 1e-14:
            bad.append(f"R^2 + T = {r * r + t} for Z = {z1}, {z2}")
        if None not in (r, rb) and r != -rb:
            bad.append("R(z1, z2) != -R(z2, z1)")
        if None not in (t, tb) and not _close(t, tb, 1e-15):
            bad.append("T not symmetric")
        rho, c = rng.uniform(0.1, 2e4), rng.uniform(100, 6000)
        z = _v(run, "wave.acoustic_impedance", [rho, c], bad, "z")
        if z is not None and z != rho * c:
            bad.append("Z != rho c")
        if z is not None:
            t1 = _v(run, "wave.transmission_intensity", [z, z], bad, "t1")
            r0 = _v(run, "wave.reflection_pressure", [z, z], bad, "r0")
            if (t1, r0) != (1.0, 0.0) and None not in (t1, r0):
                bad.append(f"matched impedance: T = {t1}, R = {r0}")
    return bad


def prop_snell(run):
    """Snell reversibility n1 sin a1 = n2 sin a2; TIR threshold at the critical angle (sin = 1);
    Brewster: tan theta_B = n2/n1 and refracted ray perpendicular (sin t = cos theta_B);
    Fresnel normal reflectance symmetric; sin(critical) = n2/n1."""
    rng, bad = random.Random(207), []
    for _ in range(30):
        n1, n2, a1 = rng.uniform(1, 2.5), rng.uniform(1, 2.5), rng.uniform(0, 1.5)
        # beyond the critical angle there is no refracted ray: DOMAIN since v2.9
        if n1 * math.sin(a1) > n2 * (1 + 1e-12):
            k, _ = run("optics.snell_sin2", [n1, a1, n2])
            if k != "err":
                bad.append(f"total internal reflection not refused for {n1}, {a1}, {n2}")
            s2 = None
        else:
            s2 = _v(run, "optics.snell_sin2", [n1, a1, n2], bad, "s2")
        if s2 is not None and s2 < 0.999:
            back = _v(run, "optics.snell_sin2", [n2, math.asin(s2), n1], bad, "back")
            if back is not None and not _close(back, math.sin(a1)):
                bad.append(f"Snell not reversible: {back} != sin({a1})")
        hi, lo = max(n1, n2), min(n1, n2)
        if hi / lo > 1.01:
            tc = _v(run, "optics.critical_angle", [hi, lo], bad, "tc")
            if tc is not None:
                s = _v(run, "optics.snell_sin2", [hi, tc, lo], bad, "tir")
                if s is not None and abs(s - 1) > 1e-14:
                    bad.append(f"sin of refraction at critical angle = {s}")
                s_in = _v(run, "optics.snell_sin2", [hi, tc * (1 - 1e-6), lo], bad, "below")
                if s_in is not None and not s_in < 1:
                    bad.append("below the critical angle the ray must refract")
                if not _close(math.sin(tc), lo / hi):
                    bad.append(f"sin(critical) {math.sin(tc)} != n2/n1 {lo / hi}")
        tb = _v(run, "optics.brewster_angle", [n1, n2], bad, "tb")
        if tb is not None:
            if not _close(math.tan(tb), n2 / n1):
                bad.append(f"tan(Brewster) {math.tan(tb)} != {n2 / n1}")
            st = _v(run, "optics.snell_sin2", [n1, tb, n2], bad, "st")
            if st is not None and not _close(st, math.cos(tb)):
                bad.append(f"Brewster: refracted ray not perpendicular ({st} vs {math.cos(tb)})")
        ra = _v(run, "optics.reflection_normal", [n1, n2], bad, "ra")
        rb = _v(run, "optics.reflection_normal", [n2, n1], bad, "rb")
        if None not in (ra, rb) and ra != rb:
            bad.append("normal reflectance not symmetric")
    return bad


def prop_lens(run):
    """Thin-lens inverses (image -> f, image -> object), mirror == lens formula,
    m = -di/do, P <-> f, N <-> D, Airy radius = Airy angle x f, Rayleigh == Airy angle,
    hyperfocal (H - f) N c = f^2."""
    rng, bad = random.Random(208), []
    done = 0
    while done < 25:
        f = rng.choice([-1, 1]) * rng.uniform(0.01, 2)
        do = rng.uniform(0.01, 10)
        if (abs(1 / f) + abs(1 / do)) / abs(1 / f - 1 / do) > 10:
            continue
        done += 1
        di = _v(run, "optics.thin_lens_image", [f, do], bad, "di")
        if di is None:
            continue
        f2 = _v(run, "optics.thin_lens_f", [do, di], bad, "f2")
        do2 = _v(run, "optics.thin_lens_object", [f, di], bad, "do2")
        fm = _v(run, "optics.mirror_f", [do, di], bad, "fm")
        m = _v(run, "optics.magnification", [di, do], bad, "m")
        if f2 is not None and not _close(f2, f, 1e-13):
            bad.append(f"thin_lens_f(do, di) {f2} != f {f}")
        if do2 is not None and not _close(do2, do, 1e-13):
            bad.append(f"thin_lens_object(f, di) {do2} != do {do}")
        if None not in (fm, f2) and fm != f2:
            bad.append("mirror_f != thin_lens_f")
        if m is not None and m != -di / do:
            bad.append("m != -di/do")
        p = _v(run, "optics.lens_power_diopter", [f], bad, "p")
        f3 = p is not None and _v(run, "optics.focal_length_from_power", [p], bad, "f3")
        if f3 not in (None, False) and not _close(f3, f, 1e-15):
            bad.append(f"1/(1/f) = {f3}")
        fl, d, lam = abs(f), rng.uniform(1e-3, 0.2), rng.uniform(3e-7, 1e-6)
        n = _v(run, "optics.f_number", [fl, d], bad, "N")
        if n is None:
            continue
        d2 = _v(run, "optics.aperture_diameter", [fl, n], bad, "D")
        if d2 is not None and not _close(d2, d, 1e-15):
            bad.append(f"aperture(f, f/D) {d2} != {d}")
        aa = _v(run, "optics.airy_angle", [lam, d], bad, "aa")
        ar = _v(run, "optics.airy_radius", [lam, n], bad, "ar")
        rr = _v(run, "optics.resolution_rayleigh", [lam, d], bad, "rr")
        if None not in (aa, ar) and not _close(aa * fl, ar):
            bad.append(f"Airy angle x f {aa * fl} != Airy radius {ar}")
        if None not in (aa, rr) and aa != rr:
            bad.append("Rayleigh != Airy angle")
        cc = rng.uniform(1e-5, 5e-5)
        h = _v(run, "optics.depth_of_field_hyperfocal", [fl, n, cc], bad, "H")
        if h is not None and not _close((h - fl) * n * cc, fl * fl, 1e-12):
            bad.append(f"hyperfocal: (H - f) N c = {(h - fl) * n * cc} != f^2 = {fl * fl}")
    return bad


def prop_absorbance_light(run):
    """A = -log10(T); Beer-Lambert linear in each factor (bit for bit); refractive speed/index inverse;
    optical path = n d; E / h = f; Malus at 0 and pi/2 ends; cone solid angle of a hemisphere is 2 pi."""
    rng, bad = random.Random(209), []
    for _ in range(25):
        i0, it = 10 ** rng.uniform(-3, 3), 10 ** rng.uniform(-3, 3)
        a = _v(run, "optics.absorbance", [i0, it], bad, "A")
        t = _v(run, "optics.transmittance", [i0, it], bad, "T")
        if None not in (a, t) and abs(a + math.log10(t)) > 4 * EPS * (abs(a) + 1):
            bad.append(f"A {a} != -log10(T {t})")
        e, c, l = rng.uniform(0, 1e5), rng.uniform(0, 1e-2), rng.uniform(0, 10)
        b1 = _v(run, "optics.beer_lambert", [e, c, l], bad, "b1")
        b2 = _v(run, "optics.beer_lambert", [e, 2 * c, l], bad, "b2")
        if None not in (b1, b2) and b2 != 2 * b1:
            bad.append("Beer-Lambert not linear in c")
        n = rng.uniform(1, 4)
        v = _v(run, "optics.refractive_speed", [n], bad, "v")
        n2 = v is not None and _v(run, "optics.refractive_index", [v], bad, "n")
        if n2 not in (None, False) and not _close(n2, n, 1e-15):
            bad.append(f"n(c/n) = {n2} != {n}")
        dd = rng.uniform(0, 10)
        op_ = _v(run, "optics.optical_path", [n, dd], bad, "op")
        if op_ is not None and op_ != n * dd:
            bad.append("optical path != n d")
        f = 10 ** rng.uniform(6, 20)
        en = _v(run, "optics.photon_energy_frequency", [f], bad, "E")
        if en is not None and not _close(en / 6.62607015e-34, f, 1e-15):
            bad.append("E / h != f")
        i = rng.uniform(0, 100)
        m0 = _v(run, "optics.malus_intensity", [i, 0.0], bad, "m0")
        if m0 is not None and m0 != i:
            bad.append("Malus at 0 rad must transmit I0")
        th = rng.uniform(0, math.pi)
        m1 = _v(run, "optics.malus_intensity", [i, th], bad, "m1")
        m2 = _v(run, "optics.malus_intensity", [i, th + math.pi / 2], bad, "m2")
        if None not in (m1, m2) and abs(m1 + m2 - i) > 1e-14 * i:
            bad.append(f"crossed polarizers: {m1} + {m2} != {i}")
    hs = _v(run, "optics.solid_angle_cone", [math.pi / 2], bad, "hemi")
    if hs is not None and not _close(hs, 2 * math.pi, 1e-15):
        bad.append(f"hemisphere solid angle {hs}")
    return bad


def prop_sound_speed_air(run):
    """lambda(T, f) == c(T) / f bit for bit; c(0 C) = 331.3; c increasing in T;
    peak(rms(x)) = x; mean power = Vrms Irms."""
    rng, bad = random.Random(210), []
    c0 = _v(run, "wave.sound_speed_air", [0.0], bad, "c0")
    if c0 is not None and c0 != 331.3:
        bad.append(f"c(0 C) = {c0}")
    prev = -math.inf
    for t in sorted(rng.uniform(-100, 100) for _ in range(20)):
        c = _v(run, "wave.sound_speed_air", [t], bad, "c")
        if c is None:
            continue
        if c <= prev:
            bad.append(f"sound speed not increasing at {t}")
        prev = c
        f = rng.uniform(20, 2e4)
        wl = _v(run, "wave.wavelength_temperature_air", [f, t], bad, "wl")
        if wl is not None and wl != c / f:
            bad.append(f"wavelength_temperature_air {wl} != c/f {c / f}")
    for _ in range(20):
        x = 10 ** rng.uniform(-3, 4)
        r = _v(run, "wave.rms_sine", [x], bad, "rms")
        p = r is not None and _v(run, "wave.peak_sine", [r], bad, "pk")
        if p not in (None, False) and not _close(p, x, 1e-15):
            bad.append(f"peak(rms({x})) = {p}")
        vv, ii = rng.uniform(0, 500), rng.uniform(0, 50)
        pw = _v(run, "wave.mean_power_resistive", [vv, ii], bad, "pw")
        if pw is not None and pw != vv * ii:
            bad.append("P != Vrms Irms")
    return bad


PROPERTIES = [prop_frequency_wavelength, prop_decibels, prop_inverse_square, prop_doppler,
              prop_strings_pipes, prop_acoustic_interface, prop_snell, prop_lens,
              prop_absorbance_light, prop_sound_speed_air]

# ===========================================================================
# KNOWN_DEFECTS: (op, args, (kind, engine value), correct value, explanation)
# A correct value of ("err", code) means the engine should have refused.
# Engine values observed on the v2.9 release binary. Not run by verify_themes.py.
# ===========================================================================
DOMAIN = ("err", "DOMAIN")
NONF = ("err", "NONFINITE")


def _f(x):
    return float(x)


# Found by this file, fixed in v2.9 and now checked by verify/themes/waves_geodesy_fixes.py.
# Kept as the record.
FIXED_IN_V2_9 = [
    # --- intermediate overflow / underflow with an ordinary answer -------------
    ("wave.db_intensity", [1e-300, 1e300], NONF, _f(10 * mpmath.log10(M(1e-300) / M(1e300))),
     "10 log10(I / I_ref): the ratio underflows to 0 and log10(0) = -inf; log10(I) - log10(I_ref) "
     "(or frexp scaling) gives -6000 dB. Same for overflow (I_ref tiny)"),
    ("wave.db_amplitude", [1e300, 1e-300], NONF, _f(20 * mpmath.log10(M(1e300) / M(1e-300))),
     "20 log10(A / A_ref): the ratio overflows to inf"),
    ("wave.sound_pressure_level", [1e-300, 1e300], NONF, _f(20 * mpmath.log10(M(1e-300) / M(1e300))),
     "same code as db_amplitude: p / p_ref underflows to 0"),
    ("optics.absorbance", [1e300, 1e-300], NONF, _f(-mpmath.log10(M(1e-300) / M(1e300))),
     "-log10(It / I0): It / I0 underflows to 0 -> +inf; true absorbance 600"),
    ("wave.pressure_from_spl", [6200, 1e-300], NONF, _f(M(1e-300) * mpmath.power(10, M(6200) / 20)),
     "p_ref * 10^(SPL/20): 10^310 overflows before the tiny reference scales it back (true 1e10 Pa)"),
    ("wave.string_speed", [1e300, 1e-300], NONF, _f(mpmath.sqrt(M(1e300) / M(1e-300))),
     "sqrt(T / mu): the quotient overflows; sqrt(T) / sqrt(mu) gives 1e300"),
    ("wave.string_speed", [1e-300, 1e300], ("ok", 0.0), _f(mpmath.sqrt(M(1e-300) / M(1e300))),
     "sqrt(T / mu): the quotient underflows to 0 although the root 1e-300 is a normal double"),
    ("wave.string_fundamental", [1, 1e300, 1e-300], NONF, _f(mpmath.sqrt(M(1e300) / M(1e-300)) / 2),
     "same T / mu overflow inside the fundamental"),
    ("wave.open_pipe_fundamental", [1e308, 343], ("ok", 0.0), _f(M(343) / (2 * M(1e308))),
     "v / (2.0 * L): 2 L overflows to inf, so v / inf = 0 instead of 1.715e-306 (v / L / 2 is exact)"),
    ("wave.closed_pipe_fundamental", [5e307, 343], ("ok", 0.0), _f(M(343) / (4 * M(5e307))),
     "v / (4.0 * L): 4 L overflows to inf"),
    ("wave.sound_intensity_sphere", [1e-300, 1e-200], NONF, _f(M(1e-300) / (4 * PI * M(1e-200) ** 2)),
     "P / (4 pi r^2): r^2 underflows to 0 -> P / 0 = inf; true 7.96e98 W/m^2 (divide by r twice)"),
    ("optics.inverse_square_intensity", [1e300, 1e200], ("ok", 0.0), _f(M(1e300) / (4 * PI * M(1e200) ** 2)),
     "P / (4 pi d^2): d^2 overflows to inf -> 0 instead of 7.96e-102"),
    ("wave.transmission_intensity", [1e200, 1e200], NONF, 1.0,
     "4 z1 z2 / (z1 + z2)^2: numerator and denominator both overflow, inf / inf = NaN; "
     "matched impedances transmit everything (T = 1)"),
    ("wave.transmission_intensity", [1e-200, 1e-200], DOMAIN, 1.0,
     "(z1 + z2)^2 underflows to 0 and positive() rejects it: two valid positive impedances refused"),
    ("wave.reflection_pressure", [1e308, 1.7e308], ("ok", 0.0), _f((M(1.7e308) - M(1e308)) / (M(1.7e308) + M(1e308))),
     "(Z2 - Z1) / (Z2 + Z1): the sum overflows, finite / inf = 0 instead of 0.259"),
    ("optics.reflection_normal", [1e308, 1.7e308], ("ok", 0.0), _f(((M(1e308) - M(1.7e308)) / (M(1e308) + M(1.7e308))) ** 2),
     "same n1 + n2 overflow; true reflectance 0.0672"),
    # --- cancellation / ill-conditioned evaluation -------------------------------
    ("optics.solid_angle_cone", [1e-8], ("ok", 0.0), _f(4 * PI * mpmath.sin(M(1e-8) / 2) ** 2),
     "2 pi (1 - cos x): cos(1e-8) rounds to 1, all digits cancel; 4 pi sin^2(x/2) is accurate "
     "(true 3.14159e-16 sr)"),
    ("optics.solid_angle_cone", [1e-3], ("ok", 3.1415923917412074e-6), _f(4 * PI * mpmath.sin(M(1e-3) / 2) ** 2),
     "same cancellation at a 1 mrad half-angle: relative error 1.6e-11 (~70,000 ulps)"),
    ("optics.thin_lens_image", [0.1, 0.1000001], ("ok", 100000.10001277586),
     _f(M(0.1) * M(0.1000001) / (M(0.1000001) - M(0.1))),
     "1/(1/f - 1/do) subtracts two rounded reciprocals; near focus the error is amplified "
     "(relative 1.8e-11). f do / (do - f) with do - f exact (Sterbenz) is accurate"),
    ("optics.thin_lens_object", [0.1, 0.1000001], ("ok", 100000.10001277586),
     _f(M(0.1) * M(0.1000001) / (M(0.1000001) - M(0.1))),
     "same cancellation: 1/(1/f - 1/di); f di / (di - f) is accurate"),
    ("optics.thin_lens_f", [0.3, -0.2999999], ("ok", -899999.6999941791),
     _f(M(0.3) * M(-0.2999999) / (M(0.3) + M(-0.2999999))),
     "1/(1/do + 1/di) with di ~ -do (virtual image near the lens plane) cancels; relative "
     "error 2.2e-11; do di / (do + di) is accurate"),
    ("optics.mirror_f", [0.3, -0.2999999], ("ok", -899999.6999941791),
     _f(M(0.3) * M(-0.2999999) / (M(0.3) + M(-0.2999999))),
     "same formula and cancellation as thin_lens_f"),
    ("optics.critical_angle", [1.0000001, 1.0], ("ok", 1.5703491132178822), _f(mpmath.asin(M(1.0) / M(1.0000001))),
     "asin(n2/n1) of the ROUNDED ratio near 1 amplifies its half-ulp error by 1/sqrt(1 - s^2) "
     "(~2200): relative error 1.1e-14 (~50 ulps); atan2(n2, sqrt((n1 - n2)(n1 + n2))) is accurate. "
     "Low severity"),
    ("optics.diffraction_grating_angle", [1, 9.999999e-7, 1e-6], ("ok", 1.5703491131957876),
     _f(mpmath.asin(M(9.999999e-7) / M(1e-6))),
     "same near-grazing asin of a rounded quotient: relative error 1.2e-14. Low severity"),
    # --- missing / inconsistent domain guards --------------------------------------
    ("wave.speed", [-440, -0.78], ("ok", 343.2), DOMAIN,
     "no guards: two negative magnitudes multiply to a plausible positive speed; wave.wavelength "
     "refuses f <= 0 and wave.frequency refuses wavelength <= 0"),
    ("wave.frequency", [-343, 0.78], ("ok", -439.7435897435897), DOMAIN,
     "speed unguarded: returns a negative frequency that wave.period then refuses"),
    ("wave.angular_frequency", [-50], ("ok", -314.1592653589793), DOMAIN,
     "frequency unguarded while wave.period / wave.wavelength refuse f <= 0 (low severity: a signed "
     "omega is sometimes used for direction)"),
    ("wave.pressure_from_spl", [20, -2e-5], ("ok", -0.0002), DOMAIN,
     "reference pressure unguarded (also 0 -> 0); the inverse wave.sound_pressure_level refuses p_ref <= 0"),
    ("wave.doppler_observer", [440, 343, -400], ("ok", -73.11953352769679), DOMAIN,
     "observer receding faster than sound (c + vo < 0) gives a negative frequency; the sibling "
     "wave.doppler_source refuses c - vs <= 0 with DOMAIN"),
    ("wave.doppler_source", [440, -343, -400], ("ok", -2647.719298245614), DOMAIN,
     "sound speed itself unguarded (only c - vs > 0 is checked): negative c accepted, while "
     "wave.doppler_observer requires c > 0"),
    ("wave.doppler_full", [440, 343, -400, 0], ("ok", -73.11953352769679), DOMAIN,
     "c + vo unguarded (and c itself): negative observed frequency"),
    ("optics.doppler_light_approx", [5e14, 4e8], ("ok", -167128190396304.12), DOMAIN,
     "|v| >= c accepted: f (1 - v/c) <= 0; the approximation is defined only for |v| << c "
     "(wave.doppler_source refuses vs >= c)"),
    ("wave.rms_sine", [-1], ("ok", -0.7071067811865475), _f(1 / mpmath.sqrt(2)),
     "an RMS value is never negative: a sine of amplitude -1 has RMS |A|/sqrt(2) (judgement: "
     "|x| / sqrt 2, or DOMAIN)"),
    ("wave.peak_sine", [-1], ("ok", -1.4142135623730951), DOMAIN,
     "a negative RMS value is not a valid input"),
    ("wave.acoustic_impedance", [-1.2, 343], ("ok", -411.59999999999997), DOMAIN,
     "negative density accepted; fluid.density / phys.density refuse it (v1.5 guard)"),
    ("wave.reflection_pressure", [-1, 3], ("ok", 2.0), DOMAIN,
     "negative impedance accepted: |R| = 2 > 1 violates passivity; wave.transmission_intensity "
     "gives T = -3 for the same pair, so R^2 + T = 1 holds only formally"),
    ("wave.transmission_intensity", [-1, 3], ("ok", -3.0), DOMAIN,
     "negative impedance accepted (only (z1 + z2)^2 > 0 is checked): negative transmitted power"),
    ("wave.sound_speed_air", [-600], ("ok", -32.299999999999955), DOMAIN,
     "temperature below absolute zero (-273.15 C) accepted, negative sound speed; "
     "thermo.celsius_to_kelvin refuses it"),
    ("wave.wavelength_temperature_air", [440, -600], ("ok", -0.0734090909090908), DOMAIN,
     "same: negative wavelength below absolute zero"),
    ("wave.standing_nodes", [0], ("ok", 1), DOMAIN,
     "harmonic n = 0 accepted; harmonics are n = 1, 2, 3, ... (low severity, judgement)"),
    ("wave.standing_antinodes", [0], ("ok", 0), DOMAIN, "same: harmonic 0 is not a standing-wave mode"),
    ("optics.snell_sin2", [1.5, 1.2, 1], ("ok", 1.3980586289508394), DOMAIN,
     "beyond the critical angle (total internal reflection) it returns a 'sine' of 1.398, which "
     "is no angle; optics.critical_angle refuses and diffraction_grating_angle errors when the "
     "sine leaves [-1, 1] (judgement: DOMAIN)"),
    ("optics.snell_sin2", [-1.5, 0.5, 1], ("ok", -0.7191383079063045), DOMAIN,
     "n1 unguarded (negative or 0) while n2 must be > 0"),
    ("optics.brewster_angle", [1, -1.5], ("ok", -0.982793723247329), DOMAIN,
     "n2 unguarded: negative refractive index gives a negative angle; critical_angle requires n2 > 0"),
    ("optics.diffraction_grating_angle", [2, 6e-7, 1e-6], NONF, DOMAIN,
     "|m lambda / d| > 1 (no such order) gives asin = NaN reported as NONFINITE instead of DOMAIN"),
    ("optics.aperture_diameter", [-0.05, 2], ("ok", -0.025), DOMAIN,
     "focal length unguarded: a negative diameter, which optics.f_number then refuses (round trip fails)"),
    ("optics.airy_radius", [5.5e-7, -8], ("ok", -5.368e-6), DOMAIN,
     "no guards at all: negative f-number (aperture_diameter requires N > 0) or wavelength accepted"),
    ("optics.transmittance", [1, -0.5], ("ok", -0.5), DOMAIN,
     "transmitted intensity unguarded; optics.absorbance refuses It <= 0 for the same pair"),
    ("optics.reflection_normal", [-1, 3], ("ok", 4.0), DOMAIN,
     "indices unguarded: reflectance 4 > 1; critical_angle / snell require positive n"),
    ("optics.depth_of_field_hyperfocal", [-0.05, 8, 3e-5], ("ok", 10.366666666666667), DOMAIN,
     "focal length unguarded and squared: a diverging (negative f) lens gets a plausible hyperfocal distance"),
]

# The declared textbook coefficient 1.22 against the exact first Airy zero
# j_{1,1}/pi: a convention kept in v2.9, recorded here, not a defect.
CONVENTIONS = [
    ("optics.airy_angle", [5.5e-7, 0.1], ("ok", 6.71e-6), _f(J11_OVER_PI * M(5.5e-7) / M(0.1)),
     "coefficient 1.22 (declared in the summary) truncates j_{1,1}/pi = 1.2196698912665045 "
     "(rel +2.7e-4) for the first dark ring of the Airy pattern"),
    ("optics.airy_radius", [5.5e-7, 8], ("ok", 5.368e-6), _f(J11_OVER_PI * M(5.5e-7) * 8),
     "same 1.22 truncation"),
    ("optics.resolution_rayleigh", [5.5e-7, 2.4], ("ok", 2.7958333333333334e-7), _f(J11_OVER_PI * M(5.5e-7) / M(2.4)),
     "same 1.22 truncation (Rayleigh's criterion places the second peak at the first Airy zero)"),
]
