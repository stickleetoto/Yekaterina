"""v2.6: the defects the reference files found, now fixed.

Each entry is a KNOWN_DEFECTS entry of mechanics.py (kept there as
FIXED_IN_V2_6) with the correct value those files computed from the definition. The
comment gives the value before v2.6. Tolerance 4e-14 relative.
"""

CASES = [
    ('mech.spring_period', [1e-300, 1e+300], 6.283185307179586e-300, 2.5132741229e-313),  # was ('ok', 0.0)
    ('mech.spring_period', [1e+300, 1e-300], 6.283185307179586e+300, 2.5132741228718344e+287),  # was ('err', 'NONFINITE')
    ('mech.pendulum_period', [1e-300, 1e+300], 6.283185307179586e-300, 2.5132741229e-313),  # was ('ok', 0.0)
    ('mech.centripetal_accel', [1e+200, 1e+200], 1e+200, 4e+186),  # was ('err', 'NONFINITE')
    ('mech.centripetal_accel', [1e-200, 1e-200], 1e-200, 4e-214),  # was ('ok', 0.0)
    ('mech.centripetal_force', [1, 1e+200, 1e+200], 1e+200, 4e+186),  # was ('err', 'NONFINITE')
    ('mech.rpm_to_rad_s', [1e+308], 1.0471975511965978e+307, 4.188790204786391e+293),  # was ('err', 'NONFINITE')
    ('mech.rad_s_to_rpm', [1e+307], 9.54929658551372e+307, 3.819718634205488e+294),  # was ('err', 'NONFINITE')
    ('mech.rolling_rpm', [1e+308, 1e+308], 9.54929658551372, 3.819718634205488e-13),  # was ('ok', 0.0)
    ('phys.kinematic_v2', [1e+200, 0, 0], 1e+200, 4e+186),  # was ('err', 'NONFINITE')
    ('phys.kinematic_v2', [1e-200, 0, 0], 1e-200, 4e-214),  # was ('ok', 0.0)
    ('eng.power_vr', [1e+200, 1e+200], 1e+200, 4e+186),  # was ('err', 'NONFINITE')
    ('eng.power_vr', [1e-200, 1e-200], 1e-200, 4e-214),  # was ('ok', 0.0)
    ('eng.resistance_parallel', [[5e-324]], 5e-324, 0.0),  # was ('ok', 0.0)
    ('eng.capacitance_series', [[1e-310, 1e-310]], 5e-311, 0.0),  # was ('ok', 0.0)
    ('eng.current_divider_two', [1, 1e+308, 1e+308], 0.5, 2e-14),  # was ('ok', 0.0)
]

ERRORS = [
    ('eng.resistance_series', [[1.0] * 100001], 'LIMIT'),  # was ('err', 'EMPTY')
]

SUBSETS = [

]


def _close(g, w):
    if isinstance(w, list):
        return isinstance(g, list) and len(g) == len(w) and all(_close(a, b) for a, b in zip(g, w))
    if isinstance(w, dict):
        return isinstance(g, dict) and all(_close(g.get(k), v) for k, v in w.items())
    if isinstance(w, bool) or isinstance(g, bool):
        return g == w
    if isinstance(w, (int, float)) and isinstance(g, (int, float)):
        return abs(g - w) <= 1e-12 * abs(w) + 1e-15
    return g == w


def subset_results(run):
    bad = []
    for op, args, want in SUBSETS:
        kind, got = run(op, args)
        if kind != "ok" or not _close(got, want):
            bad.append(f"{op}{args} = {kind} {got}, want {want}")
    return bad


PROPERTIES = [subset_results]
