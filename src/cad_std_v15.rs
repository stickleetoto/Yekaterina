//! v1.5 CAD standards and drafting arithmetic.
//!
//! - ISO 286 limits and fits: standard tolerance grades IT1..IT18 and the
//!   fundamental deviations of shafts a..h, js, k, m, n, p, r, s and holes
//!   D..H, JS, K, M, N, P, R, S, with the hole rules of ISO 286-1 clause 9.
//!   Values are transcribed from ISO 286-1:1988 tables 1 and 2, as published in
//!   the identical adoption IS 919 (Part 1):1993; the hole results are checked
//!   against the ISO 286-2 limit-deviation tables by
//!   `scripts/verify_v15_cad_std.py`. All deviations are micrometres.
//! - Tolerance stack-up (worst case and root-sum-square).
//! - Inch fractions and degrees-minutes-seconds.
//!
//! Errors: `ARG`, `TYPE`, `SHAPE` as elsewhere; `DOMAIN` for a size outside
//! the table, an unsupported class or grade, or an impossible input.

use serde_json::{json, Value};

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "cad.it_tolerance" => it_tolerance(args),
        "cad.shaft_limits" => shaft_limits(args),
        "cad.hole_limits" => hole_limits(args),
        "cad.fit" => fit(args),
        "cad.tolerance_stack" => tolerance_stack(args),
        "unit.mm_to_inch_fraction" => mm_to_inch_fraction(args),
        "unit.inch_fraction_to_mm" => inch_fraction_to_mm(args),
        "unit.deg_to_dms" => deg_to_dms(args),
        "unit.dms_to_deg" => dms_to_deg(args),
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

fn finite(xs: &[f64]) -> Result<(), &'static str> {
    if xs.iter().all(|x| x.is_finite()) { Ok(()) } else { Err("NONFINITE") }
}

// ---------------------------------------------------------------- ISO 286 tables

/// Upper limits (mm, inclusive) of the size steps of ISO 286-1 table 1; each
/// step is "above the previous limit up to and including this one".
const IT_STEPS: [f64; 21] = [
    3.0, 6.0, 10.0, 18.0, 30.0, 50.0, 80.0, 120.0, 180.0, 250.0, 315.0, 400.0, 500.0,
    630.0, 800.0, 1000.0, 1250.0, 1600.0, 2000.0, 2500.0, 3150.0,
];

