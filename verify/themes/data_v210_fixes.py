"""v2.10: the defects data_v210.py found in the new v2.10 operations, fixed before release.

net.cidr_split reduced its new prefix modulo 2^32 before the range check
(2^32 + 26 split a /24 into /26s); negative and huge prefixes were TYPE.
color.delta_e_2000 overflowed C^7 and (L - 50)^2 at extreme Lab values.
Expected values from data_v210.py (mpmath); ΔE tolerance 1e-12 relative.
"""

CASES = [
    ('color.delta_e_2000', [[1e+200, 0, 0], [0, 0, 0]], 133.33333333333334, 1.3333333333333334e-10),  # was ('err', 'NONFINITE')
    ('color.delta_e_2000', [[50, 3e+44, 0], [50, 0, 0]], 44.44444444444444, 4.4444444444444444e-11),  # was ('err', 'NONFINITE')
    ('color.delta_e_2000', [[50, 1e+45, 0], [50, 1e+45, 1]], 5.04964589179231e-44, 5.049645891792309e-56),  # was ('err', 'NONFINITE')
    ('color.delta_e_2000', [[50, 1e+160, 0], [50, 0, 0]], 44.44444444444444, 4.4444444444444444e-11),  # was ('err', 'NONFINITE')
]

ERRORS = [
    ('net.cidr_split', ['10.0.0.0/24', 4294967322], 'DOMAIN'),  # was ('ok', ['10.0.0.0/26', '10.0.0.64/26', '10.0.0.128
    ('net.cidr_split', ['::/0', 4294967297], 'DOMAIN'),  # was ('ok', ['::/1', '8000::/1'])
    ('net.cidr_split', ['10.0.0.0/24', 1099511627802], 'DOMAIN'),  # was ('ok', ['10.0.0.0/26', '10.0.0.64/26', '10.0.0.128
    ('net.cidr_split', ['10.0.0.0/24', -1], 'DOMAIN'),  # was ('err', 'TYPE')
    ('net.cidr_split', ['::/64', -5], 'DOMAIN'),  # was ('err', 'TYPE')
    ('net.cidr_split', ['::/0', 18446744073709551616], 'DOMAIN'),  # was ('err', 'TYPE')
]

PROPERTIES = []
