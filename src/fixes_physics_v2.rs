//! Defect fixes for frozen physics and engineering operations, found by the
//! v2.6 - v2.9 theme references (`verify/themes/mechanics.py`, ...;
//! `docs/THEME_PHYSICS.md`).
//!
//! Almost every defect is an intermediate result that overflows or underflows
//! although the answer is an ordinary double (v*v/r with v = r = 1e200, or
//! 2*pi*sqrt(m/k) with m/k = 1e-600). The frozen formula runs first; only when
//! it returns NONFINITE, or 0 for non-zero inputs, is the same quantity
//! evaluated in an order that keeps the intermediates in range. Every result
//! the frozen code got right is unchanged.

use serde_json::{json, Value};

use crate::engine_v14;
use crate::product_v2::{self, Form, F::{A, C}};

const TAU: f64 = std::f64::consts::TAU;
/// The gas constant of the frozen code (src/thermodynamics.rs, src/chemistry.rs).
const GAS_R: f64 = 8.31446261815324;

const ABC: Form = Form { num: &[A(0), A(1), A(2)], den: &[] };
const AB_C: Form = Form { num: &[A(0), A(1)], den: &[A(2)] };
const A_BC: Form = Form { num: &[A(0)], den: &[A(1), A(2)] };

pub fn execute(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    // A hidden alias (V15_HIDDEN) must answer exactly as its canonical operation
    // does, so it gets the canonical operation's fixes (phys.wave_speed is
    // wave.speed).
    // Only the physics and engineering families have fixes here (a cheap
    // reject keeps every other call at its v2.8 cost).
    let family = op.split('.').next().unwrap_or("");
    let fixed_family = PHYSICS_FAMILIES.contains(&family);
    if !fixed_family && !matches!(family, "data" | "time" | "unit") {
        return None;
    }
    // `execute_canonical` claims opcodes of PHYSICS_FAMILIES only, so an alias
    // whose canonical operation is in another family (time.* and data.* of
    // unit.*) skips copying its arguments, and a data, time or unit opcode is
    // not matched against the fixes at all (v2.15: a time.* alias of a unit.*
    // operation spent about 0.5 us a call in this layer and fixes_data_v2).
    if let Some((canonical, extra)) = hidden_alias(op).filter(|(c, _)| is_fixed_family(c)) {
        let mut full = args.to_vec();
        full.extend(extra.iter().map(|x| json!(x)));
        if let Some(result) = execute_canonical(canonical, &full) {
            // The canonical operation's sign guard has not seen these arguments:
            // the dispatcher checked the alias's own name. Errors keep their order.
            return Some(result.and_then(|value| crate::guards_v15::check(canonical, &full).map(|()| value)));
        }
    }
    if !fixed_family {
        return None;
    }
    execute_canonical(op, args)
}

fn is_fixed_family(op: &str) -> bool {
    PHYSICS_FAMILIES.contains(&op.split('.').next().unwrap_or(""))
}

const PHYSICS_FAMILIES: &[&str] = &["mech", "phys", "eng", "elec", "xfmr", "thermo", "fluid", "chem", "wave", "optics", "astro", "geod"];

/// V15_HIDDEN as a hash map: (canonical, extra arguments) of a hidden alias.
pub(crate) fn hidden_alias(op: &str) -> Option<(&'static str, &'static [&'static str])> {
    use std::collections::HashMap;
    use std::sync::OnceLock;
    static MAP: OnceLock<HashMap<&'static str, (&'static str, &'static [&'static str])>> = OnceLock::new();
    MAP.get_or_init(|| crate::registry::V15_HIDDEN.iter().map(|(h, c, e)| (*h, (*c, *e))).collect()).get(op).copied()
}

