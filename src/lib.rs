//! Yekaterina compute engine.
//!
//! v1.0.0 shipped as a binary-only crate, which meant `tests/*.rs` had to pull
//! sources in with `#[path = "../src/x.rs"] mod x;` and there was no way to
//! benchmark the engine in-process at all. The v1.1 performance work needs
//! execution-only, validation-only and serialization-only timings, so the crate
//! now also exposes a library target.
//!
//! Since v3.0 `operations` is the one table of operations and `engine` the one
//! dispatcher over it (`docs/THEME_ENGINE.md`). The registry and engine layers of
//! v1.2 to v1.4 are in `legacy/`, unchanged, and compiled only for the tests that
//! compare the two.

pub mod advanced_matrix;
pub mod advanced_numerical;
pub mod advanced_probability;
pub mod advanced_signal;
pub mod advanced_stats;
pub mod algebra;
pub mod astronomy;
pub mod basic;
pub mod bigint_v2;
pub mod cad_std_v15;
pub mod cad_mech_v15;
pub mod cad_3d_v15;
pub mod cad_v15;
pub mod chemistry;
pub mod color;
pub mod complex_math;
pub mod curve;
pub mod data_ops;
pub mod deep_linalg;
pub mod discrete;
pub mod electrical;
pub mod dist_large_v2;
pub mod dist_v2;
pub mod engine;
pub mod engineering;
pub mod extra_math;
pub mod fluids;
pub mod formula;
pub mod frame;
pub mod geodesy;
pub mod geometry;
pub mod geometry_v2;
pub mod product_v2;
pub mod find;
pub mod find_v2;
pub mod mech_v2;
pub mod elec_v2;
pub mod seal_v2;
pub mod thermo2_v2;
pub mod thermo_v2;
pub mod fin_v2;
pub mod geo_v2;
pub mod geodesic_v2;
pub mod colour_v2;
pub mod data_v2;
pub mod date_v2;
pub mod signal_v2;
pub mod cad_std_v2;
pub mod cad_tables_v2;
pub mod hash_v2;
pub mod inference;
pub mod information;
pub mod limits;
pub mod install;
pub mod json_check;
pub mod math_v14;
pub mod expr_v2;
pub mod fixes_linalg_v2;
pub mod fixes_numeric_v2;
pub mod fixes_physics_v2;
pub mod fixes_data_v2;
pub mod fixes_signal_v2;
pub mod fixes_stats_v2;
pub mod fixes_v2;
pub mod math_v2;
pub mod numeric_v2;
pub mod numtheory_v2;
pub mod matrix;
pub mod mechanics;
pub mod model;
pub mod multiplicity;
pub mod networking;
pub mod numerical;
pub mod ode;
pub mod operations;
pub mod optics;
pub mod optimization;
pub mod physics;
pub mod pool;
pub mod practical;
pub mod precision;
pub mod predicate;
pub mod probability;
pub mod radix;
pub mod registry;
pub mod safety;
pub mod scheduler;
pub mod series;
pub mod server;
pub mod signal;
pub mod selftest;
pub mod special_functions;
pub mod rotation_v2;
pub mod stats_v2;
pub mod stats;
pub mod stdio;
pub mod storage;
pub mod thermodynamics;
pub mod time_ops;
pub mod transformer;
pub mod transformer_candidate;
pub mod transformer_winding;
pub mod user_ops;
pub mod vector;
pub mod verification;
pub mod waves;

#[cfg(test)]
#[path = "legacy/engine.rs"]
pub mod engine_v12;
#[cfg(test)]
#[path = "legacy/engine_v13.rs"]
pub mod engine_v13;
#[cfg(test)]
#[path = "legacy/engine_v14.rs"]
pub mod engine_v14;
#[cfg(test)]
#[path = "legacy/registry.rs"]
pub mod registry_v12;
#[cfg(test)]
#[path = "legacy/registry_v13.rs"]
pub mod registry_v13;
#[cfg(test)]
#[path = "legacy/registry_v14.rs"]
pub mod registry_v14;
