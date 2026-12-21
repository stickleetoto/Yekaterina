//! Defect fixes for frozen data, network, colour and time operations, found by
//! the theme v2.10 references (`verify/themes/data_network.py`,
//! `verify/themes/color_time.py`; `docs/THEME_DATA.md`).
//!
//! As in `fixes_physics_v2`: the frozen operation runs first and keeps its
//! validation and its correct results; a range fix recomputes only an
//! overflowed or spuriously zero result; sign and range guards make a family
//! agree with the sibling operations that already refused the same input;
//! accuracy fixes recompute in an order without the cancellation.

use serde_json::{json, Value};

use crate::engine_v14;

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    if !is_fixed_family(op) {
        return None;
    }
    // `execute_canonical` claims opcodes of these four families only, so an
    // alias of another family's operation (data.* of unit.* and bit.*, time.*
    // of unit.* and wave.*) skips copying its arguments (v2.15).
    if let Some((canonical, extra)) = crate::fixes_physics_v2::hidden_alias(op).filter(|(c, _)| is_fixed_family(c)) {
        let mut full = args.to_vec();
        full.extend(extra.iter().map(|x| json!(x)));
        if let Some(result) = execute_canonical(canonical, &full) {
            return Some(result);
        }
    }
    execute_canonical(op, args)
}

fn is_fixed_family(op: &str) -> bool {
    matches!(op.split('.').next(), Some("data" | "net" | "color" | "time"))
}

fn execute_canonical(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    if op.starts_with("net.") && plus_prefix(args) {
        // "10.0.0.0/+8": Rust's integer parse accepts a leading '+'
        return Some(Err("CIDR"));
    }
    let result = match op {
        // data and network (theme v2.10)
        "data.transfer_seconds" | "data.throughput_bps" => guarded(op, args, |a| a[0] < 0.0, Some(|a| Some((a[0] / a[1]) * 8.0))),
        "data.throughput_Bps" | "data.compression_ratio" => guarded(op, args, |a| a[0] < 0.0, None),
        "data.overhead_percent" | "data.payload_efficiency" => guarded(op, args, |a| a[0] < 0.0 || a[0] > a[1], None),
        "data.entropy_uniform" => guarded(op, args, |a| a[0] < 1.0, None),
        "net.transfer_time" | "net.serialization_delay" => guarded(op, args, |_| false, Some(|a| Some((a[0] / a[1]) * 8.0))),
        "net.bandwidth_delay_product" | "net.tcp_window_bytes" => guarded(op, args, |_| false, Some(|a| Some((a[0] / 8.0) * a[1]))),
        "net.goodput" => guarded(op, args, |_| false, Some(|a| Some(a[2] * (a[0] / a[1])))),
        "net.packet_rate" => guarded(op, args, |_| false, Some(|a| Some((a[0] / 8.0) / a[1]))),
        "net.fragment_count" => fragment_count(args),
        "net.cidr_normalize" | "net.supernet" if is_ipv6_cidr(args) => ipv6_cidr(op, args),
        // colour and time (theme v2.10)
        "color.rgb_to_cmyk" => recompute_rgb(op, args, rgb_to_cmyk),
        "color.rgb_to_hsv" => recompute_rgb(op, args, rgb_to_hsv),
        "color.rgb_to_hsl" => recompute_rgb(op, args, rgb_to_hsl),
        "color.linear_to_srgb" => refuse_list(op, args, |x| x > 1.0),
        "color.unpremultiply" | "color.alpha_over" => refuse_list(op, args, |x| !(0.0..=255.0).contains(&x)),
        "color.hex_to_rgb" => hex_to_rgb(args),
        "time.days_in_month" => {
            if args.len() == 2 && args[1].as_i64().is_some_and(|m| m < 0) {
                Err("DOMAIN")
            } else {
                engine_v14::execute(op, args)
            }
        }
        "time.midpoint" => guarded(op, args, |_| false, Some(|a| Some(a[0] / 2.0 + a[1] / 2.0))),
        "time.duty_time" => guarded(op, args, |a| a[0] < 0.0, Some(|a| Some(a[0] * (a[1] / 100.0)))),
        _ => return None,
    };
    Some(result)
}

