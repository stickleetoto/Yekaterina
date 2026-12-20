//! v1.5 mechanical design aids (CAD month, week 3).
//!
//! - Sheet metal: bend allowance, bend deduction, flat length from outside
//!   flange dimensions, and the K-factor back-calculated from a test bend.
//!   Bend angles are radians, measured as the angle the sheet is bent through
//!   (0 = flat, pi/2 = a right-angle bend).
//! - ISO metric screw threads: the diameter/pitch combinations of ISO 261:1998
//!   table 2, the basic profile dimensions of ISO 724:1993, the tensile stress
//!   area of ISO 898-1, and the clearance holes of ISO 273:1979. Tables are
//!   transcribed from the identical adoptions IS 4218 (Part 2):2001 and
//!   IS 1821:1987 and checked by `scripts/verify_v15_cad_mech.py`.
//! - Section properties of a polygon with holes and of rectangle, round/tube
//!   and symmetric I sections. Moments are centroidal.
//!
//! Errors: `ARG`, `TYPE`, `NONFINITE`, `SHAPE` as elsewhere; `DOMAIN` for a size
//! or class outside the tables or a physically impossible input.

use serde_json::{json, Map, Value};

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "cad.bend_allowance" => bend_allowance(args),
        "cad.bend_deduction" => bend_deduction(args),
        "cad.sheet_flat_length" => sheet_flat_length(args),
        "cad.k_factor" => k_factor(args),
        "cad.metric_thread" => metric_thread(args),
        "cad.clearance_hole" => clearance_hole(args),
        "cad.bolt_torque" => bolt_torque(args),
        "geo.polygon_section" => polygon_section(args),
        "geo.rect_section" => rect_section(args),
        "geo.circle_section" => circle_section(args),
        "geo.i_section" => i_section(args),
        _ => return None,
    };
    Some(result)
}

fn need(args: &[Value], n: usize) -> Result<(), &'static str> {
    if args.len() == n { Ok(()) } else { Err("ARG") }
}

fn number(v: &Value) -> Result<f64, &'static str> {
    let x = v.as_f64().ok_or("TYPE")?;
    if x.is_finite() { Ok(x) } else { Err("NONFINITE") }
}

fn positive(v: &Value) -> Result<f64, &'static str> {
    let x = number(v)?;
    if x > 0.0 { Ok(x) } else { Err("DOMAIN") }
}

fn finite(x: f64) -> Result<Value, &'static str> {
    if x.is_finite() { Ok(json!(x)) } else { Err("NONFINITE") }
}

// ---------------------------------------------------------------- sheet metal

/// Thickness, inside radius, bend angle and K-factor or bend allowance.
fn bend_inputs(args: &[Value]) -> Result<(f64, f64, f64, f64), &'static str> {
    need(args, 4)?;
    let t = positive(&args[0])?;
    let r = number(&args[1])?;
    let theta = number(&args[2])?;
    let fourth = number(&args[3])?;
    if r < 0.0 || theta <= 0.0 || theta > std::f64::consts::PI {
        return Err("DOMAIN");
    }
    Ok((t, r, theta, fourth))
}

fn k_in_range(k: f64) -> Result<f64, &'static str> {
    if (0.0..=1.0).contains(&k) { Ok(k) } else { Err("DOMAIN") }
}

fn allowance(t: f64, r: f64, theta: f64, k: f64) -> f64 {
    theta * (r + k * t)
}

/// Outside setback twice minus the allowance; undefined for a 180 degree hem.
fn deduction(t: f64, r: f64, theta: f64, k: f64) -> Result<f64, &'static str> {
    if theta >= std::f64::consts::PI {
        return Err("DOMAIN");
    }
    Ok(2.0 * (r + t) * (theta / 2.0).tan() - allowance(t, r, theta, k))
}

fn bend_allowance(args: &[Value]) -> Result<Value, &'static str> {
    let (t, r, theta, k) = bend_inputs(args)?;
    finite(allowance(t, r, theta, k_in_range(k)?))
}

fn bend_deduction(args: &[Value]) -> Result<Value, &'static str> {
    let (t, r, theta, k) = bend_inputs(args)?;
    finite(deduction(t, r, theta, k_in_range(k)?)?)
}

