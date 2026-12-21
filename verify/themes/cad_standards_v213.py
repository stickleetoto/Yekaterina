"""Theme v2.13 CAD standards: independent reference (transcriber A).

Independent of src/ (deliberately not read). Every expected value comes from a
transcription of a printed standard (page images of the Public.Resource.Org /
BIS copies, see cad_v213_data/*.json) or from the contract formula evaluated in
exact (Fraction) or mpmath arithmetic. Nothing is copied from the engine.

Sources and what each case group checks:
- cad.hole_limits / cad.shaft_limits: every row of IS 919 (Part 2):1993 = ISO 286-2
  (3,927 printed limits) at the middle and at the upper end of each printed size
  step, tolerance 0 (exact integers / printed halves). Two printed values that
  disagree with the rest of the source are excluded (see EXCLUDED_MISPRINTS).
  Extra grades that Part 2 does not print (P..ZC and K, M, N at IT3/IT4 over
  50 mm) come from ISO 286-1 (IS 919 Part 1) tables 1 and 3 by the contract
  rule; that calculator is first checked against every Part 2 row (_cross_check).
- cad.thread_limits: ISO 965-2:1998 (IS 14962 Part 2:2001) medium-quality limits,
  6H/5H and 6g/6h, coarse and fine (120 designations x side), tolerance
  +/-0.0005 mm (the source prints mm to 3 decimals). Other classes from
  ISO 965-1 tables 1, 3-6 and the basic profile H = sqrt(3)/2 P, d2 = d - 3/4 H,
  D1 = d - 5/4 H in mpmath, tolerance 8 ulps of d.
- cad.thread_pitches: every ISO 261 table 2 row.
- cad.parallel_key / cad.keyway_limits: every IS 2048 row (table 1 + table 3), at
  the middle and upper end of each shaft step; widths = b + printed deviations.
- cad.bearing_tolerance / cad.bearing_fit: IS 5692:1988 tables 1, 2 and ISO 286-2
  limits; fit = the cad.fit rule (min clearance >= 0 clearance, max <= 0
  interference, else transition).
- cad.gear_geometry / cad.gear_center_distance: contract formulas in mpmath (60
  digits) on the exact double inputs, inv a_w solved with findroot; tolerance
  8 ulps of the largest term plus the propagated rounding of the angle.
- cad.gear_module: ISO 54 table 1 (IS 2535 Part 2).
- elec.ampacity: IS 3961 (Part V):1968 tables 1-5 x table 8 factors (exact
  Fraction products), tolerance 4 ulps of the product.

Contract points settled in the revised docs/THEME_CAD_STANDARDS.md and checked here:
undefined ISO 286 classes are DOMAIN (K above IT8 over 3 mm, N above IT8 up to 1 mm,
K/M/N/P/R/S at IT1/IT2, IT01/IT0 above 500 mm); grade strings "01", "0", "7" are
accepted; gear_geometry is DOMAIN for x <= -1, x >= 1.25 or root <= 0; gear_module
outside 1..50 gives the nearest end, 6.5 is a nearest candidate; explicit thread pitches
with an ISO 965-1 Td2/TD2 row are answered (M12x2, M13x1.5); "6g6H" is DOMAIN; bearing
first steps include 0.6 mm (bore) and 2.5 mm (outside); ampacity protection may be null
and flat allows 16+ circuits.
Reading of the source kept here: at 0-3 mm ISO 286-1 table 3 prints K, M, N up to IT8 as
plain values (0, -2, -4) with no delta, so K1/K2, M1/M2, N1/N2 are defined there.

Data: cad_v213_data/ next to this file (transcriptions of the page images; ISO 286-2
3,927 rows, ISO 965-2 tables 1-4, ISO 965-1 tables 1, 3-6, ISO 261, IS 2048, IS 5692,
ISO 54, IS 3961 Part V). An optional cad_v213_data/known_defects.json (written by an
external run) moves disagreeing cases to KNOWN_DEFECTS; none remain.
"""
from __future__ import annotations

import json
import math
from fractions import Fraction as Fr
from pathlib import Path

from mpmath import mp, mpf

mp.dps = 60
D = Path(__file__).resolve().parent / "cad_v213_data"
U = 2.0 ** -52


def J(name):
    with open(D / name, encoding="utf-8") as fh:
        return json.load(fh)


def F(x):
    return Fr(str(x))


def num(x):
    """Exact Fraction -> int when integral, else float (engine returns doubles)."""
    x = Fr(x)
    return float(x)


CASES = []
ERRORS = []
_EXCLUDED = []

# --------------------------------------------------------------------------
# ISO 286-1 calculator (tables 1, 5, 2, 3 of IS 919 Part 1)
# --------------------------------------------------------------------------
T1 = J("iso286_1_table1_it_grades.json")["rows"]
T5 = J("iso286_1_table5_it01_it0.json")["rows"]
TS = J("iso286_1_table2_shaft_fundamental_deviations.json")["rows"]
TH = J("iso286_1_table3_hole_fundamental_deviations.json")["rows"]


def _row(rows, s):
    for r in rows:
        lo, hi = r["size"]
        if lo < s <= hi:
            return r
    return None


def it_um(s, g):
    if g in ("IT01", "IT0"):
        r = _row(T5, s)
        return None if r is None else F(r[g])
    r = _row(T1, s)
    if r is None:
        return None
    v = F(r["IT%d" % g])
    return v * 1000 if g >= 12 else v


def _delta(s, g):
    r = _row(TH, s)
    d = r.get("delta")
    if not d or ("IT%d" % g) not in d:
        return None
    return F(d["IT%d" % g])


def _plus_delta(v, s, g):
    if isinstance(v, str):
        base = Fr(v.replace("+\u0394", "").replace("+", ""))
        dl = _delta(s, g)
        return None if dl is None else base + dl
    return Fr(v)


