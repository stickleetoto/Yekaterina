"""Theme v2.18 Finance 2 - day counts, dated cash flows, annuities due, bond yield / duration / convexity (10 ops).

Written from CONTRACT.md alone, before the engine code existed; nothing here comes from the engine.

References. Day numbers: own proleptic Gregorian formula, compared at import with datetime.date for every
month start and month end of the years 1-9999. Day counts, year fractions and accrued interest: exact
fractions.Fraction on the exact binary inputs. Everything else: mpmath at 60 digits on the exact binary
inputs, rate / 100 taken in high precision. Bond sums are added payment by payment up to 400 periods and by
a doubling of the partial sums (1..m, 1..k -> 1..m+k; positive terms only, no closed form, no cancellation)
beyond; the two are compared at import. Annuities use expm1 / log1p (periods may be fractional) and are
compared at import with the sum of the payments for whole periods. bond_ytm: Newton on the convex function
ln price(ln(1+y)). xirr: Descartes' rule for exponential sums decides how many roots there can be; series
with several sign changes are scanned on a 6000-point grid; every root is polished to 60 digits.

Tolerances (contract): relative 1e-12 for direct formulas; 1e-10 relative and never below 1e-10 percent for
xirr and bond_ytm. xnpv alone gets 1e-14 of the sum of the absolute discounted flows when that is larger
(only when more than 99 % of the sum cancels: no double arithmetic can do better there). bond_duration has
one tolerance per case, so "price" and the durations are separate cases.

Left out on purpose because the contract does not decide them: xirr of empty lists (EMPTY or fewer than 2: DOMAIN),
lists of different length of which one is empty or has one flow, all-zero flows on equal dates, double roots,
roots on the ends of the search range, ties around 10 %, negative face or coupon in accrued_interest, a
bond_duration price that underflows, a fractional number of bond periods above the limit, and every request
that breaks two rules at once.
"""
from __future__ import annotations

import datetime
import math
import random
from fractions import Fraction as Fr

import mpmath

mpmath.mp.dps = 60
mp = mpmath.mpf

DIRECT = 1e-12          # relative accuracy of direct formulas
SOLVED = 1e-10          # relative accuracy of xirr / bond_ytm, and absolute (percent) near zero

CASES = []
ERRORS = []


def M(x):
    """Exact value of a double / int / Fraction as an mpmath number."""
    q = Fr(x)
    return mp(q.numerator) / q.denominator


def R(pct):
    return M(pct) / 100


def add(op, args, want, tol=0.0):
    CASES.append((op, args, want, tol))


def direct(op, args, value):
    w = float(value)
    assert math.isfinite(w) and (w == 0 or abs(w) > 1e-306), (op, args, w)
    add(op, args, w, DIRECT * abs(w))


# ==========================================================================
# Dates and conventions
# ==========================================================================
MONTH_LEN = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
CONVS = ("30/360", "30/360 US", "30E/360", "ACT/360", "ACT/365F", "ACT/ACT")


def leap(y):
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def month_len(y, m):
    return 29 if m == 2 and leap(y) else MONTH_LEN[m - 1]


def daynum(y, m, d):
    """Days since 0001-01-01, plus 1."""
    p = y - 1
    return 365 * p + p // 4 - p // 100 + p // 400 + sum(month_len(y, k) for k in range(1, m)) + d


for _y in range(1, 10000):
    _n = daynum(_y, 1, 1)
    for _m in range(1, 13):
        assert _n == datetime.date(_y, _m, 1).toordinal()
        _n += month_len(_y, _m)
    assert _n - 1 == daynum(_y, 12, 31) == datetime.date(_y, 12, 31).toordinal()


def ymd(s):
    return int(s[:4]), int(s[5:7]), int(s[8:])


def dn(s):
    y, m, d = ymd(s)
    n = daynum(y, m, d)
    assert n == datetime.date(y, m, d).toordinal()
    return n


def iso(n):
    s = datetime.date.fromordinal(n).isoformat()
    assert dn(s) == n
    return s


def feb_end(y, m, d):
    return m == 2 and d == month_len(y, 2)


def day_count(a, b, conv):
    y1, m1, d1 = ymd(a)
    y2, m2, d2 = ymd(b)
    if conv.startswith("ACT"):
        return dn(b) - dn(a)
    if conv == "30/360":
        if d1 == 31:
            d1 = 30
        if d2 == 31 and d1 == 30:
            d2 = 30
    elif conv == "30E/360":
        d1, d2 = min(d1, 30), min(d2, 30)
    else:
        assert conv == "30/360 US"
        start_feb = feb_end(y1, m1, d1)
        if start_feb and feb_end(y2, m2, d2):
            d2 = 30
        if start_feb:
            d1 = 30
        if d2 == 31 and d1 >= 30:
            d2 = 30
        if d1 == 31:
            d1 = 30
    return 360 * (y2 - y1) + 30 * (m2 - m1) + (d2 - d1)


def year_fraction(a, b, conv):
    if conv == "ACT/ACT":
        ya, yb = ymd(a)[0], ymd(b)[0]
        s, e, tot = dn(a), dn(b), {True: 0, False: 0}
        for y in range(ya, yb + 1):
            y0 = daynum(y, 1, 1)
            y1 = y0 + (366 if leap(y) else 365)
            tot[leap(y)] += max(0, min(e, y1) - max(s, y0))
        assert tot[True] + tot[False] == e - s
        return Fr(tot[True], 366) + Fr(tot[False], 365)
    return Fr(day_count(a, b, conv), 365 if conv == "ACT/365F" else 360)


# --- fin.day_count -----------------------------------------------------------------------------------
# ISDA's own comparison sheet for the 2006 Definitions: (start, end, 30/360, 30E/360).
ISDA_30 = [
    ("2007-01-15", "2007-01-30", 15, 15), ("2007-01-15", "2007-02-15", 30, 30),
    ("2007-01-15", "2007-07-15", 180, 180), ("2007-09-30", "2008-03-31", 180, 180),
    ("2007-09-30", "2007-10-31", 30, 30), ("2007-09-30", "2008-09-30", 360, 360),
    ("2007-01-15", "2007-01-31", 16, 15), ("2007-01-31", "2007-02-28", 28, 28),
    ("2007-02-28", "2007-03-31", 33, 32), ("2006-08-31", "2007-02-28", 178, 178),
    ("2007-02-28", "2007-08-31", 183, 182), ("2007-02-14", "2007-02-28", 14, 14),
    ("2007-02-26", "2008-02-29", 363, 363), ("2008-02-29", "2009-02-28", 359, 359),
    ("2008-02-29", "2008-03-30", 31, 31), ("2008-02-29", "2008-03-31", 32, 31),
    ("2007-02-28", "2007-03-05", 7, 7), ("2007-10-31", "2007-11-28", 28, 28),
    ("2007-08-31", "2008-02-29", 179, 179), ("2008-02-29", "2008-08-31", 182, 181),
    ("2008-08-31", "2009-02-28", 178, 178), ("2009-02-28", "2009-08-31", 183, 182),
]
for _a, _b, _bond, _euro in ISDA_30:
    assert day_count(_a, _b, "30/360") == _bond and day_count(_a, _b, "30E/360") == _euro
    add("fin.day_count", [_a, _b, "30/360"], _bond)
    add("fin.day_count", [_a, _b, "30E/360"], _euro)
    add("fin.day_count", [_a, _b, "30/360 US"], day_count(_a, _b, "30/360 US"))
