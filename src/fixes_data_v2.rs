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
    if !matches!(op.split('.').next(), Some("data" | "net" | "color" | "time")) {
        return None;
    }
    if let Some((canonical, extra)) = crate::fixes_physics_v2::hidden_alias(op) {
        let mut full = args.to_vec();
        full.extend(extra.iter().map(|x| json!(x)));
        if let Some(result) = execute_canonical(canonical, &full) {
            return Some(result);
        }
    }
    execute_canonical(op, args)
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