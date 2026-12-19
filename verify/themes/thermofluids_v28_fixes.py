"""v2.8: the defects the reference files found, now fixed.

Each entry is a KNOWN_DEFECTS entry of thermofluids_v28.py (kept there as
FIXED_IN_V2_8) with the correct value those files computed from the definition. The
comment gives the value before v2.8. Tolerance 4e-14 relative.
"""

CASES = [
    ('thermo.hx_ntu', [0.3, 0.9999999, 'counterflow'], 0.42857141938775534, 1.7142856775510214e-14),  # was ('ok', 0.42857142049797836)
    ('thermo.hx_ntu', [1e-12, 0.5, 'counterflow'], 1.00000000000075e-12, 4.0000000000030003e-26),  # was ('ok', 1.000088900582091e-12)
    ('thermo.hx_ntu', [0.6, 0.999999999999, 'counterflow'], 1.499999999998875, 5.9999999999955e-14),  # was ('ok', 1.4999444876196146)
    ('thermo.hx_ntu', [1e-08, 0.5, 'counterflow'], 1.0000000075000001e-08, 4.0000000300000008e-22),  # was ('ok', 1.0000000358314498e-08)
    ('thermo.hx_ntu', [0.0001, 0.9, 'counterflow'], 0.00010000950090341933, 4.000380036136773e-18),  # was ('ok', 0.00010000950090400257)
    ('thermo.hx_ntu', [0.5, 0.99999, 'counterflow'], 0.9999950000333331, 3.9999800001333324e-14),  # was ('ok', 0.9999950000444352)
    ('thermo.hx_ntu', [1e-300, 0.5, 'counterflow'], 1e-300, 4e-314),  # was ('ok', 0.0)
    ('thermo.hx_ntu', [1e-20, 0.0, 'counterflow'], 1e-20, 4e-34),  # was ('ok', 0.0)
]

ERRORS = [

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