/// Flat blank length from flange lengths measured to the outside mould-line
/// intersections: sum of flanges minus one bend deduction per bend.
fn sheet_flat_length(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 5)?;
    let flanges = args[0].as_array().ok_or("TYPE")?;
    let angles = args[1].as_array().ok_or("TYPE")?;
    let t = positive(&args[2])?;
    let r = number(&args[3])?;
    let k = k_in_range(number(&args[4])?)?;
    if flanges.len() < 2 || angles.len() + 1 != flanges.len() {
        return Err("SHAPE");
    }
    if r < 0.0 {
        return Err("DOMAIN");
    }
    let mut total = 0.0;
    for f in flanges {
        total += positive(f)?;
    }
    for a in angles {
        let theta = number(a)?;
        if theta <= 0.0 {
            return Err("DOMAIN");
        }
        total -= deduction(t, r, theta, k)?;
    }
    if total <= 0.0 {
        return Err("DOMAIN");
    }
    finite(total)
}

fn k_factor(args: &[Value]) -> Result<Value, &'static str> {
    let (t, r, theta, ba) = bend_inputs(args)?;
    if ba <= 0.0 {
        return Err("DOMAIN");
    }
    let k = k_in_range((ba / theta - r) / t)?;
    finite(k)
}

// ---------------------------------------------------------------- ISO metric threads

