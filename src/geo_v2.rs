//! Theme v2.9 Waves, optics, astronomy and geodesy: WGS84 geodesics, UTM,
//! ellipsoid radii, relativistic Doppler, Kepler's equation and orbital
//! elements, thick lenses (`docs/THEME_PHYSICS.md`).
//!
//! Conventions, stated once:
//! - Geodesy on WGS84 (a = 6378137 m, f = 1/298.257223563); latitudes and
//!   longitudes in degrees, azimuths in degrees clockwise from north in
//!   [0, 360). Geodesics by Vincenty's formulae (inverse to about 0.1 mm;
//!   the inverse does not converge for nearly antipodal points, NO_CONVERGE).
//! - UTM: Krueger's series to sixth order in n (Karney 2011, nanometre
//!   accuracy within a zone), k0 = 0.9996, false easting 500 km, false
//!   northing 10,000 km in the south; latitudes -80 to 84; the Norway and
//!   Svalbard zone exceptions applied.
//! - Doppler for light: longitudinal relativistic, radial velocity positive
//!   when receding (f_obs = f sqrt((1 - b)/(1 + b))), the sign of
//!   `optics.doppler_light_approx`.
//! - Orbits: radians; elliptic orbits (0 <= e < 1) for Kepler's equation;
//!   orbital elements from a state vector in any consistent units with mu.
//! - Thick lens in air (lensmaker): radii positive when the centre of
//!   curvature is to the right of the surface (light from the left).

use serde_json::{json, Map, Value};
use std::f64::consts::{PI, TAU};

pub(crate) const A: f64 = 6_378_137.0;
pub(crate) const F: f64 = 1.0 / 298.257_223_563;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "geod.vincenty_inverse" => vincenty_inverse(args),
        "geod.vincenty_direct" => vincenty_direct(args),
        "geod.latlon_to_utm" => latlon_to_utm(args),
        "geod.utm_to_latlon" => utm_to_latlon(args),
        "geod.ellipsoid_radii" => ellipsoid_radii(args),
        "optics.doppler_relativistic" => doppler_relativistic(args),
        "optics.thick_lens_focal" => thick_lens(args),
        "astro.kepler_equation" => kepler_equation(args),
        "astro.true_anomaly" => true_anomaly(args),
        "astro.orbital_elements" => orbital_elements(args),
        _ => return None,
    };
    Some(result)
}

pub(crate) fn arity(args: &[Value], n: usize) -> Result<(), &'static str> {
    if args.len() == n { Ok(()) } else { Err("ARG") }
}

pub(crate) fn num(v: &Value) -> Result<f64, &'static str> {
    let x = v.as_f64().ok_or("TYPE")?;
    if x.is_finite() { Ok(x) } else { Err("NONFINITE") }
}

fn positive(v: &Value) -> Result<f64, &'static str> {
    let x = num(v)?;
    if x > 0.0 { Ok(x) } else { Err("DOMAIN") }
}

fn finite(x: f64) -> Result<f64, &'static str> {
    if x.is_finite() { Ok(x) } else { Err("NONFINITE") }
}

pub(crate) fn latitude(v: &Value) -> Result<f64, &'static str> {
    let x = num(v)?;
    if (-90.0..=90.0).contains(&x) { Ok(x) } else { Err("DOMAIN") }
}

pub(crate) fn longitude(v: &Value) -> Result<f64, &'static str> {
    let x = num(v)?;
    if (-540.0..=540.0).contains(&x) { Ok(x) } else { Err("DOMAIN") }
}

/// Degrees to (-180, 180].
pub(crate) fn wrap180(x: f64) -> f64 {
    let y = x.rem_euclid(360.0);
    if y > 180.0 { y - 360.0 } else { y }
}

fn azimuth_deg(rad: f64) -> f64 {
    let d = rad.to_degrees().rem_euclid(360.0);
    if d >= 360.0 { 0.0 } else { d }
}

pub(crate) fn object(pairs: &[(&str, Value)]) -> Value {
    let mut m = Map::new();
    for (k, v) in pairs {
        m.insert((*k).into(), v.clone());
    }
    Value::Object(m)
}

// ---------------------------------------------------------------- Vincenty

fn reduced(lat_deg: f64) -> (f64, f64) {
    // tan U = (1 - f) tan phi, as (sin U, cos U) without tan at the poles.
    let (s, c) = lat_deg.to_radians().sin_cos();
    let (y, x) = ((1.0 - F) * s, c);
    let h = y.hypot(x);
    (y / h, x / h)
}