assert day_count("2007-02-28", "2007-08-31", "30/360 US") == 180        # end-of-month February coupon
assert day_count("2008-02-29", "2009-02-28", "30/360 US") == 360
assert day_count("2007-02-28", "2007-03-31", "30/360 US") == 30

EDGE = [
    ("2023-01-30", "2023-01-31"), ("2023-01-29", "2023-01-31"), ("2023-01-31", "2023-01-31"),
    ("2023-01-31", "2023-03-31"), ("2023-03-31", "2023-04-30"), ("2023-04-30", "2023-05-31"),
    ("2024-02-28", "2024-02-29"), ("2024-02-28", "2024-03-31"), ("2023-02-28", "2023-02-28"),
    ("2024-02-29", "2028-02-29"), ("2023-02-28", "2024-02-28"), ("2023-02-28", "2024-02-29"),
    ("1900-02-28", "1900-03-01"), ("2000-02-28", "2000-03-01"), ("2100-02-28", "2100-03-31"),
    ("1900-02-28", "2000-02-29"), ("2000-02-29", "2100-02-28"), ("2023-12-31", "2024-12-31"),
    ("0001-01-01", "9999-12-31"), ("0001-01-31", "0001-02-28"), ("9999-02-28", "9999-12-31"),
    ("0004-02-29", "0100-02-28"),
]
for _i, (_a, _b) in enumerate(EDGE):
    for _c in ("30/360", "30/360 US", "30E/360", CONVS[3 + _i % 3]):
        add("fin.day_count", [_a, _b, _c], day_count(_a, _b, _c))
assert day_count("0001-01-01", "9999-12-31", "ACT/360") == 3652058
for _c in CONVS:
    add("fin.day_count", ["2024-07-04", "2024-07-04", _c], 0)

# --- fin.year_fraction -------------------------------------------------------------------------------
# ISDA paper "EMU and market conventions: recent developments" (1998), ISDA column: its day splits, and decimals.
ISDA_ACT = [
    ("2003-11-01", "2004-05-01", Fr(61, 365) + Fr(121, 366), 0.497724380567),
    ("1999-02-01", "1999-07-01", Fr(150, 365), 0.410958904110),
    ("1999-07-01", "2000-07-01", Fr(184, 365) + Fr(182, 366), 1.001377348600),
    ("2002-08-15", "2003-07-15", Fr(334, 365), 0.915068493151),
    ("2003-07-15", "2004-01-15", Fr(170, 365) + Fr(14, 366), 0.504004790778),
    ("1999-07-30", "2000-01-30", Fr(155, 365) + Fr(29, 366), 0.503892506924),
    ("2000-01-30", "2000-06-30", Fr(152, 366), 0.415300546448),
    ("1999-11-30", "2000-04-30", Fr(32, 365) + Fr(120, 366), 0.415540085336),
]
for _a, _b, _q, _f in ISDA_ACT:
    assert year_fraction(_a, _b, "ACT/ACT") == _q and abs(float(_q) - _f) < 1e-11
    direct("fin.year_fraction", [_a, _b, "ACT/ACT"], _q)

for _a, _b in [("2023-12-31", "2024-01-01"), ("2024-12-31", "2025-01-01"), ("2024-01-01", "2025-01-01"),
               ("2023-01-01", "2024-01-01"), ("2020-06-15", "2030-06-15"), ("1900-01-01", "1901-01-01"),
               ("2000-01-01", "2001-01-01"), ("2100-01-01", "2101-01-01"), ("1899-12-31", "1900-03-01"),
               ("1999-12-31", "2000-03-01"), ("2099-12-31", "2100-03-01"), ("0001-01-01", "9999-12-31"),
               ("0001-01-01", "0001-12-31"), ("9998-07-01", "9999-12-31"), ("2024-02-29", "2024-02-29"),
               ("1600-02-29", "2000-02-29"), ("0003-12-31", "0005-01-01")]:
    direct("fin.year_fraction", [_a, _b, "ACT/ACT"], year_fraction(_a, _b, "ACT/ACT"))
assert year_fraction("2024-01-01", "2025-01-01", "ACT/ACT") == 1
for _a, _b in [("2023-01-01", "2023-07-01"), ("2024-01-01", "2025-01-01"), ("2007-02-28", "2007-08-31"),
               ("2024-02-29", "2025-02-28"), ("0001-01-01", "9999-12-31"), ("2023-01-31", "2023-02-01")]:
    for _c in CONVS[:5]:
        direct("fin.year_fraction", [_a, _b, _c], year_fraction(_a, _b, _c))

_rng = random.Random(21801)


def random_date(rng, lo="1850-01-01", hi="2150-12-31"):
    """Random date, month ends three times in five."""
    n = rng.randint(dn(lo), dn(hi))
    if rng.random() < 0.6:
        y, m, _ = ymd(iso(n))
        return f"{y:04d}-{m:02d}-{month_len(y, m):02d}"
    return iso(n)


def random_pair(rng, **kw):
    a, b = random_date(rng, **kw), random_date(rng, **kw)
    return (a, b) if dn(a) <= dn(b) else (b, a)


for _i in range(24):
    _a, _b = random_pair(_rng)
    add("fin.day_count", [_a, _b, CONVS[_i % 6]], day_count(_a, _b, CONVS[_i % 6]))