fn execute_canonical(op: &str, args: &[Value]) -> Option<Result<Value, &'static str>> {
    let alt: fn(&[f64]) -> Option<f64> = match op {
        // mechanics (theme v2.6)
        "mech.spring_period" | "mech.pendulum_period" => |a| Some(TAU * (a[0].sqrt() / a[1].sqrt())),
        "mech.centripetal_accel" | "eng.power_vr" => |a| Some(a[0] * (a[0] / a[1])),
        "mech.centripetal_force" => |a| Some(a[0] * (a[1] * (a[1] / a[2]))),
        "mech.rpm_to_rad_s" => |a| Some(a[0] * (TAU / 60.0)),
        "mech.rad_s_to_rpm" => |a| Some(a[0] * (60.0 / TAU)),
        "mech.rolling_rpm" => |a| Some((a[0] / a[1]) * (60.0 / TAU)),
        "phys.kinematic_v2" => |a| {
            // sqrt(u^2 + 2 a s) with the terms scaled by their size
            let t = 2.0 * a[1] * a[2];
            let m = a[0].abs().max(t.abs().sqrt());
            if !m.is_finite() || m == 0.0 {
                return None;
            }
            let v = (a[0] / m) * (a[0] / m) + 2.0 * (a[1] / m) * (a[2] / m);
            (v >= 0.0).then(|| m * v.sqrt())
        },
        "eng.current_divider_two" => |a| Some(a[0] * ((a[2] / 2.0) / (a[1] / 2.0 + a[2] / 2.0))),
        "eng.resistance_parallel" | "eng.capacitance_series" => return Some(reciprocal_sum(op, args)),
        "eng.resistance_series" | "eng.capacitance_parallel" => return Some(sized(op, args)),
        // electrical (theme v2.7)
        "elec.parallel_two" => return Some(nonneg_then(op, args, &[0, 1], |a| {
            let (lo, hi) = (a[0].min(a[1]), a[0].max(a[1]));
            Some(lo / (1.0 + lo / hi))
        })),
        "elec.current_divider_r1" => return Some(nonneg_then(op, args, &[1, 2], |a| Some(a[0] * ((a[2] / 2.0) / (a[1] / 2.0 + a[2] / 2.0))))),
        "elec.voltage_divider" => |a| Some(a[0] * ((a[2] / 2.0) / (a[1] / 2.0 + a[2] / 2.0))),
        "elec.transformer_voltage" => |a| [a[0] * (a[2] / a[1]), (a[0] / a[1]) * a[2]].into_iter().find(|y| y.is_finite() && *y != 0.0),
        "elec.resonant_frequency" => |a| Some((1.0 / TAU) / a[0].sqrt() / a[1].sqrt()),
        "elec.wire_area" => |a| Some(std::f64::consts::PI * (a[0] / 2.0) * (a[0] / 2.0)),
        "elec.coulomb_force" => return Some(inverse_square(op, args, 2, |a| Some(COULOMB_K * (a[0] / a[2]) * (a[1] / a[2])))),
        "elec.electric_field_point" => return Some(inverse_square(op, args, 1, |a| Some(COULOMB_K * (a[0] / a[1]) / a[1]))),
        "xfmr.rogowski_factor" => return Some(rogowski(op, args)),
        "xfmr.dowell_foil_ac_factor" => return Some(dowell(op, args)),
        // heat, fluids and chemistry (theme v2.8)
        "thermo.wien_peak" => return Some(recompute(op, args, |a| Some(WIEN_B / a[0]))),
        "thermo.stefan_flux" => return Some(recompute(op, args, |a| Some(fourth_power(a[0] * SIGMA, a[1])))),
        "thermo.blackbody_power" => return Some(recompute(op, args, |a| Some(fourth_power(SIGMA * a[0], a[1])))),
        "thermo.radiation" => return Some(recompute(op, args, |a| Some(radiation(a[0] * SIGMA * a[1], a[2], a[3])))),
        "thermo.fourier_number" => return Some(fourier(op, args)),
        "thermo.celsius_to_rankine" => |a| Some(((a[0] + 273.15) / 5.0) * 9.0),
        "thermo.rankine_to_celsius" => |a| Some((a[0] / 9.0) * 5.0 - 273.15),
        "fluid.orifice_flow" => return Some(refuse_negative(op, args, &[2, 3])),
        "fluid.terminal_velocity_stokes" => return Some(refuse_negative(op, args, &[0])),
        "fluid.area" => return Some(refuse_negative(op, args, &[0, 1])),
        "chem.moles_from_mass" => return Some(refuse_negative(op, args, &[0])),
        // products whose partial results leave the range (theme v2.16)
        "thermo.convection" | "thermo.thermal_stress" | "thermo.heat" | "thermo.linear_expansion" | "thermo.volume_expansion"
        | "eng.thermal_energy" | "phys.potential_energy" | "mech.output_torque" | "fluid.hydrostatic_pressure" | "fluid.buoyant_force"
        | "chem.beer_lambert" | "chem.boiling_point_elevation" | "chem.freezing_point_depression" | "optics.beer_lambert" =>
            return Some(product_v2::execute(op, args, &ABC)),
        "thermo.area_expansion" => return Some(product_v2::execute(op, args, &Form { num: &[C(2.0), A(0), A(1), A(2)], den: &[] })),
        "fluid.stokes_drag" =>
            return Some(product_v2::execute(op, args, &Form { num: &[C(6.0 * std::f64::consts::PI), A(0), A(1), A(2)], den: &[] })),
        "chem.osmotic_pressure" => return Some(product_v2::execute(op, args, &Form { num: &[A(2), A(0), C(GAS_R), A(1)], den: &[] })),
        "eng.hydraulic_power" => return Some(product_v2::execute(op, args, &Form { num: &[A(0), A(1), A(2), A(3)], den: &[] })),
        "fluid.pump_power" => return Some(product_v2::execute(op, args, &Form { num: &[A(0), A(1), A(2), A(3)], den: &[A(4)] })),
        "thermo.conduction" | "fluid.reynolds" => return Some(product_v2::execute(op, args, &Form { num: &[A(0), A(1), A(2)], den: &[A(3)] })),
        "thermo.specific_heat" | "thermo.delta_t" | "thermo.thermal_diffusivity" | "fluid.pressure_head" | "fluid.bulk_velocity" =>
            return Some(product_v2::execute(op, args, &A_BC)),
        "thermo.thermal_resistance" => return Some(refused(args, &[0]).unwrap_or_else(|| product_v2::execute(op, args, &A_BC))),
        "chem.dilution_v2" | "chem.dilution_c2" => return Some(refused(args, &[0, 1]).unwrap_or_else(|| product_v2::execute(op, args, &AB_C))),
        "fluid.continuity_velocity2" | "elec.resistivity" | "elec.resistance_from_resistivity" | "elec.transformer_current" =>
            return Some(product_v2::execute(op, args, &AB_C)),
        "thermo.ideal_gas_pressure" | "thermo.ideal_gas_volume" =>
            return Some(product_v2::execute(op, args, &Form { num: &[A(0), C(GAS_R), A(1)], den: &[A(2)] })),
        "thermo.ideal_gas_moles" | "thermo.ideal_gas_temp" | "fluid.ideal_gas_density" =>
            return Some(product_v2::execute(op, args, &Form { num: &[A(0), A(1)], den: &[C(GAS_R), A(2)] })),
        // waves and optics (theme v2.9)
        "wave.db_intensity" => |a| Some(10.0 * (a[0].log10() - a[1].log10())),
        "wave.db_amplitude" | "wave.sound_pressure_level" => |a| Some(20.0 * (a[0].log10() - a[1].log10())),
        "optics.absorbance" => |a| Some(-(a[1].log10() - a[0].log10())),
        "wave.pressure_from_spl" => return Some(guarded(op, args, |a| a.len() == 2 && a[1] <= 0.0, Some(|a| {
            let p = 10f64.powf(a[0] / 40.0);
            Some(a[1] * p * p)
        }))),
        "wave.string_speed" => |a| Some(a[0].sqrt() / a[1].sqrt()),
        "wave.string_fundamental" => |a| [(0.5 / a[0]) * (a[1].sqrt() / a[2].sqrt()), 0.5 * (a[1].sqrt() / a[2].sqrt()) / a[0]]
            .into_iter().find(|y| y.is_finite() && *y != 0.0),
        "wave.open_pipe_fundamental" => |a| Some((a[1] / 2.0) / a[0]),
        "wave.closed_pipe_fundamental" => |a| Some((a[1] / 4.0) / a[0]),
        "wave.sound_intensity_sphere" | "optics.inverse_square_intensity" => return Some(inverse_square(op, args, 1, |a| {
            Some((a[0] / (4.0 * std::f64::consts::PI)) / a[1] / a[1])
        })),
        "wave.transmission_intensity" => return Some(guarded(op, args, |a| a.len() == 2 && (a[0] < 0.0 || a[1] < 0.0), Some(|a| {
            let m = a[0].max(a[1]);
            let (x, y) = (a[0] / m, a[1] / m);
            Some(4.0 * x * y / ((x + y) * (x + y)))
        }))),
        "wave.reflection_pressure" => return Some(guarded(op, args, |a| a.len() == 2 && (a[0] < 0.0 || a[1] < 0.0), Some(|a| {
            Some((a[1] / 2.0 - a[0] / 2.0) / (a[1] / 2.0 + a[0] / 2.0))
        }))),
        "optics.reflection_normal" => return Some(guarded(op, args, |a| a.len() == 2 && (a[0] < 0.0 || a[1] < 0.0), Some(|a| {
            let r = (a[0] / 2.0 - a[1] / 2.0) / (a[0] / 2.0 + a[1] / 2.0);
            Some(r * r)
        }))),
        "optics.solid_angle_cone" => return Some(recompute(op, args, |a| {
            // 2 pi (1 - cos x) = 4 pi sin^2(x / 2), without the cancellation
            let s = (a[0] / 2.0).sin();
            Some(4.0 * std::f64::consts::PI * s * s)
        })),
        "optics.thin_lens_image" | "optics.thin_lens_object" => return Some(recompute(op, args, |a| {
            // 1 / (1/f - 1/d) = f d / (d - f)
            let d = a[1] - a[0];
            [a[0] * a[1] / d, (a[0] / d) * a[1], a[0] * (a[1] / d)].into_iter().find(|y| y.is_finite())
        })),
        "optics.thin_lens_f" | "optics.mirror_f" => return Some(recompute(op, args, |a| {
            // 1 / (1/a + 1/b) = a b / (a + b)
            let s = a[0] + a[1];
            [a[0] * a[1] / s, (a[0] / s) * a[1], a[0] * (a[1] / s)].into_iter().find(|y| y.is_finite())
        })),
        "optics.critical_angle" => return Some(recompute(op, args, |a| {
            Some(a[1].atan2(((a[0] - a[1]) * (a[0] + a[1])).sqrt()))
        })),
        "optics.diffraction_grating_angle" => return Some(grating(op, args)),
        // sign guards that sibling operations already had
        "wave.speed" => return Some(guarded(op, args, |a| a.len() == 2 && (a[0] < 0.0 || a[1] < 0.0), None)),
        "wave.frequency" | "wave.angular_frequency" | "wave.acoustic_impedance" | "optics.aperture_diameter" | "optics.transmittance" =>
            return Some(guarded(op, args, |a| a.iter().any(|x| *x < 0.0), None)),
        "wave.doppler_observer" => return Some(guarded(op, args, |a| a.len() == 3 && a[1] + a[2] < 0.0, None)),
        "wave.doppler_full" => return Some(guarded(op, args, |a| a.len() == 4 && a[1] + a[2] < 0.0, None)),
        "wave.doppler_source" => return Some(guarded(op, args, |a| a.len() == 3 && a[1] <= 0.0, None)),
        "optics.doppler_light_approx" => return Some(guarded(op, args, |a| a.len() == 2 && a[1].abs() >= 299_792_458.0, None)),
        "wave.rms_sine" => return Some(recompute(op, args, |a| Some(a[0].abs() / std::f64::consts::SQRT_2))),
        "wave.peak_sine" => return Some(guarded(op, args, |a| a.len() == 1 && a[0] < 0.0, None)),
        "wave.sound_speed_air" => return Some(guarded(op, args, |a| a.len() == 1 && a[0] < -273.15, None)),
        "wave.wavelength_temperature_air" => return Some(guarded(op, args, |a| a.len() == 2 && a[1] < -273.15, None)),
        "wave.standing_nodes" | "wave.standing_antinodes" =>
            return Some(if args.len() == 1 && args[0].as_u64() == Some(0) { Err("DOMAIN") } else { engine_v14::execute(op, args) }),
        "optics.snell_sin2" => return Some(snell(op, args)),
        "optics.brewster_angle" => return Some(guarded(op, args, |a| a.len() == 2 && a[1] < 0.0, None)),
        "optics.airy_radius" => return Some(guarded(op, args, |a| a.len() == 2 && (a[0] < 0.0 || a[1] < 0.0), None)),
        "optics.depth_of_field_hyperfocal" => return Some(guarded(op, args, |a| a.len() == 3 && a[0] <= 0.0, None)),
        // astronomy and geodesy (theme v2.9)
        "geod.deg_to_dms" => return Some(deg_to_dms(args)),
        "geod.dms_to_deg" => return Some(dms_to_deg(args)),
        "geod.normalize_lon" => return Some(recompute(op, args, |a| Some(norm_lon(a[0])))),
        "geod.antipode_lon" => return Some(recompute(op, args, |a| {
            let y = norm_lon(a[0]);
            Some(norm_lon(if y >= 0.0 { y - 180.0 } else { y + 180.0 }))
        })),
        "geod.central_angle" => return Some(near_antipode(op, args, 1.0)),
        "geod.great_circle_distance" => return Some(near_antipode(op, args, EARTH_R)),
        "geod.equirect_distance" => return Some(recompute(op, args, |a| {
            let x = norm_lon(a[3] - a[1]).to_radians() * ((a[0] + a[2]) / 2.0).to_radians().cos();
            let y = (a[2] - a[0]).to_radians();
            Some(EARTH_R * x.hypot(y))
        })),
        "geod.initial_bearing" => return Some(recompute(op, args, |a| {
            let (p1, p2, dl) = (a[0].to_radians(), a[2].to_radians(), (a[3] - a[1]).to_radians());
            let b = (dl.sin() * p2.cos()).atan2(p1.cos() * p2.sin() - p1.sin() * p2.cos() * dl.cos()).to_degrees();
            let b = if b < 0.0 { b + 360.0 } else { b };
            Some(if b >= 360.0 { 0.0 } else { b })
        })),
        "geod.destination_lat" => return Some(recompute(op, args, |a| {
            // latitude of the destination as atan2(z, hypot(x, y)), not asin(z) near +-1
            let (p1, b, d) = (a[0].to_radians(), a[2].to_radians(), a[3] / EARTH_R);
            let x = p1.cos() * d.cos() - p1.sin() * d.sin() * b.cos();
            let y = d.sin() * b.sin();
            let z = p1.sin() * d.cos() + p1.cos() * d.sin() * b.cos();
            Some(z.atan2(x.hypot(y)).to_degrees())
        })),
        "geod.mercator_y" => return Some(recompute(op, args, |a| {
            // R ln tan(pi/4 + phi/2) = R asinh(tan phi), exact 0 at the equator
            Some(EARTH_R * a[0].clamp(-85.051_128_78, 85.051_128_78).to_radians().tan().asinh())
        })),
        "geod.mercator_lat" => return Some(recompute(op, args, |a| Some((a[0] / EARTH_R).sinh().atan().to_degrees()))),
        "geod.geocentric_radius" => return Some(recompute(op, args, |a| {
            let (b, wa) = (WGS84_A * (1.0 - WGS84_F), WGS84_A);
            let (s, c) = a[0].to_radians().sin_cos();
            let n = (wa * wa * c).powi(2) + (b * b * s).powi(2);
            let d = (wa * c).powi(2) + (b * s).powi(2);
            Some((n / d).sqrt())
        })),
        "geod.deg_lat_to_m" => |a| Some(a[0] * (std::f64::consts::PI * EARTH_R / 180.0)),
        "geod.horizon_distance" => |a| Some(a[0].sqrt() * (2.0 * EARTH_R + a[0]).sqrt()),
        "geod.radius_from_volume" => |a| Some((a[0] / (4.0 / 3.0 * std::f64::consts::PI)).cbrt()),
        "astro.kepler_period" => return Some(kepler_period(args)),
        "astro.gravitational_force" => |a| Some(G * (a[0] / a[2]) * (a[1] / a[2])),
        "astro.escape_velocity" => |a| [(2.0 * G).sqrt() * a[0].sqrt() / a[1].sqrt(), (2.0 * G).sqrt() * (a[0] / a[1]).sqrt(), (2.0 * G * a[0]).sqrt() / a[1].sqrt()]
            .into_iter().find(|y| y.is_finite() && *y != 0.0),
        "astro.luminosity_flux" => |a| Some((a[0] / (4.0 * std::f64::consts::PI)) / a[1] / a[1]),
        "astro.sphere_density" => |a| Some((a[0] / (4.0 / 3.0 * std::f64::consts::PI)) / a[1] / a[1] / a[1]),
        "astro.equilibrium_temperature" => |a| Some(a[0] * (a[1] / (2.0 * a[2])).sqrt() * (1.0 - a[3]).powf(0.25)),
        "astro.orbital_period" => |a| Some(TAU * a[1] * (a[1] / (G * a[0])).sqrt()),
        "astro.hohmann_transfer_time" => |a| {
            let s = a[1] / 2.0 + a[2] / 2.0;
            Some(std::f64::consts::PI * s * (s / a[0]).sqrt())
        },
        "astro.flux_magnitude_diff" => |a| Some(-2.5 * (a[0].log10() - a[1].log10())),
        "astro.hohmann_delta_v1" | "astro.hohmann_delta_v2" => return Some(hohmann(op, args)),
        "astro.rocket_delta_v" => return Some(recompute(op, args, |a| {
            // ln(m0/m1): log1p near 1 (cancellation), the ratio's log when it is
            // well conditioned, and ln m0 - ln m1 only when the ratio overflows.
            let d = (a[1] - a[2]) / a[2];
            let r = a[1] / a[2];
            let l = if d < 1.0 { d.ln_1p() } else if r.is_finite() { r.ln() } else { a[1].ln() - a[2].ln() };
            Some(a[0] * l)
        })),
        "astro.synodic_period" => return Some(recompute(op, args, |a| {
            // 1 / |1/p1 - 1/p2| = p1 p2 / |p2 - p1|
            let d = (a[1] - a[0]).abs();
            [a[0] * a[1] / d, (a[0] / d) * a[1], a[0] * (a[1] / d)].into_iter().find(|y| y.is_finite())
        })),
        "astro.stefan_boltzmann_luminosity" => return Some(recompute(op, args, |a| {
            Some(fourth_power(4.0 * std::f64::consts::PI * SIGMA * a[0] * a[0], a[1]))
        })),
        _ => return None,
    };
    Some(with_fallback(op, args, alt))
}

