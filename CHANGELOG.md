# Yekaterina v3.0.0 (2026-12-26)

Theme v3.0, One engine (`docs/THEME_ENGINE.md`). Release notes: `releases/v3.0.0/RELEASE_NOTES.md`. 1,691 operations, none added or removed; still 3 MCP tools, schema unchanged.

**Changed**
- One table (`src/operations.rs`) says what each operation is and which code computes it. One lookup (`src/registry.rs`), one dispatcher (`src/engine.rs`) and one search (`src/find.rs`) replace four registries, five engines and their overlays. The registries and engines of v1.2 to v1.4 are in `src/legacy/`, unchanged, as references of the tests.
- `scripts/operation_table.py` reads the table for all audits; `scripts/register_v2_ops.py` adds rows to it. `gen_signatures_v15.py`, `register_ops.py` and `operation_manifest_v14.py` are gone with the files they served.
- A search takes about a quarter less time; a solver evaluates a formula 10 to 20 % faster.

**Fixed**
- `expr.eval` answers `TYPE`, not `ARG`, when `e` is not a string.
- `MAE`, ` mae ` and other spellings of `mae`, `mse`, `rmse`, `sse` and `residuals` mean the error between two lists, as the exact spelling does since v2.3.
- `yk.find` lists operations with equal scores in the same order after every start.

**Verification**
- 227,385 requests and 72,756 hostile inputs against the published v2.23.0: byte-identical but for the four that show the first fix.

# Yekaterina v2.23.0 (2026-12-26)

Theme v2.23, Hashes and encodings (`docs/THEME_HASHES.md`), published together with v2.22. Release notes: `releases/v2.23.0/RELEASE_NOTES.md`. 1,691 operations; still 3 MCP tools, schema unchanged.

**Added**
- `hash.md5`, `hash.sha1`, `hash.sha256`, `hash.sha384`, `hash.sha512`, `hash.sha3_256`, `hash.sha3_512`, `hash.blake2b`, `hash.hmac`, `hash.fnv1a` (`src/hash_v2.rs`).
- `enc.base16_encode`, `enc.base32_encode`, `enc.base58_encode`, `enc.base64_encode`, `enc.base64url_encode`, `enc.percent_encode` and their `_decode`.
- The error code `ENC`: text that does not follow its encoding.

**Changed**
- `yk.find` reads names with digits, such as `sha-256` and `base 64`, as one word.

**Verification**
- `verify/themes/hashes.py`: 1,552 values, 1,084 errors and 6 laws, written without reading the implementation.

# Yekaterina v2.22.0 (2026-12-26)

Theme v2.22, Dates and durations (`docs/THEME_DATES.md`). Release notes: `releases/v2.22.0/RELEASE_NOTES.md`. 1,669 operations; still 3 MCP tools, schema unchanged.

**Added**
- `date.parse`, `date.format`, `date.add`, `date.diff`, `date.age`, `date.weekday`, `date.next_weekday`, `date.nth_weekday`, `date.iso_week`, `date.from_iso_week`, `date.day_of_year`, `date.from_day_of_year`, `date.month_end`, `date.business_days`, `date.add_business_days`, `date.easter`, `date.julian_day`, `date.from_julian_day`, `date.to_unix`, `date.from_unix`, `date.to_offset`, `date.duration_parse`, `date.duration_format` (`src/date_v2.rs`).

**Changed**
- `yk.find` uses the form of a value: a date, weekday, UTC offset, clock time or epoch number in a request counts as that word, and two dates make it a request about the time between them.
- Batches are a few percent faster (hash of operation names), stored operations are saved with one directory scan less.

**Verification**
- `verify/themes/dates.py`: 1,603 values, 1,014 errors and 16 laws, written without reading the implementation.

# Yekaterina v2.21.1 (2026-12-26)

A fix of v2.21.0 (`docs/THEME_HARDENING.md`). Release notes: `releases/v2.21.1/RELEASE_NOTES.md`. No operation added or changed.

**Fixed**
- v2.21.0 stopped reading requests while some 350 replies were waiting to be read. A client that writes all its requests before it reads the first reply waited for ever. Until v2.15.0 this worked; it works again and is tested with 20,000 requests.

**Changed**
- A search by a phrase takes about a tenth of the time (1.1 ms before, 0.12 ms now) with the same answers.
- A solver evaluates a formula some 10 % faster (no list growth check per operand).
- A call takes about 4 % less time (replies are written without starting a task first; faster lookup of operation names), a stored operation is saved with one directory scan less.

# Yekaterina v2.21.0 (2026-12-26)

Theme v2.21, Hardening (`docs/THEME_HARDENING.md`). Release notes: `releases/v2.21.0/RELEASE_NOTES.md`. 1,646 operations; still 3 MCP tools, schema unchanged. Contains v2.16 to v2.20.

**Added**
- `scripts/fuzz_operations.py`, `docs/ERROR_CODES.md`, `SECURITY.md`, a weekly dependency audit.

**Changed**
- A value outside the double range is `NONFINITE` in some fifty operations that answered `null`.
- `disc.multiset` and `disc.weak_compositions` answer `LIMIT`, not `DOMAIN`, past 64 bits.
- New stdin and stdout transport (`src/stdio.rs`): in the formal run a single call takes 16 % less time than in v2.15.0, a batch of 100 takes 23 % less, one of 10,000 takes 30 % less.
- rmcp 3.9.0, serde_json 1.0.157, tokio 1.53.4, serde 1.0.230.
- Factorials, binomials, permutations and Bell numbers are 8 to 190 times faster.

**Fixed**
- `prob.f_cdf`, `prob.f_sf`, `prob.f_ppf`, `prob.t_ppf`, `prob.chi2_*` and `special.gamma_*` at large degrees of freedom; `special.gamma_q` for small arguments; `disc.sum_n(2^64 - 1)`.

**Security**
- Dependencies with published advisories moved to patched versions, among them RUSTSEC-2026-0650 (serde_json, stack overflow on untrusted input).

**Verification**
- `verify/themes/hardening_v221.py`: 319 values, 21 errors and 2 laws.

**Speed** (`bench/GATE_PROTOCOL_V215.md`): against v2.15.0 the median of the 56 cases is 20.5 % faster and none of the 54 decidable cases is more than 2 % slower (second run; the first, before the dependency updates, passed with -4.2 %). v2.16, v2.17, v2.18 and v2.20 did not pass this gate; their runs are in their theme documents.

# Yekaterina v2.20.0 (2026-12-26)

Not published on its own; released as part of v2.21.0.

Theme v2.20, Thermodynamics 2 (`docs/THEME_THERMO2.md`). Release notes: `releases/v2.20.0/RELEASE_NOTES.md`. 1,646 operations; still 3 MCP tools, schema unchanged. Contains v2.16 to v2.19.

**Added**
- `thermo.ideal_gas_mass`, `thermo.clausius_clapeyron`, `thermo.antoine_pressure`, `thermo.antoine_temperature`, `thermo.saturation_vapor_pressure`, `thermo.dew_point`, `thermo.relative_humidity`, `thermo.humidity_ratio`, `thermo.moist_air_density`, `thermo.wet_bulb` (`src/thermo2_v2.rs`).

**Verification**
- `verify/themes/thermo2.py`: 562 values, 225 errors and 11 laws, written without reading the implementation.

# Yekaterina v2.19.0 (2026-12-26)

Not published on its own; released as part of v2.21.0.

Theme v2.19, Geodesy 2 and colour 2 (`docs/THEME_GEODESY2.md`). Release notes: `releases/v2.19.0/RELEASE_NOTES.md`. 1,636 operations; still 3 MCP tools, schema unchanged. Contains v2.16 to v2.18.

**Added**
- `geod.geodesic_inverse`, `geod.geodesic_direct`, `geod.ups_forward`, `geod.ups_inverse`, `geod.mgrs_encode`, `geod.mgrs_decode` (`src/geodesic_v2.rs`).
- `color.lab_to_lch`, `color.lch_to_lab`, `color.rgb_to_xyz`, `color.xyz_to_rgb`, `color.xyz_to_luv`, `color.luv_to_xyz`, `color.delta_e_cmc` (`src/colour_v2.rs`).

**Verification**
- `verify/themes/geodesy2.py` and `colour2.py`: 2,316 values, 481 errors and 16 laws, written without reading the implementation.