fn numbers(args: &[Value]) -> Option<Vec<f64>> {
    args.iter().map(Value::as_f64).collect()
}

/// The frozen result unless `refuse` holds (DOMAIN) or it overflowed /
/// underflowed to NONFINITE or a spurious 0, where `alt` recomputes it. An
/// error the frozen code reported first stands.
fn guarded(op: &str, args: &[Value], refuse: fn(&[f64]) -> bool, alt: Option<fn(&[f64]) -> Option<f64>>) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute(op, args);
    if matches!(frozen, Err(e) if e != "NONFINITE") {
        return frozen;
    }
    let Some(a) = numbers(args) else { return frozen };
    if refuse(&a) {
        return Err("DOMAIN");
    }
    let broken = match &frozen {
        Err(_) => true,
        Ok(v) => v.as_f64() == Some(0.0) && a.iter().any(|x| *x != 0.0),
    };
    match alt {
        Some(f) if broken => match f(&a) {
            Some(y) if y.is_finite() && (y != 0.0 || frozen.is_ok()) => Ok(json!(y)),
            _ => frozen,
        },
        _ => frozen,
    }
}

/// ceil(payload / fragment data) in exact integers (payload + per - 1 wrapped
/// around u64 for a payload near 2^64 and gave 0 fragments).
fn fragment_count(args: &[Value]) -> Result<Value, &'static str> {
    engine_v14::execute("net.fragment_count", args)?;
    let payload = args[0].as_u64().ok_or("TYPE")?;
    let mtu = args[1].as_u64().ok_or("TYPE")?;
    let header = args[2].as_u64().ok_or("TYPE")?;
    let per = ((mtu - header) / 8) * 8;
    Ok(json!(payload.div_ceil(per)))
}

fn plus_prefix(args: &[Value]) -> bool {
    args.iter().filter_map(Value::as_str).any(|s| s.split_once('/').is_some_and(|(_, p)| p.starts_with('+')))
}

fn is_ipv6_cidr(args: &[Value]) -> bool {
    args.first().and_then(Value::as_str).is_some_and(|s| s.contains(':'))
}

/// IPv6 for the two CIDR operations whose summaries are family-neutral:
/// network address of a prefix, and the supernet at a shorter prefix.
fn ipv6_cidr(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    let need = if op == "net.supernet" { 2 } else { 1 };
    if args.len() != need {
        return Err("ARG");
    }
    let text = args[0].as_str().ok_or("TYPE")?;
    let (addr, prefix) = text.split_once('/').ok_or("CIDR")?;
    if prefix.is_empty() || !prefix.bytes().all(|b| b.is_ascii_digit()) {
        return Err("CIDR");
    }
    let ip: std::net::Ipv6Addr = addr.parse().map_err(|_| "CIDR")?;
    let p: u32 = prefix.parse().map_err(|_| "CIDR")?;
    if p > 128 {
        return Err("CIDR");
    }
    let new = if op == "net.supernet" {
        let np = args[1].as_u64().ok_or("TYPE")?;
        if np > 128 {
            return Err("DOMAIN");
        }
        if np as u32 > p {
            return Err("DOMAIN");
        }
        np as u32
    } else {
        p
    };
    let mask = if new == 0 { 0 } else { u128::MAX << (128 - new) };
    let net = std::net::Ipv6Addr::from(u128::from(ip) & mask);
    Ok(json!(format!("{net}/{new}")))
}

/// The frozen validation, then `f` on the channels in 0-255 units.
fn recompute_rgb(op: &str, args: &[Value], f: fn([f64; 3]) -> Vec<f64>) -> Result<Value, &'static str> {
    engine_v14::execute(op, args)?;
    let c: Vec<f64> = args[0].as_array().ok_or("TYPE")?.iter().filter_map(Value::as_f64).collect();
    if c.len() != 3 {
        return engine_v14::execute(op, args);
    }
    Ok(json!(f([c[0], c[1], c[2]])))
}