/// ISO 286-1 table 1, IT1..IT18 in micrometres (IT12..IT18 are printed in mm).
const IT_TABLE: [[f64; 18]; 21] = [
    [0.8, 1.2, 2.0, 3.0, 4.0, 6.0, 10.0, 14.0, 25.0, 40.0, 60.0, 100.0, 140.0, 250.0, 400.0, 600.0, 1000.0, 1400.0],
    [1.0, 1.5, 2.5, 4.0, 5.0, 8.0, 12.0, 18.0, 30.0, 48.0, 75.0, 120.0, 180.0, 300.0, 480.0, 750.0, 1200.0, 1800.0],
    [1.0, 1.5, 2.5, 4.0, 6.0, 9.0, 15.0, 22.0, 36.0, 58.0, 90.0, 150.0, 220.0, 360.0, 580.0, 900.0, 1500.0, 2200.0],
    [1.2, 2.0, 3.0, 5.0, 8.0, 11.0, 18.0, 27.0, 43.0, 70.0, 110.0, 180.0, 270.0, 430.0, 700.0, 1100.0, 1800.0, 2700.0],
    [1.5, 2.5, 4.0, 6.0, 9.0, 13.0, 21.0, 33.0, 52.0, 84.0, 130.0, 210.0, 330.0, 520.0, 840.0, 1300.0, 2100.0, 3300.0],
    [1.5, 2.5, 4.0, 7.0, 11.0, 16.0, 25.0, 39.0, 62.0, 100.0, 160.0, 250.0, 390.0, 620.0, 1000.0, 1600.0, 2500.0, 3900.0],
    [2.0, 3.0, 5.0, 8.0, 13.0, 19.0, 30.0, 46.0, 74.0, 120.0, 190.0, 300.0, 460.0, 740.0, 1200.0, 1900.0, 3000.0, 4600.0],
    [2.5, 4.0, 6.0, 10.0, 15.0, 22.0, 35.0, 54.0, 87.0, 140.0, 220.0, 350.0, 540.0, 870.0, 1400.0, 2200.0, 3500.0, 5400.0],
    [3.5, 5.0, 8.0, 12.0, 18.0, 25.0, 40.0, 63.0, 100.0, 160.0, 250.0, 400.0, 630.0, 1000.0, 1600.0, 2500.0, 4000.0, 6300.0],
    [4.5, 7.0, 10.0, 14.0, 20.0, 29.0, 46.0, 72.0, 115.0, 185.0, 290.0, 460.0, 720.0, 1150.0, 1850.0, 2900.0, 4600.0, 7200.0],
    [6.0, 8.0, 12.0, 16.0, 23.0, 32.0, 52.0, 81.0, 130.0, 210.0, 320.0, 520.0, 810.0, 1300.0, 2100.0, 3200.0, 5200.0, 8100.0],
    [7.0, 9.0, 13.0, 18.0, 25.0, 36.0, 57.0, 89.0, 140.0, 230.0, 360.0, 570.0, 890.0, 1400.0, 2300.0, 3600.0, 5700.0, 8900.0],
    [8.0, 10.0, 15.0, 20.0, 27.0, 40.0, 63.0, 97.0, 155.0, 250.0, 400.0, 630.0, 970.0, 1550.0, 2500.0, 4000.0, 6300.0, 9700.0],
    [9.0, 11.0, 16.0, 22.0, 32.0, 44.0, 70.0, 110.0, 175.0, 280.0, 440.0, 700.0, 1100.0, 1750.0, 2800.0, 4400.0, 7000.0, 11000.0],
    [10.0, 13.0, 18.0, 25.0, 36.0, 50.0, 80.0, 125.0, 200.0, 320.0, 500.0, 800.0, 1250.0, 2000.0, 3200.0, 5000.0, 8000.0, 12500.0],
    [11.0, 15.0, 21.0, 28.0, 40.0, 56.0, 90.0, 140.0, 230.0, 360.0, 560.0, 900.0, 1400.0, 2300.0, 3600.0, 5600.0, 9000.0, 14000.0],
    [13.0, 18.0, 24.0, 33.0, 47.0, 66.0, 105.0, 165.0, 260.0, 420.0, 660.0, 1050.0, 1650.0, 2600.0, 4200.0, 6600.0, 10500.0, 16500.0],
    [15.0, 21.0, 29.0, 39.0, 55.0, 78.0, 125.0, 195.0, 310.0, 500.0, 780.0, 1250.0, 1950.0, 3100.0, 5000.0, 7800.0, 12500.0, 19500.0],
    [18.0, 25.0, 35.0, 46.0, 65.0, 92.0, 150.0, 230.0, 370.0, 600.0, 920.0, 1500.0, 2300.0, 3700.0, 6000.0, 9200.0, 15000.0, 23000.0],
    [22.0, 30.0, 41.0, 55.0, 78.0, 110.0, 175.0, 280.0, 440.0, 700.0, 1100.0, 1750.0, 2800.0, 4400.0, 7000.0, 11000.0, 17500.0, 28000.0],
    [26.0, 36.0, 50.0, 68.0, 96.0, 135.0, 210.0, 330.0, 540.0, 860.0, 1350.0, 2100.0, 3300.0, 5400.0, 8600.0, 13500.0, 21000.0, 33000.0],
];

/// Upper limits (mm) of the finer size steps that a, b, c, r and s use in
/// ISO 286-1 table 2.
const FINE_STEPS: [f64; 41] = [
    3.0, 6.0, 10.0, 14.0, 18.0, 24.0, 30.0, 40.0, 50.0, 65.0, 80.0, 100.0, 120.0, 140.0, 160.0,
    180.0, 200.0, 225.0, 250.0, 280.0, 315.0, 355.0, 400.0, 450.0, 500.0, 560.0, 630.0, 710.0,
    800.0, 900.0, 1000.0, 1120.0, 1250.0, 1400.0, 1600.0, 1800.0, 2000.0, 2240.0, 2500.0, 2800.0,
    3150.0,
];

