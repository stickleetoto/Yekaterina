//! Theme v2.19 Geodesy 2 (`docs/THEME_GEODESY2.md`): geodesics on WGS84 for
//! every pair of points, UPS and MGRS.
//!
//! Geodesics follow Karney, "Algorithms for geodesics" (J. Geodesy 87, 2013):
//! the same reduction to one unknown, the azimuth at the first point, on the
//! auxiliary sphere. The two integrals (distance, longitude) are taken by
//! Gauss-Legendre quadrature of the exact integrands instead of a series in
//! the flattening, and the azimuth is bracketed from the start, so the inverse
//! has an answer for every pair of points, the antipode included.

use serde_json::{json, Value};
use std::f64::consts::{FRAC_PI_2, PI};
use std::sync::OnceLock;

use crate::geo_v2::{self, arity, latitude, longitude, num, object, wrap180, A, F};

const F1: f64 = 1.0 - F;
const B: f64 = A * F1;
const E2: f64 = F * (2.0 - F);
const EP2: f64 = E2 / (F1 * F1);
/// Stands for a zero cosine where the direction to a pole must survive.
const TINY: f64 = 1e-150;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "geod.geodesic_inverse" => inverse_op(args),
        "geod.geodesic_direct" => direct_op(args),
        "geod.ups_forward" => ups_forward_op(args),
        "geod.ups_inverse" => ups_inverse_op(args),
        "geod.mgrs_encode" => mgrs_encode(args),
        "geod.mgrs_decode" => mgrs_decode(args),
        _ => return None,
    };
    Some(result)
}

/// Sine and cosine of an angle in degrees, exact at multiples of 90.
fn sincos_deg(x: f64) -> (f64, f64) {
    let r = x % 360.0;
    let q = (r / 90.0).round();
    let (s, c) = (r - 90.0 * q).to_radians().sin_cos();
    match (q as i64).rem_euclid(4) {
        0 => (s, c),
        1 => (c, -s),
        2 => (-s, -c),
        _ => (-c, s),
    }
}

fn unit(s: f64, c: f64) -> (f64, f64) {
    let h = s.hypot(c);
    (s / h, c / h)
}

/// Azimuth in degrees, [0, 360).
fn azimuth(s: f64, c: f64) -> f64 {
    let d = s.atan2(c).to_degrees();
    let d = if d < 0.0 { d + 360.0 } else { d };
    if d >= 360.0 { 0.0 } else { d + 0.0 }
}

/// Sine and cosine of the reduced latitude.
fn reduced(lat: f64) -> (f64, f64) {
    let (s, c) = sincos_deg(lat);
    unit(F1 * s, c)
}

// ----------------------------------------------------------- the integrals

const NODES: usize = 20;

/// Gauss-Legendre nodes and weights on [-1, 1]. On an arc of up to half a
/// turn the integrands are a constant and a few harmonics of 1e-3 and less,
/// which 20 nodes integrate to the last digit.
fn gauss() -> &'static [(f64, f64); NODES] {
    static TABLE: OnceLock<[(f64, f64); NODES]> = OnceLock::new();
    TABLE.get_or_init(|| {
        let n = NODES as f64;
        let mut table = [(0.0, 0.0); NODES];
        for (i, slot) in table.iter_mut().enumerate() {
            let mut x = (PI * (i as f64 + 0.75) / (n + 0.5)).cos();
            let mut slope = 1.0;
            for _ in 0..100 {
                let (mut p, mut before) = (1.0, 0.0);
                for k in 1..=NODES {
                    let k = k as f64;
                    (p, before) = (((2.0 * k - 1.0) * x * p - (k - 1.0) * before) / k, p);
                }
                slope = n * (x * p - before) / (x * x - 1.0);
                let step = p / slope;
                x -= step;
                if step.abs() < 1e-16 {
                    break;
                }
            }
            *slot = (x, 2.0 / ((1.0 - x * x) * slope * slope));
        }
        table
    })
}

struct Integrals {
    /// distance / b: the integral of d = sqrt(1 + k^2 sin^2 s)
    distance: f64,
    /// the integral of d - 1/d, for the reduced length
    excess: f64,
    /// the integral of (2 - f) / (1 + (1 - f) d), for the longitude
    longitude: f64,
}