/// The Coulomb constant of the frozen code (src/electrical.rs).
const COULOMB_K: f64 = 8.9875517923e9;

/// Resistances must be >= 0 (a negative one passed when the sum was positive).
fn nonneg_then(op: &str, args: &[Value], idx: &[usize], alt: fn(&[f64]) -> Option<f64>) -> Result<Value, &'static str> {
    if let Some(a) = numbers(args) {
        if a.len() > *idx.iter().max().unwrap() && idx.iter().any(|&i| a[i] < 0.0) {
            return Err("DOMAIN");
        }
    }
    with_fallback(op, args, alt)
}

/// k q / r^n with r > 0: a negative distance passed through r^2, and r^2
/// underflowed to 0 (DOMAIN) for a valid r near 1e-170.
fn inverse_square(op: &str, args: &[Value], r_at: usize, alt: fn(&[f64]) -> Option<f64>) -> Result<Value, &'static str> {
    let Some(a) = numbers(args) else { return engine_v14::execute(op, args) };
    if a.len() != r_at + 1 {
        return engine_v14::execute(op, args);
    }
    if a[r_at] < 0.0 {
        return Err("DOMAIN");
    }
    match engine_v14::execute(op, args) {
        Err("DOMAIN") if a[r_at] > 0.0 && a.iter().all(|x| x.is_finite()) => match alt(&a) {
            Some(y) if y.is_finite() => Ok(json!(y)),
            _ => Err("NONFINITE"),
        },
        _ => with_fallback(op, args, alt),
    }
}

