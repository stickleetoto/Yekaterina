//! Theme v2.8 Thermodynamics, fluids and chemistry: pipe friction and pressure
//! drop, heat exchangers, molar mass from a formula, weak acid / base pH and
//! a reaction balance check (`docs/THEME_PHYSICS.md`).
//!
//! Conventions, stated once:
//! - SI; Reynolds number and relative roughness eps/D are dimensionless.
//! - Pipe friction is the Darcy factor. Laminar below Re = 2300 (64/Re);
//!   Colebrook-White at and above 2300 (reported "transitional" below 4000,
//!   where no correlation is reliable, and "turbulent" above).
//! - Heat exchangers: NTU = UA / C_min, Cr = C_min / C_max in [0, 1];
//!   arrangement "counterflow" or "parallel".
//! - Chemistry: molar mass in g/mol from the CIAAW abridged standard atomic
//!   weights (conventional values for elements with an interval). Formulas
//!   take element symbols, counts, parentheses or brackets, and one hydrate
//!   separator "*" or "·" with an optional leading count (CuSO4*5H2O).
//!   Elements without a standard atomic weight are DOMAIN.
//! - pH at 25 C with Kw = 1e-14 (pKw = 14, as the rest of `chem`), solving
//!   the full charge balance including water's ions.

use serde_json::{json, Map, Value};
use std::collections::BTreeMap;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let result = match op {
        "fluid.darcy_friction" => darcy_friction(args),
        "fluid.swamee_jain" => swamee_jain(args),
        "fluid.pipe_pressure_drop" => pipe_pressure_drop(args),
        "thermo.lmtd" => lmtd(args),
        "thermo.hx_effectiveness" => hx_effectiveness(args),
        "thermo.hx_ntu" => hx_ntu(args),
        "chem.molar_mass" => molar_mass_op(args),
        "chem.ph_weak_acid" => ph_weak(args, false),
        "chem.ph_weak_base" => ph_weak(args, true),
        "chem.balance_check" => balance_check(args),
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

pub(crate) fn positive(v: &Value) -> Result<f64, &'static str> {
    let x = num(v)?;
    if x > 0.0 { Ok(x) } else { Err("DOMAIN") }
}

pub(crate) fn nonneg(v: &Value) -> Result<f64, &'static str> {
    let x = num(v)?;
    if x >= 0.0 { Ok(x) } else { Err("DOMAIN") }
}

pub(crate) fn finite(x: f64) -> Result<f64, &'static str> {
    if x.is_finite() { Ok(x) } else { Err("NONFINITE") }
}

// ---------------------------------------------------------------- pipe flow

fn regime(re: f64) -> &'static str {
    if re < 2300.0 {
        "laminar"
    } else if re < 4000.0 {
        "transitional"
    } else {
        "turbulent"
    }
}

/// Colebrook-White 1/sqrt(f) = -2 log10(eps/3.7 + 2.51/(Re sqrt(f))), solved by
/// Newton's method on x = 1/sqrt(f) from the Swamee-Jain start.
fn colebrook(re: f64, rr: f64) -> f64 {
    let a = rr / 3.7;
    let b = 2.51 / re;
    let k = 2.0 / std::f64::consts::LN_10;
    let mut x = 1.0 / swamee_jain_of(re, rr).sqrt();
    for _ in 0..50 {
        let s = a + b * x;
        let g = x + 2.0 * s.log10();
        let dg = 1.0 + k * b / s;
        let step = g / dg;
        x -= step;
        if step.abs() <= 1e-16 * x.abs() {
            break;
        }
    }
    1.0 / (x * x)
}

fn swamee_jain_of(re: f64, rr: f64) -> f64 {
    let l = (rr / 3.7 + 5.74 / re.powf(0.9)).log10();
    0.25 / (l * l)
}

fn pipe_args(args: &[Value]) -> Result<(f64, f64), &'static str> {
    let re = positive(&args[0])?;
    let rr = nonneg(&args[1])?;
    if rr >= 1.0 {
        return Err("DOMAIN");
    }
    Ok((re, rr))
}

fn friction(re: f64, rr: f64) -> f64 {
    if re < 2300.0 { 64.0 / re } else { colebrook(re, rr) }
}