for _i in range(24):
    _a, _b = random_pair(_rng, **({} if _i % 3 else {"lo": "0001-01-01", "hi": "9999-12-31"}))
    _c = "ACT/ACT" if _i % 2 else CONVS[_i // 2 % 5]
    direct("fin.year_fraction", [_a, _b, _c], year_fraction(_a, _b, _c))

# --- fin.accrued_interest ----------------------------------------------------------------------------


def accrued(face, coupon, a, b, conv):
    return Fr(face) * Fr(coupon) / 100 * year_fraction(a, b, conv)


assert accrued(1000, 6, "2024-01-15", "2024-04-15", "30/360") == 15      # a quarter of 60
for _args in [
        [1000, 6, "2024-01-15", "2024-04-15", "30/360"], [1000, 0, "2024-01-15", "2024-04-15", "ACT/ACT"],
        [1000, 5, "2024-01-15", "2024-01-15", "ACT/360"], [0, 5, "2024-01-15", "2024-05-15", "ACT/360"],
        [1e300, 5, "2023-11-01", "2024-05-01", "ACT/ACT"], [1e-300, 5, "2023-11-01", "2024-05-01", "ACT/ACT"],
        [1e300, 100, "2023-01-01", "2024-01-01", "ACT/365F"], [100, 1e-12, "2023-01-31", "2023-02-28", "30/360 US"],
        [1e6, 4.125, "2023-02-28", "2023-08-31", "30/360 US"], [1e6, 4.125, "2023-02-28", "2023-08-31", "30/360"],
        [1e6, 4.125, "2023-02-28", "2023-08-31", "30E/360"], [100, 2.875, "2023-08-15", "2024-02-14", "ACT/ACT"],
        [100, 0.1, "0001-01-01", "9999-12-31", "ACT/ACT"], [1000, 1000, "2000-02-29", "2100-02-28", "ACT/360"]]:
    direct("fin.accrued_interest", _args, accrued(*_args))
for _i in range(20):
    _a, _b = random_pair(_rng, lo="2015-01-01", hi="2026-12-31")
    _args = [round(_rng.uniform(1, 1e6), 2), round(_rng.uniform(0, 15), 3), _a, _b, CONVS[_i % 6]]
    direct("fin.accrued_interest", _args, accrued(*_args))

# ==========================================================================
# Dated cash flows
# ==========================================================================


def offsets(dates):
    d0 = dn(dates[0])
    out = [dn(s) - d0 for s in dates]
    assert min(out) >= 0
    return out


def grouped(flows, dates):
    """[(days, exact sum of the flows on that day)] in date order, zero sums dropped."""
    acc = {}
    for c, d in zip(flows, offsets(dates), strict=True):
        acc[d] = acc.get(d, 0) + Fr(c)
    return sorted((d, c) for d, c in acc.items() if c != 0)


def xnpv_ref(rate, flows, dates):
    """(sum, sum of absolute terms)"""
    g = 1 + R(rate)
    tot = size = mp(0)
    powers = {}
    for c, d in zip(flows, offsets(dates), strict=True):
        if d not in powers:
            powers[d] = g ** (-mp(d) / 365)
        t = M(c) * powers[d]
        tot += t
        size += abs(t)
    return (mp(0) if abs(tot) < mp(10) ** -45 * size else tot), size       # exact zero, not 1e-58


def case_xnpv(rate, flows, dates):
    v, size = xnpv_ref(rate, flows, dates)
    w = float(v)
    assert math.isfinite(w) and math.isfinite(float(size))
    add("fin.xnpv", [rate, flows, dates], w, max(DIRECT * abs(w), 1e-14 * float(size)))
    return w


XL_FLOWS = [-10000, 2750, 4250, 3250, 2750]          # the example of the Excel XNPV / XIRR help pages
XL_DATES = ["2008-01-01", "2008-03-01", "2008-10-30", "2009-02-15", "2009-04-01"]
assert abs(case_xnpv(9, XL_FLOWS, XL_DATES) - 2086.647602) < 1e-6
case_xnpv(9, [XL_FLOWS[i] for i in (0, 4, 2, 1, 3)], [XL_DATES[i] for i in (0, 4, 2, 1, 3)])     # unsorted
assert case_xnpv(10, [-100, 110], ["2021-01-01", "2022-01-01"]) == 0.0
for _args in [
        (5, [100], ["2024-02-29"]), (5, [100, 200, -50], ["2024-02-29"] * 3), (0, [1, 2, 3.5], ["2020-01-01", "2021-01-01", "2020-06-01"]),
        (5, [0, 0], ["2020-01-01", "2021-01-01"]), (5, [100, 100, 100, 100], ["2020-01-01", "2020-07-01", "2020-07-01", "2020-01-01"]),
        (7.25, [-1000, 300, 300, 300, 300], ["2020-01-31", "2023-01-31", "2021-01-31", "2022-01-31", "2021-01-31"]),
        (1e-12, [100, 100, 100], ["2020-01-01", "2030-01-01", "2060-01-01"]),
        (-1e-12, [100, 100], ["2020-01-01", "2060-01-01"]), (-50, [100, 100, 100], ["2020-01-01", "2021-01-01", "2022-06-30"]),
        (-99, [1, 1], ["2020-01-01", "2024-01-01"]), (-99.9, [1, 2, 3], ["2020-01-01", "2021-01-01", "2023-12-31"]),
        (1000, [5, 5, 5], ["2020-01-01", "2020-01-02", "2025-01-01"]), (1e6, [1, 1], ["2020-01-01", "2020-01-31"]),
        (5, [1, 1e200], ["0001-01-01", "9999-12-31"]), (0.01, [0, 1], ["0001-01-01", "9999-12-31"]),
        (-3, [0, 1], ["1000-01-01", "9999-12-31"]), (8, [1e300, -2e300, 3e300], ["2020-01-01", "2021-05-05", "2022-12-31"]),
        (8, [1e-300, -2e-300, 3e-300], ["2020-01-01", "2021-05-05", "2022-12-31"]),
        (8, [1e300, 1e-300, 1], ["2020-01-01", "2021-05-05", "2022-12-31"]), (4, [-1, 1.5], ["1900-02-28", "1900-03-01"]),
        (12, [-500, 250.5, 400.25], ["2000-02-29", "2100-02-28", "2004-02-29"])]:
    case_xnpv(*_args)
case_xnpv(5, [1] * 80000, ["2020-01-01", "2021-01-01", "2022-01-01", "2020-07-01"] * 20000)      # a request holds at most 200,000 values
for _i in range(18):
    _n = _rng.randint(2, 14)
    _d0 = _rng.randint(dn("1950-01-01"), dn("2030-01-01"))
    _dates = [iso(_d0)] + [iso(_d0 + _rng.randint(0, 9000)) for _ in range(_n - 1)]
    case_xnpv(round(_rng.uniform(-30, 60), 3), [round(_rng.uniform(-2000, 5000), 2) for _ in range(_n)], _dates)

# --- fin.xirr ----------------------------------------------------------------------------------------
LO, HI = -99.9, 1000.0
Z_LO, Z_HI = math.log(0.001), math.log(11.0)


def _shape(g):
    """Exponents in years and coefficients scaled to at most 1 in size, as doubles and as mpf."""
    big = max(abs(c) for _, c in g)
    exact = [(mp(d) / 365, M(c / big)) for d, c in g]
    return [(float(t), float(c)) for t, c in exact], exact


def _value(fl, z):
    """sum c e^(-z t) divided by its largest term's exponential (sign and zeros unchanged)."""
    top = max(-z * t for t, _ in fl)
    return math.fsum(c * math.exp(-z * t - top) for t, c in fl)


def _polish(fl, exact, a, b):
    fa = _value(fl, a)
    for _ in range(80):
        m = (a + b) / 2
        fm = _value(fl, m)
        if (fm > 0) == (fa > 0):
            a = m
        else:
            b = m
    z = start = mp((a + b) / 2)
    for _ in range(8):
        e = [(t, c * mpmath.exp(-z * t)) for t, c in exact]
        step = mpmath.fsum(x for _, x in e) / mpmath.fsum(t * x for t, x in e)
        z += step
        if abs(step) < mp(10) ** -52:
            break
    e = [(t, c * mpmath.exp(-z * t)) for t, c in exact]
    size = mpmath.fsum(abs(x) for _, x in e)
    assert abs(z - start) < 1e-6 and abs(mpmath.fsum(x for _, x in e)) < mp(10) ** -45 * size
    # change of the rate (percent) that rounding of each term to a few ulps can cause
    noise = 2.0 ** -52 * sum(abs(x) * (4 + abs(z * t)) for t, x in e) / abs(mpmath.fsum(t * x for t, x in e))
    return 100 * mpmath.expm1(z), float(100 * mpmath.exp(z) * noise)


def xirr_roots(flows, dates):
    """All rates in the search range where the sum is 0: [(percent, rounding noise)]."""
    g = grouped(flows, dates)
    changes = sum((x[1] > 0) != (y[1] > 0) for x, y in zip(g, g[1:]))
    if changes == 0:                      # Descartes: no root at all
        return []
    fl, exact = _shape(g)
    if changes == 1:                      # exactly one root on (-100 %, infinity)
        return [_polish(fl, exact, Z_LO, Z_HI)] if (_value(fl, Z_LO) > 0) != (_value(fl, Z_HI) > 0) else []
    n = 6000
    zs = [Z_LO + (Z_HI - Z_LO) * i / n for i in range(n + 1)]
    vs = [_value(fl, z) for z in zs]
    for i in range(1, n):                 # no (near) double root hiding between grid points
        if (vs[i - 1] > 0) == (vs[i] > 0) == (vs[i + 1] > 0):
            assert not (abs(vs[i]) < min(abs(vs[i - 1]), abs(vs[i + 1])) and abs(vs[i]) < 1e-6), (flows, zs[i])
    out = [_polish(fl, exact, zs[i], zs[i + 1]) for i in range(n) if (vs[i] > 0) != (vs[i + 1] > 0)]
    assert len(out) <= changes
    return out


def case_xirr(flows, dates, quiet=False):
    """Adds the case when the contract fixes the answer; the chosen root or None."""
    found = xirr_roots(flows, dates)
    rates = sorted(r for r, _ in found)
    ok = bool(found) and all(LO + 0.01 < r < HI - 0.1 for r in rates)
    for a, b in zip(rates, rates[1:]):
        ok = ok and b - a > (1.0001 if -5 <= a and b <= 5 else 5.0001)
    if ok:
        order = sorted(found, key=lambda x: abs(x[0] - 10))
        ok = len(order) == 1 or abs(order[1][0] - 10) - abs(order[0][0] - 10) > 0.01
        r, noise = order[0]
        w = float(r) if abs(r) > mp(10) ** -35 else 0.0
        tol = SOLVED * max(1.0, abs(w))
        ok = ok and noise < tol / 4
    if not ok:
        assert quiet, (flows, dates, [(float(r), e) for r, e in found])
        return None
    add("fin.xirr", [flows, dates], w, tol)
    return w


def yearly(n, start="2021-01-01", step=365):
    return [iso(dn(start) + step * k) for k in range(n)]


assert abs(case_xirr(XL_FLOWS, XL_DATES) - 37.3362535) < 1e-6
case_xirr([XL_FLOWS[i] for i in (0, 4, 2, 1, 3)], [XL_DATES[i] for i in (0, 4, 2, 1, 3)])
assert case_xirr([-100, 110], yearly(2)) == 10.0
for _fl, _dt in [
        ([-1000, 1210], yearly(3)[::2]), ([1000, -1210], yearly(3)[::2]), ([-100, 50], yearly(2)), ([-100, 100], yearly(2)),
        ([-100, 1], yearly(2)), ([-1000, 2], yearly(2)), ([-100, 1090], yearly(2)), ([-100, 100.5], ["2024-02-28", "2024-02-29"]),
        ([-100, 99], ["2024-02-28", "2024-03-01"]), ([-100, 100.000000001], yearly(2)), ([-100, 99.999999999], yearly(2)),
        ([-100, 100.0000001], yearly(31)[::30]), ([-1000, 5, 5, 5, 1005], yearly(5)), ([-1000, 50, 50, 50, 1050], yearly(5)),
        ([-123400, 36200, 54800, 48100], yearly(4)), ([-2500, 1000, 1500, 1000, -200, 0], yearly(6)[:5] + ["2026-12-31"]),
        ([-1000, 100, -500, 1700, 50], ["2020-01-31", "2020-02-29", "2020-08-31", "2022-08-31", "2020-02-29"]),
        ([-500, -500, 1200], ["2020-01-01", "2020-01-01", "2021-07-01"]), ([0, -100, 121], yearly(3)),
        ([-1e300, 4e299, 4e299, 4e299], yearly(4)), ([-1e-300, 4e-301, 4e-301, 4e-301], yearly(4)),
        ([1e300, -5e299, -4e299], yearly(3)), ([-1, 1e9], yearly(41)[::20][:1] + yearly(41)[::20][2:]),
        ([-1, 400], ["1820-01-01", "2020-01-01"]), ([-1, 1e30], ["1000-01-01", "2020-06-30"]),
        ([-1, 1e-30], ["1000-01-01", "2020-06-30"]), ([-1000] + [10] * 40, yearly(41)),
        ([-1] + [0.03] * 299 + [1.03], [iso(dn("1700-02-28") + 365 * k) for k in range(301)]),
        ([-100, 60, 60], ["0001-01-01", "0002-01-01", "0003-01-01"]), ([-100, 104], ["9998-06-30", "9999-12-31"])]:
    case_xirr(_fl, _dt)
# a 30-year monthly mortgage seen from the lender (5 % nominal annual rate, first of each month)
_pay = 536.82
case_xirr([-100000] + [_pay] * 360, [f"{2000 + (k // 12):04d}-{k % 12 + 1:02d}-01" for k in range(361)])


def from_roots(*pcts):
    """Yearly flows whose sum vanishes exactly at these whole percent rates: product of (100 u - (100 + p))."""
    poly = [1]
    for p in pcts:
        new = [0] * (len(poly) + 1)
        for i, c in enumerate(poly):
            new[i] += 100 * c
            new[i + 1] -= (100 + p) * c
        poly = new
    assert all(abs(c) < 2 ** 53 for c in poly)
    return poly


for _roots, _want in [((10, 50), 10), ((20, 100), 20), ((-20, 45), -20), ((-30, 45), 45), ((25, 400), 25), ((-50, 300), -50),
                      ((-3, 2), 2), ((-2, 0), 0), ((1, 3), 3), ((-4, 4), 4), ((13, 20), 13), ((0, 6), 6), ((-90, 900), -90),
                      ((0, 100, 200), 0), ((-40, 5, 80), 5), ((12, 30, 60), 12), ((-25, 38, 700), 38), ((40, 60, 150), 40)]:
    _w = case_xirr(from_roots(*_roots), yearly(len(_roots) + 1))
    assert abs(_w - _want) < 1e-9
    if len(_roots) == 2 and _want > 5:      # the same with the sign turned and the dates out of order
        _f, _d = [-c for c in from_roots(*_roots)], yearly(3, "2001-03-01")
        case_xirr([_f[0], _f[2], _f[1]], [_d[0], _d[2], _d[1]])
_k = 0
while _k < 24:
    _n = _rng.randint(2, 12)
    _d0 = _rng.randint(dn("1950-01-01"), dn("2030-01-01"))
    _dates = [iso(_d0)] + [iso(_d0 + _rng.randint(20, 5500)) for _ in range(_n - 1)]
    _flows = [-round(_rng.uniform(500, 9000), 2)] + [round(_rng.uniform(-300, 3000), 2) for _ in range(_n - 1)]
    _k += case_xirr(_flows, _dates, quiet=True) is not None

# ==========================================================================
# Sums over equal periods
# ==========================================================================


def sums(v, n):
    """sum over t = 1..n of v^t, t v^t, t^2 v^t (n whole)."""
    if n <= 400:
        p, s0, s1, s2 = mp(1), mp(0), mp(0), mp(0)
        for t in range(1, n + 1):
            p *= v
            s0 += p
            s1 += t * p
            s2 += t * t * p
        return s0, s1, s2, p
    return sums_doubling(v, n)


def sums_doubling(v, n):
    m, s = 0, (mp(0), mp(0), mp(0), mp(1))
    for bit in bin(n)[2:]:
        for k, b in ((m, s), (1, (v, v, v, v))) if bit == "1" else ((m, s),):
            a0, a1, a2, p = s
            s = (a0 + p * b[0], a1 + p * (m * b[0] + b[1]), a2 + p * (m * m * b[0] + 2 * m * b[1] + b[2]), p * b[3])
            m += k
    assert m == n
    return s


for _v in (mp(1), mp("0.97"), mp("1.2"), 1 - mp(10) ** -14):
    for _n in (1, 2, 7, 64, 333, 400):
        assert all(abs(x / y - 1) < mp(10) ** -50 for x, y in zip(sums(_v, _n), sums_doubling(_v, _n)))

# --- annuities due -----------------------------------------------------------------------------------


def annuity_due(payment, rate, n):
    """(pv, fv)"""
    r, p, k = R(rate), M(payment), M(n)
    if r == 0:
        return p * k, p * k
    x = k * mpmath.log1p(r)
    pv = p * -mpmath.expm1(-x) / r * (1 + r)
    fv = p * mpmath.expm1(x) / r * (1 + r)
    if k == int(k) and k > 0 and p != 0:      # the payments themselves, start of each period
        k = int(k)
        assert abs(pv / (p * (1 + r) * sums(1 / (1 + r), k)[0]) - 1) < mp(10) ** -40
        assert abs(fv / (p * sums(1 + r, k)[0]) - 1) < mp(10) ** -40
    return pv, fv


BOTH = [(100, 5, 10), (100, 0, 10), (100, 0, 2.5), (100, 5, 0), (100, 5, 1), (100, -5, 10), (1000, 0.5, 360), (100, 5, 2.5),
        (100, 5, 0.001), (-250, 8, 20), (0, 5, 10), (100, 200, 3), (100, 1e-12, 12), (100, -1e-12, 12), (100, 1e-12, 5000),
        (100, 1e-9, 0.5), (100, 1e-300, 7), (100, 1e-6, 1000000), (1, 0.0001, 1000000), (100, -0.001, 5000), (100, 0.01, 3650),
        (100, -50, 10), (100, -99, 5), (100, -99.9, 7), (100, -99.9999, 3), (1e300, 5, 10), (1e-300, 5, 10),
        (1e300, 1e-12, 100), (3.25, 0.417, 119.75),
        (100, 0, 1000001), (100, 1e-6, 5000000.5), (1, 1e-7, 1000000000)]          # annuities have no limit on periods
for _p, _r, _n in BOTH:
    _pv, _fv = annuity_due(_p, _r, _n)
    direct("fin.annuity_due_pv", [_p, _r, _n], _pv)
    direct("fin.annuity_due_fv", [_p, _r, _n], _fv)
assert abs(annuity_due(100, 5, 10)[0] - mp("810.78")) < 0.01 and abs(annuity_due(100, 5, 10)[1] - mp("1320.68")) < 0.01
for _p, _r, _n in [(100, 5, 5000), (100, 12, 1000000), (100, 1e6, 100), (100, -0.05, 1000000)]:
    direct("fin.annuity_due_pv", [_p, _r, _n], annuity_due(_p, _r, _n)[0])
for _p, _r, _n in [(1, 0.07, 1000000), (100, -1, 1000000), (100, -80, 5000), (1e-300, 100, 1000)]:
    direct("fin.annuity_due_fv", [_p, _r, _n], annuity_due(_p, _r, _n)[1])
for _i in range(12):
    _args = [round(_rng.uniform(-500, 2000), 2), round(_rng.uniform(-8, 20), 4),
             _rng.randint(1, 480) if _i % 3 else round(_rng.uniform(0, 100), 3)]
    direct(("fin.annuity_due_pv", "fin.annuity_due_fv")[_i % 2], _args, annuity_due(*_args)[_i % 2])

# --- bonds -------------------------------------------------------------------------------------------


def bond(face, coupon, y, n):
    """(price, macaulay, convexity) for a market rate y (a fraction, mpf)."""
    v = 1 / (1 + y)
    s0, s1, s2, vn = sums(v, n)
    f, c = M(face), M(face) * R(coupon)
    price = c * s0 + f * vn
    return price, (c * s1 + f * n * vn) / price, (c * (s2 + s1) + f * n * (n + 1) * vn) * v * v / price


def ytm_ref(price, face, coupon, n):
    """Newton on ln price as a function of z = ln(1 + y): convex and decreasing, slope -macaulay."""
    target, z = mpmath.log(M(price)), mp(0)
    for _ in range(400):
        p, mac, _ = bond(face, coupon, mpmath.expm1(z), n)
        step = (mpmath.log(p) - target) / mac
        z += step
        if abs(step) < mp(10) ** -50:
            break
    y = mpmath.expm1(z)
    assert abs(bond(face, coupon, y, n)[0] / M(price) - 1) < mp(10) ** -40 * n
    return 100 * y


def case_ytm(price, face, coupon, n):
    y = ytm_ref(price, face, coupon, int(n))
    assert -99.999 < y < 9e5, (price, face, coupon, n, y)
    w = float(y) if abs(y) > mp(10) ** -35 else 0.0
    add("fin.bond_ytm", [price, face, coupon, n], w, SOLVED * max(1.0, abs(w)))
    return w


for _args, _want in [((1000, 1000, 5, 10), 5), ((1000, 1000, 5, 1), 5), ((1000, 1000, 0, 7), 0), ((1500, 1000, 5, 10), 0),
                     ((100, 121, 0, 2), 10), ((100, 100, 0.25, 360), 0.25), ((1000, 1000, 200, 5), 200),
                     ((1000, 1000, 3.5, 1000000), 3.5), ((105, 100, 5, 1), 0), ((210, 100, 5, 1), -50),
                     ((1e300, 1e300, 4, 30), 4), ((1e-300, 1e-300, 4, 30), 4)]:
    assert abs(case_ytm(*_args) - _want) < 1e-12
for _args in [
        (950, 1000, 5, 10), (1050, 1000, 5, 10), (900, 1000, 0, 10), (1100, 1000, 0, 10), (500, 1000, 0, 1), (1600, 1000, 5, 10),
        (3000, 1000, 5, 10), (1e6, 1000, 5, 10), (1, 1000, 5, 10), (0.5, 1000, 0, 360), (980, 1000, 0.4, 360), (2440.5, 1000, 0.4, 360),
        (2439.5, 1000, 0.4, 360), (5000, 1000, 0.4, 360), (1000.0000000001, 1000, 0, 1), (1000.0000000001, 1000, 0, 10),
        (999.9999999999, 1000, 0, 10), (1500.0000001, 1000, 5, 10), (1499.9999999, 1000, 5, 10), (1000.0001, 1000, 1e-6, 100),
        (1000, 1000, 1e-12, 50), (100, 1000, 1000, 3), (1, 1000, 300, 4), (0.2, 1000, 0, 1), (100000, 100, 0, 1), (500000, 100, 5, 1),
        (87.5, 100, 2.125, 5000), (400, 100, 2.125, 5000), (101, 100, 0.001, 5000), (1e-3, 100, 0, 5000), (1e30, 100, 0, 5000),
        (60, 100, 0.01, 1000000), (1e250, 100, 1, 1000000), (9.2e299, 1e300, 4, 30), (1.1e-300, 1e-300, 4, 30), (1e300, 1e150, 0, 1000),
        (1e-150, 1e150, 0, 1000), (95.25, 100, 5, 10.0)]:
    case_ytm(*_args)
for _i in range(20):
    _face, _c, _n = _rng.choice([100, 1000, 5000]), round(_rng.uniform(0, 12), 3), _rng.choice([1, 2, 5, 17, 40, 120, 360, 2000])
    _y = _rng.uniform(-2, 15) if _i % 4 else _rng.uniform(-1, 1) * 10.0 ** -_rng.randint(3, 11)
    case_ytm(float(bond(_face, _c, R(_y), _n)[0]), _face, _c, _n)

DUR = [(1000, 5, 5, 10), (1000, 5, 0, 10), (1000, 0, 5, 10), (1000, 0, 0, 10), (1000, 5, 6, 1), (1000, 8, 10, 3), (100, 4, 2.5, 60),
       (1000, 5, -2, 20), (1000, 5, -50, 10), (1000, 5, 100, 10), (1000, 50, 900, 5), (1000, 5, -99, 4), (1000, 5, -99.9, 5),
       (1000, 5, 1e-12, 30), (1000, 5, -1e-12, 30), (1000, 5, 1e-9, 3000), (1000, 5, 1e-5, 3000), (1000, 0.4, 0.5, 360),
       (1000, 3, 0, 5000), (1000, 3, 4, 5000), (1000, 0.02, -0.03, 5000), (1000, 1, 1e-3, 1000000), (1000, 0.001, 0, 1000000),
       (1000, 2, 5, 1000000), (1e300, 5, 6, 20), (1e-300, 5, 6, 20), (1e300, 1e-12, 1e-12, 40), (1000, 1e6, 7, 12),
       (1000, 5, 5, 10.0)]
for _i in range(9):
    DUR.append((_rng.choice([1, 100, 1000]), round(_rng.uniform(0, 12), 3), round(_rng.uniform(-3, 18), 4), _rng.choice([2, 9, 24, 80, 360])))
assert abs(bond(1000, 8, R(10), 3)[1] - mp("2.7774")) < 1e-3
assert abs(bond(1000, 0, R(5), 10)[1] - 10) < mp(10) ** -50
for _i, _args in enumerate(DUR):
    _pr, _mac, _cx = bond(*_args[:2], R(_args[2]), int(_args[3]))
    _mod = _mac / (1 + R(_args[2]))
    assert 1e-306 < _pr < 1e308
    if 0.5 < _mod / _mac < 2:
        add("fin.bond_duration", list(_args), {"macaulay": float(_mac), "modified": float(_mod)}, DIRECT * float(min(_mac, _mod)))
    else:
        add("fin.bond_duration", list(_args), {"macaulay": float(_mac)}, DIRECT * float(_mac))
        add("fin.bond_duration", list(_args), {"modified": float(_mod)}, DIRECT * float(_mod))
    if _i % 2 == 0 or _pr > 1e100 or _pr < 1e-100:
        add("fin.bond_duration", list(_args), {"price": float(_pr)}, DIRECT * float(_pr))
    direct("fin.bond_convexity", list(_args), _cx)
# the price itself leaves the double range, the convexity does not (its result is what must be in range)
for _args in [(1000, 5, -50, 2000), (1000, 0, 100, 2000), (1000, 5, -1, 1000000)]:
    direct("fin.bond_convexity", list(_args), bond(*_args[:2], R(_args[2]), _args[3])[2])

# ==========================================================================
# ERRORS
# ==========================================================================
D1, D2 = "2023-01-15", "2024-01-15"
GOOD = {
    "fin.day_count": [D1, D2, "30/360"],
    "fin.year_fraction": [D1, D2, "ACT/ACT"],
    "fin.xnpv": [5, [-100, 110], [D1, D2]],
    "fin.xirr": [[-100, 110], [D1, D2]],
    "fin.annuity_due_pv": [100, 5, 10],
    "fin.annuity_due_fv": [100, 5, 10],
    "fin.accrued_interest": [1000, 5, D1, D2, "ACT/360"],
    "fin.bond_ytm": [950, 1000, 5, 10],
    "fin.bond_duration": [1000, 5, 6, 10],
    "fin.bond_convexity": [1000, 5, 6, 10],
}


def bad(op, pos, value, code):
    args = list(GOOD[op])
    args[pos] = value
    ERRORS.append((op, args, code))


_k = 0
for _op, _good in GOOD.items():
    ERRORS.append((_op, _good[:-1], "ARG"))
    ERRORS.append((_op, _good + [1], "ARG"))
    for _i, _v in enumerate(_good):         # a wrong type in every position, taken in turn from the possible ones
        _pool = [None, True, 5, ["x"]] if isinstance(_v, str) else [None, True, "5", 5] if isinstance(_v, list) else [None, True, "5", [5]]
        bad(_op, _i, _pool[_k % 4], "TYPE")
        _k += 1
ERRORS += [
    ("fin.day_count", [], "ARG"), ("fin.day_count", [20230115, D2, "30/360"], "TYPE"),
    ("fin.xnpv", [5, [-100, "110"], [D1, D2]], "TYPE"), ("fin.xnpv", [5, [-100, None], [D1, D2]], "TYPE"),
    ("fin.xnpv", [5, [-100, 110], [D1, 20240115]], "TYPE"), ("fin.xnpv", [5, [-100, 110], [None, D2]], "TYPE"),
    ("fin.xirr", [[-100, "110"], [D1, D2]], "TYPE"), ("fin.xirr", [[-100, 110], [D1, None]], "TYPE"),
]
for _s in ("2023-02-29", "2023-2-1", "1900-02-29", "2100-02-29", "2023-13-01", "2023-00-10", "2023-04-31", "2023-01-00", "2023-01-32",
           "0000-12-31", "2023/01/15", "20230115", "", " 2023-01-1", "2023-01-15 ", "-023-01-15", "+023-01-15",
           "\uff12\uff10\uff12\uff13-01-15"):
    bad("fin.day_count", 0, _s, "DATE")
bad("fin.day_count", 1, "2024-02-30", "DATE")
bad("fin.day_count", 1, "10000-01-01", "DATE")
bad("fin.year_fraction", 0, "2022-02-29", "DATE")
bad("fin.year_fraction", 1, "2024-06-31", "DATE")
bad("fin.accrued_interest", 2, "2023-02-29", "DATE")
bad("fin.accrued_interest", 3, "2024-1-15", "DATE")
bad("fin.xnpv", 2, [D1, "2024-02-30"], "DATE")
bad("fin.xnpv", 2, ["2023-1-15", D2], "DATE")
bad("fin.xirr", 1, [D1, "2025-02-29"], "DATE")
bad("fin.xirr", 1, ["15.01.2023", D2], "DATE")
for _s in ("act/360", "30/360us", "ACT/365", "ACT/360 ", "", "30/360 ISDA", "Actual/360"):
    bad("fin.day_count", 2, _s, "NAME")
bad("fin.year_fraction", 2, "Act/Act", "NAME")
bad("fin.year_fraction", 2, "30e/360", "NAME")
bad("fin.accrued_interest", 4, "ACT/366", "NAME")
bad("fin.accrued_interest", 4, "act/act", "NAME")
for _c in CONVS:
    ERRORS.append(("fin.day_count", ["2023-01-16", "2023-01-15", _c], "DOMAIN"))
for _c in ("30/360", "ACT/ACT"):
    ERRORS.append(("fin.day_count", ["2023-01-31", "2023-01-30", _c], "DOMAIN"))        # a count of 0 by formula, still in disorder
    ERRORS.append(("fin.year_fraction", ["2024-01-01", "2023-12-31", _c], "DOMAIN"))
    ERRORS.append(("fin.accrued_interest", [1000, 5, D2, D1, _c], "DOMAIN"))
_ONES = [1] * 100001
_SAME = [D1] * 100001
ERRORS += [
    ("fin.xnpv", [-100, [1, 2], [D1, D2]], "DOMAIN"), ("fin.xnpv", [-150, [1, 2], [D1, D2]], "DOMAIN"),
    ("fin.xnpv", [5, [1, 2], [D2, D1]], "DOMAIN"), ("fin.xnpv", [5, [1, 2, 3], [D1, D2, "2023-01-14"]], "DOMAIN"),
    ("fin.xnpv", [5, [1, 2, 3], [D1, D2]], "SHAPE"), ("fin.xnpv", [5, [1, 2], [D1, D2, D2]], "SHAPE"),
    ("fin.xnpv", [5, [], []], "EMPTY"), ("fin.xnpv", [5, _ONES, _SAME], "LIMIT"),
    ("fin.xnpv", [-99.9, [1, 1], ["0001-01-01", "9999-12-31"]], "NONFINITE"),
    ("fin.xnpv", [0, [1.5e308, 1.5e308], [D1, D2]], "NONFINITE"),
    ("fin.xirr", [[100], [D1]], "DOMAIN"), ("fin.xirr", [[0, 0], [D1, D2]], "DOMAIN"), ("fin.xirr", [[0, 0, 0.0], [D1, D1, D2]], "DOMAIN"),
    ("fin.xirr", [[-100, 110], [D2, D1]], "DOMAIN"), ("fin.xirr", [[-100, 60, 60], [D1, D2, "2022-12-31"]], "DOMAIN"),
    ("fin.xirr", [[-100, 60, 60], [D1, D2]], "SHAPE"), ("fin.xirr", [[-100, 60], [D1, D2, D2]], "SHAPE"),
    ("fin.xirr", [[-1] + _ONES[1:], _SAME[1:] + [D2]], "LIMIT"),
    ("fin.xirr", [[100, 110], [D1, D2]], "NO_CONVERGE"), ("fin.xirr", [[-100, -10], [D1, D2]], "NO_CONVERGE"),
    ("fin.xirr", [[-100, 110], [D1, D1]], "NO_CONVERGE"), ("fin.xirr", [[-100, 60, 40], [D1, D1, D1]], "NO_CONVERGE"),
    ("fin.xirr", [[-1, 100], [D1, D2]], "NO_CONVERGE"),              # 9900 %
    ("fin.xirr", [[-1000, 0.5], [D1, D2]], "NO_CONVERGE"),           # -99.95 %
    ("fin.xirr", [[100, -200, 150], yearly(3)], "NO_CONVERGE"),      # 100 u^2 - 200 u + 150 has no real root
    ("fin.xirr", [[-100, 0, 0], [D1, D2, D2]], "NO_CONVERGE"),
]
assert not xirr_roots([-1, 100], [D1, D2]) and not xirr_roots([-1000, 0.5], [D1, D2]) and not xirr_roots([100, -200, 150], yearly(3))
for _op in ("fin.annuity_due_pv", "fin.annuity_due_fv"):
    ERRORS += [(_op, [100, 5, -1], "DOMAIN"), (_op, [100, 0, -0.5], "DOMAIN"), (_op, [100, -100, 5], "DOMAIN"),
               (_op, [100, -120, 5], "DOMAIN")]
ERRORS += [
    ("fin.annuity_due_fv", [100, 100, 2000], "NONFINITE"), ("fin.annuity_due_fv", [1e300, 5, 1000], "NONFINITE"),
    ("fin.annuity_due_pv", [100, -50, 2000], "NONFINITE"), ("fin.annuity_due_pv", [1e308, 0, 10], "NONFINITE"),
    ("fin.accrued_interest", [1e308, 1e4, D1, D2, "ACT/360"], "NONFINITE"),
    ("fin.bond_duration", [1000, 5, -50, 2000], "NONFINITE"), ("fin.bond_duration", [1e308, 100, 0, 10], "NONFINITE"),
    ("fin.bond_ytm", [0, 1000, 5, 10], "DOMAIN"), ("fin.bond_ytm", [-950, 1000, 5, 10], "DOMAIN"),
    ("fin.bond_ytm", [950, 0, 5, 10], "DOMAIN"), ("fin.bond_ytm", [950, -1000, 5, 10], "DOMAIN"),
    ("fin.bond_ytm", [950, 1000, -0.1, 10], "DOMAIN"), ("fin.bond_ytm", [950, 1000, 5, 0], "DOMAIN"),
    ("fin.bond_ytm", [950, 1000, 5, -3], "DOMAIN"), ("fin.bond_ytm", [950, 1000, 5, 2.5], "DOMAIN"),
    ("fin.bond_ytm", [950, 1000, 5, 1000001], "LIMIT"),
    ("fin.bond_ytm", [1, 20000, 0, 1], "NO_CONVERGE"),               # 1,999,900 %
    ("fin.bond_ytm", [1e9, 100, 0, 1], "NO_CONVERGE"),               # -99.99999 %
    ("fin.bond_ytm", [1e-300, 1e300, 5, 1], "NO_CONVERGE"), ("fin.bond_ytm", [1e300, 1e-300, 5, 1], "NO_CONVERGE"),
]
for _op in ("fin.bond_duration", "fin.bond_convexity"):
    ERRORS += [(_op, [0, 5, 6, 10], "DOMAIN"), (_op, [-1000, 5, 6, 10], "DOMAIN"), (_op, [1000, -5, 6, 10], "DOMAIN"),
               (_op, [1000, 5, -100, 10], "DOMAIN"), (_op, [1000, 5, -101, 10], "DOMAIN"), (_op, [1000, 5, 6, 0], "DOMAIN"),
               (_op, [1000, 5, 6, 0.5], "DOMAIN"), (_op, [1000, 5, 6, 10.25], "DOMAIN"), (_op, [1000, 5, 6, 1000001], "LIMIT")]

# ==========================================================================
# PROPERTIES (fixed seeds)
# ==========================================================================


def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else ("ERR", v)


def _num(*xs):
    return all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in xs)