/// Rogowski factor 1 - (1 - e^-r)/r, r = pi h / w: below r = 1 by its
/// alternating series sum (-1)^(n+1) r^n / (n+1)! (the closed form cancelled:
/// h/w = 1e-17 was NONFINITE, 1e-8 lost 9 digits).
fn rogowski(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute(op, args);
    if matches!(frozen, Err(e) if e != "NONFINITE") {
        return frozen;
    }
    let (Some(h), Some(w)) = (args[0].as_f64(), args[1].as_f64()) else { return frozen };
    let r = std::f64::consts::PI * h / w;
    if !(r < 1.0) || r <= 0.0 {
        return frozen;
    }
    let (mut term, mut sum, mut n) = (r / 2.0, 0.0f64, 1.0f64);
    while term != 0.0 && term.abs() > f64::EPSILON * sum.abs() * 0.25 {
        sum += term;
        n += 1.0;
        term *= -r / (n + 1.0);
    }
    Ok(json!(sum))
}

/// Dowell's foil factor below x = 2 from the power series of its four
/// hyperbolic-trigonometric combinations, whose terms are all positive
/// (the closed form cancelled between x = 1e-3 and about 0.01).
fn dowell(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute(op, args);
    if matches!(frozen, Err(e) if e != "NONFINITE") {
        return frozen;
    }
    let (Some(t), Some(d), Some(m)) = (args[0].as_f64(), args[1].as_f64(), args[2].as_u64()) else { return frozen };
    let x = t / d;
    if !(x < 2.0) || x <= 0.0 {
        return frozen;
    }
    // sum over k of y^(4k + p) / (4k + p)!
    let series = |y: f64, p: i32| {
        let mut term = 1.0;
        for j in 1..=p {
            term *= y / j as f64;
        }
        let (mut sum, mut k) = (0.0f64, p);
        while term != 0.0 && term > f64::EPSILON * sum * 0.25 {
            sum += term;
            for _ in 0..4 {
                k += 1;
                term *= y / k as f64;
            }
        }
        sum
    };
    let m = m as f64;
    let skin = x * series(2.0 * x, 1) / series(2.0 * x, 2);
    let proximity = (2.0 / 3.0) * (m * m - 1.0) * x * series(x, 3) / series(x, 0);
    let factor = skin + proximity;
    if factor.is_finite() && factor >= 1.0 { Ok(json!(factor)) } else { frozen }
}

