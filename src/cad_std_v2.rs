//! Theme v2.13: CAD standards and mechanical design (`cad.*`).
//!
//! Gear geometry follows ISO 21771 with the ISO 53 basic rack profile A
//! (addendum 1.0 m, dedendum 1.25 m, root radius 0.38 m). Table-driven
//! operations read `crate::cad_tables_v2`, generated from the reconciled,
//! cited transcriptions in `full_audit/standards/` (see docs/THEME_CAD_STANDARDS.md).

use crate::cad_tables_v2::{
    BEARING_DMP, DELTA, FD_UPPER, GEAR_MODULES, HOLE_FD, IT_UM, IT_UPPER, KEYS, SHAFT_FD, THREAD_FD, THREAD_PITCHES,
    THREAD_TD, THREAD_TD1, THREAD_TD2_EXTERNAL, THREAD_TD2_INTERNAL,
};
use serde_json::{json, Map, Value};
use std::f64::consts::PI;

// ---------------------------------------------------------------- ISO 286-1, full tables

/// The v1.5 layer (`cad_std_v15`) answers first and every value it gives for a
/// class the ISO 286-1 tables define is kept byte for byte. Requests it rejects
/// with DOMAIN or TYPE (letters, grades or sizes it does not cover) are
/// answered from the full tables. Classes the tables leave undefined (a blank
/// cell, a footnote, no delta printed for IT1/IT2) are DOMAIN even where v1.5
/// answered them (v2.13 behaviour change). When the full tables recognise the
/// request (a valid size and grade or class) their error is reported, else the
/// v1.5 error stands.
fn iso286(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let frozen = crate::cad_std_v15::execute(op, args)?;
    match frozen {
        Err(code @ ("DOMAIN" | "TYPE")) => Some(match iso286_full(op, args) {
            Err(e) if !recognised(op, args) => Err(if e == "DOMAIN" { code } else { e }),
            other => other,
        }),
        Ok(v) if op != "cad.it_tolerance" && defined_by_tables(op, args) == Some(false) => {
            let _ = v;
            Some(Err("DOMAIN"))
        }
        other => Some(other),
    }
}

/// Whether the full tables accept the size and the grade or classes as well formed.
fn recognised(op: &str, args: &[Value]) -> bool {
    let Some(size) = args.first().and_then(Value::as_f64) else { return false };
    if !(size > 0.0 && size <= 3150.0) {
        return false;
    }
    match (op, args.len()) {
        ("cad.it_tolerance", 2) => it_grade(&args[1]).is_ok(),
        ("cad.shaft_limits", 2) => parse_class(&args[1], false).is_ok(),
        ("cad.hole_limits", 2) => parse_class(&args[1], true).is_ok(),
        ("cad.fit", 3) => parse_class(&args[1], true).is_ok() && parse_class(&args[2], false).is_ok(),
        _ => false,
    }
}

/// For a request v1.5 answered: Some(false) when a class it names is one the
/// full tables leave undefined at that size.
fn defined_by_tables(op: &str, args: &[Value]) -> Option<bool> {
    let size = args.first()?.as_f64()?;
    let check = |v: &Value, hole: bool| -> Option<bool> {
        let (letters, grade) = parse_class(v, hole).ok()?;
        let full = if hole { hole_full(size, &letters, grade) } else { shaft_full(size, &letters, grade) };
        Some(full != Err("DOMAIN"))
    };
    match op {
        "cad.shaft_limits" => check(args.get(1)?, false),
        "cad.hole_limits" => check(args.get(1)?, true),
        "cad.fit" => Some(check(args.get(1)?, true)? && check(args.get(2)?, false)?),
        _ => None,
    }
}

fn iso286_full(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    match op {
        "cad.it_tolerance" => {
            if args.len() != 2 {
                return Err("ARG");
            }
            let size = size_arg(&args[0])?;
            Ok(json!(it_um(size, it_grade(&args[1])?)?))
        }
        "cad.shaft_limits" | "cad.hole_limits" => {
            if args.len() != 2 {
                return Err("ARG");
            }
            let size = size_arg(&args[0])?;
            let (es, ei) = if op == "cad.shaft_limits" { shaft_side(size, &args[1])? } else { hole_side(size, &args[1])? };
            Ok(json!([es + 0.0, ei + 0.0]))
        }
        _ => {
            if args.len() != 3 {
                return Err("ARG");
            }
            let size = size_arg(&args[0])?;
            let (hes, hei) = hole_side(size, &args[1])?;
            let (ses, sei) = shaft_side(size, &args[2])?;
            let (hes, hei, ses, sei) = (hes + 0.0, hei + 0.0, ses + 0.0, sei + 0.0);
            let max_clearance = hes - sei + 0.0;
            let min_clearance = hei - ses + 0.0;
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
    }
}

/// One side of a fit: the v1.5 answer when it has one, else the full tables.
fn shaft_side(size: f64, class: &Value) -> Result<(f64, f64), &'static str> {
    if let Some(Ok(v)) = crate::cad_std_v15::execute("cad.shaft_limits", &[json!(size), class.clone()]) {
        return Ok((v[0].as_f64().ok_or("INTERNAL")?, v[1].as_f64().ok_or("INTERNAL")?));
    }
    let (letters, grade) = parse_class(class, false)?;
    shaft_full(size, &letters, grade)
}