/// ISO 261:1998 table 2: nominal diameter, coarse pitch (0 = none) and fine
/// pitches. Pitches the standard prints in parentheses (M30x3, M33x3) and the
/// special cases M14x1.25 (spark plugs) and M35x1.5 (bearing lock nuts) are
/// included.
const ISO261: &[(f64, f64, &[f64])] = &[
    (1.0, 0.25, &[0.2]),
    (1.1, 0.25, &[0.2]),
    (1.2, 0.25, &[0.2]),
    (1.4, 0.3, &[0.2]),
    (1.6, 0.35, &[0.2]),
    (1.8, 0.35, &[0.2]),
    (2.0, 0.4, &[0.25]),
    (2.2, 0.45, &[0.25]),
    (2.5, 0.45, &[0.35]),
    (3.0, 0.5, &[0.35]),
    (3.5, 0.6, &[0.35]),
    (4.0, 0.7, &[0.5]),
    (4.5, 0.75, &[0.5]),
    (5.0, 0.8, &[0.5]),
    (5.5, 0.0, &[0.5]),
    (6.0, 1.0, &[0.75]),
    (7.0, 1.0, &[0.75]),
    (8.0, 1.25, &[1.0, 0.75]),
    (9.0, 1.25, &[1.0, 0.75]),
    (10.0, 1.5, &[1.25, 1.0, 0.75]),
    (11.0, 1.5, &[1.0, 0.75]),
    (12.0, 1.75, &[1.5, 1.25, 1.0]),
    (14.0, 2.0, &[1.5, 1.25, 1.0]),
    (15.0, 0.0, &[1.5, 1.0]),
    (16.0, 2.0, &[1.5, 1.0]),
    (17.0, 0.0, &[1.5, 1.0]),
    (18.0, 2.5, &[2.0, 1.5, 1.0]),
    (20.0, 2.5, &[2.0, 1.5, 1.0]),
    (22.0, 2.5, &[2.0, 1.5, 1.0]),
    (24.0, 3.0, &[2.0, 1.5, 1.0]),
    (25.0, 0.0, &[2.0, 1.5, 1.0]),
    (26.0, 0.0, &[1.5]),
    (27.0, 3.0, &[2.0, 1.5, 1.0]),
    (28.0, 0.0, &[2.0, 1.5, 1.0]),
    (30.0, 3.5, &[3.0, 2.0, 1.5, 1.0]),
    (32.0, 0.0, &[2.0, 1.5]),
    (33.0, 3.5, &[3.0, 2.0, 1.5]),
    (35.0, 0.0, &[1.5]),
    (36.0, 4.0, &[3.0, 2.0, 1.5]),
    (38.0, 0.0, &[1.5]),
    (39.0, 4.0, &[3.0, 2.0, 1.5]),
    (40.0, 0.0, &[3.0, 2.0, 1.5]),
    (42.0, 4.5, &[4.0, 3.0, 2.0, 1.5]),
    (45.0, 4.5, &[4.0, 3.0, 2.0, 1.5]),
    (48.0, 5.0, &[4.0, 3.0, 2.0, 1.5]),
    (50.0, 0.0, &[3.0, 2.0, 1.5]),
    (52.0, 5.0, &[4.0, 3.0, 2.0, 1.5]),
    (55.0, 0.0, &[4.0, 3.0, 2.0, 1.5]),
    (56.0, 5.5, &[4.0, 3.0, 2.0, 1.5]),
    (58.0, 0.0, &[4.0, 3.0, 2.0, 1.5]),
    (60.0, 5.5, &[4.0, 3.0, 2.0, 1.5]),
    (62.0, 0.0, &[4.0, 3.0, 2.0, 1.5]),
    (64.0, 6.0, &[4.0, 3.0, 2.0, 1.5]),
    (65.0, 0.0, &[4.0, 3.0, 2.0, 1.5]),
    (68.0, 6.0, &[4.0, 3.0, 2.0, 1.5]),
    (70.0, 0.0, &[6.0, 4.0, 3.0, 2.0, 1.5]),
    (72.0, 0.0, &[6.0, 4.0, 3.0, 2.0, 1.5]),
    (75.0, 0.0, &[4.0, 3.0, 2.0, 1.5]),
    (76.0, 0.0, &[6.0, 4.0, 3.0, 2.0, 1.5]),
    (78.0, 0.0, &[2.0]),
    (80.0, 0.0, &[6.0, 4.0, 3.0, 2.0, 1.5]),
    (82.0, 0.0, &[2.0]),
    (85.0, 0.0, &[6.0, 4.0, 3.0, 2.0]),
    (90.0, 0.0, &[6.0, 4.0, 3.0, 2.0]),
    (95.0, 0.0, &[6.0, 4.0, 3.0, 2.0]),
    (100.0, 0.0, &[6.0, 4.0, 3.0, 2.0]),
    (105.0, 0.0, &[6.0, 4.0, 3.0, 2.0]),
    (110.0, 0.0, &[6.0, 4.0, 3.0, 2.0]),
    (115.0, 0.0, &[6.0, 4.0, 3.0, 2.0]),
    (120.0, 0.0, &[6.0, 4.0, 3.0, 2.0]),
    (125.0, 0.0, &[8.0, 6.0, 4.0, 3.0, 2.0]),
    (130.0, 0.0, &[8.0, 6.0, 4.0, 3.0, 2.0]),
    (135.0, 0.0, &[6.0, 4.0, 3.0, 2.0]),
    (140.0, 0.0, &[8.0, 6.0, 4.0, 3.0, 2.0]),
    (145.0, 0.0, &[6.0, 4.0, 3.0, 2.0]),
    (150.0, 0.0, &[8.0, 6.0, 4.0, 3.0, 2.0]),
    (155.0, 0.0, &[6.0, 4.0, 3.0]),
    (160.0, 0.0, &[8.0, 6.0, 4.0, 3.0]),
    (165.0, 0.0, &[6.0, 4.0, 3.0]),
    (170.0, 0.0, &[8.0, 6.0, 4.0, 3.0]),
    (175.0, 0.0, &[6.0, 4.0, 3.0]),
    (180.0, 0.0, &[8.0, 6.0, 4.0, 3.0]),
    (185.0, 0.0, &[6.0, 4.0, 3.0]),
    (190.0, 0.0, &[8.0, 6.0, 4.0, 3.0]),
    (195.0, 0.0, &[6.0, 4.0, 3.0]),
    (200.0, 0.0, &[8.0, 6.0, 4.0, 3.0]),
    (205.0, 0.0, &[6.0, 4.0, 3.0]),
    (210.0, 0.0, &[8.0, 6.0, 4.0, 3.0]),
    (215.0, 0.0, &[6.0, 4.0, 3.0]),
    (220.0, 0.0, &[8.0, 6.0, 4.0, 3.0]),
    (225.0, 0.0, &[6.0, 4.0, 3.0]),
    (230.0, 0.0, &[8.0, 6.0, 4.0, 3.0]),
    (235.0, 0.0, &[6.0, 4.0, 3.0]),
    (240.0, 0.0, &[8.0, 6.0, 4.0, 3.0]),
    (245.0, 0.0, &[6.0, 4.0, 3.0]),
    (250.0, 0.0, &[8.0, 6.0, 4.0, 3.0]),
    (255.0, 0.0, &[6.0, 4.0]),
    (260.0, 0.0, &[8.0, 6.0, 4.0]),
    (265.0, 0.0, &[6.0, 4.0]),
    (270.0, 0.0, &[8.0, 6.0, 4.0]),
    (275.0, 0.0, &[6.0, 4.0]),
    (280.0, 0.0, &[8.0, 6.0, 4.0]),
    (285.0, 0.0, &[6.0, 4.0]),
    (290.0, 0.0, &[8.0, 6.0, 4.0]),
    (295.0, 0.0, &[6.0, 4.0]),
    (300.0, 0.0, &[8.0, 6.0, 4.0]),
];