def _close(a, b, rel, a_tol=0.0):
    return _num(a, b) and abs(a - b) <= rel * max(abs(a), abs(b)) + a_tol


def _flows(rng):
    n = rng.randint(2, 15)
    d0 = rng.randint(dn("1960-01-01"), dn("2040-01-01"))
    dates = [iso(d0)] + [iso(d0 + rng.randint(30, 6000)) for _ in range(n - 1)]
    flows = [round(rng.uniform(50, 1500), 2) for _ in range(n)]
    flows[0] = -round(sum(flows[1:]) * rng.uniform(0.5, 1.3), 2)          # one sign change: one root
    return flows, dates


def prop_xnpv_at_xirr(run):
    """xnpv(xirr(flows)) is 0, up to the error the accuracy of xirr allows, relative to the sum of |terms|."""
    rng, out = random.Random(21811), []
    for _ in range(40):
        flows, dates = _flows(rng)
        r = _ok(run, "fin.xirr", [flows, dates])
        v = _ok(run, "fin.xnpv", [r, flows, dates]) if _num(r) else r
        if not _num(r, v):
            if xirr_roots(flows, dates):
                out.append(f"xirr / xnpv {flows} {dates}: {r} {v}")
            continue
        g, tol = 1 + r / 100, 0.0
        for c, d in zip(flows, offsets(dates)):
            t = d / 365
            tol += abs(c) * g ** -t * (1e-12 + 2e-12 * max(1.0, abs(r)) * t / g)
        if abs(v) > tol:
            out.append(f"xnpv at the xirr {r} of {flows} {dates} is {v}, allowed {tol}")
    return out