fn hole_side(size: f64, class: &Value) -> Result<(f64, f64), &'static str> {
    if let Some(Ok(v)) = crate::cad_std_v15::execute("cad.hole_limits", &[json!(size), class.clone()]) {
        return Ok((v[0].as_f64().ok_or("INTERNAL")?, v[1].as_f64().ok_or("INTERNAL")?));
    }
    let (letters, grade) = parse_class(class, true)?;
    hole_full(size, &letters, grade)
}

fn size_arg(v: &Value) -> Result<f64, &'static str> {
    let s = num(v)?;
    if s > 0.0 && s <= 3150.0 { Ok(s) } else { Err("DOMAIN") }
}

/// Grade index into IT_UM: IT01 -> 0, IT0 -> 1, ITn -> n + 1. Accepts a
/// whole number 0..18 or a string "IT01", "IT0", "IT7", "01", "7".
fn it_grade(v: &Value) -> Result<usize, &'static str> {
    if let Some(g) = v.as_f64() {
        if !g.is_finite() {
            return Err("NONFINITE");
        }
        if g.fract() != 0.0 || !(0.0..=18.0).contains(&g) {
            return Err("DOMAIN");
        }
        return Ok(g as usize + 1);
    }
    let s = v.as_str().ok_or("TYPE")?.trim();
    let digits = s.strip_prefix("IT").or_else(|| s.strip_prefix("it")).unwrap_or(s);
    match digits {
        "01" => Ok(0),
        "0" => Ok(1),
        d if !d.is_empty() && !d.starts_with('0') && d.chars().all(|c| c.is_ascii_digit()) => {
            let n: usize = d.parse().map_err(|_| "DOMAIN")?;
            if (1..=18).contains(&n) { Ok(n + 1) } else { Err("DOMAIN") }
        }
        _ => Err("DOMAIN"),
    }
}

fn step(upper: &[f64], size: f64) -> Result<usize, &'static str> {
    upper.iter().position(|&u| size <= u).ok_or("DOMAIN")
}

/// IT value in micrometres for a grade index (see it_grade).
fn it_um(size: f64, gi: usize) -> Result<f64, &'static str> {
    // ISO 286-1 table 1 note: IT14..IT18 are not used up to 1 mm.
    if gi >= 15 && size <= 1.0 {
        return Err("DOMAIN");
    }
    let v = IT_UM[step(&IT_UPPER, size)?][gi];
    if v.is_nan() { Err("DOMAIN") } else { Ok(v) }
}

/// A class such as g6, H7, js6, ZA9 (grades 1..18); `hole` selects upper case.
fn parse_class(v: &Value, hole: bool) -> Result<(String, u32), &'static str> {
    let s = v.as_str().ok_or("TYPE")?.trim();
    let split = s.find(|c: char| c.is_ascii_digit()).ok_or("DOMAIN")?;
    let (letters, digits) = s.split_at(split);
    let case_ok = if hole { letters.chars().all(|c| c.is_ascii_uppercase()) } else { letters.chars().all(|c| c.is_ascii_lowercase()) };
    if letters.is_empty() || !case_ok || digits.starts_with('0') || !digits.chars().all(|c| c.is_ascii_digit()) {
        return Err("DOMAIN");
    }
    let grade: u32 = digits.parse().map_err(|_| "DOMAIN")?;
    if !(1..=18).contains(&grade) {
        return Err("DOMAIN");
    }
    Ok((letters.to_string(), grade))
}

fn shaft_col(name: &str, row: usize) -> Result<i32, &'static str> {
    let col = SHAFT_FD.iter().find(|(n, _)| *n == name).ok_or("DOMAIN")?;
    col.1[row].ok_or("DOMAIN")
}

fn hole_col(name: &str, row: usize) -> Result<(i32, bool), &'static str> {
    let col = HOLE_FD.iter().find(|(n, _)| *n == name).ok_or("DOMAIN")?;
    col.1[row].ok_or("DOMAIN")
}