/// ISO 273:1979 clearance holes: thread diameter, fine, medium, coarse (mm).
const ISO273: &[(f64, [f64; 3])] = &[
    (1.0, [1.1, 1.2, 1.3]),
    (1.2, [1.3, 1.4, 1.5]),
    (1.4, [1.5, 1.6, 1.8]),
    (1.6, [1.7, 1.8, 2.0]),
    (1.8, [2.0, 2.1, 2.2]),
    (2.0, [2.2, 2.4, 2.6]),
    (2.5, [2.7, 2.9, 3.1]),
    (3.0, [3.2, 3.4, 3.6]),
    (3.5, [3.7, 3.9, 4.2]),
    (4.0, [4.3, 4.5, 4.8]),
    (4.5, [4.8, 5.0, 5.3]),
    (5.0, [5.3, 5.5, 5.8]),
    (6.0, [6.4, 6.6, 7.0]),
    (7.0, [7.4, 7.6, 8.0]),
    (8.0, [8.4, 9.0, 10.0]),
    (10.0, [10.5, 11.0, 12.0]),
    (12.0, [13.0, 13.5, 14.5]),
    (14.0, [15.0, 15.5, 16.5]),
    (16.0, [17.0, 17.5, 18.5]),
    (18.0, [19.0, 20.0, 21.0]),
    (20.0, [21.0, 22.0, 24.0]),
    (22.0, [23.0, 24.0, 26.0]),
    (24.0, [25.0, 26.0, 28.0]),
    (27.0, [28.0, 30.0, 32.0]),
    (30.0, [31.0, 33.0, 35.0]),
    (33.0, [34.0, 36.0, 38.0]),
    (36.0, [37.0, 39.0, 42.0]),
    (39.0, [40.0, 42.0, 45.0]),
    (42.0, [43.0, 45.0, 48.0]),
    (45.0, [46.0, 48.0, 52.0]),
    (48.0, [50.0, 52.0, 56.0]),
    (52.0, [54.0, 56.0, 62.0]),
    (56.0, [58.0, 62.0, 66.0]),
    (60.0, [62.0, 66.0, 70.0]),
    (64.0, [66.0, 70.0, 74.0]),
    (68.0, [70.0, 74.0, 78.0]),
    (72.0, [74.0, 78.0, 82.0]),
    (76.0, [78.0, 82.0, 86.0]),
    (80.0, [82.0, 86.0, 91.0]),
    (85.0, [87.0, 91.0, 96.0]),
    (90.0, [93.0, 96.0, 101.0]),
    (95.0, [98.0, 101.0, 107.0]),
    (100.0, [104.0, 107.0, 112.0]),
    (105.0, [109.0, 112.0, 117.0]),
    (110.0, [114.0, 117.0, 122.0]),
    (115.0, [119.0, 122.0, 127.0]),
    (120.0, [124.0, 127.0, 132.0]),
    (125.0, [129.0, 132.0, 137.0]),
    (130.0, [134.0, 137.0, 144.0]),
    (140.0, [144.0, 147.0, 155.0]),
    (150.0, [155.0, 158.0, 165.0]),
];

fn same(a: f64, b: f64) -> bool {
    (a - b).abs() < 1e-9
}

/// Parse `M10`, `M10x1.25`, `m 10 X 1,25` or `M10×1.25` into diameter and an
/// optional pitch.
fn parse_designation(text: &str) -> Result<(f64, Option<f64>), &'static str> {
    let cleaned: String = text
        .trim()
        .chars()
        .filter(|c| !c.is_whitespace())
        .map(|c| match c {
            '\u{d7}' | 'X' => 'x',
            ',' => '.',
            other => other,
        })
        .collect();
    let body = cleaned.strip_prefix('M').or_else(|| cleaned.strip_prefix('m')).ok_or("DOMAIN")?;
    let mut parts = body.split('x');
    let d_text = parts.next().ok_or("DOMAIN")?;
    let p_text = parts.next();
    if parts.next().is_some() {
        return Err("DOMAIN");
    }
    let parse = |s: &str| -> Result<f64, &'static str> {
        if s.is_empty() || !s.chars().all(|c| c.is_ascii_digit() || c == '.') {
            return Err("DOMAIN");
        }
        s.parse::<f64>().map_err(|_| "DOMAIN")
    };
    let d = parse(d_text)?;
    let p = match p_text {
        Some(s) => Some(parse(s)?),
        None => None,
    };
    Ok((d, p))
}

fn format_mm(x: f64) -> String {
    let s = format!("{x:.3}");
    s.trim_end_matches('0').trim_end_matches('.').to_owned()
}