def prop_xirr_scale_and_order(run):
    """xirr does not change when all flows are multiplied by -1024, or when the later flows are reordered."""
    rng, out = random.Random(21812), []
    for _ in range(25):
        flows, dates = _flows(rng)
        r = _ok(run, "fin.xirr", [flows, dates])
        if not _num(r):
            continue                       # prop_xnpv_at_xirr and the cases judge that
        order = list(range(1, len(flows)))
        rng.shuffle(order)
        order = [0] + order
        for name, f, d in (("scaled", [-1024 * c for c in flows], dates),
                           ("reordered", [flows[i] for i in order], [dates[i] for i in order])):
            s = _ok(run, "fin.xirr", [f, d])
            if not _close(r, s, 2e-10, 2e-10):
                out.append(f"xirr {name} {flows} {dates}: {r} != {s}")
    return out


def prop_ytm_inverts_price(run):
    """bond_ytm(bond_price(y)) = y, and the exact price at the returned yield is the given price."""
    rng, out = random.Random(21813), []
    for _ in range(40):
        face, c, n = rng.choice([1, 100, 1000]), rng.uniform(0, 12), rng.choice([1, 3, 10, 40, 180])
        y = rng.uniform(0.5, 15) * rng.choice([1, 1, 1, -0.2])
        p = _ok(run, "fin.bond_price", [face, c, y, n])
        back = _ok(run, "fin.bond_ytm", [p, face, c, n]) if _num(p) else p
        if not _close(back, y, 1e-9, 1e-9):
            out.append(f"ytm(price({face},{c},{y},{n}) = {p}) = {back}")
            continue
        with mpmath.workdps(40):
            q, mac, _ = bond(face, c, R(back), n)
            if abs(q / M(p) - 1) > float(mac) / (1 + back / 100) * 2.1e-12 * max(1.0, abs(back)) + 1e-14:
                out.append(f"exact price at ytm {back} is {float(q)}, not {p}")
    return out