/// Exact SI 2019 values (h, c, k exact): sigma = 2 pi^5 k^4 / (15 h^3 c^2) and
/// Wien's b = h c / (k x), x = 5 (1 - e^-x). The frozen code used 10-digit
/// truncations (relative errors 3.3e-11 and 6.4e-11).
const SIGMA: f64 = 5.670374419184429e-8;
const WIEN_B: f64 = 2.8977719551851727e-3;

/// Validation by the frozen code, value by `alt`.
fn recompute(op: &str, args: &[Value], alt: fn(&[f64]) -> Option<f64>) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute(op, args);
    if matches!(frozen, Err(e) if e != "NONFINITE") {
        return frozen;
    }
    let Some(a) = numbers(args) else { return frozen };
    match alt(&a) {
        Some(y) if y.is_finite() => Ok(json!(y)),
        Some(_) => Err("NONFINITE"),
        None => frozen,
    }
}

/// c t^4 multiplied in an order that keeps the partial products in range.
fn fourth_power(c: f64, t: f64) -> f64 {
    let t2 = t * t;
    if t2.is_finite() && (c * t2).is_finite() && c * t2 != 0.0 { c * t2 * t2 } else { c * t * t * t * t }
}

/// c (t^4 - s^4) as c (t - s)(t + s)(t^2 + s^2) on values scaled by max(t, s)
/// (t = s = 1e80 was inf - inf).
fn radiation(c: f64, t: f64, s: f64) -> f64 {
    let m = t.max(s);
    if m == 0.0 {
        return 0.0;
    }
    let (x, y) = (t / m, s / m);
    let d = (x - y) * (x + y) * (x * x + y * y);
    if d == 0.0 {
        return 0.0;
    }
    fourth_power(c * d, m)
}

