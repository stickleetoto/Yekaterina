//! Theme v2.7 Electrical: AC impedance and power, transients, RLC damping,
//! wire gauge, E-series preferred values and PCB trace width
//! (`docs/THEME_PHYSICS.md`).
//!
//! Conventions, stated once:
//! - SI (ohm, henry, farad, hertz, second, volt, ampere); angles in radians.
//! - Complex numbers are [re, im]. Impedance Z = R + jX, X = wL - 1/(wC),
//!   w = 2 pi f; a positive phase is inductive (voltage leads current).
//! - AC power: phase is the angle of the voltage relative to the current;
//!   P = V I cos(phase), Q = V I sin(phase) (positive Q inductive), S = V I.
//!   Three-phase: line voltage and line current, S = sqrt(3) V I, P = S pf,
//!   Q = S sqrt(1 - pf^2) (lagging; pf in [0, 1]).
//! - Transients: a step at t = 0; "charge" / "rise" from 0 to the final value,
//!   "discharge" / "decay" from the initial value to 0.
//! - AWG (ASTM B258): d = 0.127 mm * 92^((36 - n) / 39); 0 = AWG 0, -1 = 00,
//!   -2 = 000, -3 = 0000.
//! - E-series (IEC 60063): E6, E12, E24 from the standard's tables; E48, E96,
//!   E192 = round(100 * 10^(i/N)) with the standard's one exception (E192
//!   i = 185: 920, not 919). The nearest value is nearest in ratio.
//! - PCB traces (IPC-2221): I = k dT^0.44 A^0.725 with A in mil^2, k = 0.048
//!   external and 0.024 internal; copper thickness 1 oz/ft^2 = 1.378 mil.

use serde_json::{json, Map, Value};
use std::f64::consts::{PI, TAU};

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "elec.series_rlc_impedance" => series_rlc(args),
        "elec.parallel_impedance" => parallel_impedance(args),
        "elec.ac_power" => ac_power(args),
        "elec.three_phase_power" => three_phase(args),
        "elec.rc_transient" => transient(args, "rc"),
        "elec.rl_transient" => transient(args, "rl"),
        "elec.rlc_damping" => rlc_damping(args),
        "elec.awg_diameter" => awg_diameter(args),
        "elec.mm2_to_awg" => mm2_to_awg(args),
        "elec.e_series_nearest" => e_series_nearest(args),
        "elec.pcb_trace_width" => pcb_trace_width(args),
        "elec.ampacity" => ampacity(args),
        _ => return None,
    };
    Some(result)
}

fn arity(args: &[Value], n: usize) -> Result<(), &'static str> {
    if args.len() == n { Ok(()) } else { Err("ARG") }
}

fn num(v: &Value) -> Result<f64, &'static str> {
    let x = v.as_f64().ok_or("TYPE")?;
    if x.is_finite() { Ok(x) } else { Err("NONFINITE") }
}

fn positive(v: &Value) -> Result<f64, &'static str> {
    let x = num(v)?;
    if x > 0.0 { Ok(x) } else { Err("DOMAIN") }
}

fn nonneg(v: &Value) -> Result<f64, &'static str> {
    let x = num(v)?;
    if x >= 0.0 { Ok(x) } else { Err("DOMAIN") }
}

fn finite(x: f64) -> Result<f64, &'static str> {
    if x.is_finite() { Ok(x) } else { Err("NONFINITE") }
}

fn object(pairs: &[(&str, Value)]) -> Value {
    let mut m = Map::new();
    for (k, v) in pairs {
        m.insert((*k).into(), v.clone());
    }
    Value::Object(m)
}

/// {real, imag, magnitude, phase} of Z = R + j(wL - 1/(wC)).
fn series_rlc(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 4)?;
    let (r, l, c, f) = (nonneg(&args[0])?, nonneg(&args[1])?, positive(&args[2])?, positive(&args[3])?);
    let w = TAU * f;
    let x = finite(w * l - 1.0 / w / c)?;
    Ok(object(&[
        ("real", json!(r)),
        ("imag", json!(x)),
        ("magnitude", json!(finite(r.hypot(x))?)),
        ("phase", json!(x.atan2(r))),
    ]))
}

