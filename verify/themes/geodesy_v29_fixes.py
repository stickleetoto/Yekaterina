"""v2.9: the defects geodesy_v29.py found in the new v2.9 orbit operations, fixed before release.

astro.kepler_equation evaluated E - e sin E directly, cancelling near e = 1
(4190 ulps at e = 0.9999, 25 % at e = 1 - 2^-53 with M = 1e-300); it now uses
(1 - e) E + e (E - sin E) with a series for E - sin E. astro.true_anomaly
added a revolution twice just below 2 pi k. Expected values from mpmath
(geodesy_v29.py); tolerance about 2 ulps.
"""

CASES = [
    ('astro.kepler_equation', [1e-10, 0.999999], 9.983416131544351e-05, 3.9933664526177405e-20),  # was ('ok', 9.983416131716786e-05)
    ('astro.kepler_equation', [1e-08, 0.9999999999], 0.0039148175539480985, 1.5659270215792394e-18),  # was ('ok', 0.003914817553953809)
    ('astro.kepler_equation', [0.001, 0.999], 0.17085095632357902, 6.834038252943161e-17),  # was ('ok', 0.17085095632358002)
    ('astro.kepler_equation', [1e-300, 0.9999999999999999], 9.007199254740992e-285, 4.6028797018963964e-300),  # was ('ok', 6.72487315232431e-285)
    ('astro.kepler_equation', [1e-05, 0.9999999999999999], 0.039149676477372226, 1.565987059094889e-17),  # was ('ok', 0.03914967647736832)
    ('astro.true_anomaly', [6.283185307179586, 0.2], 6.283185307179586, 2.5132741228718343e-15),  # was ('ok', 12.566370614359172)
    ('astro.true_anomaly', [12.566370614359172, 0.2], 12.566370614359172, 5.0265482457436686e-15),  # was ('ok', 18.84955592153876)
    ('astro.true_anomaly', [18.84955592153876, 0.5], 18.84955592153876, 7.539822368615504e-15),  # was ('ok', 25.132741228718345)
]

ERRORS = []

PROPERTIES = []
