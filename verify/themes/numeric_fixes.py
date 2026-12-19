"""Theme v2.2 Numerical methods: the defects the reference files found, now fixed.

Each case is a KNOWN_DEFECTS entry of numeric_calculus.py, numeric_special.py,
numeric_solvers.py or numeric_complex.py (kept there as FIXED_IN_V2_2), with
the correct value those files computed from the definition (mpmath at 50
digits, exact rationals, analytic results). The comment gives the value the
engine returned before v2.2. Tolerances: about 2 ulp, wider only where
docs/THEME_NUMERIC.md states the achieved accuracy (gamma_p and beta_inc
with parameters of 1e4 and 1e6). Fixes: src/fixes_numeric_v2.rs and
src/special_functions.rs.
"""

CASES = [
    ('num.backward_diff', [[-1e+308, 1e+308], 2], [1e+308], 1.0000000000000001e+293),  # was '[None]'
    ('num.central_diff', [[1e+308, 0, -1e+308], 1], [-1e+308], 1.0000000000000001e+293),  # was '[None]'
    ('num.cumulative_trapezoid', [[-1e+308, 1e+308], [0.5, 0.5]], [0.0, 1e+308], 1.0000000000000001e+293),  # was '[0.0, None]'
    ('num.linspace', [-1e+308, 1e+308, 3], [-1e+308, 0.0, 1e+308], 1.0000000000000001e+293),  # was '[None, None, None]'
    ('num.inv_lerp', [-1e+308, 1e+308, 0], 0.5, 5e-16),  # was '0.0'
    ('num.map_range', [0, -1e+308, 1e+308, 0, 1], 0.5, 5e-16),  # was '0.0'
    ('num.interpolate_linear', [[-1e+308, 1e+308], [0, 1], 0], 0.5, 5e-16),  # was '0.0'
    ('num.derivative3', [-1e+308, 1e+308, 1], 1e+308, 1.0000000000000001e+293),  # was 'error NONFINITE'
    ('num.derivative5', [-1e+308, -1e+308, 1e+308, 1e+308, 1], 1.1666666666666667e+308, 1.1666666666666669e+293),  # was 'error NONFINITE'
    ('series.geometric_sum', [1, 0.9999999999, 10], 9.9999999955, 9.9999999955e-15),  # was '10.0'
    ('series.aitken', [[1e-20, 2e-20, 2.5e-20]], 3e-20, 3.0000000000000004e-35),  # was 'error SINGULAR'
    ('num.geomspace', [1, 1000, 4], [1.0, 10.0, 100.0, 1000.0], 1e-12),  # was '[1.0, 9.999999999999998, 99.99999999999997, 999.999999999999'
    ('special.digamma', [1], -0.5772156649015329, 5.772156649015329e-16),  # was '-0.5772156651431194'
    ('special.digamma', [8], 2.01564147795561, 2.0156414779556104e-15),  # was '2.015641477714023'
    ('special.digamma', [1.4616321449683622], -9.241265521729427e-17, 9.241265521729428e-32),  # was '-1.5466877821904146e-10'
    ('special.trigamma', [1], 1.6449340668482264, 6.579736267392905e-16),  # was '1.6449340670881898'
    ('special.trigamma', [8.5], 0.12483811891892602, 4.993524756757041e-17),  # was '0.12483811905851173'
    ('special.gamma_p', [10000, 10000], 0.5013298083399552, 5.013298083399552e-15),  # was '0.4999430905781328'
    ('special.gamma_p', [10000, 9800], 0.022207543813969693, 2.2207543813969695e-17),  # was '0.022207279113781588'
    ('special.gamma_p', [1000000, 1000000], 0.5001329807608725, 5.0013298076087255e-14),  # was '0.11829289474668199'
    ('special.gamma_q', [10000, 10000], 0.4986701916600448, 4.986701916600448e-15),  # was '0.5000569094218672'
    ('special.gamma_q', [0.001, 1], 0.0002196083575855564, 3e-15 * 0.0002196083575855564),  # rel 1.5e-15 achieved; was '0.0002196083575849439'
    ('special.beta', [1e-05, 100000.0], 99987.91060292121, 2e-15 * 99987.91060292121),  # rel 1.0e-15 achieved; was '99987.91059609667'
    ('special.beta_inc', [10000, 10000, 0.5], 0.5, 1.5e-14),  # was '0.5000000000141214'
    ('special.beta_inc', [1000000, 1000000, 0.5], 0.5, 2.5e-13),  # was '0.499999620346396'
    ('special.lambert_w0', [-0.367879441171441], -0.99999991529234, 3.99999966116936e-16),  # was '-1.0'
    ('special.lambert_wm1', [-0.367879441171441], -1.0000000847076647, 4.0000003388306583e-16),  # was '-1.0'
    ('cplx.recip', [[1e-170, 0]], [1e+170, 0.0], 4e+154),  # was "('err', 'DIV0')"
    ('cplx.div', [[1, 0], [1e-170, 1e-170]], [5e+169, -5e+169], 2e+154),  # was "('err', 'DIV0')"
    ('cplx.recip', [[1e-160, 0]], [1e+160, 0.0], 4e+144),  # was '[1.000011132941258e+160, 0.0]'
    ('cplx.recip', [[1e+170, 0]], [1e-170, 0.0], 4e-186),  # was '[0.0, 0.0]'
    ('cplx.div', [[1e+300, 1e+300], [1e+300, 1e+300]], [1.0, 0.0], 4e-16),  # was "('err', 'NONFINITE')"
    ('cplx.tan', [[0, 400]], [0.0, 1.0], 4e-16),  # was "('err', 'NONFINITE')"
    ('cplx.tanh', [[400, 0]], [1.0, 0.0], 4e-16),  # was "('err', 'NONFINITE')"
    ('cplx.sqrt', [[1e+308, 1e+308]], [1.09868411346781e+154, 4.5508986056222734e+153], 4.39473645387124e+138),  # was "('err', 'NONFINITE')"
    ('cplx.sqrt', [[1, 1e-08]], [1.0, 5e-09], 4e-16),  # was '[1.0, 0.0]'
    ('cplx.sqrt', [[-1, 1e-08]], [5e-09, 1.0], 4e-16),  # was '[0.0, 1.0]'
    ('cplx.sqrt', [[100000000.0, 0.001]], [10000.0, 5e-08], 4e-12),  # was '[10000.0, 0.0]'
    ('cplx.ln', [[1, 1e-10]], [5.0000000000000005e-21, 1e-10], 4e-26),  # was '[0.0, 1e-10]'
    ('cplx.normalize', [[5e-324, 5e-324]], [0.7071067811865476, 0.7071067811865476], 2.82842712474619e-16),  # was '[1.0, 1.0]'
    ('cplx.normalize', [[1.7e+308, 1.7e+308]], [0.7071067811865476, 0.7071067811865476], 2.82842712474619e-16),  # was '[0.0, 0.0]'
    ('cplx.pow_int', [[2, 0], -1050], [8.289046e-317, 0.0], 0.0),  # was "('err', 'NONFINITE')"
    ('cplx.pow_real', [[0, 0], 2.0], [0.0, 0.0], 0.0),  # was "('err', 'DOMAIN')"
    ('cplx.pow_real', [[0, 0], 0.0], [1.0, 0.0], 4e-16),  # was "('err', 'DOMAIN')"
    ('cplx.from_polar_deg', [1, 1e+20], [0.17364817766693036, -0.984807753012208], 3.939231012048832e-16),  # was '[-0.9519965889618508, 0.3061086320328143]'
    ('cplx.rotate_deg', [[1, 0], 1e+20], [0.17364817766693036, -0.984807753012208], 3.939231012048832e-16),  # was '[-0.9519965889618508, 0.3061086320328143]'
]