fn complex(v: &Value) -> Result<(f64, f64), &'static str> {
    let a = v.as_array().ok_or("TYPE")?;
    if a.len() != 2 {
        return Err("SHAPE");
    }
    Ok((num(&a[0])?, num(&a[1])?))
}

/// 1 / (a + jb) by Smith's algorithm (no overflow of a^2 + b^2).
fn reciprocal(a: f64, b: f64) -> (f64, f64) {
    if a.abs() >= b.abs() {
        let r = b / a;
        let d = a + b * r;
        (1.0 / d, -r / d)
    } else {
        let r = a / b;
        let d = a * r + b;
        (r / d, -1.0 / d)
    }
}

/// 1 / sum(1 / Z_k) for impedances [re, im]; a zero impedance is a short (DOMAIN).
fn parallel_impedance(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 1)?;
    let list = args[0].as_array().ok_or("TYPE")?;
    if list.is_empty() {
        return Err("EMPTY");
    }
    if list.len() > 100_000 {
        return Err("LIMIT");
    }
    let zs = list.iter().map(complex).collect::<Result<Vec<_>, _>>()?;
    if zs.iter().any(|z| *z == (0.0, 0.0)) {
        return Err("DOMAIN");
    }
    // Scale by a power of two near the largest magnitude so 1/Z cannot overflow.
    let m = zs.iter().fold(0.0f64, |m, z| m.max(z.0.abs()).max(z.1.abs()));
    let k = m.log2().floor() as i32;
    let s = |x: f64| x * 2f64.powi(-k / 2) * 2f64.powi(-(k - k / 2));
    let (mut yr, mut yi) = (0.0, 0.0);
    for (a, b) in &zs {
        let (p, q) = reciprocal(s(*a), s(*b));
        yr += p;
        yi += q;
    }
    if yr == 0.0 && yi == 0.0 {
        return Err("DOMAIN"); // ideal L and C in resonance: infinite impedance
    }
    let (zr, zi) = reciprocal(yr, yi);
    let u = |x: f64| x * 2f64.powi(k / 2) * 2f64.powi(k - k / 2);
    Ok(json!([finite(u(zr))?, finite(u(zi))?]))
}

/// {real, reactive, apparent, power_factor} from V_rms, I_rms and the phase.
fn ac_power(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 3)?;
    let (v, i, phi) = (nonneg(&args[0])?, nonneg(&args[1])?, num(&args[2])?);
    let s = finite(v * i)?;
    let (sin, cos) = phi.sin_cos();
    Ok(object(&[
        ("real", json!(s * cos)),
        ("reactive", json!(s * sin)),
        ("apparent", json!(s)),
        ("power_factor", json!(cos)),
    ]))
}

/// {real, reactive, apparent} of a balanced three-phase load.
fn three_phase(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 3)?;
    let (v, i, pf) = (nonneg(&args[0])?, nonneg(&args[1])?, num(&args[2])?);
    if !(0.0..=1.0).contains(&pf) {
        return Err("DOMAIN");
    }
    let s = finite(3f64.sqrt() * v * i)?;
    // sqrt(1 - pf^2) = sqrt((1 - pf)(1 + pf)) keeps digits near pf = 1.
    let q = ((1.0 - pf) * (1.0 + pf)).sqrt();
    Ok(object(&[("real", json!(s * pf)), ("reactive", json!(s * q)), ("apparent", json!(s))]))
}

/// RC: (V, R, C, t, mode) with tau = R C; RL: (I, R, L, t, mode) with tau = L / R.
fn transient(args: &[Value], kind: &str) -> Result<Value, &'static str> {
    arity(args, 5)?;
    let value = num(&args[0])?;
    let (a, b) = (positive(&args[1])?, positive(&args[2])?);
    let t = nonneg(&args[3])?;
    let mode = args[4].as_str().ok_or("TYPE")?;
    // t / tau without forming tau or any partial quotient (R C, L / R or
    // t R may leave the double range; R/L = 1e-400 made a 2e-100 answer 0).
    let ratio = if kind == "rc" { crate::mech_v2::scaled_product(&[t], &[a, b]) } else { crate::mech_v2::scaled_product(&[t, a], &[b]) };
    let rising = match (kind, mode) {
        ("rc", "charge") | ("rl", "rise") => true,
        ("rc", "discharge") | ("rl", "decay") => false,
        _ => return Err("DOMAIN"),
    };
    let ratio = if ratio.is_nan() { return Err("NONFINITE") } else { ratio };
    let y = if rising { -value * (-ratio).exp_m1() } else { value * (-ratio).exp() };
    Ok(json!(finite(y)?))
}