# Yekaterina v2.18.0 (2026-12-26)

Not published on its own; released as part of v2.21.0.

Theme v2.18, Finance 2 (`docs/THEME_FINANCE2.md`). Release notes: `releases/v2.18.0/RELEASE_NOTES.md`. 1,623 operations; still 3 MCP tools, schema unchanged. Contains v2.16 and v2.17.

**Added**
- `fin.xnpv`, `fin.xirr`, `fin.day_count`, `fin.year_fraction`, `fin.annuity_due_pv`, `fin.annuity_due_fv`, `fin.accrued_interest`, `fin.bond_ytm`, `fin.bond_duration`, `fin.bond_convexity` (`src/fin_v2.rs`).

**Changed**
- `yk.find`: an operation named like another plus one word stands behind the plain one when nothing in the request points to the special case.
- Solvers over an expression (`num.`, `ode.`, `optimize.`, `series.`) take less than half the time: a compiled expression reads variables by position. Results are bit-identical.

**Verification**
- `verify/themes/finance2.py`: 680 values, 185 errors and 8 laws, written without reading the implementation.

# Yekaterina v2.17.0 (2026-12-26)

Not published on its own; released as part of v2.21.0.

Theme v2.17, Installation and platforms (`docs/THEME_INSTALL.md`). Release notes: `releases/v2.17.0/RELEASE_NOTES.md`. 1,613 operations (no new ones); still 3 MCP tools, schema unchanged.

**Added**
- `yekaterina install [host]`, `uninstall [host]` and `doctor` for Claude Desktop, Claude Code and Codex (`src/install.rs`). The configuration is edited as text, a copy is kept, and a file that cannot be read with certainty is left alone.
- Release archives for Linux x64 (glibc 2.35 or later) and macOS arm64 beside Windows x64.

**Changed**
- Release builds for x86-64 align branch targets to 32 bytes (`.cargo/config.toml`), so that the speed of a short loop no longer depends on unrelated code. The Windows program grows by 0.7 MB.
- The service reads stdin through the line filter directly instead of through a task and an in-memory pipe; input arrives in pieces of 64 KB instead of 8.

**Verification**
- `scripts/verify_install.py` (CI): the real program in temporary homes.
- `.github/workflows/platforms.yml`: every theme reference on Windows, macOS arm64 and Linux.
# Yekaterina v2.16.0 (2026-12-26)

Not published on its own; released as part of v2.21.0.

Theme v2.16, Discovery (`docs/THEME_DISCOVERY.md`). Release notes: `releases/v2.16.0/RELEASE_NOTES.md`. 1,613 operations (no new ones); still 3 MCP tools, schema unchanged.

**Changed**
- `yk.find` ranks plain-English requests over weighted fields and a new table of search terms, one line per visible operation (`src/find_v2.rs`, `src/find_terms.tsv`). Fresh held-out set (150 requests, written before the change, measured once): top-1 4.0 -> 74.7 %, top-5 5.3 -> 92.0 %. No older held-out set dropped; 17 of 18 improved at top-1.
- Formulas in a request are set apart, two units of one quantity make it a conversion, unknown words no longer count against every operation, and results scoring below half of the best are left out.

**Fixed**
- 39 operations of the form `a b c`, `a b / c` or `a / (b c)` in thermo, fluid, chem, mech, elec, phys, eng, optics and geo answered NONFINITE, 0 or a value short of digits when a partial product left the double range although the result did not (`src/product_v2.rs`). Other results are unchanged.

**Verification**
- `verify/themes/products_v216.py` (exact rational references); the 31 defects recorded in `gaps_v215.py` are asserted again.
- `scripts/check_discovery_sets.py` (CI) keeps tuning and held-out requests apart; every discovery floor raised to the new level.

# Yekaterina v2.15.0 (2026-12-26)

Theme v2.15, Performance: fix-layer routing (`docs/THEME_PERF_ROUTING.md`). Release notes: `releases/v2.15.0/RELEASE_NOTES.md`. 1,613 operations (no new ones); still 3 MCP tools, schema unchanged.

**Changed**
- `src/engine_v15.rs`: one family match calls only the modules that own an opcode's family, in the previous priority order, instead of passing every request through every fix layer and theme module (about 400 string compares for `math.add` before). Hidden aliases skip work no layer can claim.
- Results byte-identical to v2.14.0 on 194,208 requests (`scripts/identity_ab.py`: golden, full audit, every theme case, error probes, hidden aliases, `yk.spec`, udo); a test keeps the unrouted chain and requires every operation to answer identically.

**Fixed**
- A request line that is not UTF-8 gets a JSON-RPC parse error and the server keeps reading; before, it stopped the server with exit code 0 and later requests went unanswered (`src/main.rs`).

**Verification**
- `verify/themes/gaps_v215.py`: an independent reference for the ten operations that had no value check; value coverage is now 1,500 / 1,500. It found `thermo.convection` and `thermo.thermal_stress` losing products at extreme magnitudes (KNOWN_ISSUES; not fixed here, results are unchanged).
- `scripts/check_release_ready.py` (CI, on `main`), `scripts/local_ci.py` and the release tools (`docs/DEV_SETUP.md`).

**Speed** (`bench/ab_gate.py`, protocol `bench/GATE_PROTOCOL_V215.md`, fixed before measuring): against v2.5.0 the median of the 56 cases is 6.4 % faster and no decidable case is slower than the 2 % limit (`batch.scalar_10000_chunked` -11.8 %, the drift since v2.6 is gone); against v2.14.0 7.3 % faster. A first formal run the same day failed on one case (`bigarg.sum1000_x16` +4.0 %), which led to the request-line check without building the request in memory (`src/json_check.rs`).

# Yekaterina v2.14.0 (2026-12-21)

Theme v2.14, Expressions and stateful operations (`docs/THEME_EXPR_UDO.md`). Release notes: `releases/v2.14.0/RELEASE_NOTES.md`. 1,613 operations (no new ones); still 3 MCP tools, schema unchanged.

**Fixed**
- Expressions: a non-finite intermediate value is NONFINITE (`1/(1e308*10)` was 0.0); underflow to zero is not an error (`src/formula.rs`).
- `udo.composite` / `udo.import`: a composite chain deeper than 32 is refused with LIMIT when defined (it was accepted and answered CYCLE when called) (`src/user_ops.rs`).
- `udo.formula` / `udo.composite`: a wrong JSON type for `op`, `expr` or `pipe` is TYPE (was ARG).
- A mutation that changes nothing (removing an absent op, uninstalling an absent pack) writes no snapshot generation; an empty registry is never written where no store exists (`src/storage.rs`).

**Verification**
- Reference files `verify/themes/expr_v214.py`, `udo_v214.py`, `pipeline_v214.py` (written without reading the implementation, reviewed by a second agent) and `scripts/verify_udo_state_v214.py` (restarts, concurrency, store failure, no-op writes), in CI.
- Value coverage 1,490 / 1,500 (99.3 %). Held-out discovery gated (top-1 64.3 %; sentence discovery for expr/udo carried to v2.16).

**Known** (frozen `src/server.rs`): `expr.eval` with a non-string `e` still answers ARG.

# Yekaterina v2.13.0 (2026-12-21)

Theme v2.13, CAD standards and mechanical design (`docs/THEME_CAD_STANDARDS.md`). Release notes: `releases/v2.13.0/RELEASE_NOTES.md`. **1,603 -> 1,613** operations; still 3 MCP tools, schema unchanged.

**Standards data (`full_audit/standards/`)**
- ISO 286-1, ISO 965-1, ISO 261, IS 2048 keys, ISO 492 (IS 5692) bearings, ISO 53/54 gears and IS 3961 (Part V) cable ratings, each transcribed twice and independently from the Public.Resource.Org copy of the Indian adoption; the transcriptions agree on every value. `scripts/gen_cad_tables_v2.py` generates `src/cad_tables_v2.rs`.

**Extended**
- `cad.hole_limits`, `cad.shaft_limits`, `cad.fit`, `cad.it_tolerance`: every letter and size ISO 286-1 defines up to 3,150 mm (holes J, K..ZC, CD, EF, FG; shafts j, cd, ef, fg, t..zc; IT01, IT0), checked against all 3,925 readable rows of ISO 286-2. v1.5 answers are unchanged where the tables define the class.