fn metric_thread(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 1)?;
    let text = args[0].as_str().ok_or("TYPE")?;
    let (d, pitch) = parse_designation(text)?;
    let &(_, coarse, fine) = ISO261.iter().find(|row| same(row.0, d)).ok_or("DOMAIN")?;
    let p = match pitch {
        None if coarse > 0.0 => coarse,
        None => return Err("DOMAIN"),
        Some(p) if (coarse > 0.0 && same(p, coarse)) || fine.iter().any(|&f| same(f, p)) => p,
        Some(_) => return Err("DOMAIN"),
    };
    let is_coarse = coarse > 0.0 && same(p, coarse);
    let root3 = 3f64.sqrt();
    let h = root3 / 2.0 * p;
    let d2 = d - 3.0 * root3 / 8.0 * p;
    let d1 = d - 5.0 * root3 / 8.0 * p;
    let d3 = d1 - h / 6.0;
    let mean = (d2 + d3) / 2.0;
    let stress_area = std::f64::consts::PI / 4.0 * mean * mean;
    let designation = if is_coarse {
        format!("M{}", format_mm(d))
    } else {
        format!("M{}x{}", format_mm(d), format_mm(p))
    };
    Ok(json!({
        "designation": designation,
        "nominal_mm": d,
        "pitch_mm": p,
        "coarse": is_coarse,
        "basic_height_mm": h,
        "pitch_diameter_mm": d2,
        "minor_diameter_mm": d1,
        "root_diameter_mm": d3,
        "tap_drill_mm": d - p,
        "tensile_stress_area_mm2": stress_area,
    }))
}

fn clearance_hole(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let d = number(&args[0])?;
    let series = args[1].as_str().ok_or("TYPE")?;
    let column = match series.trim().to_ascii_lowercase().as_str() {
        "fine" | "close" => 0,
        "medium" | "normal" => 1,
        "coarse" | "loose" => 2,
        _ => return Err("DOMAIN"),
    };
    let row = ISO273.iter().find(|row| same(row.0, d)).ok_or("DOMAIN")?;
    Ok(json!(row.1[column]))
}

/// Short-form tightening torque T = K F d in newton metres for preload F in
/// newtons and nominal diameter d in millimetres.
fn bolt_torque(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let f = positive(&args[0])?;
    let d = positive(&args[1])?;
    let k = positive(&args[2])?;
    if k > 1.0 {
        return Err("DOMAIN");
    }
    finite(k * f * d / 1000.0)
}

// ---------------------------------------------------------------- section properties

fn ring(v: &Value) -> Result<Vec<(f64, f64)>, &'static str> {
    let items = v.as_array().ok_or("TYPE")?;
    if items.len() > crate::cad_v15::MAX_POINTS {
        return Err("LIMIT");
    }
    let mut pts = Vec::with_capacity(items.len());
    for item in items {
        let pair = item.as_array().ok_or("TYPE")?;
        if pair.len() != 2 {
            return Err("SHAPE");
        }
        pts.push((number(&pair[0])?, number(&pair[1])?));
    }
    if pts.len() > 1 && pts.first() == pts.last() {
        pts.pop();
    }
    if pts.len() < 3 {
        return Err("SHAPE");
    }
    Ok(pts)
}

/// Signed area integrals of a closed ring about an origin:
/// [A, Sx = int y, Sy = int x, Ixx = int y^2, Iyy = int x^2, Ixy = int xy].
fn ring_integrals(pts: &[(f64, f64)], ox: f64, oy: f64) -> [f64; 6] {
    let mut s = [0.0; 6];
    for i in 0..pts.len() {
        let (x0, y0) = (pts[i].0 - ox, pts[i].1 - oy);
        let j = (i + 1) % pts.len();
        let (x1, y1) = (pts[j].0 - ox, pts[j].1 - oy);
        let c = x0 * y1 - x1 * y0;
        s[0] += c;
        s[1] += (y0 + y1) * c;
        s[2] += (x0 + x1) * c;
        s[3] += (y0 * y0 + y0 * y1 + y1 * y1) * c;
        s[4] += (x0 * x0 + x0 * x1 + x1 * x1) * c;
        s[5] += (x0 * y1 + 2.0 * x0 * y0 + 2.0 * x1 * y1 + x1 * y0) * c;
    }
    [s[0] / 2.0, s[1] / 6.0, s[2] / 6.0, s[3] / 12.0, s[4] / 12.0, s[5] / 24.0]
}

fn radius_of_gyration(i: f64, a: f64) -> f64 {
    (i / a).max(0.0).sqrt()
}