// Fundamental deviations of shafts, ISO 286-1 table 2, micrometres.
// Upper deviation es for a..g (h is 0), on the first 25 fine steps (up to 500 mm).
const A_ES: [i32; 25] = [-270, -270, -280, -290, -290, -300, -300, -310, -320, -340, -360, -380, -410, -460, -520, -580, -660, -740, -820, -920, -1050, -1200, -1350, -1500, -1650];
const B_ES: [i32; 25] = [-140, -140, -150, -150, -150, -160, -160, -170, -180, -190, -200, -220, -240, -260, -280, -310, -340, -380, -420, -480, -540, -600, -680, -760, -840];
const C_ES: [i32; 25] = [-60, -70, -80, -95, -95, -110, -110, -120, -130, -140, -150, -170, -180, -200, -210, -230, -240, -260, -280, -300, -330, -360, -400, -440, -480];
// On the IT steps (up to 3150 mm).
const D_ES: [i32; 21] = [-20, -30, -40, -50, -65, -80, -100, -120, -145, -170, -190, -210, -230, -260, -290, -320, -350, -390, -430, -480, -520];
const E_ES: [i32; 21] = [-14, -20, -25, -32, -40, -50, -60, -72, -85, -100, -110, -125, -135, -145, -160, -170, -195, -220, -240, -260, -290];
const F_ES: [i32; 21] = [-6, -10, -13, -16, -20, -25, -30, -36, -43, -50, -56, -62, -68, -76, -80, -86, -98, -110, -120, -130, -145];
const G_ES: [i32; 21] = [-2, -4, -5, -6, -7, -9, -10, -12, -14, -15, -17, -18, -20, -22, -24, -26, -28, -30, -32, -34, -38];
// Lower deviation ei for k (grades IT4..IT7; 0 otherwise), m, n, p on the IT steps.
const K_EI_4_7: [i32; 21] = [0, 1, 1, 1, 2, 2, 2, 3, 3, 4, 4, 4, 5, 0, 0, 0, 0, 0, 0, 0, 0];
const M_EI: [i32; 21] = [2, 4, 6, 7, 8, 9, 11, 13, 15, 17, 20, 21, 23, 26, 30, 34, 40, 48, 58, 68, 76];
const N_EI: [i32; 21] = [4, 8, 10, 12, 15, 17, 20, 23, 27, 31, 34, 37, 40, 44, 50, 56, 66, 78, 92, 110, 135];
const P_EI: [i32; 21] = [6, 12, 15, 18, 22, 26, 32, 37, 43, 50, 56, 62, 68, 78, 88, 100, 120, 140, 170, 195, 240];
// r and s on the fine steps (up to 3150 mm).
const R_EI: [i32; 41] = [10, 15, 19, 23, 23, 28, 28, 34, 34, 41, 43, 51, 54, 63, 65, 68, 77, 80, 84, 94, 98, 108, 114, 126, 132, 150, 155, 175, 185, 210, 220, 250, 260, 300, 330, 370, 400, 440, 460, 550, 580];
const S_EI: [i32; 41] = [14, 19, 23, 28, 28, 35, 35, 43, 43, 53, 59, 71, 79, 92, 100, 108, 122, 130, 140, 158, 170, 190, 208, 232, 252, 280, 310, 340, 380, 430, 470, 520, 580, 640, 720, 820, 920, 1000, 1100, 1250, 1400];

const MAX_SIZE: f64 = 3150.0;
/// Hole classes J..ZC use the clause 9 rules, which this layer applies up to 500 mm.
const HOLE_KS_MAX_SIZE: f64 = 500.0;

fn step(steps: &[f64], size: f64) -> Result<usize, &'static str> {
    if !(size > 0.0) || size > MAX_SIZE { return Err("DOMAIN"); }
    steps.iter().position(|&upper| size <= upper).ok_or("DOMAIN")
}

/// Standard tolerance ITgrade in micrometres.
fn it_value(size: f64, grade: u32) -> Result<f64, &'static str> {
    if !(1..=18).contains(&grade) { return Err("DOMAIN"); }
    // ISO 286-1 table 1 note 3: IT14..IT18 are not used up to 1 mm.
    if grade >= 14 && size <= 1.0 { return Err("DOMAIN"); }
    Ok(IT_TABLE[step(&IT_STEPS, size)?][grade as usize - 1])
}

fn grade_arg(v: &Value) -> Result<u32, &'static str> {
    let g = number(v)?;
    if g.fract() != 0.0 { return Err("TYPE"); }
    if !(1.0..=18.0).contains(&g) { return Err("DOMAIN"); }
    Ok(g as u32)
}