**Changed**
- Classes ISO 286-1 leaves undefined are DOMAIN: K above IT8 over 3 mm, N above IT8 up to 1 mm, K/M/N/P/R/S at IT1-IT2 (v1.5 answered them).

**Added (`src/cad_std_v2.rs`, `src/elec_v2.rs`)**
- `cad.thread_limits`, `cad.thread_pitches`, `cad.parallel_key`, `cad.keyway_limits`, `cad.bearing_tolerance`, `cad.bearing_fit`, `cad.gear_geometry`, `cad.gear_center_distance`, `cad.gear_module`, `elec.ampacity`.
- Reference file `verify/themes/cad_standards_v213.py` (written without reading the implementation; ISO 965-2 printed limits, ISO 286-2, mpmath gears); held-out discovery gated (top-1 83.3 %, top-5 94.4 %).

**Carried over** (no legally public source found): O-ring housings, material properties, PCB via current.

# Yekaterina v2.12.0 (2026-12-21)

Theme v2.12, Signals and control (`docs/THEME_SIGNALS.md`). Release notes: `releases/v2.12.0/RELEASE_NOTES.md`. **1,593 -> 1,603** operations; still 3 MCP tools, schema unchanged.

**Fixed (30, frozen signal operations; `src/fixes_signal_v2.rs`)**
- Transforms: twiddles from the reduced index by octant (the DFT was 140x its error bound at n = 2048, the FFT 6x at 4096); inverses without overflow; `rfft([])` is EMPTY.
- `resample_linear` could panic (INTERNAL) and missed its end point; `moving_avg` lost small samples and returned null on overflow; `diff` returned null.
- `mean` agrees with `stat.mean`; `crest_factor` and `snr` scaled; `energy([])` is 0.0.
- Window length 0 is DOMAIN; zero crossings are sign changes (touching zero is not one); `from_db10` / `from_db20` corrected for the rounding of dB/10.

**Added (`src/signal_v2.rs`)**
- `signal.biquad_design`, `signal.iir_filter`, `signal.freq_response`, `signal.fir_design`, `signal.window_kaiser`, `control.first_order_step`, `control.second_order_step`, `control.second_order_metrics`, `control.pid_step`, `control.bode`; the independent reference's findings (settling time near zeta = 0, Bode at extreme scales, small-time accuracy) fixed before release.
- Reference files `verify/themes/signals.py`, `signals_v212.py`, `signals_fixes.py`, `signals_v212_fixes.py`; held-out discovery gated (top-1 81.8 %, top-5 90.9 %).

# Yekaterina v2.11.0 (2026-12-20)

Theme v2.11, Units, percentages and finance (`docs/THEME_FINANCE.md`). Release notes: `releases/v2.11.0/RELEASE_NOTES.md`. 1,593 operations (no new ones; this theme is fixes); still 3 MCP tools, schema unchanged.

**Fixed (63)**
- Units: exact names first, case folding only when unambiguous (1 mW was converted as a megawatt, Mg as a milligram, kb as kilobytes); milli, megagram, tonne, bit and kB units; exact psi; no overflow; temperatures below absolute zero refused in every direction.
- Percentages: overflow in of / change / difference / ROI / margin / straight-line depreciation.
- Finance: expm1 / log1p forms for effective / nominal / real rates, CAGR, compound, future value, loan payment / balance / total interest / amortization, annuities and bond price; IRR on 78+ flows and two roots; NPV with far zero flows; sibling guards aligned.

**Changed**
- `unit.*` names: `b` is a bit (was read as a byte), ambiguous spellings such as `mw` are UNIT; `fin.compound` refuses a base 1 + r/n <= 0.
- Reference file `verify/themes/units_finance.py`, `finance_fixes.py`; held-out discovery gated (top-1 59.1 %, top-5 59.1 %).

# Yekaterina v2.10.0 (2026-12-20)

Theme v2.10, Data, networks, colour and time (`docs/THEME_DATA.md`). Release notes: `releases/v2.10.0/RELEASE_NOTES.md`. **1,583 -> 1,593** operations; still 3 MCP tools, schema unchanged.

**Fixed (36)**
- data: negative sizes and payloads above the total refused like the net twins; entropy below N = 1; rate overflow.
- net: rate products overflowing; `fragment_count` wrapping at 2^64; IPv6 in `cidr_normalize` and `supernet`; '+' in CIDR prefixes.
- color: CMYK of dark colours, near-gray HSV / HSL, `linear_to_srgb` above 1, invalid channels in `unpremultiply` / `alpha_over`, '##' in hex.
- time: negative months, `midpoint` and `duty_time` overflow, negative duty period.

**Added**
- `data.crc` (13 catalogue CRCs), `data.internet_checksum`, `data.luhn_valid`, `data.luhn_digit`, `net.cidr_split`, `net.cidr_merge`, `color.rgb_to_lab`, `color.lab_to_rgb`, `color.rgb_to_oklab`, `color.delta_e_2000` (`src/data_v2.rs`).
- Reference files `verify/themes/data_network.py`, `color_time.py`, `data_v210.py` (independent of the code), `data_fixes.py`; held-out discovery gated (top-1 77.3 %, top-5 81.8 %).
- KNOWN_ISSUES records the conventions kept on purpose and the geodesy / IPv6 limits.

# Yekaterina v2.9.0 (2026-12-20)

Theme v2.9, Waves, optics, astronomy and geodesy (`docs/THEME_PHYSICS.md`). Release notes: `releases/v2.9.0/RELEASE_NOTES.md`. **1,573 -> 1,583** operations; still 3 MCP tools, schema unchanged.

**Fixed (84)**
- Range: decibel and absorbance ratios, string / pipe / inverse-square formulas, acoustic and Fresnel coefficients, gravitational and orbital formulas at extreme magnitudes.
- Accuracy: solid angle, thin lens and mirror near focus, critical and grating angles, distances near the antipode, Mercator at the equator, Hohmann burns, rocket delta-v, synodic period; exact WGS84 b and Stefan-Boltzmann constant.
- Contracts: exact longitude normalization, DMS signs, antimeridian wrap, `astro.kepler_period` now reads its advertised (central_mass_kg, radius_m) order, and negative magnitudes, sub-absolute-zero temperatures, harmonic 0, |v| >= c and total internal reflection are DOMAIN.
- Hidden aliases (for example `phys.wave_speed`) now get every fix of their canonical operation; since v2.6 an alias of a fixed physics operation could still give the pre-fix answer at extreme inputs.
- `thermo.hx_ntu` (parallel flow) no longer depends on the platform's log1p near the effectiveness limit.

**Added**
- `geod.vincenty_inverse`, `geod.vincenty_direct`, `geod.latlon_to_utm`, `geod.utm_to_latlon`, `geod.ellipsoid_radii`, `optics.doppler_relativistic`, `optics.thick_lens_focal`, `astro.kepler_equation`, `astro.true_anomaly`, `astro.orbital_elements` (`src/geo_v2.rs`).
- Reference files `verify/themes/waves_optics.py`, `astro_geodesy.py`, `geodesy_v29.py` (independent of the code), `waves_geodesy_fixes.py`; held-out discovery gated (top-1 77.3 %, top-5 95.5 %).

# Yekaterina v2.8.0 (2026-12-20)

Theme v2.8, Thermodynamics, fluids and chemistry (`docs/THEME_PHYSICS.md`). Release notes: `releases/v2.8.0/RELEASE_NOTES.md`. **1,563 -> 1,573** operations; still 3 MCP tools, schema unchanged.

**Fixed (13)**
- Exact SI 2019 Stefan-Boltzmann and Wien constants (were 10-digit truncations); `thermo.radiation` at equal huge temperatures; `thermo.fourier_number` with L^2 underflow; Celsius <-> Rankine overflow.
- Negative heads, radii, areas, thicknesses, masses and dilution inputs that siblings already refused are DOMAIN.

**Added**
- `fluid.darcy_friction`, `fluid.swamee_jain`, `fluid.pipe_pressure_drop`, `thermo.lmtd`, `thermo.hx_effectiveness`, `thermo.hx_ntu`, `chem.molar_mass`, `chem.ph_weak_acid`, `chem.ph_weak_base`, `chem.balance_check` (`src/thermo_v2.rs`).
- Reference files `verify/themes/thermofluids.py`, `thermofluids_v28.py` (independent of the code, with its own atomic-weight transcription), `thermofluids_fixes.py`, `thermofluids_v28_fixes.py`; held-out thermofluids discovery gated (top-1 68.2 %, top-5 72.7 %).