/// Shaft (es, ei) in micrometres from ISO 286-1 table 2.
fn shaft_full(size: f64, letters: &str, grade: u32) -> Result<(f64, f64), &'static str> {
    let it = it_um(size, grade as usize + 1)?;
    let row = step(&FD_UPPER, size)?;
    match letters {
        // footnote 1: a and b are not used up to 1 mm
        "a" | "b" if size <= 1.0 => Err("DOMAIN"),
        "a" | "b" | "c" | "cd" | "d" | "e" | "ef" | "f" | "fg" | "g" | "h" => {
            let es = shaft_col(letters, row)? as f64;
            Ok((es, es - it))
        }
        "js" => Ok((it / 2.0, -it / 2.0)),
        "j" => {
            let col = match grade {
                5 | 6 => "j_IT5_IT6",
                7 => "j_IT7",
                8 => "j_IT8",
                _ => return Err("DOMAIN"),
            };
            let ei = shaft_col(col, row)? as f64;
            Ok((ei + it, ei))
        }
        "k" => {
            let col = if (4..=7).contains(&grade) { "k_IT4_to_IT7" } else { "k_upto_IT3_and_above_IT7" };
            let ei = shaft_col(col, row)? as f64;
            Ok((ei + it, ei))
        }
        "m" | "n" | "p" | "r" | "s" | "t" | "u" | "v" | "x" | "y" | "z" | "za" | "zb" | "zc" => {
            let ei = shaft_col(letters, row)? as f64;
            Ok((ei + it, ei))
        }
        _ => Err("DOMAIN"),
    }
}

/// Hole (ES, EI) in micrometres from ISO 286-1 table 3 and its delta columns.
fn hole_full(size: f64, letters: &str, grade: u32) -> Result<(f64, f64), &'static str> {
    let it = it_um(size, grade as usize + 1)?;
    let row = step(&FD_UPPER, size)?;
    let with_delta = |(v, adds): (i32, bool)| -> Result<f64, &'static str> {
        if !adds {
            return Ok(v as f64);
        }
        // the delta columns cover IT3..IT8 only
        if !(3..=8).contains(&grade) {
            return Err("DOMAIN");
        }
        // Above 500 mm table 3 prints no delta: ES = -ei there, as ISO 286-2
        // prints it (P6 for 500-630 mm is -78 / -122, P7 -78 / -148)
        if size > 500.0 {
            return Ok(v as f64);
        }
        let delta = DELTA[row][grade as usize - 3];
        if delta.is_nan() {
            return Err("DOMAIN");
        }
        Ok(v as f64 + delta)
    };
    match letters {
        "A" | "B" if size <= 1.0 => Err("DOMAIN"),
        "A" | "B" | "C" | "CD" | "D" | "E" | "EF" | "F" | "FG" | "G" | "H" => {
            let ei = hole_col(letters, row)?.0 as f64;
            Ok((ei + it, ei))
        }
        "JS" => Ok((it / 2.0, -it / 2.0)),
        "J" => {
            let col = match grade {
                6 => "J_IT6",
                7 => "J_IT7",
                8 => "J_IT8",
                _ => return Err("DOMAIN"),
            };
            let es = hole_col(col, row)?.0 as f64;
            Ok((es, es - it))
        }
        "K" | "M" | "N" => {
            // footnote 5: N above IT8 is not used up to 1 mm
            if letters == "N" && grade > 8 && size <= 1.0 {
                return Err("DOMAIN");
            }
            // footnote 4: M6 from 250 to 315 mm has ES = -9
            if letters == "M" && grade == 6 && size > 250.0 && size <= 315.0 {
                return Ok((-9.0, -9.0 - it));
            }
            let col = format!("{letters}_{}", if grade <= 8 { "upto_IT8" } else { "above_IT8" });
            let es = with_delta(hole_col(&col, row)?)?;
            Ok((es, es - it))
        }
        "P" | "R" | "S" | "T" | "U" | "V" | "X" | "Y" | "Z" | "ZA" | "ZB" | "ZC" => {
            let (v, _) = hole_col(letters, row)?;
            // up to IT7 the table prints "values above IT7 increased by delta"
            let es = if grade <= 7 { with_delta((v, true))? } else { v as f64 };
            Ok((es, es - it))
        }
        _ => Err("DOMAIN"),
    }
}

// ---------------------------------------------------------------- ISO 965-1 / ISO 261 threads

/// Micrometres to millimetres, formed once from a micrometre total.
fn mm(um: f64) -> f64 {
    um / 1000.0
}