def hole_p1(cls, g, s):
    """[ES, EI] from ISO 286-1, or None where the table is blank."""
    r = _row(TH, s)
    it = it_um(s, g)
    if r is None or it is None:
        return None
    if cls in r["EI"]:
        ei = r["EI"][cls]
        return None if ei is None else [F(ei) + it, F(ei)]
    es_row = r["ES"]
    if cls == "J":
        v = es_row.get("J_IT%d" % g)
        return None if v is None else [F(v), F(v) - it]
    if cls in ("K", "M", "N"):
        v = es_row[cls + ("_upto_IT8" if g <= 8 else "_above_IT8")]
        if v is None:
            return None
        if cls == "M" and g == 6 and r["size"] == [250, 280] or cls == "M" and g == 6 and r["size"] == [280, 315]:
            v = -9
        es = _plus_delta(v, s, g)
        return None if es is None else [es, es - it]
    v = es_row.get(cls)
    if v is None:
        return None
    es = F(v)
    if g <= 7 and s <= 500:
        dl = _delta(s, g)
        if dl is None:
            return None
        es += dl
    return [es, es - it]


def shaft_p1(cls, g, s):
    """[es, ei] from ISO 286-1, or None where the table is blank."""
    r = _row(TS, s)
    it = it_um(s, g)
    if r is None or it is None:
        return None
    if cls in r["es"]:
        es = r["es"][cls]
        return None if es is None else [F(es), F(es) - it]
    e = r["ei"]
    if cls == "j":
        key = {5: "j_IT5_IT6", 6: "j_IT5_IT6", 7: "j_IT7", 8: "j_IT8"}.get(g)
        v = None if key is None else e[key]
    elif cls == "k":
        v = e["k_IT4_to_IT7" if 4 <= g <= 7 else "k_upto_IT3_and_above_IT7"]
    else:
        v = e.get(cls)
    if v is None:
        return None
    return [F(v) + it, F(v)]


# --------------------------------------------------------------------------
# ISO 286-2 printed limits
# --------------------------------------------------------------------------
P2 = J("iso286_2_limits.json")["rows"]
EXCLUDED_MISPRINTS = {("A13", (315, 355)), ("R10", (18, 30))}


def _split(c):
    i = len(c.rstrip("0123456789"))
    return c[:i], int(c[i:])


_cross = []
for row in P2:
    cls, lo, hi = row["class"], row["size"][0], row["size"][1]
    letter, g = _split(cls)
    want = [F(row["upper_um"]), F(row["lower_um"])]
    if (cls, (lo, hi)) in EXCLUDED_MISPRINTS:
        _EXCLUDED.append((cls, [lo, hi], [row["upper_um"], row["lower_um"]]))
        continue
    op = "cad.hole_limits" if letter[0].isupper() else "cad.shaft_limits"
    for s in (Fr(lo + hi, 2), Fr(hi)):
        sv = float(s)
        CASES.append((op, [sv, cls], [num(want[0]), num(want[1])], 0))
        calc = (hole_p1 if op == "cad.hole_limits" else shaft_p1)(letter, g, sv)
        if calc != want:
            _cross.append((cls, [lo, hi], sv, [str(x) for x in want], None if calc is None else [str(x) for x in calc]))
CROSS_CHECK_PART1_VS_PART2 = _cross  # printed Part 2 vs Part 1 rule (diagnostic, not a case)

# Grades Part 2 does not print, derived from Part 1 by the contract rule.
_steps_50_500 = [r["size"] for r in TH if 50 <= r["size"][0] < 500]
for lo, hi in _steps_50_500:
    s = (lo + hi) / 2
    for letter in ["K", "M", "N", "P", "R", "S", "T", "U", "V", "X", "Y", "Z", "ZA", "ZB", "ZC"]:
        for g in (3, 4):
            v = hole_p1(letter, g, s)
            if v is not None:
                CASES.append(("cad.hole_limits", [s, "%s%d" % (letter, g)], [num(v[0]), num(v[1])], 0))

# ISO 286 footnote rules and boundaries
for g in (14, 15, 16, 17, 18):
    ERRORS.append(("cad.it_tolerance", [1.0, g], "DOMAIN"))
    CASES.append(("cad.it_tolerance", [1.5, g], num(it_um(1.5, g)), 0))
for g in ("IT01", "IT0"):
    CASES.append(("cad.it_tolerance", [500.0, g], num(it_um(500, g)), 0))
    ERRORS.append(("cad.it_tolerance", [math.nextafter(500.0, 1e9), g], "DOMAIN"))
    ERRORS.append(("cad.it_tolerance", [600.0, g], "DOMAIN"))
for s, g in ((3.0, 1), (3150.0, 18), (math.nextafter(3.0, 9), 7), (0.001, 6)):
    CASES.append(("cad.it_tolerance", [s, g], num(it_um(s, g)), 0))
    CASES.append(("cad.it_tolerance", [s, "IT%d" % g], num(it_um(s, g)), 0))
    CASES.append(("cad.it_tolerance", [s, "%d" % g], num(it_um(s, g)), 0))
for s in (30.0, 500.0, 2.0):
    CASES.append(("cad.it_tolerance", [s, "01"], num(it_um(s, "IT01")), 0))
    CASES.append(("cad.it_tolerance", [s, "0"], num(it_um(s, "IT0")), 0))
    CASES.append(("cad.it_tolerance", [s, 0], num(it_um(s, "IT0")), 0))
ERRORS.append(("cad.it_tolerance", [600.0, "01"], "DOMAIN"))
for bad in (0.0, -1.0, math.nextafter(3150.0, 1e9), 4000.0):
    ERRORS.append(("cad.it_tolerance", [bad, 7], "DOMAIN"))
    ERRORS.append(("cad.hole_limits", [bad, "H7"], "DOMAIN"))
    ERRORS.append(("cad.shaft_limits", [bad, "g6"], "DOMAIN"))
# Revised contract ("Changed in v2.13"): N above IT8 up to 1 mm is DOMAIN.
for cls in ("A9", "B11", "N9", "N11", "N18"):
    ERRORS.append(("cad.hole_limits", [1.0, cls], "DOMAIN"))
    ERRORS.append(("cad.hole_limits", [0.5, cls], "DOMAIN"))
for cls in ("a9", "b11"):
    ERRORS.append(("cad.shaft_limits", [1.0, cls], "DOMAIN"))
# just above 1 mm the footnote no longer applies (first step 0-3 printed values)
for cls, op in (("A9", "cad.hole_limits"), ("B11", "cad.hole_limits"), ("N9", "cad.hole_limits"),
                ("a9", "cad.shaft_limits"), ("b11", "cad.shaft_limits")):
    letter, g = _split(cls)
    v = (hole_p1 if op == "cad.hole_limits" else shaft_p1)(letter, g, 2.0)
    CASES.append((op, [math.nextafter(1.0, 9), cls], [num(v[0]), num(v[1])], 0))