fn ab_coefficients(cos2_alpha: f64) -> (f64, f64) {
    let b = A * (1.0 - F);
    let u2 = cos2_alpha * (A * A - b * b) / (b * b);
    let big_a = 1.0 + u2 / 16384.0 * (4096.0 + u2 * (-768.0 + u2 * (320.0 - 175.0 * u2)));
    let big_b = u2 / 1024.0 * (256.0 + u2 * (-128.0 + u2 * (74.0 - 47.0 * u2)));
    (big_a, big_b)
}

fn delta_sigma(big_b: f64, sin_s: f64, cos_s: f64, cos_2sm: f64) -> f64 {
    big_b * sin_s
        * (cos_2sm
            + big_b / 4.0
                * (cos_s * (-1.0 + 2.0 * cos_2sm * cos_2sm)
                    - big_b / 6.0 * cos_2sm * (-3.0 + 4.0 * sin_s * sin_s) * (-3.0 + 4.0 * cos_2sm * cos_2sm)))
}

/// {distance, azimuth1, azimuth2} between two points (Vincenty 1975).
fn vincenty_inverse(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 4)?;
    let (lat1, lon1, lat2, lon2) = (latitude(&args[0])?, longitude(&args[1])?, latitude(&args[2])?, longitude(&args[3])?);
    let l = wrap180(lon2 - lon1).to_radians();
    let (su1, cu1) = reduced(lat1);
    let (su2, cu2) = reduced(lat2);
    let mut lambda = l;
    let mut converged = false;
    let (mut sin_s, mut cos_s, mut sigma, mut cos2a, mut cos_2sm) = (0.0, 1.0, 0.0, 1.0, 1.0);
    for _ in 0..200 {
        let (sl, cl) = lambda.sin_cos();
        sin_s = (cu2 * sl).hypot(cu1 * su2 - su1 * cu2 * cl);
        if sin_s == 0.0 {
            return Ok(object(&[("distance", json!(0.0)), ("azimuth1", json!(0.0)), ("azimuth2", json!(0.0))]));
        }
        cos_s = su1 * su2 + cu1 * cu2 * cl;
        sigma = sin_s.atan2(cos_s);
        let sin_a = cu1 * cu2 * sl / sin_s;
        cos2a = 1.0 - sin_a * sin_a;
        cos_2sm = if cos2a != 0.0 { cos_s - 2.0 * su1 * su2 / cos2a } else { 0.0 };
        let c = F / 16.0 * cos2a * (4.0 + F * (4.0 - 3.0 * cos2a));
        let next = l + (1.0 - c) * F * sin_a
            * (sigma + c * sin_s * (cos_2sm + c * cos_s * (-1.0 + 2.0 * cos_2sm * cos_2sm)));
        let done = (next - lambda).abs() <= 1e-12;
        lambda = next;
        if lambda.abs() > PI + 1e-9 {
            break;
        }
        if done {
            converged = true;
            break;
        }
    }
    if !converged {
        return Err("NO_CONVERGE");
    }
    let (big_a, big_b) = ab_coefficients(cos2a);
    let s = A * (1.0 - F) * big_a * (sigma - delta_sigma(big_b, sin_s, cos_s, cos_2sm));
    let (sl, cl) = lambda.sin_cos();
    let a1 = (cu2 * sl).atan2(cu1 * su2 - su1 * cu2 * cl);
    let a2 = (cu1 * sl).atan2(-su1 * cu2 + cu1 * su2 * cl);
    Ok(object(&[
        ("distance", json!(finite(s)?)),
        ("azimuth1", json!(azimuth_deg(a1))),
        ("azimuth2", json!(azimuth_deg(a2))),
    ]))
}