fn polygon_section(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let outer = ring(&args[0])?;
    let holes = args[1].as_array().ok_or("TYPE")?;
    if holes.len() > crate::cad_v15::MAX_POINTS {
        return Err("LIMIT");
    }
    let mut rings = vec![outer.clone()];
    for h in holes {
        rings.push(ring(h)?);
    }
    let (ox, oy) = outer[0];
    let mut total = [0.0; 6];
    for (n, r) in rings.iter().enumerate() {
        let s = ring_integrals(r, ox, oy);
        // Outer counts positive and holes negative whatever their winding.
        let sign = if (s[0] >= 0.0) == (n == 0) { 1.0 } else { -1.0 };
        for (t, v) in total.iter_mut().zip(s) {
            *t += sign * v;
        }
    }
    let a = total[0];
    let scale = outer.iter().fold(0.0f64, |m, p| m.max((p.0 - ox).abs()).max((p.1 - oy).abs()));
    if a.is_nan() || a <= 1e-12 * scale * scale {
        return Err("DOMAIN");
    }
    let (cxl, cyl) = (total[2] / a, total[1] / a);
    let ix = total[3] - a * cyl * cyl;
    let iy = total[4] - a * cxl * cxl;
    let ixy = total[5] - a * cxl * cyl;
    let (cx, cy) = (cxl + ox, cyl + oy);
    let mid = (ix + iy) / 2.0;
    let radius = (((ix - iy) / 2.0).powi(2) + ixy * ixy).sqrt();
    // `+ 0.0` turns the -0.0 of a symmetric section into 0.
    let angle = 0.5 * (-2.0 * ixy).atan2(ix - iy) + 0.0;
    let (mut xmin, mut xmax, mut ymin, mut ymax) = (f64::MAX, f64::MIN, f64::MAX, f64::MIN);
    for &(x, y) in &outer {
        xmin = xmin.min(x);
        xmax = xmax.max(x);
        ymin = ymin.min(y);
        ymax = ymax.max(y);
    }
    let cy_far = (ymax - cy).max(cy - ymin);
    let cx_far = (xmax - cx).max(cx - xmin);
    let mut out = Map::new();
    out.insert("area".into(), json!(a));
    out.insert("centroid".into(), json!([cx, cy]));
    out.insert("ix".into(), json!(ix));
    out.insert("iy".into(), json!(iy));
    out.insert("ixy".into(), json!(ixy));
    out.insert("ip".into(), json!(ix + iy));
    out.insert("i1".into(), json!(mid + radius));
    out.insert("i2".into(), json!(mid - radius));
    out.insert("principal_angle_rad".into(), json!(angle));
    out.insert("sx".into(), json!(ix / cy_far));
    out.insert("sy".into(), json!(iy / cx_far));
    out.insert("rx".into(), json!(radius_of_gyration(ix, a)));
    out.insert("ry".into(), json!(radius_of_gyration(iy, a)));
    let value = Value::Object(out);
    if value.as_object().unwrap().values().all(|v| match v {
        Value::Number(n) => n.as_f64().is_some_and(f64::is_finite),
        Value::Array(xs) => xs.iter().all(|x| x.as_f64().is_some_and(f64::is_finite)),
        _ => true,
    }) {
        Ok(value)
    } else {
        Err("NONFINITE")
    }
}

/// Doubly symmetric section: area, centroidal moments, elastic moduli to the
/// extreme fibre (half width and half depth) and radii of gyration.
fn symmetric_section(a: f64, ix: f64, iy: f64, half_depth: f64, half_width: f64) -> Value {
    json!({
        "area": a,
        "ix": ix,
        "iy": iy,
        "ip": ix + iy,
        "sx": ix / half_depth,
        "sy": iy / half_width,
        "rx": radius_of_gyration(ix, a),
        "ry": radius_of_gyration(iy, a),
    })
}

fn rect_section(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let b = positive(&args[0])?;
    let h = positive(&args[1])?;
    Ok(symmetric_section(b * h, b * h.powi(3) / 12.0, h * b.powi(3) / 12.0, h / 2.0, b / 2.0))
}

fn circle_section(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let d_out = positive(&args[0])?;
    let d_in = number(&args[1])?;
    if d_in < 0.0 || d_in >= d_out {
        return Err("DOMAIN");
    }
    let pi = std::f64::consts::PI;
    let a = pi / 4.0 * (d_out * d_out - d_in * d_in);
    let i = pi / 64.0 * (d_out.powi(4) - d_in.powi(4));
    Ok(symmetric_section(a, i, i, d_out / 2.0, d_out / 2.0))
}

