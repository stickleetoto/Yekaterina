"""v2.5: the defects the reference files found, now fixed.

Each entry is a KNOWN_DEFECTS entry of cad_geometry.py (kept there as
FIXED_IN_V2_5) with the correct value those files computed from the definition. The
comment gives the value before v2.5. Tolerance 4e-14 relative.
"""

CASES = [
    ('predicate.segments_intersect', [[0, 0], [1e-06, 1e-06], [5e-07, 4e-07], [5e-07, 3e-07]], False, 0.0),  # was ('ok', True)
    ('predicate.segments_intersect', [[0, 0], [1, 1], [0.5, 0.5000000000001], [0.5, 1]], False, 0.0),  # was ('ok', True)
    ('predicate.point_in_polygon', [[5e-07, 4e-07], [[0, 0], [1e-06, 1e-06], [0, 1e-06]]], False, 0.0),  # was ('ok', True)
    ('curve.orientation', [[[0, 0], [1e-06, 0], [0, 1e-06]]], 'ccw', 0.0),  # was ('ok', 'degenerate')
    ('curve.centroid', [[[0, 0], [1e-06, 0], [0, 1e-06]]], [3.333333333333333e-07, 3.333333333333333e-07], 1.3333333333333332e-20),  # was ('err', 'DEGENERATE')
    ('curve.signed_area', [[[1073741824.0, 1073741824.0], [1073741824.0009766, 1073741824.0], [1073741824.0009766, 1073741824.0009766], [1073741824.0, 1073741824.0009766]]], 9.5367431640625e-07, 3.814697265625e-20),  # was ('ok', 0.0)
    ('curve.orientation', [[[1073741824.0, 1073741824.0], [1073741824.0009766, 1073741824.0], [1073741824.0009766, 1073741824.0009766], [1073741824.0, 1073741824.0009766]]], 'ccw', 0.0),  # was ('ok', 'degenerate')
    ('predicate.point_on_segment', [[1e-06, 0], [0, 0], [1e-06, 0]], True, 0.0),  # was ('ok', False)
    ('predicate.segment_circle_intersect', [[0, 0], [1e-06, 0], [1e-06, 0], 1e-07], True, 0.0),  # was ('ok', False)
    ('predicate.circle_in_polygon', [[5e-13, 5e-13], 1e-12, [[0, 0], [1e-12, 0], [1e-12, 1e-12], [0, 1e-12]]], False, 0.0),  # was ('ok', True)
    ('predicate.polygon_in_polygon', [[[1, 5], [9, 5], [9, 6], [1, 6]], [[0, 0], [10, 0], [10, 10], [7, 10], [7, 3], [6, 3], [6, 10], [0, 10]]], False, 0.0),  # was ('ok', True)
    ('predicate.point_in_polygon', [[524288.0, 524288.0000000002], [[0, 0], [25165824.0, 25165824.0], [25165824.0, 0]]], False, 0.0),  # was ('ok', True)
    ('curve.arc_length', [[[0, 0], [1e+200, 0], [2e+200, 0]]], 2e+200, 8e+186),  # was ('ok', None)
    ('curve.closure_error', [[[0, 0], [1e-200, 1e-200]]], 1.414213562373095e-200, 5.65685424949238e-214),  # was ('ok', 0.0)
    ('predicate.point_in_circle', [[1e+300, 0], [0, 0], 1e+300], True, 0.0),  # was ('ok', False)
    ('curve.centroid', [[[0, 0], [1e+300, 0], [0, 1e+300]]], [3.3333333333333335e+299, 3.3333333333333335e+299], 1.3333333333333334e+286),  # was ('ok', [None, None])
    ('geo.convex_hull', [[[4.250698990413898, 4.250698990413897], [15.138189829907995, 15.138189829907995], [21.671161556139637, 21.671161556139637]]], [[4.250698990413898, 4.250698990413897], [21.671161556139637, 21.671161556139637], [15.138189829907995, 15.138189829907995]], 8.668464622455855e-13),  # was ('ok', [[4.250698990413898, 4.250698990413897], [21.67116155
    ('predicate.point_in_circle', [[0.6, 0.8], [0, 0], 1], False, 0.0),  # was ('ok', True)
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