/// The integrals over the arc from `start` of length `arc` (at most half a turn).
fn integrals(k2: f64, start: f64, arc: f64) -> Integrals {
    let half = arc / 2.0;
    let middle = start + half;
    let (mut above_one, mut excess, mut longitude) = (0.0, 0.0, 0.0);
    for &(x, w) in gauss() {
        let s = (middle + half * x).sin();
        let u = k2 * s * s;
        let d = (1.0 + u).sqrt();
        above_one += w * u / (1.0 + d);
        excess += w * u / d;
        longitude += w * (2.0 - F) / (1.0 + F1 * d);
    }
    Integrals { distance: arc + half * above_one, excess: half * excess, longitude: half * longitude }
}

// ----------------------------------------------------------------- inverse

/// Reduced latitudes of the two points as (sine, cosine), in the canonical
/// order: the first in the south and at least as far from the equator.
struct Pair {
    s1: f64,
    c1: f64,
    s2: f64,
    c2: f64,
}

/// The geodesic that leaves point 1 with a given azimuth, where it meets the
/// parallel of point 2 going north.
struct Trial {
    /// longitude reached, less the longitude wanted
    miss: f64,
    /// its derivative by the azimuth
    slope: f64,
    distance: f64,
    s_az2: f64,
    c_az2: f64,
}

fn trial(p: &Pair, s_lon: f64, c_lon: f64, s_az1: f64, c_az1: f64) -> Trial {
    // From the equator due east is the limit of slightly south of east.
    let c_az1 = if p.s1 == 0.0 && c_az1 == 0.0 { -TINY } else { c_az1 };
    let s_az0 = s_az1 * p.c1;
    let c_az0 = c_az1.hypot(s_az1 * p.s1);
    let mirrored = p.c2 == p.c1 && p.s2.abs() == -p.s1;
    let s_az2 = if p.c2 == p.c1 { s_az1 } else { s_az0 / p.c2 };
    let c_az2 = if mirrored {
        c_az1.abs()
    } else {
        let grown = if p.c1 < -p.s1 { (p.c2 - p.c1) * (p.c2 + p.c1) } else { (p.s1 - p.s2) * (p.s1 + p.s2) };
        ((c_az1 * p.c1).powi(2) + grown).max(0.0).sqrt() / p.c2
    };
    let (ssig1, csig1) = unit(p.s1, c_az1 * p.c1);
    let (ssig2, csig2) = unit(p.s2, c_az2 * p.c2);
    let (somg1, comg1) = unit(s_az0 * p.s1, c_az1 * p.c1);
    let (somg2, comg2) = unit(s_az0 * p.s2, c_az2 * p.c2);
    let arc = (csig1 * ssig2 - ssig1 * csig2).max(0.0).atan2(csig1 * csig2 + ssig1 * ssig2);
    let (somg, comg) = ((comg1 * somg2 - somg1 * comg2).max(0.0), comg1 * comg2 + somg1 * somg2);
    let k2 = c_az0 * c_az0 * EP2;
    let i = integrals(k2, ssig1.atan2(csig1), arc);
    let miss = (somg * c_lon - comg * s_lon).atan2(comg * c_lon + somg * s_lon) - F * s_az0 * i.longitude;
    let (d1, d2) = ((1.0 + k2 * ssig1 * ssig1).sqrt(), (1.0 + k2 * ssig2 * ssig2).sqrt());
    let reduced_length = d2 * (csig1 * ssig2) - d1 * (ssig1 * csig2) - csig1 * csig2 * i.excess;
    let slope = if c_az2 * p.c2 == 0.0 { 0.0 } else { reduced_length * F1 / (c_az2 * p.c2) };
    Trial { miss, slope, distance: B * i.distance, s_az2, c_az2 }
}