fn i_section(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 4)?;
    let b = positive(&args[0])?;
    let h = positive(&args[1])?;
    let tf = positive(&args[2])?;
    let tw = positive(&args[3])?;
    if 2.0 * tf >= h || tw > b {
        return Err("DOMAIN");
    }
    let hw = h - 2.0 * tf;
    let a = 2.0 * b * tf + hw * tw;
    let ix = (b * h.powi(3) - (b - tw) * hw.powi(3)) / 12.0;
    let iy = (2.0 * tf * b.powi(3) + hw * tw.powi(3)) / 12.0;
    Ok(symmetric_section(a, ix, iy, h / 2.0, b / 2.0))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::f64::consts::{FRAC_PI_2, PI};

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("dispatched")
    }

    fn num(v: &Value) -> f64 {
        v.as_f64().unwrap()
    }

    fn close(a: f64, b: f64, tol: f64) -> bool {
        (a - b).abs() <= tol
    }

    #[test]
    fn sheet_metal_bends() {
        // 2 mm sheet, 2 mm inside radius, 90 degrees, K = 0.33.
        let ba = num(&run("cad.bend_allowance", json!([2, 2, FRAC_PI_2, 0.33])).unwrap());
        assert!(close(ba, FRAC_PI_2 * (2.0 + 0.66), 1e-12));
        let bd = num(&run("cad.bend_deduction", json!([2, 2, FRAC_PI_2, 0.33])).unwrap());
        assert!(close(bd, 2.0 * 4.0 - ba, 1e-12));
        // A 50 x 30 outside L bracket flattens to 80 minus one deduction.
        let flat = num(&run("cad.sheet_flat_length", json!([[50, 30], [FRAC_PI_2], 2, 2, 0.33])).unwrap());
        assert!(close(flat, 80.0 - bd, 1e-12));
        let k = num(&run("cad.k_factor", json!([2, 2, FRAC_PI_2, ba])).unwrap());
        assert!(close(k, 0.33, 1e-12));
        // A hem has an allowance but no deduction.
        assert!(run("cad.bend_allowance", json!([1, 0.5, PI, 0.5])).is_ok());
        assert_eq!(run("cad.bend_deduction", json!([1, 0.5, PI, 0.5])), Err("DOMAIN"));
        assert_eq!(run("cad.bend_allowance", json!([0, 2, 1, 0.3])), Err("DOMAIN"));
        assert_eq!(run("cad.bend_allowance", json!([2, 2, 1, 1.5])), Err("DOMAIN"));
        assert_eq!(run("cad.sheet_flat_length", json!([[50, 30], [], 2, 2, 0.33])), Err("SHAPE"));
        assert_eq!(run("cad.k_factor", json!([2, 2, FRAC_PI_2, 1.0])), Err("DOMAIN"));
    }

    #[test]
    fn iso_metric_threads() {
        let m10 = run("cad.metric_thread", json!(["M10"])).unwrap();
        assert_eq!(m10["designation"], "M10");
        assert_eq!(m10["pitch_mm"], json!(1.5));
        assert_eq!(m10["coarse"], json!(true));
        assert!(close(num(&m10["pitch_diameter_mm"]), 9.026, 5e-4));
        assert!(close(num(&m10["minor_diameter_mm"]), 8.376, 5e-4));
        // ISO 898-1 tensile stress area of M10 is 58.0 mm^2.
        assert!(close(num(&m10["tensile_stress_area_mm2"]), 58.0, 0.05));
        let fine = run("cad.metric_thread", json!(["m 12 X 1,25"])).unwrap();
        assert_eq!(fine["designation"], "M12x1.25");
        assert_eq!(fine["coarse"], json!(false));
        assert!(close(num(&fine["pitch_diameter_mm"]), 11.188, 5e-4));
        assert_eq!(run("cad.metric_thread", json!(["M10x1.5"])).unwrap()["designation"], "M10");
        assert_eq!(run("cad.metric_thread", json!(["M10x2"])), Err("DOMAIN"));
        assert_eq!(run("cad.metric_thread", json!(["M13"])), Err("DOMAIN"));
        assert_eq!(run("cad.metric_thread", json!(["M15"])), Err("DOMAIN"), "M15 has no coarse pitch");
        assert!(run("cad.metric_thread", json!(["M15x1.5"])).is_ok());
        assert_eq!(run("cad.metric_thread", json!([10])), Err("TYPE"));
        assert_eq!(run("cad.clearance_hole", json!([10, "medium"])).unwrap(), json!(11.0));
        assert_eq!(run("cad.clearance_hole", json!([8, "coarse"])).unwrap(), json!(10.0));
        assert_eq!(run("cad.clearance_hole", json!([1.8, "fine"])).unwrap(), json!(2.0));
        assert_eq!(run("cad.clearance_hole", json!([11, "fine"])), Err("DOMAIN"));
        assert_eq!(run("cad.clearance_hole", json!([10, "tight"])), Err("DOMAIN"));
        let t = num(&run("cad.bolt_torque", json!([20000, 10, 0.2])).unwrap());
        assert!(close(t, 40.0, 1e-12));
        assert_eq!(run("cad.bolt_torque", json!([20000, 10, 0])), Err("DOMAIN"));
    }

    #[test]
    fn tables_are_sorted_and_coherent() {
        for pair in ISO261.windows(2) {
            assert!(pair[0].0 < pair[1].0);
        }
        for pair in ISO273.windows(2) {
            assert!(pair[0].0 < pair[1].0);
        }
        for row in ISO261 {
            assert!(!row.2.contains(&row.1), "{row:?}");
            assert!(row.2.windows(2).all(|w| w[0] > w[1]), "{row:?}");
        }
        for row in ISO273 {
            assert!(row.0 < row.1[0] && row.1[0] < row.1[1] && row.1[1] < row.1[2], "{row:?}");
        }
    }

    #[test]
    fn sections_match_closed_forms() {
        let r = run("geo.rect_section", json!([40, 60])).unwrap();
        assert!(close(num(&r["ix"]), 40.0 * 216000.0 / 12.0, 1e-6));
        assert!(close(num(&r["sx"]), 40.0 * 3600.0 / 6.0, 1e-6));
        // The same rectangle as a clockwise polygon away from the origin.
        let p = run("geo.polygon_section", json!([[[100, 100], [100, 160], [140, 160], [140, 100]], []])).unwrap();
        assert!(close(num(&p["area"]), 2400.0, 1e-9));
        assert_eq!(p["centroid"], json!([120.0, 130.0]));
        assert!(close(num(&p["ix"]), num(&r["ix"]), 1e-6));
        assert!(close(num(&p["iy"]), num(&r["iy"]), 1e-6));
        assert!(close(num(&p["ixy"]), 0.0, 1e-6));
        assert!(close(num(&p["sx"]), num(&r["sx"]), 1e-6));
        // A centred square hole of either winding.
        let holed = run(
            "geo.polygon_section",
            json!([[[0, 0], [10, 0], [10, 10], [0, 10]], [[[3, 3], [7, 3], [7, 7], [3, 7]]]]),
        )
        .unwrap();
        assert!(close(num(&holed["area"]), 84.0, 1e-9));
        assert!(close(num(&holed["ix"]), (10000.0 - 256.0) / 12.0, 1e-9));
        assert_eq!(holed["principal_angle_rad"].to_string(), "0.0");
        // A right triangle has a known product of inertia: -b^2 h^2 / 72.
        let tri = run("geo.polygon_section", json!([[[0, 0], [6, 0], [0, 3]], []])).unwrap();
        assert!(close(num(&tri["ixy"]), -36.0 * 9.0 / 72.0, 1e-9));
        assert!(close(num(&tri["i1"]) + num(&tri["i2"]), num(&tri["ip"]), 1e-9));
        let tube = run("geo.circle_section", json!([20, 16])).unwrap();
        assert!(close(num(&tube["ix"]), PI / 64.0 * (160000.0 - 65536.0), 1e-9));
        assert!(close(num(&tube["ip"]), PI / 32.0 * (160000.0 - 65536.0), 1e-9));
        let i = run("geo.i_section", json!([100, 200, 10, 6])).unwrap();
        assert!(close(num(&i["area"]), 2000.0 + 1080.0, 1e-9));
        assert!(close(num(&i["ix"]), (100.0 * 8e6 - 94.0 * 180f64.powi(3)) / 12.0, 1e-6));
        assert_eq!(run("geo.circle_section", json!([20, 20])), Err("DOMAIN"));
        assert_eq!(run("geo.i_section", json!([100, 20, 10, 6])), Err("DOMAIN"));
        assert_eq!(run("geo.polygon_section", json!([[[0, 0], [1, 1], [2, 2]], []])), Err("DOMAIN"));
        assert_eq!(run("geo.polygon_section", json!([[[0, 0], [1, 1]], []])), Err("SHAPE"));
    }
}
