//! v1.5 execution shim.
//!
//! v1.5 input guards run first (`guards_v15`: physically impossible negative
//! inputs give `DOMAIN`), then the v2 defect fixes for frozen operations
//! (`fixes_v2`). Then v1.5 CAD geometry and v2 theme operations dispatch here.
//! Every other operation continues through the frozen v1.4 engine shim.

use serde_json::Value;

use crate::{cad_3d_v15, cad_mech_v15, cad_std_v15, cad_std_v2, cad_v15, data_v2, elec_v2, engine_v14, fixes_data_v2, fixes_linalg_v2, fixes_numeric_v2, fixes_physics_v2, fixes_signal_v2, fixes_stats_v2, fixes_v2, geo_v2, geometry_v2, guards_v15, math_v2, mech_v2, numeric_v2, numtheory_v2, registry, rotation_v2, signal_v2, stats_v2, thermo_v2};

/// Every operation runs inside `catch_unwind`: a panic in any layer (the
/// theme references found `alg.floor_div(-2^63, -1)` and
/// `series.chebyshev_eval` with no coefficients) used to end the job without a
/// reply, so the client waited until its timeout. It is now the error
/// `INTERNAL`, and the server keeps serving.
pub fn execute(opcode: &str, args: &[Value]) -> Result<Value, &'static str> {
    guarded(|| execute_unguarded(opcode, args))
}

