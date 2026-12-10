//! v1.5 aggregate registry: argument-signature overlay.
//!
//! 320 operations in the frozen v1.2 table (`src/registry.rs`) declare their
//! arguments only as `args...`. `yk.spec` reports the opcode, the argument
//! names and the return type and nothing else, so for those operations a model
//! could not tell what to pass or in which order.
//!
//! `src/registry.rs` is pinned by `SOURCE_INTEGRITY_V12.txt`, so the real names
//! live here and are laid over the v1.4 aggregate. Opcodes, aliases, return
//! types, summaries, search ranking and execution are unchanged: only `args`
//! differs, and only for the operations listed in `V15_SIGNATURES`.
//!
//! The table between the GENERATED markers is produced from
//! `full_audit/signatures_v15.json` by `scripts/gen_signatures_v15.py`;
//! `scripts/static_audit_v15.py` checks that the two agree.

use std::collections::HashMap;
use std::sync::OnceLock;

use crate::registry_v14 as legacy;

pub use legacy::{BUILTIN_COUNT, OperationSource, OperationSpec, capability_code, cost_code};

/// The placeholder the frozen v1.2 table uses when it names no arguments.
pub const UNNAMED_ARGS: &[&str] = &["args..."];

pub const V15_SIGNATURE_COUNT: usize = 320;