fn it_tolerance(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    Ok(json!(it_value(number(&args[0])?, grade_arg(&args[1])?)?))
}

/// A tolerance class such as `g6`, `H7`, `js6`, `JS7`: (letters, grade).
fn class(v: &Value) -> Result<(String, u32), &'static str> {
    let s = v.as_str().ok_or("TYPE")?.trim();
    let split = s.find(|c: char| c.is_ascii_digit()).ok_or("DOMAIN")?;
    let (letters, digits) = s.split_at(split);
    if letters.is_empty() || !letters.chars().all(|c| c.is_ascii_alphabetic()) { return Err("DOMAIN"); }
    let grade: u32 = digits.parse().map_err(|_| "DOMAIN")?;
    if !(1..=18).contains(&grade) { return Err("DOMAIN"); }
    Ok((letters.to_string(), grade))
}

/// Symmetric half tolerance for js/JS: ITn/2. ISO 286-1 table 2 note 2 allows
/// rounding odd IT7..IT11 values down to even, but the ISO 286-2 tables print
/// the exact halves (js7 for 18..30 mm is +-10.5), and those tables are
/// followed here.
fn js_half(it: f64, _grade: u32) -> f64 {
    it / 2.0
}

/// Shaft limit deviations `(es, ei)` in micrometres.
fn shaft(size: f64, letters: &str, grade: u32) -> Result<(f64, f64), &'static str> {
    let it = it_value(size, grade)?;
    let coarse = step(&IT_STEPS, size)?;
    let fine = step(&FINE_STEPS, size)?;
    let upper_from = |es: i32| (es as f64, es as f64 - it);
    let lower_from = |ei: i32| (ei as f64 + it, ei as f64);
    let small = |table: &[i32; 25]| -> Result<i32, &'static str> {
        // a and b are not used up to 1 mm; a, b, c stop at 500 mm.
        if size > 500.0 { return Err("DOMAIN"); }
        Ok(table[fine])
    };
    Ok(match letters {
        "a" | "b" if size <= 1.0 => return Err("DOMAIN"),
        "a" => upper_from(small(&A_ES)?),
        "b" => upper_from(small(&B_ES)?),
        "c" => upper_from(small(&C_ES)?),
        "d" => upper_from(D_ES[coarse]),
        "e" => upper_from(E_ES[coarse]),
        "f" => upper_from(F_ES[coarse]),
        "g" => upper_from(G_ES[coarse]),
        "h" => upper_from(0),
        "js" => { let h = js_half(it, grade); (h, -h) }
        "k" => lower_from(if (4..=7).contains(&grade) { K_EI_4_7[coarse] } else { 0 }),
        "m" => lower_from(M_EI[coarse]),
        "n" => lower_from(N_EI[coarse]),
        "p" => lower_from(P_EI[coarse]),
        "r" => lower_from(R_EI[fine]),
        "s" => lower_from(S_EI[fine]),
        _ => return Err("DOMAIN"),
    })
}

/// Hole limit deviations `(ES, EI)` in micrometres, by ISO 286-1 clause 9:
/// A..H mirror the shaft (EI = -es); K, M, N up to IT8 and P..ZC up to IT7
/// take ES = -ei + delta, delta = ITn - IT(n-1) (0 up to 3 mm); above those
/// grades ES = -ei, and N above IT8 is ES = 0 for sizes over 3 mm.
fn hole(size: f64, letters: &str, grade: u32) -> Result<(f64, f64), &'static str> {
    let it = it_value(size, grade)?;
    let lower = letters.to_ascii_lowercase();
    match letters {
        "A" | "B" | "C" | "D" | "E" | "F" | "G" | "H" => {
            let (es, _) = shaft(size, &lower, grade)?;
            let ei = -es;
            Ok((ei + it, ei))
        }
        "JS" => { let h = js_half(it, grade); Ok((h, -h)) }
        "K" | "M" | "N" | "P" | "R" | "S" => {
            if size > HOLE_KS_MAX_SIZE { return Err("DOMAIN"); }
            let delta_grades = if matches!(letters, "K" | "M" | "N") { 3..=8 } else { 3..=7 };
            let shaft_ei = match letters {
                // The hole K uses the shaft k value for IT4..IT7.
                "K" => if grade <= 8 { K_EI_4_7[step(&IT_STEPS, size)?] as f64 } else { 0.0 },
                _ => shaft(size, &lower, 7)?.1,
            };
            let es = if letters == "N" && grade > 8 && size > 3.0 {
                0.0
            } else if letters == "M" && grade == 6 && size > 250.0 && size <= 315.0 {
                // ISO 286-1 special case: M6 for 250..315 mm has ES = -9, not -11.
                -9.0
            } else if delta_grades.contains(&grade) {
                let delta = if size <= 3.0 { 0.0 } else { it - it_value(size, grade - 1)? };
                -shaft_ei + delta
            } else {
                -shaft_ei
            };
            Ok((es, es - it))
        }
        _ => Err("DOMAIN"),
    }
}

