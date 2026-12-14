# Capability overview

Yekaterina v1.5.0 contains **1,486** registered operations while exposing only three MCP tools.

Major capability areas include:

- arithmetic and arbitrary-precision integer/decimal computation,
- statistics, probability distributions, inference and confidence intervals,
- multiplicity correction, post-hoc tests, effect sizes and risk measures,
- matrices, linear algebra, SVD, pseudoinverse and PCA,
- numerical methods and root finding,
- optimization,
- ODE integration,
- series and approximation,
- special mathematical functions,
- geometry, vectors, curves and predicates,
- frame-aware rigid transforms,
- financial, percentage and unit calculations,
- verification and convergence checks,
- mechanics, fluids, thermodynamics and electrical calculations,
- optics, waves, geodesy and astronomy,
- chemistry, networking, information/data calculations,
- transformer-native material/interpolation/thermal/basic geometry operations,
- transformer winding-field, leakage and AC-loss calculations,
- deterministic transformer candidate evaluation and ranking,
- CAD 2D geometry: intersections of lines, segments, circles and arcs, fillets, chamfers, offsets, DXF bulge arcs and polylines, transforms and hole patterns,
- CAD standards and design aids: ISO 286 limits and fits, tolerance stacks, inch fractions, sheet-metal bends, ISO metric threads and clearance holes, section properties,
- CAD 3D basics: planes, 3D segment distance, rotation about any axis, triangle-mesh volume, centroid and inertia,
- batch execution, pipelines, Formula UDOs and Composite UDOs,
- persistent user-operation snapshots and package-oriented extension support.

The live registry is an aggregate surface: the frozen v1.2 catalog of 1,410 canonical operations is retained intact, followed by 15 native `xfmr.*` operations (v1.3), 4 Core Math operations (v1.4) and 57 CAD operations (v1.5). Each version is a separate layer over the frozen ones, so earlier operations keep their behaviour.

The MCP surface remains exactly `yk.find`, `yk.spec`, and `yk.compute`. Runtime discovery is intentionally lazy so the internal registry can grow without enumerating every operation in the model-facing tool schema.

The transformer candidate helpers provide deterministic computation from caller-supplied constraints and objective bands. They do not constitute IEC/IEEE/DOE certification or factory-design approval.

The `main` branch distributes binaries, documentation, release evidence and packaging material. The engine source and its verification live on the `dev/*` branches of this repository (`dev/v1.5` for v1.5.0).
