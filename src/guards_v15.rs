//! v1.5 input guards.
//!
//! The duplicate audit (`docs/V15_DUPLICATE_AUDIT.md`) found pairs of
//! operations for the same concept where one rejected a physically impossible
//! negative input (negative mass, area, resistance, ...) with `DOMAIN` and the
//! other silently returned a number. The looser implementations live in frozen
//! v1.2 modules, so the check is applied here, before dispatch, by
//! `engine_v15`: a listed argument that is a negative number gives `DOMAIN`.
//! Zero, non-numbers and missing arguments pass through unchanged, so arity,
//! type and division-by-zero errors keep their existing codes.
//!
//! The table between the GENERATED markers is produced from
//! `full_audit/guards_v15.json` by `scripts/gen_signatures_v15.py`.

use serde_json::Value;

pub const V15_GUARD_COUNT: usize = 18;

// BEGIN GENERATED V15_NONNEGATIVE
pub const V15_NONNEGATIVE: &[(&str, &[usize])] = &[
    ("fluid.flow_rate", &[0]),
    ("elec.rc_tau", &[0, 1]),
    ("elec.rl_tau", &[0]),
    ("phys.density", &[0]),
    ("fluid.density", &[0]),
    ("fluid.specific_gravity", &[0]),
    ("mech.velocity", &[1]),
    ("fluid.dynamic_pressure", &[0]),
    ("optics.beer_lambert", &[0, 1, 2]),
    ("elec.voltage_divider", &[1, 2]),
    ("mech.projectile_range", &[0]),
    ("fluid.reynolds", &[0, 2]),
    ("elec.xl", &[0, 1]),
    ("eng.power_vr", &[1]),
    ("elec.capacitor_energy", &[0]),
    ("elec.inductor_energy", &[0]),
    ("mech.spring_force", &[0]),
    ("data.compression_savings", &[1]),
];
// END GENERATED V15_NONNEGATIVE

/// Positions of `opcode`'s arguments that must not be negative.
pub fn nonnegative_args(opcode: &str) -> Option<&'static [usize]> {
    V15_NONNEGATIVE.iter().find(|(op, _)| *op == opcode).map(|(_, idx)| *idx)
}

/// `Err("DOMAIN")` when a guarded argument of the canonical `opcode` is a
/// negative number.
pub fn check(opcode: &str, args: &[Value]) -> Result<(), &'static str> {
    let Some(positions) = nonnegative_args(opcode) else { return Ok(()) };
    for &i in positions {
        if let Some(x) = args.get(i).and_then(Value::as_f64) {
            if x < 0.0 { return Err("DOMAIN"); }
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::registry;
    use serde_json::json;

    #[test]
    fn table_names_registered_operations_and_real_positions() {
        assert_eq!(V15_NONNEGATIVE.len(), V15_GUARD_COUNT);
        for (op, positions) in V15_NONNEGATIVE {
            let spec = registry::resolve(op).unwrap_or_else(|| panic!("{op} is not registered"));
            assert_eq!(spec.opcode, *op, "{op} must be canonical");
            assert!(!positions.is_empty(), "{op}");
            for &i in *positions {
                assert!(i < spec.args.len(), "{op}: position {i} beyond {:?}", spec.args);
            }
        }
    }

    #[test]
    fn negative_guarded_argument_is_domain() {
        assert_eq!(check("fluid.flow_rate", &[json!(-2.0), json!(3.0)]), Err("DOMAIN"));
        assert_eq!(check("fluid.flow_rate", &[json!(2.0), json!(-3.0)]), Ok(()), "velocity is signed");
        assert_eq!(check("fluid.flow_rate", &[json!(0.0), json!(3.0)]), Ok(()), "zero passes");
        assert_eq!(check("fluid.flow_rate", &[json!("x")]), Ok(()), "types are checked downstream");
        assert_eq!(check("math.add", &[json!(-1), json!(-2)]), Ok(()));
    }
}
