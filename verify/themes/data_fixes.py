"""v2.10: the defects the reference files found, now fixed.

Each entry is a KNOWN_DEFECTS entry of data_network.py, color_time.py (kept there as
FIXED_IN_V2_10) with the correct value those files computed from the definition. The
comment gives the value before v2.10. Tolerance 4e-14 relative.
"""

CASES = [
    ('net.fragment_count', [18446744073709551615, 1500, 20], 12464016266019968, 0),  # was ('ok', 0)
    ('data.transfer_seconds', [1e+308, 1000000000.0], 8e+299, 3.2000000000000004e+286),  # was ('err', 'NONFINITE')
    ('data.throughput_bps', [1e+308, 1000000000.0], 8e+299, 3.2000000000000004e+286),  # was ('err', 'NONFINITE')
    ('net.transfer_time', [1e+308, 1000000000.0], 8e+299, 3.2000000000000004e+286),  # was ('err', 'NONFINITE')
    ('net.serialization_delay', [1e+308, 1000000000.0], 8e+299, 3.2000000000000004e+286),  # was ('err', 'NONFINITE')
    ('net.bandwidth_delay_product', [1e+308, 2], 2.5e+307, 1e+294),  # was ('err', 'NONFINITE')
    ('net.tcp_window_bytes', [1e+308, 2], 2.5e+307, 1e+294),  # was ('err', 'NONFINITE')
    ('net.goodput', [10, 20, 1e+308], 5e+307, 2e+294),  # was ('err', 'NONFINITE')
    ('net.packet_rate', [10000000000.0, 1e+308], 1.25e-299, 5e-313),  # was ('ok', 0.0)
    ('net.cidr_normalize', ['2001:db8::1/32'], '2001:db8::/32', 0.0),  # was ('err', 'CIDR')
    ('net.cidr_normalize', ['::/0'], '::/0', 0.0),  # was ('err', 'CIDR')
    ('net.supernet', ['2001:db8:1::/48', 32], '2001:db8::/32', 0.0),  # was ('err', 'CIDR')
    ('color.rgb_to_cmyk', [[1.7831627933565062e-07, 8.36073200827212e-08, 8.8194259553237e-08]], [0.0, 0.5311290680008841, 0.5054054521448037, 0.9999999993007205], 3.9999999972028816e-14),  # was ('ok', [0.0, 0.5311290693889864, 0.5054053710774702, 0.99999
    ('color.rgb_to_cmyk', [[1e-13, 0, 0]], [0.0, 1.0, 1.0, 0.9999999999999996], 4e-14),  # was ('ok', [0.0, 0.0, 0.0, 1.0])
    ('color.rgb_to_hsv', [[85.03156080001223, 85.03156079265197, 85.03156079821301]], [314.667060540766, 8.655911211208704e-11, 0.33345710117651856], 1.258668242163064e-11),  # was ('ok', [314.6671205451157, 8.655909448567787e-11, 0.33345710
    ('color.rgb_to_hsl', [[154.86366431442553, 154.8636642906856, 154.86366432597916]], [280.3585331402774, 1.762275748164946e-10, 0.6073084874836564], 1.1214341325611096e-11),  # was ('ok', [280.35849619621195, 1.7622761251268407e-10, 0.607308
    ('color.rgb_to_hsl', [[252, 251, 252]], [300.0, 0.14285714285714285, 0.9862745098039216], 1.2e-11),  # was ('ok', [300.0, 0.1428571428571498, 0.9862745098039215])
    ('time.midpoint', [1e+308, 1e+308], 1e+308, 4e+294),  # was ('err', 'NONFINITE')
    ('time.duty_time', [1e+307, 50], 5e+306, 2e+293),  # was ('err', 'NONFINITE')
]

ERRORS = [
    ('data.transfer_seconds', [-100, 8], 'DOMAIN'),  # was ('ok', -100.0)
    ('data.throughput_bps', [-100, 2], 'DOMAIN'),  # was ('ok', -400.0)
    ('data.throughput_Bps', [-100, 2], 'DOMAIN'),  # was ('ok', -50.0)
    ('data.compression_ratio', [-100, 2], 'DOMAIN'),  # was ('ok', -50.0)
    ('data.overhead_percent', [150, 100], 'DOMAIN'),  # was ('ok', -50.0)
    ('data.overhead_percent', [-10, 100], 'DOMAIN'),  # was ('ok', 110.00000000000001)
    ('data.payload_efficiency', [150, 100], 'DOMAIN'),  # was ('ok', 150.0)
    ('data.payload_efficiency', [-10, 100], 'DOMAIN'),  # was ('ok', -10.0)
    ('data.entropy_uniform', [0.5], 'DOMAIN'),  # was ('ok', -1.0)
    ('net.cidr_normalize', ['10.1.2.3/+24'], 'CIDR'),  # was ('ok', '10.1.2.0/24')
    ('net.contains', ['10.0.0.0/+8', '10.1.1.1'], 'CIDR'),  # was ('ok', True)
    ('color.linear_to_srgb', [[2, 0, 0]], 'DOMAIN'),  # was ('ok', [345.0802917680935, 0.0, 0.0])
    ('color.unpremultiply', [[-10, 300, 0, 0.5]], 'DOMAIN'),  # was ('ok', [0.0, 255.0, 0.0, 0.5])
    ('color.alpha_over', [[300, -5, 0, 1], [0, 0, 0, 1]], 'DOMAIN'),  # was ('ok', [300.0, -5.0, 0.0, 1.0])
    ('color.hex_to_rgb', ['##FF8800'], 'COLOR'),  # was ('ok', [255, 136, 0])
    ('time.days_in_month', [2024, -1], 'DOMAIN'),  # was ('err', 'TYPE')
    ('time.duty_time', [-1, 50], 'DOMAIN'),  # was ('ok', -0.5)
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