/// {lat, lon, azimuth2} reached from a point along an azimuth for a distance.
fn vincenty_direct(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 4)?;
    let (lat1, lon1) = (latitude(&args[0])?, longitude(&args[1])?);
    let az1 = num(&args[2])?.to_radians();
    let s = num(&args[3])?;
    if s < 0.0 || s > 2.1e7 {
        return Err("DOMAIN"); // beyond half the meridian circumference Vincenty is not the shortest path
    }
    let (su1, cu1) = reduced(lat1);
    let (sa1, ca1) = az1.sin_cos();
    let sigma1 = su1.atan2(cu1 * ca1);
    let sin_a = cu1 * sa1;
    let cos2a = 1.0 - sin_a * sin_a;
    let (big_a, big_b) = ab_coefficients(cos2a);
    let b = A * (1.0 - F);
    let base = s / (b * big_a);
    let mut sigma = base;
    let (mut sin_s, mut cos_s, mut cos_2sm) = (0.0, 1.0, 1.0);
    for _ in 0..200 {
        cos_2sm = (2.0 * sigma1 + sigma).cos();
        let (s_, c_) = sigma.sin_cos();
        sin_s = s_;
        cos_s = c_;
        let next = base + delta_sigma(big_b, sin_s, cos_s, cos_2sm);
        let done = (next - sigma).abs() <= 1e-13;
        sigma = next;
        if done {
            break;
        }
    }
    let (s_, c_) = sigma.sin_cos();
    sin_s = s_;
    cos_s = c_;
    cos_2sm = (2.0 * sigma1 + sigma).cos();
    let x = su1 * sin_s - cu1 * cos_s * ca1;
    let lat2 = (su1 * cos_s + cu1 * sin_s * ca1).atan2((1.0 - F) * sin_a.hypot(x));
    let lambda = (sin_s * sa1).atan2(cu1 * cos_s - su1 * sin_s * ca1);
    let c = F / 16.0 * cos2a * (4.0 + F * (4.0 - 3.0 * cos2a));
    let l = lambda - (1.0 - c) * F * sin_a * (sigma + c * sin_s * (cos_2sm + c * cos_s * (-1.0 + 2.0 * cos_2sm * cos_2sm)));
    let a2 = sin_a.atan2(-x);
    Ok(object(&[
        ("lat", json!(lat2.to_degrees())),
        ("lon", json!(wrap180(lon1 + l.to_degrees()))),
        ("azimuth2", json!(azimuth_deg(a2))),
    ]))
}

// ---------------------------------------------------------------- UTM

const K0: f64 = 0.9996;

fn krueger() -> (f64, [f64; 6], [f64; 6]) {
    let n = F / (2.0 - F);
    let (n2, n3, n4, n5, n6) = (n * n, n * n * n, n.powi(4), n.powi(5), n.powi(6));
    let a_rect = A / (1.0 + n) * (1.0 + n2 / 4.0 + n4 / 64.0 + n6 / 256.0);
    let alpha = [
        n / 2.0 - 2.0 * n2 / 3.0 + 5.0 * n3 / 16.0 + 41.0 * n4 / 180.0 - 127.0 * n5 / 288.0 + 7891.0 * n6 / 37800.0,
        13.0 * n2 / 48.0 - 3.0 * n3 / 5.0 + 557.0 * n4 / 1440.0 + 281.0 * n5 / 630.0 - 1983433.0 * n6 / 1935360.0,
        61.0 * n3 / 240.0 - 103.0 * n4 / 140.0 + 15061.0 * n5 / 26880.0 + 167603.0 * n6 / 181440.0,
        49561.0 * n4 / 161280.0 - 179.0 * n5 / 168.0 + 6601661.0 * n6 / 7257600.0,
        34729.0 * n5 / 80640.0 - 3418889.0 * n6 / 1995840.0,
        212378941.0 * n6 / 319334400.0,
    ];
    let beta = [
        n / 2.0 - 2.0 * n2 / 3.0 + 37.0 * n3 / 96.0 - n4 / 360.0 - 81.0 * n5 / 512.0 + 96199.0 * n6 / 604800.0,
        n2 / 48.0 + n3 / 15.0 - 437.0 * n4 / 1440.0 + 46.0 * n5 / 105.0 - 1118711.0 * n6 / 3870720.0,
        17.0 * n3 / 480.0 - 37.0 * n4 / 840.0 - 209.0 * n5 / 4480.0 + 5569.0 * n6 / 90720.0,
        4397.0 * n4 / 161280.0 - 11.0 * n5 / 504.0 - 830251.0 * n6 / 7257600.0,
        4583.0 * n5 / 161280.0 - 108847.0 * n6 / 3991680.0,
        20648693.0 * n6 / 638668800.0,
    ];
    (a_rect, alpha, beta)
}

fn eccentricity() -> f64 {
    (F * (2.0 - F)).sqrt()
}

