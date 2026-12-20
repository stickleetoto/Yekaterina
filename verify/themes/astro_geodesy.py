"""Theme v2.9 Astronomy and geodesy - astro.* (32 visible ops) and geod.* (40 ops).

Declared in src/registry.rs (astro.angular_size .. astro.wavelength_from_photon_energy,
geod.great_circle_distance .. geod.m_to_feet; argument names there, no
V15_SIGNATURES overrides), summaries in V15_SUMMARIES of src/registry_v15.rs.
astro.wien_peak is in V15_HIDDEN (alias of thermo.wien_peak) and is not covered
here; the phys.* aliases of astro.escape_velocity / orbital_period /
orbital_velocity / gravitational_force are hidden too. Implemented in
src/astronomy.rs and src/geodesy.rs; no v1.5 guard (src/guards_v15.rs) applies
to either family.

References, never copied from the engine: mpmath at 50 digits on the exact
binary value of every input (M()), Fraction for the exact unit conversions,
DMS split and longitude normalisation, so each expected double is the correctly
rounded true value. Great-circle references use the atan2 (Vincenty spherical)
form of the central angle, which is well conditioned at every separation, not
haversine or the spherical law of cosines. Background: Meeus, "Astronomical
Algorithms" 2nd ed. (ch. 10, 17); IAU 2012 Resolution B2 (au = 149597870700 m
exact); IAU 2015 Resolution B2 (pc = 648000/pi au exact) and B3 (nominal solar
values, used only as realistic inputs); CODATA 2018 (G = 6.67430e-11) and the
2019 SI exact constants (c, h, k; sigma = 2 pi^5 k^4 / (15 h^3 c^2)); NIMA
TR8350.2 3rd ed. (WGS84 a = 6378137 m, 1/f = 298.257223563); Moritz, Geodetic
Reference System 1980 (mean radius R1 = (2a+b)/3 = 6371008.7714 m); Vincenty
(1975) / Karney (2013) for ellipsoidal geodesics (background only: every geod
distance here is spherical).

Constants found in the code:
- astronomy.rs: G = 6.67430e-11 (CODATA 2018, the stated value), c =
  299792458 exact, h = 6.62607015e-34 exact, PC = 3.085677581491367e16 m
  (parses to the correctly rounded double of 648000/pi au), SIGMA =
  5.670374419e-8 (10-digit truncation of the exact SI value
  5.670374419184429e-8, rel -3.25e-11: KNOWN_DEFECT, low severity; the
  astro.stefan_boltzmann_luminosity cases are checked at rel 1e-10 because of
  it). No light year, astronomical unit, solar luminosity or solar mass constant
  is used by any op (au appears only through the parsec).
- geodesy.rs: spherical radius R = 6371008.8 m (IUGG/GRS80 mean radius R1
  rounded to 0.1 m; a choice among standard values, recorded as convention);
  WGS84 a = 6378137 m and b = 6356752.314245 m. True WGS84 b = a (1 - f) =
  6356752.3142451795 m: the constant is truncated by 1.8e-7 m (rel 2.8e-14),
  KNOWN_DEFECT (low severity); geocentric_radius is checked at rel 5e-14.
  Normal gravity is the GRS80 / International Gravity Formula 1980 series
  9.780327 (1 + 0.0053024 sin^2 phi - 0.0000058 sin^2 2phi), not the closed
  WGS84 Somigliana form (they differ by up to ~1e-6 m/s^2; convention);
  free-air gradient 3.086e-6 s^-2, applied linearly. 1 nmi = 1852 m, 1 mi =
  1.609344 km, 1 ft = 0.3048 m (all exact by definition).

Conventions:
- astro: SI units except where the name says otherwise (distances in pc for
  distance_modulus / parallax, arcsec for parallax, km/s and km/s/Mpc for the
  Hubble law, Mpc out). Angles in RADIANS (angular_size returns the full
  angular diameter 2 atan(r/d); small_angle_size takes radians).
  hohmann_delta_v1/v2 are SIGNED: positive for an outward transfer (r2 > r1),
  negative for an inward one; dv1(mu, r1, r2) = -dv2(mu, r2, r1).
  flux_magnitude_diff = m1 - m2 = -2.5 log10(f1/f2); magnitude_flux_ratio =
  f1/f2 = 10^(0.4 (m2 - m1)). synodic_period = 1/|1/P1 - 1/P2| (order free).
  redshift_velocity_approx = z c with no upper limit (z = 2 gives 2c) and a
  blueshift (z < 0) is DOMAIN.
- astro.kepler_period reads its arguments as (semi-major axis a, central mass
  M) - the order of its summary - while registry.rs / yk.spec advertise
  ["central_mass_kg", "radius_m"], the order of its twin astro.orbital_period.
  CASES follow the implementation; the interface contradiction is a
  KNOWN_DEFECT.
- geod: latitudes / longitudes / bearings in DEGREES, central angles in
  RADIANS, lengths in metres. Latitudes are not range-checked (|lat| > 90 is
  evaluated through sin/cos; only clamp_lat clamps). Bearings are clockwise
  from north in [0, 360) (computed as (x + 360) % 360); the bearing between
  coincident points is 0. Longitudes are normalised to the half-open range
  [-180, 180): 180 -> -180, antipode_lon(0) = -180; mercator_x / mercator_lon
  and equirect_distance do NOT normalise or wrap.
- great_circle_distance / central_angle: haversine 2 asin(sqrt(h)) on the
  sphere R (accurate at small separations, loses precision near antipodes:
  KNOWN_DEFECT). horizon_distance is the straight tangent-line length
  sqrt(2Rh + h^2), not the surface arc, no refraction. arc_length and
  earth_arc_length are signed (a negative angle gives a negative length), while
  chord_distance takes |sin|. destination_* is the spherical direct problem
  (Meeus/Williams aviation formulary), distance may be negative.
- Mercator is SPHERICAL (radius R, as Web Mercator), y = R ln tan(pi/4 +
  phi/2) with latitude clamped to +/-85.05112878 (the Web Mercator limit
  atan(sinh pi) = 85.0511287798..., rounded to 8 decimals; y(90) is
  20015114.44228 m, 2.6e-4 m above pi R). mercator_lat is the plain inverse
  (no clamp needed).
- DMS: deg_to_dms returns [d, m, s] with d, m whole numbers, 0 <= m < 60,
  0 <= s < 60 and the sign on d only (so -0.5 gives [-0.0, 30, 0]: the sign
  survives only as a negative zero - KNOWN_DEFECT). dms_to_deg takes the sign
  from d < 0 and adds m/60 + s/3600 to |d| (a negative minutes value with
  d = 0 therefore gives a negative angle; minutes >= 60 are carried, as in
  [1, 90, 0] -> 2.5).
- m_to_deg_lon refuses |cos(lat)| < 1e-15 (DOMAIN at +/-90 and 270);
  deg_lon_to_m at 90 returns R pi/180 cos(rad(90)) = 6.8e-12 m per degree,
  inside the tolerance below.

Tolerances (judgement): a few ulps relative (U = 2^-52). Where the formula is
a sum that cancels (5 log10 d - 5, g - 3.086e-6 h, v_transfer - v_circular,
the DMS seconds 3600 (a - d - m/60), 1/P1 - 1/P2) the tolerance is a few ulps
of the largest term. Where a degree input is converted to radians before
sin/cos, one ulp of the radian argument is propagated (the derivative times
ulp(rad)), since the rounded conversion is the input representation itself;
this is what lets deg_lon_to_m near the pole pass. Avoidable cancellations
inside a formula (ln of 1 + tiny, asin near 1, x + 180 before a modulo,
2 atan(e^y) - pi/2) are not covered by that rule: they are KNOWN_DEFECTS when
the error exceeds a few ulps. Bearings and normalised longitudes are compared
absolutely to a few ulps of 360 because the engine's range reduction adds 360
or 180; the relative loss for tiny values is a KNOWN_DEFECT.

Error contract: wrong arity ARG; string, bool or null TYPE (arity checked
first, then every argument's type, then DOMAIN in argument order); overflow
of the result NONFINITE; synodic_period with equal periods DIV0. DOMAIN rules
are listed with ERRORS below.

KNOWN_DEFECTS at the end (not run): deg_to_dms / dms_to_deg sign for
|angle| < 1 deg and mixed-sign DMS; normalize_lon / antipode_lon precision and
the -180 boundary (x + 180 before rem_euclid); haversine precision near the
antipode; equirect_distance across the antimeridian; mercator_y / mercator_lat
cancellation near the equator; destination_lat (asin) near the pole;
initial_bearing relative precision near 0; kepler_period argument order;
truncated SIGMA and WGS84 b; intermediate overflow / underflow (r^3, d^2,
m0/m1, f1/f2, r1 + r2, 3V, x pi R, h^2, G m1 m2); ill-conditioned
evaluation in synodic_period, rocket_delta_v and hohmann_delta_v1 for close /
extreme ratios.
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

import mpmath

mpmath.mp.dps = 50
mp = mpmath

PI = mp.pi
U = 2.0 ** -52

# ---------------------------------------------------------------- constants (references)
G = mp.mpf("6.67430e-11")                     # CODATA 2018
C = mp.mpf(299792458)                         # exact
H = mp.mpf("6.62607015e-34")                  # exact (SI 2019)
KB = mp.mpf("1.380649e-23")                   # exact (SI 2019)
SIGMA = 2 * PI ** 5 * KB ** 4 / (15 * H ** 3 * C ** 2)
AU = mp.mpf(149597870700)                     # IAU 2012 B2
PC = 648000 / PI * AU                         # IAU 2015 B2
R = mp.mpf("6371008.8")                       # engine's mean Earth radius
WA = mp.mpf(6378137)                          # WGS84 (NIMA TR8350.2)
WF = 1 / mp.mpf("298.257223563")
WB = WA * (1 - WF)
GE, K1, K2 = mp.mpf("9.780327"), mp.mpf("0.0053024"), mp.mpf("0.0000058")
FREE_AIR = mp.mpf("3.086e-6")
LATMAX = mp.mpf("85.05112878")


def M(x):
    """Exact value of the double (or rational) as an mpmath number."""
    if isinstance(x, mp.mpf):
        return x
    q = Fr(x)
    return mp.mpf(q.numerator) / q.denominator


def f(q):
    return float(q)


def rad(x):
    return M(x) * PI / 180


def deg(x):
    return x * 180 / PI


def norm_lon(q):
    """Exact [-180, 180) normalisation of a rational/mpf longitude."""
    q = Fr(q) if not isinstance(q, mp.mpf) else q
    if isinstance(q, Fr):
        r = (q + 180) % 360 - 180
        return r
    return mp.fmod(mp.fmod(q + 180, 360) + 360, 360) - 180


CASES = []
ERRORS = []


def add(op, args, want, tol):
    CASES.append((op, args, want, tol))


def addr(op, args, ref, ulps=4):
    """Relative tolerance of `ulps` ulps on the correctly rounded reference."""
    w = f(ref(*[M(a) for a in args]))
    add(op, args, w, ulps * U * abs(w))


# ==========================================================================
# astro.* - gravitation and orbits
# ==========================================================================
ME, MM, MS = 5.9722e24, 7.342e22, 1.98847e30       # Earth, Moon, Sun masses (kg)
RE, RM, RS = 6.371e6, 1.7374e6, 6.957e8            # radii (m), RS = IAU 2015 nominal
MU_E, MU_S = 3.986004418e14, 1.32712440018e20      # GM (m^3/s^2)
AU_F = 149597870700.0

esc = lambda m, r: mp.sqrt(2 * G * m / r)
orb_v = lambda m, r: mp.sqrt(G * m / r)
orb_t = lambda m, r: 2 * PI * mp.sqrt(r ** 3 / (G * m))
for a in ([ME, RE], [MM, RM], [MS, RS], [0, 1], [1, 1e-3], [1e30, 1e3]):
    addr("astro.escape_velocity", a, esc)
for a in ([ME, 6.778e6], [MS, AU_F], [0, 5], [1e10, 1], [ME, 4.2164e7]):
    addr("astro.orbital_velocity", a, orb_v)
for a in ([ME, 4.2164e7], [MS, AU_F], [ME, 3.844e8], [1, 1], [MS, 7.7857e11]):
    addr("astro.orbital_period", a, orb_t)
# kepler_period: the advertised order (central_mass_kg, radius_m), followed since v2.9
# (the frozen code read (a, M); see FIXED_IN_V2_9).
for a in ([ME, 4.2164e7], [MS, AU_F], [ME, 3.844e8], [1, 1], [MS, 7.7857e11]):
    addr("astro.kepler_period", a, orb_t)
for a in ([ME, RE], [MM, RM], [MS, RS], [0, 1], [1, 1], [ME, 6.378137e6]):
    addr("astro.surface_gravity", a, lambda m, r: G * m / r ** 2)
for a in ([MS], [ME], [0], [4.3e6 * MS], [1]):
    addr("astro.schwarzschild_radius", a, lambda m: 2 * G * m / C ** 2)
for a in ([ME, MM, 3.844e8], [1, 1, 1], [0, 5, 2], [70, ME, RE], [MS, ME, AU_F]):
    addr("astro.gravitational_force", a, lambda m1, m2, r: G * m1 * m2 / r ** 2)
for a in ([ME, RE], [MS, RS], [0, 1], [1, 1], [MM, RM]):
    addr("astro.sphere_density", a, lambda m, r: m / (4 * PI * r ** 3 / 3))

# Hohmann: signed burns; tolerance a few ulps of the largest term (circular / transfer speed).
def _hoh(mu, r1, r2):
    v1, v2 = mp.sqrt(mu / r1), mp.sqrt(mu / r2)
    t1, t2 = v1 * mp.sqrt(2 * r2 / (r1 + r2)), v2 * mp.sqrt(2 * r1 / (r1 + r2))
    return t1 - v1, v2 - t2, max(v1, t1), max(v2, t2)


for a in ([MU_E, 6678e3, 42164e3], [MU_S, AU_F, 2.279e11], [MU_E, 42164e3, 6678e3], [1, 1, 4],
          [MU_E, 7e6, 7e6], [MU_S, AU_F, 7.7857e11]):
    d1, d2, l1, l2 = _hoh(*[M(x) for x in a])
    add("astro.hohmann_delta_v1", a, f(d1), 4 * U * f(l1))
    add("astro.hohmann_delta_v2", a, f(d2), 4 * U * f(l2))
    addr("astro.hohmann_transfer_time", a, lambda mu, r1, r2: PI * mp.sqrt(((r1 + r2) / 2) ** 3 / mu))

for a in ([4400, 2.97e6, 0.8e6], [3000, 1000, 1000], [3000, math.e, 1], [4500, 549054, 25600], [311, 10, 1]):
    addr("astro.rocket_delta_v", a, lambda ve, m0, m1: ve * mp.log(m0 / m1))

# synodic: 1/P1 - 1/P2 cancels; tolerance a few ulps of the largest term propagated to 1/d.
for p1, p2 in ((365.256363004, 686.98), (27.321661, 365.256363004), (1, 2), (2, 1), (87.969, 365.256363004)):
    d = abs(1 / M(p1) - 1 / M(p2))
    w = 1 / d
    add("astro.synodic_period", [p1, p2], f(w), 4 * U * f(w * (1 / M(p1) + 1 / M(p2)) / d))

# ==========================================================================
# astro.* - photometry, distances, radiation
# ==========================================================================
for a in ([1737.4e3, 384400e3], [RS, AU_F], [1, 1], [0, 5], [1e10, 1], [3, 4], [1e-300, 1]):
    addr("astro.angular_size", a, lambda r, d: 2 * mp.atan(r / d))
for a in ([9.3e-3, 384400e3], [0, 5], [1e-6, 1e9], [2, 3], [4.848136811e-6, 3.0857e16]):
    addr("astro.small_angle_size", a, lambda x, d: x * d)

for d in (10, 1, 100, 8178, 778000, 1e-3, 1e20, 10.5):
    w = 5 * mp.log10(M(d)) - 5
    add("astro.distance_modulus", [d], f(w), 4 * U * (5 + abs(f(5 * mp.log10(M(d))))))
# 10^x with x = (mu + 5)/5 formed in double: one ulp of x is the backward error (judgement).
for mu in (0, -5, 18.48, 24.47, 31.1, -1, 5, 2.5):
    x = (M(mu) + 5) / 5
    w = mp.power(10, x)
    add("astro.distance_pc_from_modulus", [mu], f(w), 4 * U * f(w) * (1 + f(mp.log(10) * abs(x))))
for m1, m2 in ((0, 5), (5, 0), (1.5, 1.5), (-26.74, -12.74), (0, 1), (6, -1.46)):
    x = (M(m2) - M(m1)) * 2 / 5
    w = mp.power(10, x)
    add("astro.magnitude_flux_ratio", [m1, m2], f(w), 4 * U * f(w) * (1 + f(mp.log(10) * abs(x))))
for f1, f2 in ((100, 1), (1, 100), (1, 1), (2, 1), (3.828e26, 1.7e26), (1e-12, 3e-9)):
    w = -mp.mpf(5) / 2 * mp.log10(M(f1) / M(f2))
    add("astro.flux_magnitude_diff", [f1, f2], f(w), 4 * U * (abs(f(w)) + 2.5))

L_SUN = 3.828e26                                   # IAU 2015 B3 nominal luminosity
for a in ([L_SUN, AU_F], [0, 1], [1, 1], [L_SUN, 9.4607e15], [L_SUN, 3.0857e17]):
    addr("astro.luminosity_flux", a, lambda l, d: l / (4 * PI * d ** 2))
for a in ([1361, AU_F], [1, 0], [0, 5], [1e-10, 3.0857e17], [1, 1]):
    addr("astro.luminosity_from_flux", a, lambda fl, d: fl * 4 * PI * d ** 2)
for a in ([AU_F], [0], [384400e3], [3.0857e16], [299792458]):
    addr("astro.light_travel_time", a, lambda d: d / C)
for a in ([7000, 70], [0, 67.4], [1e5, 67.4], [3e5, 73.04], [1, 1e3]):
    addr("astro.hubble_distance_mpc", a, lambda v, h0: v / h0)
for a in ([0], [0.01], [0.1], [1], [1e-5], [2]):
    addr("astro.redshift_velocity_approx", a, lambda z: z * C)
for a in ([500e-9], [1e-10], [0.21106], [1], [1e-3]):
    addr("astro.photon_energy_wavelength", a, lambda l: H * C / l)
for a in ([1.602176634e-19], [1.98644586e-25], [1e-12], [3e-19], [1e-30]):
    addr("astro.wavelength_from_photon_energy", a, lambda e: H * C / e)
for a in ([1], [0.7687], [1e-3], [1e6], [2.5]):
    addr("astro.parallax_arcsec", a, lambda d: 1 / d)
for a in ([0.7687], [1], [1e-3], [3], [1e-6]):
    addr("astro.parallax_distance_pc", a, lambda p: 1 / p)
for a in ([1], [0], [-2.5], [1e6], [1e-3], [4.1e3]):
    addr("astro.parsec_to_m", a, lambda p: p * PC)
for a in ([3.0857e16], [1], [0], [-1e20], [9.4607304725808e15], [AU_F]):
    addr("astro.m_to_parsec", a, lambda m: m / PC)
# truncated SIGMA (KNOWN_DEFECTS): rel 1e-10 instead of a few ulps.
for a in ([RS, 5772], [1, 1], [0, 5000], [7e8, 0], [1.1e9, 3042], [6.957e8 * 0.1542, 3042]):
    w = 4 * PI * M(a[0]) ** 2 * SIGMA * M(a[1]) ** 4
    add("astro.stefan_boltzmann_luminosity", a, f(w), 1e-10 * f(w))
for a in ([5772, RS, AU_F, 0.306], [5772, RS, AU_F, 0], [5772, RS, 1.082e11, 0.77], [3042, 1.0727e8, 7.5e9, 0.3],
          [5772, RS, AU_F, 1], [1000, 1, 2, 0.5]):
    addr("astro.equilibrium_temperature", a,
         lambda ts, rs, d, al: ts * mp.sqrt(rs / (2 * d)) * mp.root(1 - al, 4))

# ==========================================================================
# geod.* - spherical distances and bearings
# ==========================================================================
LON, PAR, JFK, LAX = (51.5007, -0.1246), (48.8584, 2.2945), (40.6413, -73.7781), (33.9416, -118.4085)
SYD, SCL = (-33.8688, 151.2093), (-33.4489, -70.6693)


def central(la1, lo1, la2, lo2):
    p1, p2, dl = rad(la1), rad(la2), rad(M(lo2) - M(lo1))
    num = mp.hypot(mp.cos(p2) * mp.sin(dl), mp.cos(p1) * mp.sin(p2) - mp.sin(p1) * mp.cos(p2) * mp.cos(dl))
    den = mp.sin(p1) * mp.sin(p2) + mp.cos(p1) * mp.cos(p2) * mp.cos(dl)
    return mp.atan2(num, den)


GC_PAIRS = [LON + PAR, JFK + LAX, SYD + SCL, (10, 20, 10, 20), (0, 0, 0, 1), (0, 0, 0, 1e-9), (10, 179.5, -10, -179.5),
            (90, 0, -90, 0), (0, 0, 90, 0), (-45, 30, 45, -60), (1e-7, 0, -1e-7, 0)]
for p in GC_PAIRS:
    addr("geod.central_angle", list(p), central)
    addr("geod.great_circle_distance", list(p), lambda *a: R * central(*a))


def bearing(la1, lo1, la2, lo2):
    p1, p2, dl = rad(la1), rad(la2), rad(M(lo2) - M(lo1))
    t = mp.atan2(mp.sin(dl) * mp.cos(p2), mp.cos(p1) * mp.sin(p2) - mp.sin(p1) * mp.cos(p2) * mp.cos(dl))
    b = mp.fmod(deg(t) + 360, 360)
    return 0.0 if f(b) == 360.0 else f(b)


for p in (LON + PAR, JFK + LAX, SYD + SCL, (0, 0, 0, 90), (0, 0, 10, 0), (0, 0, -10, 0), (0, 0, 0, -90), (10, 20, 10, 20),
          (10, 170, -10, -170), (-60, 0, -60, 90)):
    add("geod.initial_bearing", list(p), bearing(*[M(x) for x in p]), 4 * U * 360)


def equirect(la1, lo1, la2, lo2):
    x = rad(M(lo2) - M(lo1)) * mp.cos(rad((M(la1) + M(la2)) / 2))
    return R * mp.hypot(x, rad(M(la2) - M(la1)))


for p in (LON + PAR, (10, 20, 10, 20), (0, 0, 0, 1), (0, 0, 1, 0), (45, 10, 45.001, 10.001), SYD + (-37.8136, 144.9631)):
    addr("geod.equirect_distance", list(p), equirect)

for a in ([math.pi, 1], [1, 6371008.8], [-1, 2], [0, 5], [1e-8, 1], [2 * math.pi, 1], [10, 1]):
    addr("geod.chord_distance", a, lambda t, r: 2 * r * abs(mp.sin(t / 2)))
for a in ([1, 6371008.8], [math.pi, 2], [-1, 3], [0, 1], [2.5, 1e-3]):        # signed (contract)
    addr("geod.arc_length", a, lambda t, r: r * t)
for a in ([1], [math.pi], [0], [-0.5], [1e-12]):
    addr("geod.earth_arc_length", a, lambda t: R * t)
for a in ([1.7], [100], [8848.86], [0], [35786e3], [1e-6]):
    addr("geod.horizon_distance", a, lambda h: mp.sqrt(2 * R * h + h * h))
for a in ([1.7, 6371000], [10, 1737.4e3], [0, 5], [3, 4], [1e6, 1]):
    addr("geod.horizon_distance_radius", a, lambda h, r: mp.sqrt(2 * r * h + h * h))

# ==========================================================================
# geod.* - sphere measures, degree/metre conversions, Mercator
# ==========================================================================
for r in (1, 6371008.8, 0.5, 1e100, 1e-5, 1e-100):
    addr("geod.sphere_circumference", [r], lambda r: 2 * PI * r)
    addr("geod.sphere_area", [r], lambda r: 4 * PI * r ** 2)
    addr("geod.sphere_volume", [r], lambda r: 4 * PI * r ** 3 / 3)
for c in (40030174.0, 1, 6.283185307179586, 1e-50):
    addr("geod.radius_from_circumference", [c], lambda c: c / (2 * PI))
for a in (5.1e14, 1, 12.566370614359172, 1e-50, 1e200):
    addr("geod.radius_from_area", [a], lambda a: mp.sqrt(a / (4 * PI)))
for v in (1.08321e21, 1, 4.1887902047863905, 1e-50, 1e200):
    addr("geod.radius_from_volume", [v], lambda v: mp.cbrt(3 * v / (4 * PI)))

for a in ([1], [0], [-45], [90], [1e-6], [360]):
    addr("geod.deg_lat_to_m", a, lambda x: x * PI * R / 180)
for a in ([111195], [0], [-1e6], [20015114.44], [1]):
    addr("geod.m_to_deg_lat", a, lambda m: m * 180 / (PI * R))


def _lon_tol(x, lat, scale):
    """few ulps of the result plus one ulp of rad(lat) propagated through cos (argument rounding)."""
    p = rad(lat)
    return 4 * U * abs(f(scale)) + abs(f(scale / mp.cos(p) * mp.sin(p))) * 2 * U * abs(f(p))


for x, lat in ((1, 0), (1, 60), (-2, 45), (0, 30), (1, 89.9), (10, -60), (1, 90)):
    w = M(x) * PI * R / 180 * mp.cos(rad(lat))
    # cos(rad(lat)) = sin(pi/2 - rad(lat)): one ulp of rad(lat) times x pi R / 180 (covers lat = 90 -> 6.8e-12 m)
    add("geod.deg_lon_to_m", [x, lat], f(w), 4 * U * abs(f(w)) + 2 * U * abs(f(rad(lat) * M(x) * PI * R / 180)))
for m, lat in ((111195, 0), (55597.5, 60), (-1e5, 45), (0, 30), (194.0, 89.9), (1e6, -60)):
    w = M(m) * 180 / (PI * R * mp.cos(rad(lat)))
    add("geod.m_to_deg_lon", [m, lat], f(w), _lon_tol(m, lat, w))

for a in ([0], [180], [-74.006], [1], [360], [-180]):
    addr("geod.mercator_x", a, lambda lon: R * rad(lon))
for a in ([0], [20015114.442035925], [-1e6], [1], [4e7]):
    addr("geod.mercator_lon", a, lambda x: deg(x / R))


def merc_y(lat):
    lat = min(max(M(lat), -LATMAX), LATMAX)
    return R * mp.asinh(mp.tan(rad(lat)))


# |lat| >= 20: see KNOWN_DEFECTS for the equatorial band.
for a in ([45], [60], [-30], [85], [85.05112878], [90], [-90], [20], [86]):
    addr("geod.mercator_y", a, merc_y)
for a in ([1e7], [2e7], [-5e6], [20015114.442035925], [1e9], [-3e6]):
    addr("geod.mercator_lat", a, lambda y: deg(mp.atan(mp.sinh(y / R))))

# ==========================================================================
# geod.* - longitude/latitude housekeeping, DMS
# ==========================================================================
for x in (0, 180, -180, 360, 540, -190, 725.5, 179.75, -179.75, 1e6, 3.5e9, -0.25):
    add("geod.normalize_lon", [x], float(norm_lon(Fr(x))), 0.0)
for x in (45, 95, -1e300, 90, -90.5, 0, 89.999, -12.25):
    add("geod.clamp_lat", [x], min(max(x, -90.0), 90.0), 0.0)
for x in (45, -90, 0, 12.34, 90, -1e-300):
    add("geod.antipode_lat", [x], -x, 0.0)
for x in (0, 90, -90, 180, -180, 10.5, 179.75, 0.1, -179.9, 33.3):
    add("geod.antipode_lon", [x], float(norm_lon(Fr(x) + 180)), 4 * U * 180)


def dms_ref(d, m, s):
    sgn = -1 if d < 0 else 1
    return sgn * (abs(Fr(d)) + Fr(m) / 60 + Fr(s) / 3600)


for a in ([12, 30, 15.12], [-12, 30, 15.12], [0, 30, 0], [0, -30, 0], [45, 0, 0], [0, 0, 1], [-179, 59, 59.999],
          [1, 90, 0], [51, 30, 2.52]):
    w = float(dms_ref(*a))
    add("geod.dms_to_deg", a, w, 4 * U * abs(w))


def dms_split(x):
    a = abs(Fr(x))
    d = a.numerator // a.denominator
    m = ((a - d) * 60).numerator // ((a - d) * 60).denominator
    s = (a - d - Fr(m, 60)) * 3600
    sd = -float(d) if x < 0 else float(d)
    return [sd, float(m), float(s)], 4 * U * 3600 * max(float(a), 1.0)


# Inputs away from a minute boundary: for 1/3 the exact binary value is 0 19' 59.99999999999994" and the
# engine gives [0, 20, 0], the same angle within the seconds tolerance (accepted, checked by the property).
for x in (12.5042, -12.5042, 45, 0, -75.25, 0.5, 179.99, 51.500700, -33.8688, 2.0 / 7):
    want, tol = dms_split(x)
    add("geod.deg_to_dms", [x], want, tol)

# ==========================================================================
# geod.* - ellipsoid radius, normal gravity, direct problem, units
# ==========================================================================
def geocentric(lat):
    p = rad(lat)
    c, s = mp.cos(p), mp.sin(p)
    return mp.sqrt(((WA ** 2 * c) ** 2 + (WB ** 2 * s) ** 2) / ((WA * c) ** 2 + (WB * s) ** 2))


for lat in (0, 45, 90, -30, 60, 51.5, -90):
    w = geocentric(lat)
    add("geod.geocentric_radius", [lat], f(w), 5e-14 * f(w))      # truncated b (KNOWN_DEFECTS)


def gravity(lat):
    p = rad(lat)
    return GE * (1 + K1 * mp.sin(p) ** 2 - K2 * mp.sin(2 * p) ** 2)


for lat in (0, 90, 45, -45, 30, 60, 51.5):
    addr("geod.gravity_latitude", [lat], gravity)
for lat, h in ((0, 0), (45, 1000), (45, -400), (90, 8848), (0, 1e5), (30, 3.0e6)):
    w = gravity(lat) - FREE_AIR * M(h)
    add("geod.gravity_altitude", [lat, h], f(w), 4 * U * f(max(gravity(lat), FREE_AIR * abs(M(h)))))


def destination(la, lo, b, dist):
    p1, l1, t, dl = rad(la), rad(lo), rad(b), M(dist) / R
    p2 = mp.asin(mp.sin(p1) * mp.cos(dl) + mp.cos(p1) * mp.sin(dl) * mp.cos(t))
    l2 = l1 + mp.atan2(mp.sin(t) * mp.sin(dl) * mp.cos(p1), mp.cos(dl) - mp.sin(p1) * mp.sin(p2))
    return deg(p2), norm_lon(deg(l2))


DEST = [[51.5007, -0.1246, 148, 343e3], [0, 0, 90, 1e7], [0, 0, 0, 1e6], [40, -74, 270, 5e6], [-33.87, 151.21, 120, 1e7],
        [10, 20, 45, 0], [10, 179, 90, 5e5], [45, 0, 30, -1e6], [-20, -170, 250, 2e6]]
for a in DEST:
    la, lo = destination(*a)
    # few ulps plus one ulp of each radian argument (start latitude, bearing, distance / R) in degrees
    arg = 2 * U * (abs(rad(a[0])) + abs(rad(a[2])) + abs(M(a[3]) / R))
    add("geod.destination_lat", a, f(la), 4 * U * abs(f(la)) + f(deg(arg)))
    add("geod.destination_lon", a, f(lo), 4 * U * 180)

for x in (1, 0, 2.5, -3, 1e-3, 1e300 / 1852 / 2):
    add("geod.nautical_miles_to_m", [x], float(Fr(x) * 1852), 2 * U * abs(float(Fr(x) * 1852)))
for x in (1852, 0, 1e4, -926, 1):
    add("geod.m_to_nautical_miles", [x], float(Fr(x) / 1852), 2 * U * abs(float(Fr(x) / 1852)))
MI, FT = Fr("1.609344"), Fr("0.3048")
for x in (1.609344, 0, 42.195, -10, 1e5):
    add("geod.km_to_miles", [x], float(Fr(x) / MI), 2 * U * abs(float(Fr(x) / MI)))
for x in (1, 0, 26.2188, -5, 1e-4):
    add("geod.miles_to_km", [x], float(Fr(x) * MI), 2 * U * abs(float(Fr(x) * MI)))
for x in (1, 0, 29031.7, -3, 5280):
    add("geod.feet_to_m", [x], float(Fr(x) * FT), 2 * U * abs(float(Fr(x) * FT)))
for x in (0.3048, 0, 8848.86, -1, 1609.344):
    add("geod.m_to_feet", [x], float(Fr(x) / FT), 2 * U * abs(float(Fr(x) / FT)))

# ==========================================================================
# ERRORS
# ==========================================================================
SAMPLE = {
    "astro.angular_size": [1, 2], "astro.distance_modulus": [10], "astro.distance_pc_from_modulus": [5],
    "astro.equilibrium_temperature": [5772, 7e8, 1.5e11, 0.3], "astro.escape_velocity": [ME, RE],
    "astro.flux_magnitude_diff": [1, 2], "astro.gravitational_force": [1, 1, 1], "astro.hohmann_delta_v1": [1, 1, 2],
    "astro.hohmann_delta_v2": [1, 1, 2], "astro.hohmann_transfer_time": [1, 1, 2], "astro.hubble_distance_mpc": [7000, 70],
    "astro.kepler_period": [ME, 1e7], "astro.light_travel_time": [1], "astro.luminosity_flux": [1, 1],
    "astro.luminosity_from_flux": [1, 1], "astro.m_to_parsec": [1], "astro.magnitude_flux_ratio": [0, 5],
    "astro.orbital_period": [ME, 1e7], "astro.orbital_velocity": [ME, 1e7], "astro.parallax_arcsec": [1],
    "astro.parallax_distance_pc": [1], "astro.parsec_to_m": [1], "astro.photon_energy_wavelength": [5e-7],
    "astro.redshift_velocity_approx": [0.1], "astro.rocket_delta_v": [3000, 10, 1], "astro.schwarzschild_radius": [MS],
    "astro.small_angle_size": [1e-3, 10], "astro.sphere_density": [1, 1], "astro.stefan_boltzmann_luminosity": [RS, 5772],
    "astro.surface_gravity": [ME, RE], "astro.synodic_period": [1, 2], "astro.wavelength_from_photon_energy": [1e-19],
    "geod.great_circle_distance": [0, 0, 1, 1], "geod.central_angle": [0, 0, 1, 1], "geod.initial_bearing": [0, 0, 1, 1],
    "geod.equirect_distance": [0, 0, 1, 1], "geod.chord_distance": [1, 1], "geod.arc_length": [1, 1],
    "geod.earth_arc_length": [1], "geod.horizon_distance": [2], "geod.horizon_distance_radius": [2, 100],
    "geod.sphere_circumference": [1], "geod.sphere_area": [1], "geod.sphere_volume": [1],
    "geod.radius_from_circumference": [1], "geod.radius_from_area": [1], "geod.radius_from_volume": [1],
    "geod.deg_lat_to_m": [1], "geod.m_to_deg_lat": [1], "geod.deg_lon_to_m": [1, 45], "geod.m_to_deg_lon": [1, 45],
    "geod.mercator_x": [1], "geod.mercator_y": [1], "geod.mercator_lon": [1], "geod.mercator_lat": [1],
    "geod.normalize_lon": [190], "geod.clamp_lat": [100], "geod.dms_to_deg": [1, 2, 3], "geod.deg_to_dms": [1.5],
    "geod.geocentric_radius": [45], "geod.gravity_latitude": [45], "geod.gravity_altitude": [45, 100],
    "geod.destination_lat": [0, 0, 90, 1000], "geod.destination_lon": [0, 0, 90, 1000], "geod.antipode_lat": [10],
    "geod.antipode_lon": [10], "geod.nautical_miles_to_m": [1], "geod.m_to_nautical_miles": [1],
    "geod.km_to_miles": [1], "geod.miles_to_km": [1], "geod.feet_to_m": [1], "geod.m_to_feet": [1],
}
for op, a in SAMPLE.items():
    n = len(a)
    ERRORS += [(op, [], "ARG"), (op, a + [1], "ARG"), (op, ["1"] + a[1:], "TYPE"), (op, a[:-1] + [True], "TYPE"),
               (op, a[:n // 2] + [None] + a[n // 2 + 1:], "TYPE")]
    if n > 1:
        ERRORS.append((op, a[:-1], "ARG"))
    ERRORS.append((op, [[1]] + a[1:], "TYPE"))

DOMAIN = [
    ("astro.angular_size", [[-1, 2], [1, 0], [1, -2]]),
    ("astro.distance_modulus", [[0], [-10]]),
    ("astro.equilibrium_temperature", [[0, 7e8, 1.5e11, 0.3], [-5772, 7e8, 1.5e11, 0.3], [5772, 0, 1.5e11, 0.3],
                                       [5772, 7e8, 0, 0.3], [5772, 7e8, -1, 0.3], [5772, 7e8, 1.5e11, -0.01],
                                       [5772, 7e8, 1.5e11, 1.01]]),
    ("astro.escape_velocity", [[-1, 1], [1, 0], [1, -1]]),
    ("astro.orbital_velocity", [[-1, 1], [1, 0], [1, -1]]),
    ("astro.orbital_period", [[0, 1], [-1, 1], [1, 0], [1, -1]]),
    ("astro.kepler_period", [[0, 1], [-1, 1], [1, 0], [1, -1]]),
    ("astro.surface_gravity", [[-1, 1], [1, 0]]),
    ("astro.schwarzschild_radius", [[-1]]),
    ("astro.gravitational_force", [[-1, 1, 1], [1, -1, 1], [1, 1, 0], [1, 1, -1]]),
    ("astro.sphere_density", [[-1, 1], [1, 0]]),
    ("astro.luminosity_flux", [[-1, 1], [1, 0], [1, -1]]),
    ("astro.luminosity_from_flux", [[-1, 1], [1, -1]]),
    ("astro.parallax_distance_pc", [[0], [-1]]),
    ("astro.parallax_arcsec", [[0], [-1]]),
    ("astro.redshift_velocity_approx", [[-0.001]]),
    ("astro.hubble_distance_mpc", [[-1, 70], [1, 0], [1, -70]]),
    ("astro.light_travel_time", [[-1]]),
    ("astro.stefan_boltzmann_luminosity", [[-1, 5772], [1, -1]]),
    ("astro.rocket_delta_v", [[0, 10, 1], [-1, 10, 1], [3000, 0, 1], [3000, 10, 0], [3000, 1, 10], [3000, -1, -2]]),
    ("astro.hohmann_delta_v1", [[0, 1, 2], [1, 0, 2], [1, 1, -2]]),
    ("astro.hohmann_delta_v2", [[-1, 1, 2], [1, -1, 2], [1, 1, 0]]),
    ("astro.hohmann_transfer_time", [[0, 1, 2], [1, 0, 2], [1, 1, 0]]),
    ("astro.synodic_period", [[0, 1], [1, 0], [-1, 2], [1, -2]]),
    ("astro.angular_size", [[-0.5, 1]]),
    ("astro.small_angle_size", [[-1, 1], [1, -1]]),
    ("astro.flux_magnitude_diff", [[0, 1], [1, 0], [-1, 1]]),
    ("astro.photon_energy_wavelength", [[0], [-5e-7]]),
    ("astro.wavelength_from_photon_energy", [[0], [-1e-19]]),
    ("geod.chord_distance", [[1, 0], [1, -1]]),
    ("geod.arc_length", [[1, 0], [1, -2]]),
    ("geod.horizon_distance", [[-1]]),
    ("geod.horizon_distance_radius", [[-1, 5], [1, 0], [1, -5]]),
    ("geod.sphere_circumference", [[0], [-1]]),
    ("geod.sphere_area", [[0], [-1]]),
    ("geod.sphere_volume", [[0], [-2]]),
    ("geod.radius_from_circumference", [[0], [-1]]),
    ("geod.radius_from_area", [[0], [-1]]),
    ("geod.radius_from_volume", [[0], [-1]]),
    ("geod.m_to_deg_lon", [[1, 90], [1, -90], [1, 270], [0, 90]]),
]
for op, lst in DOMAIN:
    ERRORS += [(op, a, "DOMAIN") for a in lst]
ERRORS += [
    ("astro.synodic_period", [2, 2], "DIV0"),
    ("astro.synodic_period", [365.25, 365.25], "DIV0"),
    # overflow of the true result
    ("astro.distance_pc_from_modulus", [1600], "NONFINITE"),
    ("astro.magnitude_flux_ratio", [0, 1000], "NONFINITE"),
    ("astro.parsec_to_m", [1e300], "NONFINITE"),
    ("astro.surface_gravity", [1e308, 1e-10], "NONFINITE"),
    ("astro.luminosity_from_flux", [1e300, 1e10], "NONFINITE"),
    ("geod.sphere_volume", [1e103], "NONFINITE"),
    ("geod.sphere_area", [1e155], "NONFINITE"),
    ("geod.m_to_feet", [1.7e308], "NONFINITE"),
    ("geod.nautical_miles_to_m", [1e305], "NONFINITE"),
    ("geod.miles_to_km", [1.5e308], "NONFINITE"),
]


# ==========================================================================
# PROPERTIES (fixed seeds)
# ==========================================================================
def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else None


def _close(a, b, r=1e-14, ab=0.0):
    return a is not None and b is not None and abs(a - b) <= r * max(abs(a), abs(b)) + ab


def _circ(a, b):
    d = (a - b) % 360.0
    return min(d, 360.0 - d)


def prop_antipode(run):
    """antipode twice is the identity: exactly for latitude, modulo 360 (abs 2 ulps of 360) for longitude;
    every antipode_lon / normalize_lon result lies in [-180, 180); the antipode is pi away (central angle)
    and great_circle_distance to it is pi R to a few ulps when the points are exactly antipodal in degrees."""
    rng, out = random.Random(2901), []
    for _ in range(40):
        lat, lon = rng.uniform(-90, 90), rng.uniform(-180, 180)
        a1 = _ok(run, "geod.antipode_lat", [lat])
        if a1 != -lat or _ok(run, "geod.antipode_lat", [a1]) != lat:
            out.append(f"antipode_lat twice != identity for {lat}")
        b1 = _ok(run, "geod.antipode_lon", [lon])
        b2 = _ok(run, "geod.antipode_lon", [b1])
        if not (-180 <= b1 < 180 and -180 <= b2 < 180) or _circ(b2, lon) > 2 * U * 360 or abs(_circ(b1, lon) - 180) > 2 * U * 360:
            out.append(f"antipode_lon twice for {lon}: {b1}, {b2}")
        n = _ok(run, "geod.normalize_lon", [lon + 360 * rng.randint(-5, 5)])
        if not -180 <= n < 180 or _circ(n, lon) > 4 * U * 2160:
            out.append(f"normalize_lon range/period for {lon}: {n}")
    for la, lo in ((30, 0), (45, 10), (0, 0), (90, 0), (-12.5, 100.25)):
        ca = _ok(run, "geod.central_angle", [la, lo, -la, lo - 180 if lo >= 0 else lo + 180])
        if not _close(ca, math.pi, 4 * U):
            out.append(f"central angle to the antipode of ({la}, {lo}) = {ca}")
    return out


def prop_destination_round_trip(run):
    """destination(start, bearing, s) then initial_bearing / great_circle_distance from start return the
    bearing (circular, 1e-9 deg) and s (rel 1e-11); s = 0 returns the start point."""
    rng, out = random.Random(2902), []
    for _ in range(40):
        la, lo = rng.uniform(-75, 75), rng.uniform(-180, 180)
        b, s = rng.uniform(0, 360), 10 ** rng.uniform(3, 7.1)
        la2 = _ok(run, "geod.destination_lat", [la, lo, b, s])
        lo2 = _ok(run, "geod.destination_lon", [la, lo, b, s])
        if la2 is None or lo2 is None or not -180 <= lo2 < 180:
            out.append(f"destination failed for {la, lo, b, s}: {la2}, {lo2}")
            continue
        bb = _ok(run, "geod.initial_bearing", [la, lo, la2, lo2])
        if bb is None or _circ(bb, b) > 1e-9 or not 0 <= bb < 360:
            out.append(f"bearing round trip {b} -> {bb} for {la, lo, s}")
        d = _ok(run, "geod.great_circle_distance", [la, lo, la2, lo2])
        if not _close(d, s, 1e-11):
            out.append(f"distance round trip {s} -> {d} for {la, lo, b}")
        if not _close(_ok(run, "geod.destination_lat", [la, lo, b, 0]), la, 4 * U) or \
                _circ(_ok(run, "geod.destination_lon", [la, lo, b, 0]), lo) > 4 * U * 360:
            out.append(f"zero distance moved {la, lo}")
    return out


def prop_great_circle_laws(run):
    """distance = R x central angle = earth_arc_length(central angle); symmetric; triangle inequality;
    chord <= arc; equirectangular agrees with the great circle to 1e-6 rel under 10 km away from poles."""
    rng, out = random.Random(2903), []
    pts = [(rng.uniform(-80, 80), rng.uniform(-180, 180)) for _ in range(30)]
    for i in range(0, 30, 3):
        p, q, r = pts[i], pts[i + 1], pts[i + 2]
        ca = _ok(run, "geod.central_angle", [*p, *q])
        d = _ok(run, "geod.great_circle_distance", [*p, *q])
        if not _close(d, 6371008.8 * ca, 2 * U) or not _close(_ok(run, "geod.earth_arc_length", [ca]), d, 2 * U):
            out.append(f"distance != R angle for {p}, {q}")
        if not _close(_ok(run, "geod.great_circle_distance", [*q, *p]), d, 4 * U):
            out.append(f"distance not symmetric for {p}, {q}")
        d2, d3 = _ok(run, "geod.great_circle_distance", [*q, *r]), _ok(run, "geod.great_circle_distance", [*p, *r])
        if d3 > d + d2 + 1e-6:
            out.append(f"triangle inequality {p}, {q}, {r}")
        if _ok(run, "geod.chord_distance", [ca, 6371008.8]) > d:
            out.append("chord longer than arc")
        dl = rng.uniform(-0.05, 0.05)
        e = _ok(run, "geod.equirect_distance", [p[0], p[1], p[0] + dl, p[1] + dl])
        g = _ok(run, "geod.great_circle_distance", [p[0], p[1], p[0] + dl, p[1] + dl])
        if not _close(e, g, 1e-6):
            out.append(f"equirect {e} vs great circle {g} near {p}")
    return out


def prop_dms_round_trip(run):
    """deg_to_dms gives whole d, m with 0 <= m < 60, 0 <= s < 60 and the sign on d; dms_to_deg of it returns
    the angle (few ulps of |x| plus the seconds tolerance), negatives included for |x| >= 1 (for |x| < 1 the
    sign is lost: KNOWN_DEFECTS); dms_to_deg then deg_to_dms returns the same d and m."""
    rng, out = random.Random(2904), []
    for _ in range(60):
        x = round(rng.uniform(-180, 180), rng.choice([2, 4, 6, 9]))
        if -1 < x < 0:
            x -= 1
        v = _ok(run, "geod.deg_to_dms", [x])
        d, m, s = v
        if d != int(d) or m != int(m) or not 0 <= m < 60 or not 0 <= s < 60 or (x < 0) != (d < 0 or math.copysign(1, d) < 0):
            out.append(f"deg_to_dms({x}) = {v} malformed")
        back = _ok(run, "geod.dms_to_deg", v)
        if not _close(back, x, 0, 4 * U * max(abs(x), 1) * 2):
            out.append(f"dms round trip {x} -> {v} -> {back}")
    for _ in range(30):
        d, m, s = rng.randint(-179, 179), rng.randint(0, 59), round(rng.uniform(0.5, 59.5), 3)
        if d == 0:
            d = 1
        v = _ok(run, "geod.deg_to_dms", [_ok(run, "geod.dms_to_deg", [d, m, s])])
        if v[0] != d or v[1] != m or abs(v[2] - s) > 4 * U * 3600 * 180:
            out.append(f"[{d}, {m}, {s}] -> {v}")
    return out


def prop_mercator_inverses(run):
    """mercator_lon(mercator_x(lon)) = lon and mercator_lat(mercator_y(lat)) = lat inside the clamp
    (|lat| >= 1, abs 4e-14 deg); y odd in lat to 8 ulps + 2e-9 m (pi/4 + phi/2 rounding); y constant
    beyond the clamp; y increasing."""
    rng, out = random.Random(2905), []
    for _ in range(30):
        lon = rng.uniform(-180, 180)
        x = _ok(run, "geod.mercator_x", [lon])
        if not _close(_ok(run, "geod.mercator_lon", [x]), lon, 4 * U):
            out.append(f"mercator x/lon round trip {lon}")
        lat = rng.uniform(1, 85) * rng.choice([-1, 1])
        y = _ok(run, "geod.mercator_y", [lat])
        if not _close(_ok(run, "geod.mercator_lat", [y]), lat, 4 * U, 4e-14):
            out.append(f"mercator y/lat round trip {lat}: {_ok(run, 'geod.mercator_lat', [y])}")
        if abs(_ok(run, "geod.mercator_y", [-lat]) + y) > 8 * U * abs(y) + 2e-9:
            out.append(f"mercator_y not odd at {lat}")
    top, bot = _ok(run, "geod.mercator_y", [85.05112878]), _ok(run, "geod.mercator_y", [-85.05112878])
    for lat in (85.06, 86, 89.9, 90, 1e3):
        if _ok(run, "geod.mercator_y", [lat]) != top or _ok(run, "geod.mercator_y", [-lat]) != bot:
            out.append(f"mercator clamp at {lat}")
    prev = -math.inf
    for lat in range(-85, 86, 5):
        y = _ok(run, "geod.mercator_y", [lat])
        if not y > prev:
            out.append(f"mercator_y not increasing at {lat}")
        prev = y
    return out


def prop_unit_inverses(run):
    """inverse pairs return the input (rel few ulps x their own conditioning): nmi, miles, feet, parsec,
    degree/metre along meridian and parallel, sphere measures and radii, parallax, distance modulus,
    photon energy/wavelength, flux/luminosity, magnitude difference/flux ratio."""
    rng, out = random.Random(2906), []
    pairs = [("geod.nautical_miles_to_m", "geod.m_to_nautical_miles"), ("geod.miles_to_km", "geod.km_to_miles"),
             ("geod.feet_to_m", "geod.m_to_feet"), ("astro.parsec_to_m", "astro.m_to_parsec"),
             ("geod.deg_lat_to_m", "geod.m_to_deg_lat"), ("astro.parallax_arcsec", "astro.parallax_distance_pc"),
             ("astro.photon_energy_wavelength", "astro.wavelength_from_photon_energy"),
             ("geod.sphere_circumference", "geod.radius_from_circumference"), ("geod.sphere_area", "geod.radius_from_area"),
             ("geod.sphere_volume", "geod.radius_from_volume")]
    for _ in range(15):
        x = 10 ** rng.uniform(-6, 8)
        for fw, bw in pairs:
            y = _ok(run, bw, [_ok(run, fw, [x])])
            if not _close(y, x, 8 * U):
                out.append(f"{bw}({fw}({x})) = {y}")
        lat = rng.uniform(-80, 80)
        if not _close(_ok(run, "geod.m_to_deg_lon", [_ok(run, "geod.deg_lon_to_m", [x, lat]), lat]), x, 8 * U):
            out.append(f"lon degree/metre round trip at {lat}")
        d = 10 ** rng.uniform(-2, 9)
        mu = _ok(run, "astro.distance_modulus", [d])
        if not _close(_ok(run, "astro.distance_pc_from_modulus", [mu]), d, 4 * U * (1 + abs(mu))):
            out.append(f"distance modulus round trip {d}")
        lum, dist = 10 ** rng.uniform(20, 30), 10 ** rng.uniform(9, 18)
        if not _close(_ok(run, "astro.luminosity_from_flux", [_ok(run, "astro.luminosity_flux", [lum, dist]), dist]), lum, 8 * U):
            out.append(f"flux/luminosity round trip {lum}, {dist}")
        m1, m2 = rng.uniform(-5, 20), rng.uniform(-5, 20)
        diff = _ok(run, "astro.flux_magnitude_diff", [_ok(run, "astro.magnitude_flux_ratio", [m1, m2]), 1])
        if not _close(diff, m1 - m2, 0, 16 * U * (abs(m1) + abs(m2))):
            out.append(f"magnitude round trip {m1}, {m2}: {diff}")
    return out


def prop_kepler_consistency(run):
    """Kepler's third law: T^2 G M = 4 pi^2 r^3; kepler_period(M, r) = orbital_period(M, r); v T = 2 pi r;
    v_esc = sqrt(2) v_circ; g r = v^2; F/m = g; v_esc(M, r_s) = c; Hohmann time for r1 = r2 is half the
    circular period; dv1(mu, r1, r2) = -dv2(mu, r2, r1); dv1 + dv2 > 0 outward; sphere_density x volume = M."""
    rng, out = random.Random(2907), []
    for _ in range(25):
        m, r = 10 ** rng.uniform(15, 31), 10 ** rng.uniform(5, 12)
        t = _ok(run, "astro.orbital_period", [m, r])
        if _ok(run, "astro.kepler_period", [m, r]) != t:
            out.append(f"kepler_period(M, r) != orbital_period(M, r) for {m}, {r}")
        if not _close(t * t * 6.67430e-11 * m, 4 * math.pi ** 2 * r ** 3, 1e-14):
            out.append(f"T^2 GM != 4 pi^2 r^3 for {m}, {r}")
        v = _ok(run, "astro.orbital_velocity", [m, r])
        if not _close(v * t, 2 * math.pi * r, 1e-14):
            out.append("v T != 2 pi r")
        if not _close(_ok(run, "astro.escape_velocity", [m, r]), math.sqrt(2) * v, 1e-15):
            out.append("v_esc != sqrt(2) v")
        g = _ok(run, "astro.surface_gravity", [m, r])
        if not _close(g * r, v * v, 1e-14):
            out.append("g r != v^2")
        mass = rng.uniform(1, 1e4)
        if not _close(_ok(run, "astro.gravitational_force", [m, mass, r]) / mass, g, 1e-15):
            out.append("F/m != g")
        rs = _ok(run, "astro.schwarzschild_radius", [m])
        if not _close(_ok(run, "astro.escape_velocity", [m, rs]), 299792458.0, 1e-15):
            out.append("escape velocity at r_s != c")
        mu = 6.67430e-11 * m
        if not _close(2 * _ok(run, "astro.hohmann_transfer_time", [mu, r, r]), t, 1e-14):
            out.append("Hohmann time(r, r) != T/2")
        r2 = r * 10 ** rng.uniform(-1.5, 1.5)
        a1, a2 = _ok(run, "astro.hohmann_delta_v1", [mu, r, r2]), _ok(run, "astro.hohmann_delta_v2", [mu, r2, r])
        vmax = math.sqrt(2 * mu / min(r, r2))
        if abs(a1 + a2) > 8 * U * vmax:
            out.append(f"dv1(r1, r2) != -dv2(r2, r1): {a1}, {a2}")
        if (r2 > r) != (a1 + _ok(run, "astro.hohmann_delta_v2", [mu, r, r2]) > 0):
            out.append("total Hohmann dv sign")
        rho = _ok(run, "astro.sphere_density", [m, r])
        if not _close(rho * _ok(run, "geod.sphere_volume", [r]), m, 1e-14):
            out.append("density x volume != M")
    return out


def prop_geodesy_misc(run):
    """normal gravity even in latitude and increasing pole-ward; gravity_altitude linear in h with slope
    -3.086e-6; geocentric radius between b and a, even, decreasing pole-ward; clamp_lat in [-90, 90]."""
    rng, out = random.Random(2908), []
    prev_g, prev_r = 0.0, math.inf
    for lat in range(0, 91, 3):
        g = _ok(run, "geod.gravity_latitude", [lat])
        if not _close(g, _ok(run, "geod.gravity_latitude", [-lat]), 4 * U) or not g > prev_g:
            out.append(f"gravity not even / increasing at {lat}")
        rr = _ok(run, "geod.geocentric_radius", [lat])
        if not 6356752.3 <= rr <= 6378137.0 or not rr < prev_r or not _close(rr, _ok(run, "geod.geocentric_radius", [-lat]), 2 * U):
            out.append(f"geocentric radius at {lat}: {rr}")
        prev_g, prev_r = g, rr
    for _ in range(20):
        lat, h = rng.uniform(-90, 90), rng.uniform(-500, 1e5)
        g0, gh = _ok(run, "geod.gravity_latitude", [lat]), _ok(run, "geod.gravity_altitude", [lat, h])
        if not _close(gh, g0 - 3.086e-6 * h, 0, 4 * U * 10):
            out.append(f"free-air correction at {lat}, {h}")
        x = rng.uniform(-1e3, 1e3)
        c = _ok(run, "geod.clamp_lat", [x])
        if c != min(max(x, -90.0), 90.0):
            out.append(f"clamp_lat({x}) = {c}")
    return out


PROPERTIES = [prop_antipode, prop_destination_round_trip, prop_great_circle_laws, prop_dms_round_trip,
              prop_mercator_inverses, prop_unit_inverses, prop_kepler_consistency, prop_geodesy_misc]

# ===========================================================================
# KNOWN_DEFECTS: (op, args, (kind, engine value), correct value, explanation)
# A correct value of ("err", code) means the engine should have refused.
# Not run by verify_themes.py.
# ===========================================================================
DOMAIN_ERR = ("err", "DOMAIN")


def _cen(*a):
    return f(central(*[M(x) for x in a]))


# Found by this file, fixed in v2.9 and now checked by verify/themes/waves_geodesy_fixes.py.
# Kept as the record.
FIXED_IN_V2_9 = [
    # --- DMS sign (the roadmap's geod.deg_to_dms sign item) ----------------------------------------
    ("geod.deg_to_dms", [-0.5], ("ok", [-0.0, 30.0, 0.0]), [0.0, -30.0, 0.0],
     "geodesy.rs deg_to_dms: the sign is put on the degrees element only, sign*d with d = floor(|x|) = 0 gives "
     "-0.0, so for -1 < x < 0 the sign survives only as a negative zero: -0.0 < 0 is false in every language, "
     "many JSON writers print it as 0, and the engine's own inverse drops it (next entry). Same for "
     "[-0.0001] -> [-0.0, 0.0, 0.36]. Fix: carry the sign on the first non-zero component ([0, -30, 0] and "
     "[0, 0, -0.36]; dms_to_deg already reads those back correctly) or return the sign separately."),
    ("geod.dms_to_deg", [-0.0, 30, 0], ("ok", 0.5), -0.5,
     "geodesy.rs dms_to_deg: sign = if d < 0.0, which is false for -0.0, so the output of deg_to_dms([-0.5]) "
     "converts back to +0.5: the dms round trip loses the sign for every angle in (-1, 0). Fix: "
     "d.is_sign_negative() (with the deg_to_dms fix above, either suffices)."),
    ("geod.dms_to_deg", [-1, -30, 0], ("ok", -0.5), DOMAIN_ERR,
     "geodesy.rs dms_to_deg: negative minutes/seconds are not validated and are added to |d| before the sign "
     "is applied, so a mixed-sign triple gives -(1 - 0.5) = -0.5; the reading 'every component negative' "
     "would give -1.5. Either is defensible, silently returning -0.5 is not: refuse a negative m or s unless "
     "every preceding component is zero (which keeps [0, -30, 0] -> -0.5 working)."),
    # --- longitude normalisation: x + 180 before rem_euclid -------------------------------------------
    ("geod.normalize_lon", [-180.00000000000003], ("ok", 180.0), float(norm_lon(Fr(-180.00000000000003))),
     "geodesy.rs norm_lon: (x + 180).rem_euclid(360) - 180; x + 180 = -2.8e-14 and rem_euclid returns "
     "-2.8e-14 + 360, which rounds to 360.0, so the result 180.0 is outside the documented half-open range "
     "[-180, 180) (180 itself maps to -180). Correct 179.99999999999997."),
    ("geod.normalize_lon", [0.1], ("ok", 0.09999999999999432), 0.1,
     "norm_lon: a longitude already in range is not returned unchanged: 0.1 + 180 is rounded to the ulp of 180 "
     "(2.8e-14), so the result has an absolute error up to 1.4e-14 deg (rel 5.7e-14 here, [-33.3] -> "
     "-33.30000000000001). Fix: r = x % 360 (exact in IEEE), then r - 360 if r >= 180, r + 360 if r < -180 "
     "(exact by Sterbenz)."),
    ("geod.normalize_lon", [1e-20], ("ok", 0.0), 1e-20,
     "norm_lon: same rounding, 1e-20 + 180 == 180, a tiny longitude becomes 0 (relative error 1)."),
    ("geod.normalize_lon", [2.0 ** 60], ("ok", -148.0), float(norm_lon(Fr(2 ** 60))),
     "norm_lon: for |x| >= 2^54 the + 180 is absorbed by rounding (ulp of 2^60 is 256), so the result is off by "
     "180 deg (the antipodal meridian): -148 instead of 136. Physically meaningless input, but the exact "
     "x % 360 form has no such limit."),
    ("geod.antipode_lon", [179.99999999999997], ("ok", 0.0), float(norm_lon(Fr(179.99999999999997) + 180)),
     "geodesy.rs antipode_lon = norm_lon(x + 180): two roundings at the scale of 180-360 before the modulo, so "
     "results near 0 lose their relative precision (true -2.8e-14 deg, the double just west of the antipodal "
     "meridian, becomes 0.0). Fix: as normalize_lon, from x - 180 or x + 180 chosen to land in range exactly."),
    # --- great-circle and bearing precision -------------------------------------------------------------
    ("geod.central_angle", [0, 0, 0, 179.9999999], ("ok", 3.141592653589793), _cen(0, 0, 0, 179.9999999),
     "geodesy.rs hav: 2 asin(sqrt(h)) with h = 1 - 7.6e-19 rounded to 1.0, so the angle is pi instead of "
     "pi - 1.745e-9 (rel 5.6e-10; 11 mm on Earth). Haversine is ill conditioned near the antipode, as the "
     "spherical law of cosines is near 0. Also [30, 0, -30.000001, 180] -> pi (true pi - 1.75e-8, rel 5.6e-9). "
     "Fix: atan2(sqrt(h), sqrt(1 - h)) with 1 - h formed as cos^2 terms, or the Vincenty atan2 form "
     "(used for the references here), accurate at every separation."),
    ("geod.great_circle_distance", [0, 0, 0, 179.9999999], ("ok", 20015114.442035925),
     f(R * central(M(0), M(0), M(0), M(179.9999999))), "same haversine cause: 20015114.442 m instead of 20015114.431 m."),
    ("geod.equirect_distance", [0, 179, 0, -179], ("ok", 39807838.72360478), f(equirect(M(0), M(179), M(0), M(181))),
     "geodesy.rs equirect_distance uses rad(lon2 - lon1) without wrapping the difference into [-180, 180]: two "
     "points 2 deg apart across the antimeridian are reported 39808 km apart instead of 222.4 km (the haversine "
     "ops are immune by periodicity). Fix: normalise lon2 - lon1 first."),
    ("geod.initial_bearing", [0, 0, 1, 1e-9], ("ok", 5.728998075937852e-08), bearing(M(0), M(0), M(1), M(1e-9)),
     "geodesy.rs initial_bearing: (deg + 360) % 360 is applied to positive bearings too, rounding them to the "
     "ulp of 360 (5.7e-14 deg): 5.72899616e-8 becomes 5.72899808e-8 (rel 3.3e-7). Absolutely negligible "
     "(6 nm), low severity. Fix: add 360 only when the angle is negative."),
    ("geod.destination_lat", [-89.99999, 10, 180, 1], ("ok", -89.99999914622636),
     f(destination(-89.99999, 10, 180, 1)[0]),
     "geodesy.rs destination_lat: asin(sin p1 cos d + cos p1 sin d cos b) is evaluated where its argument is "
     "within 1e-14 of -1; asin's infinite slope there turns the rounding of the argument into an error of "
     "1.5e-7 deg (17 mm, rel 1.7e-9) for a 1 m step near the pole. [0, 0, 0, 10007550] -> rel 3.1e-11. "
     "Fix: atan2(z, hypot(x, y)) of the destination's Cartesian vector."),
    # --- Mercator near the equator ---------------------------------------------------------------------
    ("geod.mercator_y", [0], ("ok", -7.073240659849489e-10), 0.0,
     "geodesy.rs mercator_y: R ln(tan(pi/4 + phi/2)): tan(FRAC_PI_4) rounds to 1 - 2^-53, so the equator maps "
     "to y = -7.1e-10 m instead of 0 (and the sign of y is wrong for tiny positive latitudes)."),
    ("geod.mercator_y", [1e-10], ("ok", 1.1119134317273695e-05), f(merc_y(1e-10)),
     "same cause: ln of 1 + tiny cancels; the absolute error is ~R ulp(1) (1.4e-9 m), relative 3.4e-5 here, "
     "2.2e-15 (10 ulps) at 1 deg, within a few ulps only above ~10 deg (CASES use |lat| >= 20). "
     "Fix: R asinh(tan phi) or R atanh(sin phi)."),
    ("geod.mercator_lat", [1], ("ok", 8.993203648231616e-06), f(deg(mp.atan(mp.sinh(M(1) / R)))),
     "geodesy.rs mercator_lat: 2 atan(exp(y/R)) - pi/2 cancels for small y: rel 1.2e-9 at y = 1 m, 1.8e-13 at "
     "y = 1000 m. Fix: deg(atan(sinh(y/R))) (the Gudermannian), exact at 0 and accurate everywhere."),
    # --- constants and interface --------------------------------------------------------------------
    ("geod.geocentric_radius", [90], ("ok", 6356752.314245), f(geocentric(90)),
     "geodesy.rs B = 6356752.314245 truncates WGS84 b = a (1 - f) = 6356752.3142451795 (NIMA TR8350.2) by "
     "1.8e-7 m (rel 2.8e-14, ~190 ulps). Low severity; fix: B = A * (1.0 - 1.0/298.257223563) or the full "
     "literal 6356752.314245179."),
    ("astro.stefan_boltzmann_luminosity", [6.957e8, 5772], ("ok", 3.8279909031525905e+26),
     f(4 * PI * M(6.957e8) ** 2 * SIGMA * M(5772) ** 4),
     "astronomy.rs SIGMA = 5.670374419e-8 truncates the exact SI 2019 value 5.670374419184429e-8 "
     "(rel -3.25e-11); thermo.* had the same truncation fixed in v2.8 (thermofluids_fixes.py). Low severity."),
    ("astro.kepler_period", [5.9722e24, 4.2164e7], ("ok", 1.7286521829768557e+39), f(orb_t(M(5.9722e24), M(4.2164e7))),
     "registry.rs declares astro.kepler_period(central_mass_kg, radius_m) (yk.spec shows the same, matching "
     "its twin astro.orbital_period), but astronomy.rs reads (a, M) = (args[0], args[1]) as its summary says. "
     "A caller following the advertised names gets 1.7e39 s for GEO instead of 86163 s. Fix one side; "
     "swapping the implementation would make it identical to orbital_period."),
    # --- intermediate overflow / underflow (finite true results) -----------------------------------
    ("astro.gravitational_force", [1e200, 1e200, 1e170], ("err", "NONFINITE"), f(G * M(1e200) ** 2 / M(1e170) ** 2),
     "astronomy.rs: G*m1*m2 overflows and r*r overflows (inf/inf); the force 6.67e49 N is finite. "
     "[1e-200, 1e-200, 1e-170] -> NONFINITE too (0/0, true 6.67e-71). Fix: G*(m1/r)*(m2/r)."),
    ("astro.escape_velocity", [1e-300, 1e300], ("ok", 0.0), f(mp.sqrt(2 * G * M(1e-300) / M(1e300))),
     "astronomy.rs: 2 G m / r underflows to 0 before the sqrt (true 1.16e-305). [1e300, 1e-300] -> NONFINITE "
     "(true 1.16e295). Fix: sqrt(2G) sqrt(m) / sqrt(r) or sqrt(2 G (m/r))."),
    ("astro.luminosity_flux", [1e300, 1e160], ("ok", 0.0), f(M(1e300) / (4 * PI * M(1e160) ** 2)),
     "astronomy.rs: 4 pi d d overflows to inf and L/inf = 0 is returned as a value (true 7.96e-22). "
     "Fix: (L/d)/d/(4 pi)."),
    ("astro.sphere_density", [1e300, 1e103], ("ok", 0.0), f(M(1e300) / (4 * PI * M(1e103) ** 3 / 3)),
     "astronomy.rs: r.powi(3) overflows, density 2.39e-10 returned as 0."),
    ("astro.equilibrium_temperature", [5772, 7e8, 1e160, 0.3], ("ok", 0.0),
     f(5772 * mp.sqrt(M(7e8) / (2 * M(1e160))) * mp.root(1 - M(0.3), 4)),
     "astronomy.rs: 4 d d overflows, the ratio under the fourth root becomes 0 (true 9.9e-73 K); "
     "[5772, 1e160, 1e160, 0.3] is NONFINITE (inf/inf) although T = 3733 K. Fix: Ts sqrt(Rs/(2d)) (1-A)^0.25."),
    ("astro.orbital_period", [1e300, 1e110], ("err", "NONFINITE"), f(orb_t(M(1e300), M(1e110))),
     "astronomy.rs: r.powi(3) overflows before dividing by G M (true 7.69e20 s). Same in astro.kepler_period "
     "[1e110, 1e300] and astro.hohmann_transfer_time [1e300, 1e110, 1e110] (a^3, true 3.14e15 s). "
     "Fix: r sqrt(r/(G M))."),
    ("astro.hohmann_delta_v1", [1, 1e308, 1e308], ("ok", 4.14213562373095e-155), 0.0,
     "astronomy.rs hohmann: a = (r1 + r2)/2 overflows to inf, 1/a = 0, so vt1 = sqrt(2 mu/r1) and the burn for "
     "r1 = r2 is 0.414 v1 instead of 0. Fix: a = r1/2 + r2/2."),
    ("astro.flux_magnitude_diff", [1e300, 1e-300], ("err", "NONFINITE"), -1500.0,
     "astronomy.rs: f1/f2 overflows (inf -> -inf); [1e-300, 1e300] underflows to 0 (log10 0). The magnitude "
     "difference +/-1500 is finite. Fix: -2.5 (log10 f1 - log10 f2)."),
    ("astro.rocket_delta_v", [3000, 1e300, 1e-300], ("err", "NONFINITE"), f(3000 * mp.log(M(1e300) / M(1e-300))),
     "astronomy.rs: m0/m1 overflows before ln (true 4.14e6 m/s). Fix: ln m0 - ln m1 when the ratio overflows."),
    ("geod.radius_from_volume", [1e308], ("err", "NONFINITE"), f(mp.cbrt(3 * M(1e308) / (4 * PI))),
     "geodesy.rs: V*3 overflows before /(4 pi) (true radius 2.88e102). Fix: V/(4 pi/3) or V*(3/(4 pi))."),
    ("geod.deg_lat_to_m", [1.5e303], ("err", "NONFINITE"), f(M(1.5e303) * PI * R / 180),
     "geodesy.rs: x*PI*R overflows before /180 (true 1.67e308). Meaningless angle; same order issue in "
     "deg_lon_to_m. Fix: x * (PI*R/180)."),
    ("geod.horizon_distance", [1e160], ("err", "NONFINITE"), f(mp.sqrt(2 * R * M(1e160) + M(1e160) ** 2)),
     "geodesy.rs: h*h overflows (true 1e160); same in horizon_distance_radius. Fix: sqrt(h) sqrt(2R + h)."),
    # --- ill-conditioned evaluation of well-conditioned quantities (low severity) -------------------
    ("astro.rocket_delta_v", [3000, 1000.0001, 1000], ("ok", 0.00029999998517516113),
     f(3000 * mp.log(M(1000.0001) / 1000)),
     "astronomy.rs: ln(m0/m1) with the ratio rounded to 1 ulp; near 1 the logarithm turns that into a relative "
     "error of 8.3e-10. Fix: ln_1p((m0 - m1)/m1) (m0 - m1 is exact by Sterbenz)."),
    ("astro.synodic_period", [1, 1.0000001], ("ok", 10000000.99336215), f(1 / abs(1 - 1 / M(1.0000001))),
     "astronomy.rs: 1/|1/P1 - 1/P2| subtracts two rounded reciprocals; for close periods the error is "
     "amplified by P/|P2 - P1| (rel 8e-11 here, 2.4e-12 for [365.25, 365.26]). Fix: P1 P2 / |P2 - P1| "
     "(the difference is exact by Sterbenz)."),
    ("astro.hohmann_delta_v1", [1, 1, 1e-6], ("ok", -0.9985857871447764), f(_hoh(M(1), M(1), M(1e-6))[0]),
     "astronomy.rs hohmann: vt1 = sqrt(mu (2/r1 - 1/a)) cancels when r2 << r1 (the bracket is ~2 r2/r1^2); "
     "error 4.3e-14 of v1 (~195 ulps of the largest term) at r2/r1 = 1e-6, 5.9e-13 at 1e-10. "
     "Fix: vt1 = sqrt(mu/r1) sqrt(2 r2/(r1 + r2))."),
]