/// alpha t / L^2 with L^2 not formed (L = 1e-170 underflowed to a DOMAIN error).
fn fourier(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute(op, args);
    let Some(a) = numbers(args) else { return frozen };
    let underflow = a.len() == 3 && a[0] >= 0.0 && a[1] >= 0.0 && a[2] > 0.0 && a.iter().all(|x| x.is_finite());
    match frozen {
        Err("DOMAIN") | Err("NONFINITE") if underflow => {
            let y = [(a[0] / a[2]) * (a[1] / a[2]), a[0] * a[1] / a[2] / a[2]].into_iter().find(|y| y.is_finite() && *y != 0.0);
            y.map(|y| json!(y)).ok_or("NONFINITE")
        }
        _ => frozen,
    }
}

/// Physical magnitudes the frozen code let through negative (a length, a mass,
/// a concentration, a head) while its siblings refuse them.
fn refuse_negative(op: &str, args: &[Value], idx: &[usize]) -> Result<Value, &'static str> {
    refused(args, idx).unwrap_or_else(|| engine_v14::execute(op, args))
}

fn refused(args: &[Value], idx: &[usize]) -> Option<Result<Value, &'static str>> {
    let a = numbers(args)?;
    (a.len() > *idx.iter().max()? && idx.iter().any(|&i| a[i] < 0.0)).then_some(Err("DOMAIN"))
}

/// DOMAIN when `refuse` holds (a sign or range a sibling operation already
/// refuses), else the frozen result, recomputed by `alt` only when it
/// overflowed or underflowed.
fn guarded(op: &str, args: &[Value], refuse: fn(&[f64]) -> bool, alt: Option<fn(&[f64]) -> Option<f64>>) -> Result<Value, &'static str> {
    // An error the frozen code already reported (ARG, TYPE, DIV0, ...) stands;
    // only its overflow / underflow outcomes are revisited below.
    match engine_v14::execute(op, args) {
        Err(e) if e != "NONFINITE" && !(e == "DOMAIN" && alt.is_some()) => return Err(e),
        Err(e) if alt.is_none() => return Err(e),
        _ => {}
    }
    if let Some(a) = numbers(args) {
        if refuse(&a) {
            return Err("DOMAIN");
        }
    }
    match alt {
        // (z1 + z2)^2 underflowing to 0 was refused as DOMAIN for positive inputs
        Some(f) if matches!(engine_v14::execute(op, args), Err("DOMAIN")) && numbers(args).is_some_and(|a| a.iter().all(|x| *x > 0.0 && x.is_finite())) => {
            match f(&numbers(args).unwrap()) {
                Some(y) if y.is_finite() => Ok(json!(y)),
                _ => Err("NONFINITE"),
            }
        }
        Some(f) => with_fallback(op, args, f),
        None => engine_v14::execute(op, args),
    }
}

/// asin(m lambda / d) as atan2(m lambda, sqrt((d - |m lambda|)(d + |m lambda|)))
/// (accurate near 90 degrees); |m lambda| > d is DOMAIN (was NaN, NONFINITE).
fn grating(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute(op, args);
    if matches!(frozen, Err(e) if e != "NONFINITE") {
        return frozen;
    }
    let Some(a) = numbers(args) else { return frozen };
    let s = a[0] * a[1];
    if !s.is_finite() || s.abs() > a[2] {
        return Err("DOMAIN");
    }
    let c = ((a[2] - s.abs()) * (a[2] + s.abs())).sqrt();
    let y = s.atan2(c);
    if y.is_finite() { Ok(json!(y)) } else { frozen }
}

/// sin(theta2) = n1 sin(theta1) / n2; n1 > 0, and |sin| > 1 (total internal
/// reflection) is DOMAIN, not a "sine" above 1.
fn snell(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    if let Some(a) = numbers(args) {
        if a.len() == 3 && a[0] <= 0.0 {
            return Err("DOMAIN");
        }
    }
    let frozen = engine_v14::execute(op, args)?;
    match frozen.as_f64() {
        // one rounding above 1 at the critical angle is 1, not a refusal
        Some(s) if s.abs() > 1.0 && s.abs() <= 1.0 + 4.0 * f64::EPSILON => Ok(json!(s.signum())),
        Some(s) if s.abs() > 1.0 => Err("DOMAIN"),
        _ => Ok(frozen),
    }
}