CASES.append(("cad.hole_limits", [280.0, "M6"], [-9.0, -41.0], 0))
CASES.append(("cad.hole_limits", [math.nextafter(250.0, 999), "M6"], [-9.0, -41.0], 0))
CASES.append(("cad.hole_limits", [315.0, "M6"], [-9.0, -41.0], 0))
# blank cells -> DOMAIN
for s, cls in ((20.0, "T6"), (24.0, "T7"), (14.0, "V6"), (18.0, "Y6"), (600.0, "Z7"), (600.0, "V7"),
               (600.0, "A11"), (12.0, "CD7"), (12.0, "EF7"), (12.0, "FG7"), (600.0, "J7"), (60.0, "K9"),
               (600.0, "ZA9")):
    ERRORS.append(("cad.hole_limits", [s, cls], "DOMAIN"))
for s, cls in ((20.0, "t6"), (14.0, "v6"), (18.0, "y6"), (600.0, "z7"), (600.0, "a11"), (12.0, "cd7"),
               (12.0, "ef7"), (12.0, "fg7"), (4.0, "j8"), (600.0, "j6")):
    ERRORS.append(("cad.shaft_limits", [s, cls], "DOMAIN"))
# delta columns cover IT3..IT8 only: K, M, N, P, R, S at IT1/IT2 are DOMAIN (revised contract)
# At 0-3 mm table 3 prints K, M, N up to IT8 as plain values (0, -2, -4, no "+delta"),
# so K1/K2, M1/M2, N1/N2 are defined there; everywhere else they need a delta that is
# not printed for IT1/IT2.
for s in (2.0, 30.0, 50.0, 400.0):
    for cls in ("K1", "K2", "M1", "M2", "N1", "N2", "P1", "P2", "R1", "R2", "S1", "S2"):
        letter, g = _split(cls)
        v = hole_p1(letter, g, s)
        if v is None:
            ERRORS.append(("cad.hole_limits", [s, cls], "DOMAIN"))
        else:
            CASES.append(("cad.hole_limits", [s, cls], [num(v[0]), num(v[1])], 0))
# K above IT8 over 3 mm (table 3 blank) is DOMAIN; at 0-3 mm the printed 0 column applies
for s in (3.5, 60.0, 400.0):
    for cls in ("K9", "K10", "K12"):
        ERRORS.append(("cad.hole_limits", [s, cls], "DOMAIN"))
for cls in ("K9", "K10"):
    letter, g = _split(cls)
    v = hole_p1(letter, g, 2.0)
    CASES.append(("cad.hole_limits", [2.0, cls], [num(v[0]), num(v[1])], 0))
# step edges: exactly the upper limit and the next double belong to different steps
for cls, op in (("P7", "cad.hole_limits"), ("S6", "cad.hole_limits"), ("U7", "cad.hole_limits"),
                ("K7", "cad.hole_limits"), ("N7", "cad.hole_limits"), ("u6", "cad.shaft_limits"),
                ("t6", "cad.shaft_limits"), ("x6", "cad.shaft_limits")):
    letter, g = _split(cls)
    fn = hole_p1 if op == "cad.hole_limits" else shaft_p1
    for edge in (3.0, 10.0, 18.0, 24.0, 30.0, 50.0, 65.0, 100.0, 120.0, 180.0, 250.0, 315.0, 400.0, 500.0):
        for s in (edge, math.nextafter(edge, 1e9)):
            v = fn(letter, g, s)
            if v is None:
                ERRORS.append((op, [s, cls], "DOMAIN"))
            else:
                CASES.append((op, [s, cls], [num(v[0]), num(v[1])], 0))
for op, a in (("cad.hole_limits", ["30", "H7"]), ("cad.hole_limits", [30.0, 7]),
              ("cad.shaft_limits", [None, "g6"]),
              ("cad.it_tolerance", [30.0, True])):
    ERRORS.append((op, a, "TYPE"))
for op, a in (("cad.hole_limits", [30.0]), ("cad.shaft_limits", [30.0, "g6", 1]), ("cad.it_tolerance", [])):
    ERRORS.append((op, a, "ARG"))

# --------------------------------------------------------------------------
# Threads
# --------------------------------------------------------------------------
L2 = J("iso965_2_limits.json")
for r in L2["table1_internal_coarse"] + L2["table3_internal_fine"]:
    des = r["thread"]
    CASES.append(("cad.thread_limits", [des, r["class"]],
                  {"pitch_diameter": r["pitch_diameter"], "minor_diameter": r["minor_diameter"]}, 0.0005))
for r in L2["table2_external_coarse"] + L2["table4_external_fine"]:
    CASES.append(("cad.thread_limits", [r["thread"], r["class"]],
                  {"major_diameter": r["major_diameter"], "pitch_diameter": r["pitch_diameter"]}, 0.0005))

FD = {r["pitch"]: r for r in J("iso965_1_table1_thread_fundamental_deviations.json")["rows"]}
TD1 = {r["pitch"]: r for r in J("iso965_1_table3_TD1_internal_minor_diameter.json")["rows"]}
TDd = {r["pitch"]: r for r in J("iso965_1_table4_Td_external_major_diameter.json")["rows"]}
TD2 = J("iso965_1_table5_TD2_internal_pitch_diameter.json")["rows"]
Td2 = J("iso965_1_table6_Td2_external_pitch_diameter.json")["rows"]
I261 = J("iso261_table2_diameter_pitch.json")["rows"]


def _pd_tol(rows, key, d, p, g):
    for r in rows:
        lo, hi = r[key]
        if lo < d <= hi and r["pitch"] == p:
            return r.get("grade_%d" % g)
    return None