def prop_duration_convexity_derivatives(run):
    """modified = -P'/P and convexity = P''/P with five-point differences of bond_price; macaulay =
    modified (1 + y); price = bond_price."""
    rng, out = random.Random(21814), []
    for _ in range(30):
        face, c, n = rng.choice([100, 1000]), rng.uniform(0, 10), rng.randint(1, 30)
        y = rng.uniform(1.5, 12)
        args = [face, c, y, n]
        d = _ok(run, "fin.bond_duration", args)
        cx = _ok(run, "fin.bond_convexity", args)
        h = 0.1                            # percent
        p = [_ok(run, "fin.bond_price", [face, c, y + k * h, n]) for k in (-2, -1, 0, 1, 2)]
        if not isinstance(d, dict) or not _num(cx, *p):
            out.append(f"bond {args}: {d} {cx} {p}")
            continue
        dp = (p[0] - 8 * p[1] + 8 * p[3] - p[4]) / (12 * h / 100)
        ddp = (-p[0] + 16 * p[1] - 30 * p[2] + 16 * p[3] - p[4]) / (12 * (h / 100) ** 2)
        if not _close(d["modified"], -dp / p[2], 1e-7):
            out.append(f"modified {args}: {d['modified']} != {-dp / p[2]}")
        if not _close(cx, ddp / p[2], 1e-5):
            out.append(f"convexity {args}: {cx} != {ddp / p[2]}")
        if not _close(d["macaulay"], d["modified"] * (1 + y / 100), 3e-12):
            out.append(f"macaulay {args}: {d}")
        if not _close(d["price"], p[2], 1e-11):
            out.append(f"price {args}: {d['price']} != {p[2]}")
    return out