/// {resonant_frequency, damping_ratio, quality_factor, regime} of a series or
/// parallel RLC circuit.
fn rlc_damping(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 4)?;
    let (r, l, c) = (positive(&args[0])?, positive(&args[1])?, positive(&args[2])?);
    let sqrt_lc = l.sqrt() * c.sqrt();
    let root = l.sqrt() / c.sqrt(); // sqrt(L / C), the characteristic impedance
    let (zeta, q) = match args[3].as_str().ok_or("TYPE")? {
        "series" => (r / root / 2.0, root / r),
        "parallel" => (root / r / 2.0, r / root),
        _ => return Err("DOMAIN"),
    };
    let regime = if zeta < 1.0 {
        "underdamped"
    } else if zeta == 1.0 {
        "critically_damped"
    } else {
        "overdamped"
    };
    Ok(object(&[
        ("resonant_frequency", json!(finite(1.0 / TAU / sqrt_lc)?)),
        ("damping_ratio", json!(finite(zeta)?)),
        ("quality_factor", json!(finite(q)?)),
        ("regime", json!(regime)),
    ]))
}

/// {diameter_mm, area_mm2} of an AWG size, -3 (0000) to 56.
fn awg_diameter(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 1)?;
    let n = args[0].as_i64().ok_or("TYPE")?;
    if !(-3..=56).contains(&n) {
        return Err("DOMAIN");
    }
    let d = 0.127 * 92f64.powf((36 - n) as f64 / 39.0);
    Ok(object(&[("diameter_mm", json!(d)), ("area_mm2", json!(PI / 4.0 * d * d))]))
}

/// The (fractional) AWG number of a cross-section in mm^2.
fn mm2_to_awg(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 1)?;
    let a = positive(&args[0])?;
    let d = (4.0 / PI * a).sqrt();
    Ok(json!(finite(36.0 - 39.0 * (d / 0.127).ln() / 92f64.ln())?))
}

const E6: [u16; 6] = [10, 15, 22, 33, 47, 68];
const E12: [u16; 12] = [10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82];
const E24: [u16; 24] = [10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30, 33, 36, 39, 43, 47, 51, 56, 62, 68, 75, 82, 91];

/// The mantissas of a series, scaled to [1, 10).
fn series_values(name: &str) -> Result<Vec<f64>, &'static str> {
    let fixed: Option<&[u16]> = match name {
        "E6" => Some(&E6),
        "E12" => Some(&E12),
        "E24" => Some(&E24),
        _ => None,
    };
    if let Some(v) = fixed {
        return Ok(v.iter().map(|x| *x as f64 / 10.0).collect());
    }
    let n: i32 = match name {
        "E48" => 48,
        "E96" => 96,
        "E192" => 192,
        _ => return Err("DOMAIN"),
    };
    Ok((0..n)
        .map(|i| {
            let v = (100.0 * 10f64.powf(i as f64 / n as f64)).round();
            let v = if n == 192 && i == 185 { 920.0 } else { v };
            v / 100.0
        })
        .collect())
}

/// The preferred value nearest in ratio to a positive value.
fn e_series_nearest(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 2)?;
    let x = positive(&args[0])?;
    let name = args[1].as_str().ok_or("TYPE")?;
    let mut values = series_values(name)?;
    values.push(10.0);
    let decade = x.log10().floor() as i32;
    let p = 10f64.powi(decade);
    let mut m = x / p;
    // log10 can misplace the decade by one at exact powers of ten.
    let shift = if m >= 10.0 {
        m /= 10.0;
        1
    } else if m < 1.0 {
        m *= 10.0;
        -1
    } else {
        0
    };
    let e = decade + shift;
    // The neighbours lo <= m < hi; between them the nearest in ratio is decided
    // exactly (x^2 against lo hi): comparing two rounded logarithms put a value
    // one ulp below the geometric mean on the wrong side.
    let j = values.iter().rposition(|v| *v <= m).unwrap_or(0).min(values.len() - 2);
    let scale: u32 = if name == "E6" || name == "E12" || name == "E24" { 10 } else { 100 };
    let (lo, hi) = (values[j], values[j + 1]);
    let units = |v: f64| (v * scale as f64).round() as u64;
    let best = if nearer_lower(x, units(lo), units(hi), scale, e) { lo } else { hi };
    // Rebuild from the decimal mantissa so 4.7e3 prints as 4700, not 4699.999...
    let y = if e >= 0 { best * 10f64.powi(e) } else { best / 10f64.powi(-e) };
    let digits = if name == "E6" || name == "E12" || name == "E24" { 1 } else { 2 };
    let y = format!("{:.*e}", digits, y).parse::<f64>().map_err(|_| "NONFINITE")?;
    Ok(json!(finite(y)?))
}