fn utm_zone(lat: f64, lon: f64) -> i64 {
    let lon = wrap180(lon);
    let mut zone = ((lon + 180.0) / 6.0).floor() as i64 + 1;
    if zone > 60 {
        zone = 60;
    }
    if (56.0..64.0).contains(&lat) && (3.0..12.0).contains(&lon) {
        zone = 32;
    }
    if (72.0..=84.0).contains(&lat) {
        zone = match lon {
            x if (0.0..9.0).contains(&x) => 31,
            x if (9.0..21.0).contains(&x) => 33,
            x if (21.0..33.0).contains(&x) => 35,
            x if (33.0..42.0).contains(&x) => 37,
            _ => zone,
        };
    }
    zone
}

/// (zone, easting, northing) of a WGS84 point between 80 S and 84 N.
pub(crate) fn utm_forward(lat: f64, lon: f64) -> (i64, f64, f64) {
    let zone = utm_zone(lat, lon);
    let lon0 = (6 * zone - 183) as f64;
    let dl = wrap180(lon - lon0).to_radians();
    let phi = lat.to_radians();
    let e = eccentricity();
    // conformal latitude: t = sinh(atanh(sin phi) - e atanh(e sin phi))
    let s = phi.sin();
    let t = (s.atanh() - e * (e * s).atanh()).sinh();
    let xi_p = t.atan2(dl.cos());
    let eta_p = (dl.sin() / t.hypot(1.0)).atanh();
    let (a_rect, alpha, _) = krueger();
    let (mut xi, mut eta) = (xi_p, eta_p);
    for (j, a) in alpha.iter().enumerate() {
        let k = 2.0 * (j + 1) as f64;
        xi += a * (k * xi_p).sin() * (k * eta_p).cosh();
        eta += a * (k * xi_p).cos() * (k * eta_p).sinh();
    }
    let easting = 500_000.0 + K0 * a_rect * eta;
    let mut northing = K0 * a_rect * xi;
    if lat < 0.0 {
        northing += 10_000_000.0;
    }
    (zone, easting, northing)
}

/// {zone, hemisphere, easting, northing} of a WGS84 point.
fn latlon_to_utm(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 2)?;
    let lat = latitude(&args[0])?;
    let lon = longitude(&args[1])?;
    if !(-80.0..=84.0).contains(&lat) {
        return Err("DOMAIN");
    }
    let (zone, easting, northing) = utm_forward(lat, lon);
    let hemisphere = if lat < 0.0 { "S" } else { "N" };
    Ok(object(&[
        ("zone", json!(zone)),
        ("hemisphere", json!(hemisphere)),
        ("easting", json!(easting)),
        ("northing", json!(northing)),
    ]))
}

/// (latitude, longitude) of a UTM coordinate, without limits.
pub(crate) fn utm_inverse(zone: i64, south: bool, easting: f64, northing: f64) -> (f64, f64) {
    let (a_rect, _, beta) = krueger();
    let xi = (northing - if south { 10_000_000.0 } else { 0.0 }) / (K0 * a_rect);
    let eta = (easting - 500_000.0) / (K0 * a_rect);
    let (mut xi_p, mut eta_p) = (xi, eta);
    for (j, b) in beta.iter().enumerate() {
        let k = 2.0 * (j + 1) as f64;
        xi_p -= b * (k * xi).sin() * (k * eta).cosh();
        eta_p -= b * (k * xi).cos() * (k * eta).sinh();
    }
    // conformal tau' = tan chi, then tau = tan phi by Newton (Karney 2011, eq. 19-21)
    let e = eccentricity();
    let tau_p = xi_p.sin() / eta_p.sinh().hypot(xi_p.cos());
    let e2m = 1.0 - e * e;
    let mut tau = tau_p / e2m;
    for _ in 0..10 {
        let sigma = (e * (e * tau / tau.hypot(1.0)).atanh()).sinh();
        let tp = tau * sigma.hypot(1.0) - sigma * tau.hypot(1.0);
        let d = (tau_p - tp) / tp.hypot(1.0) * (1.0 + e2m * tau * tau) / (e2m * tau.hypot(1.0));
        tau += d;
        if d.abs() <= 1e-15 * tau.abs().max(1.0) {
            break;
        }
    }
    let lat = tau.atan().to_degrees();
    let lon0 = (6 * zone - 183) as f64;
    let lon = wrap180(lon0 + eta_p.sinh().atan2(xi_p.cos()).to_degrees());
    (lat, lon)
}