fn guarded(f: impl FnOnce() -> Result<Value, &'static str>) -> Result<Value, &'static str> {
    std::panic::catch_unwind(std::panic::AssertUnwindSafe(f)).unwrap_or(Err("INTERNAL"))
}

fn execute_unguarded(opcode: &str, args: &[Value]) -> Result<Value, &'static str> {
    let spec = registry::resolve(opcode).ok_or("OP")?;
    guards_v15::check(spec.opcode, args)?;
    // Fixes for frozen operations found by the v2 theme references. Each fix
    // layer claims opcodes of its own families only, so it is called only for
    // those (v2.15; matching every layer against every opcode was the per-call
    // drift measured since v2.6). Within a family the layers keep their v2.12
    // order: the first to claim an opcode answers it. The family is taken from
    // the registered opcode, so a hidden alias is routed by its own family, as
    // the checks inside fixes_physics_v2 and fixes_data_v2 did.
    let family = spec.opcode.split('.').next().unwrap_or("");
    let fixed = match family {
        "math" | "base" | "alg" | "disc" | "int" | "dec" => fixes_v2::execute(spec.opcode, args),
        "num" | "cplx" | "series" | "optimize" => fixes_numeric_v2::execute(spec.opcode, args),
        "stat" | "prob" | "test" | "reg" | "info" => fixes_stats_v2::execute(spec.opcode, args),
        "mat" | "linalg" | "frame" => fixes_linalg_v2::execute(spec.opcode, args),
        "mech" | "phys" | "eng" | "elec" | "xfmr" | "thermo" | "fluid" | "chem" | "wave" | "optics" | "astro"
        | "geod" | "unit" => fixes_physics_v2::execute(spec.opcode, args),
        "data" | "time" => fixes_physics_v2::execute(spec.opcode, args).or_else(|| fixes_data_v2::execute(spec.opcode, args)),
        "net" | "color" => fixes_data_v2::execute(spec.opcode, args),
        "signal" => fixes_signal_v2::execute(spec.opcode, args),
        _ => None,
    };
    if let Some(result) = fixed {
        return result;
    }
    // v2.13: the full ISO 286-1 tables answer what cad_std_v15 rejects; it runs first
    if let Some(result) = cad_std_v2::execute(spec.opcode, args) {
        return result;
    }
    if let Some(result) = cad_v15::execute(spec.opcode, args) {
        return result;
    }
    if let Some(result) = cad_std_v15::execute(spec.opcode, args) {
        return result;
    }
    if let Some(result) = cad_mech_v15::execute(spec.opcode, args) {
        return result;
    }
    if let Some(result) = cad_3d_v15::execute(spec.opcode, args) {
        return result;
    }
    if let Some(result) = math_v2::execute(spec.opcode, args) {
        return result;
    }
    if let Some(result) = numtheory_v2::execute(spec.opcode, args) {
        return result;
    }
    if let Some(result) = numeric_v2::execute(spec.opcode, args) {
        return result;
    }
    if let Some(result) = stats_v2::execute(spec.opcode, args) {
        return result;
    }
    if let Some(result) = rotation_v2::execute(spec.opcode, args) {
        return result;
    }
    if let Some(result) = geometry_v2::execute(spec.opcode, args) {
        return result;
    }
    // The v2.6+ theme modules each own a few families; calling one only for its
    // families keeps every other operation at a prefix check (v2.10 measured
    // +6 % per call when all of them matched every opcode).
    let themed = match family {
        "mech" => mech_v2::execute(spec.opcode, args),
        "elec" => elec_v2::execute(spec.opcode, args),
        "fluid" | "thermo" | "chem" => thermo_v2::execute(spec.opcode, args),
        "geod" | "optics" | "astro" => geo_v2::execute(spec.opcode, args),
        "data" | "net" | "color" => data_v2::execute(spec.opcode, args),
        "signal" | "control" => signal_v2::execute(spec.opcode, args),
        _ => None,
    };
    if let Some(result) = themed {
        return result;
    }
    engine_v14::execute(spec.opcode, args)
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    /// The v2.14 dispatch, every layer tried in order: the routed dispatch
    /// must answer every opcode exactly as this does.
    fn unrouted(opcode: &str, args: &[Value]) -> Result<Value, &'static str> {
        type Layer = fn(&str, &[Value]) -> Option<Result<Value, &'static str>>;
        const CHAIN: &[Layer] = &[
            fixes_v2::execute, fixes_numeric_v2::execute, fixes_stats_v2::execute, fixes_linalg_v2::execute,
            fixes_physics_v2::execute, fixes_data_v2::execute, fixes_signal_v2::execute, cad_std_v2::execute,
            cad_v15::execute,
            cad_std_v15::execute, cad_mech_v15::execute, cad_3d_v15::execute, math_v2::execute,
            numtheory_v2::execute, numeric_v2::execute, stats_v2::execute, rotation_v2::execute,
            geometry_v2::execute,
        ];
        let spec = registry::resolve(opcode).ok_or("OP")?;
        guards_v15::check(spec.opcode, args)?;
        for layer in CHAIN {
            if let Some(result) = layer(spec.opcode, args) {
                return result;
            }
        }
        let themed = match spec.opcode.split('.').next().unwrap_or("") {
            "mech" => mech_v2::execute(spec.opcode, args),
            "elec" => elec_v2::execute(spec.opcode, args),
            "fluid" | "thermo" | "chem" => thermo_v2::execute(spec.opcode, args),
            "geod" | "optics" | "astro" => geo_v2::execute(spec.opcode, args),
            "data" | "net" | "color" => data_v2::execute(spec.opcode, args),
            "signal" | "control" => signal_v2::execute(spec.opcode, args),
            _ => None,
        };
        if let Some(result) = themed {
            return result;
        }
        engine_v14::execute(spec.opcode, args)
    }

    #[test]
    fn routing_answers_every_operation_as_the_unrouted_chain() {
        let probes = [
            vec![],
            vec![json!(0)],
            vec![json!(-1.0)],
            vec![json!(2.0), json!(3.0)],
            vec![json!(2.0), json!(3.0), json!(4.0)],
            vec![json!([1.0, 2.0, 4.0])],
            vec![json!([[1.0, 2.0], [3.0, 5.0]])],
            vec![json!("1_0"), json!("2")],
            vec![json!("::1/128")],
            vec![json!(1e308), json!(1e-308)],
        ];
        let mut checked = 0;
        for spec in registry::OPERATIONS.iter() {
            for args in &probes {
                let routed = execute(spec.opcode, args);
                let reference = guarded(|| unrouted(spec.opcode, args));
                assert_eq!(routed, reference, "{} {:?}", spec.opcode, args);
                checked += 1;
            }
        }
        assert!(checked >= 1613 * probes.len());
    }

    #[test]
    fn earlier_dispatch_is_preserved() {
        assert_eq!(execute("math.add", &[json!(20), json!(22)]).unwrap(), json!(42.0));
        assert_eq!(execute("rule_of_three", &[json!(2), json!(5), json!(8)]).unwrap(), json!(20.0));
        assert!(execute("xfmr.skin_depth", &[json!(60.0), json!(1.724e-8), json!(1.0)]).is_ok());
        assert_eq!(execute("geo.circle_area", &[json!(1.0)]).unwrap(), json!(std::f64::consts::PI));
    }

    #[test]
    fn guards_apply_to_canonical_names_and_aliases() {
        assert_eq!(execute("fluid.flow_rate", &[json!(-2.0), json!(3.0)]), Err("DOMAIN"));
        assert_eq!(execute("eng.flow_rate", &[json!(-2.0), json!(3.0)]), Err("DOMAIN"));
        assert_eq!(execute("fluid.flow_rate", &[json!(2.0), json!(3.0)]).unwrap(), json!(6.0));
        assert_eq!(execute("phys.density", &[json!(-4.0), json!(2.0)]), Err("DOMAIN"));
    }

    #[test]
    fn a_panicking_operation_is_an_error() {
        assert_eq!(guarded(|| panic!("a defect")), Err("INTERNAL"));
        assert_eq!(guarded(|| Ok(json!(1))), Ok(json!(1)));
        // was a panic (index out of bounds) and no reply; now an argument error
        assert_eq!(execute("series.chebyshev_eval", &[json!({"c": [], "lo": -1, "hi": 1}), json!(0)]), Err("ARG"));
    }

    #[test]
    fn every_cad_operation_is_dispatched() {
        for spec in registry::V15_CAD_OPERATIONS {
            assert_ne!(execute(spec.opcode, &[]), Err("OP"), "{}", spec.opcode);
        }
        for spec in registry::V2_OPERATIONS {
            assert_ne!(execute(spec.opcode, &[]), Err("OP"), "{}", spec.opcode);
        }
        assert_eq!(
            execute("intersect_lines", &[json!([0, 0]), json!([2, 2]), json!([0, 2]), json!([2, 0])]).unwrap(),
            json!([1.0, 1.0])
        );
        assert_eq!(
            execute("pcd_holes", &[json!([0, 0]), json!(1), json!(1), json!(0)]).unwrap(),
            json!([[1.0, 0.0]])
        );
    }
}