/// Whether x^2 < (lo / s 10^e)(hi / s 10^e), exactly: x = M 2^k, so compare
/// M^2 4^k s^2 with lo hi 100^e in integers.
fn nearer_lower(x: f64, lo: u64, hi: u64, s: u32, e: i32) -> bool {
    use num_bigint::BigUint;
    let bits = x.to_bits();
    let exp = ((bits >> 52) & 0x7ff) as i32;
    let frac = bits & ((1u64 << 52) - 1);
    let (m, k) = if exp == 0 { (frac, -1074) } else { (frac | (1u64 << 52), exp - 1075) };
    let mut left = BigUint::from(m) * BigUint::from(m) * BigUint::from(s) * BigUint::from(s);
    let mut right = BigUint::from(lo) * BigUint::from(hi);
    if k >= 0 {
        left <<= (2 * k) as usize;
    } else {
        right <<= (-2 * k) as usize;
    }
    let hundred = BigUint::from(100u32);
    if e >= 0 {
        right *= hundred.pow(e as u32);
    } else {
        left *= hundred.pow((-e) as u32);
    }
    left < right
}

/// {width_mil, width_mm, area_mil2} for a current, temperature rise, copper
/// weight in oz/ft^2 and layer ("external" or "internal").
fn pcb_trace_width(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 4)?;
    let i = positive(&args[0])?;
    let dt = positive(&args[1])?;
    let oz = positive(&args[2])?;
    let k = match args[3].as_str().ok_or("TYPE")? {
        "external" => 0.048,
        "internal" => 0.024,
        _ => return Err("DOMAIN"),
    };
    let area = finite((i / (k * dt.powf(0.44))).powf(1.0 / 0.725))?;
    let width = finite(area / (1.378 * oz))?;
    Ok(object(&[
        ("width_mil", json!(width)),
        ("width_mm", json!(width * 0.0254)),
        ("area_mil2", json!(area)),
    ]))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("routed")
    }

    #[test]
    fn worked_values() {
        let e192 = series_values("E192").unwrap();
        assert_eq!(e192.len(), 192);
        assert_eq!(e192[185], 9.2);
        assert_eq!(run("elec.e_series_nearest", json!([4650, "E12"])).unwrap(), json!(4700.0));
        assert_eq!(run("elec.e_series_nearest", json!([1000, "E24"])).unwrap(), json!(1000.0));
        assert_eq!(run("elec.e_series_nearest", json!([0.0049, "E6"])).unwrap(), json!(0.0047));
        let z = run("elec.parallel_impedance", json!([[[100, 0], [100, 0]]])).unwrap();
        assert_eq!(z, json!([50.0, 0.0]));
        let awg = run("elec.awg_diameter", json!([36])).unwrap();
        assert_eq!(awg["diameter_mm"], json!(0.127));
        let tr = run("elec.rc_transient", json!([5, 1000, 1e-6, 1e-3, "charge"])).unwrap();
        assert!((tr.as_f64().unwrap() - 5.0 * (1.0 - (-1f64).exp())).abs() < 1e-14);
        let d = run("elec.rlc_damping", json!([2, 1e-3, 1e-3, "series"])).unwrap();
        assert_eq!(d["regime"], json!("critically_damped"));
    }
}