ERRORS = [
    ('series.chebyshev_eval', [{'c': [], 'lo': -1, 'hi': 1}, 0], 'ARG'),  # was 'panic: index out of bounds (src/series.rs cheb_eval); the re'
    ('num.forward_diff', [[1e+308, -1e+308], 1], 'NONFINITE'),  # was '[None]'
    ('num.logspace', [0, 400, 2], 'NONFINITE'),  # was '[1.0, None]'
    ('optimize.gradient_descent1d', [{'e': '(x-3)*(x-3)'}, 0, 1.5], 'NO_CONVERGE'),  # was "{'x': -378652984112.9359, 'fx': 1.4337808237990322e+23, 'gra"
    ('cplx.to_polar', [[1.7e+308, 1.7e+308]], 'NONFINITE'),  # was [None, 0.7853981633974483]
    ('cplx.to_polar_deg', [[1.7e+308, 1.7e+308]], 'NONFINITE'),  # was [None, 45.0]
]


def geomspace_wide_range(run):
    kind, got = run("num.geomspace", [1e-300, 1e300, 13])   # was 1e-300 then 12 nulls
    want = [10.0 ** (-300 + 50 * i) for i in range(13)]
    if kind != "ok" or len(got) != 13 or any(abs(g - w) > 1e-13 * w for g, w in zip(got, want)):
        return [f"geomspace(1e-300, 1e300, 13) = {kind} {got}"]
    if got[0] != 1e-300 or got[-1] != 1e300:
        return ["geomspace endpoints are not exact"]
    return []


def degree_ops_exact_at_right_angles(run):
    bad = []
    for deg, want in [(0, [2.0, 0.0]), (90, [0.0, 2.0]), (180, [-2.0, 0.0]), (270, [0.0, -2.0]),
                      (-90, [0.0, -2.0]), (450, [0.0, 2.0]), (3600, [2.0, 0.0])]:
        kind, got = run("cplx.from_polar_deg", [2, deg])
        if kind != "ok" or got != want:
            bad.append(f"from_polar_deg(2, {deg}) = {got}")
    return bad


PROPERTIES = [geomspace_wide_range, degree_ops_exact_at_right_angles]