/// "M12" or "M12x1.25" (x or X, optional spaces): (d, pitch, given pitch?).
fn designation(v: &Value) -> Result<(f64, f64), &'static str> {
    let s = v.as_str().ok_or("TYPE")?.trim();
    let body = s.strip_prefix('M').or_else(|| s.strip_prefix('m')).ok_or("DOMAIN")?;
    let mut parts = body.splitn(2, ['x', 'X', '×']);
    let d: f64 = parts.next().unwrap_or("").trim().parse().map_err(|_| "DOMAIN")?;
    if !(d.is_finite() && d > 0.0) {
        return Err("DOMAIN");
    }
    let pitch = match parts.next() {
        Some(p) => p.trim().parse::<f64>().map_err(|_| "DOMAIN")?,
        None => {
            let row = THREAD_PITCHES.iter().find(|r| r.0 == d).ok_or("DOMAIN")?;
            if row.2.is_nan() {
                return Err("DOMAIN"); // no coarse pitch printed for this diameter
            }
            row.2
        }
    };
    if !(pitch.is_finite() && pitch > 0.0) {
        return Err("DOMAIN");
    }
    Ok((d, pitch))
}

/// "6g", "6H", or pitch-diameter class then crest class, "5g6g" / "5H6H".
fn thread_class(v: &Value) -> Result<(u32, char, u32, char), &'static str> {
    let s = v.as_str().ok_or("TYPE")?.trim();
    let b = s.as_bytes();
    let one = |i: usize| -> Option<(u32, char)> {
        let g = (*b.get(i)? as char).to_digit(10)?;
        let pos = *b.get(i + 1)? as char;
        Some((g, pos))
    };
    let (pg, pp) = one(0).ok_or("DOMAIN")?;
    let (cg, cp) = match s.len() {
        2 => (pg, pp),
        4 => one(2).ok_or("DOMAIN")?,
        _ => return Err("DOMAIN"),
    };
    if !"efghGH".contains(pp) || pp.is_ascii_uppercase() != cp.is_ascii_uppercase() || !"efghGH".contains(cp) {
        return Err("DOMAIN");
    }
    Ok((pg, pp, cg, cp))
}

fn by_pitch<const N: usize>(table: &[(f64, [Option<i32>; N])], pitch: f64) -> Result<[Option<i32>; N], &'static str> {
    table.iter().find(|r| r.0 == pitch).map(|r| r.1).ok_or("DOMAIN")
}

fn pick(row: &[Option<i32>], index: Option<usize>) -> Result<f64, &'static str> {
    index.and_then(|i| row.get(i).copied().flatten()).map(|v| v as f64).ok_or("DOMAIN")
}

/// Pitch diameter tolerance from table 5 or 6: the step containing d, then the pitch.
fn td2(table: &[(f64, f64, f64, [Option<i32>; 7])], d: f64, pitch: f64, index: Option<usize>) -> Result<f64, &'static str> {
    let row = table.iter().find(|r| d > r.0 && d <= r.1 && r.2 == pitch).ok_or("DOMAIN")?;
    pick(&row.3, index)
}

fn td2_internal(d: f64, pitch: f64, grade: u32) -> Result<f64, &'static str> {
    let row = THREAD_TD2_INTERNAL.iter().find(|r| d > r.0 && d <= r.1 && r.2 == pitch).ok_or("DOMAIN")?;
    pick(&row.3, (4..=8).contains(&grade).then(|| grade as usize - 4))
}

/// cad.thread_limits(designation, class): ISO 965-1 limits in mm of an ISO
/// general purpose metric thread (basic profile ISO 68-1 / ISO 724: H = sqrt(3)/2 P,
/// d2 = d - 3/4 H, d1 = d - 5/4 H). External classes (e, f, g, h) give major and
/// pitch diameter limits; internal (G, H) give minor and pitch diameter limits
/// and the minimum major diameter.
fn thread_limits(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 2 {
        return Err("ARG");
    }
    let (d, p) = designation(&args[0])?;
    let (pg, pp, cg, cp) = thread_class(&args[1])?;
    if pp != cp {
        return Err("DOMAIN"); // one tolerance position per thread
    }
    let fd = by_pitch(&THREAD_FD, p)?;
    let h = 3f64.sqrt() / 2.0 * p;
    let d2 = d - 0.75 * h;
    let d1 = d - 1.25 * h;
    let pos = "efghGH".find(pp).unwrap();
    let dev = pick(&fd, Some(pos))?; // es (external) or EI (internal), um
    let basic = json!({"major": d, "pitch_diameter": d2, "minor": d1});
    if pp.is_ascii_lowercase() {
        let td2v = td2(&THREAD_TD2_EXTERNAL, d, p, (3..=9).contains(&pg).then(|| pg as usize - 3))?;
        let tdv = pick(&by_pitch(&THREAD_TD, p)?, match cg { 4 => Some(0), 6 => Some(1), 8 => Some(2), _ => None })?;
        Ok(json!({
            "pitch": p,
            "basic": basic,
            "es_um": dev,
            "major_diameter": [mm(d * 1000.0 + dev), mm(d * 1000.0 + dev - tdv)],
            "pitch_diameter": [d2 + mm(dev), d2 + mm(dev - td2v)],
            "td_um": tdv,
            "td2_um": td2v,
        }))
    } else {
        let td2v = td2_internal(d, p, pg)?;
        let td1v = pick(&by_pitch(&THREAD_TD1, p)?, (4..=8).contains(&cg).then(|| cg as usize - 4))?;
        Ok(json!({
            "pitch": p,
            "basic": basic,
            "ei_um": dev,
            "minor_diameter": [d1 + mm(dev + td1v), d1 + mm(dev)],
            "pitch_diameter": [d2 + mm(dev + td2v), d2 + mm(dev)],
            "major_diameter_min": mm(d * 1000.0 + dev),
            "td1_um": td1v,
            "td2_um": td2v,
        }))
    }
}