/// {friction_factor, regime} for a Reynolds number and relative roughness.
fn darcy_friction(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 2)?;
    let (re, rr) = pipe_args(args)?;
    let mut m = Map::new();
    m.insert("friction_factor".into(), json!(finite(friction(re, rr))?));
    m.insert("regime".into(), json!(regime(re)));
    Ok(Value::Object(m))
}

/// The explicit Swamee-Jain approximation of Colebrook (valid 5e3 <= Re <= 1e8,
/// 1e-6 <= eps/D <= 1e-2, about 1 % from Colebrook); defined for Re >= 2300.
fn swamee_jain(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 2)?;
    let (re, rr) = pipe_args(args)?;
    if re < 2300.0 {
        return Err("DOMAIN");
    }
    Ok(json!(finite(swamee_jain_of(re, rr))?))
}

/// Darcy-Weisbach for (density, viscosity, velocity, diameter, length, roughness):
/// {pressure_drop, head_loss, reynolds, friction_factor, regime}.
fn pipe_pressure_drop(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 6)?;
    let rho = positive(&args[0])?;
    let mu = positive(&args[1])?;
    let v = nonneg(&args[2])?;
    let d = positive(&args[3])?;
    let l = nonneg(&args[4])?;
    let eps = nonneg(&args[5])?;
    let rr = eps / d;
    if rr >= 1.0 {
        return Err("DOMAIN");
    }
    let re = finite(rho * v * d / mu)?;
    let mut m = Map::new();
    if v == 0.0 {
        m.insert("pressure_drop".into(), json!(0.0));
        m.insert("head_loss".into(), json!(0.0));
        m.insert("reynolds".into(), json!(0.0));
        m.insert("friction_factor".into(), Value::Null);
        m.insert("regime".into(), json!("static"));
        return Ok(Value::Object(m));
    }
    let f = friction(re, rr);
    let dp = finite(f * (l / d) * rho * v * v / 2.0)?;
    m.insert("pressure_drop".into(), json!(dp));
    m.insert("head_loss".into(), json!(finite(dp / (rho * 9.80665))?));
    m.insert("reynolds".into(), json!(re));
    m.insert("friction_factor".into(), json!(f));
    m.insert("regime".into(), json!(regime(re)));
    Ok(Value::Object(m))
}

// ---------------------------------------------------------------- heat exchangers

/// Log-mean temperature difference (dT1 - dT2) / ln(dT1 / dT2); equal ends give dT1.
fn lmtd(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 2)?;
    let (a, b) = (positive(&args[0])?, positive(&args[1])?);
    if a == b {
        return Ok(json!(a));
    }
    let (hi, lo) = if a > b { (a, b) } else { (b, a) };
    // ln(hi/lo) = log1p((hi - lo)/lo) keeps digits when the ends are close.
    let d = hi - lo;
    let ln = (d / lo).ln_1p();
    let y = if ln.is_finite() { d / ln } else { d / (hi.ln() - lo.ln()) };
    Ok(json!(finite(y)?))
}

fn hx_args(args: &[Value]) -> Result<(f64, f64, bool), &'static str> {
    let x = nonneg(&args[0])?;
    let cr = nonneg(&args[1])?;
    if cr > 1.0 {
        return Err("DOMAIN");
    }
    let counter = match args[2].as_str().ok_or("TYPE")? {
        "counterflow" => true,
        "parallel" => false,
        _ => return Err("DOMAIN"),
    };
    Ok((x, cr, counter))
}

/// Effectiveness of a counterflow or parallel-flow exchanger from NTU and Cr.
fn hx_effectiveness(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 3)?;
    let (n, cr, counter) = hx_args(args)?;
    let e = if counter {
        if cr == 1.0 {
            n / (1.0 + n)
        } else {
            // (1 - e^-k) / (1 - Cr e^-k), k = N (1 - Cr), with expm1 for small k.
            let k = n * (1.0 - cr);
            let em = (-k).exp_m1();
            -em / (1.0 - cr - cr * em)
        }
    } else {
        -(-n * (1.0 + cr)).exp_m1() / (1.0 + cr)
    };
    Ok(json!(finite(e)?))
}