// BEGIN GENERATED V15_SIGNATURES
pub const V15_SIGNATURES: &[(&str, &[&str])] = &[
    ("alg.arithmetic_sum", &["first_term", "common_diff", "n_terms"]),
    ("alg.catalan", &["n"]),
    ("alg.ceil_div", &["dividend", "divisor"]),
    ("alg.combination_exact", &["n", "k"]),
    ("alg.crt_pair", &["residue1", "modulus1", "residue2", "modulus2"]),
    ("alg.divisor_count", &["n"]),
    ("alg.divisor_sum", &["n"]),
    ("alg.divisors", &["n"]),
    ("alg.double_factorial", &["n"]),
    ("alg.ext_gcd", &["a", "b"]),
    ("alg.factorial", &["n"]),
    ("alg.fibonacci", &["n"]),
    ("alg.floor_div", &["dividend", "divisor"]),
    ("alg.gcd_many", &["integers"]),
    ("alg.geometric_sum", &["first_term", "ratio", "n_terms"]),
    ("alg.harmonic_number", &["n"]),
    ("alg.is_prime", &["n"]),
    ("alg.lcm_many", &["integers"]),
    ("alg.lucas", &["n"]),
    ("alg.mobius", &["n"]),
    ("alg.mod_inverse", &["a", "modulus"]),
    ("alg.mod_pow", &["base", "exponent", "modulus"]),
    ("alg.next_prime", &["n"]),
    ("alg.permutation_exact", &["n", "k"]),
    ("alg.poly_derivative", &["coeffs_desc"]),
    ("alg.poly_eval", &["coeffs_desc", "x"]),
    ("alg.poly_integral", &["coeffs_desc"]),
    ("alg.prev_prime", &["n"]),
    ("alg.prime_count", &["n"]),
    ("alg.prime_factors", &["n"]),
    ("alg.quadratic_roots", &["a", "b", "c"]),
    ("alg.square_pyramidal", &["n"]),
    ("alg.stirling2", &["n", "k"]),
    ("alg.synthetic_div", &["coeffs_desc", "root"]),
    ("alg.totient", &["n"]),
    ("alg.triangular", &["n"]),
    ("cplx.abs", &["z"]),
    ("cplx.add", &["z1", "z2"]),
    ("cplx.approx_eq", &["z1", "z2", "tolerance"]),
    ("cplx.arg", &["z"]),
    ("cplx.conj", &["z"]),
    ("cplx.cos", &["z"]),
    ("cplx.cosh", &["z"]),
    ("cplx.div", &["z1", "z2"]),
    ("cplx.exp", &["z"]),
    ("cplx.from_imag", &["im"]),
    ("cplx.from_polar", &["r", "theta_rad"]),
    ("cplx.from_polar_deg", &["r", "theta_deg"]),
    ("cplx.from_real", &["re"]),
    ("cplx.is_imag", &["z"]),
    ("cplx.is_real", &["z"]),
    ("cplx.ln", &["z"]),
    ("cplx.mul", &["z1", "z2"]),
    ("cplx.norm_sq", &["z"]),
    ("cplx.normalize", &["z"]),
    ("cplx.phase_deg", &["z"]),
    ("cplx.pow_int", &["z", "n"]),
    ("cplx.pow_real", &["z", "p"]),
    ("cplx.recip", &["z"]),
    ("cplx.rotate", &["z", "angle_rad"]),
    ("cplx.rotate_deg", &["z", "angle_deg"]),
    ("cplx.scale", &["z", "factor"]),
    ("cplx.sin", &["z"]),
    ("cplx.sinh", &["z"]),
    ("cplx.sqrt", &["z"]),
    ("cplx.sub", &["z1", "z2"]),
    ("cplx.tan", &["z"]),
    ("cplx.tanh", &["z"]),
    ("cplx.to_polar", &["z"]),
    ("cplx.to_polar_deg", &["z"]),
    ("eng.capacitance_parallel", &["capacitances_f"]),
    ("eng.capacitance_series", &["capacitances_f"]),
    ("eng.conductance", &["resistance_ohm"]),
    ("eng.current_divider_two", &["total_current_a", "r1_ohm", "r2_ohm"]),
    ("eng.dynamic_pressure", &["density_kg_m3", "velocity_m_s"]),
    ("eng.efficiency", &["output", "input"]),
    ("eng.energy_capacitor", &["capacitance_f", "voltage_v"]),
    ("eng.energy_inductor", &["inductance_h", "current_a"]),
    ("eng.flow_rate", &["area_m2", "velocity_m_s"]),
    ("eng.gear_ratio", &["driven_teeth", "driver_teeth"]),
    ("eng.heat_power", &["heat_j", "time_s"]),
    ("eng.hydraulic_power", &["density_kg_m3", "gravity_m_s2", "flow_rate_m3_s", "head_m"]),
    ("eng.ideal_gas_pressure", &["moles", "temperature_k", "volume_m3"]),
    ("eng.ideal_gas_volume", &["moles", "temperature_k", "pressure_pa"]),
    ("eng.impedance_rc", &["resistance_ohm", "reactance_ohm"]),
    ("eng.impedance_rl", &["resistance_ohm", "reactance_ohm"]),
    ("eng.mechanical_advantage", &["output_force", "input_force"]),
    ("eng.ohm_current", &["voltage_v", "resistance_ohm"]),
    ("eng.ohm_resistance", &["voltage_v", "current_a"]),
    ("eng.ohm_voltage", &["current_a", "resistance_ohm"]),
    ("eng.power_ir", &["current_a", "resistance_ohm"]),
    ("eng.power_vi", &["voltage_v", "current_a"]),
    ("eng.power_vr", &["voltage_v", "resistance_ohm"]),
    ("eng.rc_tau", &["resistance_ohm", "capacitance_f"]),
    ("eng.reactance_capacitive", &["frequency_hz", "capacitance_f"]),
    ("eng.reactance_inductive", &["frequency_hz", "inductance_h"]),
    ("eng.resistance_parallel", &["resistances_ohm"]),
    ("eng.resistance_series", &["resistances_ohm"]),
    ("eng.reynolds", &["density_kg_m3", "velocity_m_s", "length_m", "viscosity_pa_s"]),
    ("eng.rl_tau", &["inductance_h", "resistance_ohm"]),
    ("eng.spring_constant", &["force_n", "displacement_m"]),
    ("eng.strain", &["delta_length", "length"]),
    ("eng.stress", &["force_n", "area_m2"]),
    ("eng.thermal_energy", &["mass_kg", "specific_heat_j_kg_k", "delta_t_k"]),
    ("eng.voltage_divider", &["vin_v", "r1_ohm", "r2_ohm"]),
    ("eng.young_modulus", &["stress_pa", "strain"]),
    ("mat.adjugate", &["matrix"]),
    ("mat.cholesky", &["matrix"]),
    ("mat.cofactor", &["matrix", "row", "col"]),
    ("mat.col", &["matrix", "index"]),
    ("mat.col_mean", &["matrix"]),
    ("mat.concat_cols", &["a", "b"]),
    ("mat.concat_rows", &["a", "b"]),
    ("mat.condition_inf", &["matrix"]),
    ("mat.diag_extract", &["matrix"]),
    ("mat.flatten", &["matrix"]),
    ("mat.hadamard", &["a", "b"]),
    ("mat.is_diagonal", &["matrix"]),
    ("mat.is_identity", &["matrix"]),
    ("mat.is_lower_triangular", &["matrix"]),
    ("mat.is_square", &["matrix"]),
    ("mat.is_symmetric", &["matrix"]),
    ("mat.is_upper_triangular", &["matrix"]),
    ("mat.lu", &["matrix"]),
    ("mat.max_abs", &["matrix"]),
    ("mat.mean", &["matrix"]),
    ("mat.minor", &["matrix", "row", "col"]),
    ("mat.norm1", &["matrix"]),
    ("mat.norm_inf", &["matrix"]),
    ("mat.power", &["matrix", "exponent"]),
    ("mat.qr", &["matrix"]),
    ("mat.rank", &["matrix"]),
    ("mat.reshape", &["values", "rows", "cols"]),
    ("mat.row", &["matrix", "index"]),
    ("mat.row_mean", &["matrix"]),
    ("mat.solve", &["a", "b"]),
    ("mat.swap_cols", &["matrix", "col_a", "col_b"]),
    ("mat.swap_rows", &["matrix", "row_a", "row_b"]),
    ("num.absolute_error", &["exact", "approx"]),
    ("num.argmax", &["values"]),
    ("num.argmin", &["values"]),
    ("num.backward_diff", &["samples", "step"]),
    ("num.central_diff", &["samples", "step"]),
    ("num.cumulative_trapezoid", &["x_values", "y_values"]),
    ("num.euler_ode", &["expr", "x0", "y0", "x_end", "n_steps"]),
    ("num.false_position", &["expr", "lower", "upper"]),
    ("num.forward_diff", &["samples", "step"]),
    ("num.geomspace", &["start", "stop", "count"]),
    ("num.integrate_midpoint", &["expr", "lower", "upper", "n_intervals"]),
    ("num.integrate_simpson_expr", &["expr", "lower", "upper", "n_intervals"]),
    ("num.interpolate_lagrange", &["x_nodes", "y_nodes", "x_query"]),
    ("num.interpolate_linear", &["x_nodes_asc", "y_nodes", "x_query"]),
    ("num.linspace", &["start", "stop", "count"]),
    ("num.logspace", &["start_exp", "stop_exp", "count"]),
    ("num.newton_forward_step", &["x", "f_x", "df_x", "damping"]),
    ("num.percent_error", &["exact", "approx"]),
    ("num.relative_error", &["exact", "approx"]),
    ("num.richardson_derivative", &["expr", "x", "h"]),
    ("num.rk4_ode", &["expr", "x0", "y0", "x_end", "n_steps"]),
    ("num.root_mean_square_error", &["actual", "predicted"]),
    ("num.secant", &["expr", "x0", "x1"]),
    ("num.second_derivative_expr", &["expr", "x", "h"]),
    ("num.trapezoid_uniform", &["samples", "step"]),
    ("phys.acceleration", &["delta_velocity_m_s", "time_s"]),
    ("phys.centripetal_accel", &["velocity_m_s", "radius_m"]),
    ("phys.centripetal_force", &["mass_kg", "velocity_m_s", "radius_m"]),
    ("phys.de_broglie", &["momentum_kg_m_s"]),
    ("phys.density", &["mass_kg", "volume_m3"]),
    ("phys.efficiency", &["output", "input"]),
    ("phys.escape_velocity", &["mass_kg", "radius_m"]),
    ("phys.force", &["mass_kg", "acceleration_m_s2"]),
    ("phys.frequency_from_period", &["period_s"]),
    ("phys.grav_force", &["mass1_kg", "mass2_kg", "distance_m"]),
    ("phys.hooke_force", &["spring_k_n_m", "displacement_m"]),
    ("phys.impulse", &["force_n", "time_s"]),
    ("phys.kinematic_s", &["initial_velocity_m_s", "acceleration_m_s2", "time_s"]),
    ("phys.kinematic_v", &["initial_velocity_m_s", "acceleration_m_s2", "time_s"]),
    ("phys.kinematic_v2", &["initial_velocity_m_s", "acceleration_m_s2", "distance_m"]),
    ("phys.kinetic_energy", &["mass_kg", "velocity_m_s"]),
    ("phys.mass_energy", &["mass_kg"]),
    ("phys.momentum", &["mass_kg", "velocity_m_s"]),
    ("phys.orbital_period", &["mass_kg", "radius_m"]),
    ("phys.orbital_velocity", &["mass_kg", "radius_m"]),
    ("phys.period_from_frequency", &["frequency_hz"]),
    ("phys.photon_energy", &["frequency_hz"]),
    ("phys.potential_energy", &["mass_kg", "gravity_m_s2", "height_m"]),
    ("phys.power", &["work_j", "time_s"]),
    ("phys.pressure", &["force_n", "area_m2"]),
    ("phys.projectile_max_height", &["velocity_m_s", "angle_rad"]),
    ("phys.projectile_range", &["velocity_m_s", "angle_rad", "gravity_m_s2"]),
    ("phys.projectile_time", &["velocity_m_s", "angle_rad"]),
    ("phys.speed", &["distance_m", "time_s"]),
    ("phys.spring_energy", &["spring_k_n_m", "displacement_m"]),
    ("phys.torque", &["radius_m", "force_n", "angle_rad"]),
    ("phys.wave_speed", &["frequency_hz", "wavelength_m"]),
    ("phys.weight", &["mass_kg", "gravity_m_s2"]),
    ("phys.work", &["force_n", "distance_m", "angle_rad"]),
    ("prob.bayes_negative", &["prior", "sensitivity", "specificity"]),
    ("prob.bayes_positive", &["prior", "sensitivity", "specificity"]),
    ("prob.bernoulli_mean", &["p"]),
    ("prob.bernoulli_pmf", &["x_0_or_1", "p"]),
    ("prob.bernoulli_variance", &["p"]),
    ("prob.binary_cross_entropy", &["y_true", "p_pred"]),
    ("prob.binomial_mean", &["n_trials", "p"]),
    ("prob.binomial_variance", &["n_trials", "p"]),
    ("prob.complement", &["p"]),
    ("prob.conditional", &["p_a_and_b", "p_b"]),
    ("prob.discrete_variance", &["values", "probs"]),
    ("prob.expected_value", &["values", "probs"]),
    ("prob.exponential_mean", &["rate"]),
    ("prob.exponential_variance", &["rate"]),
    ("prob.geometric_cdf", &["k_trials", "p"]),
    ("prob.geometric_mean", &["p"]),
    ("prob.geometric_pmf", &["k_trials", "p"]),
    ("prob.geometric_variance", &["p"]),
    ("prob.hypergeometric_pmf", &["population", "pop_successes", "draws", "k_successes"]),
    ("prob.intersection_independent", &["p_a", "p_b"]),
    ("prob.inv_logit", &["log_odds"]),
    ("prob.js_bernoulli", &["p", "q"]),
    ("prob.kl_bernoulli", &["p", "q"]),
    ("prob.logit", &["p"]),
    ("prob.negative_binomial_pmf", &["k_trials", "r_successes", "p"]),
    ("prob.normal_interval", &["lower", "upper", "mean", "sd"]),
    ("prob.normal_mean", &["mean", "sd"]),
    ("prob.normal_variance", &["mean", "sd"]),
    ("prob.normal_z", &["x", "mean", "sd"]),
    ("prob.normalize_weights", &["weights"]),
    ("prob.odds_ratio", &["p1", "p2"]),
    ("prob.poisson_mean", &["lambda"]),
    ("prob.poisson_variance", &["lambda"]),
    ("prob.total_probability", &["p_a_given_b", "p_b"]),
    ("prob.uniform_mean", &["lower", "upper"]),
    ("prob.uniform_variance", &["lower", "upper"]),
    ("prob.union_independent", &["p_a", "p_b"]),
    ("reg.correlation", &["x", "y"]),
    ("reg.linear", &["x", "y"]),
    ("reg.linear_intercept", &["x", "y"]),
    ("reg.linear_r2", &["x", "y"]),
    ("reg.linear_slope", &["x", "y"]),
    ("reg.mae", &["x", "y"]),
    ("reg.mse", &["x", "y"]),
    ("reg.origin_slope", &["x", "y"]),
    ("reg.predict", &["slope", "intercept", "x"]),
    ("reg.residuals", &["x", "y"]),
    ("reg.rmse", &["x", "y"]),
    ("reg.sse", &["x", "y"]),
    ("reg.standard_error", &["x", "y"]),
    ("reg.weighted_linear", &["x", "y", "weights"]),
    ("signal.apply_bartlett", &["samples"]),
    ("signal.apply_blackman", &["samples"]),
    ("signal.apply_hamming", &["samples"]),
    ("signal.apply_hann", &["samples"]),
    ("signal.clip", &["samples", "min_value", "max_value"]),
    ("signal.crest_factor", &["samples"]),
    ("signal.db10", &["power_ratio"]),
    ("signal.db20", &["amplitude_ratio"]),
    ("signal.dc_remove", &["samples"]),
    ("signal.dft", &["samples"]),
    ("signal.fft", &["samples_pow2"]),
    ("signal.from_db10", &["decibels"]),
    ("signal.from_db20", &["decibels"]),
    ("signal.idft", &["spectrum_re_im"]),
    ("signal.ifft", &["spectrum_re_im_pow2"]),
    ("signal.magnitude_spectrum", &["spectrum_re_im"]),
    ("signal.mean", &["samples"]),
    ("signal.pad_zero", &["samples", "target_length"]),
    ("signal.peak_to_peak", &["samples"]),
    ("signal.phase_spectrum", &["spectrum_re_im"]),
    ("signal.power_spectrum", &["spectrum_re_im"]),
    ("signal.rectify", &["samples"]),
    ("signal.resample_linear", &["samples", "n_output_points"]),
    ("signal.reverse", &["samples"]),
    ("signal.rfft", &["samples_pow2"]),
    ("signal.snr", &["signal_samples", "noise_samples"]),
    ("signal.std", &["samples"]),
    ("signal.variance", &["samples"]),
    ("signal.window_bartlett", &["n_points"]),
    ("signal.window_blackman", &["n_points"]),
    ("signal.window_hamming", &["n_points"]),
    ("signal.window_hann", &["n_points"]),
    ("signal.zcr_rate", &["samples"]),
    ("stat.autocorr", &["values", "lag"]),
    ("stat.center", &["values"]),
    ("stat.ecdf", &["values", "at_value"]),
    ("stat.entropy", &["labels"]),
    ("stat.five_number", &["values"]),
    ("stat.frequency", &["values"]),
    ("stat.gini_coefficient", &["nonneg_values"]),
    ("stat.gini_impurity", &["labels"]),
    ("stat.lag", &["values", "lag_steps"]),
    ("stat.mae", &["actual", "predicted"]),
    ("stat.mape", &["actual", "predicted"]),
    ("stat.median_abs_deviation", &["values"]),
    ("stat.mse", &["actual", "predicted"]),
    ("stat.outlier_iqr", &["values"]),
    ("stat.outlier_z", &["values"]),
    ("stat.pooled_mean", &["sample_a", "sample_b"]),
    ("stat.pooled_variance", &["sample_a", "sample_b"]),
    ("stat.quantile", &["values", "q_fraction"]),
    ("stat.quartiles", &["values"]),
    ("stat.ranks", &["values"]),
    ("stat.residuals", &["actual", "predicted"]),
    ("stat.rmse", &["actual", "predicted"]),
    ("stat.sample_covariance", &["x", "y"]),
    ("stat.spearman", &["x", "y"]),
    ("stat.sse", &["actual", "predicted"]),
    ("stat.standardize_sample", &["values"]),
    ("stat.trimmed_mean", &["values", "trim_pct_per_tail"]),
    ("stat.unique_count", &["values"]),
    ("stat.winsorized_mean", &["values", "winsor_pct_per_tail"]),
    ("test.chi_square_gof", &["observed", "expected"]),
    ("test.chi_square_independence", &["contingency_table"]),
    ("test.cohen_d", &["sample_a", "sample_b"]),
    ("test.f_variance_ratio", &["numerator_sample", "denominator_sample"]),
    ("test.mean_diff", &["sample_a", "sample_b"]),
    ("test.proportion_z", &["sample_proportion", "null_proportion", "n"]),
    ("test.t_one_sample", &["values", "hypothesized_mean"]),
    ("test.t_two_equal", &["sample_a", "sample_b"]),
    ("test.t_welch", &["sample_a", "sample_b"]),
    ("test.z_one_sample", &["sample_mean", "hypothesized_mean", "pop_sigma", "n"]),
];
// END GENERATED V15_SIGNATURES