/// cad.thread_pitches(diameter): the ISO 261 coarse and fine pitches printed for a
/// nominal diameter, its choice column (1st, 2nd, 3rd) and pitches to be avoided.
fn thread_pitches(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 1 {
        return Err("ARG");
    }
    let d = num(&args[0])?;
    let row = THREAD_PITCHES.iter().find(|r| r.0 == d).ok_or("DOMAIN")?;
    Ok(json!({
        "diameter": d,
        "choice": row.1,
        "coarse": if row.2.is_nan() { Value::Null } else { json!(row.2) },
        "fine": row.3,
        "avoid": row.4,
    }))
}

// ---------------------------------------------------------------- IS 2048 parallel keys

fn key_row(args: &[Value]) -> Result<&'static [f64; 28], &'static str> {
    let d = num(&args[0])?;
    // steps are "over lower up to and including upper"
    KEYS.iter().find(|r| d > r.0 && d <= r.1).map(|r| &r.2).ok_or("DOMAIN")
}

fn range(lo: f64, hi: f64) -> Value {
    if lo.is_nan() || hi.is_nan() { Value::Null } else { json!([lo, hi]) }
}

/// cad.parallel_key(shaft_diameter): IS 2048 key section and keyway depths in mm.
fn parallel_key(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 1 {
        return Err("ARG");
    }
    let k = key_row(args)?;
    Ok(json!({
        "b": k[0],
        "h": k[1],
        "b_tolerance": [k[2], k[3]],
        "h_tolerance": [k[4], k[5]],
        "chamfer": range(k[6], k[7]),
        "length_range": range(k[8], k[9]),
        "shaft_depth_t1": k[20],
        "t1_tolerance": [k[21], k[22]],
        "hub_depth_t2": k[23],
        "t2_tolerance": [k[24], k[25]],
        "keyway_radius": range(k[26], k[27]),
    }))
}

/// cad.keyway_limits(shaft_diameter, fit): keyway width limits in mm for an IS 2048
/// fit: running (free: shaft H9, hub D10), light drive (normal: N9, Js9) or
/// force (close: P9, P9).
fn keyway_limits(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 2 {
        return Err("ARG");
    }
    let k = key_row(args)?;
    let fit = args[1].as_str().ok_or("TYPE")?.trim().to_ascii_lowercase();
    let (shaft, hub, classes) = match fit.replace([' ', '-'], "_").as_str() {
        "running" | "free" => ((k[10], k[11]), (k[12], k[13]), ["H9", "D10"]),
        "light_drive" | "normal" => ((k[14], k[15]), (k[16], k[17]), ["N9", "JS9"]),
        "force" | "close" => ((k[18], k[19]), (k[18], k[19]), ["P9", "P9"]),
        _ => return Err("DOMAIN"),
    };
    let b = k[0];
    let lim = |(up, lo): (f64, f64)| json!([(b * 1e4 + up * 1e4).round() / 1e4, (b * 1e4 + lo * 1e4).round() / 1e4]);
    Ok(json!({
        "b": b,
        "shaft_keyway_width": lim(shaft),
        "hub_keyway_width": lim(hub),
        "classes": {"shaft": classes[0], "hub": classes[1]},
    }))
}

// ---------------------------------------------------------------- ISO 492 bearings

fn ring_arg(v: &Value) -> Result<bool, &'static str> {
    match v.as_str().ok_or("TYPE")?.trim().to_ascii_lowercase().as_str() {
        "inner" | "bore" => Ok(true),
        "outer" | "outside" => Ok(false),
        _ => Err("DOMAIN"),
    }
}

/// Mean diameter deviation (high, low) in um of a normal-class radial bearing ring.
fn dmp(inner: bool, d: f64) -> Result<(f64, f64), &'static str> {
    // the first step includes its lower limit (0.6 mm for the bore)
    let first = BEARING_DMP.iter().find(|r| r.0 == inner).ok_or("INTERNAL")?.1;
    BEARING_DMP
        .iter()
        .find(|r| r.0 == inner && (d > r.1 || (d == first && r.1 == first)) && d <= r.2)
        .map(|r| (r.3 as f64, r.4 as f64))
        .ok_or("DOMAIN")
}