/// {lat, lon} of a UTM coordinate (zone 1-60, hemisphere "N" or "S").
fn utm_to_latlon(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 4)?;
    let zone = args[0].as_i64().ok_or("TYPE")?;
    if !(1..=60).contains(&zone) {
        return Err("DOMAIN");
    }
    let south = match args[1].as_str().ok_or("TYPE")? {
        "N" => false,
        "S" => true,
        _ => return Err("DOMAIN"),
    };
    let easting = num(&args[2])?;
    let northing = num(&args[3])?;
    if !(0.0..=1_000_000.0).contains(&easting) || !(0.0..=10_000_000.0).contains(&northing) {
        return Err("DOMAIN");
    }
    let (lat, lon) = utm_inverse(zone, south, easting, northing);
    if !(-80.5..=84.5).contains(&lat) {
        return Err("DOMAIN");
    }
    Ok(object(&[("lat", json!(lat)), ("lon", json!(lon))]))
}

/// {meridional, prime_vertical, mean} radii of curvature at a latitude (m).
fn ellipsoid_radii(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 1)?;
    let phi = latitude(&args[0])?.to_radians();
    let e2 = F * (2.0 - F);
    let w2 = 1.0 - e2 * phi.sin() * phi.sin();
    let n = A / w2.sqrt();
    let m = A * (1.0 - e2) / (w2 * w2.sqrt());
    Ok(object(&[("meridional", json!(m)), ("prime_vertical", json!(n)), ("mean", json!((m * n).sqrt()))]))
}

// ---------------------------------------------------------------- Doppler, lens

const C: f64 = 299_792_458.0;

/// Observed frequency for a source receding at v (approaching if negative).
fn doppler_relativistic(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 2)?;
    let f = num(&args[0])?;
    let v = num(&args[1])?;
    if v.abs() >= C {
        return Err("DOMAIN");
    }
    Ok(json!(finite(f * ((C - v) / (C + v)).sqrt())?))
}

/// Focal length of a thick lens in air: 1/f = (n-1)(1/R1 - 1/R2 + (n-1) d/(n R1 R2)).
/// A flat surface is a radius of 0 (infinite).
fn thick_lens(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 4)?;
    let n = num(&args[0])?;
    let (r1, r2) = (num(&args[1])?, num(&args[2])?);
    let d = num(&args[3])?;
    if n <= 1.0 || d < 0.0 {
        return Err("DOMAIN");
    }
    let inv = |r: f64| if r == 0.0 { 0.0 } else { 1.0 / r };
    let power = (n - 1.0) * (inv(r1) - inv(r2) + (n - 1.0) * d * inv(r1) * inv(r2) / n);
    if power == 0.0 {
        return Err("DIV0"); // afocal
    }
    Ok(json!(finite(1.0 / power)?))
}

// ---------------------------------------------------------------- orbits

/// Eccentric anomaly E with E - e sin E = M (elliptic, 0 <= e < 1), in the
/// same revolution as M.
fn kepler_equation(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 2)?;
    let m = num(&args[0])?;
    let e = num(&args[1])?;
    if !(0.0..1.0).contains(&e) {
        return Err("DOMAIN");
    }
    let k = (m / TAU).round();
    let mr = m - k * TAU; // in [-pi, pi]
    // f(E) = E - e sin E - mr is increasing; the root lies in [mr - e, mr + e].
    let (mut lo, mut hi) = (mr - e, mr + e);
    let mut x = if e < 0.8 { mr + e * mr.sin() } else { mr.signum() * PI.min(mr.abs() + e) };
    x = x.clamp(lo, hi);
    // f(E) = (1 - e) E + e (E - sin E) - M with E - sin E by its series for
    // |E| < 1: the direct E - e sin E cancelled near e = 1 (4190 ulps at
    // e = 0.9999). 1 - e is exact for e >= 1/2.
    let e_minus_sin = |x: f64| {
        if x.abs() >= 1.0 {
            return x - x.sin();
        }
        let (x2, mut term, mut sum, mut k) = (x * x, x * x * x / 6.0, 0.0f64, 3.0f64);
        while term.abs() > f64::EPSILON * sum.abs() * 0.25 || sum == 0.0 {
            sum += term;
            term *= -x2 / ((k + 1.0) * (k + 2.0));
            k += 2.0;
            if term == 0.0 {
                break;
            }
        }
        sum
    };
    let q = 1.0 - e;
    for _ in 0..100 {
        let f = q * x + e * e_minus_sin(x) - mr;
        if f == 0.0 {
            break;
        }
        if f > 0.0 { hi = x } else { lo = x }
        let step = f / (q + 2.0 * e * (x / 2.0).sin().powi(2));
        let mut next = x - step;
        if !(next > lo && next < hi) {
            next = 0.5 * (lo + hi);
        }
        if (next - x).abs() <= 2.0 * f64::EPSILON * x.abs().max(f64::MIN_POSITIVE) {
            x = next;
            break;
        }
        x = next;
    }
    Ok(json!(finite(x + k * TAU)?))
}