/// elec.ampacity(size_mm2, arrangement, [ambient_c = 40], [protection], [circuits = 1]):
/// current rating in A of copper PVC cables from IS 3961 (Part V):1968, tables 1-5,
/// with the table 8 rating factors. Arrangements are the printed columns:
/// single-core "conduit_2" (2 cables, single-phase or dc), "conduit_3" (3 or 4
/// cables, 3-phase), "clipped_2", "clipped_3", "flat" (defined, flat or
/// vertical), "trefoil"; "twin_conduit", "twin_clipped", "twin_defined";
/// "multi_conduit", "multi_clipped", "multi_defined" (three- or four-core);
/// "flexible_cord" (table 5). Only printed sizes, ambients (25-65 C in steps of 5)
/// and circuit counts are accepted: nothing is interpolated.
fn ampacity(args: &[Value]) -> Result<Value, &'static str> {
    use crate::cad_tables_v2::{
        AMPACITY, AMPACITY_AMBIENT, AMPACITY_CLOSE_FACTOR, AMPACITY_COARSE_FACTOR, AMPACITY_FLEX, AMPACITY_GROUPING,
    };
    if args.len() < 2 || args.len() > 5 {
        return Err("ARG");
    }
    let size = num(&args[0])?;
    let arrangement = args[1].as_str().ok_or("TYPE")?.trim().to_ascii_lowercase();
    let opt = |i: usize| args.get(i).filter(|v| !v.is_null());
    let ambient = match opt(2) {
        Some(v) => num(v)?,
        None => 40.0,
    };
    let circuits = match opt(4) {
        Some(v) => {
            let c = num(v)?;
            if c.fract() != 0.0 || c < 1.0 {
                return Err("DOMAIN");
            }
            c as u32
        }
        None => 1,
    };
    let amb = AMPACITY_AMBIENT.iter().find(|r| r.0 == ambient).ok_or("DOMAIN")?;
    if arrangement == "flexible_cord" {
        if opt(3).is_some() || circuits != 1 {
            return Err("DOMAIN"); // table 5 states no protection class or grouping
        }
        let base = AMPACITY_FLEX.iter().find(|r| r.0 == size).ok_or("DOMAIN")?.1 as f64;
        if amb.3.is_nan() {
            return Err("DOMAIN");
        }
        return Ok(json!({
            "rating_a": base * amb.3,
            "base_a": base,
            "table": "5",
            "factors": {"ambient": amb.3},
            "standard": "IS 3961 (Part V):1968",
        }));
    }
    let col = [
        "conduit_2", "conduit_3", "clipped_2", "clipped_3", "flat", "trefoil", "twin_conduit", "multi_conduit",
        "twin_clipped", "multi_clipped", "twin_defined", "multi_defined",
    ]
    .iter()
    .position(|c| *c == arrangement)
    .ok_or("DOMAIN")?;
    let row = AMPACITY.iter().find(|r| r.0 == size).ok_or("DOMAIN")?;
    let base = row.2[col].ok_or("DOMAIN")? as f64; // "-" in the table
    let table_close = row.1;
    let close = match opt(3) {
        None => table_close,
        Some(v) => match v.as_str().ok_or("TYPE")?.trim().to_ascii_lowercase().as_str() {
            "close" => true,
            "coarse" => false,
            _ => return Err("DOMAIN"),
        },
    };
    let protection = match (table_close, close) {
        (false, true) => AMPACITY_CLOSE_FACTOR,
        (true, false) => AMPACITY_COARSE_FACTOR,
        _ => 1.0,
    };
    let ambient_factor = if close { amb.2 } else { amb.1 };
    let single_core = col < 6;
    let grouping = if circuits == 1 {
        1.0
    } else {
        // footnote: 16, 18 and 20 circuits do not apply to single-core 3-phase
        if single_core && circuits >= 16 && matches!(col, 1 | 3 | 5) {
            return Err("DOMAIN");
        }
        let g = AMPACITY_GROUPING.iter().find(|r| r.0 == circuits).ok_or("DOMAIN")?;
        if single_core { g.1 } else { g.2 }
    };
    let table = match (single_core, table_close) {
        (true, false) => "1",
        (true, true) => "2",
        (false, false) => "3",
        (false, true) => "4",
    };
    Ok(json!({
        "rating_a": base * protection * ambient_factor * grouping,
        "base_a": base,
        "table": table,
        "protection": if close { "close" } else { "coarse" },
        "factors": {"protection": protection, "ambient": ambient_factor, "grouping": grouping},
        "standard": "IS 3961 (Part V):1968",
    }))
}
