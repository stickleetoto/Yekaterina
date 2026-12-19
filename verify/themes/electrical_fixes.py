"""v2.7: the defects the reference files found, now fixed.

Each entry is a KNOWN_DEFECTS entry of electrical.py (kept there as
FIXED_IN_V2_7) with the correct value those files computed from the definition. The
comment gives the value before v2.7. Tolerance 4e-14 relative.
"""

CASES = [
    ('elec.parallel_two', [1e+200, 1e+200], 5e+199, 2e+186),  # was ('err', 'NONFINITE')
    ('elec.parallel_two', [1e-200, 1e-200], 5e-201, 2e-214),  # was ('ok', 0.0)
    ('elec.voltage_divider', [10000000000.0, 1e+300, 1e+300], 5000000000.0, 0.0002),  # was ('err', 'NONFINITE')
    ('elec.transformer_voltage', [1e+300, 10000000000.0, 10000000000.0], 1e+300, 4e+286),  # was ('err', 'NONFINITE')
    ('elec.resonant_frequency', [1e-200, 1e-200], 1.5915494309189534e+199, 6.366197723675814e+185),  # was ('err', 'NONFINITE')
    ('elec.resonant_frequency', [1e+200, 1e+200], 1.5915494309189533e-201, 6.366197723675813e-215),  # was ('ok', 0.0)
    ('elec.wire_area', [1e+154], 7.853981633974483e+307, 3.141592653589793e+294),  # was ('err', 'NONFINITE')
    ('elec.coulomb_force', [1e-200, 1e-200, 1e-170], 8.987551792261173e-51, 1.7975103584522345e-61),  # K = 8.9875517923e9 (CODATA 2018), as electrical.py; was ('err', 'DOMAIN')
    ('xfmr.rogowski_factor', [1, 1e+17], 1.5707963267948967e-17, 6.283185307179587e-31),  # was ('err', 'NONFINITE')
    ('xfmr.rogowski_factor', [1e-08, 1.0], 1.570796310345556e-08, 6.283185241382225e-22),  # was ('ok', 1.570796315242262e-08)
    ('xfmr.dowell_foil_ac_factor', [0.001, 1, 1], 1.0000000000000888, 4.000000000000355e-14),  # was ('err', 'NONFINITE')
    ('xfmr.dowell_foil_ac_factor', [0.00248, 1, 2], 1.0000000000159717, 4.0000000000638864e-14),  # was ('ok', 1.0000000000196205)
]

ERRORS = [
    ('elec.parallel_two', [-1, 3], 'DOMAIN'),  # was ('ok', -1.5)
    ('elec.current_divider_r1', [1, 3, -1], 'DOMAIN'),  # was ('ok', -0.5)
    ('elec.coulomb_force', [1, 1, -1], 'DOMAIN'),  # was ('ok', 8987551792.3)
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