/// NTU needed for an effectiveness (the inverse of `thermo.hx_effectiveness`).
fn hx_ntu(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 3)?;
    let (e, cr, counter) = hx_args(args)?;
    let n = if counter {
        if e >= 1.0 {
            return Err("DOMAIN");
        }
        if cr == 1.0 {
            e / (1.0 - e)
        } else {
            // N = ln((1 - e Cr) / (1 - e)) / (1 - Cr) = log1p(e (1 - Cr) / (1 - e)) / (1 - Cr):
            // rounding the ratio next to 1 before the log lost up to all digits
            // for small e or Cr near 1.
            let q = 1.0 - cr;
            (e * q / (1.0 - e)).ln_1p() / q
        }
    } else {
        let limit = 1.0 / (1.0 + cr);
        if e >= limit {
            return Err("DOMAIN");
        }
        // ln(1 - e (1 + Cr)): form t = 1 - e - e Cr with one rounding (1 - e is
        // exact for e >= 0.5); near t = 0 a rounded e (1 + Cr) would be
        // amplified by 1/t (the Linux libm showed 9 ulps at e = 0.66, Cr = 0.5).
        let t = (-e).mul_add(cr, 1.0 - e);
        let l = if t < 0.5 { t.ln() } else { (-e * (1.0 + cr)).ln_1p() };
        -l / (1.0 + cr)
    };
    Ok(json!(finite(n)?))
}

// ---------------------------------------------------------------- chemistry

/// CIAAW abridged standard atomic weights (g/mol); conventional values for
/// elements whose standard weight is an interval.
const ATOMIC_WEIGHTS: &[(&str, f64)] = &[
    ("H", 1.0080), ("He", 4.0026), ("Li", 6.94), ("Be", 9.0122), ("B", 10.81), ("C", 12.011),
    ("N", 14.007), ("O", 15.999), ("F", 18.998), ("Ne", 20.180), ("Na", 22.990), ("Mg", 24.305),
    ("Al", 26.982), ("Si", 28.085), ("P", 30.974), ("S", 32.06), ("Cl", 35.45), ("Ar", 39.95),
    ("K", 39.098), ("Ca", 40.078), ("Sc", 44.956), ("Ti", 47.867), ("V", 50.942), ("Cr", 51.996),
    ("Mn", 54.938), ("Fe", 55.845), ("Co", 58.933), ("Ni", 58.693), ("Cu", 63.546), ("Zn", 65.38),
    ("Ga", 69.723), ("Ge", 72.630), ("As", 74.922), ("Se", 78.971), ("Br", 79.904), ("Kr", 83.798),
    ("Rb", 85.468), ("Sr", 87.62), ("Y", 88.906), ("Zr", 91.224), ("Nb", 92.906), ("Mo", 95.95),
    ("Ru", 101.07), ("Rh", 102.91), ("Pd", 106.42), ("Ag", 107.87), ("Cd", 112.41), ("In", 114.82),
    ("Sn", 118.71), ("Sb", 121.76), ("Te", 127.60), ("I", 126.90), ("Xe", 131.29), ("Cs", 132.91),
    ("Ba", 137.33), ("La", 138.91), ("Ce", 140.12), ("Pr", 140.91), ("Nd", 144.24), ("Sm", 150.36),
    ("Eu", 151.96), ("Gd", 157.25), ("Tb", 158.93), ("Dy", 162.50), ("Ho", 164.93), ("Er", 167.26),
    ("Tm", 168.93), ("Yb", 173.05), ("Lu", 174.97), ("Hf", 178.49), ("Ta", 180.95), ("W", 183.84),
    ("Re", 186.21), ("Os", 190.23), ("Ir", 192.22), ("Pt", 195.08), ("Au", 196.97), ("Hg", 200.59),
    ("Tl", 204.38), ("Pb", 207.2), ("Bi", 208.98), ("Th", 232.04), ("Pa", 231.04), ("U", 238.03),
];

const MAX_FORMULA: usize = 1000;
const MAX_COUNT: u64 = 1_000_000;