def thread_ref(d, p, cls):
    pos = cls[1]
    gp, gc = int(cls[0]), int(cls[2]) if len(cls) == 4 else int(cls[0])
    if len(cls) == 4 and cls[3] != pos:
        return None
    H = mp.sqrt(3) / 2 * mpf(p)
    d2 = mpf(d) - 3 * H / 4
    d1 = mpf(d) - 5 * H / 4
    if pos in "efgh":
        es = FD[p]["es_" + pos]
        td = TDd[p].get("grade_%d" % gc)
        td2 = _pd_tol(Td2, "d", d, p, gp)
        if es is None or td is None or td2 is None:
            return None
        e = mpf(es) / 1000
        return {"es_um": float(es), "td_um": float(td), "td2_um": float(td2),
                "major_diameter": [float(mpf(d) + e), float(mpf(d) + e - mpf(td) / 1000)],
                "pitch_diameter": [float(d2 + e), float(d2 + e - mpf(td2) / 1000)], "pitch": float(p)}
    ei = FD[p]["EI_" + pos]
    td1 = TD1[p].get("grade_%d" % gc)
    td2 = _pd_tol(TD2, "D", d, p, gp)
    if ei is None or td1 is None or td2 is None:
        return None
    e = mpf(ei) / 1000
    return {"ei_um": float(ei), "td1_um": float(td1), "td2_um": float(td2),
            "minor_diameter": [float(d1 + e + mpf(td1) / 1000), float(d1 + e)],
            "pitch_diameter": [float(d2 + e + mpf(td2) / 1000), float(d2 + e)],
            "major_diameter_min": float(mpf(d) + e), "pitch": float(p),
            "basic": {"major": float(d), "pitch_diameter": float(d2), "minor": float(d1)}}


def _des(d, p=None):
    ds = ("%g" % d)
    return "M" + ds if p is None else "M%sx%g" % (ds, p)


_coarse = {r["nominal_diameter"]: r["coarse"] for r in I261}
_thread_set = [(1.6, None), (3, None), (6, None), (10, None), (12, 1.25), (16, None), (20, 1.5), (24, 2),
               (36, None), (45, 1.5), (48, 3), (64, None), (90, 6), (125, 4), (180, 8), (300, 6), (2.2, None),
               (11, None), (45, None), (5.5, 0.5)]
_ext = ["4h", "6h", "6e", "6f", "8g", "4g6g", "5g6g", "7e6e", "3h4h", "9g8g", "5h4h", "7g6g"]
_int = ["4H", "5H", "6H", "7H", "8H", "5G", "6G", "7G", "4H5H"]
for d, p in _thread_set:
    pp = p if p is not None else _coarse.get(d)
    for cls in _ext + _int:
        ref = thread_ref(d, pp, cls)
        a = [_des(d, p), cls]
        if ref is None:
            ERRORS.append(("cad.thread_limits", a, "DOMAIN"))
            continue
        tol = 8 * U * d
        CASES.append(("cad.thread_limits", a, ref, tol))
# explicit pitch for combinations ISO 261 does not list but ISO 965-1 tolerates (revised contract)
for d, p in ((12, 2), (13, 1.5), (15, 1), (50, 6), (100, 1.5), (7, 0.5)):
    for cls in ("6g", "6H", "4h6h", "7H"):
        ref = thread_ref(d, p, cls)
        a = [_des(d, p), cls]
        if ref is None:
            ERRORS.append(("cad.thread_limits", a, "DOMAIN"))
        else:
            CASES.append(("cad.thread_limits", a, ref, 8 * U * d))
ERRORS.append(("cad.thread_limits", ["M13", "6g"], "DOMAIN"))
ERRORS.append(("cad.thread_limits", ["M12x0.3", "6g"], "DOMAIN"))
# explicit pitch equal to the coarse pitch, and x / X / multiplication sign
for sep in ("x", "X", "\u00d7"):
    CASES.append(("cad.thread_limits", ["M12%s1.75" % sep, "6g"], thread_ref(12, 1.75, "6g"), 8 * U * 12))
# thread errors
for a in (["M12", "6g6H"], ["M12", "6H6g"], ["M12", "6G6H"], ["M12", "6e6g"], ["M12", "5h7h"],
          ["M12", "5h5h"], ["M12", "9H"], ["M12", "3H"], ["M12", "6x"], ["M12", "10g"], ["M12", "0g"],
          ["M15", "6g"], ["M12x1.1", "6g"], ["M12x0", "6g"], ["M0.5", "6g"], ["M400", "6g"], ["M1", "6H"],
          ["M1", "6e"], ["M1.6", "6e"], ["M2", "7H"], ["M70", "6g"], ["M-12", "6g"], ["12", "6g"],
          ["M12x-1.75", "6g"], ["M", "6g"]):
    ERRORS.append(("cad.thread_limits", a, "DOMAIN"))
for a in ([12, "6g"], ["M12", 6], [None, "6g"], ["M12", ["6g"]]):
    ERRORS.append(("cad.thread_limits", a, "TYPE"))
for a in (["M12"], ["M12", "6g", "x"], []):
    ERRORS.append(("cad.thread_limits", a, "ARG"))

# thread_pitches: every ISO 261 row
for r in I261:
    fine = list(r["fine"])
    note = r.get("note", "")
    avoid = [x for x in fine if ("pitch %g printed in parentheses" % x) in note]
    CASES.append(("cad.thread_pitches", [float(r["nominal_diameter"])],
                  {"choice": r["choice_column"], "coarse": None if r["coarse"] is None else float(r["coarse"]),
                   "fine": [float(x) for x in fine], "avoid": [float(x) for x in avoid]}, 0))
for a in ([13.0], [0.0], [-12.0], [301.0], [0.9]):
    ERRORS.append(("cad.thread_pitches", a, "DOMAIN"))
ERRORS.append(("cad.thread_pitches", ["12"], "TYPE"))
ERRORS.append(("cad.thread_pitches", [], "ARG"))

# --------------------------------------------------------------------------
# Keys and keyways (IS 2048)
# --------------------------------------------------------------------------
K1 = {r["b"]: r for r in J("is2048_table1_parallel_keys.json")["rows"]}
K3 = J("is2048_table3_keyways.json")["rows"]
KEYWAY_VS_ISO286 = []  # IS 2048 printed deviations vs ISO 286-2 at size b (diagnostic)
_p2 = {}
for row in P2:
    _p2.setdefault(row["class"], []).append(row)


def _p2_lim(cls, s):
    for r in _p2.get(cls, []):
        lo, hi = r["size"]
        if lo < s <= hi:
            return [F(r["upper_um"]), F(r["lower_um"])]
    return None


