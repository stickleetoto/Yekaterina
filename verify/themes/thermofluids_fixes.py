"""v2.8: the defects the reference files found, now fixed.

Each entry is a KNOWN_DEFECTS entry of thermofluids.py (kept there as
FIXED_IN_V2_8) with the correct value those files computed from the definition. The
comment gives the value before v2.8. Tolerance 4e-14 relative.
"""

CASES = [
    ('thermo.wien_peak', [5000], 5.795543910370346e-07, 2.3182175641481384e-20),  # was ('ok', 5.79554391e-07)
    ('thermo.stefan_flux', [1, 5778], 63200699.73684545, 2.528027989473818e-06),  # was ('ok', 63200699.73478983)
    ('thermo.fourier_number', [1e-300, 1, 1e-170], 1e+40, 4e+26),  # was ('err', 'DOMAIN')
    ('thermo.celsius_to_rankine', [9e+307], 1.62e+308, 6.48e+294),  # was ('err', 'NONFINITE')
    ('thermo.rankine_to_celsius', [1.7e+308], 9.444444444444444e+307, 3.7777777777777776e+294),  # was ('err', 'NONFINITE')
    ('thermo.radiation', [1, 1, 1e+80, 1e+80], 0.0, 0.0),  # was ('err', 'NONFINITE')
]

ERRORS = [
    ('fluid.orifice_flow', [0.6, 1, -9.81, -2], 'DOMAIN'),  # was ('ok', 3.758510343207798)
    ('fluid.orifice_flow', [0.6, 1, 9.81, -2], 'DOMAIN'),  # was ('err', 'NONFINITE')
    ('fluid.terminal_velocity_stokes', [-0.0001, 2650, 1000, 9.81, 0.001002], 'DOMAIN'),  # was ('ok', 0.03589820359281438)
    ('fluid.area', [2, -1], 'DOMAIN'),  # was ('ok', -2.0)
    ('thermo.thermal_resistance', [-0.1, 1, 1], 'DOMAIN'),  # was ('ok', -0.1)
    ('chem.moles_from_mass', [-10, 18.015], 'DOMAIN'),  # was ('ok', -0.5550929780738274)
    ('chem.dilution_v2', [-1, 1, 0.5], 'DOMAIN'),  # was ('ok', -2.0)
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