const EARTH_R: f64 = 6_371_008.8;
const WGS84_A: f64 = 6_378_137.0;
const WGS84_F: f64 = 1.0 / 298.257_223_563;
const G: f64 = 6.674_30e-11;

/// Longitude in [-180, 180), exactly: x % 360 is exact and so is one shift by 360.
fn norm_lon(x: f64) -> f64 {
    let r = x % 360.0;
    if r >= 180.0 {
        r - 360.0
    } else if r < -180.0 {
        r + 360.0
    } else {
        r + 0.0
    }
}

/// Central angle (radians) by the Vincenty form of the spherical law: accurate
/// from coincident to antipodal points (haversine returned exactly pi near the
/// antipode).
fn central_angle(a: &[f64]) -> f64 {
    let (p1, p2, dl) = (a[0].to_radians(), a[2].to_radians(), (a[3] - a[1]).to_radians());
    let (s1, c1) = p1.sin_cos();
    let (s2, c2) = p2.sin_cos();
    let (sl, cl) = dl.sin_cos();
    (c2 * sl).hypot(c1 * s2 - s1 * c2 * cl).atan2(s1 * s2 + c1 * c2 * cl)
}

/// Haversine (the frozen formula) is accurate below a quarter circle and
/// ill-conditioned near the antipode, where the atan2 form takes over.
fn near_antipode(op: &str, args: &[Value], scale: f64) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute(op, args)?;
    let Some(a) = numbers(args) else { return Ok(frozen) };
    let angle = frozen.as_f64().unwrap_or(0.0) / scale;
    if angle <= std::f64::consts::FRAC_PI_2 {
        return Ok(frozen);
    }
    let y = scale * central_angle(&a);
    if y.is_finite() { Ok(json!(y)) } else { Ok(frozen) }
}

/// The sign of a DMS triple goes on its first non-zero element ([0, -30, 0]
/// is -0.5 degrees; the frozen form put it on a zero degrees element, -0.0).
fn deg_to_dms(args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute("geod.deg_to_dms", args)?;
    let Some(x) = args.first().and_then(Value::as_f64) else { return Ok(frozen) };
    let mut v: Vec<f64> = frozen.as_array().map(|a| a.iter().filter_map(Value::as_f64).collect()).unwrap_or_default();
    if v.len() != 3 {
        return Ok(frozen);
    }
    for y in v.iter_mut() {
        *y = y.abs();
    }
    if x < 0.0 {
        if let Some(first) = v.iter_mut().find(|y| **y != 0.0) {
            *first = -*first;
        }
    }
    Ok(json!(v))
}

/// Negative when the degrees element is negative (also -0.0) or the first
/// non-zero element is; a negative element after the first non-zero one is
/// DOMAIN ([-1, -30, 0] was silently -0.5).
fn dms_to_deg(args: &[Value]) -> Result<Value, &'static str> {
    let Some(v) = numbers(args) else { return engine_v14::execute("geod.dms_to_deg", args) };
    if v.len() != 3 {
        return engine_v14::execute("geod.dms_to_deg", args);
    }
    let first = v.iter().position(|y| *y != 0.0);
    let negative = v[0].is_sign_negative() || first.is_some_and(|i| v[i] < 0.0);
    if let Some(i) = first {
        if v[i + 1..].iter().any(|y| *y < 0.0) {
            return Err("DOMAIN");
        }
    }
    let abs: Vec<Value> = v.iter().map(|y| json!(y.abs())).collect();
    let r = engine_v14::execute("geod.dms_to_deg", &abs)?;
    match r.as_f64() {
        Some(y) if negative => Ok(json!(-y)),
        _ => Ok(r),
    }
}

/// The registry and yk.spec advertise (central_mass_kg, radius_m); the frozen
/// code read (radius, mass), so a call by the advertised names was wrong by
/// a factor of about 1e30. It is astro.orbital_period(M, r).
fn kepler_period(args: &[Value]) -> Result<Value, &'static str> {
    let Some(a) = numbers(args) else { return engine_v14::execute("astro.kepler_period", args) };
    if a.len() != 2 {
        return engine_v14::execute("astro.kepler_period", args);
    }
    if !(a[0] > 0.0) || !(a[1] > 0.0) {
        return Err("DOMAIN");
    }
    // the same quantity as astro.orbital_period(M, r), with its range fixes
    execute("astro.orbital_period", args).unwrap_or_else(|| engine_v14::execute("astro.orbital_period", args))
}

/// Hohmann burns sqrt(mu/r1)(sqrt(2 r2/(r1+r2)) - 1) and
/// sqrt(mu/r2)(1 - sqrt(2 r1/(r1+r2))) without the subtraction (and with
/// r1 + r2 on halves): (r2 - r1)/(r1 + r2) / (sqrt(.) + 1).
fn hohmann(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute(op, args);
    if matches!(frozen, Err(e) if e != "NONFINITE") {
        return frozen;
    }
    let Some(a) = numbers(args) else { return frozen };
    let (mu, r1, r2) = (a[0], a[1], a[2]);
    let s = r1 / 2.0 + r2 / 2.0;
    let q = (r2 / 2.0 - r1 / 2.0) / s; // (r2 - r1) / (r1 + r2)
    let y = if op == "astro.hohmann_delta_v1" {
        (mu / r1).sqrt() * q / ((r2 / s).sqrt() + 1.0)
    } else {
        (mu / r2).sqrt() * q / ((r1 / s).sqrt() + 1.0)
    };
    if y.is_finite() { Ok(json!(y)) } else { frozen }
}