/// Element counts of a formula: symbols, counts, nested () or [], and one
/// hydrate part after "*" or "·" with an optional leading multiplier.
fn parse_formula(text: &str) -> Result<BTreeMap<String, u64>, &'static str> {
    if text.is_empty() {
        return Err("EMPTY");
    }
    if text.len() > MAX_FORMULA {
        return Err("LIMIT");
    }
    let normalized = text.replace('·', "*");
    let mut total = BTreeMap::new();
    for (i, part) in normalized.split('*').enumerate() {
        if i > 1 {
            return Err("DOMAIN"); // one hydrate separator
        }
        let chars: Vec<char> = part.chars().collect();
        let mut pos = 0;
        let mult = if i == 1 { read_count(&chars, &mut pos)?.unwrap_or(1) } else { 1 };
        let counts = parse_group(&chars, &mut pos, 0)?;
        if pos != chars.len() || counts.is_empty() {
            return Err("DOMAIN");
        }
        for (el, n) in counts {
            let v = total.entry(el).or_insert(0u64);
            *v = v.checked_add(n.checked_mul(mult).ok_or("LIMIT")?).ok_or("LIMIT")?;
        }
    }
    Ok(total)
}

fn read_count(chars: &[char], pos: &mut usize) -> Result<Option<u64>, &'static str> {
    let start = *pos;
    while *pos < chars.len() && chars[*pos].is_ascii_digit() {
        *pos += 1;
    }
    if start == *pos {
        return Ok(None);
    }
    let s: String = chars[start..*pos].iter().collect();
    let n: u64 = s.parse().map_err(|_| "LIMIT")?;
    if n == 0 {
        return Err("DOMAIN");
    }
    if n > MAX_COUNT {
        return Err("LIMIT");
    }
    Ok(Some(n))
}

fn parse_group(chars: &[char], pos: &mut usize, depth: usize) -> Result<BTreeMap<String, u64>, &'static str> {
    if depth > 16 {
        return Err("LIMIT");
    }
    let mut out = BTreeMap::new();
    while *pos < chars.len() {
        let c = chars[*pos];
        let (counts, close) = if c == '(' || c == '[' {
            *pos += 1;
            let inner = parse_group(chars, pos, depth + 1)?;
            let want = if c == '(' { ')' } else { ']' };
            if *pos >= chars.len() || chars[*pos] != want || inner.is_empty() {
                return Err("DOMAIN");
            }
            *pos += 1;
            (inner, false)
        } else if c == ')' || c == ']' {
            (BTreeMap::new(), true)
        } else if c.is_ascii_uppercase() {
            let mut sym = c.to_string();
            *pos += 1;
            if *pos < chars.len() && chars[*pos].is_ascii_lowercase() {
                sym.push(chars[*pos]);
                *pos += 1;
            }
            if !ATOMIC_WEIGHTS.iter().any(|(s, _)| *s == sym) {
                return Err("DOMAIN");
            }
            (BTreeMap::from([(sym, 1u64)]), false)
        } else {
            return Err("DOMAIN");
        };
        if close {
            break;
        }
        let n = read_count(chars, pos)?.unwrap_or(1);
        for (el, k) in counts {
            let v = out.entry(el).or_insert(0u64);
            *v = v.checked_add(k.checked_mul(n).ok_or("LIMIT")?).ok_or("LIMIT")?;
        }
    }
    Ok(out)
}

fn formula_arg(v: &Value) -> Result<BTreeMap<String, u64>, &'static str> {
    let s = v.as_str().ok_or("TYPE")?;
    parse_formula(s.trim())
}

fn weight(el: &str) -> f64 {
    ATOMIC_WEIGHTS.iter().find(|(s, _)| *s == el).map(|(_, w)| *w).unwrap_or(f64::NAN)
}

/// {molar_mass, elements: {symbol: count}} of a formula, g/mol.
fn molar_mass_op(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 1)?;
    let counts = formula_arg(&args[0])?;
    let mass: f64 = counts.iter().map(|(el, n)| *n as f64 * weight(el)).sum();
    let mut els = Map::new();
    for (el, n) in &counts {
        els.insert(el.clone(), json!(n));
    }
    let mut m = Map::new();
    m.insert("molar_mass".into(), json!(finite(mass)?));
    m.insert("elements".into(), Value::Object(els));
    Ok(Value::Object(m))
}

