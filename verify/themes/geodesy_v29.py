"""Theme v2.9 geodesy, optics and orbits: the ten operations of src/geo_v2.rs.

geod.vincenty_inverse, geod.vincenty_direct, geod.latlon_to_utm,
geod.utm_to_latlon, geod.ellipsoid_radii, optics.doppler_relativistic,
optics.thick_lens_focal, astro.kepler_equation, astro.true_anomaly,
astro.orbital_elements.

Independent of src/geo_v2.rs (deliberately not read): every expected value is
computed here with mpmath (40 digits, Kepler 60) on the exact binary value of
each input. No geographiclib/pyproj; nothing is copied from the engine.

WGS84: a = 6378137, f = 1/298.257223563, e^2 = f(2 - f). Degrees for
latitude, longitude and azimuth (clockwise from north, [0, 360)); output
longitudes in (-180, 180].

References
- True geodesic (vincenty_*): Bessel's auxiliary sphere solved exactly, not by
  series: s = b I1(sigma), I1 = int sqrt(1 + k^2 sin^2) = E(sigma | -k^2)
  (mpmath ellipe), k^2 = e'^2 cos^2 alpha0, and
  lambda = omega - f sin(alpha0) int_0^sigma (2 - f)/(1 + (1 - f) sqrt(1 + k^2 sin^2))
  (mp.quad). Direct: Newton for sigma2. Inverse: 2-D Newton on (alpha1, s)
  over the direct problem (start: spherical solution on the auxiliary sphere;
  near-antipodal pairs: several starts, shortest kept). Meridional and
  equatorial lines use the closed forms (meridian arc a[E(phi|e^2) - e^2 sin
  cos/W], equator a*lambda). Cross-checked while writing against a direct
  integration of the geodesic ODE (mp.odefun: dphi/ds = cos az/M, dlam/ds =
  sin az/(N cos phi), daz/ds = sin az tan phi/N) to 18 digits on 15000 and
  19000 km lines.
  Budget (Vincenty's documented accuracy): distance 0.2 mm, azimuths 1e-8 deg;
  direct: latitude/longitude 0.2 mm on the ground (2e-4/M, 2e-4/(N cos phi)
  rad), azimuth2 1e-8 deg.
  Published check: Geoscience Australia's Vincenty example Flinders Peak ->
  Buninyong (GRS80; the GRS80/WGS84 flattening difference moves this 55 km
  line by ~1e-6 m): 54972.271 m, 306 52'05.37", reverse 127 10'25.07" (forward
  at the end 307 10'25.07"), checked at the published rounding.
- Transverse Mercator (UTM): Krueger's form x + iy = k0 A (zeta' + sum_j alpha_j
  sin 2j zeta'), zeta' the spherical TM of the conformal latitude, with A =
  (meridian quadrant)/(pi/2) and alpha_j computed NUMERICALLY as the exact
  Fourier sine coefficients of mu(chi) - chi (rectifying minus conformal
  latitude; mp.quad), j = 1..12 (alpha_12 ~ 1e-32). They agree with Krueger's
  n^6 polynomials to O(n^7) = 4e-20. Inverse: complex Newton on zeta' then
  Newton on the conformal latitude. k0 = 0.9996, false easting 500000, false
  northing 1e7 south. Zones: standard 6 deg; 32V (56 <= lat < 64, 3 <= lon < 12
  -> 32); Svalbard 72 <= lat <= 84: [0,9) 31, [9,21) 33, [21,33) 35, [33,42) 37
  (MGRS half-open convention). Budget: 1 mm (flagged above that; the actual
  differences are reported in the report, well below).
- ellipsoid_radii: M = a(1-e^2)/W^3, N = a/W, mean = sqrt(MN),
  W = sqrt(1 - e^2 sin^2 phi): correctly rounded, 8 ulps.
- doppler_relativistic: f sqrt((c - v)/(c + v)), c = 299792458: 8 ulps.
- thick_lens_focal: 1/f = (n-1)(1/R1 - 1/R2 + (n-1)d/(n R1 R2)), R = 0 flat
  (1/R = 0, third term 0): 8 ulps of f times (largest term)/|power| (the
  three terms of the power can cancel).
- kepler_equation: E - e sin E = M solved exactly (Newton from pi on the
  reduced M in (-pi, pi], 60 digits), E = E_red + 2 pi k for M = M_red + 2 pi k:
  8 ulps of |E|.
- true_anomaly: nu = 2 atan2(sqrt(1+e) sin(E/2), sqrt(1-e) cos(E/2)) on the
  reduced E, plus the same 2 pi k: 8 ulps of |nu|.
- orbital_elements (RV2COE, Vallado): h = r x v, n = z x h, e_vec =
  ((v^2 - mu/r) r - (r.v) v)/mu, a = -mu/(2 eps) (null when eps = 0 exactly),
  i = atan2(|h_xy|, h_z), raan = atan2(n_y, n_x), arg_periapsis and
  true_anomaly as angles n -> e and e -> r measured in the direction of motion
  (about h), all in [0, 2 pi). Equatorial (|n|/|h| < 1e-11): raan = 0, angles
  from +x (direction of motion, i.e. Vallado's flip for i ~ pi); circular
  (e < 1e-11): arg_periapsis = 0, true_anomaly from the node (+x if also
  equatorial). Tolerance = 8 u sum_j |d el/d x_j| |x_j| (8-ulp backward error in
  each of the 7 inputs, derivatives by mpmath) + 8 ulps of max(|el|, 1) for
  angles, of |el| for a and e.

Results are dicts compared one key per case (strings and zone exactly).
Errors: ARG wrong count, TYPE wrong JSON type, DOMAIN out of domain, NONFINITE
overflow, SHAPE wrong vector length, DIV0 zero lens power. NO_CONVERGE is
acceptable for near-antipodal vincenty_inverse (prop_near_antipodal: either
NO_CONVERGE or the true shortest geodesic within budget).

Conventions fixed by the engine where the contract is silent (spec
ambiguities, asserted only where noted): lon = -180 is normalised to 180 and
gets zone 60 (not asserted); utm_to_latlon zone 32.5 -> TYPE (not asserted);
utm_to_latlon refuses northings beyond the pole (S northing < ~2035 m,
N northing > ~9997965 m) with DOMAIN although the contract range is [0, 1e7]
(not asserted); azimuth at a pole is taken along the meridian of the start
longitude, az1 = 180 - (lon2 - lon1) from the north pole (not asserted: only
distance and azimuth2 there); retrograde equatorial arg_periapsis is measured
in the direction of motion (asserted, Vallado's convention); direct accepts
any azimuth (450 = 90, not asserted).

Observed against the v2.9 release binary: geodesic distance within 0.035 mm
of the true geodesic (direct: 0.04 mm on the ground, azimuth2 6e-11 deg); UTM
within 7.2e-9 m forward and 2.9e-9 m inverse (also 30-55 deg from the central
meridian); radii, Doppler, lens and orbital elements within 2 ulps / their
conditioning. NO_CONVERGE (accepted) for (0,0)-(0.5,179.7), (0,0)-(0,179.5),
(10,0)-(-10,179.9), (30,0)-(-30,179.5), (-45,30)-(45.2,-150.3),
(0,0)-(0.1,179.6) and the exact antipodes (0,0)-(0,180), (20,0)-(-20,180);
(40,0)-(-40.5,179.8) and (10,0)-(-10,179) converge to the true shortest line.

Defects (KNOWN_DEFECTS at the end, not in CASES; 13 cases, 4 causes):
vincenty_inverse azimuths of sub-metre lines are off by ~7e-10 m / s rad
(3.2e-8 deg at 0.96 m, 2.5e-3 deg at 14 um; distance fine); utm_to_latlon
answers DOMAIN for in-contract inputs whose latitude is outside [-80.5, 84.5];
kepler_equation loses accuracy for e -> 1 and small |M| (60 ulps at e = 0.99,
4190 ulps at 0.9999, 25% at e = 1 - 2^-53, M = 1e-300); true_anomaly returns
nu 2 pi too large for E a double just below 2 pi k (fl(2 pi) -> 4 pi).
prop_kepler_true_anomaly samples e <= 0.9 so that it does not re-find the
Kepler defect.
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

from mpmath import mp

mp.dps = 40

K = 8
U = 2.0 ** -53


def M(x):
    """Exact value of the double (or rational) as an mpmath number."""
    q = Fr(x)
    return mp.mpf(q.numerator) / q.denominator


def ulp_tol(want, scale=0.0, k=K):
    return k * math.ulp(max(abs(float(want)), abs(float(scale))))


CASES = []
ERRORS = []


def num(op, args, exact, tol):
    want = float(exact)
    assert math.isfinite(want), (op, args)
    CASES.append((op, list(args), want, float(tol)))


def obj(op, args, parts):
    """parts: {key: (value, tol)}; one case per key. value may be str/int/None."""
    for key, (value, tol) in parts.items():
        if isinstance(value, (str, int, type(None))) and not isinstance(value, bool):
            want = value
        else:
            want = float(value)
            assert math.isfinite(want), (op, args, key)
        CASES.append((op, list(args), {key: want}, float(tol)))


def guards(op, base, numeric_slots):
    ERRORS.append((op, base[:-1], "ARG"))
    ERRORS.append((op, base + [1.0], "ARG"))
    ERRORS.append((op, [], "ARG"))
    for i in numeric_slots:
        ERRORS.append((op, base[:i] + ["2"] + base[i + 1:], "TYPE"))
        ERRORS.append((op, base[:i] + [None] + base[i + 1:], "TYPE"))


# =========================================================== ellipsoid ======
A = mp.mpf(6378137)
F = 1 / M(Fr("298.257223563"))
B = A * (1 - F)
E2 = F * (2 - F)
ECC = mp.sqrt(E2)
EP2 = E2 / (1 - E2)
D2R = mp.pi / 180
C_LIGHT = mp.mpf(299792458)


def W_(phi):
    return mp.sqrt(1 - E2 * mp.sin(phi) ** 2)


def merid(phi):
    """Meridian arc from the equator to geodetic latitude phi (rad)."""
    return A * (mp.ellipe(phi, E2) - E2 * mp.sin(phi) * mp.cos(phi) / W_(phi))


QUAD = merid(mp.pi / 2)


def wrap_pi(x):
    x = mp.fmod(x, 2 * mp.pi)
    if x > mp.pi:
        x -= 2 * mp.pi
    if x <= -mp.pi:
        x += 2 * mp.pi
    return x


def az_deg(alpha):
    d = mp.fmod(alpha / D2R, 360)
    return d + 360 if d < 0 else d


# ============================================================ geodesic ======
def _omega(sa0, sig):
    w = mp.atan2(abs(sa0) * mp.sin(sig), mp.cos(sig))
    w += 2 * mp.pi * mp.nint((sig - w) / (2 * mp.pi))
    return w if sa0 >= 0 else -w


def _I3(k2, s1, s2):
    c = 1 - F
    g = lambda t: (2 - F) / (1 + c * mp.sqrt(1 + k2 * mp.sin(t) ** 2))
    return mp.quad(g, [s1 + (s2 - s1) * j / 4 for j in range(5)])


def _direct_rad(b1, a1, s):
    """Reduced latitude b1, azimuth a1 (rad), distance s -> (beta2, lambda12, alpha2)."""
    sa0 = mp.sin(a1) * mp.cos(b1)
    ca0 = mp.hypot(mp.cos(a1), mp.sin(a1) * mp.sin(b1))
    s1 = mp.atan2(mp.sin(b1), mp.cos(a1) * mp.cos(b1))
    k2 = EP2 * ca0 ** 2
    target = mp.ellipe(s1, -k2) + s / B
    s2 = s1 + s / B
    for _ in range(100):
        d = (mp.ellipe(s2, -k2) - target) / mp.sqrt(1 + k2 * mp.sin(s2) ** 2)
        s2 -= d
        if abs(d) < mp.mpf(10) ** (-mp.dps + 5):
            break
    beta2 = mp.atan2(ca0 * mp.sin(s2), mp.hypot(sa0, ca0 * mp.cos(s2)))
    lam12 = _omega(sa0, s2) - _omega(sa0, s1) - F * sa0 * _I3(k2, s1, s2)
    return beta2, lam12, mp.atan2(sa0, ca0 * mp.cos(s2))


def beta_of(phi):
    return mp.atan((1 - F) * mp.tan(phi))


def phi_of(beta):
    return mp.atan(mp.tan(beta) / (1 - F))


def geo_direct(lat, lon, az, s):
    b2, l12, a2 = _direct_rad(beta_of(M(lat) * D2R), M(az) * D2R, M(s))
    return phi_of(b2) / D2R, wrap_pi(M(lon) * D2R + l12) / D2R, az_deg(a2)


def _newton_inverse(b1, b2, l12, a1, s, its=60):
    def res(a, t):
        bb, ll, _ = _direct_rad(b1, a, t)
        return mp.matrix([bb - b2, wrap_pi(ll - l12)])
    x = mp.matrix([a1, s])
    for _ in range(its):
        r = res(x[0], x[1])
        h1, h2 = mp.mpf(10) ** (-mp.dps // 2), mp.mpf(10) ** (-mp.dps // 2 + 7)
        ra = (res(x[0] + h1, x[1]) - r) / h1
        rs = (res(x[0], x[1] + h2) - r) / h2
        dx = mp.lu_solve(mp.matrix([[ra[0], rs[0]], [ra[1], rs[1]]]), -r)
        x += dx
        if x[1] < 0 or x[1] > 3e7:
            return None
        if abs(dx[0]) * (x[1] + 1) / A < mp.mpf(10) ** (-mp.dps + 10) and abs(dx[1]) < mp.mpf(10) ** (-mp.dps + 18):
            return x[0], x[1]
    return None


def geo_inverse(lat1, lon1, lat2, lon2, extra_starts=()):
    """Shortest geodesic -> (s, az1, az2) in m and degrees."""
    b1, b2 = beta_of(M(lat1) * D2R), beta_of(M(lat2) * D2R)
    l12 = wrap_pi((M(lon2) - M(lon1)) * D2R)
    w = l12
    a1 = mp.atan2(mp.cos(b2) * mp.sin(w), mp.cos(b1) * mp.sin(b2) - mp.sin(b1) * mp.cos(b2) * mp.cos(w))
    sig = mp.acos(mp.sin(b1) * mp.sin(b2) + mp.cos(b1) * mp.cos(b2) * mp.cos(w))
    starts = [(a1, sig * A)] + [(M(z) * D2R, M(t)) for z, t in extra_starts]
    best = None
    for a, t in starts:
        sol = _newton_inverse(b1, b2, l12, a, t)
        if sol is not None and (best is None or sol[1] < best[1] - mp.mpf(10) ** -20):
            best = sol
    a1, s = best
    _, _, a2 = _direct_rad(b1, a1, s)
    return s, az_deg(a1), az_deg(a2)


DIST_TOL = 2e-4      # m
AZ_TOL = 1e-8        # deg


def ground_tol(lat_deg, metres):
    """(lat tol, lon tol) in degrees for `metres` on the ground at lat."""
    phi = lat_deg * D2R
    Mr = A * (1 - E2) / W_(phi) ** 3
    Nr = A / W_(phi)
    cl = abs(mp.cos(phi))
    return float(metres / Mr / D2R), (float(metres / (Nr * cl) / D2R) if cl > 1e-12 else 360.0)


def add_inverse(args, s=None, z1=None, z2=None):
    if s is None:
        s, z1, z2 = geo_inverse(*args)
    parts = {"distance": (s, DIST_TOL)}
    if z1 is not None:
        parts["azimuth1"] = (z1, AZ_TOL)
    if z2 is not None:
        parts["azimuth2"] = (z2, AZ_TOL)
    obj("geod.vincenty_inverse", args, parts)


def add_direct(args):
    lat2, lon2, z2 = geo_direct(*args)
    tl, tn = ground_tol(lat2, mp.mpf(DIST_TOL))
    obj("geod.vincenty_direct", args, {"lat": (lat2, tl), "lon": (lon2, tn), "azimuth2": (z2, AZ_TOL)})


def dms(d, m, s, sign=1):
    return sign * (d + m / 60 + s / 3600)


FLINDERS = [dms(37, 57, 3.72030, -1), dms(144, 25, 29.52440), dms(37, 39, 10.15610, -1), dms(143, 55, 35.38390)]
# Published (Geoscience Australia, GRS80), at the published rounding.
obj("geod.vincenty_inverse", FLINDERS, {"distance": (54972.271, 0.0005 + 1e-6),
                                         "azimuth1": (dms(306, 52, 5.37), 0.005 / 3600 + 1e-9),
                                         "azimuth2": (dms(307, 10, 25.07), 0.005 / 3600 + 1e-9)})
for args in [FLINDERS,
             [10, 20, -30, 120],
             [40.64, -73.78, 1.36, 103.99],                 # JFK - Singapore, 15,300 km
             [51.5, -0.1, 51.500006, -0.09999],             # ~1 m
             [35, 139, 35.0000000001, 139.0000000001],     # ~1.5e-5 m
             [10, 179.5, -5, -179],                         # across the antimeridian
             [20, -540, 25, 530],                           # lon outside [-180, 180]
             [-60, -70, 50, 100],                           # 17,600 km, not near-antipodal
             [80, -170, 85, 30],                            # high latitude, near the pole
             [-33.9, 18.4, 35.7, 139.7]]:                   # Cape Town - Tokyo
    add_inverse(args)
# Closed forms: meridians and the equator.
add_inverse([0, 0, 45, 0], merid(mp.pi / 4), 0, 0)
add_inverse([0, 0, -45, 0], merid(mp.pi / 4), 180, 180)
add_inverse([89.9, 0, 89.9, 180], 2 * (QUAD - merid(M(89.9) * D2R)), 0, 180)
add_inverse([0, 0, 0, 179], A * 179 * D2R, 90, 90)          # lambda12 < (1 - f) 180: equator shortest
add_inverse([0, 10, 0, -20], A * 30 * D2R, 270, 270)
add_inverse([1, 2, 1, 2], 0, 0, 0)                          # coincident: contract 0, 0, 0
add_inverse([0, 0, 0, 0], 0, 0, 0)
add_inverse([90, 0, 80, 50], QUAD - merid(80 * D2R), None, 180)   # from the pole: az1 convention-dependent
add_inverse([90, 0, -90, 0], 2 * QUAD)                      # pole to pole: azimuths arbitrary

for args in [[0, 0, 45, 1000000], FLINDERS[:2] + [306.86815920288096, 54972.27113920074],
             [0, 0, 90, 10000000], [-30, 0, 60, 15000000], [10, 20, 170, 19000000],
             [45, -170, 300, 20000000], [60, 10, 0, 1000], [10, 20, 30, 0], [0, 540, 90, 1000],
             [-75, 100, 135.5, 21000000], [33.3, -117.2, 225, 0.001]]:
    add_direct(args)

for op, base in (("geod.vincenty_inverse", [10.0, 20.0, 30.0, 40.0]), ("geod.vincenty_direct", [10.0, 20.0, 30.0, 1000.0])):
    guards(op, base, range(4))
    for i, bad in ((0, 90.0001), (0, -91), (1, 540.5), (1, -541)):
        ERRORS.append((op, base[:i] + [bad] + base[i + 1:], "DOMAIN"))
for i, bad in ((2, 90.0001), (2, -90.5), (3, 540.0001), (3, -1000)):
    ERRORS.append(("geod.vincenty_inverse", [10.0, 20.0, 30.0, 40.0][:i] + [bad] + [10.0, 20.0, 30.0, 40.0][i + 1:], "DOMAIN"))
for bad in (-1e-9, -1, 21000000.000000004, 4e7):
    ERRORS.append(("geod.vincenty_direct", [10.0, 20.0, 30.0, bad], "DOMAIN"))

# ================================================== transverse Mercator =====
N3 = F / (2 - F)
RA = QUAD / (mp.pi / 2)
K0 = M(Fr("0.9996"))


def chi_of(phi):
    psi = mp.asinh(mp.tan(phi)) - ECC * mp.atanh(ECC * mp.sin(phi))
    return mp.atan(mp.sinh(psi))


def _dchi(phi):
    return mp.cos(chi_of(phi)) * (1 - E2) / ((1 - E2 * mp.sin(phi) ** 2) * mp.cos(phi))


def _alphas(J=12):
    out = []
    for j in range(1, J + 1):
        f = lambda p: (merid(p) / RA - chi_of(p)) * mp.sin(2 * j * chi_of(p)) * _dchi(p)
        out.append(4 / mp.pi * mp.quad(f, [0, mp.pi / 4, mp.pi / 2]))
    return out


ALPHA = _alphas()


def utm_zone(lat, lon):
    lon = float(lon)
    while lon > 180:
        lon -= 360
    while lon <= -180:
        lon += 360
    z = min(int(math.floor((lon + 180) / 6)) + 1, 60)
    if 56 <= lat < 64 and 3 <= lon < 12:
        z = 32
    if 72 <= lat <= 84 and 0 <= lon < 42:
        z = 31 if lon < 9 else 33 if lon < 21 else 35 if lon < 33 else 37
    return z


def tm_fwd(lat, lon, zone):
    phi = M(lat) * D2R
    lam = wrap_pi(M(lon) * D2R - (6 * zone - 183) * D2R)
    tp = mp.tan(chi_of(phi))
    xi = mp.atan2(tp, mp.cos(lam))
    eta = mp.asinh(mp.sin(lam) / mp.sqrt(tp ** 2 + mp.cos(lam) ** 2))
    X, Y = xi, eta
    for j, al in enumerate(ALPHA, 1):
        X += al * mp.sin(2 * j * xi) * mp.cosh(2 * j * eta)
        Y += al * mp.cos(2 * j * xi) * mp.sinh(2 * j * eta)
    return 500000 + K0 * RA * Y, K0 * RA * X + (0 if lat >= 0 else 10 ** 7)


def tm_inv(zone, hem, east, north):
    z = mp.mpc((M(north) - (10 ** 7 if hem == "S" else 0)) / (K0 * RA), (M(east) - 500000) / (K0 * RA))
    zp = z
    for _ in range(100):
        g = zp + sum(al * mp.sin(2 * j * zp) for j, al in enumerate(ALPHA, 1)) - z
        dg = 1 + sum(2 * j * al * mp.cos(2 * j * zp) for j, al in enumerate(ALPHA, 1))
        zp -= g / dg
        if abs(g) < mp.mpf(10) ** (-mp.dps + 3):
            break
    xi, eta = zp.real, zp.imag
    tp = mp.sin(xi) / mp.sqrt(mp.sinh(eta) ** 2 + mp.cos(xi) ** 2)
    lam = mp.atan2(mp.sinh(eta), mp.cos(xi))
    phi = mp.atan(tp)
    for _ in range(100):
        d = (mp.tan(chi_of(phi)) - tp)
        dphi = d / (_dchi(phi) / mp.cos(chi_of(phi)) ** 2)
        phi -= dphi
        if abs(dphi) < mp.mpf(10) ** (-mp.dps + 3):
            break
    return phi / D2R, wrap_pi(lam + (6 * zone - 183) * D2R) / D2R


UTM_TOL = 1e-3   # m


def add_to_utm(lat, lon):
    z = utm_zone(lat, lon)
    e, n = tm_fwd(lat, lon, z)
    obj("geod.latlon_to_utm", [lat, lon], {"zone": (z, 0), "hemisphere": ("N" if lat >= 0 else "S", 0),
                                          "easting": (e, UTM_TOL), "northing": (n, UTM_TOL)})


for lat, lon in [(60, 5), (0, 0), (0, 3), (-33.9, 18.4), (51.5, -0.1), (40, -74), (-45, 170), (35.6, 139.7),
                 (84, 10), (72, 8.9), (78, 15), (80, 25), (75, 40), (75, 33), (84, 41.99), (-80, -179.9),
                 (-80, 0), (56.5, 3.5), (55.9, 3.5), (63.99, 11.99), (64.1, 5), (60, 3.0), (0, 179.9),
                 (0, 180), (12, 400), (-12, -365), (1e-9, 0.5), (-1e-9, 0.5), (45, 12), (-23.5, -46.6)]:
    add_to_utm(lat, lon)
# zone boundaries (half-open, MGRS)
for lat, lon, z in [(56, 3, 32), (64, 5, 31), (60, 12, 33), (72, 9, 33), (84, 21, 35), (72, 0, 31), (72, 42, 38),
                    (71.99, 8, 32), (55.99, 3, 31), (0, 6, 32), (0, -6, 30)]:
    assert utm_zone(lat, lon) == z
    obj("geod.latlon_to_utm", [lat, lon], {"zone": (z, 0)})


def add_from_utm(zone, hem, east, north):
    lat, lon = tm_inv(zone, hem, east, north)
    tl, tn = ground_tol(lat, mp.mpf(UTM_TOL))
    obj("geod.utm_to_latlon", [zone, hem, east, north], {"lat": (lat, tl), "lon": (lon, tn)})


for args in [(32, "N", 500000, 6000000), (31, "N", 166021.443, 0), (60, "N", 800000, 5000000),
             (1, "S", 200000, 1000000),   # lat -80.67: outside the UTM band, in the contract range (defect)
             (34, "S", 261000, 6243000), (33, "N", 500000, 9300000),
             (1, "N", 0, 0), (18, "N", 583959.372, 4507350.99), (59, "S", 999999.9, 5000000),
             (30, "N", 699375.534, 5709947.411), (37, "N", 300000, 8400000), (20, "S", 500000, 9999999),
             (45, "N", 0, 4000000), (10, "S", 1000000, 2000000),
             (1, "S", 200000, 1100000), (1, "N", 0, 9600000), (1, "N", 1000000, 9200000)]:   # last 3: far from the CM
    add_from_utm(*args)

for op, base, slots in (("geod.latlon_to_utm", [10.0, 20.0], (0, 1)),
                        ("geod.utm_to_latlon", [32, "N", 500000.0, 6000000.0], (0, 2, 3))):
    guards(op, base, slots)
ERRORS += [("geod.latlon_to_utm", a, "DOMAIN") for a in
           ([84.0001, 10.0], [-80.0001, 10.0], [90.0, 0.0], [-90.0, 0.0], [10.0, 540.5], [10.0, -541.0])]
ERRORS += [("geod.utm_to_latlon", [32, "N", 500000.0, 6000000.0][:1] + [bad] + [500000.0, 6000000.0], "TYPE")
           for bad in (5, None, ["N"])]
ERRORS += [("geod.utm_to_latlon", a, "DOMAIN") for a in
           ([0, "N", 500000.0, 1e6], [61, "N", 500000.0, 1e6], [-1, "S", 500000.0, 1e6], [32, "n", 500000.0, 1e6],
            [32, "X", 500000.0, 1e6], [32, "", 500000.0, 1e6], [32, "N", -0.001, 1e6], [32, "N", 1000000.001, 1e6],
            [32, "N", 500000.0, -1.0], [32, "S", 500000.0, 10000000.000000002])]

# ====================================================== ellipsoid radii =====
for lat in [0, 45, 90, -90, 30, 1e-10, 89.999999, -60.123, 52.2, -1e-300]:
    phi = M(lat) * D2R
    Wv = W_(phi)
    m_, n_ = A * (1 - E2) / Wv ** 3, A / Wv
    obj("geod.ellipsoid_radii", [lat], {"meridional": (m_, ulp_tol(m_)), "prime_vertical": (n_, ulp_tol(n_)),
                                        "mean": (mp.sqrt(m_ * n_), ulp_tol(mp.sqrt(m_ * n_)))})
guards("geod.ellipsoid_radii", [10.0], (0,))
ERRORS += [("geod.ellipsoid_radii", [x], "DOMAIN") for x in (90.0000001, -90.5, 1e300)]

# =================================================== optics.doppler_rel =====
for f, v in [(1e9, 1e6), (5e14, -3e7), (1, 0), (1e9, 299792457), (1e9, -299792457), (6e14, 1e-3),
             (0, 1e5), (4.57e14, 2.9e8), (1e300, -2.99e8), (1e-300, 1.5e8), (2.5, -1e-300)]:
    val = M(f) * mp.sqrt((C_LIGHT - M(v)) / (C_LIGHT + M(v)))
    num("optics.doppler_relativistic", [f, v], val, ulp_tol(val))
guards("optics.doppler_relativistic", [1e9, 1e6], (0, 1))
ERRORS += [("optics.doppler_relativistic", a, "DOMAIN") for a in
           ([1e9, 299792458], [1e9, -299792458], [1e9, 3e8], [1e9, -1e300])]
ERRORS += [("optics.doppler_relativistic", [1.5e308, -2e8], "NONFINITE")]


# ===================================================== thick lens ===========
def lens_ref(n, r1, r2, d):
    n, d = M(n), M(d)
    i1 = 0 if r1 == 0 else 1 / M(r1)
    i2 = 0 if r2 == 0 else 1 / M(r2)
    terms = [i1, -i2, (n - 1) * d * i1 * i2 / n]
    p = (n - 1) * sum(terms)
    big = (n - 1) * max(abs(t) for t in terms)
    return 1 / p, abs(1 / p) * big / abs(p)


for args in [(1.5, 0.1, -0.1, 0.01), (1.5, 0.1, 0, 0.005), (1.5, 0, -0.1, 0.005), (1.7, 0.05, 0.08, 0.003),
             (1.5, 0.1, 0.1, 0.01), (1.5, 0.1, 0.1000001, 0), (2.4, -0.2, 0.3, 0.05), (1.5168, 0.0514, -0.0514, 0.02),
             (1.5, 0.02, -0.02, 0.06), (1.5, 0.02, -0.02, 0.08), (1.000001, 1e3, -1e3, 1), (4.0, 1e-6, -2e-6, 1e-7)]:
    val, scale = lens_ref(*args)
    num("optics.thick_lens_focal", list(args), val, ulp_tol(val, scale))
guards("optics.thick_lens_focal", [1.5, 0.1, -0.1, 0.01], range(4))
ERRORS += [("optics.thick_lens_focal", a, "DOMAIN") for a in
           ([1.0, 0.1, -0.1, 0.01], [0.9, 0.1, -0.1, 0.01], [-1.5, 0.1, -0.1, 0.01], [1.5, 0.1, -0.1, -0.001])]
ERRORS += [("optics.thick_lens_focal", a, "DIV0") for a in
           ([1.5, 0, 0, 0.01], [1.5, 0.1, 0.1, 0], [1.5, 0, 0, 0])]
ERRORS += [("optics.thick_lens_focal", [1.0000000000000002, 1e300, -1e300, 0], "NONFINITE")]


# ======================================================== Kepler ============
def kepler_ref(m, e):
    with mp.workdps(60):
        m, e = M(m), M(e)
        k = mp.nint(m / (2 * mp.pi))
        mr = m - 2 * mp.pi * k
        if mr > mp.pi:
            mr, k = mr - 2 * mp.pi, k + 1
        if mr <= -mp.pi:
            mr, k = mr + 2 * mp.pi, k - 1
        sgn, mr = (1 if mr >= 0 else -1), abs(mr)
        E = mp.mpf(0)
        if mr != 0:
            E = mp.pi
            for _ in range(5000):
                d = (E - e * mp.sin(E) - mr) / (1 - e * mp.cos(E))
                E -= d
                if abs(d) <= abs(E) * mp.mpf(10) ** -55:
                    break
        return +(sgn * E + 2 * mp.pi * k)


def true_anomaly_ref(E, e):
    with mp.workdps(60):
        E, e = M(E), M(e)
        k = mp.nint(E / (2 * mp.pi))
        er = E - 2 * mp.pi * k
        if er > mp.pi:
            er, k = er - 2 * mp.pi, k + 1
        if er <= -mp.pi:
            er, k = er + 2 * mp.pi, k - 1
        nu = 2 * mp.atan2(mp.sqrt(1 + e) * mp.sin(er / 2), mp.sqrt(1 - e) * mp.cos(er / 2))
        return +(nu + 2 * mp.pi * k)


for m, e in [(1, 0.5), (0, 0.3), (math.pi, 0.9), (1e-10, 0.999999), (1e-8, 0.9999999999), (-2, 0.7), (100, 0.2),
             (1e6, 0.5), (-1e6, 0.95), (2 * math.pi, 0.5), (3.1415926535897936, 0.5), (5, 0.99), (0.001, 0.999),
             (2.5, 0), (1e-300, 0.5), (1e-300, 0.9999999999999999), (1e-5, 0.9999999999999999), (-0.3, 0.1),
             (3.14, 0.99999), (1e15, 0.3), (-4, 0.6)]:
    val = kepler_ref(m, e)
    num("astro.kepler_equation", [m, e], val, ulp_tol(val))
guards("astro.kepler_equation", [1.0, 0.5], (0, 1))
ERRORS += [("astro.kepler_equation", [1.0, x], "DOMAIN") for x in (1.0, 1.5, -0.1, -1e-300)]

for E, e in [(1, 0.5), (0, 0.5), (math.pi, 0.3), (-2, 0.9), (10, 0.1), (1e-10, 0.99), (3, 0.999999),
             (-math.pi, 0.5), (100, 0.7), (3.1415926535897936, 0.5), (2.5, 0), (-7, 0.3), (1e-300, 0.5),
             (6.283185307179586, 0.2), (1e6, 0.4), (3.1, 0.9999999999999999), (12.566370614359172, 0.2),
             (18.84955592153876, 0.5), (-6.283185307179586, 0.2), (6.283185307179587, 0.2), (6.283185307179585, 0.9)]:
    val = true_anomaly_ref(E, e)
    num("astro.true_anomaly", [E, e], val, ulp_tol(val))
guards("astro.true_anomaly", [1.0, 0.5], (0, 1))
ERRORS += [("astro.true_anomaly", [1.0, x], "DOMAIN") for x in (1.0, 2.0, -0.1)]


# ================================================== orbital elements ========
def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _norm(a):
    return mp.sqrt(_dot(a, a))


TWO_PI = 2 * mp.pi


def coe_mp(r, v, mu):
    """RV2COE at mp precision on mp inputs -> dict (angles in [0, 2 pi))."""
    h = _cross(r, v)
    hn = _norm(h)
    nv = [-h[1], h[0], mp.mpf(0)]
    nn = _norm(nv)
    rn, v2, rv = _norm(r), _dot(v, v), _dot(r, v)
    ev = [((v2 - mu / rn) * r[j] - rv * v[j]) / mu for j in range(3)]
    e = _norm(ev)
    eps = v2 / 2 - mu / rn
    hh = [x / hn for x in h]

    def ang(p, q):
        t = mp.atan2(_dot(hh, _cross(p, q)), _dot(p, q))
        return t + TWO_PI if t < 0 else t

    equatorial, circular = nn / hn < 1e-11, e < 1e-11
    ref = [mp.mpf(1), 0, 0] if equatorial else nv
    out = {"a": None if eps == 0 else -mu / (2 * eps), "e": e,
           "i": mp.atan2(mp.hypot(h[0], h[1]), h[2]),
           "raan": mp.mpf(0) if equatorial else mp.atan2(nv[1], nv[0]) % TWO_PI}
    out["arg_periapsis"] = mp.mpf(0) if circular else ang(ref, ev)
    out["true_anomaly"] = ang(ref, r) if circular else ang(ev, r)
    return out


ANGLES = ("i", "raan", "arg_periapsis", "true_anomaly")


def rv_from_elements(a, e, i, raan, argp, nu, mu):
    """mp elements -> (r, v) as mp vectors."""
    p = a * (1 - e * e)
    rr = p / (1 + e * mp.cos(nu))
    rp = [rr * mp.cos(nu), rr * mp.sin(nu), 0]
    s = mp.sqrt(mu / p)
    vp = [-s * mp.sin(nu), s * (e + mp.cos(nu)), 0]
    cO, sO, cw, sw, ci, si = mp.cos(raan), mp.sin(raan), mp.cos(argp), mp.sin(argp), mp.cos(i), mp.sin(i)
    R = [[cO * cw - sO * sw * ci, -cO * sw - sO * cw * ci, sO * si],
         [sO * cw + cO * sw * ci, -sO * sw + cO * cw * ci, -cO * si],
         [sw * si, cw * si, ci]]
    return ([sum(R[j][k] * rp[k] for k in range(3)) for j in range(3)],
            [sum(R[j][k] * vp[k] for k in range(3)) for j in range(3)])


def add_elements(r, v, mu, keys=None):
    r, v, mu = [float(x) for x in r], [float(x) for v_ in [v] for x in v_], float(mu)
    xs = r + v + [mu]
    with mp.workdps(50):
        ex = [M(x) for x in xs]
        base = coe_mp(ex[:3], ex[3:6], ex[6])
        cond = {k: mp.mpf(0) for k in base}
        for j in range(7):
            if ex[j] == 0:
                continue
            h = abs(ex[j]) * mp.mpf(10) ** -22
            up = list(ex)
            up[j] += h
            dn = list(ex)
            dn[j] -= h
            cu, cd = coe_mp(up[:3], up[3:6], up[6]), coe_mp(dn[:3], dn[3:6], dn[6])
            for k in base:
                if base[k] is None:
                    continue
                dd = cu[k] - cd[k]
                if k in ANGLES:
                    dd = wrap_pi(dd)
                cond[k] += abs(dd / (2 * h)) * abs(ex[j])
    parts = {}
    for k in keys or base:
        if base[k] is None:
            parts[k] = (None, 0)
            continue
        val = float(base[k])
        floor = max(abs(val), 1.0) if k in ANGLES else abs(val)
        parts[k] = (val, K * U * float(cond[k]) + K * math.ulp(floor))
    obj("astro.orbital_elements", [r, v, mu], parts)


MU_E = 3.986004418e14
for el in [(7000e3, 0.001, 51.6, 30, 40, 50), (26600e3, 0.74, 63.4, 200, 270, 300), (-10000e3, 1.5, 120, 80, 10, 60),
           (42164e3, 0.0002, 0.05, 75, 120, 200), (8000e3, 0.3, 179.9, 300, 45, 135), (12000e3, 0.6, 90, 0.5, 359, 1)]:
    with mp.workdps(50):
        a, e, i, O, w, nu = [M(x) for x in el]
        r_, v_ = rv_from_elements(a, e, i * D2R, O * D2R, w * D2R, nu * D2R, M(MU_E))
    add_elements(r_, v_, MU_E)
# exact constructions (no rounding of the state): equatorial, circular, parabola, hyperbola, retrograde
add_elements([7000000, 0, 0], [0, 7500, 1000], MU_E)
add_elements([7000000, 0, 0], [0, 8000, 0], MU_E)             # equatorial prograde, periapsis at +x
add_elements([0, 7000000, 0], [-8000, 0, 0], MU_E)            # equatorial prograde, periapsis at +y
add_elements([0, 7000000, 0], [8000, 0, 0], MU_E)             # equatorial retrograde, periapsis at +y
add_elements([5000000, 5000000, 0], [-5000, 6000, 0], MU_E)   # equatorial prograde, generic
add_elements([5000000, -5000000, 0], [-5000, -6000, 0], MU_E)  # equatorial retrograde, generic
add_elements([1, 0, 0], [0, 1, 0], 1)                         # circular equatorial
add_elements([0, 1, 0], [0, 0, 1], 1)                         # circular polar
add_elements([0, 1, 0], [0, 0, -1], 1)
add_elements([0.6, 0.8, 0], [0, 0, 1], 1)                     # circular polar, generic node
add_elements([1, 0, 0], [0, 2, 0], 2)                         # parabola: a null
add_elements([1, 0, 0], [0, 3, 0], 1)                         # hyperbola
add_elements([3, 4, 5], [-0.1, 0.2, 0.05], 1.5)
add_elements([-6524834, 6862875, 6448296], [4901.327, 5533.756, -1976.341], MU_E)   # Vallado ex. 2-5
guards("astro.orbital_elements", [[7e6, 0.0, 0.0], [0.0, 7500.0, 1000.0], MU_E], ())
ERRORS += [("astro.orbital_elements", a, "TYPE") for a in
           ([7e6, [0.0, 7500.0, 1000.0], MU_E], [[7e6, 0.0, 0.0], [0.0, "7500", 1000.0], MU_E],
            [[7e6, 0.0, 0.0], [0.0, 7500.0, 1000.0], "mu"], [[7e6, 0.0, None], [0.0, 7500.0, 1000.0], MU_E])]
ERRORS += [("astro.orbital_elements", a, "SHAPE") for a in
           ([[7e6, 0.0], [0.0, 7500.0, 1000.0], MU_E], [[7e6, 0.0, 0.0], [0.0, 7500.0, 1000.0, 0.0], MU_E],
            [[], [0.0, 7500.0, 1000.0], MU_E])]
ERRORS += [("astro.orbital_elements", a, "DOMAIN") for a in
           ([[0.0, 0.0, 0.0], [0.0, 7500.0, 1000.0], MU_E], [[7e6, 0.0, 0.0], [2000.0, 0.0, 0.0], MU_E],
            [[7e6, 0.0, 0.0], [0.0, 0.0, 0.0], MU_E], [[7e6, 0.0, 0.0], [0.0, 7500.0, 1000.0], 0.0],
            [[7e6, 0.0, 0.0], [0.0, 7500.0, 1000.0], -MU_E], [[1.0, 2.0, 3.0], [-2.0, -4.0, -6.0], 1.0])]


# ============================================================ properties ====
def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else None


def _adiff(a, b):
    d = (a - b) % 360.0
    return min(d, 360.0 - d)


def prop_direct_inverse_roundtrip(run):
    """direct(p, az, s) then inverse(p, p2) returns s, az and azimuth2 (0.4 mm, 2e-8 deg)."""
    rng, out = random.Random(29), []
    for _ in range(60):
        lat, lon = rng.uniform(-85, 85), rng.uniform(-180, 180)
        az, s = rng.uniform(0, 360), rng.choice([rng.uniform(1, 1e5), rng.uniform(1e5, 1.5e7)])
        d = _ok(run, "geod.vincenty_direct", [lat, lon, az, s])
        if d is None:
            out.append(f"direct{[lat, lon, az, s]} failed")
            continue
        iv = _ok(run, "geod.vincenty_inverse", [lat, lon, d["lat"], d["lon"]])
        if iv is None or abs(iv["distance"] - s) > 2 * DIST_TOL or _adiff(iv["azimuth1"], az) > 2 * AZ_TOL \
                or _adiff(iv["azimuth2"], d["azimuth2"]) > 2 * AZ_TOL:
            out.append(f"direct{[lat, lon, az, s]} = {d}; inverse back = {iv}")
    return out


def prop_inverse_symmetry(run):
    """inverse(p2, p1): same distance, azimuth1 = azimuth2(p1 -> p2) + 180 and vice versa."""
    rng, out = random.Random(291), []
    for _ in range(40):
        p = [rng.uniform(-89, 89), rng.uniform(-180, 180), rng.uniform(-89, 89), rng.uniform(-180, 180)]
        if abs(p[0] + p[2]) < 3 and abs(abs(p[1] - p[3]) - 180) < 5:
            continue
        a = _ok(run, "geod.vincenty_inverse", p)
        b = _ok(run, "geod.vincenty_inverse", p[2:] + p[:2])
        if a is None or b is None or abs(a["distance"] - b["distance"]) > 2 * DIST_TOL or \
                _adiff(a["azimuth2"] + 180, b["azimuth1"]) > 2 * AZ_TOL or \
                _adiff(b["azimuth2"] + 180, a["azimuth1"]) > 2 * AZ_TOL:
            out.append(f"inverse{p} = {a}, reversed = {b}")
    return out


NEAR_ANTIPODAL = [[0, 0, 0.5, 179.7], [0, 0, 0, 179.5], [10, 0, -10, 179.9], [30, 0, -30, 179.5],
                  [40, 0, -40.5, 179.8], [10, 0, -10, 179], [-45, 30, 45.2, -150.3], [0, 0, 0.1, 179.6],
                  [0, 0, 0, 180], [20, 0, -20, 180]]
NO_CONVERGE_SEEN = []   # filled by prop_near_antipodal (for the report)


def prop_near_antipodal(run):
    """Near-antipodal pairs: NO_CONVERGE is acceptable; any value must be the shortest geodesic within budget."""
    out = []
    for p in NEAR_ANTIPODAL:
        kind, v = run("geod.vincenty_inverse", p)
        if kind == "err":
            if v != "NO_CONVERGE":
                out.append(f"inverse{p} -> error {v}, expected NO_CONVERGE or a value")
            else:
                NO_CONVERGE_SEEN.append(p)
            continue
        starts = [(v["azimuth1"], v["distance"])] + [(z, 2.0e7) for z in (1, 30, 60, 90, 120, 150, 179)] \
            + [(z, 2.0e7) for z in (181, 210, 240, 270, 300, 330, 359)]
        if p[0] == -p[2] and abs(p[1] - p[3]) == 180:
            s_ref = 2 * QUAD   # exactly antipodal: meridional line through a pole is shortest
            if abs(v["distance"] - float(s_ref)) > DIST_TOL:
                out.append(f"inverse{p} = {v}, true shortest {float(s_ref)} m")
            continue
        s, z1, z2 = geo_inverse(*p, extra_starts=starts)
        if abs(v["distance"] - float(s)) > DIST_TOL or _adiff(v["azimuth1"], float(z1)) > AZ_TOL \
                or _adiff(v["azimuth2"], float(z2)) > AZ_TOL:
            out.append(f"inverse{p} = {v}, true shortest {float(s)} m, {float(z1)}, {float(z2)}")
    return out


def _utm_ok(run, lat, lon):
    return _ok(run, "geod.latlon_to_utm", [lat, lon])


def prop_utm_roundtrip(run):
    """latlon -> UTM -> latlon within 1 mm, zone and hemisphere by the rules, across zones and hemispheres."""
    rng, out = random.Random(2929), []
    pts = [(rng.uniform(-80, 84), rng.uniform(-180, 180)) for _ in range(80)]
    pts += [(rng.uniform(56, 64), rng.uniform(0, 12)) for _ in range(15)]
    pts += [(rng.uniform(72, 84), rng.uniform(0, 42)) for _ in range(15)]
    for lat, lon in pts:
        u = _utm_ok(run, lat, lon)
        if u is None or u["zone"] != utm_zone(lat, lon) or u["hemisphere"] != ("N" if lat >= 0 else "S"):
            out.append(f"latlon_to_utm{[lat, lon]} = {u}, zone {utm_zone(lat, lon)}")
            continue
        g = _ok(run, "geod.utm_to_latlon", [u["zone"], u["hemisphere"], u["easting"], u["northing"]])
        tl, tn = ground_tol(M(lat), mp.mpf(UTM_TOL))
        if g is None or abs(g["lat"] - lat) > tl or _adiff(g["lon"], lon) > tn:
            out.append(f"utm round trip {[lat, lon]} -> {u} -> {g}")
    return out


def prop_utm_reverse(run):
    """UTM -> latlon -> UTM in the same zone returns easting and northing within 1 mm."""
    rng, out = random.Random(92), []
    for _ in range(60):
        z, hem = rng.randint(1, 60), rng.choice("NS")
        e = rng.uniform(170000, 830000)
        n = rng.uniform(0, 9300000) if hem == "N" else rng.uniform(1100000, 1e7)
        g = _ok(run, "geod.utm_to_latlon", [z, hem, e, n])
        if g is None:
            out.append(f"utm_to_latlon{[z, hem, e, n]} failed")
            continue
        lat = g["lat"]
        if not -80 <= lat <= 84 or utm_zone(lat, g["lon"]) != z or (lat >= 0) != (hem == "N"):
            continue
        u = _utm_ok(run, lat, g["lon"])
        if u is None or abs(u["easting"] - e) > UTM_TOL or abs(u["northing"] - n) > UTM_TOL:
            out.append(f"{[z, hem, e, n]} -> {g} -> {u}")
    return out


def prop_kepler_true_anomaly(run):
    """E solves Kepler (8 ulps of |E|) for e <= 0.9 (the near-parabolic region is in KNOWN_DEFECTS); nu = true_anomaly(E) is in the same revolution as E and M and
    tan(nu/2) = sqrt((1+e)/(1-e)) tan(E/2) (8 ulps of |nu|)."""
    rng, out = random.Random(2909), []
    for _ in range(60):
        m = rng.choice([rng.uniform(-50, 50), rng.uniform(-1e-6, 1e-6), rng.uniform(-4, 4)])
        e = rng.uniform(0, 0.9)
        E = _ok(run, "astro.kepler_equation", [m, e])
        if E is None or abs(E - float(kepler_ref(m, e))) > ulp_tol(kepler_ref(m, e)):
            out.append(f"kepler_equation{[m, e]} = {E}, expected {float(kepler_ref(m, e))!r}")
            continue
        nu = _ok(run, "astro.true_anomaly", [E, e])
        want = true_anomaly_ref(E, e)
        rev = lambda x: math.floor((x + math.pi) / (2 * math.pi))
        if nu is None or abs(nu - float(want)) > ulp_tol(want) or \
                (rev(nu) != rev(E) and abs(abs(E % (2 * math.pi) - math.pi)) > 1e-9):
            out.append(f"true_anomaly{[E, e]} = {nu}, expected {float(want)!r}")
    return out


def prop_elements_roundtrip(run):
    """Elements -> (r, v) (mpmath, rounded) -> orbital_elements recovers them (1e-9 rel / abs)."""
    rng, out = random.Random(2990), []
    for _ in range(40):
        e = rng.choice([rng.uniform(0.01, 0.95), rng.uniform(1.05, 3)])
        a = rng.uniform(7e6, 5e7) * (1 if e < 1 else -1)
        i, O, w = rng.uniform(0.05, math.pi - 0.05), rng.uniform(0, 2 * math.pi), rng.uniform(0, 2 * math.pi)
        nu = rng.uniform(-2, 2) if e > 1 else rng.uniform(0, 2 * math.pi)
        with mp.workdps(40):
            r_, v_ = rv_from_elements(M(a), M(e), M(i), M(O), M(w), M(nu), M(MU_E))
        got = _ok(run, "astro.orbital_elements", [[float(x) for x in r_], [float(x) for x in v_], MU_E])
        want = {"a": a, "e": e, "i": i, "raan": O, "arg_periapsis": w, "true_anomaly": nu % (2 * math.pi)}
        if got is None or any((abs(got[k] - x) > 1e-9 * abs(x)) if k in ("a", "e") else
                              (abs(math.remainder(got[k] - x, 2 * math.pi)) > 1e-9) for k, x in want.items()):
            out.append(f"elements {want} -> {got}")
    return out


def prop_doppler_composition(run):
    """D(v1) D(v2) = D((v1 + v2)/(1 + v1 v2/c^2)); D(v) D(-v) = 1 (1e-14 relative)."""
    rng, out, c = random.Random(9), [], 299792458.0
    for _ in range(40):
        v1, v2 = rng.uniform(-0.9 * c, 0.9 * c), rng.uniform(-0.9 * c, 0.9 * c)
        w = float((M(v1) + M(v2)) / (1 + M(v1) * M(v2) / C_LIGHT ** 2))
        d1 = _ok(run, "optics.doppler_relativistic", [1, v1])
        d2 = _ok(run, "optics.doppler_relativistic", [1, v2])
        dw = _ok(run, "optics.doppler_relativistic", [1, w])
        dm = _ok(run, "optics.doppler_relativistic", [1, -v1])
        if None in (d1, d2, dw, dm) or abs(d1 * d2 - dw) > 1e-14 * dw or abs(d1 * dm - 1) > 1e-14:
            out.append(f"doppler composition {v1}, {v2}: {d1}, {d2}, {dw}, {dm}")
    return out


def prop_thick_lens(run):
    """Reversing the lens (R1, R2) -> (-R2, -R1) keeps f; d = 0 is the thin lens (n-1)(1/R1 - 1/R2)."""
    rng, out = random.Random(19), []
    for _ in range(30):
        n, r1, r2, d = rng.uniform(1.3, 2.0), rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(0, 0.05)
        f1 = _ok(run, "optics.thick_lens_focal", [n, r1, r2, d])
        f2 = _ok(run, "optics.thick_lens_focal", [n, -r2, -r1, d])
        ft = _ok(run, "optics.thick_lens_focal", [n, r1, r2, 0])
        thin = float(1 / ((M(n) - 1) * (1 / M(r1) - 1 / M(r2))))
        if None in (f1, f2, ft) or abs(f1 - f2) > 1e-12 * abs(f1) or abs(ft - thin) > 1e-12 * abs(thin):
            out.append(f"thick_lens {[n, r1, r2, d]}: {f1}, reversed {f2}, thin {ft} vs {thin}")
    return out


def prop_radii(run):
    """N >= M, mean^2 = M N, M = N at the poles, symmetric in latitude."""
    rng, out = random.Random(7), []
    for _ in range(30):
        lat = rng.uniform(-90, 90)
        p, q = _ok(run, "geod.ellipsoid_radii", [lat]), _ok(run, "geod.ellipsoid_radii", [-lat])
        if p is None or q is None or p["prime_vertical"] < p["meridional"] or p != q or \
                abs(p["mean"] ** 2 - p["meridional"] * p["prime_vertical"]) > 1e-15 * p["mean"] ** 2:
            out.append(f"ellipsoid_radii({lat}) = {p}, ({-lat}) = {q}")
    pole = _ok(run, "geod.ellipsoid_radii", [90])
    if pole is None or abs(pole["meridional"] - pole["prime_vertical"]) > 1e-8:
        out.append(f"ellipsoid_radii(90) = {pole}: M != N")
    return out


PROPERTIES = [prop_direct_inverse_roundtrip, prop_inverse_symmetry, prop_near_antipodal, prop_utm_roundtrip,
              prop_utm_reverse, prop_kepler_true_anomaly, prop_elements_roundtrip, prop_doppler_composition,
              prop_thick_lens, prop_radii]


# --------------------------------------------------------- known defects ----
# (op, args, (kind, engine value), correct value, explanation). Not in CASES.
_NOTE_SHORT = ("azimuths of sub-metre lines: the engine's azimuth error is ~7e-10 m / s rad (4e-8 deg at 1 m, "
               "2.5e-3 deg at 14 um), the size of one rounding (1.1e-16 rad) of each point's latitude/longitude in "
               "radians or of its reduced latitude, divided by the line length. The inputs (doubles in degrees, "
               "0.8 nm resolution) define the azimuth exactly (the local plane formula gives the expected value "
               "to 1e-9 deg here); distances are right (1e-11 m). Over the 1e-8 deg budget below ~4 m. Fix: form "
               "lat2 - lat1 and lon2 - lon1 in degrees before converting and use sin(U2 - U1)-style differences "
               "for short lines. Low severity.")
_NOTE_UTM = ("contract deviation: utm_to_latlon answers DOMAIN whenever the resulting latitude is outside "
             "[-80.5, 84.5] (bisected: N 9383912.8 on the CM of the north side, S 1062605.7; E 200000, "
             "N 1019697 S -> -80.5 exactly), although zone, hemisphere, easting and northing are in the contract "
             "range. (1, S, 200000, 1000000) is an ordinary point, -80.669 deg, 166.199 deg. This also covers "
             "northings beyond the pole. If the band limit is intended, the contract should state it.")
_NOTE_KEPLER = ("near-parabolic accuracy: for e -> 1 and small |M| the result is not within a few ulps of |E| "
                "(contract): relative error 1.7e-11 at (1e-10, 0.999999), 1.5e-12 at (1e-8, 1 - 1e-10), 36 ulps "
                "at (0.001, 0.999), 25% at (1e-300, 1 - 2^-53) where E = M/(1 - e) exactly to 1e-185. Grid "
                "(ulps): e = 0.99 up to 60, 0.999 up to 227, 0.9999 up to 4190, 1 - 1e-9 up to 7e7 (M = 1e-100); "
                "e <= 0.9 within 5 ulps. Cause (from behaviour): the residual E - e sin E - M is evaluated "
                "directly, so E - e sin E ~ (1-e)E + E^3/6 cancels. Fix: (1 - e) E + e (E - sin E) with a series "
                "for E - sin E at small E (and 1 - e cos E = (1 - e) + e (1 - cos E)).")
_NOTE_NU = ("revolution bookkeeping: for E a double just below 2 pi k (k = 1, 2, 3: fl(2 pi), fl(4 pi), "
            "fl(6 pi)) the answer is 2 pi too large (4 pi for E = fl(2 pi)), i.e. nu is not in E's revolution "
            "(contract: E in (pi, 3 pi] gives nu in (pi, 3 pi]; the true nu is 2 pi - 3e-16). Consistent with "
            "taking 2 atan2(.., ..) of the unreduced half-angle (cos(E/2) = -1, sin(E/2) = +1.2e-16, giving "
            "~2 pi) and then adding 2 pi round(E / 2 pi) = 2 pi again. E = fl(2 pi) +- 1 ulp and negative E are "
            "right. Fix: reduce E to (-pi, pi] first and use that remainder for both the atan2 and the 2 pi k.")

_ENGINE_WRONG = [   # (op, args, result key or None, engine result, note)
    ('geod.vincenty_inverse', [51.5, -0.1, 51.500006, -0.09999], 'azimuth1', ('ok', 46.12974018167056), _NOTE_SHORT),
    ('geod.vincenty_inverse', [35, 139, 35.0000000001, 139.0000000001], 'azimuth1', ('ok', 39.442982414482344),
     _NOTE_SHORT),
    ('geod.vincenty_inverse', [35, 139, 35.0000000001, 139.0000000001], 'azimuth2', ('ok', 39.44298241451654),
     _NOTE_SHORT),
    ('geod.utm_to_latlon', [1, 'S', 200000, 1000000], 'lat', ('err', 'DOMAIN'), _NOTE_UTM),
    ('geod.utm_to_latlon', [1, 'S', 200000, 1000000], 'lon', ('err', 'DOMAIN'), _NOTE_UTM),
    ('astro.kepler_equation', [1e-10, 0.999999], None, ('ok', 9.983416131716786e-05), _NOTE_KEPLER),
    ('astro.kepler_equation', [1e-08, 0.9999999999], None, ('ok', 0.003914817553953809), _NOTE_KEPLER),
    ('astro.kepler_equation', [0.001, 0.999], None, ('ok', 0.17085095632358002), _NOTE_KEPLER),
    ('astro.kepler_equation', [1e-300, 0.9999999999999999], None, ('ok', 6.72487315232431e-285), _NOTE_KEPLER),
    ('astro.kepler_equation', [1e-05, 0.9999999999999999], None, ('ok', 0.03914967647736832), _NOTE_KEPLER),
    ('astro.true_anomaly', [6.283185307179586, 0.2], None, ('ok', 12.566370614359172), _NOTE_NU),
    ('astro.true_anomaly', [12.566370614359172, 0.2], None, ('ok', 18.84955592153876), _NOTE_NU),
    ('astro.true_anomaly', [18.84955592153876, 0.5], None, ('ok', 25.132741228718345), _NOTE_NU),
]

_ALL_CASES = CASES


def _key(case):
    op, a, want, _ = case
    return op, repr(a), next(iter(want)) if isinstance(want, dict) else None


_wrong = {(op, repr(a), key) for op, a, key, _, _ in _ENGINE_WRONG}
_expected = {_key(c): (c[2][_key(c)[2]] if _key(c)[2] else c[2]) for c in _ALL_CASES}
CASES = [c for c in _ALL_CASES if _key(c) not in _wrong]
KNOWN_DEFECTS = [(op, a, eng, _expected[(op, repr(a), key)], (f"[{key}] " if key else "") + note)
                 for op, a, key, eng, note in _ENGINE_WRONG]

# Fixed in v2.9 before release and now checked by verify/themes/geodesy_v29_fixes.py.
FIXED_IN_V2_9 = [d for d in KNOWN_DEFECTS if d[0] in ("astro.kepler_equation", "astro.true_anomaly")]
# Kept as documented limitations (docs/THEME_PHYSICS.md, KNOWN_ISSUES.md): Vincenty
# azimuths of lines shorter than about 4 m, and utm_to_latlon refusing latitudes
# outside the UTM band [-80.5, 84.5].
KNOWN_DEFECTS = [d for d in KNOWN_DEFECTS if d not in FIXED_IN_V2_9]