# Yekaterina v2.7.0 (2026-12-20)

Theme v2.7, Electrical (`docs/THEME_PHYSICS.md`). Release notes: `releases/v2.7.0/RELEASE_NOTES.md`. **1,552 -> 1,563** operations; still 3 MCP tools, schema unchanged.

**Fixed (15)**
- Range: `elec.parallel_two`, the voltage and current dividers, `transformer_voltage`, `resonant_frequency`, `wire_area`, `coulomb_force` / `electric_field_point` near r = 1e-170.
- Signs: negative resistances and distances that a positive sum or r^2 hid are DOMAIN.
- Cancellation: `xfmr.rogowski_factor` (series below pi h/w = 1) and `xfmr.dowell_foil_ac_factor` (series below x = 2).
- The source integrity record is now checked by the CI-run audit (release commits since v2.2 had left Cargo.toml and README unpinned); line endings changed by Windows text-mode writes in v2.6 restored.

**Added**
- `elec.series_rlc_impedance`, `elec.parallel_impedance`, `elec.ac_power`, `elec.three_phase_power`, `elec.rc_transient`, `elec.rl_transient`, `elec.rlc_damping`, `elec.awg_diameter`, `elec.mm2_to_awg`, `elec.e_series_nearest`, `elec.pcb_trace_width` (`src/elec_v2.rs`).
- Reference files `verify/themes/electrical.py`, `electrical_v27.py` (independent of the code), `electrical_fixes.py`; held-out electrical discovery gated (top-1 81.8 %, top-5 86.4 %).

# Yekaterina v2.6.0 (2026-12-20)

Theme v2.6, Mechanics and materials (`docs/THEME_PHYSICS.md`). Release notes: `releases/v2.6.0/RELEASE_NOTES.md`. **1,542 -> 1,552** operations; still 3 MCP tools, schema unchanged.

**Fixed (17)**
- Intermediate overflow / underflow with an ordinary answer: spring and pendulum periods, centripetal acceleration and force, `eng.power_vr`, rpm conversions, rolling rpm, `phys.kinematic_v2`, `eng.current_divider_two`, `eng.resistance_parallel` / `capacitance_series` (new `src/fixes_physics_v2.rs`; the frozen formula still runs first).
- Network sums over more than 100,000 values are LIMIT (were EMPTY).

**Added**
- `mech.beam_max`, `mech.beam_deflection_at`, `mech.mohr_circle`, `mech.stress_transform`, `mech.euler_buckling`, `mech.johnson_buckling`, `mech.helical_spring_rate`, `mech.wahl_factor`, `mech.spring_shear_stress`, `mech.fatigue_safety_factor` (`src/mech_v2.rs`).
- Reference files `verify/themes/mechanics.py`, `mechanics_v26.py` (independent of the code), `mechanics_fixes.py`, `mechanics_v26_fixes.py`; held-out mechanics discovery gated (top-1 72.7 %, top-5 77.3 %).

# Yekaterina v2.5.0 (2026-12-20)

Theme v2.5, CAD geometry (`docs/THEME_GEOMETRY.md`). Release notes: `releases/v2.5.0/RELEASE_NOTES.md`. **1,536 -> 1,542** operations; still 3 MCP tools, schema unchanged.

**Fixed (18)**
- Orientation, intersection and containment in `curve.*` and `predicate.*` are decided exactly; the hidden absolute 1e-12 on cross products made micro-scale figures degenerate and snapped near misses together. `geo.convex_hull` turns exact.
- Shoelace and centroid on shifted, scaled coordinates; distances without overflow or underflow; `point_in_circle` exact; `polygon_in_polygon` checks edge crossings; no 1e-12 slack in `circle_in_polygon`; a short segment is not a point.

**Added**
- `predicate.orient2d`, `predicate.incircle`, `predicate.point_in_polygon_exact`, `geo.bezier_point`, `geo.bspline_point`, `geo.polygon_with_holes`.
- Reference files `verify/themes/cad_geometry.py`, `geometry_v25.py`, `geometry_fixes.py`; held-out geometry discovery gated (top-1 54.5 %, top-5 68.2 %).

# Yekaterina v2.4.1 (2026-12-20)

Theme v2.4.1, matrix exponential and rotations (`docs/THEME_LINALG.md`). Release notes: `releases/v2.4.1/RELEASE_NOTES.md`. **1,530 -> 1,536** operations; still 3 MCP tools, schema unchanged.

**Added**
- `mat.expm` (scaling and squaring, [13/13] Pade), `rot.quat_to_matrix`, `rot.matrix_to_quat`, `rot.quat_multiply` (quaternions `[w, x, y, z]`), `rot.euler_to_matrix`, `rot.matrix_to_euler` (all 12 axis orders, extrinsic lowercase / intrinsic uppercase as scipy, radians, gimbal lock as scipy).
- `verify/themes/linalg_rotations.py`: every sequence against scipy, expm against mpmath. Held-out discovery for the new operations gated (top-1 50.0 %, top-5 80.0 %).

# Yekaterina v2.4.0 (2026-12-20)

Theme v2.4, Linear algebra and vectors (`docs/THEME_LINALG.md`). Release notes: `releases/v2.4.0/RELEASE_NOTES.md`. 1,530 operations; 3 MCP tools, schema unchanged.

**Fixed (62)**
- SVD by one-sided Jacobi on A instead of the eigenvalues of A^T A: rank, nullity, pseudoinverse, condition number, least squares and PCA are right for singular and ill-conditioned matrices (rank of [[1..9]] was 3; pinv of a wide matrix had entries of 1e4; Hilbert(8) condition 1.3e7 for 1.5e10).
- Singularity thresholds are relative: small well-conditioned matrices are no longer SINGULAR or of determinant 0; a determinant is 0 only for an exactly zero pivot (as numpy).
- Vector norms, distances, cosine, normalize, projections, Minkowski and frame distances without overflow or underflow; angle by Kahan's formula; compensated vec.sum; exact lerp endpoints; NONFINITE instead of null in lu, qr, cross3 and frame results.
- QR with reorthogonalisation (orthogonal to 1e-14 on Hilbert(10), was 1.8e-4); exact Jacobi eigenvalues for small symmetric matrices; power iteration restarts from another vector when the first is in the null space.

**Added**
- Reference files for all 111 linear-algebra operations (`verify/themes/linalg_*.py`); value coverage 981 -> 1,019 of 1,417. Held-out linear-algebra discovery gated (top-1 72.2 %, top-5 86.1 %).

# Yekaterina v2.3.0 (2026-12-20)

Theme v2.3, Statistics and probability (`docs/THEME_STATS.md`). Release notes: `releases/v2.3.0/RELEASE_NOTES.md`. **1,517 -> 1,530** operations; still 3 MCP tools, schema unchanged.

**Changed (decided)**
- The aliases `mae`, `mse`, `rmse`, `sse`, `residuals` run `stat.*` (error between two lists), not the residual statistics of a fitted line (`reg.*`, which keep their names).
- `prob.normal_cdf` uses erfc (was accurate to ~1e-7; 0 below -8.3 sd).
- Poisson k <= 170 and binomial_cdf n <= 100,000 limits removed.

**Fixed (86)**
- Descriptive statistics on extreme data (scaled by exact powers of two), constant data (no spread: DOMAIN), compensated sum and mean, hmean of negatives, -0.0 vs 0.0.
- Kendall tau-b ties, Mann-Whitney/Wilcoxon continuity correction, Kolmogorov p for small lambda, regression far from zero (SINGULAR, lost digits), collinear columns detected, t/F with large df, information measures at the edges.
- Discrete distributions by Loader's algorithm (no overflow), Student t by tail forms with exact 1 - x, quantiles without bracket caps, expm1/log1p forms, KL/JS of close Bernoullis.

**Added**
- `stat.quantile_method` (nine numpy methods), `stat.weighted_variance`, `stat.bootstrap_ci` (seeded), `test.shapiro_wilk`, `prob.gamma_sf`, `gamma_ppf`, `beta_sf`, `beta_ppf`, `exponential_ppf`, `lognormal_ppf`, `weibull_ppf`, `poisson_sf`, `binomial_sf`.
- Reference files for all 263 statistics operations (`verify/themes/stats_*.py`, 1,930 value cases); value coverage 887 -> 981 of 1,417. Held-out statistics discovery gated (top-1 76.1 %, top-5 80.4 %).