FITS = {"running": ("tol_b_running_fit_shaft_H9", "tol_b_running_fit_hub_D10", "H9", "D10"),
        "light_drive": ("tol_b_light_drive_fit_shaft_N9", "tol_b_light_drive_fit_hub_Js9", "N9", "JS9"),
        "force": ("tol_b_force_fit_shaft_and_hub_P9", "tol_b_force_fit_shaft_and_hub_P9", "P9", "P9")}
ALIAS = {"free": "running", "normal": "light_drive", "close": "force"}
for r in K3:
    lo, hi = r["d"]
    b = r["b"]
    k = K1[b]
    expect_key = {"b": float(b), "h": float(k["h"]), "b_tolerance": [float(x) for x in k["tol_b_h9"]],
                  "h_tolerance": [float(x) for x in k["tol_h"]], "chamfer": [k["s_min"], k["s_max"]],
                  "length_range": [float(k["l_min"]), float(k["l_max"])], "shaft_depth_t1": r["t1"],
                  "t1_tolerance": [float(x) for x in r["tol_t1"]], "hub_depth_t2": r["t2"],
                  "t2_tolerance": [float(x) for x in r["tol_t2"]], "keyway_radius": [r["r_min"], r["r_max"]]}
    for s in (float(Fr(lo + hi, 2)), float(hi), math.nextafter(float(lo), 1e9)):
        CASES.append(("cad.parallel_key", [s], expect_key, 1e-12))
        for fit, (sk, hk, sc, hc) in FITS.items():
            sv, hv = r[sk], r[hk]
            exp = {"b": float(b), "shaft_keyway_width": [float(F(b) + F(sv[0])), float(F(b) + F(sv[1]))],
                   "hub_keyway_width": [float(F(b) + F(hv[0])), float(F(b) + F(hv[1]))],
                   "classes": {"shaft": sc, "hub": hc}}
            CASES.append(("cad.keyway_limits", [s, fit], exp, 1e-12))
    for alias, fit in ALIAS.items():
        sk, hk, sc, hc = FITS[fit]
        sv, hv = r[sk], r[hk]
        CASES.append(("cad.keyway_limits", [float(hi), alias],
                      {"shaft_keyway_width": [float(F(b) + F(sv[0])), float(F(b) + F(sv[1]))],
                       "hub_keyway_width": [float(F(b) + F(hv[0])), float(F(b) + F(hv[1]))]}, 1e-12))
    # cross-check IS 2048 printed deviations against ISO 286-2 at size b
    for fit, (sk, hk, sc, hc) in FITS.items():
        for key, cls in ((sk, sc), (hk, hc)):
            lim = _p2_lim(cls, b)
            printed = [F(r[key][0]) * 1000, F(r[key][1]) * 1000]
            if lim is None:
                KEYWAY_VS_ISO286.append((b, cls, "not in the Part 2 transcription (class not transcribed)"))
            elif lim != printed:
                KEYWAY_VS_ISO286.append((b, cls, "IS 2048 %s vs ISO 286-2 %s" % ([str(x) for x in printed], [str(x) for x in lim])))
for a in ([6.0], [5.0], [0.0], [-10.0], [math.nextafter(500.0, 1e9)], [600.0]):
    ERRORS.append(("cad.parallel_key", a, "DOMAIN"))
    ERRORS.append(("cad.keyway_limits", a + ["running"], "DOMAIN"))
for a in ([25.0, "loose"], [25.0, "H9"]):
    ERRORS.append(("cad.keyway_limits", a, "DOMAIN"))
for op, a in (("cad.parallel_key", ["25"]), ("cad.keyway_limits", [25.0, 1]), ("cad.keyway_limits", ["25", "running"])):
    ERRORS.append((op, a, "TYPE"))
for op, a in (("cad.parallel_key", []), ("cad.parallel_key", [25.0, 1.0]), ("cad.keyway_limits", [25.0])):
    ERRORS.append((op, a, "ARG"))

# --------------------------------------------------------------------------
# Bearings (IS 5692)
# --------------------------------------------------------------------------
BI = J("iso492_normal_inner_ring.json")["rows"]
BO = J("iso492_normal_outer_ring.json")["rows"]


def _bear(rows, key, s):
    for i, r in enumerate(rows):
        lo, hi = r[key]
        if (lo < s or (i == 0 and lo == s)) and s <= hi:
            return [F(r["delta_" + ("dmp" if key == "d" else "Dmp")][0]), F(r["delta_" + ("dmp" if key == "d" else "Dmp")][1])]
    return None


for rows, key, ring, aliases in ((BI, "d", "inner", ("inner", "bore")), (BO, "D", "outer", ("outer", "outside"))):
    for i, r in enumerate(rows):
        lo, hi = r[key]
        pts = [float(Fr(F(lo) + F(hi), 2)), float(hi), math.nextafter(float(hi), 1e9)]
        if i == 0:
            pts.append(float(lo))
        for s in pts:
            v = _bear(rows, key, s)
            for al in aliases:
                if v is None:
                    ERRORS.append(("cad.bearing_tolerance", [s, al], "DOMAIN"))
                else:
                    CASES.append(("cad.bearing_tolerance", [s, al], {"deviation_um": [num(v[0]), num(v[1])], "ring": ring}, 0))
    ERRORS.append(("cad.bearing_tolerance", [math.nextafter(float(rows[0][key][0]), 0), ring], "DOMAIN"))
for a in ([0.0, "inner"], [-5.0, "inner"], [25.0, "middle"]):
    ERRORS.append(("cad.bearing_tolerance", a, "DOMAIN"))
ERRORS.append(("cad.bearing_tolerance", ["25", "inner"], "TYPE"))
ERRORS.append(("cad.bearing_tolerance", [25.0], "ARG"))


def _fit(mx, mn):
    return "clearance" if mn >= 0 else ("interference" if mx <= 0 else "transition")