fn size_arg(v: &Value) -> Result<f64, &'static str> {
    let s = number(v)?;
    if s > 0.0 && s <= MAX_SIZE { Ok(s) } else { Err("DOMAIN") }
}

fn shaft_class(v: &Value) -> Result<(String, u32), &'static str> {
    let (l, g) = class(v)?;
    if l.chars().all(|c| c.is_ascii_lowercase()) { Ok((l, g)) } else { Err("DOMAIN") }
}

fn hole_class(v: &Value) -> Result<(String, u32), &'static str> {
    let (l, g) = class(v)?;
    if l.chars().all(|c| c.is_ascii_uppercase()) { Ok((l, g)) } else { Err("DOMAIN") }
}

fn shaft_limits(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let size = size_arg(&args[0])?;
    let (l, g) = shaft_class(&args[1])?;
    let (es, ei) = shaft(size, &l, g)?;
    Ok(json!([unsigned_zero(es), unsigned_zero(ei)]))
}

fn hole_limits(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let size = size_arg(&args[0])?;
    let (l, g) = hole_class(&args[1])?;
    let (es, ei) = hole(size, &l, g)?;
    Ok(json!([unsigned_zero(es), unsigned_zero(ei)]))
}

/// `-0.0` (from EI = -es with es = 0) printed as `0`.
fn unsigned_zero(x: f64) -> f64 {
    x + 0.0
}

/// Hole/shaft pair: limit deviations, maximum and minimum clearance (negative
/// values are interference) and the fit type.
fn fit(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let size = size_arg(&args[0])?;
    let (hl, hg) = hole_class(&args[1])?;
    let (sl, sg) = shaft_class(&args[2])?;
    let (hes, hei) = hole(size, &hl, hg)?;
    let (ses, sei) = shaft(size, &sl, sg)?;
    let (hes, hei, ses, sei) = (unsigned_zero(hes), unsigned_zero(hei), unsigned_zero(ses), unsigned_zero(sei));
    let max_clearance = unsigned_zero(hes - sei);
    let min_clearance = unsigned_zero(hei - ses);
    let kind = if min_clearance >= 0.0 {
        "clearance"
    } else if max_clearance <= 0.0 {
        "interference"
    } else {
        "transition"
    };
    Ok(json!({
        "hole_um": [hes, hei],
        "shaft_um": [ses, sei],
        "max_clearance_um": max_clearance,
        "min_clearance_um": min_clearance,
        "fit": kind,
    }))
}

// ---------------------------------------------------------------- tolerance stack

/// Linear stack of `[nominal, upper_deviation, lower_deviation]` or
/// `[nominal, upper_deviation, lower_deviation, direction]` (direction +1 adds,
/// -1 subtracts). Returns the nominal result, the worst-case `[max, min]` and
/// the root-sum-square `[max, min]` around the mean.
fn tolerance_stack(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 1)?;
    let dims = args[0].as_array().ok_or("TYPE")?;
    if dims.is_empty() { return Err("SHAPE"); }
    if dims.len() > 10_000 { return Err("LIMIT"); }
    let (mut nominal, mut max, mut min, mut mean, mut sq) = (0.0, 0.0, 0.0, 0.0, 0.0);
    for d in dims {
        let d = d.as_array().ok_or("TYPE")?;
        if d.len() != 3 && d.len() != 4 { return Err("SHAPE"); }
        let (n, up, lo) = (number(&d[0])?, number(&d[1])?, number(&d[2])?);
        let dir = if d.len() == 4 { number(&d[3])? } else { 1.0 };
        if dir != 1.0 && dir != -1.0 { return Err("DOMAIN"); }
        if up < lo { return Err("DOMAIN"); }
        nominal += dir * n;
        if dir > 0.0 { max += n + up; min += n + lo; } else { max -= n + lo; min -= n + up; }
        mean += dir * (n + (up + lo) / 2.0);
        sq += ((up - lo) / 2.0).powi(2);
    }
    let half = sq.sqrt();
    finite(&[nominal, max, min, mean, half])?;
    Ok(json!({
        "nominal": nominal,
        "worst_case": [max, min],
        "rss": [mean + half, mean - half],
    }))
}