/// (distance, azimuth 1, azimuth 2) of the shortest geodesic.
fn inverse(lat1: f64, lon1: f64, lat2: f64, lon2: f64) -> (f64, f64, f64) {
    // The difference of the longitudes with what rounding left out of it.
    let raw = lon2 - lon1;
    let back = raw - lon2;
    let lost = (lon2 - (raw - back)) - (lon1 + back);
    let wrapped = wrap180(raw);
    let mut lon = wrapped + lost;
    if lon > 180.0 {
        lon -= 360.0;
    }
    let mut east = if lon < 0.0 { -1.0 } else { 1.0 };
    let lon = lon.abs();
    let (mut lat1, mut lat2) = (lat1, lat2);
    let swapped = lat1.abs() < lat2.abs();
    if swapped {
        (lat1, lat2) = (lat2, lat1);
        east = -east;
    }
    let north = if lat1 < 0.0 { 1.0 } else { -1.0 };
    (lat1, lat2) = (lat1 * north, lat2 * north);
    if lat1 == lat2 && (lon == 0.0 || lat1 == -90.0) {
        return (0.0, 0.0, 0.0);
    }
    let ((s1, c1), (s2, c2)) = (reduced(lat1), reduced(lat2));
    let p = Pair { s1, c1, s2, c2 };
    let (s_lon, c_lon) = sincos_deg(lon);
    let (distance, mut s_az1, mut c_az1, mut s_az2, mut c_az2);
    if lat1 == -90.0 || s_lon == 0.0 {
        // along a meridian, over the nearer pole when the longitudes are opposite
        (s_az1, c_az1, s_az2, c_az2) = (s_lon, c_lon, 0.0, 1.0);
        let (ssig1, csig1) = unit(s1, c_az1 * c1);
        let arc = (csig1 * s2 - ssig1 * c2).max(0.0).atan2(csig1 * c2 + ssig1 * s2);
        distance = B * integrals(EP2, ssig1.atan2(csig1), arc).distance;
    } else if s1 == 0.0 && lon <= F1 * 180.0 {
        (s_az1, c_az1, s_az2, c_az2) = (1.0, 0.0, 1.0, 0.0);
        distance = A * lon.to_radians();
    } else {
        // The longitude reached grows with the azimuth from 0 (due north) to
        // 180 (due south), so [0, 180] degrees brackets the one solution.
        // Newton's method, or the middle of the bracket where it stalls.
        let (mut low, mut high) = ((0.0, 1.0), (0.0, -1.0));
        // first guess: the sphere
        let (g_s, g_c) = (c2 * s_lon, c1 * s2 - s1 * c2 * c_lon);
        (s_az1, c_az1) = if g_s.hypot(g_c) > 1e-10 { unit(g_s, g_c) } else { (1.0, 0.0) };
        let mut before = f64::INFINITY;
        let mut t = trial(&p, s_lon, c_lon, s_az1, c_az1);
        for _ in 0..200 {
            if t.miss.abs() < 1e-16 {
                break;
            }
            if t.miss > 0.0 { high = (s_az1, c_az1) } else { low = (s_az1, c_az1) }
            let stalled = t.miss.abs() > before / 2.0;
            before = t.miss.abs();
            let mut next = None;
            if t.slope > 0.0 && !stalled {
                let step = -t.miss / t.slope;
                if step.abs() < FRAC_PI_2 {
                    let (s, c) = step.sin_cos();
                    let (s, c) = unit(s_az1 * c + c_az1 * s, c_az1 * c - s_az1 * s);
                    // strictly inside the bracket
                    if s * low.1 - c * low.0 > 0.0 && high.0 * c - high.1 * s > 0.0 {
                        next = Some((s, c));
                    }
                }
            } else {
                before = f64::INFINITY;
            }
            let (s, c) = next.unwrap_or_else(|| {
                let (s, c) = (low.0 + high.0, low.1 + high.1);
                if s.hypot(c) > 1e-10 { unit(s, c) } else { (1.0, 0.0) }
            });
            if (s, c) == (s_az1, c_az1) || (s, c) == low || (s, c) == high {
                break;
            }
            (s_az1, c_az1) = (s, c);
            t = trial(&p, s_lon, c_lon, s_az1, c_az1);
        }
        distance = t.distance;
        (s_az2, c_az2) = (t.s_az2, t.c_az2);
    }
    if swapped {
        (s_az1, s_az2) = (s_az2, s_az1);
        (c_az1, c_az2) = (c_az2, c_az1);
    }
    let (es, ns) = if swapped { (-east, -north) } else { (east, north) };
    (distance, azimuth(s_az1 * es, c_az1 * ns), azimuth(s_az2 * es, c_az2 * ns))
}