for s in (5.0, 8.0, 15.0, 25.0, 45.0, 60.0, 75.0, 110.0, 150.0, 210.0, 280.0, 350.0, 450.0, 560.0, 700.0, 900.0):
    ring = _bear(BI, "d", s)
    for cls in ("j5", "j6", "j7", "t6", "u6", "t7", "u7", "x6", "z6"):
        shaft = _p2_lim(cls, s)
        if shaft is None or ring is None:
            continue
        mx, mn = ring[0] - shaft[1], ring[1] - shaft[0]
        CASES.append(("cad.bearing_fit", [s, cls], {"ring_um": [num(ring[0]), num(ring[1])],
                      "shaft_um": [num(shaft[0]), num(shaft[1])], "max_clearance_um": num(mx),
                      "min_clearance_um": num(mn), "fit": _fit(mx, mn)}, 0))
    ring = _bear(BO, "D", s)
    for cls in ("J6", "J7", "K6", "K7", "M6", "M7", "N6", "N7", "P6", "P7", "R7", "S7"):
        housing = _p2_lim(cls, s)
        if housing is None or ring is None:
            continue
        mx, mn = housing[0] - ring[1], housing[1] - ring[0]
        CASES.append(("cad.bearing_fit", [s, cls], {"ring_um": [num(ring[0]), num(ring[1])],
                      "housing_um": [num(housing[0]), num(housing[1])], "max_clearance_um": num(mx),
                      "min_clearance_um": num(mn), "fit": _fit(mx, mn)}, 0))
for a in ([0.5, "j6"], [2100.0, "j6"], [2600.0, "K7"], [25.0, "Q7"]):
    ERRORS.append(("cad.bearing_fit", a, "DOMAIN"))
ERRORS.append(("cad.bearing_fit", [25.0, 6], "TYPE"))
ERRORS.append(("cad.bearing_fit", [25.0], "ARG"))

# --------------------------------------------------------------------------
# Gears
# --------------------------------------------------------------------------
K = 8


def _rad(a_deg):
    return mpf(a_deg) * mp.pi / 180


def gear_ref(m, z, a, x):
    m, z, a, x = mpf(m), mpf(z), mpf(a), mpf(x)
    ar = _rad(a)
    d = m * z
    out = {}
    tols = {}
    # angle rounding: a_rad carries ~1 ulp: d(f)/d(a) * a * 2U
    da = ar * 2 * U
    out["pitch_diameter"] = d
    tols["pitch_diameter"] = K * U * abs(d)
    out["base_diameter"] = d * mp.cos(ar)
    tols["base_diameter"] = K * U * abs(d) + abs(d * mp.sin(ar)) * da
    out["addendum"] = m * (1 + x)
    tols["addendum"] = K * U * max(abs(m), abs(m * x))
    out["dedendum"] = m * (mpf("1.25") - x)
    tols["dedendum"] = K * U * max(abs(m * mpf("1.25")), abs(m * x))
    out["tip_diameter"] = d + 2 * m * (1 + x)
    tols["tip_diameter"] = K * U * max(abs(d), abs(2 * m), abs(2 * m * x))
    out["root_diameter"] = d - 2 * m * (mpf("1.25") - x)
    tols["root_diameter"] = K * U * max(abs(d), abs(mpf("2.5") * m), abs(2 * m * x))
    out["whole_depth"] = mpf("2.25") * m
    tols["whole_depth"] = K * U * mpf("2.25") * abs(m)
    out["circular_pitch"] = mp.pi * m
    tols["circular_pitch"] = K * U * mp.pi * abs(m)
    out["base_pitch"] = mp.pi * m * mp.cos(ar)
    tols["base_pitch"] = K * U * mp.pi * abs(m) + abs(mp.pi * m * mp.sin(ar)) * da
    out["tooth_thickness"] = m * (mp.pi / 2 + 2 * x * mp.tan(ar))
    tols["tooth_thickness"] = K * U * max(abs(m * mp.pi / 2), abs(2 * m * x * mp.tan(ar))) + abs(2 * m * x / mp.cos(ar) ** 2) * da
    lim = 2 * (1 - x) / mp.sin(ar) ** 2
    out["undercut"] = bool(z < lim)
    margin = abs(z - lim) / max(abs(lim), 1)
    return out, tols, margin, out["root_diameter"]


_gear_inputs = []
for m in (0.5, 1, 1.25, 2, 3.5, 6.5, 10, 50):
    for z in (1, 6, 12, 17, 18, 20, 57, 100, 1000, 100000):
        _gear_inputs.append((m, z, 20, 0))
for a in (14.5, 15, 20, 22.5, 25, 30, 45, 0.5, 1e-3):
    for x in (-0.5, 0, 0.3, 1, -1.2, 5, -5, 0.123456789):
        _gear_inputs.append((2, 30, a, x))
for z, x in ((17, 0), (16, 0), (14, 0.2), (13, 0.25), (10, 0.5), (12, 0.3), (40, -1), (40, 1.25),
             (40, math.nextafter(-1.0, 0)), (40, math.nextafter(1.25, 0)), (40, -0.999), (40, 1.249)):
    _gear_inputs.append((3, z, 20, x))
for m, z, a, x in _gear_inputs:
    out, tols, margin, root = gear_ref(m, z, a, x)
    args = [float(m), float(z), float(a), float(x)]
    if root <= 0 or x <= -1 or x >= 1.25:
        ERRORS.append(("cad.gear_geometry", args, "DOMAIN"))
        continue
    for key, v in out.items():
        if key == "undercut":
            if margin > 1e-12:
                CASES.append(("cad.gear_geometry", args, {"undercut": v}, 0))
            continue
        CASES.append(("cad.gear_geometry", args, {key: float(v)}, float(tols[key])))
for a in ([2.0, 0.0], [2.0, 100001.0], [2.0, 20.5], [0.0, 20.0], [-2.0, 20.0], [2.0, 20.0, 0.0, 0.0],
          [2.0, 20.0, 45.0000001, 0.0], [2.0, 20.0, -20.0, 0.0], [2.0, 20.0, 20.0, 5.0000001],
          [2.0, 20.0, 20.0, -5.0000001], [2.0, 2.0, 20.0, -0.5], [2.0, 30.0, 20.0, -1.0],
          [2.0, 30.0, 20.0, 1.25], [2.0, 30.0, 20.0, 3.0], [2.0, 30.0, 20.0, -2.0]):
    ERRORS.append(("cad.gear_geometry", a, "DOMAIN"))
for a in (["2", 20.0], [2.0, "20"], [2.0, 20.0, "20"]):
    ERRORS.append(("cad.gear_geometry", a, "TYPE"))