def prop_fraction_times_basis(run):
    """year_fraction x 360 (365 for ACT/365F) = day_count, for every convention but ACT/ACT."""
    rng, out = random.Random(21815), []
    for i in range(100):
        a, b = random_pair(rng, lo="0001-01-01", hi="9999-12-31") if i % 2 else random_pair(rng)
        conv = CONVS[i // 2 % 5]
        n, f = _ok(run, "fin.day_count", [a, b, conv]), _ok(run, "fin.year_fraction", [a, b, conv])
        if not _num(n, f) or not _close(f * (365 if conv == "ACT/365F" else 360), n, 2e-12):
            out.append(f"{a} {b} {conv}: {f} years, {n} days")
    return out


def prop_split_interval(run):
    """ACT counts and ACT/ACT fractions of a..b and b..c add up to a..c."""
    rng, out = random.Random(21816), []
    for i in range(60):
        kw = {"lo": "0001-01-01", "hi": "9999-12-31"} if i % 3 == 0 else {}
        a, b, c = sorted((random_date(rng, **kw) for _ in range(3)), key=dn)
        f = [_ok(run, "fin.year_fraction", [x, y, "ACT/ACT"]) for x, y in ((a, b), (b, c), (a, c))]
        n = [_ok(run, "fin.day_count", [x, y, "ACT/ACT"]) for x, y in ((a, b), (b, c), (a, c))]
        if not _num(*f) or not _close(f[0] + f[1], f[2], 3e-12):
            out.append(f"ACT/ACT {a} {b} {c}: {f}")
        if not _num(*n) or n[0] + n[1] != n[2]:
            out.append(f"days {a} {b} {c}: {n}")
    return out


def prop_annuity_due_relations(run):
    """due = ordinary x (1 + r); due_fv = due_pv x (1 + r)^n; one more period adds one payment to pv x (1 + r)."""
    rng, out = random.Random(21817), []
    for _ in range(40):
        p, r, n = rng.uniform(-100, 1000), rng.uniform(0.5, 15) * rng.choice([1, 1, -0.5]), rng.randint(1, 120)
        g = 1 + r / 100
        pv, fv = _ok(run, "fin.annuity_due_pv", [p, r, n]), _ok(run, "fin.annuity_due_fv", [p, r, n])
        opv, ofv = _ok(run, "fin.annuity_pv", [p, r, n]), _ok(run, "fin.annuity_fv", [p, r, n])
        nxt = _ok(run, "fin.annuity_due_pv", [p, r, n + 1])
        if not _num(pv, fv, opv, ofv, nxt):
            out.append(f"annuity {p} {r} {n}: {pv} {fv} {opv} {ofv} {nxt}")
            continue
        for name, x, y in (("pv", pv, opv * g), ("fv", fv, ofv * g), ("fv/pv", fv, pv * g ** n), ("recursion", nxt, p + pv / g)):
            if not _close(x, y, 1e-11):
                out.append(f"annuity {name} {p} {r} {n}: {x} != {y}")
    return out


def prop_accrued_is_product(run):
    """accrued_interest = face x coupon / 100 x year_fraction, and it doubles with the face."""
    rng, out = random.Random(21818), []
    for i in range(48):
        a, b = random_pair(rng, lo="2000-01-01", hi="2030-12-31")
        face, c, conv = rng.uniform(1, 1e5), rng.uniform(0.01, 15), CONVS[i % 6]
        x = _ok(run, "fin.accrued_interest", [face, c, a, b, conv])
        f = _ok(run, "fin.year_fraction", [a, b, conv])
        z = _ok(run, "fin.accrued_interest", [2 * face, c, a, b, conv])
        if not _num(x, f, z) or not _close(x, face * c / 100 * f, 3e-12) or not _close(z, 2 * x, 2e-12):
            out.append(f"accrued {face} {c} {a} {b} {conv}: {x} {f} {z}")
    return out


PROPERTIES = [prop_xnpv_at_xirr, prop_xirr_scale_and_order, prop_ytm_inverts_price, prop_duration_convexity_derivatives,
              prop_fraction_times_basis, prop_split_interval, prop_annuity_due_relations, prop_accrued_is_product]