fn inverse_op(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 4)?;
    let (d, a1, a2) = inverse(latitude(&args[0])?, longitude(&args[1])?, latitude(&args[2])?, longitude(&args[3])?);
    Ok(object(&[("distance", json!(d)), ("azimuth1", json!(a1)), ("azimuth2", json!(a2))]))
}

// ------------------------------------------------------------------ direct

/// (latitude, longitude, azimuth) after `distance` metres.
fn direct(lat: f64, lon: f64, az: f64, distance: f64) -> (f64, f64, f64) {
    let (s1, c1) = reduced(lat);
    let c1 = c1.max(TINY);
    let (s_az1, c_az1) = sincos_deg(az);
    let s_az0 = s_az1 * c1;
    let c_az0 = c_az1.hypot(s_az1 * s1);
    // On the equator heading along it, the arc is counted from the start.
    let (ssig1, csig1) = if s1 == 0.0 && c_az1 == 0.0 { (0.0, 1.0) } else { unit(s1, c_az1 * c1) };
    let start = ssig1.atan2(csig1);
    let k2 = c_az0 * c_az0 * EP2;
    // Whole half turns, then the rest by Newton's method.
    let half_turn = integrals(k2, 0.0, PI);
    let turns = (distance / B / half_turn.distance).floor();
    let rest = (distance / B - turns * half_turn.distance).max(0.0);
    let mut arc = rest;
    for _ in 0..20 {
        let d = (1.0 + k2 * (start + arc).sin().powi(2)).sqrt();
        let step = (rest - integrals(k2, start, arc).distance) / d;
        arc += step;
        if step.abs() <= 1e-16 * arc.abs() {
            break;
        }
    }
    let (s, c) = arc.sin_cos();
    let (ssig2, csig2) = (ssig1 * c + csig1 * s, csig1 * c - ssig1 * s);
    // exactly at a pole: arriving along the meridian
    let csig2 = if csig2 == 0.0 { TINY } else { csig2 };
    let (somg1, comg1) = unit(s_az0 * ssig1, csig1);
    let (somg2, comg2) = unit(s_az0 * ssig2, csig2);
    let omega = (comg1 * somg2 - somg1 * comg2).atan2(comg1 * comg2 + somg1 * somg2);
    let along = integrals(k2, start, arc).longitude + turns * half_turn.longitude;
    let odd = turns % 2.0 != 0.0;
    let lambda = omega + if odd { PI } else { 0.0 } - F * s_az0 * along;
    let sign = if odd { -1.0 } else { 1.0 };
    let (ssig2, csig2) = (sign * ssig2, sign * csig2);
    let (s2, c2) = (c_az0 * ssig2, s_az0.hypot(c_az0 * csig2));
    (s2.atan2(F1 * c2).to_degrees(), wrap180(lon + lambda.to_degrees()), azimuth(s_az0, c_az0 * csig2))
}

fn direct_op(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 4)?;
    let (lat, lon) = (latitude(&args[0])?, longitude(&args[1])?);
    let (az, distance) = (num(&args[2])?, num(&args[3])?);
    if !(0.0..=1e9).contains(&distance) {
        return Err("DOMAIN");
    }
    let (lat2, lon2, az2) = direct(lat, lon, az, distance);
    Ok(object(&[("lat", json!(lat2)), ("lon", json!(lon2)), ("azimuth2", json!(az2))]))
}

// --------------------------------------------------------------------- UPS

const UPS_K0: f64 = 0.994;
const UPS_FALSE: f64 = 2_000_000.0;

/// rho / tan(half the conformal colatitude)
fn ups_radius() -> f64 {
    let e = E2.sqrt();
    2.0 * A * UPS_K0 / ((1.0 + e).powf(1.0 + e) * (1.0 - e).powf(1.0 - e)).sqrt()
}

