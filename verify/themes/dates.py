"""Theme v2.22 Dates and durations - reference for the 23 date.* operations.

Written from CONTRACT.md alone, before the engine code was seen; nothing here comes from the engine.

References. An instant is an exact integer: nanoseconds of local time since 0001-01-01T00:00, with a flag "has a
time" and an offset in minutes or None. Day numbers, week dates and names come from Python's datetime and calendar,
fractions from fractions.Fraction. Complete months are found by trying month counts downwards. Working days are
counted per weekday with ranges, and compared with a day-by-day walk at import. Easter does not use the
Meeus/Butcher formula: the western date comes from the epacts of the Gregorian calendar (solar and lunar equation
applied century by century, then the paschal full moon, then the next Sunday), the orthodox one from the 19 full
moon dates of the Julian table and a count of Julian days from 5 October 1582 = 15 October 1582.

Tolerances. Strings, integers and whole results exact; other numbers 2 ulp around the correctly rounded value (the
contract allows relative 1e-15, which is more).

Left out on purpose, because the contract does not decide them: year 0000 and 9999-W52-6 as text, instants whose UTC
value or converted value is outside the calendar, amounts where the double and its shortest decimal round
differently or lie on a tie, negative month differences between two offsets where the order of conversion and
exchange matters, %z for a zero offset, fractions of years and months in duration strings, a fraction before the
last part, a decimal comma, and months or years in the word form, blanks around durations, lower case ISO durations,
numbers without a digit before or after the point, negative durations that round to zero, null for an optional
argument, a duration string together with a unit, and every request that breaks two rules at once.
"""
from __future__ import annotations

import calendar
import math
import random
import re
from bisect import bisect_left
from datetime import date, timedelta
from fractions import Fraction as Fr

CASES = []
ERRORS = []

SEC = 10 ** 9
DAY = 86400 * SEC
DAYS = date.max.toordinal()                 # 3652059
TOP = DAYS * DAY
UNITS = {"week": 7 * DAY, "day": DAY, "hour": 3600 * SEC, "minute": 60 * SEC, "second": SEC}
NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
EPOCH = date(1970, 1, 1).toordinal() - 1


class Out(Exception):
    """The result is outside 0001-01-01 .. 9999-12-31: DOMAIN."""


class Bad(Exception):
    """Not an instant or not a duration: DATE."""


class Skip(Exception):
    """The contract does not decide this request."""


def add(op, args, want, tol=0.0):
    CASES.append((op, args, want, tol))


def value(q):
    """(expected, tolerance) of an exact number."""
    q = Fr(q)
    if q.denominator == 1:
        return int(q), 0.0
    w = q.numerator / q.denominator         # correctly rounded
    return w, 2 * math.ulp(w)


def num(op, args, q):
    add(op, args, *value(q))


def case(op, args, f, *extra):
    """Value case from f(*args), or a DOMAIN case when the result leaves the calendar; nothing if undecided."""
    try:
        want = f(*args, *extra)
    except Out:
        ERRORS.append((op, args, "DOMAIN"))
    except Skip:
        return None
    else:
        if isinstance(want, Fr):
            num(op, args, want)
        else:
            add(op, args, want)
        return want


# ==========================================================================
# Instants
# ==========================================================================
_TEXT = re.compile(
    r"(?P<y>[0-9]{4})(?:-(?P<m>[0-9]{2})-(?P<d>[0-9]{2})|(?P<m2>[0-9]{2})(?P<d2>[0-9]{2})|-W(?P<w>[0-9]{2})-(?P<wd>[0-9])"
    r"|W(?P<w2>[0-9]{2})(?P<wd2>[0-9])|-?(?P<o>[0-9]{3}))"
    r"(?:[T ](?P<H>[0-9]{2}):(?P<M>[0-9]{2})(?::(?P<S>[0-9]{2})(?:\.(?P<f>[0-9]{1,9}))?)?(?P<z>Z|[+-][0-9]{2}:[0-9]{2})?)?")


def offset_of(z):
    if not isinstance(z, str) or not re.fullmatch(r"Z|[+-][0-9]{2}:[0-9]{2}", z):
        raise Bad(z)
    if z == "Z":
        return 0
    h, m = int(z[1:3]), int(z[4:])
    if h > 23 or m > 59:
        raise Bad(z)
    return (h * 60 + m) * (-1 if z[0] == "-" else 1)


def read(s):
    """Text -> (local ns, has a time, offset minutes or None)."""
    g = _TEXT.fullmatch(s)
    if not g:
        raise Bad(s)
    y = int(g["y"])
    try:
        if g["o"]:
            d = date(y, 1, 1) + timedelta(int(g["o"]) - 1)
            if d.year != y:
                raise Bad(s)
        elif g["w"] or g["w2"]:
            d = date.fromisocalendar(y, int(g["w"] or g["w2"]), int(g["wd"] or g["wd2"]))
        else:
            d = date(y, int(g["m"] or g["m2"]), int(g["d"] or g["d2"]))
    except (ValueError, OverflowError):
        raise Bad(s) from None
    n = (d.toordinal() - 1) * DAY
    if g["H"] is None:
        return n, False, None
    h, m, sec = int(g["H"]), int(g["M"]), int(g["S"] or 0)
    if h > 23 or m > 59 or sec > 59:
        raise Bad(s)
    n += (h * 3600 + m * 60 + sec) * SEC + int((g["f"] or "0").ljust(9, "0"))
    return n, True, None if g["z"] is None else offset_of(g["z"])