/// True anomaly from the eccentric anomaly: 2 atan2(sqrt(1+e) sin(E/2), sqrt(1-e) cos(E/2)).
fn true_anomaly(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 2)?;
    let big_e = num(&args[0])?;
    let e = num(&args[1])?;
    if !(0.0..1.0).contains(&e) {
        return Err("DOMAIN");
    }
    // reduce E to [-pi, pi] first, then add back the same whole revolutions
    // (the unreduced form added 2 pi twice just below 2 pi k)
    let k = (big_e / TAU).round();
    let r = big_e - k * TAU;
    let (s, c) = (r / 2.0).sin_cos();
    let nu = 2.0 * ((1.0 + e).sqrt() * s).atan2((1.0 - e).sqrt() * c);
    Ok(json!(finite(nu + k * TAU)?))
}

fn vec3(v: &Value) -> Result<[f64; 3], &'static str> {
    let a = v.as_array().ok_or("TYPE")?;
    if a.len() != 3 {
        return Err("SHAPE");
    }
    Ok([num(&a[0])?, num(&a[1])?, num(&a[2])?])
}

fn cross(a: [f64; 3], b: [f64; 3]) -> [f64; 3] {
    [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
}

fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

fn norm(a: [f64; 3]) -> f64 {
    a[0].hypot(a[1]).hypot(a[2])
}

/// Classical elements {a, e, i, raan, arg_periapsis, true_anomaly} (radians)
/// from position r, velocity v and mu (Vallado, RV2COE). For an equatorial
/// orbit raan = 0 and the periapsis is measured from x; for a circular orbit
/// arg_periapsis = 0 and the anomaly is measured from the node (or from x).
fn orbital_elements(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 3)?;
    let r = vec3(&args[0])?;
    let v = vec3(&args[1])?;
    let mu = positive(&args[2])?;
    let rn = norm(r);
    if rn == 0.0 {
        return Err("DOMAIN");
    }
    let h = cross(r, v);
    let hn = norm(h);
    if hn == 0.0 {
        return Err("DOMAIN"); // radial trajectory: no orbital plane
    }
    let vn2 = dot(v, v);
    let rv = dot(r, v);
    let ev = [
        ((vn2 - mu / rn) * r[0] - rv * v[0]) / mu,
        ((vn2 - mu / rn) * r[1] - rv * v[1]) / mu,
        ((vn2 - mu / rn) * r[2] - rv * v[2]) / mu,
    ];
    let e = norm(ev);
    let energy = vn2 / 2.0 - mu / rn;
    let a = if energy == 0.0 { f64::INFINITY } else { -mu / (2.0 * energy) };
    let i = (h[0].hypot(h[1])).atan2(h[2]);
    let node = [-h[1], h[0], 0.0];
    let nn = norm(node);
    let tol = 1e-11;
    let angle = |p: [f64; 3], q: [f64; 3]| {
        // angle from p to q measured in the orbital plane (direction of h)
        let c = cross(p, q);
        dot(c, h).signum() * norm(c).atan2(dot(p, q)).abs()
    };
    let wrap = |x: f64| x.rem_euclid(TAU);
    let equatorial = nn <= tol * hn;
    let circular = e <= tol;
    let raan = if equatorial { 0.0 } else { wrap(node[1].atan2(node[0])) };
    let reference = if equatorial { [1.0, 0.0, 0.0] } else { node };
    let (argp, nu) = if circular {
        (0.0, wrap(angle(reference, r)))
    } else {
        (wrap(angle(reference, ev)), wrap(angle(ev, r)))
    };
    let mut m = Map::new();
    m.insert("a".into(), if a.is_finite() { json!(a) } else { Value::Null });
    m.insert("e".into(), json!(finite(e)?));
    m.insert("i".into(), json!(i));
    m.insert("raan".into(), json!(raan));
    m.insert("arg_periapsis".into(), json!(argp));
    m.insert("true_anomaly".into(), json!(nu));
    Ok(Value::Object(m))
}