/// cad.bearing_tolerance(diameter, ring): ISO 492 normal class mean bore (inner)
/// or outside (outer) diameter deviation in um.
fn bearing_tolerance(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 2 {
        return Err("ARG");
    }
    let d = positive(&args[0])?;
    let inner = ring_arg(&args[1])?;
    let (hi, lo) = dmp(inner, d)?;
    Ok(json!({"deviation_um": [hi, lo], "ring": if inner { "inner" } else { "outer" }}))
}

/// cad.bearing_fit(diameter, class): a normal-class bearing ring with an ISO 286
/// shaft (lower-case class, against the inner ring bore) or housing bore
/// (upper-case class, against the outer ring). Clearance in um, negative is
/// interference, as cad.fit reports it.
fn bearing_fit(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 2 {
        return Err("ARG");
    }
    let d = positive(&args[0])?;
    let s = args[1].as_str().ok_or("TYPE")?;
    let shaft = s.trim().chars().next().is_some_and(|c| c.is_ascii_lowercase());
    let (hi, lo) = dmp(shaft, d)?;
    let (up, low) = if shaft { shaft_side(size_arg(&args[0])?, &args[1])? } else { hole_side(size_arg(&args[0])?, &args[1])? };
    // bore (inner ring) against shaft, or housing bore against outer ring
    let (max_c, min_c) = if shaft { (hi - low, lo - up) } else { (up - lo, low - hi) };
    let (max_c, min_c) = (max_c + 0.0, min_c + 0.0);
    let kind = if min_c >= 0.0 { "clearance" } else if max_c <= 0.0 { "interference" } else { "transition" };
    Ok(json!({
        "ring_um": [hi, lo],
        if shaft { "shaft_um" } else { "housing_um" }: [up + 0.0, low + 0.0],
        "max_clearance_um": max_c,
        "min_clearance_um": min_c,
        "fit": kind,
    }))
}

// ---------------------------------------------------------------- gears

/// cad.gear_module(module): the nearest ISO 54 modules (series I preferred) and
/// whether the value is itself standard.
fn gear_module(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() != 1 {
        return Err("ARG");
    }
    let m = positive(&args[0])?;
    let nearest = |series: Option<u8>| -> f64 {
        let mut best = f64::NAN;
        for &(v, s, _) in GEAR_MODULES.iter() {
            if series.is_some_and(|x| x != s) {
                continue;
            }
            // ties go to the larger module
            if best.is_nan() || (v - m).abs() < (best - m).abs() || ((v - m).abs() == (best - m).abs() && v > best) {
                best = v;
            }
        }
        best
    };
    let exact = GEAR_MODULES.iter().find(|r| r.0 == m);
    Ok(json!({
        "standard": exact.is_some(),
        "series": exact.map(|r| if r.1 == 1 { "I" } else { "II" }),
        "avoid": exact.is_some_and(|r| r.2),
        "nearest": nearest(None),
        "nearest_series_I": nearest(Some(1)),
    }))
}

/// ISO 53 basic rack profile A, in multiples of the module.
const RACK_ADDENDUM: f64 = 1.0;
const RACK_DEDENDUM: f64 = 1.25;
const MAX_TEETH: f64 = 100_000.0;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "cad.it_tolerance" | "cad.shaft_limits" | "cad.hole_limits" | "cad.fit" => return iso286(op, args),
        "cad.thread_limits" => thread_limits(args),
        "cad.thread_pitches" => thread_pitches(args),
        "cad.parallel_key" => parallel_key(args),
        "cad.keyway_limits" => keyway_limits(args),
        "cad.bearing_tolerance" => bearing_tolerance(args),
        "cad.bearing_fit" => bearing_fit(args),
        "cad.gear_module" => gear_module(args),
        "cad.gear_geometry" => gear_geometry(args),
        "cad.gear_center_distance" => gear_center_distance(args),
        _ => return None,
    };
    Some(result)
}

fn num(v: &Value) -> Result<f64, &'static str> {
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

fn object(fields: Vec<(&str, Value)>) -> Value {
    let mut m = Map::new();
    for (k, v) in fields {
        m.insert(k.to_string(), v);
    }
    Value::Object(m)
}

/// A tooth count: a whole number from 1 to 100,000 (TYPE for a non-number,
/// DOMAIN for a fraction or out of range).
fn teeth(v: &Value) -> Result<f64, &'static str> {
    let z = num(v)?;
    if z.fract() != 0.0 || !(1.0..=MAX_TEETH).contains(&z) {
        return Err("DOMAIN");
    }
    Ok(z)
}