/// ((1 + e sin) / (1 - e sin))^(e/2)
fn ups_stretch(sin_lat: f64) -> f64 {
    let e = E2.sqrt();
    (e * (e * sin_lat).atanh()).exp()
}

/// (easting, northing, scale) on the polar map of the hemisphere of `lat`.
fn ups_forward(lat: f64, lon: f64) -> (f64, f64, f64) {
    let colat = (90.0 - lat.abs()).to_radians();
    let (sc, cc) = colat.sin_cos();
    let rho = ups_radius() * (colat / 2.0).tan() * ups_stretch(cc);
    let (s, c) = sincos_deg(lon);
    let scale = if colat == 0.0 { UPS_K0 } else { rho * (1.0 - E2 * cc * cc).sqrt() / (A * sc) };
    let north = if lat < 0.0 { rho * c } else { -rho * c };
    (UPS_FALSE + rho * s, UPS_FALSE + north, scale)
}

fn ups_inverse(south: bool, easting: f64, northing: f64) -> (f64, f64) {
    let (x, y) = (easting - UPS_FALSE, northing - UPS_FALSE);
    let rho = x.hypot(y);
    if rho == 0.0 {
        return (if south { -90.0 } else { 90.0 }, 0.0);
    }
    let t = rho / ups_radius();
    let mut colat = 2.0 * t.atan();
    for _ in 0..30 {
        // each step is closer by the factor e^2 = 0.0067
        let next = 2.0 * (t / ups_stretch(colat.cos())).atan();
        let done = (next - colat).abs() <= 1e-17;
        colat = next;
        if done {
            break;
        }
    }
    let lat = 90.0 - colat.to_degrees();
    let lon = wrap180(x.atan2(if south { y } else { -y }).to_degrees());
    (if south { -lat } else { lat }, lon)
}

const UPS_NORTH: f64 = 83.5;
const UPS_SOUTH: f64 = -79.5;

fn ups_forward_op(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 2)?;
    let (lat, lon) = (latitude(&args[0])?, longitude(&args[1])?);
    if lat < UPS_NORTH && lat > UPS_SOUTH {
        return Err("DOMAIN");
    }
    let (easting, northing, scale) = ups_forward(lat, lon);
    let convergence = if lat.abs() == 90.0 { 0.0 } else { wrap180(if lat < 0.0 { -lon } else { lon }) };
    Ok(object(&[
        ("hemisphere", json!(if lat < 0.0 { "S" } else { "N" })),
        ("easting", json!(easting)),
        ("northing", json!(northing)),
        ("scale", json!(scale)),
        ("convergence", json!(convergence)),
    ]))
}

fn ups_inverse_op(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 3)?;
    let south = match args[0].as_str().ok_or("TYPE")? {
        "N" => false,
        "S" => true,
        _ => return Err("DOMAIN"),
    };
    let (lat, lon) = ups_inverse(south, num(&args[1])?, num(&args[2])?);
    // The limit itself comes back a rounding error off.
    if if south { lat > UPS_SOUTH + 1e-9 } else { lat < UPS_NORTH - 1e-9 } {
        return Err("DOMAIN");
    }
    Ok(object(&[("lat", json!(lat)), ("lon", json!(lon))]))
}

// -------------------------------------------------------------------- MGRS

const SQUARE: f64 = 100_000.0;
const BANDS: &[u8] = b"CDEFGHJKLMNPQRSTUVWX";
const UTM_COLUMNS: [&[u8]; 3] = [b"ABCDEFGH", b"JKLMNPQR", b"STUVWXYZ"];
const UTM_ROWS: &[u8] = b"ABCDEFGHJKLMNPQRSTUV";
/// zone letter: (columns, first 100 km of easting, rows, first of northing)
const POLAR: [(u8, &[u8], f64, &[u8], f64); 4] = [
    (b'A', b"JKLPQRSTUXYZ", 8.0, b"ABCDEFGHJKLMNPQRSTUVWXYZ", 8.0),
    (b'B', b"ABCFGHJKLPQR", 20.0, b"ABCDEFGHJKLMNPQRSTUVWXYZ", 8.0),
    (b'Y', b"RSTUXYZ", 13.0, b"ABCDEFGHJKLMNP", 13.0),
    (b'Z', b"ABCFGHJ", 20.0, b"ABCDEFGHJKLMNP", 13.0),
];