# Yekaterina v2.2.0 (2026-12-20)

Theme v2.2, Numerical methods (`docs/THEME_NUMERIC.md`). Release notes: `releases/v2.2.0/RELEASE_NOTES.md`. **1,512 -> 1,517** operations; still 3 MCP tools, schema unchanged.

**Fixed**
- Every request is answered: a panicking operation returns `INTERNAL` (it ended the job with no reply), and a request line that is not JSON - malformed, or a number outside f64 such as `1e400` - gets a JSON-RPC parse error `-32700` (it was dropped). `scripts/verify_transport.py` in CI.
- Special functions: `digamma`/`trigamma` (~1e-10 -> ~1e-15), `gamma_p`/`gamma_q`/`beta_inc` silent 300-iteration cap (gamma_p(1e4, 1e4) 0.49994 -> 0.50133; also the chi-square, t, F, gamma distributions), cancellation in `gamma_q`, `beta`, `beta_inc` front factors, Lambert W near -1/e. Results that converged before are unchanged.
- `null` in result lists from overflow (`num.*diff`, `cumulative_trapezoid`, `linspace`, `logspace`, `geomspace`, `cplx.to_polar*`); intermediate overflow in `inv_lerp`, `map_range`, `interpolate_linear`, `derivative3/5`; `geometric_sum` near r = 1; `aitken`'s singularity test; `chebyshev_eval` with no coefficients (panic -> ARG); optimizers reporting convergence for a diverged iterate.
- Complex: Smith division (`div`, `recip`, `tan`, `tanh`), square root without cancellation or overflow, `ln` near |z| = 1, `normalize`, `pow_int` for large negative n, `0^p`, degree operations reduced by quadrant.

**Added**
- `num.root_brent`, `num.integrate_adaptive` (Gauss-Kronrod 7/15, infinite limits, error estimate), `alg.poly_roots`, `cplx.poly_roots` (Aberth-Ehrlich), `cplx.poly_eval`; expressions for them in `src/expr_v2.rs` with functions (`sin`, `exp`, `sqrt` ...), `pi`, `e`, and mathematical precedence (`-x^2` = -(x^2)).
- Reference files for all 141 numerical operations (`verify/themes/numeric_*.py`, 1,058 value cases, 421 error cases, 45 properties); value coverage 822 -> 887 of 1,404. Held-out numeric discovery set, gated (top-1 47.7 %, top-5 77.3 %). `selftest` 24 -> 30 checks.

# Yekaterina v2.1.1 (2026-12-20)

Theme v2.1.1, Math: number theory, fractions and radix (`docs/THEME_MATH.md`). Release notes: `releases/v2.1.1/RELEASE_NOTES.md`. **1,502 -> 1,512** operations; still 3 MCP tools, schema unchanged.

**Performance**
- `alg.is_prime`, `next_prime`, `prev_prime`, `prime_factors`, `divisor_count`, `divisor_sum`, `totient`, `mobius`: deterministic Miller-Rabin and Pollard-Brent rho instead of trial division. A prime near 2^64 took 3.1-4.6 s per call and blocked a worker; now under 2 ms. Results identical (`src/numtheory_v2.rs`).

**Fixed**
- `int.*` and `dec.*` reject '_' inside numbers (`TYPE`); "1__0" was read as 10 and "1_" as 1.

**Added**
- `int.mod_add`, `int.mod_sub`, `int.mod_mul`, `int.mod_sqrt` (Tonelli-Shanks, prime modulus below 3.3e24), `int.crt` (general Chinese remainder theorem), `alg.carmichael`, `frac.from_continued_fraction`, `frac.pow`, `frac.cmp`, `base.convert_fraction`.
- `verify/themes/math_v211.py` (340 value cases, 48 error cases, 5 properties); value coverage 812 -> 822 of 1,399. Held-out discovery set for the new operations (top-1 54.2 %, top-5 70.8 %), gated.

# Yekaterina v2.1.0 (2026-12-20)

Theme v2.1, Math (`docs/THEME_MATH.md`). Release notes: `releases/v2.1.0/RELEASE_NOTES.md`. **1,486 -> 1,502** operations; still 3 MCP tools, schema unchanged.

**Fixed**
- JSON float arguments are read exactly (`serde_json` `float_roundtrip`); some 17-digit numbers reached every operation one ulp off.
- `alg.floor_div` / `alg.ceil_div` (-2^63, -1) panicked in the worker and the request never answered; now `LIMIT`.
- `disc.triangular`, `tetrahedral`, `pentagonal`, `hexagonal`, `sum_squares`, `sum_cubes` wrapped in u64 near 2^64 (several returned "0"); now exact. `alg.square_pyramidal(2^64-1)` returns `LIMIT` instead of a wrapped value.
- `alg.mod_pow(x, 0, 1)` and `int.mod_inverse(-5, 1)` return 0 (were 1).
- `math.round` rounds the exact value half away from zero (`round(2.675, 2)` = 2.67, was 2.68) and no longer overflows near 1e308; `math.lerp(-1e308, 1e308, 0.5)` = 0 (was `NONFINITE`).
- `base.*` reject "--5", "-+5", "1__0" (`TYPE`) and a radix above 36 written as 2^32+10 (`DOMAIN`; it was cut to 10).
- `dec.*` results are in plain notation ("0.0000001", not "1E-7"); `dec.div` gives the same digits however the dividend is written.
- Fixes live in `src/fixes_v2.rs`; frozen layers unchanged.

**Added**
- `math.asinh`, `math.acosh`, `math.atanh`, `math.log1p`, `math.expm1`, `math.nth_root`, `alg.primes_up_to`, `alg.nth_prime`; exact rationals `frac.simplify`, `frac.add`, `frac.sub`, `frac.mul`, `frac.div`, `frac.to_decimal`, `frac.from_float`, `frac.continued_fraction` (`src/math_v2.rs`, `V2_OPERATIONS`).
- Reference files for all 174 math operations (`verify/themes/math_*.py`): 814 value cases, 469 error cases, 40 properties. Value coverage 726 -> 812 of 1,389; every math family complete.
- Math held-out discovery set, 50 requests written before the theme: top-1 74.0 %, top-5 86.0 %; CI gate.

# Yekaterina v2.0.0 (2026-12-20)

Theme v2.0, Platform (`docs/THEME_PLATFORM.md`). Opens the verified-core line of `docs/ROADMAP.md`. No operation added, removed or renamed; no result changed.

**Added**
- `yekaterina selftest`: 24 operations across the v1.2, v1.3, v1.4 and v1.5 CAD layers checked against values written from their definitions; exit 0 only if all pass. `yekaterina --version` and `--help`; unknown arguments exit 2. Without arguments the binary is the MCP server as before.
- `scripts/value_coverage.py` and `full_audit/value_coverage.json`: 726 of 1,373 visible operations (52.9 %) value-checked; CI fails if the total or any family falls.
- `scripts/verify_themes.py` and `verify/themes/`: reference cases, error contracts and properties for the theme releases; CI step.
- CI runs `--version` and `selftest` on the release binary.

# Yekaterina v1.5.1 (2026-12-20)

The search release. No operation added, removed or renamed; no result changed. Held-out discovery for operations outside the CAD layer: sentences top-1 13.0 % -> 73.9 %, keywords 65.2 % -> 78.3 %; CAD unchanged. Release notes: `releases/v1.5.1/RELEASE_NOTES.md`.

**Performance**
- The search word index is built faster (stop words and synonyms in hash sets, plural endings removed in place, CAD phrases split once): first `yk.find` in a new process 11.7 ms -> 9.7 ms. Roadmap and optimization plan: `docs/ROADMAP.md`.

**Changed**
- `yk.find` ends with a word matcher over all visible operations, after the whole-query search and the CAD word matches, so a request phrased in words finds general operations too ("volume of a cylinder", "midpoint of two points", "eigenvalues of a symmetric matrix" found nothing before). Held-out sample: sentences top-1 13.0 % -> 52.2 %, keywords 65.2 % -> 75.4 %. Every earlier result keeps its place; CAD discovery is unchanged (100 % / 84.2 %). Names with digits are split into words (`midpoint2d`), converters in the wrong direction are demoted, and ties go to the v1.5 CAD operations. The index is built once, so `yk.find` is faster than in v1.5.0 (2.20 ms against 2.58 ms per MCP call). Five CAD transform and section summaries gained common wording ("shape", "moments of inertia", "line segments").