/// Pressure angle in degrees, default 20; accepted in (0, 45].
fn pressure_angle(args: &[Value], i: usize) -> Result<f64, &'static str> {
    let deg = match args.get(i) {
        None | Some(Value::Null) => 20.0,
        Some(v) => num(v)?,
    };
    if !(deg > 0.0 && deg <= 45.0) {
        return Err("DOMAIN");
    }
    Ok(deg.to_radians())
}

/// Profile shift coefficient x, default 0; accepted in [-5, 5].
fn shift(args: &[Value], i: usize) -> Result<f64, &'static str> {
    let x = match args.get(i) {
        None | Some(Value::Null) => 0.0,
        Some(v) => num(v)?,
    };
    if !(-5.0..=5.0).contains(&x) {
        return Err("DOMAIN");
    }
    Ok(x)
}

/// inv a = tan a - a, by its series where the difference cancels.
fn involute(a: f64) -> f64 {
    if a < 1e-2 {
        let a2 = a * a;
        // tan a - a = a^3/3 + 2a^5/15 + 17a^7/315 + 62a^9/2835
        a * a2 * (1.0 / 3.0 + a2 * (2.0 / 15.0 + a2 * (17.0 / 315.0 + a2 * 62.0 / 2835.0)))
    } else {
        a.tan() - a
    }
}

/// The angle in (0, pi/2) whose involute is v (v > 0), by bisection.
fn inverse_involute(v: f64) -> f64 {
    let (mut lo, mut hi) = (0.0f64, PI / 2.0);
    for _ in 0..200 {
        let mid = 0.5 * (lo + hi);
        if mid == lo || mid == hi {
            break;
        }
        if involute(mid) < v { lo = mid } else { hi = mid }
    }
    0.5 * (lo + hi)
}

/// cad.gear_geometry(module, teeth, [pressure_angle_deg = 20], [profile_shift = 0]):
/// external spur gear on the ISO 53 profile A rack.
fn gear_geometry(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() < 2 || args.len() > 4 {
        return Err("ARG");
    }
    let m = positive(&args[0])?;
    let z = teeth(&args[1])?;
    let alpha = pressure_angle(args, 2)?;
    let x = shift(args, 3)?;
    let d = finite(m * z)?;
    let ha = m * (RACK_ADDENDUM + x);
    let hf = m * (RACK_DEDENDUM - x);
    let df = d - 2.0 * hf;
    // tip at or inside the pitch circle, or root at or outside it: no gear
    if df <= 0.0 || ha <= 0.0 || hf <= 0.0 {
        return Err("DOMAIN");
    }
    let (sa, ca) = alpha.sin_cos();
    // fewest teeth without undercut for this shift: z >= 2 (1 - x) / sin^2 a
    let z_min = 2.0 * (1.0 - x) / (sa * sa);
    Ok(object(vec![
        ("pitch_diameter", json!(d)),
        ("base_diameter", json!(finite(d * ca)?)),
        ("tip_diameter", json!(finite(d + 2.0 * ha)?)),
        ("root_diameter", json!(df)),
        ("addendum", json!(ha)),
        ("dedendum", json!(hf)),
        ("whole_depth", json!(m * (RACK_ADDENDUM + RACK_DEDENDUM))),
        ("circular_pitch", json!(finite(PI * m)?)),
        ("base_pitch", json!(finite(PI * m * ca)?)),
        ("tooth_thickness", json!(finite(m * (PI / 2.0 + 2.0 * x * alpha.tan()))?)),
        ("undercut", json!(z < z_min)),
    ]))
}