/// Even zones start the row letters at F.
fn row_offset(zone: i64) -> usize {
    if zone % 2 == 0 { 5 } else { 0 }
}

fn mgrs_encode(args: &[Value]) -> Result<Value, &'static str> {
    if !(2..=3).contains(&args.len()) {
        return Err("ARG");
    }
    let (lat, lon) = (latitude(&args[0])?, longitude(&args[1])?);
    let digits = match args.get(2) {
        None => 5,
        Some(v) => match v.as_i64().ok_or("TYPE")? {
            d @ 0..=5 => d as usize,
            _ => return Err("DOMAIN"),
        },
    };
    let (mut text, easting, northing);
    if (-80.0..=84.0).contains(&lat) {
        let (zone, e, n) = geo_v2::utm_forward(lat, lon);
        // Just south of the equator the northing can round up to 10,000 km.
        let n = if lat < 0.0 { n.min(10_000_000f64.next_down()) } else { n };
        let mut band = (((lat + 80.0) / 8.0).floor() as usize).min(19);
        if lat < 8.0 * band as f64 - 80.0 {
            band -= 1; // lat + 80 was rounded up to the next band
        }
        let band = BANDS[band];
        let column = UTM_COLUMNS[(zone - 1) as usize % 3].get((e / SQUARE).floor() as usize - 1).ok_or("DOMAIN")?;
        let row = UTM_ROWS[((n / SQUARE).floor() as usize + row_offset(zone)) % 20];
        text = format!("{zone:02}{}{}{}", band as char, *column as char, row as char);
        (easting, northing) = (e, n);
    } else {
        let (e, n, _) = ups_forward(lat, lon);
        let letter = match (lat < 0.0, e < UPS_FALSE) {
            (true, true) => 0,
            (true, false) => 1,
            (false, true) => 2,
            (false, false) => 3,
        };
        let (zone, columns, e0, rows, n0) = POLAR[letter];
        let column = columns.get(((e / SQUARE).floor() - e0) as usize).ok_or("DOMAIN")?;
        let row = rows.get(((n / SQUARE).floor() - n0) as usize).ok_or("DOMAIN")?;
        text = format!("{}{}{}", zone as char, *column as char, *row as char);
        (easting, northing) = (e, n);
    }
    if digits > 0 {
        let size = 10f64.powi(5 - digits as i32);
        for x in [easting, northing] {
            let within = ((x - (x / SQUARE).floor() * SQUARE) / size).floor();
            text.push_str(&format!("{:0digits$}", within as u64));
        }
    }
    Ok(json!(text))
}

fn position(letters: &[u8], letter: u8) -> Result<usize, &'static str> {
    letters.iter().position(|&l| l == letter).ok_or("DOMAIN")
}

