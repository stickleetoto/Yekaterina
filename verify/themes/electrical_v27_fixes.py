"""v2.7: the defects electrical_v27.py found in the new v2.7 operations, now fixed.

Each entry is a FIXED_IN_V2_7 entry of electrical_v27.py with the correct value that file
computed from the definition (mpmath, 50 digits). The comment gives the value
before the fix. Tolerance 1e-14 relative.

Causes: t / tau in elec.rl_transient formed R/L first (out of range when |log10(L/R)| > 307), and elec.e_series_nearest compared two rounded logarithms, so a value one ulp below the geometric mean of two neighbours went to the upper one.
"""

CASES = [
    ('elec.rl_transient', [2.0, 1e-200, 1e+200, 1e+300, 'rise'], 2e-100, 2e-114),  # was ('ok', 0.0)
    ('elec.rl_transient', [2.0, 1e-10, 1e+300, 1e+300, 'rise'], 1.9999999999000001e-10, 1.9999999999e-24),  # was ('ok', 1.999999999899994e-10)
    ('elec.rl_transient', [2.0, 1e-10, 1e+300, 1e+299, 'rise'], 1.99999999999e-11, 1.99999999999e-25),  # was ('ok', 1.9999999999899942e-11)
    ('elec.rl_transient', [2.0, 1e-10, 1e+300, 1e+290, 'rise'], 2.0000000000000002e-20, 2.0000000000000003e-34),  # was ('ok', 1.999999999999994e-20)
    ('elec.rl_transient', [2.0, 1e+160, 1e-150, 3e-310, 'rise'], 1.9004258632642712, 1.9004258632642712e-14),  # was ('ok', 2.0)
    ('elec.rl_transient', [2.0, 1e+160, 1e-150, 3e-310, 'decay'], 0.0995741367357288, 9.95741367357288e-16),  # was ('ok', 0.0)
    ('elec.rl_transient', [2.0, 1e+160, 1e-150, 1e-309, 'rise'], 1.999909200140475, 1.999909200140475e-14),  # was ('ok', 2.0)
    ('elec.rl_transient', [2.0, 1e+160, 1e-150, 1e-309, 'decay'], 9.079985952496799e-05, 9.079985952496798e-19),  # was ('ok', 0.0)
    ('elec.e_series_nearest', [5.130302135352264, 'E12'], 4.7, 4.7e-14),  # was ('ok', 5.6)
    ('elec.e_series_nearest', [993.9818911831342, 'E192'], 988.0, 9.88e-12),  # was ('ok', 1000.0)
]

ERRORS = [

]

PROPERTIES = []