fn numbers(args: &[Value]) -> Option<Vec<f64>> {
    args.iter().map(Value::as_f64).collect()
}

fn with_fallback(op: &str, args: &[Value], alt: fn(&[f64]) -> Option<f64>) -> Result<Value, &'static str> {
    let frozen = engine_v14::execute(op, args);
    let Some(a) = numbers(args) else { return frozen };
    let broken = match &frozen {
        Err("NONFINITE") => true,
        Ok(v) => v.as_f64() == Some(0.0) && a.iter().any(|x| *x != 0.0),
        _ => false,
    };
    if !broken {
        return frozen;
    }
    match alt(&a) {
        Some(y) if y.is_finite() => Ok(json!(y)),
        _ => frozen,
    }
}

/// More than 100,000 values was EMPTY; it is LIMIT, like every other list.
fn sized(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    if args.first().and_then(Value::as_array).is_some_and(|a| a.len() > 100_000) {
        return Err("LIMIT");
    }
    engine_v14::execute(op, args)
}

/// 1 / sum(1/x), scaled by the smallest value so 1/x cannot overflow
/// (resistance_parallel([5e-324]) was 0).
fn reciprocal_sum(op: &str, args: &[Value]) -> Result<Value, &'static str> {
    let frozen = sized(op, args)?;
    if frozen.as_f64() != Some(0.0) {
        return Ok(frozen);
    }
    let Some(x) = args.first().and_then(Value::as_array).and_then(|a| a.iter().map(Value::as_f64).collect::<Option<Vec<f64>>>()) else {
        return Ok(frozen);
    };
    let m = x.iter().copied().fold(f64::INFINITY, f64::min);
    if !(m > 0.0) {
        return Ok(frozen);
    }
    let s: f64 = x.iter().map(|v| m / v).sum();
    let y = m / s;
    if y.is_finite() { Ok(json!(y)) } else { Ok(frozen) }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// `execute` skips `execute_canonical` for opcodes and alias targets
    /// outside PHYSICS_FAMILIES, so it must claim nothing there.
    #[test]
    fn fixes_claim_physics_families_only() {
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

    #[test]
    fn an_alias_keeps_the_sign_guard_of_its_canonical_operation() {
        let args = [json!(-2.0), json!(2.0), json!(2.0), json!(2.0)];
        assert_eq!(crate::engine::execute("eng.reynolds", &args), Err("DOMAIN"));
        assert_eq!(crate::engine::execute("fluid.reynolds", &args), Err("DOMAIN"));
    }

    fn run(op: &str, args: Value) -> Result<Value, &'static str> {
        execute(op, args.as_array().unwrap()).expect("routed")
    }

    fn f(v: Result<Value, &'static str>) -> f64 {
        v.unwrap().as_f64().unwrap()
    }

    #[test]
    fn extreme_magnitudes() {
        // were 0, NONFINITE, NONFINITE, 0
        assert!((f(run("mech.spring_period", json!([1e-300, 1e300]))) / (TAU * 1e-300) - 1.0).abs() < 1e-15);
        assert!((f(run("mech.spring_period", json!([1e300, 1e-300]))) / (TAU * 1e300) - 1.0).abs() < 1e-15);
        assert_eq!(f(run("mech.centripetal_accel", json!([1e200, 1e200]))), 1e200);
        assert_eq!(f(run("mech.centripetal_accel", json!([1e-200, 1e-200]))), 1e-200);
        assert!((f(run("mech.rolling_rpm", json!([1e308, 1e308]))) - 60.0 / TAU).abs() < 1e-14);
        assert_eq!(f(run("phys.kinematic_v2", json!([1e200, 0, 0]))), 1e200);
        assert_eq!(f(run("eng.resistance_parallel", json!([[5e-324]]))), 5e-324);
        assert_eq!(f(run("eng.capacitance_series", json!([[1e-310, 1e-310]]))), 5e-311);
        assert_eq!(f(run("eng.current_divider_two", json!([1, 1e308, 1e308]))), 0.5);
        assert_eq!(run("eng.resistance_series", json!([vec![1.0; 100_001]])), Err("LIMIT"));
        assert_eq!(f(run("elec.parallel_two", json!([1e200, 1e200]))), 5e199);
        assert_eq!(run("elec.parallel_two", json!([-1, 3])), Err("DOMAIN"));
        assert_eq!(run("elec.coulomb_force", json!([1, 1, -1])), Err("DOMAIN"));
        assert!((f(run("xfmr.rogowski_factor", json!([1, 1e17]))) / (std::f64::consts::PI * 1e-17 / 2.0) - 1.0).abs() < 1e-15);
        assert_eq!(f(run("thermo.radiation", json!([1, 1, 1e80, 1e80]))), 0.0);
        assert!((f(run("thermo.fourier_number", json!([1e-300, 1, 1e-170]))) / 1e40 - 1.0).abs() < 1e-15);
        assert_eq!(run("fluid.area", json!([2, -1])), Err("DOMAIN"));
        assert!((f(run("xfmr.dowell_foil_ac_factor", json!([0.001, 1, 1]))) - (1.0 + 4e-12 / 45.0)).abs() < 1e-15);
        // ordinary inputs: the frozen value
        assert_eq!(run("mech.centripetal_accel", json!([3, 2])).unwrap(), engine_v14::execute("mech.centripetal_accel", &[json!(3), json!(2)]).unwrap());
    }
}