/// cad.gear_center_distance(module, z1, z2, [pressure_angle_deg = 20], [x1 = 0], [x2 = 0]):
/// working centre distance of an external pair from inv a_w = inv a + 2 (x1 + x2) tan a / (z1 + z2).
fn gear_center_distance(args: &[Value]) -> Result<Value, &'static str> {
    if args.len() < 3 || args.len() > 6 {
        return Err("ARG");
    }
    let m = positive(&args[0])?;
    let z1 = teeth(&args[1])?;
    let z2 = teeth(&args[2])?;
    let alpha = pressure_angle(args, 3)?;
    let x1 = shift(args, 4)?;
    let x2 = shift(args, 5)?;
    let zs = z1 + z2;
    let a0 = finite(m * zs / 2.0)?;
    let (alpha_w, a) = if x1 + x2 == 0.0 {
        (alpha, a0)
    } else {
        let inv_w = involute(alpha) + 2.0 * (x1 + x2) * alpha.tan() / zs;
        if inv_w <= 0.0 {
            return Err("DOMAIN");
        }
        let aw = inverse_involute(inv_w);
        (aw, finite(a0 * alpha.cos() / aw.cos())?)
    };
    Ok(object(vec![
        ("reference_center_distance", json!(a0)),
        ("center_distance", json!(a)),
        ("working_pressure_angle", json!(alpha_w.to_degrees())),
        ("center_distance_modification", json!((a - a0) / m)),
    ]))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).unwrap()
    }

    /// Wherever v1.5 answers, the full tables give the same limits (they are
    /// the same standard; v1.5 derives delta as IT(n) - IT(n-1), the tables print it).
    #[test]
    fn full_tables_agree_with_v15_wherever_it_answers() {
        let shafts = ["a", "b", "c", "cd", "d", "e", "ef", "f", "fg", "g", "h", "js", "j", "k", "m", "n", "p", "r", "s", "t", "u", "v", "x", "y", "z", "za", "zb", "zc"];
        let mut sizes = vec![0.5, 1.0, 2.0];
        let mut lo = 0.0;
        for &u in FD_UPPER.iter() {
            sizes.push((lo + u) / 2.0);
            sizes.push(u);
            lo = u;
        }
        let (mut compared, mut beyond, mut differ) = (0, 0, Vec::new());
        for &size in &sizes {
            for l in shafts {
                for g in 1..=18u32 {
                    for (letters, hole) in [(l.to_string(), false), (l.to_ascii_uppercase(), true)] {
                        let class = json!(format!("{letters}{g}"));
                        let class = &class;
                        let op = if hole { "cad.hole_limits" } else { "cad.shaft_limits" };
                        let Some(Ok(v)) = crate::cad_std_v15::execute(op, &[json!(size), class.clone()]) else { continue };
                        let full = if hole { hole_full(size, &letters, g) } else { shaft_full(size, &letters, g) };
                        let frozen = (v[0].as_f64().unwrap(), v[1].as_f64().unwrap());
                        // v1.5 also answers a few classes the printed table leaves
                        // undefined (grades 1-2 with delta, N above IT8 up to 1 mm);
                        // those answers are kept, so only values both give are compared
                        let Ok(full) = full else {
                            beyond += 1;
                            assert_eq!(iso286(op, &[json!(size), class.clone()]), Some(Err("DOMAIN")), "{size} {letters}{g}");
                            continue;
                        };
                        compared += 1;
                        if full != frozen {
                            differ.push(format!("{size} {letters}{g}: v1.5 {frozen:?} tables {full:?}"));
                        }
                    }
                }
            }
        }
        assert!(compared > 10_000 && beyond < 2_000, "{compared} {beyond}");
        assert!(differ.is_empty(), "{} of {compared} differ:\n{}", differ.len(), differ[..differ.len().min(40)].join("\n"));
    }

    /// Values printed in ISO 286-2 (IS 919 Part 2): above 500 mm, P..U up to IT7 take
    /// ES = -ei with no delta; the footnote examples of ISO 286-1 table 3 below 500 mm.
    #[test]
    fn iso286_2_printed_values() {
        assert_eq!(hole_full(550.0, "P", 6), Ok((-78.0, -122.0)));
        assert_eq!(hole_full(700.0, "P", 7), Ok((-88.0, -168.0)));
        assert_eq!(hole_full(3000.0, "U", 7), Ok((-3200.0, -3410.0)));
        assert_eq!(hole_full(600.0, "K", 7), Ok((0.0, -70.0)));
        assert_eq!(hole_full(600.0, "N", 7), Ok((-44.0, -114.0)));
        assert_eq!(hole_full(25.0, "K", 7), Ok((6.0, -15.0)));
        assert_eq!(hole_full(25.0, "S", 6), Ok((-31.0, -44.0)));
    }

    #[test]
    fn spur_gear_standard_values() {
        let g = run("cad.gear_geometry", json!([2, 20])).unwrap();
        assert_eq!(g["pitch_diameter"], json!(40.0));
        assert_eq!(g["tip_diameter"], json!(44.0));
        assert_eq!(g["root_diameter"], json!(35.0));
        assert_eq!(g["undercut"], json!(false));
        let small = run("cad.gear_geometry", json!([1, 12])).unwrap();
        assert_eq!(small["undercut"], json!(true)); // z_min = 17.1 at 20 deg
        assert_eq!(run("cad.gear_geometry", json!([1, 2.5])), Err("DOMAIN"));
    }

    #[test]
    fn center_distance_with_shift() {
        let c = run("cad.gear_center_distance", json!([2, 20, 40])).unwrap();
        assert_eq!(c["center_distance"], json!(60.0));
        let s = run("cad.gear_center_distance", json!([2, 20, 40, 20, 0.5, 0.0])).unwrap();
        let a = s["center_distance"].as_f64().unwrap();
        assert!(a > 60.0 && a < 61.0, "{a}");
    }
}