for a in ([2.0], [], [2.0, 20.0, 20.0, 0.0, 1.0]):
    ERRORS.append(("cad.gear_geometry", a, "ARG"))


def inv(t):
    return mp.tan(t) - t


def cd_ref(m, z1, z2, a, x1, x2):
    m, z1, z2, a, x1, x2 = map(mpf, (m, z1, z2, a, x1, x2))
    ar = _rad(a)
    target = inv(ar) + 2 * (x1 + x2) * mp.tan(ar) / (z1 + z2)
    if target <= 0:
        return None
    aw = mp.findroot(lambda t: inv(t) - target, ar if target > 0 else ar / 2, tol=mpf(10) ** -55)
    a0 = m * (z1 + z2) / 2
    dist = a0 * mp.cos(ar) / mp.cos(aw)
    # tolerances: error in target ~ K U max(inv a, |shift term|, tan a, a), d aw = d inv / tan^2 aw
    terr = K * U * max(abs(mp.tan(ar)), abs(ar), abs(2 * (x1 + x2) * mp.tan(ar) / (z1 + z2)))
    terr += abs(1 / mp.cos(ar) ** 2 - 1) * ar * 2 * U
    daw = terr / mp.tan(aw) ** 2
    tol_aw = K * U * aw * 180 / mp.pi + daw * 180 / mp.pi
    tol_d = K * U * abs(dist) + abs(dist * mp.tan(aw)) * daw + abs(a0 * mp.sin(ar) / mp.cos(aw)) * ar * 2 * U
    out = {"reference_center_distance": (a0, K * U * abs(a0)),
           "center_distance": (dist, tol_d),
           "working_pressure_angle": (aw * 180 / mp.pi, tol_aw),
           "center_distance_modification": ((dist - a0) / m, (tol_d + K * U * abs(a0)) / abs(m))}
    return out


for args in ((2, 20, 40, 20, 0, 0), (2, 20, 40, 20, 0.1, 0.2), (3, 17, 33, 20, 0.5, -0.5), (1, 12, 50, 20, 0.6, 0.3),
             (5, 9, 41, 20, 0.6, 0.2), (2.5, 25, 75, 14.5, 0.25, 0.25), (4, 30, 31, 25, -0.4, -0.3),
             (1.5, 100, 400, 20, 2, 3), (10, 15, 15, 30, 1, 1), (6.5, 18, 72, 22.5, -0.2, 0.7),
             (2, 1000, 100000, 20, 1, 1), (2, 20, 40, 20, 1e-12, 0), (2, 13, 19, 20, -1.2, -1.0)):
    m, z1, z2, a, x1, x2 = args
    out = cd_ref(*args)
    full = [float(v) for v in args]
    if out is None:
        ERRORS.append(("cad.gear_center_distance", full, "DOMAIN"))
        continue
    for key, (v, t) in out.items():
        CASES.append(("cad.gear_center_distance", full, {key: float(v)}, float(t)))
CASES.append(("cad.gear_center_distance", [2.0, 20.0, 40.0], {"center_distance": 60.0, "working_pressure_angle": 20.0,
              "center_distance_modification": 0.0}, 1e-12))
# inv a_w <= 0
ERRORS.append(("cad.gear_center_distance", [2.0, 10.0, 10.0, 20.0, -5.0, -5.0], "DOMAIN"))
for a in (["2", 20.0, 40.0], [2.0, 20.0, "40"]):
    ERRORS.append(("cad.gear_center_distance", a, "TYPE"))
for a in ([2.0, 20.0], [2.0, 20.0, 40.0, 20.0, 0.0, 0.0, 0.0]):
    ERRORS.append(("cad.gear_center_distance", a, "ARG"))

MODS = J("iso54_modules.json")["rows"]
S1 = sorted(F(r["module"]) for r in MODS if r["series"] == "I")
SALL = sorted(F(r["module"]) for r in MODS)


def _nearest(v, pool):
    best = None
    for c in pool:
        if best is None or abs(c - v) < abs(best - v) or (abs(c - v) == abs(best - v) and c > best):
            best = c
    return best


for r in MODS:
    v = F(r["module"])
    CASES.append(("cad.gear_module", [float(v)], {"standard": True, "series": r["series"], "avoid": v == F("6.5"),
                  "nearest": float(v), "nearest_series_I": float(_nearest(v, S1))}, 0))
probe = set()
for i in range(len(SALL) - 1):
    probe.add((SALL[i] + SALL[i + 1]) / 2)
    probe.add(SALL[i] + (SALL[i + 1] - SALL[i]) / 3)
for i in range(len(S1) - 1):
    probe.add((S1[i] + S1[i + 1]) / 2)
for v in sorted(probe):
    if v in SALL:
        continue
    fv = float(v)
    if Fr(fv) != v:
        continue  # only exactly representable probes (ties must be exact)
    CASES.append(("cad.gear_module", [fv], {"standard": False, "series": None, "avoid": False,
                  "nearest": float(_nearest(v, SALL)), "nearest_series_I": float(_nearest(v, S1))}, 0))
for v in (0.5, 0.999, 0.01, 50.5, 60.0, 1000.0):
    end = F(1) if v < 1 else F(50)
    CASES.append(("cad.gear_module", [v], {"standard": False, "series": None, "avoid": False,
                  "nearest": float(end), "nearest_series_I": float(end)}, 0))
ERRORS.append(("cad.gear_module", ["2"], "TYPE"))
ERRORS.append(("cad.gear_module", [], "ARG"))
for a in ([0.0], [-1.0]):
    ERRORS.append(("cad.gear_module", a, "DOMAIN"))

# --------------------------------------------------------------------------
# Ampacity (IS 3961 Part V)
# --------------------------------------------------------------------------
A = J("is3961_5_copper_complete.json")
TB = A["tables"]
T8 = A["table8"]


def _col(table, idx):
    return {r["nominal_cross_sectional_area_mm2"]: list(r.values())[2 + idx] for r in TB[table]["rows"]}