fn mgrs_decode(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 1)?;
    let text: Vec<u8> = args[0].as_str().ok_or("TYPE")?.bytes().filter(|&b| b != b' ').map(|b| b.to_ascii_uppercase()).collect();
    let zone_digits = text.iter().take_while(|b| b.is_ascii_digit()).count();
    let letters = if zone_digits == 0 { 3 } else { zone_digits + 3 };
    if zone_digits > 2 || text.len() < letters {
        return Err("DOMAIN");
    }
    let (head, tail) = text.split_at(letters);
    if tail.len() > 10 || tail.len() % 2 != 0 || !tail.iter().all(u8::is_ascii_digit) {
        return Err("DOMAIN");
    }
    let digits = tail.len() / 2;
    let size = 10f64.powi(5 - digits as i32);
    let value = |d: &[u8]| d.iter().fold(0.0, |x, b| 10.0 * x + (b - b'0') as f64) * size;
    let (de, dn) = (value(&tail[..digits]), value(&tail[digits..]));
    let answer = |zone: i64, south: bool, e: f64, n: f64, centre: (f64, f64)| {
        object(&[
            ("zone", json!(zone)),
            ("hemisphere", json!(if south { "S" } else { "N" })),
            ("easting", json!(e)),
            ("northing", json!(n)),
            ("size", json!(size)),
            ("lat", json!(centre.0)),
            ("lon", json!(centre.1)),
        ])
    };
    let [letter, column, row] = [head[letters - 3], head[letters - 2], head[letters - 1]];
    if zone_digits == 0 {
        let (_, columns, e0, rows, n0) = POLAR.into_iter().find(|p| p.0 == letter).ok_or("DOMAIN")?;
        let south = letter < b'C';
        let e = (e0 + position(columns, column)? as f64) * SQUARE + de;
        let n = (n0 + position(rows, row)? as f64) * SQUARE + dn;
        // The point of the square nearest to the pole must belong to the polar area.
        let nearest = ups_inverse(south, UPS_FALSE.clamp(e, e + size), UPS_FALSE.clamp(n, n + size)).0;
        if if south { nearest > -80.0 + 1e-9 } else { nearest < 84.0 - 1e-9 } {
            return Err("DOMAIN");
        }
        return Ok(answer(0, south, e, n, ups_inverse(south, e + size / 2.0, n + size / 2.0)));
    }
    let zone = value_of_zone(&head[..zone_digits]);
    let band = position(BANDS, letter)?;
    if !(1..=60).contains(&zone) || (letter == b'X' && matches!(zone, 32 | 34 | 36)) {
        return Err("DOMAIN");
    }
    let south = band < 10;
    let low = 8.0 * band as f64 - 80.0 - 1e-9;
    let high = if letter == b'X' { 84.0 } else { low + 8.0 } + 2e-9;
    let e = (position(UTM_COLUMNS[(zone - 1) as usize % 3], column)? + 1) as f64 * SQUARE + de;
    let n0 = ((position(UTM_ROWS, row)? + 20 - row_offset(zone)) % 20) as f64 * SQUARE + dn;
    // The row letters repeat every 2,000 km (18 degrees), a band is 8 or 12:
    // one repetition at most has a corner in the band.
    for k in 0..5 {
        let n = n0 + 2_000_000.0 * k as f64;
        let corner = |x: f64, y: f64| (low..=high).contains(&geo_v2::utm_inverse(zone, south, e + x, n + y).0);
        if corner(0.0, 0.0) || corner(size, 0.0) || corner(0.0, size) || corner(size, size) {
            return Ok(answer(zone, south, e, n, geo_v2::utm_inverse(zone, south, e + size / 2.0, n + size / 2.0)));
        }
    }
    Err("DOMAIN")
}