// ---------------------------------------------------------------- inch fractions

fn gcd(a: u64, b: u64) -> u64 { if b == 0 { a } else { gcd(b, a % b) } }

/// Millimetres to the nearest inch fraction with denominator up to
/// `max_denominator` (a power of two from 2 to 1024): text such as `1-3/16"`,
/// the inch value of that text and the rounding error in millimetres. An exact
/// half rounds away from zero.
fn mm_to_inch_fraction(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 2)?;
    let mm = number(&args[0])?;
    let den = number(&args[1])?;
    if den.fract() != 0.0 || !(2.0..=1024.0).contains(&den) || (den as u64).count_ones() != 1 {
        return Err("DOMAIN");
    }
    let den = den as u64;
    let inches = mm / 25.4;
    let units = (inches.abs() * den as f64).round();
    if units > 1e12 { return Err("DOMAIN"); }
    let units = units as u64;
    let (whole, rest) = (units / den, units % den);
    let g = gcd(rest, den).max(1);
    let (num, d) = (rest / g, den / g);
    let sign = if inches < 0.0 && units > 0 { "-" } else { "" };
    let text = match (whole, num) {
        (w, 0) => format!("{sign}{w}\""),
        (0, n) => format!("{sign}{n}/{d}\""),
        (w, n) => format!("{sign}{w}-{n}/{d}\""),
    };
    let value = (units as f64 / den as f64) * if sign.is_empty() { 1.0 } else { -1.0 };
    Ok(json!({ "text": text, "inches": value, "error_mm": value * 25.4 - mm }))
}

/// Text such as `1-3/16"`, `1 3/16 in`, `3/16`, `2`, `1.5"` to millimetres.
fn inch_fraction_to_mm(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 1)?;
    let raw = args[0].as_str().ok_or("TYPE")?.trim();
    let mut s = raw.trim_end_matches('"').trim_end_matches("in").trim_end_matches("inch").trim().to_string();
    let negative = s.starts_with('-');
    if negative { s = s[1..].trim_start().to_string(); }
    let parse_frac = |t: &str| -> Result<f64, &'static str> {
        match t.split_once('/') {
            Some((n, d)) => {
                let (n, d): (f64, f64) = (n.trim().parse().map_err(|_| "DOMAIN")?, d.trim().parse().map_err(|_| "DOMAIN")?);
                if d <= 0.0 || n < 0.0 { return Err("DOMAIN"); }
                Ok(n / d)
            }
            None => {
                let x: f64 = t.trim().parse().map_err(|_| "DOMAIN")?;
                if x < 0.0 { Err("DOMAIN") } else { Ok(x) }
            }
        }
    };
    // "1-3/16" or "1 3/16": whole part and fraction.
    let inches = match s.split_once(|c: char| c == '-' || c == ' ') {
        Some((w, f)) if f.contains('/') => {
            let w: f64 = w.trim().parse().map_err(|_| "DOMAIN")?;
            if w < 0.0 { return Err("DOMAIN"); }
            w + parse_frac(f)?
        }
        _ => parse_frac(&s)?,
    };
    // inches * 254 / 10 keeps exact binary fractions such as 1-3/16 exact.
    let mm = inches * 254.0 / 10.0 * if negative { -1.0 } else { 1.0 };
    finite(&[mm])?;
    Ok(json!(mm))
}

// ---------------------------------------------------------------- degrees, minutes, seconds

/// Decimal degrees to degrees, minutes and seconds (seconds rounded to
/// 1e-6). The sign is reported separately so that -0 deg 30' is expressible.
fn deg_to_dms(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 1)?;
    let deg = number(&args[0])?;
    let negative = deg < 0.0;
    let micro = (deg.abs() * 3_600_000_000.0).round();
    if micro > 9e15 { return Err("DOMAIN"); }
    let micro = micro as u64;
    let d = micro / 3_600_000_000;
    let m = (micro / 60_000_000) % 60;
    let s = (micro % 60_000_000) as f64 / 1_000_000.0;
    let sign = if negative && micro > 0 { "-" } else { "" };
    let text = format!("{sign}{d}\u{b0}{m}'{s}\"");
    Ok(json!({ "negative": negative && micro > 0, "degrees": d, "minutes": m, "seconds": s, "text": text }))
}