/// c = (max - r) / max on 0-255 values; k = (255 - max) / 255. The frozen form
/// subtracted after rounding k (m = 0.20000000000000454 for [0, 4, 5]) and
/// called anything darker than 1 - 1e-15 pure black.
fn rgb_to_cmyk(c: [f64; 3]) -> Vec<f64> {
    let mx = c[0].max(c[1]).max(c[2]);
    if mx == 0.0 {
        return vec![0.0, 0.0, 0.0, 1.0];
    }
    vec![(mx - c[0]) / mx, (mx - c[1]) / mx, (mx - c[2]) / mx, (255.0 - mx) / 255.0]
}

fn hue(c: [f64; 3], mx: f64, d: f64) -> f64 {
    if d == 0.0 {
        return 0.0;
    }
    let h = if mx == c[0] {
        60.0 * (((c[1] - c[2]) / d) % 6.0)
    } else if mx == c[1] {
        60.0 * ((c[2] - c[0]) / d + 2.0)
    } else {
        60.0 * ((c[0] - c[1]) / d + 4.0)
    };
    if h < 0.0 { h + 360.0 } else { h }
}

/// Differences taken on the 0-255 values before scaling (near-gray hues lost
/// digits when every channel was divided by 255 first).
fn rgb_to_hsv(c: [f64; 3]) -> Vec<f64> {
    let mx = c[0].max(c[1]).max(c[2]);
    let mn = c[0].min(c[1]).min(c[2]);
    let d = mx - mn;
    let s = if mx == 0.0 { 0.0 } else { d / mx };
    vec![hue(c, mx, d), s, mx / 255.0]
}

/// L = (max + min) / 510, S = d / (max + min) or d / (510 - max - min).
fn rgb_to_hsl(c: [f64; 3]) -> Vec<f64> {
    let mx = c[0].max(c[1]).max(c[2]);
    let mn = c[0].min(c[1]).min(c[2]);
    let d = mx - mn;
    let sum = mx + mn;
    let l = sum / 510.0;
    let s = if d == 0.0 {
        0.0
    } else if sum <= 255.0 {
        d / sum
    } else {
        d / (510.0 - sum)
    };
    vec![hue(c, mx, d), s, l]
}

/// DOMAIN when any number in the (nested) arguments is refused.
fn refuse_list(op: &str, args: &[Value], refuse: fn(f64) -> bool) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute(op, args)?;
    fn walk(v: &Value, refuse: fn(f64) -> bool, alpha_slot: bool) -> bool {
        match v {
            Value::Array(items) => {
                // in an RGBA quadruple the fourth number is alpha (0-1), not a channel
                let quad = items.len() == 4 && items.iter().all(Value::is_number);
                items.iter().enumerate().any(|(i, x)| walk(x, refuse, quad && i == 3))
            }
            Value::Number(n) => !alpha_slot && n.as_f64().is_some_and(refuse),
            _ => false,
        }
    }
    if args.iter().any(|a| walk(a, refuse, false)) {
        return Err("DOMAIN");
    }
    Ok(frozen)
}

/// One optional '#' ("##FF8800" was accepted).
fn hex_to_rgb(args: &[Value]) -> Result<Value, &'static str> {
    if let Some(s) = args.first().and_then(Value::as_str) {
        if s.trim().starts_with("##") {
            return Err("COLOR");
        }
    }
    engine_v14::execute("color.hex_to_rgb", args)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// `execute` skips `execute_canonical` for alias targets outside the four
    /// families, so it must claim nothing there.
    #[test]
    fn fixes_claim_their_four_families_only() {
        let probes: [Vec<Value>; 8] = [
            vec![],
            vec![json!(0)],
            vec![json!(-1.0)],
            vec![json!(2.0), json!(3.0)],
            vec![json!(2.0), json!(3.0), json!(4.0), json!(5.0)],
            vec![json!([1.0, 2.0, 4.0])],
            vec![json!("::1/128")],
            vec![json!("10.0.0.0/+8"), json!(1)],
        ];
        for spec in crate::registry::OPERATIONS.iter() {
            for args in &probes {
                if execute_canonical(spec.opcode, args).is_some() {
                    assert!(is_fixed_family(spec.opcode), "{}", spec.opcode);
                }
            }
        }
    }
}