- `yk.find` reads new summaries for the 683 visible operations whose frozen summary was only the opcode words ("elec rc tau" -> "RC circuit time constant tau = R C ..."), written from each implementation and laid over the frozen tables (`full_audit/summaries_v15.json`, `V15_SUMMARIES`). Only the word matcher uses them. Held-out sample: sentences top-1 52.2 % -> 63.8 % (top-5 63.8 % -> 81.2 %), keywords 75.4 % -> 78.3 % (top-5 88.4 % -> 97.1 %). Earlier results keep their order; CAD discovery unchanged.

- 300 more visible operations whose summary had at most three words ("2D midpoint", "floor") get v1.5 summaries that keep every frozen word; 983 in total. Held-out sample: sentences top-1 63.8 % -> 73.9 % (top-5 81.2 % -> 91.3 %), keywords top-5 97.1 % -> 98.6 %. CAD discovery unchanged.

**Added**
- Discovery measurement for operations outside the CAD layer: `full_audit/discovery_v15_general.json` (tuning) and `full_audit/discovery_v15_general_holdout.json` (held out), a stratified sample of 197 operations with a sentence and a keyword request each. Baseline: sentences top-1 8.6 % / 13.0 %, keywords 63.3 % / 65.2 %. Both sets are CI gates at this level. `scripts/measure_cad_discovery.py` now takes lists of acceptable opcodes and reports per request style. `docs/V15_DISCOVERY_MEASUREMENT.md`.

# Yekaterina v1.5.0 (2026-12-14)

First release under the Apache License 2.0, developed in the open on `dev/v1.5`. **1,429 -> 1,486** operations: 57 CAD operations (29 2D geometry, 9 standards and drafting, 11 mechanical design aids, 8 3D basics).

**Performance**
- Operation lookup answers opcodes and aliases from a table built once (`registry_v15::resolve`). Every engine layer resolves the name again, and the v1.5 layer had made each call about 16 % slower than v1.4.0 on 1,000-operation batches (paired A/B, 8/8 rounds slower). After the change the paired A/B against v1.4.0 shows no difference outside +/-2 %. Answers are unchanged: the table is built from the previous lookup and a test compares both on every opcode, alias, case variant and unknown name.