/// pH of a weak monoprotic acid (or base) of constant K and concentration C,
/// from the charge balance h^3 + K h^2 - (K C + Kw) h - K Kw = 0 (exact, water
/// included; the textbook sqrt(K C) fails for dilute or strong solutions).
fn ph_weak(args: &[Value], base: bool) -> Result<Value, &'static str> {
    arity(args, 2)?;
    let k = positive(&args[0])?;
    let c = nonneg(&args[1])?;
    const KW: f64 = 1e-14;
    // Newton from above (the positive root is unique; f is convex there).
    let f = |h: f64| ((h + k) * h - (k * c + KW)) * h - k * KW;
    let df = |h: f64| (3.0 * h + 2.0 * k) * h - (k * c + KW);
    let mut h = (k * c + KW).sqrt().max(c).max(1e-7) * 2.0 + k;
    for _ in 0..500 {
        let step = f(h) / df(h);
        let next = h - step;
        if !(next > 0.0) {
            h /= 2.0;
            continue;
        }
        h = next;
        if step.abs() <= 1e-15 * h {
            break;
        }
    }
    let p = -h.log10();
    Ok(json!(finite(if base { 14.0 - p } else { p })?))
}

fn side(v: &Value) -> Result<BTreeMap<String, f64>, &'static str> {
    let obj = v.as_object().ok_or("TYPE")?;
    if obj.is_empty() {
        return Err("EMPTY");
    }
    if obj.len() > 1000 {
        return Err("LIMIT");
    }
    let mut out = BTreeMap::new();
    for (formula, coef) in obj {
        let k = positive(coef)?;
        for (el, n) in formula_arg(&json!(formula))? {
            *out.entry(el).or_insert(0.0) += k * n as f64;
        }
    }
    Ok(out)
}

/// {balanced, imbalance: {element: products - reactants}} for reactant and
/// product maps {formula: coefficient}.
fn balance_check(args: &[Value]) -> Result<Value, &'static str> {
    arity(args, 2)?;
    let (left, right) = (side(&args[0])?, side(&args[1])?);
    let mut diff = Map::new();
    let keys: std::collections::BTreeSet<&String> = left.keys().chain(right.keys()).collect();
    for el in keys {
        let d = right.get(el).copied().unwrap_or(0.0) - left.get(el).copied().unwrap_or(0.0);
        let scale = right.get(el).copied().unwrap_or(0.0).max(left.get(el).copied().unwrap_or(0.0));
        if d.abs() > 1e-12 * scale {
            diff.insert(el.clone(), json!(d));
        }
    }
    let mut m = Map::new();
    m.insert("balanced".into(), json!(diff.is_empty()));
    m.insert("imbalance".into(), Value::Object(diff));
    Ok(Value::Object(m))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("routed")
    }

    #[test]
    fn worked_values() {
        let w = run("chem.molar_mass", json!(["CuSO4*5H2O"])).unwrap();
        assert!((w["molar_mass"].as_f64().unwrap() - 249.677).abs() < 1e-9);
        assert_eq!(w["elements"]["H"], json!(10));
        assert_eq!(run("chem.molar_mass", json!(["Ca(OH)2"])).unwrap()["elements"]["O"], json!(2));
        assert_eq!(run("chem.molar_mass", json!(["Xx"])), Err("DOMAIN"));
        assert_eq!(run("chem.molar_mass", json!(["PuO2"])), Err("DOMAIN"));
        let b = run("chem.balance_check", json!([{"H2": 2, "O2": 1}, {"H2O": 2}])).unwrap();
        assert_eq!(b["balanced"], json!(true));
        // pH of 0.1 M acetic acid (Ka 1.8e-5) is about 2.87; pure water 7.
        let p = run("chem.ph_weak_acid", json!([1.8e-5, 0.1])).unwrap().as_f64().unwrap();
        assert!((p - 2.874).abs() < 2e-3, "{p}");
        let p = run("chem.ph_weak_acid", json!([1.8e-5, 0])).unwrap().as_f64().unwrap();
        assert!((p - 7.0).abs() < 1e-12, "{p}");
        // Colebrook against Moody: Re 1e5, smooth -> about 0.0180.
        let f = run("fluid.darcy_friction", json!([1e5, 0])).unwrap()["friction_factor"].as_f64().unwrap();
        assert!((f - 0.01799).abs() < 2e-4, "{f}");
        assert_eq!(run("thermo.lmtd", json!([30, 30])).unwrap(), json!(30.0));
        let e = run("thermo.hx_effectiveness", json!([2, 0.5, "counterflow"])).unwrap().as_f64().unwrap();
        let n = run("thermo.hx_ntu", json!([e, 0.5, "counterflow"])).unwrap().as_f64().unwrap();
        assert!((n - 2.0).abs() < 1e-12);
    }
}
