//! Runs one operation: the sign check, the corrections of its row in
//! `operations.rs`, its own code, and the check of the result.
//!
//! No state and no `&self`: whatever is answered here may run on any thread
//! (`safety.rs`).

use serde_json::Value;

use crate::registry::{self, OperationSpec};
use crate::seal_v2::seal;

/// The answer of the operation called `name`.
pub fn execute(name: &str, args: &[Value]) -> Result<Value, &'static str> {
    run(registry::resolve(name).ok_or("OP")?, args)
}

/// The answer of an operation already looked up.
///
/// A panic in any module (the theme references found `alg.floor_div(-2^63, -1)`
/// and `series.chebyshev_eval` with no coefficients) used to end the job
/// without a reply, so the client waited until its timeout. It is the error
/// `INTERNAL`, and the server keeps serving.
pub fn run(spec: &OperationSpec, args: &[Value]) -> Result<Value, &'static str> {
    guarded(|| answer(spec, args))
}

fn guarded(f: impl FnOnce() -> Result<Value, &'static str>) -> Result<Value, &'static str> {
    std::panic::catch_unwind(std::panic::AssertUnwindSafe(f)).unwrap_or(Err("INTERNAL"))
}

fn answer(spec: &OperationSpec, args: &[Value]) -> Result<Value, &'static str> {
    signs(spec, args)?;
    for module in spec.fixed {
        if let Some(result) = module(spec.opcode, args) {
            return seal(spec.opcode, result?);
        }
    }
    seal(spec.opcode, computed(spec, args)?)
}

fn computed(spec: &OperationSpec, args: &[Value]) -> Result<Value, &'static str> {
    (spec.run)(spec.opcode, args).unwrap_or(Err("NYI"))
}

/// The operation without its corrections, for the modules that correct it.
pub fn uncorrected(name: &str, args: &[Value]) -> Result<Value, &'static str> {
    computed(registry::resolve(name).ok_or("OP")?, args)
}

/// `DOMAIN` when an argument that cannot be negative is.
///
/// Of two v1 operations for one concept, one refused a negative mass, area or
/// resistance and the other gave a number (`docs/V15_DUPLICATE_AUDIT.md`,
/// `full_audit/guards_v15.json`). Zero, other types and missing arguments pass,
/// so the errors for those stay what they are.
pub(crate) fn signs(spec: &OperationSpec, args: &[Value]) -> Result<(), &'static str> {
    let negative = |i: &usize| args.get(*i).and_then(Value::as_f64).is_some_and(|x| x < 0.0);
    if spec.nonneg.iter().any(negative) { Err("DOMAIN") } else { Ok(()) }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        bigint_v2, cad_3d_v15, cad_mech_v15, cad_std_v15, cad_std_v2, cad_v15, colour_v2, data_v2, date_v2, elec_v2, engine_v14, fin_v2,
        fixes_data_v2, fixes_linalg_v2, fixes_numeric_v2, fixes_physics_v2, fixes_signal_v2, fixes_stats_v2, fixes_v2, geo_v2, geodesic_v2,
        geometry_v2, hash_v2, math_v2, mech_v2, numeric_v2, numtheory_v2, product_v2, rotation_v2, signal_v2, stats_v2, thermo2_v2, thermo_v2,
    };
    use serde_json::json;

    /// The layers of v2.14, each tried in order, over the frozen v1.4 engine:
    /// the table must answer every opcode exactly as this does.
    fn layered(opcode: &str, args: &[Value]) -> Result<Value, &'static str> {
        type Layer = fn(&str, &[Value]) -> Option<Result<Value, &'static str>>;
        const CHAIN: &[Layer] = &[
            fixes_v2::execute, fixes_numeric_v2::execute, fixes_stats_v2::execute, fixes_linalg_v2::execute,
            fixes_physics_v2::execute, fixes_data_v2::execute, fixes_signal_v2::execute, cad_std_v2::execute,
            cad_v15::execute,
            cad_std_v15::execute, cad_mech_v15::execute, cad_3d_v15::execute, math_v2::execute,
            numtheory_v2::execute, numeric_v2::execute, stats_v2::execute, rotation_v2::execute,
            geometry_v2::execute, product_v2::geometry,
        ];
        let spec = registry::resolve(opcode).ok_or("OP")?;
        signs(spec, args)?;
        for layer in CHAIN {
            if let Some(result) = layer(spec.opcode, args) {
                return seal(spec.opcode, result?);
            }
        }
        let themed = match spec.opcode.split('.').next().unwrap_or("") {
            "mech" => mech_v2::execute(spec.opcode, args),
            "elec" => elec_v2::execute(spec.opcode, args),
            "fluid" | "thermo" | "chem" => {
                thermo_v2::execute(spec.opcode, args).or_else(|| thermo2_v2::execute(spec.opcode, args))
            }
            "geod" | "optics" | "astro" => {
                geo_v2::execute(spec.opcode, args).or_else(|| geodesic_v2::execute(spec.opcode, args))
            }
            "data" | "net" | "color" => {
                data_v2::execute(spec.opcode, args).or_else(|| colour_v2::execute(spec.opcode, args))
            }
            "signal" | "control" => signal_v2::execute(spec.opcode, args),
            "fin" => fin_v2::execute(spec.opcode, args),
            "alg" | "disc" => bigint_v2::execute(spec.opcode, args),
            "date" => date_v2::execute(spec.opcode, args),
            "hash" | "enc" => hash_v2::execute(spec.opcode, args),
            _ => None,
        };
        let value = themed.unwrap_or_else(|| engine_v14::execute(spec.opcode, args))?;
        seal(spec.opcode, value)
    }

    #[test]
    fn every_operation_answers_as_in_the_layers() {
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
            vec![json!("10.0.0.0/+8")],
            vec![json!(3), json!(5), json!(7)],
            vec![json!([1.0, 2.0, 4.0]), json!([2.0, 3.0, 7.0])],
            vec![json!({"e": "x"}), json!(0), json!(1)],
        ];
        let mut checked = 0;
        for spec in registry::OPERATIONS.iter() {
            for args in &probes {
                let now = execute(spec.opcode, args);
                let then = guarded(|| layered(spec.opcode, args));
                assert_eq!(now, then, "{} {:?}", spec.opcode, args);
                checked += 1;
            }
        }
        assert!(checked >= 1691 * probes.len());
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
        // the velocity is signed, zero passes, types are checked by the operation
        assert!(execute("fluid.flow_rate", &[json!(2.0), json!(-3.0)]).is_ok());
        assert!(execute("fluid.flow_rate", &[json!(0.0), json!(3.0)]).is_ok());
        assert_eq!(execute("fluid.flow_rate", &[json!("x"), json!(3.0)]), Err("TYPE"));
    }

    #[test]
    fn a_panicking_operation_is_an_error() {
        assert_eq!(guarded(|| panic!("a defect")), Err("INTERNAL"));
        assert_eq!(guarded(|| Ok(json!(1))), Ok(json!(1)));
        // was a panic (index out of bounds) and no reply; now an argument error
        assert_eq!(execute("series.chebyshev_eval", &[json!({"c": [], "lo": -1, "hi": 1}), json!(0)]), Err("ARG"));
    }

    #[test]
    fn every_operation_has_code() {
        for spec in registry::OPERATIONS {
            let answer = execute(spec.opcode, &[]);
            assert_ne!(answer, Err("OP"), "{}", spec.opcode);
            // the server answers these itself
            let control = crate::safety::control_op(spec.opcode).is_some();
            assert_eq!(matches!(answer, Err("NYI" | "CONTROL")), control, "{}", spec.opcode);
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