**Fixed**
- `cad.hole_limits`, `cad.shaft_limits`, `cad.fit` and `geo.polygon_section` no longer print a zero as `-0.0` (H holes have EI = -es = -0.0; a symmetric section's principal angle).

**Changed (behaviour)**
- 18 operations now return `DOMAIN` for a negative value of a quantity that cannot be negative, matching the operation of the same concept that already did (for example `fluid.flow_rate` with a negative area, `elec.rc_tau` with a negative resistance, `phys.density` and `fluid.density` with a negative mass). Previously they returned a number. Enforced before dispatch by `src/guards_v15.rs` (`full_audit/guards_v15.json`, `scripts/verify_v15_guards.py`).

**Changed**
- `yk.find` now also ranks CAD operations by weighted word overlap, so requests phrased differently from the curated phrases are found ("where do these two lines cross", "moment of inertia of a hollow pipe"). On 114 measured CAD requests top-1 rose from 51.8 % to 100 % (top-5 52.6 % -> 100 %); on 57 held-out requests written before tuning it is 84.2 % (top-5 98.2 %). General results keep their order and come first; CAD word matches are only appended after them. Five CAD summaries gained common wording. Measured by `scripts/measure_cad_discovery.py`, gated in CI; `docs/V15_CAD_3D.md`.
- `yk.find` no longer lists 113 duplicate operations (99, plus 14 that became identical after the input guards); it shows their canonical operation instead (for example `signal.variance` -> `stat.variance`, `eng.ohm_voltage` -> `elec.voltage`, `time.hours_to_minutes` -> `unit.time`). They still execute and answer `yk.spec`, and a query that is their full opcode still finds them. Audit and list: `docs/V15_DUPLICATE_AUDIT.md`, `full_audit/hidden_v15.json`; checked by `scripts/verify_v15_hidden.py`.
- `yk.spec` now reports real argument names for the 320 operations the frozen v1.2 table declared only as `args...` (for example `alg.arithmetic_sum` -> `first_term, common_diff, n_terms`). Opcodes, aliases, results and `yk.find` ranking are unchanged.

**Added: 2D CAD geometry** (`geo.*`, points `[x, y]`, angles radians counter-clockwise)
- Intersections and construction: `geo.line_intersection`, `geo.segment_intersection`, `geo.line_circle_intersection`, `geo.circle_circle_intersection`, `geo.circle_from_3_points`, `geo.tangent_points`, `geo.fillet`, `geo.closest_point_on_segment`, `geo.vertex_angle`.
- DXF: `geo.bulge_to_arc` turns a polyline bulge into centre, radius, start angle, sweep and arc length.
- 2D transforms: `geo.rotate_points`, `geo.scale_points`, `geo.mirror_points`, `geo.translate_points`.
- Patterns: `geo.bolt_circle`, `geo.grid_points`, `geo.convex_hull`.
- Arcs (CAD month, week 1; an arc is `[cx, cy, radius, start_angle_rad, sweep_rad]` as returned by `geo.bulge_to_arc`): `geo.segment_arc_intersection` and `geo.arc_arc_intersection` keep only points inside the arc spans; `geo.arc_from_3_points`, `geo.arc_endpoints`, `geo.point_arc_distance`.
- Chamfer and offsets: `geo.chamfer`; `geo.offset_polygon` (mitred, positive grows outward whatever the winding, `DOMAIN` when it collapses) and `geo.offset_polyline` (positive to the left of travel).
- DXF LWPOLYLINE: `geo.bulge_polyline_length` and `geo.bulge_polyline_area` for vertices `[x, y, bulge]`.
- Distances: `geo.point_segment_distance`, `geo.segment_distance`.
- `src/cad_v15.rs`, dispatched first by the new `src/engine_v15.rs`, which delegates everything else to the frozen v1.4 engine. Aliases and `yk.find` phrases for common CAD requests ("bolt circle", "dxf bulge", "fillet", "line intersection").
- `scripts/verify_v15_cad_runtime.py`: real-process checks of the CAD operations by geometric properties that do not reuse the engine formulas (intersections lie on both inputs, tangent radius is perpendicular, transforms preserve distances), plus discovery.

**Added: CAD standards and drafting** (CAD month, week 2; `src/cad_std_v15.rs`, `docs/V15_CAD_STANDARDS.md`)
- ISO 286 limits and fits in micrometres: `cad.it_tolerance` (IT1..IT18 to 3,150 mm), `cad.shaft_limits` (a..h, js, k, m, n, p, r, s), `cad.hole_limits` (D..H, JS, K, M, N, P, R, S), `cad.fit` (limits, max/min clearance, clearance/transition/interference).
- `cad.tolerance_stack`: worst-case and root-sum-square stack-up with add/subtract directions.
- `unit.mm_to_inch_fraction`, `unit.inch_fraction_to_mm`, `unit.deg_to_dms`, `unit.dms_to_deg`.
- `scripts/verify_v15_cad_std.py`: 1,680 checks against an independent transcription of the ISO 286-2 tables (`full_audit/iso286_2_reference.json`), plus formula, fit, stack, fraction and DMS checks.

**Added: CAD mechanical design aids** (CAD month, week 3; `src/cad_mech_v15.rs`, `docs/V15_CAD_MECHANICAL.md`)
- Sheet metal: `cad.bend_allowance`, `cad.bend_deduction`, `cad.sheet_flat_length` (flat blank from outside flange dimensions), `cad.k_factor` (from a measured test bend).
- ISO metric threads: `cad.metric_thread` (`M10`, `M10x1.25`; every ISO 261 diameter/pitch combination, ISO 724 pitch and minor diameters, root diameter, tap drill, ISO 898-1 tensile stress area), `cad.clearance_hole` (ISO 273 fine/medium/coarse, M1 to M150), `cad.bolt_torque` (T = K F d).
- Section properties: `geo.polygon_section` (polygon with holes: area, centroid, centroidal and principal second moments, section moduli, radii of gyration), `geo.rect_section`, `geo.circle_section` (solid or tube), `geo.i_section`.
- `scripts/verify_v15_cad_mech.py`: tables against a separate transcription of ISO 261, 273, 724 and 898-1 (`full_audit/iso_thread_reference.json`), 2,650 thread designations, 69 ISO 724 rows, 36 stress areas, 153 clearance holes, and closed-form section checks.

**Added: CAD 3D basics** (CAD month, week 4; `src/cad_3d_v15.rs`, `docs/V15_CAD_3D.md`; points `[x, y, z]`, planes `[nx, ny, nz, d]`)
- Planes: `geo.plane_from_3_points`, `geo.point_plane_distance`, `geo.project_point_plane`, `geo.line_plane_intersection`, `geo.plane_plane_intersection`.
- `geo.segment_distance3d` (distance and closest points), `geo.rotate_points3d` (about any axis).
- `geo.mesh_properties`: triangle-mesh area, bounding box and watertight check, and for closed meshes volume, centroid and inertia tensor.
- `scripts/verify_v15_cad_3d.py`: planes, segments against brute force, rotations against quaternions, meshes against closed forms.

**Added**
- `src/registry_v15.rs` overlay layer, `full_audit/signatures_v15.json` (names, a working fixture and code evidence per operation) and `scripts/gen_signatures_v15.py`.
- `scripts/static_audit_v15.py` (replaces the v1.4 audit in CI and pins the v1.4 layer files) and `scripts/verify_v15_signatures.py` (real-process check of all 320 names and fixtures).
- `bench_results/v1.4.0-frozen/` as the v1.5 benchmark baseline.

**Audit**
- `full_audit/run_full_audit.py` reads the v1.5 fixtures as primary inputs. Named signatures take the 320 operations off the legacy `args...` synthesis path, and without this `test.proportion_z` found no working input.

# Yekaterina v1.3.0

Transformer-native expansion and release finalization. **1,410 -> 1,425** built-in/control operations while preserving the complete v1.2 registry/engine baseline and the three-tool MCP surface.

**Added**
- 15 registered `xfmr.*` native operations covering material/interpolation/thermal/basic geometry, winding-field/leakage/AC-loss calculations, and deterministic candidate evaluation/ranking.
- Aggregate `src/registry_v13.rs` and `src/engine_v13.rs` shims. The historical v1.2 `src/registry.rs` and `src/engine.rs` remain frozen and auditable.
- Real-process transformer runtime verification through `scripts/verify_v13_transformer_runtime.py`.

**Release finalization**
- Crate metadata promoted to **1.3.0** and synchronized in `Cargo.lock`.
- `scripts/static_audit_v13.py` now gates both package-version locations as well as the 1,425-op aggregate contract, transformer manifest/fixtures, frozen v1.2 evidence, module wiring, dispatch coverage, and the unchanged three-tool MCP surface.
- Added `RELEASE_CHECKLIST_V13.md` as the authoritative final acceptance and promotion procedure.
- v1.3 compute scope is frozen. Additional transformer models, standards/compliance logic, and unrelated calculator expansion move to a later development line.

**Compatibility retained**
- Exactly 3 MCP tools: `yk.compute`, `yk.find`, `yk.spec`.
- MCP initialize identity remains deliberately compatibility-gated at `1.0.0`.
- Every v1.2 canonical operation remains present in the original order.
- Golden regression corpus remains 527 cases and the frozen v1.2 Full Capability Audit remains 1,410 operations.
- Default worker count remains 1 and the existing model-facing request schema/error vocabulary are unchanged.

**Verification policy**
The release is promotable only after the version-promoted finalization commit passes the complete CI path: v1.3 static audit, locked Rust test/clippy/release build, MCP demo, transformer runtime verification, v1.2 independent reference verifiers, Golden regression, frozen full-capability audit, and benchmark invariants.

# Yekaterina v1.2.0

Operation expansion. **1,215 -> 1,410**: 195 operations across nine families,
plus one v1.1 correctness fix. Nothing else changed.

**Unchanged and gate-verified**
- Exactly 3 MCP tools; schema still **412 tokens / 1,725 bytes**. `tools/list`
  never enumerated operations, so this costs the model nothing until it asks.
- `src/model.rs` byte-identical to the frozen v1.0.0 schema surface.
- MCP `initialize` still advertises version `1.0.0`; the crate is 1.2.0.
- 30 error codes; no new code introduced.
- 527/527 Golden with expectations untouched.
- **All 1,215 v1.1 operations proven still registered, unrenamed and in the same
  order** against `full_audit/opcodes_v11_frozen.json`.

**Fixed: `expr.eval` returned `NYI` at more than one worker**
v1.1 classified `expr.eval` as `Pure` because it is stateless. Statelessness is
not the property that classification carries: `Pure` means a worker can run it,
and a worker runs jobs through `engine::execute`, which has no `expr.eval` arm.
A batch mixing `expr.eval` with enough compute to cross the parallel threshold
returned `{"e":"NYI"}` at two or more workers and the right answer at one,
breaking the byte-identical-across-worker-counts invariant. Now `Serialized`,
with no exception to the "has a dispatcher arm" rule. The unit test that existed
asserted the wrong property and pinned the bug; it now asserts that no control
operation is pure. Two batch shapes were added to the cross-worker equivalence
test, which had twelve shapes and no control operation inside a distributed run.
Details in `docs/V11_SAFETY_MODEL.md`.

**Added: statistical inference (69)**
The engine could compute a t statistic and not a p-value, because `prob.*` had
no t, chi-square or F distribution and `special.*` had no regularized incomplete
gamma or beta. Built bottom up in three layers:
- `special` 18 -> 21: `gamma_p`, `gamma_q`, `beta_inc`.
- `prob` 55 -> 77: t, chi-square, F, gamma, beta, lognormal and Weibull, with a
  survival function beside each CDF and quantiles for the first three.
- `test` 10 -> 37: generic p-values, complete tests returning statistic/df/p,
  ANOVA, Mann-Whitney, Wilcoxon, Levene, Bartlett, Kolmogorov-Smirnov, Fisher
  exact, exact binomial, McNemar, four confidence intervals, sample sizing,
  power. New module `src/inference.rs`.
- `reg` 14 -> 31: multiple least squares, standard errors, slope t/p/CI, overall
  F, adjusted R2, AIC, BIC, Durbin-Watson, polynomial, Kendall tau-b, three
  linearisable fits, Theil-Sen.

Tail probabilities are computed rather than subtracted: `prob.normal_sf(10,0,1)`
is `7.6e-24` where `1 - cdf` is exactly `0.0`. Quantiles solve the CDF on the
lower half and the survival function on the upper half, never forming `1 - p` on
the tail being worked. The first quantile implementation did form it and was
caught by the scipy comparison. Details in `docs/V12_STATISTICS.md`.

**Added: multiplicity, post-hoc and effect size (23)**
A batch engine makes multiple comparisons cheap: `yk.compute` runs a whole array
of tests in one call, and twenty independent tests at alpha 0.05 carry a 64%
chance of a false positive. Shipping the tests without the corrections would have
made that failure mode easier to reach than before.
- Seven p-value corrections: Bonferroni, Sidak, Holm and Hochberg (family-wise
  error rate), Benjamini-Hochberg and Benjamini-Yekutieli (false discovery rate),
  plus `test.fdr_threshold`.
- Two post-hoc families: `test.pairwise_t` and `test.pairwise_welch`, returning
  every unordered pair in index order so a correction can be applied to the array.
- Eleven effect sizes: Hedges g, Glass delta, eta squared, omega squared,
  Cohen f/w/h, Cramer V, phi, rank-biserial, Cliff delta.
- Three risk measures: risk ratio with its interval, and an odds ratio interval,
  both computed on the log scale where the sampling distribution is approximately
  normal. New module `src/multiplicity.rs`.

Verified by `scripts/verify_multiplicity.py`: **577 assertions** against
`statsmodels.multipletests`, `scipy.stats.contingency.association`,
`scipy.stats.ttest_ind`, `scipy.stats.mannwhitneyu`, and an independent
transcription of each procedure's definition -- two references for the
corrections, because a step-up and a step-down procedure differ only in the
direction of a running extremum and a wrong one still returns plausible numbers.
21 further Rust tests carry identities: Sidak never exceeds Bonferroni, Holm
equals Bonferroni when every p is equal, `fdr_threshold` rejects exactly the set
`p_adjust_bh` rejects, Cliff delta equals the rank-biserial correlation, and
omega squared goes negative when grouping explains nothing.

**Added: exact arithmetic and applied families (103)**
- `int` 8 -> 26 and `dec` 4 -> 20: exact arbitrary-precision arithmetic. `dec`
  had only add/sub/mul/div -- no rounding, no comparison, no aggregation -- so it
  could not be used for money at all. `0.1 + 0.2` is now exactly `0.3`, and
  `dec.round("2.675", 2)` is `2.68` where anything float-backed gives `2.67`.
  Two rounding modes, because ties-away and banker's rounding is a real
  accounting choice rather than a default to inherit silently.
- `geo` 8 -> 30, `fin` 8 -> 29, `vec` 9 -> 22, `unit` 13 -> 20, `pct` 3 -> 9.

`alg.mod_pow`, `alg.mod_inverse`, `alg.ext_gcd` and `alg.floor_div` already
existed and are **not** duplicated: each is capped at u64, i64 or u128 and fails
above that, while the `int.*` versions have no ceiling.

**Deliberately not added**
- Nine drafted operations were dropped as duplicates found by checking the whole
  registry rather than the target families: `pct.error`, `geo.sphere_volume`,
  `geo.sphere_area`, `geo.circle_arc`, `vec.project`, `vec.mean`/`min`/`max`.
- `dec.sqrt` was dropped on principle: a square root is irrational and this
  family's contract is exactness. `dec.pow` refuses a negative exponent likewise.

**Correctness**
- `scripts/verify_statistics.py`: **961 values** against scipy, numpy and mpmath,
  including three points where scipy itself disagrees with mpmath in the deep
  tail and mpmath is used as the reference. Runs in CI.
- `scripts/verify_v12_operations.py`: 164 assertions across 99 operations, with
  Python's arbitrary-precision `int` and `decimal.Decimal` as the oracle for the
  exact families. Exact results are compared as numbers, not strings, and a
  separate assertion rejects exponent notation in any exact result.
- 59 Rust tests built on identities a wrong formula would break: F equals t
  squared on one degree of freedom, both integer division conventions
  reconstructing the dividend, `root^2 <= n < (root+1)^2`, Minkowski at p=1 and
  p=2 collapsing onto Manhattan and Euclidean, reflection being its own inverse,
  a full-turn sector equalling the circle, multiple regression recovering an
  exactly linear relationship, and NPV at the reported IRR being zero.
- clippy's excessive-precision lint caught three unit constants that were one ULP
  wrong (`lb/ft3`, `lb/in3`, `lbf*ft`); the round-trip tests were insensitive to
  that error and would have shipped it.

**Gates**
- `scripts/static_audit_v12.py` reproduces every v1.0.0 and v1.1 gate and
  hash-pins both earlier audits, which are untouched.
- `validate_full_audit.py` proves the v1.1 set is intact and gates the new
  fixture file as strictly as the alpha.12 one. Verified by mutation: renaming or
  reordering an operation with the manifest regenerated to match is caught only
  by this gate, and is caught.
- Full Capability Audit **1,410/1,410**; Golden 527/527 at workers 1, 4 and 8.

# Yekaterina v1.1.0

Performance and internal concurrency only. No operation was added, removed,
renamed or numerically changed.

**Unchanged and gate-verified**
- Exactly 1,215 registered opcodes and exactly 3 MCP tools.
- `src/model.rs` byte-identical to the frozen v1.0.0 schema surface.
- Tool annotation schema hash unchanged; 412 schema tokens / 1,725 bytes.
- MCP server identity unchanged: `initialize` still advertises version `1.0.0`.
  The crate version is 1.1.0; the advertised version is deliberately not tied to
  it, so no client observes a difference. Now pinned by a gate that v1.0.0
  lacked, which also covers the instructions string.
- 527/527 Golden and 1,215/1,215 Full Capability Audit, at 1, 4 and 8 workers.

**Faster**
- Result-size accounting is incremental instead of rescanning every accumulated
  result (`src/limits.rs`); the v1.0.0 algorithm is retained as a test oracle.
- Opcode normalization, step parsing and composite argument resolution borrow
  instead of cloning (`Cow`); four call sites had been cloning arguments only to
  discard them.
- Formula evaluation hoists its environment instead of cloning a variable map
  per evaluation, across `numerical`, `ode`, `series`, `advanced_numerical` and
  `optimization`.
- `lto = "fat"`, `codegen-units = 1`.
- Paired A/B over 33 workloads: median -22%, one workload slower, best
  `num.integrate` batches at 0.157x. Release binary is smaller than v1.0.0.

**Safely parallel, off by default**
- `src/pool.rs`: a fixed worker pool, the only module permitted to create OS
  threads (audit-enforced). Panics are caught in the worker and resumed on the
  request task, reproducing v1.0.0 behaviour exactly. **No new error code.**
- `src/safety.rs`: fail-closed classification, no prefix heuristics. 7 control
  operations serialized, 1,208 pure.
- `src/scheduler.rs`: waves of independent items; results land in slots keyed by
  input index, so completion order cannot reach the response.
- `--workers N|auto` and `YEKATERINA_WORKERS`. **Default is 1**; parallelism is
  opt-in. Measured 2.98x at 4 workers on integration-heavy batches, neutral
  elsewhere.
- All 55 workload response fingerprints are byte-identical across 1/2/4/8
  workers and to the frozen v1.0.0 baseline.

**Fixed**
- A real v1.0.0 defect: a composite could observe a registry mutated mid-run and
  mix two definitions of the same user operation. Reproduced on a copy of the
  v1.0.0 logic (torn read after 383 runs) and fixed by snapshotting the registry
  for the whole composite.
- Concurrent-read tail latency p95 25.7 ms -> 4.2 ms, p99 29.0 -> 4.6 ms.

**Known limitation**
- On an `OUT_LIMIT` abort a wave may execute items sequential v1.0.0 would have
  skipped, and discards them. Observable only if a batch both exceeds
  `OUT_LIMIT` and contains a panicking operation after that point.

# Yekaterina v1.0.0

- Promoted the fully verified `v0.1.0-alpha.12-hotfix9` line to the frozen V1 baseline.
- No compute opcode additions or algorithm changes in the V1 promotion.
- Package/runtime version changed to `1.0.0`.
- Preserved exactly 1,215 registered opcodes and 3 MCP tools.
- Preserved the frozen MCP request schema and 412-token benchmark footprint.
- Acceptance evidence: 527/527 Golden, 1,215/1,215 live spec, fixture, and clean replay/type coverage, Golden oracle 100%.
- Self-regression against alpha.10: +15.28% capability, unchanged schema tokens and 10k wire tokens, hard gate PASS / CURRENT WINS.

# Yekaterina v0.1.0-alpha.12-hotfix9

- Corrected `yk.spec` return metadata for three audit-exposed shape mismatches: `prob.normalize_weights` (`number` -> `number[]`) and `color.contrast_ratio` / `color.relative_luminance` (`number[]` -> `number`).
- Added exact semantic Full Audit fixtures for the final 16 uncovered operations: reshape, weight normalization, subnet count, color alpha/scalar operations, equilibrium temperature, radiation/Stefan flux, Doppler source/full, and frame axis rotations.
- Added a registry regression test so scalar color return contracts cannot drift back to array metadata.
- No opcode additions; the MCP surface remains exactly 3 tools and the fixed audit scope remains 1,215 opcodes.

# Changelog

## v0.1.0-alpha.12-hotfix8

Audit-only hardening. Rust runtime is unchanged from alpha.12-hotfix7/hotfix6.

- added semantic fixture generation for relationship-constrained operations
- added fixed-shape color fixtures (RGBA / YCbCr / YIQ / linear RGB)
- added chain-compatible frame transform/tagged fixtures
- added nested geometry predicate fixtures
- added Carnot hot/cold ordering fixtures
- added network CIDR/IP relationship fixtures
- added structured series coefficient fixtures
- added ODE method-code fixture
- expanded token-to-value inference for structured arguments
- Full Audit now prints all missing opcode names directly to the console
- preserved 1215 opcodes, 3 MCP tools, 527 Golden cases / 44 categories