def day_of(s):
    return date.fromordinal(read(s)[0] // DAY + 1)


def sign_hm(off, sep=":"):
    return f"{'-' if off < 0 else '+'}{abs(off) // 60:02d}{sep}{abs(off) % 60:02d}"


def show(n, timed, off=None):
    if not 0 <= n < TOP:
        raise Out
    d, t = divmod(n, DAY)
    s = date.fromordinal(d + 1).isoformat()
    if timed or t:
        t, f = divmod(t, SEC)
        s += f"T{t // 3600:02d}:{t // 60 % 60:02d}:{t % 60:02d}"
        if f:
            s += "." + f"{f:09d}".rstrip("0")
    if off is not None:
        s += "Z" if off == 0 else sign_hm(off)
    return s


def utc(i):
    n = i[0] - (i[2] or 0) * 60 * SEC
    if not 0 <= n < TOP:
        raise Skip                          # an instant outside the calendar in UTC
    return n


def nearest(x, unit):
    """x * unit rounded to an integer; Skip on a (near) tie or if the double and its decimal text differ."""
    if abs(x) > 1e20:                       # far outside every range used here
        return int(x) * unit
    got = set()
    for q in (Fr(x) * unit, Fr(repr(x)) * unit):
        lo = math.floor(q)
        if abs(q - lo - Fr(1, 2)) < Fr(1, 10 ** 4):
            raise Skip
        got.add(lo + (q - lo > Fr(1, 2)))
    if len(got) > 1:
        raise Skip
    return got.pop()


# --- date.parse ---------------------------------------------------------------------------------------


def parsed(s):
    n, timed, off = read(s)
    d = date.fromordinal(n // DAY + 1)
    iso = d.isocalendar()
    r = {"year": d.year, "month": d.month, "day": d.day, "weekday": NAMES[d.weekday()], "iso_year": iso[0], "iso_week": iso[1],
         "iso_weekday": iso[2], "day_of_year": (d - date(d.year, 1, 1)).days + 1, "quarter": (d.month + 2) // 3}
    if timed:
        t = n % DAY
        r.update(hour=t // (3600 * SEC), minute=t // (60 * SEC) % 60, second=value(Fr(t % (60 * SEC), SEC))[0])
    if off is not None:
        r["offset_minutes"] = off
    return r


def case_parse(s):
    r = parsed(s)
    sec = r.get("second", 0)
    add("date.parse", [s], r, 0.0 if isinstance(sec, int) else 2 * math.ulp(sec))
    add("date.add", [s, 0], show(*read(s)))                                      # the printed form of the same instant


assert parsed("2024-02-29T10:30:15.25+09:00") == {
    "year": 2024, "month": 2, "day": 29, "weekday": "Thursday", "iso_year": 2024, "iso_week": 9, "iso_weekday": 4, "day_of_year": 60,
    "quarter": 1, "hour": 10, "minute": 30, "second": 15.25, "offset_minutes": 540}
for _s in ("2024-02-29", "20240229", "2024-W09-4", "2024W094", "2024-060", "2024060"):
    assert day_of(_s) == date(2024, 2, 29)

TEXTS = [
    "2024-02-29", "20240229", "2024-W09-4", "2024W094", "2024-060", "2024060", "0001-01-01", "00010101", "0001-W01-1", "0001W011", "0001-001",
    "0001001", "9999-12-31", "99991231", "9999-W52-5", "9999W525", "9999-365", "9999365", "2000-02-29", "2000-366", "1900-02-28", "1900-365",
    "2100-03-01", "2100060", "2400-02-29", "2020-W53-5", "2020W537", "2015-W53-7", "2026-W53-1", "2021-01-01", "2016-01-03", "2018-12-31",
    "2008-W01-1", "2009-W01-1", "2009-W53-7", "1970-01-01", "1582-10-04", "1582-10-10", "1582-10-15", "0004-02-29", "0100-02-28", "0400-02-29",
    "2024-02-29T00:00", "2024-02-29 00:00", "2024-02-29T23:59:59", "2024-02-29T23:59:59.999999999", "2024-02-29 10:30:15.25+09:00",
    "20240229T10:30", "20240229 10:30:00Z", "2024-W09-4T10:30:00.5-05:30", "2024W094 10:30+00:00", "2024-060T07:08:09.000000001Z",
    "2024060T07:08:09.100000000-00:00", "2024-02-29T10:30Z", "2024-02-29T10:30+23:59", "2024-02-29T10:30-23:59", "2024-02-29T00:00:00+14:00",
    "2024-02-29T00:00:00.000Z", "2024-02-29T00:00:00.10", "2024-02-29T12:34:56.789", "2024-02-29T12:34:05.007", "2024-02-29T12:34:00.1",
    "0001-01-01T00:00:00", "0001-01-01T12:00-08:00", "9999-12-31T23:59:59.999999999", "9999-12-31T00:00+05:45", "2024-09-30T23:59-00:01",
    "2024-03-31", "2024-04-01", "2024-06-30", "2024-07-01", "2024-10-01"]
for _s in TEXTS:
    case_parse(_s)

_rng = random.Random(22200)
OFFSETS = ["Z", "+00:00", "-00:00", "+09:00", "-05:00", "+05:30", "-03:30", "+12:45", "+14:00", "-12:00", "+00:01", "-00:59", "+23:59", "-23:59"]


def rand_date(rng, lo=1, hi=DAYS):
    k = rng.random()
    if k < 0.6:
        return date.fromordinal(rng.randint(lo, hi))
    y = rng.choice([rng.randint(1, 9999), rng.randint(1, 99) * 100, rng.randint(1, 24) * 400, rng.randint(1900, 2100)])
    if k < 0.75:                            # around new year: week 1, 52 and 53
        d = date(y, 1, 5).toordinal() - rng.randint(0, 9)
    elif k < 0.9:                           # month ends
        m = rng.randint(1, 12)
        d = date(y, m, calendar.monthrange(y, m)[1]).toordinal() + rng.randint(-1, 1)
    else:
        d = date(y, 2, 28).toordinal() + rng.randint(0, 2)
    return date.fromordinal(min(max(d, lo), hi))


def date_text(rng, d):
    iso = d.isocalendar()
    n = d.toordinal() - date(d.year, 1, 1).toordinal() + 1
    y = f"{d.year:04d}"
    return rng.choice([
        d.isoformat(), d.isoformat(), y + d.isoformat()[5:7] + d.isoformat()[8:], f"{iso[0]:04d}-W{iso[1]:02d}-{iso[2]}",
        f"{iso[0]:04d}W{iso[1]:02d}{iso[2]}", f"{y}-{n:03d}", f"{y}{n:03d}"])


def rand_text(rng, zone=None, time=None, plain=False, digits=9, lo=1, hi=DAYS):
    """Random instant text; zone and time: True, False or None (random)."""
    d = rand_date(rng, lo, hi)
    s = d.isoformat() if plain else date_text(rng, d)
    if zone is None:
        zone = rng.random() < 0.4
    if zone or time or time is None and rng.random() < 0.6:
        s += rng.choice("TTT ") + f"{rng.choice([0, 12, 23, rng.randint(0, 23)]):02d}:{rng.randint(0, 59):02d}"
        if rng.random() < 0.8:
            s += f":{rng.choice([0, 59, rng.randint(0, 59)]):02d}"
            if rng.random() < 0.5 and digits:
                s += "." + "".join(rng.choice("0123456789") for _ in range(rng.randint(1, digits)))
    return s + (rng.choice(OFFSETS) if zone else "")


for _i in range(20):
    case_parse(rand_text(_rng))

# --- date.format --------------------------------------------------------------------------------------


def formatted(s, pattern):
    n, _, off = read(s)
    d, t = date.fromordinal(n // DAY + 1), n % DAY
    iso, h, mi, sec, ns = d.isocalendar(), t // (3600 * SEC), t // (60 * SEC) % 60, t // SEC % 60, t % SEC
    yday = (d - date(d.year, 1, 1)).days + 1
    table = {
        "Y": f"{d.year:04d}", "y": f"{d.year % 100:02d}", "m": f"{d.month:02d}", "d": f"{d.day:02d}", "H": f"{h:02d}",
        "I": f"{[12, *range(1, 12)][h % 12]:02d}", "M": f"{mi:02d}", "S": f"{sec:02d}", "j": f"{yday:03d}", "f": f"{ns:09d}"[:6],
        "G": f"{iso[0]:04d}", "V": f"{iso[1]:02d}", "u": str(iso[2]), "A": NAMES[iso[2] - 1], "a": NAMES[iso[2] - 1][:3],
        "B": MONTHS[d.month - 1], "b": MONTHS[d.month - 1][:3], "p": "PM" if h >= 12 else "AM", "%": "%"}

    def one(g):
        if g[1]:
            return str(int(table[g[2]]))
        if g[2] == "z":
            if off is None:
                raise Out
            if off == 0:
                raise Skip
            return sign_hm(off, "")
        return table[g[2]]
    assert not re.sub(r"%-[dmHIjyMS]|%[YymdHIMSjfGVuAaBbpz%]", "", pattern).count("%")
    return re.sub(r"%(-?)([YymdHIMSjfGVuAaBbpz%])", one, pattern)


PAD = ["%Y", "%y", "%m", "%d", "%H", "%I", "%M", "%S", "%j", "%f", "%G", "%V", "%u", "%A", "%a", "%B", "%b", "%p", "%%"]
NOPAD = ["%-d", "%-m", "%-H", "%-I", "%-j", "%-y", "%-M", "%-S"]
FULL = "|".join(PAD + NOPAD)
assert formatted("2005-01-02T03:04:05.0000069+09:00", FULL + "|%z") == (
    "2005|05|01|02|03|03|04|05|002|000006|2004|53|7|Sunday|Sun|January|Jan|AM|%|2|1|3|3|2|5|4|5|+0900")
for _t in PAD + NOPAD:
    case("date.format", ["2005-01-02T03:04:05.0607089", _t], formatted)
for _s in ["0001-01-01", "9999-12-31T23:59:59.999999999", "2000-02-29T00:00", "2000-01-01T12:00", "2020-W53-7T11:59:59.9999999", "2024366T13:00",
           "2009-12-31 00:59", "1900-03-01T12:59:59.5", "2100-10-10T10:10:10.10"]:
    case("date.format", [_s, FULL], formatted)
for _m in range(1, 13):
    case("date.format", [f"2023-{_m:02d}-{_m + 5:02d}T{2 * _m - 1:02d}:{5 * _m - 1:02d}:{_m:02d}", "%A %a, %-d %B (%b) %-I:%M %p %j"], formatted)
for _h in range(24):
    case("date.format", [f"2024-02-29T{_h:02d}:05:09", "%I %p %-I %-H"], formatted)
for _z in ("+09:00", "-05:30", "+23:59", "-00:01", "+00:30", "-12:00"):
    case("date.format", [f"2024-02-29T10:30{_z}", "%Y-%m-%dT%H:%M:%S%z"], formatted)
for _p in ["", "no tokens", "%%Y", "%%%Y", "%%%%", "100%%", "%Y%m%d", "%d%d", "%H:%M:%S.%f", "- %-d-%m", "%Y\ub144 %-m\uc6d4 %-d\uc77c", "\u00e9 %A \U0001f4c5",
           "\t%y\n", "x" * 256, "%Y" * 128, "\uac00" * 85 + "x", "T%HZ", "'%b' \"%B\" \\%a"]:
    case("date.format", ["2024-02-09T08:07:06.5", _p], formatted)
for _i in range(12):
    case("date.format", [rand_text(_rng, zone=False), " ".join(_rng.sample(PAD + NOPAD, 6))], formatted)

# --- date.add -----------------------------------------------------------------------------------------


def add_months(n, m):
    d, t = divmod(n, DAY)
    d = date.fromordinal(d + 1)
    y, k = divmod(d.year * 12 + d.month - 1 + m, 12)
    if not 1 <= y <= 9999:
        raise Out
    return (date(y, k + 1, min(d.day, calendar.monthrange(y, k + 1)[1])).toordinal() - 1) * DAY + t


_ISO = re.compile(r"([+-]?)P(?:([0-9]+(?:[.,][0-9]+)?)W|(?:([0-9]+)Y)?(?:([0-9]+)M)?(?:([0-9]+(?:[.,][0-9]+)?)D)?"
                  r"(?:T(?:([0-9]+(?:[.,][0-9]+)?)H)?(?:([0-9]+(?:[.,][0-9]+)?)M)?(?:([0-9]+(?:[.,][0-9]+)?)S)?)?)")


def iso_duration(s):
    """(months, exact seconds) of an ISO 8601 duration, both with the sign."""
    g = _ISO.fullmatch(s)
    if not g or s[-1] in "PT":
        raise Bad(s)
    parts = [p for p in g.groups()[1:] if p]
    if any(re.search("[.,]", p) for p in parts[:-1]):
        raise Bad(s)
    w, y, mo, d, h, mi, sec = (Fr((p or "0").replace(",", ".")) for p in g.groups()[1:])
    k = -1 if g[1] == "-" else 1
    return k * int(12 * y + mo), k * (((w * 7 + d) * 24 + h) * 3600 + mi * 60 + sec)


def added(s, amount, unit="day"):
    n, timed, off = read(s)
    if isinstance(amount, str):
        months, rest = iso_duration(amount)
        n = add_months(n, months) if months else n
        ns = rest * SEC
        assert ns.denominator == 1
        return show(n + int(ns), timed, off)
    unit = unit.removesuffix("s")
    if unit in ("year", "month"):
        assert amount == int(amount)
        return show(add_months(n, int(amount) * (12 if unit == "year" else 1)), timed, off)
    return show(n + nearest(amount, UNITS[unit]), timed, off)


assert added("2024-01-31", 1, "month") == "2024-02-29" and added("2023-01-31", 1, "month") == "2023-02-28"
assert added("2024-01-31", "-P1M1D") == "2023-12-30" and added("2024-01-01", 24, "hours") == "2024-01-02"
for _a in [
        ["2024-01-31", 1], ["2024-01-31", 1.0], ["2024-01-31", -31], ["2024-02-28", 1, "day"], ["2023-02-28", 1, "days"], ["1900-02-28", 1, "day"],
        ["2024-01-31", 1, "month"], ["2023-01-31", 1, "months"], ["2024-03-31", -1, "month"], ["2024-03-31", -1.0, "months"], ["2024-01-31", 13, "month"],
        ["2024-12-31", 2, "month"], ["2024-05-31", -6, "month"], ["2024-08-31", 1, "month"], ["2024-02-29", 1, "year"], ["2024-02-29", 4, "years"],
        ["2024-02-29", -1, "year"], ["2024-02-29", 12, "month"], ["2000-02-29", 100, "year"], ["2000-02-29", 400, "year"], ["2024-02-29", 0, "month"],
        ["2024-01-15", -1, "month"], ["2024-01-15", -13, "month"], ["2024-12-15", 1, "month"], ["2024-06-15", 0, "year"], ["2024-01-31T10:30:00.5+09:00", 1, "month"],
        ["2024-01-01", 1, "week"], ["2024-01-01", -2, "weeks"], ["2024-01-01", 0.5, "week"], ["2024-01-01", 0.5], ["2024-01-01", 1.5, "days"],
        ["2024-01-01", 24, "hour"], ["2024-01-01", 25, "hours"], ["2024-01-01", 1440, "minute"], ["2024-01-01", 86400, "seconds"], ["2024-01-01", 86399, "second"],
        ["2024-01-01T12:00", 12, "hour"], ["2024-01-01T12:00", -12, "hour"], ["2024-01-01T00:00", 1, "day"], ["2024-01-01", -1, "second"],
        ["2024-01-01", 0.1, "second"], ["2024-01-01", 1e-9, "second"], ["2024-01-01", -1e-9, "second"], ["2024-01-01", 1e-12, "second"], ["2024-01-01", 0.1, "day"],
        ["2024-01-01", 0.1, "hour"], ["2024-01-01", 0.123456789, "second"], ["2024-01-01", 0.001, "minute"], ["2024-01-01T00:00", 1 / 3, "day"],
        ["2024-01-01", 0.7, "minute"], ["2024-01-01", 1.1, "week"], ["2024-01-01", 2.675, "hour"], ["2024-01-01T23:59:59.999999999", 1e-9, "second"],
        ["2024-12-31T23:59:59.5Z", 0.5, "second"], ["2024-12-31T23:59:59.5-05:00", 0.6, "second"], ["2024-02-28T23:00+09:00", 1, "hour"],
        ["2024-03-10T01:30-05:00", 1, "hour"], ["2024-01-01T10:00-00:00", 1, "hour"], ["0001-01-01", 3652058], ["9999-12-31", -3652058],
        ["0001-01-01", 119987, "month"], ["0001-01-31", 119987, "month"], ["9999-12-31", -9998, "year"], ["0001-01-01", 315537897599, "second"],
        ["9999-12-31T23:59:59", -315537897599, "second"], ["0001-01-01T00:00:00", 5258964959, "minute"], ["2000-01-01", 1e9, "second"],
        ["1970-01-01T00:00Z", 1700000000, "second"], ["2024-W09-4", 1, "week"], ["2024060", 1, "year"], ["20240229 10:30", 1, "month"],
        # durations
        ["2024-01-31", "P1M"], ["2024-01-31", "P1Y2M10DT2H30M"], ["2024-01-31", "P1Y1M"], ["2024-02-29", "P1Y"], ["2024-02-29", "P1Y1D"],
        ["2024-01-31", "P1M1D"], ["2024-01-31", "-P1M1D"], ["2024-03-31", "-P1M"], ["2024-03-31", "-P1M10DT12H"], ["2024-01-01", "P2W"], ["2024-01-01", "-P2W"],
        ["2024-01-01", "+P1D"], ["2024-01-01", "-P1D"], ["2024-01-01", "PT24H"], ["2024-01-01", "PT36H"], ["2024-01-01", "PT90M"], ["2024-01-01", "PT1.5H"],
        ["2024-01-01", "PT1,5H"], ["2024-01-01", "P0.5D"], ["2024-01-01", "PT0.000000001S"], ["2024-01-01", "-PT0.000000001S"], ["2024-01-01", "PT0S"],
        ["2024-01-01", "P0D"], ["2024-01-01T00:00", "PT0S"], ["2024-01-01", "P14M"], ["2024-01-30", "P1Y1M"], ["2023-12-31", "P2M"], ["2023-01-31", "P12M1DT0.25S"],
        ["2024-12-31T23:59:59+09:00", "PT1S"], ["2024-01-01T08:00Z", "P1DT16H"], ["1999-11-30", "P3M"], ["2024-02-29", "-P1Y"], ["2024-02-29", "-P1Y12M"],
        ["2024-01-31", "P0Y1M0DT0H0M0S"], ["0001-01-31", "P9998Y11M"], ["9999-12-31", "-P9998Y11M30D"], ["2024-05-31", "P1MT1M"], ["2024-01-01", "P400D"],
        # the result leaves the calendar
        ["9999-12-31", 1], ["0001-01-01", -1], ["9999-12-31T23:59:59", 1, "second"], ["0001-01-01", -1, "second"], ["9999-12-01", 1, "month"],
        ["0001-12-31", -1, "year"], ["9999-02-28", 1, "year"], ["0001-01-31", -1, "month"], ["9999-12-31", 24, "hour"], ["2024-01-01", 8000, "year"],
        ["2024-01-01", -2024, "year"], ["9999-12-31", "P1D"], ["0001-01-01", "-PT1S"], ["9999-12-31", "P1M"], ["2024-01-01", 1e7], ["2024-01-01", 1e6, "week"],
        ["2024-01-01", "P9999Y"], ["2024-01-01", 1e300], ["2024-01-01", -1e300, "second"], ["2024-01-01", 1e300, "month"], ["2024-01-01", 1e18, "year"],
        ["2024-01-01", 9007199254740993, "week"]]:
    _n = len(CASES) + len(ERRORS)
    case("date.add", _a, added)
    assert len(CASES) + len(ERRORS) == _n + 1, _a
for _i in range(45):
    _u = _rng.choice(["year", "month", "month", "week", "day", "hour", "minute", "second"])
    _span = {"year": 3000, "month": 30000, "week": 1e5, "day": 1e6, "hour": 1e7, "minute": 1e8, "second": 1e9}[_u]
    _x = _rng.uniform(-1, 1) * _span * 10 ** _rng.uniform(-4, 0)
    _x = round(_x) if _u in ("year", "month") or _rng.random() < 0.4 else round(_x, _rng.randint(1, 6))
    case("date.add", [rand_text(_rng), _x, _u + _rng.choice(["", "s"])], added)
for _i in range(20):
    _p = [f"{_rng.randint(0, 40)}{c}" if _rng.random() < 0.6 else "" for c in "YMDHM"]
    _q = _rng.choice(["", f"{_rng.randint(0, 99)}S", f"{_rng.randint(0, 99)}.{_rng.randint(1, 999999999):09d}S"])
    _t = "".join(_p[3:]) + _q
    _d = _rng.choice(["", "-", "-", "+"]) + "P" + "".join(_p[:3]) + ("T" + _t if _t else "")
    if _d[-1] != "P":
        case("date.add", [rand_text(_rng), _d], added)

# --- date.diff, date.age ------------------------------------------------------------------------------


def months_between(a, b):
    """Largest m with a + m months <= b (a <= b), found by trying."""
    p, q = (date.fromordinal(x // DAY + 1) for x in (a, b))
    m = (q.year - p.year) * 12 + q.month - p.month + 1
    while True:
        try:
            if add_months(a, m) <= b:
                return m
        except Out:
            pass
        m -= 1


def whole_months(a, b, size):
    """Signed complete months (size 1) or years (size 12) from instant a to b."""
    def go(x, y):
        shift = ((x[2] or 0) - (y[2] or 0)) * 60 * SEC
        if not 0 <= y[0] + shift < TOP:
            raise Skip
        return months_between(x[0], y[0] + shift) // size
    if utc(a) <= utc(b):
        return go(a, b)
    moved = (b[0] + ((a[2] or 0) - (b[2] or 0)) * 60 * SEC, True, a[2])
    if not 0 <= moved[0] < TOP or go(b, a) != go(moved, a):
        raise Skip                          # converting first or exchanging first gives two answers
    return -go(b, a)


def diffed(s, e, unit="day"):
    a, b, unit = read(s), read(e), unit.removesuffix("s")
    if (a[2] is None) != (b[2] is None):
        raise Out
    if unit in ("month", "year"):
        return whole_months(a, b, 12 if unit == "year" else 1)
    return Fr(utc(b) - utc(a), UNITS[unit])


assert diffed("2024-01-31", "2024-02-29", "month") == 1 and diffed("2024-03-31", "2024-02-29", "month") == -1
assert diffed("2024-01-31", "2024-02-28", "month") == 0 and diffed("2024-02-29", "2025-02-28", "year") == 1
for _a in [
        ["2024-01-01", "2024-12-31"], ["2024-12-31", "2024-01-01"], ["2024-01-01", "2024-01-01"], ["0001-01-01", "9999-12-31"], ["9999-12-31", "0001-01-01"],
        ["2024-01-01", "2024-01-02T12:00"], ["2024-01-01", "2024-01-01T08:00", "day"], ["2024-01-01", "2024-01-10", "week"], ["2024-01-01", "2024-01-15", "weeks"],
        ["2024-01-01", "2024-01-02", "hour"], ["2024-01-01T00:00", "2024-01-01T00:20", "hour"], ["2024-01-01", "2024-01-02", "minutes"],
        ["2024-01-01", "2024-01-01T00:00:00.1", "second"], ["2024-01-01", "2024-01-01T00:00:00.000000001", "second"], ["2024-01-01", "2024-01-01T00:00:00.000000001", "day"],
        ["2024-01-01", "2024-01-01T00:00:01", "week"], ["0001-01-01", "9999-12-31T23:59:59.999999999", "second"], ["0001-01-01", "9999-12-31T23:59:59.999999999", "week"],
        ["0001-01-01", "9999-12-31T23:00", "hour"], ["0001-01-01", "9999-12-31T23:59", "minute"], ["0001-01-01", "9999-12-31T23:59:59", "second"],
        ["2024-01-01T00:00Z", "2024-01-01T00:00+09:00", "hour"], ["2024-01-01T09:00+09:00", "2024-01-01T00:00Z", "second"], ["2024-01-01T00:00+05:30", "2024-01-01T00:00-05:30", "day"],
        ["2024-01-01T00:00Z", "2024-01-01T00:00-00:00", "minute"], ["2024-01-01T00:00-23:59", "2024-01-01T00:00+23:59", "minute"],
        ["2024-01-31", "2024-02-28", "month"], ["2024-01-31", "2024-02-29", "month"], ["2024-01-31", "2024-03-30", "month"], ["2024-01-31", "2024-03-31", "months"],
        ["2024-02-29", "2024-01-31", "month"], ["2024-03-31", "2024-02-29", "month"], ["2024-03-30", "2024-02-29", "month"], ["2024-02-29", "2025-02-28", "year"],
        ["2024-02-29", "2025-02-27", "year"], ["2024-02-29", "2028-02-28", "year"], ["2024-02-29", "2028-02-29", "years"], ["2025-02-28", "2024-02-29", "year"],
        ["2025-02-28", "2024-02-28", "year"], ["2024-02-28", "2025-02-28", "month"], ["2024-01-15T12:00", "2024-02-15T11:59:59.999999999", "month"],
        ["2024-01-15T12:00", "2024-02-15T12:00", "month"], ["2024-01-31T12:00", "2024-02-29T11:59", "month"], ["2024-01-31T12:00", "2024-02-29T12:00", "month"],
        ["2024-01-15T12:00", "2024-02-15", "month"], ["2024-01-15", "2024-02-15T00:00", "month"], ["0001-01-01", "9999-12-31", "month"], ["0001-01-01", "9999-12-31", "year"],
        ["9999-12-31", "0001-01-01", "month"], ["0001-01-31", "9999-12-31", "month"], ["2024-01-01", "2024-12-31", "year"], ["2024-01-01", "2025-01-01", "year"],
        ["2024-06-15", "2024-06-15", "month"], ["2024-06-15", "2024-06-14", "month"], ["2024-06-15", "2024-05-15", "month"],
        ["2024-01-31T23:00Z", "2024-03-01T07:00+09:00", "month"], ["2024-01-31T23:00Z", "2024-03-01T09:00+09:00", "month"], ["2024-02-01T00:00+09:00", "2024-02-29T15:00Z", "month"],
        ["2024-02-01T00:00+09:00", "2024-02-29T14:59Z", "month"], ["2024-01-01T00:00Z", "2023-12-31T20:00-04:00", "year"], ["2023-02-28", "2024-02-29", "year"],
        # an offset on one side only
        ["2024-01-01", "2024-01-02T00:00Z"], ["2024-01-01T00:00+09:00", "2024-01-02"], ["2024-01-01T00:00", "2024-01-02T00:00Z", "month"], ["2024-01-01T00:00Z", "2024-01-02T00:00", "second"]]:
    _n = len(CASES) + len(ERRORS)
    case("date.diff", _a, diffed)
    assert len(CASES) + len(ERRORS) == _n + 1, _a
for _i in range(45):
    _z = _rng.random() < 0.4
    _s = rand_text(_rng, zone=_z)
    _e = rand_text(_rng, zone=_z)
    if _rng.random() < 0.4:                 # near to a whole number of months
        try:
            _e = show(max(0, add_months(read(_s)[0], _rng.randint(-40, 40)) + _rng.choice([-DAY, -1, 0, 0, 1, DAY])), True, read(_s)[2])
        except Out:
            continue
    case("date.diff", [_s, _e, _rng.choice(["year", "month", "month", "week", "day", "hour", "minute", "second"]) + _rng.choice(["", "s"])], diffed)


def aged(b, o):
    p, q = (read(x)[0] // DAY * DAY for x in (b, o))
    if q < p:
        raise Out
    m = months_between(p, q)
    return {"years": m // 12, "months": m % 12, "days": (q - add_months(p, m)) // DAY, "total_days": (q - p) // DAY}


assert aged("2000-02-29", "2023-02-28") == {"years": 23, "months": 0, "days": 0, "total_days": 8400}
for _a in [
        ["2000-02-29", "2023-02-28"], ["2000-02-29", "2023-02-27"], ["2000-02-29", "2024-02-28"], ["2000-02-29", "2024-02-29"], ["2024-01-31", "2024-03-01"],
        ["2023-01-31", "2023-03-01"], ["2024-01-31", "2024-02-29"], ["1990-05-15", "2024-05-14"], ["1990-05-15", "2024-05-15"], ["1990-05-15", "2024-05-16"],
        ["2024-01-01", "2024-01-01"], ["2024-01-01T23:00", "2024-01-01T01:00"], ["2024-01-01T23:00Z", "2024-02-01T00:00+14:00"], ["2024-01-01T23:00Z", "2024-02-01"],
        ["0001-01-01", "9999-12-31"], ["1999-12-31", "2000-01-01"], ["2023-12-31", "2024-02-29"], ["1900-02-28", "2000-02-29"], ["19870312", "2024-W01-1"],
        ["2024-01-02", "2024-01-01"], ["2024-01-02T00:00", "2024-01-01T23:59"], ["9999-12-31", "0001-01-01"]]:
    case("date.age", _a, aged)
for _i in range(20):
    _a = sorted([rand_date(_rng), rand_date(_rng)])
    case("date.age", [date_text(_rng, x) for x in _a], aged)

# ==========================================================================
# Day operations
# ==========================================================================


def iso_text(ordinal):
    if not 1 <= ordinal <= DAYS:
        raise Out
    return date.fromordinal(ordinal).isoformat()


def weekday_no(w):
    if isinstance(w, str):
        return next(i for i, name in enumerate(NAMES, 1) if w.lower() in (name.lower(), name[:3].lower()))
    if not 1 <= w <= 7:
        raise Out
    return int(w)


def next_weekday(s, w, count=1):
    d, w = day_of(s), weekday_no(w)
    if count == 0:
        raise Out
    step = 1 if count > 0 else -1
    n = d.toordinal() + step
    while (n - 1) % 7 + 1 != w:             # 0001-01-01 is a Monday
        n += step
    return iso_text(n + step * 7 * (abs(int(count)) - 1))


def nth_weekday(y, m, w, n):
    w = weekday_no(w)
    if not 1 <= y <= 9999 or not 1 <= m <= 12:
        raise Out
    hits = [k for k in range(1, calendar.monthrange(int(y), int(m))[1] + 1) if date(int(y), int(m), k).isoweekday() == w]
    if n == 0 or abs(n) > len(hits):
        raise Out
    return date(int(y), int(m), hits[int(n) - (n > 0)]).isoformat()


def iso_week(s):
    i = day_of(s).isocalendar()
    return {"year": i[0], "week": i[1], "weekday": i[2]}


def from_iso_week(y, w, wd=1):
    wd = weekday_no(wd)
    try:
        return date.fromisocalendar(int(y), int(w), wd).isoformat()
    except (ValueError, OverflowError):
        raise Out from None


def day_of_year(s):
    d = day_of(s)
    return sum(calendar.monthrange(d.year, m)[1] for m in range(1, d.month)) + d.day


def from_day_of_year(y, n):
    if not 1 <= y <= 9999 or not 1 <= n <= (366 if calendar.isleap(int(y)) else 365):
        raise Out
    return iso_text(date(int(y), 1, 1).toordinal() + int(n) - 1)


def month_end(s):
    d = day_of(s)
    return d.replace(day=calendar.monthrange(d.year, d.month)[1]).isoformat()


assert date(1, 1, 1).isoweekday() == 1 and nth_weekday(2024, 11, "Thu", 4) == "2024-11-28" and next_weekday("2024-02-29", 4) == "2024-03-07"
DAY_TEXTS = ["0001-01-01", "9999-12-31", "2024-02-29", "1900-02-28", "1900-03-01", "2000-02-29", "2024-12-31", "2023-12-31", "2021-01-03", "2020-W53-7",
             "2024W011", "2024366", "2023365", "2016-01-03T23:59:59+14:00", "2016-01-04T00:00-12:00", "2024-02-29T23:59:59.999999999", "1582-10-05", "2100-02-28T12:00Z",
             "9999-12-01", "0001-02-01", "2018-12-30", "2018-12-31", "2024-04-30"]
for _s in DAY_TEXTS + [rand_text(_rng) for _ in range(12)]:
    add("date.weekday", [_s], NAMES[day_of(_s).weekday()])
    add("date.iso_week", [_s], iso_week(_s))
    add("date.day_of_year", [_s], day_of_year(_s))
    add("date.month_end", [_s], month_end(_s))
for _m in range(1, 13):
    add("date.month_end", [f"2023-{_m:02d}-01"], month_end(f"2023-{_m:02d}-01"))

for _w in [1, 2, 3, 4, 5, 6, 7, 4.0] + NAMES + ["thu", "THU", "tHuRsDaY", "MON", "sun"]:
    case("date.next_weekday", ["2024-02-29", _w], next_weekday)
for _a in [
        ["2024-02-29", "Thu", -1], ["2024-02-29", 5, -1], ["2024-02-29", 4, 2], ["2024-02-29", 4, -2.0], ["2024-02-29T23:59-12:00", 5, 1], ["2024-02-29", 1, 53],
        ["9999-12-24", 5], ["9999-12-31", 5], ["9999-12-30", "Fri"], ["0001-01-08", 1, -1], ["0001-01-01", "mon", -1], ["0001-01-01", 7], ["0001-01-01", 5, 521722],
        ["0001-01-01", 5, 521723], ["9999-12-31", 1, -521722], ["9999-12-31", 1, -521723], ["2024-02-29", 3, 0], ["2024-02-29", 3, 1e15], ["2024-02-29", 3, -1e300],
        ["2024-02-29", 3, 9007199254740993]]:
    case("date.next_weekday", _a, next_weekday)
for _i in range(20):
    case("date.next_weekday", [rand_text(_rng), _rng.choice([_rng.randint(1, 7), _rng.choice(NAMES)[:3]]), _rng.choice([1, -1, _rng.randint(2, 400), -_rng.randint(2, 400)])],
         next_weekday)

for _n in (-6, -5, -4, -2, -1, 0, 1, 2, 4, 5, 6):
    case("date.nth_weekday", [2024, 2, "Thursday", _n], nth_weekday)             # five Thursdays
    case("date.nth_weekday", [2024, 2, 5, _n], nth_weekday)                      # four Fridays
for _a in [
        [1, 1, 1, 1], [1, 1, 7, 1], [9999, 12, 5, -1], [9999, 12, 5, 5], [9999, 12, 6, 5], [2024, 11, "thu", 4], [2024, 5, "MON", -1], [2024.0, 9.0, 1.0, 1.0],
        [1900, 2, 3, 5], [2000, 2, 2, 5], [2024, 0, 1, 1], [2024, 13, 1, 1], [2024, -1, 1, 1], [0, 1, 1, 1], [10000, 1, 1, 1], [-5, 1, 1, 1], [2024, 1, 1, 1e300],
        [1e300, 1, 1, 1], [2024, 1e300, 1, 1], [2024, 1, 1, -1e15]]:
    case("date.nth_weekday", _a, nth_weekday)
for _i in range(20):
    case("date.nth_weekday", [_rng.randint(1, 9999), _rng.randint(1, 12), _rng.randint(1, 7), _rng.choice([1, 2, 3, 4, 5, -1, -2, -3, -4, -5])], nth_weekday)

for _a in [
        [2024, 9, 4], [2024, 1], [2020, 53, 7], [2020, 53, "Fri"], [2021, 53], [2021, 53, 1], [2026, 53], [2015, 53, "sunday"], [2009, 1, 1], [2009, 53, 7],
        [1, 1, 1], [1, 1], [9999, 52, 5], [9999, 52, "Sat"], [9999, 53], [2024, 0], [2024, -1], [2024, 54], [0, 1], [10000, 1], [2024.0, 9.0, 4.0], [2024, 1e300], [1e300, 1]]:
    case("date.from_iso_week", _a, from_iso_week)
for _i in range(25):
    case("date.from_iso_week", [_rng.randint(1, 9998), _rng.choice([1, 52, 53, _rng.randint(1, 52)]), _rng.choice([1, 7, _rng.randint(1, 7), _rng.choice(NAMES)])], from_iso_week)

for _a in [
        [2024, 60], [2023, 60], [2024, 366], [2023, 366], [2023, 365], [1900, 366], [2000, 366], [2100, 60], [1, 1], [9999, 365], [9999, 366], [2024, 0], [2024, -1],
        [2024, 367], [0, 1], [10000, 1], [2024.0, 1.0], [2024, 1e300], [-1e300, 1]]:
    case("date.from_day_of_year", _a, from_day_of_year)
for _i in range(20):
    case("date.from_day_of_year", [_rng.randint(1, 9999), _rng.choice([59, 60, 61, 365, 366, _rng.randint(1, 365)])], from_day_of_year)

# --- working days -------------------------------------------------------------------------------------


def free_days(holidays, weekend):
    off = {weekday_no(w) for w in weekend}
    return off, sorted({x for x in (day_of(h).toordinal() for h in holidays) if (x - 1) % 7 + 1 not in off})


def count_days(lo, hi, off, hol):
    """Working days with lo <= day <= hi (ordinals): the days of each working weekday, less the holidays."""
    n = 0
    for w in range(1, 8):
        if w not in off:
            n += len(range(lo + (w - 1 - (lo - 1)) % 7, hi + 1, 7))
    return n - (bisect_left(hol, hi + 1) - bisect_left(hol, lo))


def business_days(s, e, holidays=(), weekend=(6, 7)):
    a, b = day_of(s).toordinal(), day_of(e).toordinal()
    if b < a:
        raise Out
    return count_days(a, b, *free_days(holidays, weekend))


def add_business(s, count, holidays=(), weekend=(6, 7)):
    a = day_of(s).toordinal()
    off, hol = free_days(holidays, weekend)
    if len(off) == 7:
        raise Out
    if count == 0:
        return iso_text(a)
    if count > 0:                           # smallest day with count working days in (start, day]
        lo, hi = a + 1, DAYS
        if count_days(lo, hi, off, hol) < count:
            raise Out
        while lo < hi:
            mid = (lo + hi) // 2
            lo, hi = (lo, mid) if count_days(a + 1, mid, off, hol) >= count else (mid + 1, hi)
        return iso_text(lo)
    lo, hi = 1, a - 1
    if hi < 1 or count_days(lo, hi, off, hol) < -count:
        raise Out
    while lo < hi:
        mid = (lo + hi + 1) // 2
        lo, hi = (mid, hi) if count_days(mid, a - 1, off, hol) >= -count else (lo, mid - 1)
    return iso_text(lo)


def _walk_check(rng):
    """The two functions above against a walk one day at a time."""
    for _ in range(40):
        a = rng.randint(700000, 800000)
        weekend = rng.sample(range(1, 8), rng.randint(0, 5))
        hol = [date.fromordinal(a + rng.randint(-60, 60)).isoformat() for _ in range(rng.randint(0, 40))]
        s = date.fromordinal(a).isoformat()

        def works(n):
            d = date.fromordinal(n)
            return d.isoweekday() not in weekend and d.isoformat() not in hol
        length = rng.randint(0, 80)
        assert business_days(s, date.fromordinal(a + length).isoformat(), hol, weekend) == sum(works(a + i) for i in range(length + 1))
        for step in (1, -1):
            k = rng.randint(1, 40)
            n, left = a, k
            while left:
                n += step
                left -= works(n)
            assert add_business(s, step * k, hol, weekend) == date.fromordinal(n).isoformat()


_walk_check(random.Random(22201))
KR = ["2024-01-01", "2024-02-09", "2024-02-10", "2024-02-11", "2024-02-12", "2024-03-01", "2024-04-10", "2024-05-05", "2024-05-06", "2024-05-15", "2024-06-06",
      "2024-08-15", "2024-09-16", "2024-09-17", "2024-09-18", "2024-10-03", "2024-10-09", "2024-12-25"]
MIXED = ["20240101", "2024-W07-1", "2024W064", "2024-060", "2024061", "2024-04-10T23:00-12:00", "2024-04-10", "2024-04-10 00:00", "2024-02-10"]
LONG = [(date(2000, 1, 1) + timedelta(i)).isoformat() for i in range(10000)]      # up to 2027-05-18
_rng.shuffle(LONG)
SOME = [(date(2000, 1, 1) + timedelta(_rng.randint(0, 9999))).isoformat() for _ in range(1500)]      # with duplicates
for _a in [
        ["2024-01-01", "2024-12-31"], ["2024-01-01", "2024-12-31", KR], ["2024-01-01", "2024-12-31", []], ["2024-01-01", "2024-12-31", KR, [6, 7]],
        ["2024-01-01", "2024-12-31", KR, []], ["2024-01-01", "2024-12-31", [], []], ["2024-01-01", "2024-12-31", MIXED], ["2024-01-01", "2024-12-31", KR + KR + MIXED],
        ["2024-01-01", "2024-12-31", KR, ["Fri", "saturday"]], ["2024-01-01", "2024-12-31", [], [7]], ["2024-01-01", "2024-12-31", [], [7, "Sun", "SUNDAY", 7.0]],
        ["2024-01-01", "2024-12-31", KR, [1, 2, 3, 4, 5, 6]], ["2024-01-01", "2024-12-31", KR, [1, 2, 3, 4, 5, 6, 7]], ["2024-03-01", "2024-03-01"],
        ["2024-03-02", "2024-03-02"], ["2024-03-02", "2024-03-03"], ["2024-03-01", "2024-03-01", ["2024-03-01"]], ["2024-03-01", "2024-03-04", ["2024-03-02"]],
        ["2024-03-01T23:00", "2024-03-01T01:00"], ["2024-03-01T23:00Z", "2024-03-04"], ["0001-01-01", "9999-12-31"], ["0001-01-01", "9999-12-31", KR],
        ["0001-01-01", "9999-12-31", ["0001-01-01", "9999-12-31"]], ["0001-01-01", "9999-12-31", [], []], ["2024-05-01", "2024-05-31", ["2023-05-01", "2025-05-01"]],
        ["1999-12-01", "2030-12-31", LONG], ["1999-12-01", "2030-12-31", LONG, []], ["1999-12-01", "2030-12-31", SOME], ["2010-01-01", "2015-06-30", SOME, ["Sun"]],
        ["2024-01-02", "2024-01-01"], ["9999-12-31", "0001-01-01"]]:
    case("date.business_days", _a, business_days)
for _a in [
        ["2024-02-29", 1], ["2024-02-29", 2], ["2024-02-29", -1], ["2024-03-02", 1], ["2024-03-02", -1], ["2024-03-02", 0], ["2024-03-01", 0, ["2024-03-01"]],
        ["2024-02-08", 1, KR], ["2024-02-13", -1, KR], ["2024-01-01", 250, KR], ["2024-12-31", -250, KR], ["2024-01-01", 10.0, []], ["2024-01-01", 10, KR, []],
        ["2024-01-01", 3, KR, ["mon", "Tue", 3, 4, 5, 6]], ["2024-01-01", -3, [], [7]], ["2024-01-01", 5, MIXED], ["2024-02-29T23:59+09:00", 1], ["2024-W09-4", 5],
        ["2000-01-01", 1, LONG], ["1999-12-31", 5, LONG], ["2027-05-20", -5, LONG], ["2005-05-05", 1000, SOME], ["2020-05-05", -1000, SOME, [5, 6]],
        ["0001-01-01", 2608613], ["0001-01-01", 2608614], ["9999-12-31", -2608613], ["9999-12-31", -2608614], ["9999-12-31", 1], ["9999-12-30", 1], ["0001-01-01", -1],
        ["0001-01-01", 3652058, [], []], ["0001-01-01", 3652059, [], []], ["2024-01-01", 1, [], [1, 2, 3, 4, 5, 6, 7]], ["2024-01-01", -1, [], [*NAMES]],
        ["2024-01-01", 1e15], ["2024-01-01", -1e300], ["2024-01-01", 9007199254740993, [], [7]]]:
    case("date.add_business_days", _a, add_business)
assert business_days("0001-01-01", "9999-12-31") == 2608615                      # 2608614 + 1: from a Monday to a Friday
for _i in range(16):
    _d = rand_date(_rng)
    _o = _d.toordinal()
    _e = min(DAYS, _o + _rng.randint(0, 900))
    _h = [date_text(_rng, date.fromordinal(max(1, min(DAYS, _o + _rng.randint(-300, 900))))) for _ in range(_rng.randint(0, 25))]
    _w = _rng.choice([[6, 7], [5, 6], ["Sun"], [], _rng.sample(range(1, 8), 3)])
    case("date.business_days", [date_text(_rng, _d), date.fromordinal(_e).isoformat(), _h, _w], business_days)
    case("date.add_business_days", [date_text(_rng, _d), _rng.choice([-1, 1]) * _rng.randint(1, 500), _h, _w], add_business)

# --- Easter -------------------------------------------------------------------------------------------


def _western():
    """Epacts, not a closed formula. Golden number 1 has epact 1 in 1583-1699; a century year that is no leap year
    lowers all epacts by 1 (solar equation); in 1800, 2100, .. 3900, then 4300 .. (eight steps in 2500 years) they
    rise by 1 (lunar equation)."""
    lunar, y = set(), 1800
    while y < 10000:
        lunar |= {y + 300 * i for i in range(8)}
        y += 2500
    out, base = {}, 1
    for y in range(1583, 10000):
        if y % 100 == 0:
            base += (y in lunar) - (not calendar.isleap(y))
        golden = y % 19 + 1
        e = (base + 11 * (golden - 1)) % 30
        # new moon of epact e on 31 - e March; the 14th day of the moon is 13 days later, not before 21 March
        full = 31 - e + 13
        if full < 21:                       # next moon: 30 days, or 29 for epact 24 and, with golden number > 11, 25
            full += 29 if e == 24 or e == 25 and golden > 11 else 30
        n = date(y, 3, 1).toordinal() - 1 + full + 1
        while n % 7:                        # ordinals divisible by 7 are Sundays
            n += 1
        out[y] = date.fromordinal(n).isoformat()
    return out


def _orthodox():
    """Julian Easter: full moons (days of March, old style) of the 19 golden numbers, counted in Julian years."""
    moons = [36, 25, 44, 33, 22, 41, 30, 49, 38, 27, 46, 35, 24, 43, 32, 21, 40, 29, 48]
    # 5 October 1582 (Julian) = 15 October 1582; 1 March 1583 (Julian) is 27 + 30 + 31 + 31 + 28 days later
    first = date(1582, 10, 15).toordinal() + 27 + 30 + 31 + 31 + 28
    out = {}
    for y in range(1583, 10000):
        n = first - 1 + moons[y % 19] + 1
        while n % 7:
            n += 1
        out[y] = date.fromordinal(n).isoformat()
        first += 366 if (y + 1) % 4 == 0 else 365
    return out


WEST, EAST = _western(), _orthodox()
assert date(2024, 3, 31).toordinal() % 7 == 0
for _s in ("1818-03-22", "1943-04-25", "1954-04-18", "1981-04-19", "2000-04-23", "2008-03-23", "2016-03-27", "2019-04-21", "2023-04-09", "2024-03-31",
           "2025-04-20", "2026-04-05", "2038-04-25"):
    assert WEST[int(_s[:4])] == _s, _s
for _s in ("2000-04-30", "2008-04-27", "2016-05-01", "2019-04-28", "2021-05-02", "2023-04-16", "2024-05-05", "2025-04-20", "2026-04-12"):
    assert EAST[int(_s[:4])] == _s, _s
assert {_d[5:] for _d in WEST.values()} == {(date(2001, 3, 22) + timedelta(_i)).isoformat()[5:] for _i in range(35)}

for _y in [1583, 1584, 1598, 1599, 1600, 1609, 1666, 1699, 1700, 1799, 1800, 1818, 1886, 1899, 1900, 1943, 1954, 1981, 1999, 2000, 2008, 2016, 2019, 2023, 2024, 2025,
           2026, 2027, 2038, 2049, 2076, 2099, 2100, 2106, 2199, 2200, 2285, 2299, 2300, 2399, 2400, 3000, 3900, 4000, 4099, 4100, 4200, 4300, 4999, 5000, 6400, 6800,
           8000, 8999, 9000, 9999] + sorted(_rng.sample(range(1583, 10000), 8)):
    add("date.easter", [_y] if _y % 2 else [_y, "western"], WEST[_y])
    if _y < 2101 or _y % 2:
        add("date.easter", [_y, "orthodox"], EAST[_y])
add("date.easter", [2024.0], WEST[2024])

# ==========================================================================
# Julian day, Unix time, offsets
# ==========================================================================


def julian(s):
    return Fr(utc(read(s)), DAY) + Fr(3442851, 2)                                # 0001-01-01T00:00 is 1721425.5


def from_julian(x):
    ms = nearest(x, 86400000) - 3442851 * 43200000
    return show(ms * 10 ** 6, True)


def unix(s):
    return Fr(utc(read(s)) - EPOCH * DAY, SEC)


def from_unix(x, z="Z"):
    n = nearest(x, 10 ** 6) * 1000 + EPOCH * DAY
    off = offset_of(z)
    if not 0 <= n < TOP and 0 <= n + off * 60 * SEC < TOP:
        raise Skip                          # inside the calendar only as local time
    return show(n + off * 60 * SEC, True, off)


def to_offset(s, z):
    i, off = read(s), offset_of(z)
    if i[2] is None:
        raise Out
    return show(utc(i) + off * 60 * SEC, True, off)


assert julian("2000-01-01T12:00") == 2451545 and julian("1858-11-17") == Fr(4800001, 2) and from_julian(2451545) == "2000-01-01T12:00:00"
assert unix("2001-09-09T01:46:40Z") == 10 ** 9 and from_unix(-0.5) == "1969-12-31T23:59:59.5Z"
for _s in ["2000-01-01T12:00", "2000-01-01T12:00Z", "2000-01-01T21:00+09:00", "2000-01-01", "2000-01-01T00:00", "1858-11-17", "1970-01-01", "0001-01-01", "0001-01-01T12:00",
           "9999-12-31", "9999-12-31T23:59:59.999999999", "9999-12-31T12:00", "1970-01-01T00:00:00.5", "1969-12-31T23:59:59", "1969-12-31T23:59:59.999999999Z",
           "1970-01-01T00:00:00.000000001", "1970-01-01T09:00+09:00", "1970-01-01T00:00+09:00", "2038-01-19T03:14:07Z", "2038-01-19T03:14:08Z", "2024-02-29T10:30:15.123456789",
           "2024-W09-4", "2024060T06:00", "1582-10-15", "2016-12-31T23:59:59Z", "2017-01-01T00:00Z", "2024-02-29T00:00-23:59", "1900-01-01T00:00:00.1", "1957-10-04T19:28:34Z"]:
    case("date.julian_day", [_s], julian)
    case("date.to_unix", [_s], unix)
for _i in range(14):
    case("date.julian_day", [rand_text(_rng)], julian)
    case("date.to_unix", [rand_text(_rng)], unix)
    _y = _rng.randint(1900, 2100)
    case("date.to_unix", [rand_text(_rng, time=True, lo=date(_y, 1, 1).toordinal(), hi=date(_y, 12, 31).toordinal())], unix)

for _x in [2451545, 2451545.0, 2451544.5, 2451545.25, 1721425.5, 1721426, 5373484, 5373484.499, 5373484.25, 2400000.5, 2440587.5, 2460370.9375, 2460370.1, 2451545.000001,
           2299160.5, 2460000.123456, 2451544.9999999, 2451544.99999, 2459945.500012, 5373484.5, 1721425.4, 1721424, 0, -1, -1000.5, 5373485, 1e7, 1e300, -1e300, 0.5]:
    case("date.from_julian_day", [_x], from_julian)
for _i in range(15):
    case("date.from_julian_day", [round(_rng.uniform(1721425.5, 5373484.5), _rng.randint(0, 9))], from_julian)

for _a in [
        [0], [0.0], [-1], [1], [-0.5], [0.5], [0.1], [-0.1], [1e-6], [-1e-6], [1e-7], [0.0000014], [1e9], [1700000000], [1700000000.123456], [1700000000.5, "+09:00"],
        [1709170200, "-05:30"], [0, "Z"], [0, "+00:00"], [0, "-00:00"], [0, "+23:59"], [0, "-23:59"], [0, "+05:45"], [0, "-00:01"], [2147483647], [2147483648], [-2147483649],
        [1234567890.999999], [-1234567890.000001], [-62135596800], [-62135596800, "+09:00"], [-62135596799.5], [253402300799], [253402300799, "-12:00"], [253402300799.5],
        [86400, "+14:00"], [86399.9999999, "Z"], [-86400.25, "-08:00"], [951782400], [4107542400], [1e11], [-1e10, "+01:00"],
        [253402300800], [-62135596801], [-62135596800, "-00:01"], [253402300799, "+00:01"], [1e12], [-1e12], [1e300], [-1e300, "+09:00"], [1e18]]:
    case("date.from_unix", _a, from_unix)
for _i in range(25):
    _x = _rng.choice([_rng.randint(-62135596800, 253402300799), round(_rng.uniform(-4e9, 4e9), _rng.randint(0, 6)), round(_rng.uniform(-1e6, 1e6), 6)])
    case("date.from_unix", [_x] + _rng.choice([[], [_rng.choice(OFFSETS)], [_rng.choice(OFFSETS)]]), from_unix)

for _a in [
        ["2024-02-29T23:30Z", "+09:00"], ["2024-03-01T08:30+09:00", "Z"], ["2024-03-01T08:30+09:00", "+00:00"], ["2024-03-01T08:30+09:00", "-00:00"], ["2024-12-31T20:00-05:00", "+14:00"],
        ["2024-01-01T00:00+14:00", "-12:00"], ["2024-01-01T00:00Z", "Z"], ["2024-01-01T00:00:00.123456789Z", "+05:45"], ["2024-01-01T12:00+23:59", "-23:59"],
        ["2024-01-01T12:00-23:59", "+23:59"], ["2023-02-28 23:59:59.5Z", "+00:01"], ["2024060T23:59:59Z", "+00:01"], ["2024-W01-1T00:00Z", "-00:01"], ["2024-01-01T00:00+01:00", "+01:00"],
        ["0001-01-01T00:00Z", "+01:00"], ["9999-12-31T23:59Z", "-01:00"], ["0001-01-01T12:00Z", "-12:00"],
        ["0001-01-01T00:00Z", "-01:00"], ["9999-12-31T23:59Z", "+00:01"], ["9999-12-31T23:30-00:00", "+01:00"],
        ["2024-01-01", "+09:00"], ["2024-01-01T00:00", "+09:00"], ["2024-01-01T00:00", "Z"]]:
    case("date.to_offset", _a, to_offset)
for _i in range(20):
    case("date.to_offset", [rand_text(_rng, zone=True), _rng.choice(OFFSETS)], to_offset)

# ==========================================================================
# Durations
# ==========================================================================
WORDS = {
    604800: ["w", "week", "weeks"], 86400: ["d", "day", "days"], 3600: ["h", "hr", "hrs", "hour", "hours"], 60: ["m", "min", "mins", "minute", "minutes"],
    1: ["s", "sec", "secs", "second", "seconds"], Fr(1, 1000): ["ms", "millisecond", "milliseconds"]}


def case_dur(s, q):
    num("date.duration_parse", [s], Fr(q))


for _s, _q in [
        ("P1DT2H30M", 95400), ("PT1.5H", 5400), ("PT1,5H", 5400), ("P2W", 1209600), ("-P2W", -1209600), ("+P2W", 1209600), ("P0.5W", 302400), ("P1D", 86400), ("P1.5D", 129600),
        ("P0D", 0), ("PT0S", 0), ("-PT0S", 0), ("PT1M", 60), ("PT1H1S", 3601), ("P1DT1S", 86401), ("PT36H", 129600), ("PT90M", 5400), ("PT0.1S", "0.1"), ("PT0.000000001S", "1e-9"),
        ("-PT0.000000001S", "-1e-9"), ("P10DT23H59M59.999999999S", "950399.999999999"), ("PT999999999999S", 999999999999), ("PT999999999999.999999999S", "999999999999.999999999"),
        ("P999999999999D", 999999999999 * 86400), ("P999999999999W", 999999999999 * 604800), ("PT1H0.5M", 3630), ("P01DT02H03M04S", 93784), ("PT0H0M0.25S", "0.25"), ("PT2.000S", 2),
        ("-P1DT12H", -129600), ("PT0.3M", 18), ("PT0.1H", 360), ("PT0.01M", "0.6")]:
    assert Fr(_q) == iso_duration(_s)[1], _s
    case_dur(_s, _q)
for _s, _q in [
        ("1:30:00", 5400), ("0:00:00", 0), ("00:00:01", 1), ("26:03:04.5", "93784.5"), ("-26:03:04.5", "-93784.5"), ("+1:00:00", 3600), ("0:59:59", 3599), ("0:00:59.999999999", "59.999999999"),
        ("100:00:00", 360000), ("123456789012:00:00", 123456789012 * 3600), ("0000:00:10", 10), ("-0:00:00.001", "-0.001"), ("9:05:07.10", "32707.1"),
        ("1 h 30 min", 5400), ("2d 4h", 187200), ("1.5 hours", 5400), ("1 hour, 30 minutes", 5400), ("1h30m", 5400), ("1h30min15s", 5415), ("1 w 2 d 3 h 4 min 5 s 6 ms", "788645.006"),
        ("1w2d3h4m5s6ms", "788645.006"), ("1 Week, 2 Days, 3 Hours, 4 Minutes, 5 Seconds, 6 Milliseconds", "788645.006"), ("-1 h 30 min", -5400), ("+2 d", 172800), ("-90s", -90),
        ("500 ms", "0.5"), ("1500ms", "1.5"), ("0.5 ms", "0.0005"), ("1 d 1 s", 86401), ("1 d,1 s", 86401), ("90 min", 5400), ("1 h 90 min", 9000), ("0 s", 0), ("0 d 0 h", 0),
        ("1 H 1 M 1 S", 3661), ("1 HR 2 MINS 3 SECS", 3723), ("2 weeks", 1209600), ("0.1 s", "0.1"), ("0.7 min", 42), ("1 h 0.000000001 s", "3600.000000001"),
        ("999999999999 s", 999999999999), ("999999999999 ms", "999999999.999"), ("1 day 12.25 hours", 130500), ("3.000 d", 259200), ("007 s", 7), ("1 MS", "0.001"),
        ("0.000000001 ms", "1e-12")]:
    case_dur(_s, _q)
for _v, _ws in WORDS.items():
    for _j, _w in enumerate(_ws):
        case_dur(f"3{' ' * (_j % 2)}{_w}", 3 * Fr(_v))
        case_dur(f"-2.5 {_w.upper() if _j % 2 else _w.title()}", Fr(-5, 2) * Fr(_v))
for _i in range(18):
    _keep = sorted(_rng.sample(range(6), _rng.randint(1, 4)))
    _vals = [str(_rng.choice([0, _rng.randint(1, 60), _rng.randint(1, 5000)])) for _ in _keep]
    if _rng.random() < 0.5:
        _vals[-1] += "." + "".join(_rng.choice("0123456789") for _ in range(_rng.randint(1, 9)))
    _k = _rng.choice(["", "", "-", "+"])
    _q = sum(Fr(v) * Fr(list(WORDS)[j]) for v, j in zip(_vals, _keep)) * (-1 if _k == "-" else 1)
    _glue = _rng.choice(["", " ", ", ", ","])
    case_dur(_k + _glue.join(v + _rng.choice(["", " "]) + _rng.choice(list(WORDS.values())[j]) for v, j in zip(_vals, _keep)), _q)
for _i in range(10):
    _h, _m, _s, _f = _rng.choice([0, 7, _rng.randint(0, 10 ** 6)]), _rng.randint(0, 59), _rng.randint(0, 59), _rng.randint(0, 10 ** 9 - 1)
    _k = _rng.choice(["", "-"])
    case_dur(f"{_k}{_h}:{_m:02d}:{_s:02d}.{_f:09d}", (_h * 3600 + _m * 60 + _s + Fr(_f, SEC)) * (-1 if _k else 1))
    _t = f"{_k}P{_h}DT{_m}M{_s}.{_f:09d}S"
    case_dur(_t, iso_duration(_t)[1])


def dur_text(x, style="text"):
    if abs(x) > 1e12:
        raise Out
    us = nearest(x, 10 ** 6)
    if us == 0 and x < 0:
        raise Skip
    k, us = "-" if us < 0 else "", abs(us)
    s, f = divmod(us, 10 ** 6)
    frac = f".{f:06d}".rstrip("0") if f else ""
    if style == "clock":
        return f"{k}{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}{frac}"
    d, h, m, sec = s // 86400, s // 3600 % 24, s // 60 % 60, f"{s % 60}{frac}"
    if style == "iso":
        t = (f"{h}H" if h else "") + (f"{m}M" if m else "") + (f"{sec}S" if sec != "0" else "")
        return k + "P" + (f"{d}D" if d else "") + ("T" + t if t else "") if us else "PT0S"
    return k + " ".join(f"{v} {u}" for v, u in ((d, "d"), (h, "h"), (m, "min"), (sec, "s")) if v not in (0, "0")) if us else "0 s"


assert [dur_text(93784.5, s) for s in ("text", "iso", "clock")] == ["1 d 2 h 3 min 4.5 s", "P1DT2H3M4.5S", "26:03:04.5"]
for _j, _x in enumerate([
        93784.5, -93784.5, 0, 0.0, 1, 59, 60, 61, 3599, 3600, 3601, 86399, 86400, 86401, 90000, 86460, 0.5, 0.1, 0.000001, 1e-7, 0.0000014, 0.9999999, 59.9999999, 3599.9999996,
        86399.9999999, -86399.9999999, 1.10, 10.01, 604800, 1e6, 1e9, 1e12, -1e12, 999999999999, 123456789.123456, 1234567.891, -0.25, -60, -3600.5, 2.0000004, 31556952,
        1000000000001, 1e13, -1e13, 1e300, -1e300, math.nextafter(1e12, 2e12)]):
    for _st in ("text", "iso", "clock") if _j < 14 else ("text", "iso", "clock")[_j % 3:][:1]:
        case("date.duration_format", [_x] if _st == "text" and _j % 2 else [_x, _st], dur_text)
for _i in range(18):
    _x = _rng.choice([_rng.randint(0, 10 ** 6), round(10 ** _rng.uniform(-6, 9), _rng.randint(0, 6)), 86400 * _rng.randint(1, 99) + _rng.randint(0, 59) * 60]) * _rng.choice([1, 1, -1])
    case("date.duration_format", [_x, _rng.choice(["text", "iso", "clock"])], dur_text)

# ==========================================================================
# ERRORS
# ==========================================================================
_T = "2024-02-29"
GOOD = {                                    # the longest valid request, and how many arguments are required
    "date.parse": ([_T], 1), "date.format": ([_T, "%Y"], 2), "date.add": ([_T, 1, "day"], 2), "date.diff": ([_T, "2024-03-01", "day"], 2),
    "date.age": ([_T, "2024-03-01"], 2), "date.weekday": ([_T], 1), "date.next_weekday": ([_T, 1, 1], 2), "date.nth_weekday": ([2024, 2, 1, 1], 4),
    "date.iso_week": ([_T], 1), "date.from_iso_week": ([2024, 9, 4], 2), "date.day_of_year": ([_T], 1), "date.from_day_of_year": ([2024, 60], 2),
    "date.month_end": ([_T], 1), "date.business_days": ([_T, "2024-03-08", ["2024-03-01"], [6, 7]], 2),
    "date.add_business_days": ([_T, 3, ["2024-03-01"], [6, 7]], 2), "date.easter": ([2024, "western"], 1), "date.julian_day": ([_T], 1),
    "date.from_julian_day": ([2451545], 1), "date.to_unix": ([_T], 1), "date.from_unix": ([0, "Z"], 1), "date.to_offset": (["2024-02-29T10:30Z", "+09:00"], 2),
    "date.duration_parse": (["PT1H"], 1), "date.duration_format": ([90, "text"], 1)}
assert len(GOOD) == 23 and {c[0] for c in CASES} == set(GOOD)
WEEKDAY_ARG = {"date.next_weekday": 1, "date.nth_weekday": 2, "date.from_iso_week": 2}
AMOUNT = ("date.add", 1)                    # number or string
NUMBER_ONLY = {("date.from_julian_day", 0), ("date.from_unix", 0), ("date.duration_format", 0), AMOUNT}     # may be a fraction


def bad(op, pos, v, code):
    args = list(GOOD[op][0])
    args[pos] = v
    ERRORS.append((op, args, code))


for _op, (_good, _need) in GOOD.items():
    ERRORS += [(_op, [], "ARG"), (_op, _good + [1], "ARG")]
    if _need > 1:
        ERRORS.append((_op, _good[:_need - 1], "ARG"))
    for _i, _v in enumerate(_good):
        _wd = WEEKDAY_ARG.get(_op) == _i
        if isinstance(_v, str):
            _pool = [20240229, True, [_v]]
        elif isinstance(_v, list):
            _pool = [_T, 6, True]
        elif _wd or (_op, _i) == AMOUNT:
            _pool = [True, [1], {"a": 1}]
        else:
            _pool = ["1", True, [1]]
        for _x in _pool:
            bad(_op, _i, _x, "TYPE")
        if _i < _need:
            bad(_op, _i, None, "TYPE")
        if isinstance(_v, int) and (_op, _i) not in NUMBER_ONLY:
            bad(_op, _i, 1.5, "TYPE")
for _u in ("month", "year", "months", "years"):
    ERRORS += [("date.add", [_T, 1.5, _u], "TYPE"), ("date.add", [_T, -0.5, _u], "TYPE")]
for _op in ("date.business_days", "date.add_business_days"):
    for _x in (20240301, True, None, ["2024-03-01"]):
        bad(_op, 2, ["2024-03-01", _x], "TYPE")
    for _x in (True, None, [6], 6.5):
        bad(_op, 3, [7, _x], "TYPE")
    for _x in (0, 8, -1, 1e300):
        bad(_op, 3, [7, _x], "DOMAIN")
    for _x in ("Su", "Sund", "", "weekend", "6", " Sun"):
        bad(_op, 3, [7, _x], "NAME")
    for _x in ("2024-02-30", "2024-3-1", "", "Christmas"):
        bad(_op, 2, ["2024-03-01", _x], "DATE")
    bad(_op, 2, LONG + ["2024-03-01"], "LIMIT")
    bad(_op, 2, [_T] * 10001, "LIMIT")

# --- DATE: near misses --------------------------------------------------------------------------------
NOT_DATES = [
    "", " ", "2023-02-29", "1900-02-29", "2100-02-29", "20230229", "2024-02-30", "2024-04-31", "2024-13-01", "2024-00-10", "2024-01-00", "2024-01-32", "20241301", "2023-366",
    "2023366", "2024-000", "2024-367", "2024000", "2024-W00-1", "2024-W53-1", "2024W531", "2021-W53-1", "2020-W54-1", "2024-W09-0", "2024-W09-8", "2024W090", "2024-W09", "2024W09",
    "2024-W9-4", "2024-W094", "2024W09-4", "2024-w09-4", "2024w094", "2024-2-29", "2024-02-9", "2024-0229", "202402-29", "2024/02/29", "2024.02.29", "29-02-2024", "02/29/2024",
    "2024-02", "2024", "202402", "24-02-29", "02024-02-29", "10000-01-01", "+2024-02-29", "-2024-02-29", " 2024-02-29", "2024-02-29 ", "2024-02-29\n", "\t2024-02-29", "2024-02-29x",
    "2024-02-29T", "2024-02-29T10", "2024-02-29T1030", "20240229T103000", "2024-02-29t10:30", "2024-02-29  10:30", "2024-02-29_10:30", "2024-02-2910:30", "2024-02-29T10:30 ",
    "2024-02-29T24:00", "2024-02-29T24:00:00", "2024-02-29T10:60", "2024-02-29T23:59:60", "2024-02-29T10:30:61", "2024-02-29T1:30", "2024-02-29T10:3", "2024-02-29T10:30:5",
    "2024-02-29T10:30:", "2024-02-29T10:30:00.", "2024-02-29T10:30:00,5", "2024-02-29T10:30:00.1234567890", "2024-02-29T10:30.5", "2024-02-29T10:30:00.5.5", "2024-02-29T-1:30",
    "2024-02-29T10:30z", "2024-02-29T10:30 Z", "2024-02-29T10:30ZZ", "2024-02-29Z", "2024-02-29+09:00", "2024-02-29T10:30+0900", "2024-02-29T10:30+09", "2024-02-29T10:30+9:00",
    "2024-02-29T10:30+24:00", "2024-02-29T10:30-24:00", "2024-02-29T10:30+09:60", "2024-02-29T10:30+09:00:00", "2024-02-29T10:30+", "2024-02-29T10:30\u221205:00",
    "2024-02-29T10:30 +09:00", "2024-02-29T10:30 PM", "2024-02-29T10:30 UTC", "2024-02-29T10:30+09:00[Asia/Seoul]", "today", "now", "Feb 29 2024", "2024-Feb-29", "2024-02-29 Thu",
    "\uff12\uff10\uff12\uff14-02-29", "2024-02-\u0662\u0669", "2024-02-29T10:3\u0660", "2024\u201002\u201029", "2024-02-29\u00a010:30", "2024-02-29T10:30:00.\u0665", "1709164800"]
for _s in NOT_DATES:
    try:
        read(_s)
    except Bad:
        ERRORS.append(("date.parse", [_s], "DATE"))
    else:
        raise AssertionError(_s)
DATE_ARGS = [(op, i) for op, (good, _) in GOOD.items() for i, v in enumerate(good) if isinstance(v, str) and v[:4] == "2024" and op != "date.parse"]
assert len(DATE_ARGS) == 17
for _j, (_op, _i) in enumerate(DATE_ARGS):
    for _s in ["2023-02-29", "2024-02-29T24:00Z"] + [NOT_DATES[(_j * 9 + _q * 5) % len(NOT_DATES)] for _q in range(5)]:
        bad(_op, _i, _s, "DATE")
for _z in ("", "z", "UTC", "KST", "+0900", "+09", "+9:00", "09:00", "+24:00", "-24:00", "+09:60", "+09:00 ", " Z", "ZZ", "\u221209:00", "+09.00", "+09:0", "+\u0660\u0669:00", "+09:00:00"):
    bad("date.from_unix", 1, _z, "DATE")
    bad("date.to_offset", 1, _z, "DATE")
for _s in ("", "P", "PT", "P1DT", "-P", "1D", "P1H", "PT1D", "P1W2D", "P1D2W", "P1YT", "P1D1M", "P1M1Y", "PT1S1M", "P1DT1.5H30M", "P1.5DT1H", "PT1H1H", "P1D1D", "PT-1H", "P-1D", "--P1D",
           "P 1D", "P1X", "PD", "P1", "T1H", "1:30:00", "1 day", "1", "tomorrow", "P\u0661D", "P1D/P2D"):
    try:
        iso_duration(_s)
    except Bad:
        ERRORS.append(("date.add", [_T, _s], "DATE"))
    else:
        raise AssertionError(_s)
for _s in [
        "", " ", "P", "PT", "P1DT", "-P", "-", "+", "P1H", "PT1D", "P1W2D", "P1D2W", "P1WT1H", "PT1S1M", "P1D1D", "PT1H1H", "PT1.5H30M", "P1.5DT1H", "PT-1H", "P-1D", "--P1D", "+-P1D", "P 1D",
        "P1X", "PD", "P1", "PT1", "T1H", "PT1.5.5S", "P1D PT1H",
        "1:30", "90:00", "1:60:00", "1:00:60", "1:2:3", "1:02:3", "1:2:03", ":30:00", "1:30:", "1::30", "1:30:00:00", "1:30:00.", "1:-30:00", "--1:30:00", "1:030:00", "1:30.5:00", "1.5:30:00",
        "1", "1.5", "-5", "h", "min", "1 x", "1 fortnight", "1 hourz", "1 us", "1 \u00b5s", "1 ns", "1 h 30", "1h30", "30 min 1 h", "1 s 1 ms 1 s", "1 h 1 h", "1 h 2 hours", "1 m 1 min",
        "1 ms 1 s", "1 d 1 w", "1 h,, 30 min", "1 h, 30 min,", ", 1 h", "1 h and 30 min", "1 h; 30 min", "1 h -30 min", "1 h + 30 min", "--1 h", "one hour", "h 1", "1 h 30 min x", "1.5.5 h",
        "1e3 s", "0x10 s", "1_000 s", "1 h:30 min", "\uff11 h", "\u0661:30:00", "PT\u0661H", "inf s", "nan", "1 h PT1M", "1 h 1:00:00"]:
    ERRORS.append(("date.duration_parse", [_s], "DATE"))
for _s in ("P1Y", "P1M", "P1Y2M", "P1Y2M10DT2H30M", "-P1M", "P2Y3D", "P1MT1M", "P6MT1H"):
    ERRORS.append(("date.duration_parse", [_s], "DOMAIN"))
for _s in ("PT1234567890123S", "PT0.1234567891S", "P1234567890123D", "P1234567890123W", "1234567890123:00:00", "0:00:00.1234567890", "1234567890123 s", "1.1234567891 h", "1 h 0.1234567891 s",
           "9999999999999999999999999999999999999999 d", "-PT9999999999999H", "1 d 1234567890123 ms"):
    ERRORS.append(("date.duration_parse", [_s], "LIMIT"))

# --- NAME, DOMAIN, LIMIT ------------------------------------------------------------------------------
for _p in ("%", "%Y-%", "100%", "%q", "%e", "%U", "%W", "%w", "%s", "%Z", "%D", "%F", "%T", "%c", "%x", "%X", "%C", "%g", "%k", "%l", "%n", "%h", "%L", "%N", "% Y", "%-", "%-Y", "%-f", "%-A",
           "%-p", "%-V", "%-u", "%-G", "%-z", "%-%", "%--d", "%_d", "%0d", "%#d", "%^a", "%3f", "%:z", "%Y%%%", "%\uac00", "%-\uac00", "%P", "%v"):
    ERRORS.append(("date.format", [_T, _p], "NAME"))
for _p in ("x" * 257, "%Y" * 129, "\uac00" * 86, "%%" * 128 + "x", "x" * 100000):
    ERRORS.append(("date.format", [_T, _p], "LIMIT"))
for _s in (_T, "2024-02-29T10:30", "2024-02-29T10:30:00.5"):
    ERRORS += [("date.format", [_s, "%z"], "DOMAIN"), ("date.format", [_s, "%Y-%m-%d %H:%M%z"], "DOMAIN")]
for _u in ("", "Day", "DAYS", "d", "h", "min", "sec", "hr", "ms", "millisecond", "quarter", "decade", "dayss", "s", " day", "day ", "fortnight", "\uc77c"):
    ERRORS += [("date.add", [_T, 1, _u], "NAME"), ("date.diff", [_T, "2024-03-01", _u], "NAME")]
for _op, _i in WEEKDAY_ARG.items():
    for _x in (0, 8, -1, 70, 1e300):
        bad(_op, _i, _x, "DOMAIN")
    for _x in ("", "M", "Mo", "Tues", "Thurs", "Mond", "Mondays", "1", " Mon", "Mon ", "Mon.", "Montag", "\uc6d4", "Fr\u0131"):
        bad(_op, _i, _x, "NAME")
for _y in (1582, 1, 0, -2024, 10000, 1e300):
    ERRORS += [("date.easter", [_y], "DOMAIN"), ("date.easter", [_y, "orthodox"], "DOMAIN")]
for _s in ("", "Western", "ORTHODOX", "west", "catholic", "eastern", "julian", "western ", "gregorian"):
    ERRORS.append(("date.easter", [2024, _s], "NAME"))
for _s in ("", "Text", "ISO", "words", "clock ", "long", "hms"):
    ERRORS.append(("date.duration_format", [90, _s], "NAME"))

# ==========================================================================
# PROPERTIES (fixed seeds)
# ==========================================================================


def _ok(run, op, args):
    kind, v = run(op, args)
    return v if kind == "ok" else ("ERR", v)


def _eq(out, op, args, got, want):
    if got != want:
        out.append(f"{op}{args} = {got!r}, expected {want!r}")


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def prop_calendar_over_400_years(run):
    """Every 331st day of a full 400-year cycle (331 is coprime to 7 and 146097), and a run of days over two year ends."""
    out = []
    days = list(range(date(1801, 1, 1).toordinal(), date(2201, 1, 1).toordinal(), 331))
    days += range(date(2020, 12, 26).toordinal(), date(2021, 1, 6).toordinal())
    days += range(date(2024, 2, 27).toordinal(), date(2024, 3, 3).toordinal())
    for n in days:
        d = date.fromordinal(n)
        s, iso = d.isoformat(), d.isocalendar()
        _eq(out, "date.weekday", [s], _ok(run, "date.weekday", [s]), NAMES[(n - 1) % 7])
        _eq(out, "date.iso_week", [s], _ok(run, "date.iso_week", [s]), {"year": iso[0], "week": iso[1], "weekday": iso[2]})
        _eq(out, "date.day_of_year", [s], _ok(run, "date.day_of_year", [s]), n - date(d.year, 1, 1).toordinal() + 1)
    return out


def prop_week_and_ordinal_round_trip(run):
    """from_iso_week(iso_week(d)) = d and from_day_of_year(year, day_of_year(d)) = d."""
    rng, out = random.Random(22211), []
    for _ in range(150):
        d = rand_date(rng)
        s = d.isoformat()
        w, n = _ok(run, "date.iso_week", [s]), _ok(run, "date.day_of_year", [s])
        if not isinstance(w, dict) or set(w) != {"year", "week", "weekday"} or not _is_num(n):
            out.append(f"{s}: iso_week {w}, day_of_year {n}")
            continue
        _eq(out, "date.from_iso_week", w, _ok(run, "date.from_iso_week", [w["year"], w["week"], w["weekday"]]), s)
        _eq(out, "date.from_day_of_year", [d.year, n], _ok(run, "date.from_day_of_year", [d.year, n]), s)
    return out


def prop_all_forms_are_one_date(run):
    """The six date forms give the same object; a separator T or blank, and trailing zeros, change nothing."""
    rng, out = random.Random(22212), []
    for _ in range(40):
        d = rand_date(rng)
        iso, n = d.isocalendar(), d.toordinal() - date(d.year, 1, 1).toordinal() + 1
        s = d.isoformat()
        want = _ok(run, "date.parse", [s])
        t = f"{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}"
        timed = _ok(run, "date.parse", [f"{s}T{t}"])
        for x in (s.replace("-", ""), f"{iso[0]:04d}-W{iso[1]:02d}-{iso[2]}", f"{iso[0]:04d}W{iso[1]:02d}{iso[2]}", f"{d.year:04d}-{n:03d}", f"{d.year:04d}{n:03d}"):
            _eq(out, "date.parse", [x], _ok(run, "date.parse", [x]), want)
            _eq(out, "date.parse", [f"{x} {t}:00.000"], _ok(run, "date.parse", [f"{x} {t}:00.000"]), timed)
    return out


def prop_parse_has_only_known_keys(run):
    """Time and offset keys are present only if the text has them; age has exactly its four keys."""
    out = []
    day = {"year", "month", "day", "weekday", "iso_year", "iso_week", "iso_weekday", "day_of_year", "quarter"}
    for s, more in ((_T, set()), (_T + "T00:00", {"hour", "minute", "second"}), (_T + "T00:00Z", {"hour", "minute", "second", "offset_minutes"})):
        got = _ok(run, "date.parse", [s])
        if not isinstance(got, dict) or set(got) != day | more:
            out.append(f"date.parse {s}: {got}")
    got = _ok(run, "date.age", ["2000-01-01", _T])
    if not isinstance(got, dict) or set(got) != {"years", "months", "days", "total_days"}:
        out.append(f"date.age: {got}")
    return out


def prop_unix_round_trip(run):
    """from_unix(to_unix(d)) = d: whole seconds and quarters everywhere, microseconds from 1902 to 2037."""
    rng, out = random.Random(22213), []
    for i in range(150):
        off = offset_of(rng.choice(OFFSETS))
        if i % 2:
            n = rng.randint(2 * DAY // SEC, TOP // SEC - 2 * 86400) * SEC + rng.choice([0, SEC // 4, SEC // 2, 3 * SEC // 4])
        else:
            n = EPOCH * DAY + rng.randint(-2 * 10 ** 15, 2 * 10 ** 15) * 1000
        s = show(n, True, off)
        x = _ok(run, "date.to_unix", [s])
        _eq(out, "date.from_unix", [x, s], _ok(run, "date.from_unix", [x, "Z" if off == 0 else sign_hm(off)]), s)
    return out


def prop_julian_day_round_trip(run):
    """from_julian_day(julian_day(d)) = d for whole milliseconds; one day later is one more."""
    rng, out = random.Random(22214), []
    for _ in range(120):
        n = rng.randrange(0, (TOP - DAY) // 10 ** 6) * 10 ** 6
        s = show(n, True)
        x, y = _ok(run, "date.julian_day", [s]), _ok(run, "date.julian_day", [show(n + DAY, True)])
        _eq(out, "date.from_julian_day", [x], _ok(run, "date.from_julian_day", [x]), s)
        if not _is_num(x) or not _is_num(y) or abs(y - x - 1) > 4e-9:
            out.append(f"julian_day {s}: {x}, a day later {y}")
    return out


def prop_julian_day_and_unix_agree(run):
    """julian_day = to_unix / 86400 + 2440587.5."""
    rng, out = random.Random(22215), []
    for _ in range(60):
        s = rand_text(rng, lo=3, hi=DAYS - 2)
        j, u = _ok(run, "date.julian_day", [s]), _ok(run, "date.to_unix", [s])
        if not _is_num(j) or not _is_num(u) or abs(j - (u / 86400 + 2440587.5)) > 4e-9:
            out.append(f"{s}: julian_day {j}, to_unix {u}")
    return out


def prop_duration_round_trip(run):
    """duration_parse(duration_format(x, style)) = x for every style, and the integer type of whole seconds."""
    rng, out = random.Random(22216), []
    for i in range(120):
        x = rng.choice([rng.randint(-10 ** 9, 10 ** 9), round(rng.uniform(-1e7, 1e7), 6), round(rng.uniform(-100, 100), 6), 3600 * rng.randint(-99, 99)])
        style = ("text", "iso", "clock")[i % 3]
        s = _ok(run, "date.duration_format", [x, style])
        y = _ok(run, "date.duration_parse", [s])
        if not _is_num(y) or abs(y - x) > 2 * math.ulp(x) or isinstance(x, int) and not isinstance(y, int):
            out.append(f"{x} -> {s!r} -> {y!r}")
    return out


def prop_whole_seconds_are_integers(run):
    """to_unix and duration_parse give a JSON integer for whole seconds."""
    out = []
    for op, s in [("date.to_unix", "2024-02-29T10:30:00.000Z"), ("date.to_unix", "0001-01-01"), ("date.to_unix", "9999-12-31T23:59:59"), ("date.to_unix", "1970-01-01"),
                  ("date.duration_parse", "1.5 h"), ("date.duration_parse", "PT0S"), ("date.duration_parse", "26:03:04.0"), ("date.duration_parse", "2000 ms"),
                  ("date.duration_parse", "-P2W")]:
        v = _ok(run, op, [s])
        if not isinstance(v, int) or isinstance(v, bool):
            out.append(f"{op} {s}: {v!r} is not an integer")
    return out


def prop_add_then_diff(run):
    """diff(start, start + n units) = n for exact units (whole n), and adding -n comes back."""
    rng, out = random.Random(22217), []
    for _ in range(150):
        s = rand_text(rng, plain=True, lo=800000, hi=DAYS - 800000)
        unit = rng.choice(list(UNITS))
        n = rng.randint(-10 ** 5, 10 ** 5)
        e = _ok(run, "date.add", [s, n, unit])
        _eq(out, "date.diff", [s, e, unit], _ok(run, "date.diff", [s, e, unit]), n)
        _eq(out, "date.diff", [e, s, unit], _ok(run, "date.diff", [e, s, unit]), -n)
        back = _ok(run, "date.add", [e, -n, unit])
        _eq(out, "date.diff", [back, s, "second"], _ok(run, "date.diff", [back, s, "second"]), 0)
    return out


def prop_month_diff_is_the_largest(run):
    """m = diff(start, end, month): start + m months <= end < start + (m + 1) months; years = m // 12."""
    rng, out = random.Random(22218), []
    for _ in range(100):
        a, b = sorted((rand_date(rng, 1, DAYS - 40), rand_date(rng, 1, DAYS - 40)))
        if rng.random() < 0.5:
            b = min(a + timedelta(rng.randint(0, 800)), date.max - timedelta(40))
        a, b = a.isoformat(), b.isoformat()
        m = _ok(run, "date.diff", [a, b, "month"])
        if not _is_num(m) or m < 0:
            out.append(f"diff {a} {b} month = {m}")
            continue
        lo, hi = _ok(run, "date.add", [a, m, "month"]), _ok(run, "date.add", [a, m + 1, "month"])
        if not (isinstance(lo, str) and isinstance(hi, str) and lo <= b < hi):
            out.append(f"diff {a} {b} month = {m}: {lo} <= {b} < {hi} is false")
        _eq(out, "date.diff", [a, b, "year"], _ok(run, "date.diff", [a, b, "year"]), m // 12)
        _eq(out, "date.diff", [b, a, "month"], _ok(run, "date.diff", [b, a, "month"]), -m)
        g = _ok(run, "date.age", [a, b])
        if not isinstance(g, dict) or g.get("years", 0) * 12 + g.get("months", 0) != m:
            out.append(f"age {a} {b} = {g}, months {m}")
        else:
            back = _ok(run, "date.add", [a, f"P{g['years']}Y{g['months']}M{g['days']}D"])
            _eq(out, "date.add age to birth", [a, g], back, b)
    return out


def prop_offset_keeps_the_instant(run):
    """to_offset changes neither to_unix nor julian_day, the difference is 0, and going back gives the text again."""
    rng, out = random.Random(22219), []
    for _ in range(80):
        off = offset_of(rng.choice(OFFSETS))
        s = show(rng.randrange(3 * DAY, TOP - 3 * DAY), True, off)
        z = rng.choice(OFFSETS)
        t = _ok(run, "date.to_offset", [s, z])
        _eq(out, "date.to_unix", [t], _ok(run, "date.to_unix", [t]), _ok(run, "date.to_unix", [s]))
        _eq(out, "date.julian_day", [t], _ok(run, "date.julian_day", [t]), _ok(run, "date.julian_day", [s]))
        _eq(out, "date.diff", [s, t, "second"], _ok(run, "date.diff", [s, t, "second"]), 0)
        _eq(out, "date.to_offset", [t], _ok(run, "date.to_offset", [t, "Z" if off == 0 else sign_hm(off)]), s)
    return out


def prop_business_days_inverse(run):
    """business_days from the day after start to add_business_days(start, n) is n; ranges add up."""
    rng, out = random.Random(22220), []
    for _ in range(80):
        a = rng.randint(3000, DAYS - 6000)
        hol = [date.fromordinal(a + rng.randint(-10, 600)).isoformat() for _ in range(rng.randint(0, 30))]
        weekend = rng.choice([[6, 7], ["Fri", "Sat"], [], [7], [1, 3, 5]])
        s, n = date.fromordinal(a).isoformat(), rng.randint(1, 300)
        e = _ok(run, "date.add_business_days", [s, n, hol, weekend])
        nxt = date.fromordinal(a + 1).isoformat()
        _eq(out, "date.business_days", [nxt, e], _ok(run, "date.business_days", [nxt, e, hol, weekend]), n)
        if isinstance(e, str):
            _eq(out, "date.business_days", [e, e], _ok(run, "date.business_days", [e, e, hol, weekend]), 1)
            after = _ok(run, "date.add", [e, 1])
            _eq(out, "date.add_business_days", [after, -n], _ok(run, "date.add_business_days", [after, -n, hol, weekend]),
                _ok(run, "date.add_business_days", [s, 1, hol, weekend]))
    return out


def prop_weekday_steps(run):
    """next_weekday has the asked weekday 1 to 7 days later, before mirrors after; nth_weekday from both ends."""
    rng, out = random.Random(22221), []
    for _ in range(100):
        d, w = rand_date(rng, 20, DAYS - 20), rng.randint(1, 7)
        s = d.isoformat()
        nxt, prev = _ok(run, "date.next_weekday", [s, w]), _ok(run, "date.next_weekday", [s, NAMES[w - 1], -1])
        a, b = _ok(run, "date.diff", [s, nxt]), _ok(run, "date.diff", [prev, s])
        if not _is_num(a) or not _is_num(b) or not 1 <= a <= 7 or not 1 <= b <= 7 or a + b not in (7, 14) or _ok(run, "date.weekday", [nxt]) != NAMES[w - 1]:
            out.append(f"next_weekday {s} {w}: {nxt}, before {prev}")
        first, last = _ok(run, "date.nth_weekday", [d.year, d.month, w, 1]), _ok(run, "date.nth_weekday", [d.year, d.month, w, -1])
        k = _ok(run, "date.diff", [first, last, "week"])
        if k not in (3, 4) or _ok(run, "date.nth_weekday", [d.year, d.month, w, k + 1]) != last or _ok(run, "date.nth_weekday", [d.year, d.month, w, k + 2]) != ("ERR", "DOMAIN"):
            out.append(f"nth_weekday {d.year} {d.month} {w}: first {first}, last {last}")
    return out


def prop_easter(run):
    """A Sunday from 22 March to 25 April; the orthodox one is never earlier and lies 0, 7, 28 or 35 days later (1583 to 2399)."""
    rng, out = random.Random(22222), []
    for y in rng.sample(range(1583, 2400), 80):
        w, o = _ok(run, "date.easter", [y]), _ok(run, "date.easter", [y, "orthodox"])
        if _ok(run, "date.weekday", [w]) != "Sunday" or _ok(run, "date.weekday", [o]) != "Sunday" or not f"{y}-03-22" <= w <= f"{y}-04-25":
            out.append(f"easter {y}: {w}, {o}")
        elif _ok(run, "date.diff", [w, o]) not in EASTER_GAPS:
            out.append(f"easter {y}: {w}, {o} are {_ok(run, 'date.diff', [w, o])} days apart")
    return out


EASTER_GAPS = {(date.fromisoformat(EAST[y]) - date.fromisoformat(WEST[y])).days for y in range(1583, 2400)}
assert EASTER_GAPS == {0, 7, 28, 35}, EASTER_GAPS


def prop_format_rebuilds_the_instant(run):
    """Text written by format in three patterns is read back as the same instant; month_end + 1 day is a first day."""
    rng, out = random.Random(22223), []
    for _ in range(60):
        n = rng.randrange(0, TOP - 40 * DAY) // 1000 * 1000
        s = show(n, True)
        for p in ("%Y-%m-%dT%H:%M:%S.%f", "%G-W%V-%u %H:%M:%S.%f", "%Y%jT%H:%M:%S.%f"):
            t = _ok(run, "date.format", [s, p])
            _eq(out, "date.add", [t, 0], _ok(run, "date.add", [t, 0]), s)
        e = _ok(run, "date.month_end", [s])
        f = _ok(run, "date.add", [e, 1])
        if not isinstance(e, str) or e[:7] != s[:7] or not isinstance(f, str) or f[8:] != "01":
            out.append(f"month_end {s}: {e}, next day {f}")
    return out


PROPERTIES = [prop_calendar_over_400_years, prop_week_and_ordinal_round_trip, prop_all_forms_are_one_date, prop_parse_has_only_known_keys, prop_unix_round_trip,
              prop_julian_day_round_trip, prop_julian_day_and_unix_agree, prop_duration_round_trip, prop_whole_seconds_are_integers, prop_add_then_diff,
              prop_month_diff_is_the_largest, prop_offset_keeps_the_instant, prop_business_days_inverse, prop_weekday_steps, prop_easter,
              prop_format_rebuilds_the_instant]
