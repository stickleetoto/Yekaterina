//! v1.5 execution shim.
//!
//! v1.5 input guards run first (`guards_v15`: physically impossible negative
//! inputs give `DOMAIN`), then the v2 defect fixes for frozen operations
//! (`fixes_*_v2`), the CAD modules and the v2 operations, each called only
//! for the opcode families it owns (v2.15). Every other operation continues
//! through the frozen v1.4 engine shim.

use serde_json::Value;

use crate::{bigint_v2, cad_3d_v15, cad_mech_v15, cad_std_v15, cad_std_v2, cad_v15, colour_v2, data_v2, date_v2, elec_v2, engine_v14, fin_v2, fixes_data_v2, fixes_linalg_v2, fixes_numeric_v2, fixes_physics_v2, fixes_signal_v2, fixes_stats_v2, fixes_v2, geo_v2, geodesic_v2, geometry_v2, hash_v2, guards_v15, math_v2, mech_v2, numeric_v2, numtheory_v2, product_v2, registry, rotation_v2, seal_v2, signal_v2, stats_v2, thermo2_v2, thermo_v2};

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

/// Every module above the frozen v1.4 engine claims opcodes of a few families
/// only (by name; none claims an opcode of another family), so each is called
/// only for its own families. Until v2.14 every fix layer (`fixes_*_v2`), CAD
/// module and v2 math module was matched against every opcode, the per-call
/// drift measured since v2.6 (roadmap O6); theme modules have been routed
/// this way since v2.10. Within a family the modules keep their v2.14 order,
/// so where two claim one opcode (`int.mod_*`: fixes_v2, then numtheory_v2;
/// the ISO 286 `cad.*`: cad_std_v2, then cad_std_v15) the earlier one
/// answers, as before:
///
/// fixes_v2, fixes_numeric_v2, fixes_stats_v2, fixes_linalg_v2,
/// fixes_physics_v2, fixes_data_v2, fixes_signal_v2, cad_std_v2, cad_v15,
/// cad_std_v15, cad_mech_v15, cad_3d_v15, math_v2, numtheory_v2, numeric_v2,
/// stats_v2, rotation_v2, geometry_v2, then the theme module of the family.
///
/// The family is the registered opcode's text before the first '.', so a
/// hidden alias is routed by its own family (as the v2.12 checks inside
/// `fixes_physics_v2` and `fixes_data_v2` did) and those two layers still
/// resolve it to its canonical operation themselves. A module that gains a
/// family must gain the arm here too; the test
/// `routing_answers_every_operation_as_the_unrouted_chain` checks every
/// registered operation against the unrouted chain.
fn execute_unguarded(opcode: &str, args: &[Value]) -> Result<Value, &'static str> {
    let spec = registry::resolve(opcode).ok_or("OP")?;
    guards_v15::check(spec.opcode, args)?;
    let routed = match spec.opcode.split('.').next().unwrap_or("") {
        "math" | "base" => fixes_v2::execute(spec.opcode, args).or_else(|| math_v2::execute(spec.opcode, args)),
        "alg" => fixes_v2::execute(spec.opcode, args)
            .or_else(|| math_v2::execute(spec.opcode, args))
            .or_else(|| numtheory_v2::execute(spec.opcode, args))
            .or_else(|| numeric_v2::execute(spec.opcode, args))
            .or_else(|| bigint_v2::execute(spec.opcode, args)),
        "int" => fixes_v2::execute(spec.opcode, args).or_else(|| numtheory_v2::execute(spec.opcode, args)),
        "disc" => fixes_v2::execute(spec.opcode, args).or_else(|| bigint_v2::execute(spec.opcode, args)),
        "dec" => fixes_v2::execute(spec.opcode, args),
        "num" | "cplx" => {
            fixes_numeric_v2::execute(spec.opcode, args).or_else(|| numeric_v2::execute(spec.opcode, args))
        }
        "series" | "optimize" => fixes_numeric_v2::execute(spec.opcode, args),
        "stat" | "prob" | "test" => {
            fixes_stats_v2::execute(spec.opcode, args).or_else(|| stats_v2::execute(spec.opcode, args))
        }
        "reg" | "info" => fixes_stats_v2::execute(spec.opcode, args),
        "mat" => fixes_linalg_v2::execute(spec.opcode, args).or_else(|| rotation_v2::execute(spec.opcode, args)),
        "linalg" | "frame" => fixes_linalg_v2::execute(spec.opcode, args),
        "phys" | "eng" | "wave" | "xfmr" => fixes_physics_v2::execute(spec.opcode, args),
        "mech" => fixes_physics_v2::execute(spec.opcode, args).or_else(|| mech_v2::execute(spec.opcode, args)),
        "elec" => fixes_physics_v2::execute(spec.opcode, args).or_else(|| elec_v2::execute(spec.opcode, args)),
        "fluid" | "chem" => {
            fixes_physics_v2::execute(spec.opcode, args).or_else(|| thermo_v2::execute(spec.opcode, args))
        }
        "thermo" => fixes_physics_v2::execute(spec.opcode, args)
            .or_else(|| thermo_v2::execute(spec.opcode, args))
            .or_else(|| thermo2_v2::execute(spec.opcode, args)),
        "geod" | "optics" | "astro" => {
            fixes_physics_v2::execute(spec.opcode, args)
                .or_else(|| geo_v2::execute(spec.opcode, args))
                .or_else(|| geodesic_v2::execute(spec.opcode, args))
        }
        "unit" => fixes_physics_v2::execute(spec.opcode, args).or_else(|| cad_std_v15::execute(spec.opcode, args)),
        "time" => fixes_physics_v2::execute(spec.opcode, args).or_else(|| fixes_data_v2::execute(spec.opcode, args)),
        "data" => fixes_physics_v2::execute(spec.opcode, args)
            .or_else(|| fixes_data_v2::execute(spec.opcode, args))
            .or_else(|| data_v2::execute(spec.opcode, args)),
        "net" => fixes_data_v2::execute(spec.opcode, args).or_else(|| data_v2::execute(spec.opcode, args)),
        "color" => fixes_data_v2::execute(spec.opcode, args)
            .or_else(|| data_v2::execute(spec.opcode, args))
            .or_else(|| colour_v2::execute(spec.opcode, args)),
        "signal" => fixes_signal_v2::execute(spec.opcode, args).or_else(|| signal_v2::execute(spec.opcode, args)),
        "control" => signal_v2::execute(spec.opcode, args),
        "geo" => cad_v15::execute(spec.opcode, args)
            .or_else(|| cad_mech_v15::execute(spec.opcode, args))
            .or_else(|| cad_3d_v15::execute(spec.opcode, args))
            .or_else(|| geometry_v2::execute(spec.opcode, args))
            .or_else(|| product_v2::geometry(spec.opcode, args)),
        "cad" => cad_std_v2::execute(spec.opcode, args)
            .or_else(|| cad_std_v15::execute(spec.opcode, args))
            .or_else(|| cad_mech_v15::execute(spec.opcode, args)),
        "fin" => fin_v2::execute(spec.opcode, args),
        "frac" => math_v2::execute(spec.opcode, args),
        "rot" => rotation_v2::execute(spec.opcode, args),
        "predicate" => geometry_v2::execute(spec.opcode, args),
        "date" => date_v2::execute(spec.opcode, args),
        "hash" | "enc" => hash_v2::execute(spec.opcode, args),
        _ => None,
    };
    let value = match routed {
        Some(result) => result?,
        None => engine_v14::execute(spec.opcode, args)?,
    };
    seal_v2::seal(spec.opcode, value)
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
            geometry_v2::execute, product_v2::geometry,
        ];
        let spec = registry::resolve(opcode).ok_or("OP")?;
        guards_v15::check(spec.opcode, args)?;
        for layer in CHAIN {
            if let Some(result) = layer(spec.opcode, args) {
                return seal_v2::seal(spec.opcode, result?);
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
        seal_v2::seal(spec.opcode, value)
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
