"""v2.12: the defects signals_v212.py found in the new v2.12 operations, fixed before release.

second_order_metrics: settling time computed from ln M directly and by phase
within the last half period (negative or late for zeta near 0), and
sqrt(zeta^2 - 1) without squaring zeta (NONFINITE at zeta = 1e200); bode:
polynomials evaluated on scaled values with the magnitude in the log domain
(null or NONFINITE at w = 1e300, 1e-170 or 1e+-200 coefficients); negative
counts are DOMAIN. Kept by design and documented: an iir_filter result above
the server's 1 MB response cap is OUT_LIMIT, and a pole at exactly fs/2 gives
scipy freqz's finite value (pi is not exact in double precision).
Expected values from signals_v212.py (mpmath); tolerance 16 ulps of scale.
"""

CASES = [
    ('control.second_order_metrics', [1e-300, 1.0], {'settling_time': 3.912023005428146e+300}, 1.389829764316682e+286),  # was ('ok', -2.897607783230849e+19)
    ('control.second_order_metrics', [1e-300, 314.1592653589793], {'settling_time': 1.2452355976062038e+298}, 4.423965540944877e+283),  # was ('ok', -9.223372036854776e+16)
    ('control.second_order_metrics', [1e-17, 1.0], {'settling_time': 3.912023005428146e+17}, 1389.829764316682),  # was ('ok', -2.897607783230849e+19)
    ('control.second_order_metrics', [1e-10, 1.0], {'settling_time': 39120230054.08656}, 0.0001389829764309758),  # was ('ok', 39120231439.528915)
    ('control.second_order_metrics', [0.5, 1e-300], {'overshoot_pct': 16.303353482158048}, 5.792114692638268e-14),  # was ('err', 'NONFINITE')
    ('control.second_order_metrics', [0.5, 1e-300], {'peak_time': 3.6275987284684356e+300}, 1.2887819623829115e+286),  # was ('err', 'NONFINITE')
    ('control.second_order_metrics', [0.5, 1e-300], {'rise_time': 1.6375729473283475e+300}, 5.817827810007072e+285),  # was ('err', 'NONFINITE')
    ('control.second_order_metrics', [0.5, 1e-300], {'settling_time': 8.076348973927997e+300}, 2.8692955474440386e+286),  # was ('err', 'NONFINITE')
    ('control.second_order_metrics', [1.0, 1e-300], {'overshoot_pct': 0.0}, 3.552713678800501e-15),  # was ('err', 'NONFINITE')
    ('control.second_order_metrics', [1.0, 1e-300], {'peak_time': None}, 0),  # was ('err', 'NONFINITE')
    ('control.second_order_metrics', [1.0, 1e-300], {'rise_time': 3.357908561477817e+300}, 1.1929687678523553e+286),  # was ('err', 'NONFINITE')
    ('control.second_order_metrics', [1.0, 1e-300], {'settling_time': 5.83392170191739e+300}, 2.072625343145301e+286),  # was ('err', 'NONFINITE')
    ('control.second_order_metrics', [1e+300, 1.0], {'overshoot_pct': 0.0}, 3.552713678800501e-15),  # was ('err', 'NONFINITE')
    ('control.second_order_metrics', [1e+300, 1.0], {'peak_time': None}, 0),  # was ('err', 'NONFINITE')
    ('control.second_order_metrics', [1e+300, 1.0], {'rise_time': 4.394449154672439e+300}, 1.5612219622598072e+286),  # was ('err', 'NONFINITE')
    ('control.second_order_metrics', [1e+300, 1.0], {'settling_time': 7.824046010856292e+300}, 2.779659528633364e+286),  # was ('err', 'NONFINITE')
    ('control.second_order_metrics', [1e+200, 1.0], {'overshoot_pct': 0.0}, 3.552713678800501e-15),  # was ('err', 'NONFINITE')
    ('control.second_order_metrics', [1e+200, 1.0], {'peak_time': None}, 0),  # was ('err', 'NONFINITE')
    ('control.second_order_metrics', [1e+200, 1.0], {'rise_time': 4.394449154672439e+200}, 1.5612219622598071e+186),  # was ('err', 'NONFINITE')
    ('control.second_order_metrics', [1e+200, 1.0], {'settling_time': 7.824046010856291e+200}, 2.779659528633364e+186),  # was ('err', 'NONFINITE')
    ('control.bode', [[1e-200], [1e-200, 1e-200], [1.0, 2.0]], {'magnitude_db': [-3.010299956639812, -6.989700043360188]}, 2.4832402954758196e-14),  # was ('err', 'NONFINITE')
    ('control.bode', [[1e-200], [1e-200, 1e-200], [1.0, 2.0]], {'phase_deg': [-45.0, -63.43494882292201]}, 2.2536621039720476e-13),  # was ('err', 'NONFINITE')
    ('control.bode', [[1e+160], [1e+160, 1e+160], [1.0]], {'magnitude_db': [-3.010299956639812]}, 1.0694733833246815e-14),  # was ('ok', [None])
    ('control.bode', [[1e+160], [1e+160, 1e+160], [1.0]], {'phase_deg': [-45.0]}, 1.5987211554602254e-13),  # was ('ok', [None])
    ('control.bode', [[1.0], [1e-160, 1e-160], [1.0]], {'magnitude_db': [3196.9897000433602]}, 1.1357989038328356e-11),  # was ('ok', [3196.989796742321])
    ('control.bode', [[1.0], [1.0, 1.0], [1e+160]], {'magnitude_db': [-3200.0]}, 1.1368683772161603e-11),  # was ('ok', [None])
    ('control.bode', [[1.0], [1.0, 1.0], [1e+160]], {'phase_deg': [-90.0]}, 3.197442310920451e-13),  # was ('ok', [-0.0])
    ('control.bode', [[1.0], [1.0, 1.0], [1e+300]], {'magnitude_db': [-6000.0]}, 2.1316282072803006e-11),  # was ('ok', [None])
    ('control.bode', [[1.0], [1.0, 1.0], [1e+300]], {'phase_deg': [-90.0]}, 3.197442310920451e-13),  # was ('ok', [-0.0])
    ('control.bode', [[1.0], [1.0, 0.0, 0.0], [1e-170]], {'magnitude_db': [6800.0]}, 2.4158453015843406e-11),  # was ('err', 'NONFINITE')
    ('control.bode', [[1.0], [1.0, 0.0, 0.0], [1e-170]], {'phase_deg': [180.0]}, 6.394884621840902e-13),  # was ('err', 'NONFINITE')
]

ERRORS = [
    ('signal.fir_design', [-3, 0.1, 1.0, 'hann', 'lowpass'], 'DOMAIN'),  # was TYPE
    ('signal.window_kaiser', [-5, 1.0], 'DOMAIN'),  # was TYPE
]

PROPERTIES = []