ARR = {  # arrangement -> [(table, column index, default protection)], core type, three-phase
    "conduit_2": ([("table1", 0), ("table2", 0)], "single", False),
    "conduit_3": ([("table1", 1), ("table2", 1)], "single", True),
    "clipped_2": ([("table1", 2), ("table2", 2)], "single", False),
    "clipped_3": ([("table1", 3), ("table2", 3)], "single", True),
    "flat": ([("table2", 4)], "single", None),
    "trefoil": ([("table2", 5)], "single", True),
    "twin_conduit": ([("table3", 0)], "multi", False),
    "multi_conduit": ([("table3", 1)], "multi", True),
    "twin_clipped": ([("table3", 2), ("table4", 0)], "multi", False),
    "multi_clipped": ([("table3", 3), ("table4", 1)], "multi", True),
    "twin_defined": ([("table3", 4), ("table4", 2)], "multi", False),
    "multi_defined": ([("table3", 5), ("table4", 3)], "multi", True),
}
DEFAULT_PROT = {"table1": "coarse", "table2": "close", "table3": "coarse", "table4": "close"}
AMB = T8["b_ambient_temperature"]
AMB_T = AMB["ambient_temperature_C"]
AMB_F = {"coarse": AMB["rating factor for cables: cables having coarse excess-current protection"],
         "close": AMB["rating factor for cables: cables having close excess-current protection"],
         "cord": AMB["rating factor flexible cords"]}
GRP = T8["c_groups"]
GRP_F = {"single": GRP["rating factor: single-core cables"], "multi": GRP["rating factor: twin and multi-core"]}
PROT_F = {"close": F(T8["a_class_of_excess_current_protection"]["rating factor close excess-current protection"]),
          "coarse": F(T8["a_class_of_excess_current_protection"]["rating factor coarse excess-current protection"])}


def amp_ref(size, arr, ambient=40, protection=None, circuits=1):
    if arr == "flexible_cord":
        base = {r["nominal_cross_sectional_area_mm2"]: r[list(r)[2]] for r in TB["table5"]["rows"]}.get(size)
        if base is None or protection is not None or circuits != 1:
            return None
        if ambient not in AMB_T or AMB_F["cord"][AMB_T.index(ambient)] is None:
            return None
        f = F(AMB_F["cord"][AMB_T.index(ambient)])
        return F(base) * f, F(base)
    cols, core, threephase = ARR[arr]
    for table, idx in cols:
        base = _col(table, idx).get(size)
        if size in _col(table, idx):
            break
    else:
        return None
    if base is None:
        return None
    default = DEFAULT_PROT[table]
    prot = protection or default
    fac = F(1)
    if prot != default:
        fac *= PROT_F[prot]
    if ambient not in AMB_T:
        return None
    fac *= F(AMB_F[prot][AMB_T.index(ambient)])
    if circuits != 1:
        if circuits not in GRP["circuits"]:
            return None
        if circuits >= 16 and core == "single" and threephase:
            return None
        fac *= F(GRP_F[core][GRP["circuits"].index(circuits)])
    return F(base) * fac, F(base)


def _default_prot(size, arr):
    for table, idx in ARR[arr][0]:
        if size in _col(table, idx):
            return DEFAULT_PROT[table]
    return "coarse"


def _amp_case(args):
    ref = amp_ref(*args)
    a = [float(args[0]), args[1]] + list(args[2:])
    if ref is None:
        ERRORS.append(("elec.ampacity", a, "DOMAIN"))
        return
    prod, base = ref
    CASES.append(("elec.ampacity", a, {"rating_a": float(prod), "base_a": float(base)}, 4 * U * float(prod)))


SIZES = [1, 1.5, 2.5, 4, 6, 10, 16, 25, 35, 50, 70, 95, 120, 150, 185, 240, 300, 400]
for arr in ARR:
    for s in SIZES:
        _amp_case((s, arr))
        _amp_case((s, arr, 40, "close"))
        _amp_case((s, arr, 40, "coarse"))
for arr in ("conduit_2", "clipped_3", "trefoil", "flat", "twin_clipped", "multi_defined"):
    for s in (2.5, 25, 95, 300):
        for amb in AMB_T + [20, 42, 70]:
            _amp_case((s, arr, amb))
        for prot in ("close", "coarse"):
            _amp_case((s, arr, 55, prot))
        for n in GRP["circuits"] + [7, 21]:
            _amp_case((s, arr, 40, None, n))
            _amp_case((s, arr, 30, "close", n))
            _amp_case((s, arr, 40, _default_prot(s, arr), n))
for s in (0.5, 0.75, 1.0, 1.5, 2.5, 4.0, 3.0):
    for amb in AMB_T:
        _amp_case((s, "flexible_cord", amb))
ERRORS.append(("elec.ampacity", [1.5, "flexible_cord", 40, "close"], "DOMAIN"))
ERRORS.append(("elec.ampacity", [1.5, "flexible_cord", 40, None, 2], "DOMAIN"))
for a in ([7.0, "conduit_2"], [0.0, "conduit_2"], [-1.0, "conduit_2"], [500.0, "clipped_2"], [25.0, "bunched"],
          [25.0, "conduit_2", 40, "medium"]):
    ERRORS.append(("elec.ampacity", a, "DOMAIN"))
for a in (["25", "conduit_2"], [25.0, 2], [25.0, "conduit_2", "40"]):
    ERRORS.append(("elec.ampacity", a, "TYPE"))
for a in ([25.0], [], [25.0, "conduit_2", 40, "close", 2, 1]):
    ERRORS.append(("elec.ampacity", a, "ARG"))

# --------------------------------------------------------------------------
# Known defects (engine result recorded after a run; see run_report.txt)
# --------------------------------------------------------------------------
_DEF = D / "known_defects.json"
KNOWN_DEFECTS = []
if _DEF.exists():
    with open(_DEF, encoding="utf-8") as fh:
        _bad = {(e[0], json.dumps(e[1]), e[4]): e for e in json.load(fh)}
    keep, keep_e = [], []
    for c in CASES:
        e = _bad.get((c[0], json.dumps(c[1]), json.dumps(c[2], sort_keys=True)))
        if e is not None:
            KNOWN_DEFECTS.append((c[0], c[1], e[2], c[2], e[3]))
        else:
            keep.append(c)
    for c in ERRORS:
        e = _bad.get((c[0], json.dumps(c[1]), json.dumps(c[2])))
        if e is not None:
            KNOWN_DEFECTS.append((c[0], c[1], e[2], c[2], e[3]))
        else:
            keep_e.append(c)
    CASES, ERRORS = keep, keep_e
