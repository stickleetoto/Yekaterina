//! No NaN or infinity leaves the engine (v2.21, `docs/THEME_HARDENING.md`).
//!
//! JSON has no NaN: `json!(f64::NAN)` is `null`. Some fifty operations of the
//! frozen engine and a few later ones answered `null`, alone or inside a
//! list or object, when a value left the double range on the way
//! (`geo.rect_section(1e300, 1e-300)`). A `null` that is not an answer is
//! now `NONFINITE`.
//!
//! Applied to the families in which the fuzz found such results; the others
//! check their numbers themselves, and `scripts/fuzz_operations.py` watches
//! all of them.

use serde_json::Value;

/// Operations for which null says "none" or "undefined", with the keys of the
/// result that may hold it. "" is the whole result, "*" is anything inside.
const NULL_IS_AN_ANSWER: &[(&str, &[&str])] = &[
    ("astro.orbital_elements", &["a"]),                       // a parabola has no semi-major axis
    ("control.bode", &["magnitude_db"]),                      // a zero of the numerator: minus infinity dB
    ("control.second_order_metrics", &["peak_time", "settling_time"]), // no peak; never settles
    ("geo.mesh_properties", &["volume", "centroid", "inertia"]), // an open mesh
    ("linalg.condition_number", &[""]),                       // singular
    ("ode.convergence_rk4", &["order"]),                      // no error left to compare
    ("signal.freq_response", &["magnitude_db"]),              // as control.bode
    ("verify.convergence", &["p"]),                           // needs three values that differ
    ("verify.grid_convergence", &["p"]),
];

/// Whether results of this operation are looked through.
fn watched(family: &str) -> bool {
    matches!(
        family,
        "alg" | "astro" | "control" | "curve" | "geo" | "linalg" | "ode" | "optimize" | "reg" | "series" | "stat" | "test" | "verify"
    )
}

pub fn seal(opcode: &str, value: Value) -> Result<Value, &'static str> {
    match value {
        Value::Number(_) | Value::String(_) | Value::Bool(_) => return Ok(value),
        _ => {}
    }
    if !watched(opcode.split('.').next().unwrap_or("")) || !holds_null(&value) {
        return Ok(value);
    }
    let keys = NULL_IS_AN_ANSWER.iter().find(|(op, _)| *op == opcode).map_or(&[][..], |(_, keys)| *keys);
    let allowed = match &value {
        Value::Null => keys.contains(&""),
        Value::Object(map) => map.iter().all(|(key, item)| keys.contains(&key.as_str()) || !holds_null(item)),
        _ => false,
    };
    if allowed { Ok(value) } else { Err("NONFINITE") }
}

fn holds_null(value: &Value) -> bool {
    match value {
        Value::Null => true,
        Value::Array(items) => items.iter().any(holds_null),
        Value::Object(map) => map.values().any(holds_null),
        _ => false,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn a_null_is_an_error_unless_it_is_an_answer() {
        assert_eq!(seal("geo.rect_section", json!({"area": 1.0, "ix": null})), Err("NONFINITE"));
        assert_eq!(seal("linalg.gram", json!([[1.0, null], [null, 2.0]])), Err("NONFINITE"));
        assert_eq!(seal("verify.percent_error", json!(null)), Err("NONFINITE"));
        assert_eq!(seal("linalg.condition_number", json!(null)), Ok(json!(null)));
        let parabola = json!({"a": null, "e": 1.0});
        assert_eq!(seal("astro.orbital_elements", parabola.clone()), Ok(parabola));
        assert_eq!(seal("astro.orbital_elements", json!({"a": null, "e": null})), Err("NONFINITE"));
        assert_eq!(seal("data.validate", json!([null])), Ok(json!([null])));
    }
}