/// Degrees, minutes and seconds to decimal degrees. Minutes and seconds must
/// be in 0..60; a negative value in any component makes the angle negative.
fn dms_to_deg(args: &[Value]) -> Result<Value, &'static str> {
    need(args, 3)?;
    let (d, m, s) = (number(&args[0])?, number(&args[1])?, number(&args[2])?);
    if m.abs() >= 60.0 || s.abs() >= 60.0 { return Err("DOMAIN"); }
    let magnitude = d.abs() + m.abs() / 60.0 + s.abs() / 3600.0;
    let negative = d < 0.0 || m < 0.0 || s < 0.0 || (d == 0.0 && d.is_sign_negative());
    Ok(json!(if negative { -magnitude } else { magnitude }))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("dispatched")
    }

    #[test]
    fn it_table_follows_the_decade_rule() {
        // Every fifth grade is ten times larger (ISO 286-1 9.1). The printed
        // table keeps this exactly from IT7 on; IT6 -> IT11 holds everywhere
        // except 3..6 mm, where the standard prints IT6 = 8 and IT11 = 75.
        for (i, row) in IT_TABLE.iter().enumerate() {
            for g in 5..13 {
                if g == 5 && i == 1 {
                    assert_eq!((row[5], row[10]), (8.0, 75.0));
                    continue;
                }
                assert!((row[g + 5] - 10.0 * row[g]).abs() < 1e-9, "{row:?} grade {}", g + 1);
            }
        }
        assert_eq!(run("cad.it_tolerance", json!([25, 7])).unwrap(), json!(21.0));
        assert_eq!(run("cad.it_tolerance", json!([30, 7])).unwrap(), json!(21.0), "30 is in 18..30");
        assert_eq!(run("cad.it_tolerance", json!([30.001, 7])).unwrap(), json!(25.0));
        assert_eq!(run("cad.it_tolerance", json!([0.5, 14])), Err("DOMAIN"));
        assert_eq!(run("cad.it_tolerance", json!([4000, 7])), Err("DOMAIN"));
    }

    #[test]
    fn common_classes_match_iso_286_2() {
        // Values printed in ISO 286-2 for 25 mm (18..30) and 40 mm (30..40).
        let shaft = |size: f64, c: &str| run("cad.shaft_limits", json!([size, c])).unwrap();
        let hole = |size: f64, c: &str| run("cad.hole_limits", json!([size, c])).unwrap();
        assert_eq!(shaft(25.0, "g6"), json!([-7.0, -20.0]));
        assert_eq!(shaft(25.0, "h6"), json!([0.0, -13.0]));
        assert_eq!(shaft(25.0, "k6"), json!([15.0, 2.0]));
        assert_eq!(shaft(25.0, "m6"), json!([21.0, 8.0]));
        assert_eq!(shaft(25.0, "n6"), json!([28.0, 15.0]));
        assert_eq!(shaft(25.0, "p6"), json!([35.0, 22.0]));
        assert_eq!(shaft(25.0, "r6"), json!([41.0, 28.0]));
        assert_eq!(shaft(25.0, "s6"), json!([48.0, 35.0]));
        assert_eq!(shaft(25.0, "f7"), json!([-20.0, -41.0]));
        assert_eq!(shaft(25.0, "js6"), json!([6.5, -6.5]));
        assert_eq!(shaft(25.0, "js7"), json!([10.5, -10.5]));
        assert_eq!(hole(282.5, "M6"), json!([-9.0, -41.0]), "ISO 286-1 special case");
        assert_eq!(hole(100.0, "E8"), json!([126.0, 72.0]), "72 + IT8 54; one scanned copy prints 125");
        assert_eq!(shaft(35.0, "g6"), json!([-9.0, -25.0]));
        assert_eq!(hole(25.0, "H7"), json!([21.0, 0.0]));
        assert_eq!(hole(25.0, "G7"), json!([28.0, 7.0]));
        assert_eq!(hole(25.0, "K7"), json!([6.0, -15.0]));
        assert_eq!(hole(25.0, "M7"), json!([0.0, -21.0]));
        assert_eq!(hole(25.0, "N7"), json!([-7.0, -28.0]));
        assert_eq!(hole(25.0, "P7"), json!([-14.0, -35.0]));
        assert_eq!(hole(25.0, "S7"), json!([-27.0, -48.0]));
        assert_eq!(hole(25.0, "N9"), json!([0.0, -52.0]));
    }

    #[test]
    fn fits() {
        let f = run("cad.fit", json!([25, "H7", "g6"])).unwrap();
        assert_eq!(f["fit"], "clearance");
        assert_eq!(f["max_clearance_um"], json!(41.0));
        assert_eq!(f["min_clearance_um"], json!(7.0));
        assert_eq!(run("cad.fit", json!([25, "H7", "k6"])).unwrap()["fit"], "transition");
        // H holes have EI = 0, never printed as -0.
        assert_eq!(run("cad.hole_limits", json!([25, "H7"])).unwrap().to_string(), "[21.0,0.0]");
        assert!(!run("cad.fit", json!([25, "H7", "h6"])).unwrap().to_string().contains("-0.0"));
        assert_eq!(run("cad.fit", json!([25, "H7", "s6"])).unwrap()["fit"], "interference");
        assert_eq!(run("cad.fit", json!([25, "h7", "g6"])), Err("DOMAIN"));
        assert_eq!(run("cad.shaft_limits", json!([25, "x6"])), Err("DOMAIN"));
        assert_eq!(run("cad.shaft_limits", json!([0.5, "a11"])), Err("DOMAIN"));
    }

    #[test]
    fn stacks_fractions_and_angles() {
        let st = run("cad.tolerance_stack", json!([[[10, 0.1, -0.1], [20, 0.2, -0.2], [5, 0.05, -0.05, -1]]])).unwrap();
        assert_eq!(st["nominal"], json!(25.0));
        let wc = st["worst_case"].as_array().unwrap();
        assert!((wc[0].as_f64().unwrap() - 25.35).abs() < 1e-12 && (wc[1].as_f64().unwrap() - 24.65).abs() < 1e-12);
        let rss = st["rss"].as_array().unwrap();
        let half = (0.01f64 + 0.04 + 0.0025).sqrt();
        assert!((rss[0].as_f64().unwrap() - (25.0 + half)).abs() < 1e-12);

        let f = run("unit.mm_to_inch_fraction", json!([30.1625, 16])).unwrap();
        assert_eq!(f["text"], "1-3/16\"");
        assert_eq!(run("unit.mm_to_inch_fraction", json!([12.7, 64])).unwrap()["text"], "1/2\"");
        assert_eq!(run("unit.mm_to_inch_fraction", json!([25.4, 8])).unwrap()["text"], "1\"");
        assert_eq!(run("unit.mm_to_inch_fraction", json!([1, 10])), Err("DOMAIN"));
        assert_eq!(run("unit.inch_fraction_to_mm", json!(["1-3/16\""])).unwrap(), json!(30.1625));
        assert_eq!(run("unit.inch_fraction_to_mm", json!(["1 3/16 in"])).unwrap(), json!(30.1625));
        assert_eq!(run("unit.inch_fraction_to_mm", json!(["3/4"])).unwrap(), json!(19.05));
        assert_eq!(run("unit.inch_fraction_to_mm", json!(["x/4"])), Err("DOMAIN"));

        let d = run("unit.deg_to_dms", json!([12.5042])).unwrap();
        assert_eq!((d["degrees"].clone(), d["minutes"].clone()), (json!(12), json!(30)));
        assert!((d["seconds"].as_f64().unwrap() - 15.12).abs() < 1e-6);
        assert_eq!(run("unit.deg_to_dms", json!([-0.5])).unwrap()["text"], "-0\u{b0}30'0\"");
        assert!((run("unit.dms_to_deg", json!([12, 30, 15.12])).unwrap().as_f64().unwrap() - 12.5042).abs() < 1e-12);
        assert_eq!(run("unit.dms_to_deg", json!([0, -30, 0])).unwrap(), json!(-0.5));
        assert_eq!(run("unit.dms_to_deg", json!([1, 60, 0])), Err("DOMAIN"));
    }
}