fn overlaid() -> &'static HashMap<&'static str, OperationSpec> {
    static TABLE: OnceLock<HashMap<&'static str, OperationSpec>> = OnceLock::new();
    TABLE.get_or_init(|| {
        let names: HashMap<&'static str, &'static [&'static str]> =
            V15_SIGNATURES.iter().copied().collect();
        legacy::OPERATIONS
            .iter()
            .filter_map(|base| {
                names
                    .get(base.opcode)
                    .map(|args| (base.opcode, OperationSpec { args, ..*base }))
            })
            .collect()
    })
}

fn overlay(spec: &'static OperationSpec) -> &'static OperationSpec {
    overlaid().get(spec.opcode).unwrap_or(spec)
}

#[derive(Debug, Clone, Copy)]
pub struct OperationsView;

pub const OPERATIONS: OperationsView = OperationsView;

type OperationsIter = std::iter::Map<
    <legacy::OperationsView as IntoIterator>::IntoIter,
    fn(&'static OperationSpec) -> &'static OperationSpec,
>;

impl OperationsView {
    pub const fn len(&self) -> usize { BUILTIN_COUNT }
    pub const fn is_empty(&self) -> bool { false }

    pub fn iter(&self) -> OperationsIter {
        legacy::OPERATIONS.into_iter().map(overlay as fn(_) -> _)
    }
}

impl IntoIterator for OperationsView {
    type Item = &'static OperationSpec;
    type IntoIter = OperationsIter;

    fn into_iter(self) -> Self::IntoIter { self.iter() }
}

/// Same resolution as v1.4, with the argument names laid over the result.
pub fn resolve(name: &str) -> Option<&'static OperationSpec> {
    legacy::resolve(name).map(overlay)
}

/// Same results in the same order as v1.4, with the argument names laid over
/// each hit. Ranking never sees the new names, so discovery is unchanged.
pub fn search(query: &str, limit: usize) -> Vec<&'static OperationSpec> {
    legacy::search(query, limit).into_iter().map(overlay).collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::HashSet;

    fn is_name(s: &str) -> bool {
        !s.is_empty()
            && s.len() <= 24
            && s.starts_with(|c: char| c.is_ascii_lowercase())
            && s.chars().all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == '_')
    }

    #[test]
    fn overlay_covers_exactly_the_unnamed_operations() {
        assert_eq!(V15_SIGNATURES.len(), V15_SIGNATURE_COUNT);
        let listed: HashSet<&str> = V15_SIGNATURES.iter().map(|(op, _)| *op).collect();
        assert_eq!(listed.len(), V15_SIGNATURE_COUNT, "duplicate opcode in V15_SIGNATURES");
        let unnamed: HashSet<&str> = legacy::OPERATIONS
            .iter()
            .filter(|spec| spec.args == UNNAMED_ARGS)
            .map(|spec| spec.opcode)
            .collect();
        assert_eq!(listed, unnamed);
    }

    #[test]
    fn no_operation_is_left_unnamed() {
        assert_eq!(OPERATIONS.len(), 1429);
        assert_eq!(OPERATIONS.iter().count(), 1429);
        let left: Vec<&str> = OPERATIONS
            .iter()
            .filter(|spec| spec.args == UNNAMED_ARGS)
            .map(|spec| spec.opcode)
            .collect();
        assert!(left.is_empty(), "still unnamed: {left:?}");
    }

    #[test]
    fn names_are_compact_identifiers() {
        for (op, args) in V15_SIGNATURES {
            assert!(!args.is_empty(), "{op} has no names");
            for name in *args {
                assert!(is_name(name), "{op}: bad argument name {name:?}");
            }
            let unique: HashSet<&&str> = args.iter().collect();
            assert_eq!(unique.len(), args.len(), "{op}: repeated argument name");
        }
    }

    #[test]
    fn only_args_change() {
        for (base, now) in legacy::OPERATIONS.iter().zip(OPERATIONS.iter()) {
            assert_eq!(base.opcode, now.opcode);
            assert_eq!(base.aliases, now.aliases);
            assert_eq!(base.returns, now.returns);
            assert_eq!(base.summary, now.summary);
            assert_eq!(base.source, now.source);
        }
    }

    #[test]
    fn resolve_and_search_apply_the_overlay() {
        for (op, args) in V15_SIGNATURES {
            assert_eq!(resolve(op).unwrap().args, *args, "{op}");
        }
        for query in ["add", "standard deviation", "matrix inverse", "complex", "probability"] {
            let before: Vec<&str> = legacy::search(query, 10).iter().map(|s| s.opcode).collect();
            let after: Vec<&str> = search(query, 10).iter().map(|s| s.opcode).collect();
            assert_eq!(before, after, "search order changed for {query:?}");
        }
        assert!(search("arithmetic_sum", 5).iter().all(|spec| spec.args != UNNAMED_ARGS));
    }
}
