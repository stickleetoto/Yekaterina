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
    let result = match op {
        // data and network (theme v2.10)
        "data.transfer_seconds" | "data.throughput_bps" => guarded(op, args, |a| a[0] < 0.0, Some(|a| Some((a[0] / a[1]) * 8.0))),
        "data.throughput_Bps" | "data.compression_ratio" => guarded(op, args, |a| a[0] < 0.0, None),
        "data.overhead_percent" | "data.payload_efficiency" => guarded(op, args, |a| a[0] < 0.0 || a[0] > a[1], None),
        "data.entropy_uniform" => guarded(op, args, |a| a[0] < 1.0, None),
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