fn value_of_zone(digits: &[u8]) -> i64 {
    digits.iter().fold(0, |x, b| 10 * x + (b - b'0') as i64)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).unwrap()
    }

    #[test]
    fn agrees_with_vincenty_where_that_converges() {
        for (a, b, c, d) in [(50.0, -5.0, 58.0, -3.0), (-37.95, 144.42, -37.65, 143.92), (10.0, 170.0, -20.0, -160.0), (0.0, 0.0, 0.5, 100.0), (89.0, 10.0, 88.0, -140.0)] {
            let old = geo_v2::execute("geod.vincenty_inverse", &[json!(a), json!(b), json!(c), json!(d)]).unwrap().unwrap();
            let (s, a1, a2) = inverse(a, b, c, d);
            assert!((s - old["distance"].as_f64().unwrap()).abs() < 1e-3, "{a} {b} {c} {d}: {s} {old}");
            assert!((a1 - old["azimuth1"].as_f64().unwrap()).abs() < 1e-6, "{a1} {old}");
            assert!((a2 - old["azimuth2"].as_f64().unwrap()).abs() < 1e-6, "{a2} {old}");
        }
    }

    #[test]
    fn direct_undoes_inverse_everywhere() {
        let lats = [-90.0, -89.9999, -45.0, -30.0, -1e-9, 0.0, 1e-7, 0.25, 30.0, 30.0000001, 60.5, 90.0];
        let lons = [0.0, 1e-9, 1e-3, 77.7, 179.0, 179.39, 179.4, 179.5, 179.9, 179.9999999, 180.0, -179.7, -90.0, 360.0];
        for a in lats {
            for c in lats {
                for d in lons {
                    let (s, a1, a2) = inverse(a, 12.0, c, 12.0 + d);
                    assert!((0.0..=20_003_931.4587).contains(&s), "{a} {c} {d}: {s}");
                    let (lat, lon, az) = direct(a, 12.0, a1, s);
                    // on the ground, in metres
                    let north = (lat - c).to_radians() * A;
                    let east = wrap180(lon - 12.0 - d).to_radians() * A * c.to_radians().cos();
                    assert!(north.hypot(east) < 6e-8, "{a} {c} {d}: {s} {a1} -> {lat} {lon}: {north:e} {east:e}");
                    if s > 1000.0 && c.abs() < 89.0 {
                        assert!(wrap180(az - a2).abs() < 1e-9, "{a} {c} {d}: {az} {a2}");
                    }
                }
            }
        }
    }

    #[test]
    fn whole_turns_come_back() {
        // the equator, and a meridian
        let (lat, lon, az) = direct(0.0, 20.0, 90.0, 2.0 * PI * A * 3.0);
        assert!(lat.abs() < 1e-12 && (lon - 20.0).abs() < 1e-9 && (az - 90.0).abs() < 1e-12, "{lat} {lon} {az}");
        let meridian = 4.0 * 10_001_965.729_312_7;
        let (lat, lon, az) = direct(35.0, 20.0, 0.0, meridian * 5.0);
        assert!((lat - 35.0).abs() < 1e-10 && (lon - 20.0).abs() < 1e-10 && wrap180(az).abs() < 1e-10, "{lat} {lon} {az}");
    }

    #[test]
    fn ups_and_mgrs() {
        assert_eq!(ups_forward(90.0, 33.0), (2e6, 2e6, 0.994));
        for lat in [83.5, 84.0, 88.123, 89.99999, -79.5, -80.0, -85.5] {
            for lon in [-179.0, -90.0, 0.0, 45.0, 180.0] {
                let (e, n, _) = ups_forward(lat, lon);
                let (la, lo) = ups_inverse(lat < 0.0, e, n);
                assert!((la - lat).abs() < 1e-13 && wrap180(lo - lon).abs() < 1e-8, "{lat} {lon}: {la} {lo}");
            }
        }
        let mgrs = |lat: f64, lon: f64| run("geod.mgrs_encode", json!([lat, lon])).unwrap();
        assert_eq!(mgrs(21.3096, -157.916_861_1).as_str().unwrap()[..5], *"04QFJ");
        assert_eq!(run("geod.mgrs_encode", json!([0, 0, 0])), Ok(json!("31NAA")));
        for lat in [-89.0, -80.5, -80.0, -72.0, -8.0, -1e-15, 0.0, 7.999, 56.5, 72.0, 83.99, 84.0, 84.01, 90.0] {
            for lon in [-180.0, -177.0, -100.3, 0.0, 3.5, 8.9, 20.0, 33.1, 41.0, 179.9] {
                for digits in 0..=5 {
                    let text = run("geod.mgrs_encode", json!([lat, lon, digits])).unwrap();
                    let back = run("geod.mgrs_decode", json!([text])).unwrap_or_else(|e| panic!("{lat} {lon} {text}: {e}"));
                    let size = back["size"].as_f64().unwrap();
                    let (d, _, _) = inverse(lat, lon, back["lat"].as_f64().unwrap(), back["lon"].as_f64().unwrap());
                    assert!(d < 0.75 * size, "{lat} {lon} {text} {back}: {d}");
                }
            }
        }
        for bad in ["", "31", "31N", "31NA", "31NAA1", "31NAA12345678901", "00NAA", "61NAA", "31IAA", "31NSA", "31NAW", "32XNH", "31NAAx1", "ZII", "YAB", "31\u{e9}AA", "131NAA", "31CAA"] {
            assert_eq!(run("geod.mgrs_decode", json!([bad])), Err("DOMAIN"), "{bad}");
        }
        assert_eq!(run("geod.mgrs_decode", json!([" 4 qfj 12345 67890"])), run("geod.mgrs_decode", json!(["04QFJ1234567890"])));
    }
}
