"""Generate src/cad_tables_v2.rs from the reconciled standard transcriptions in
full_audit/standards/ (see docs/THEME_CAD_STANDARDS.md for their provenance).

    python scripts/gen_cad_tables_v2.py          # write
    python scripts/gen_cad_tables_v2.py --check  # fail if the file is stale
"""
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STD = ROOT / "full_audit" / "standards"
OUT = ROOT / "src" / "cad_tables_v2.rs"


def load(name):
    return json.loads((STD / name).read_text(encoding="utf-8"))


def f64(x):
    s = repr(float(x))
    return s if ("." in s or "e" in s) else s + ".0"


def opt_i32(v):
    if v is None:
        return "None"
    if isinstance(v, int):
        return f"Some({v})"
    raise ValueError(v)


def opt_delta(v):
    """Some((value, adds_delta)) from an int or a printed '-12+Δ' string."""
    if v is None:
        return "None"
    if isinstance(v, int):
        return f"Some(({v}, false))"
    s = v.replace(" ", "").replace("\u2212", "-")
    if not s.endswith("+Δ"):
        raise ValueError(v)
    return f"Some(({int(s[:-2])}, true))"


def iso286():
    it = load("iso286_it.json")
    shaft = load("iso286_shaft_fd.json")
    hole = load("iso286_hole_fd.json")
    delta = load("iso286_delta.json")
    out = []
    it_rows = it["rows"]
    out.append("/// ISO 286-1 table 1 size steps (upper limits, mm, inclusive).")
    out.append(f"pub const IT_UPPER: [f64; {len(it_rows)}] = [" + ", ".join(f64(r["size_step"][1]) for r in it_rows) + "];")
    grades = ["IT01", "IT0"] + [f"IT{n}" for n in range(1, 19)]
    out.append("/// Standard tolerance grades IT01, IT0, IT1..IT18 in micrometres (IT12..IT18 printed in mm, converted exactly).")
    out.append(f"pub const IT_UM: [[f64; 20]; {len(it_rows)}] = [")
    for r in it_rows:
        vals = []
        for g in grades:
            if f"{g}_um" in r:
                v = r[f"{g}_um"]
            else:
                v = Decimal(str(r[f"{g}_mm"])) * 1000
            vals.append(f64(v) if v is not None else "f64::NAN")
        out.append("    [" + ", ".join(vals) + "],")
    out.append("];")
    rows = shaft["rows"]
    assert [r["size_step"] for r in rows] == [r["size_step"] for r in hole["rows"]]
    out.append("/// ISO 286-1 tables 2 and 3 size steps, intermediate (upper limits, mm, inclusive).")
    out.append(f"pub const FD_UPPER: [f64; {len(rows)}] = [" + ", ".join(f64(r["size_step"][1]) for r in rows) + "];")
    scols = [c for c in shaft["columns"] if c not in ("size_step", "main_step", "js", "note")]
    out.append("/// Shaft fundamental deviations (um): es for a..h, ei for j..zc; None where not defined.")
    out.append(f"pub const SHAFT_FD: [(&str, [Option<i32>; {len(rows)}]); {len(scols)}] = [")
    for c in scols:
        out.append(f'    ("{c}", [' + ", ".join(opt_i32(r.get(c)) for r in rows) + "]),")
    out.append("];")
    hcols = [c for c in hole["columns"] if c not in ("size_step", "main_step", "JS", "P_to_ZC_upto_IT7", "note")]
    out.append("/// Hole fundamental deviations (um): EI for A..H, ES for J..ZC (P..ZC: grades above IT7);")
    out.append("/// (value, true) where the table prints value + delta.")
    out.append(f"pub const HOLE_FD: [(&str, [Option<(i32, bool)>; {len(rows)}]); {len(hcols)}] = [")
    for c in hcols:
        out.append(f'    ("{c}", [' + ", ".join(opt_delta(r.get(c)) for r in hole["rows"]) + "]),")
    out.append("];")
    drows = delta["rows"]
    out.append("/// Delta values for IT3..IT8 (um), expanded onto the intermediate steps; NaN above 500 mm, where none are printed.")
    out.append(f"pub const DELTA: [[f64; 6]; {len(rows)}] = [")
    for r in rows:
        lo, hi = r["size_step"]
        d = [x for x in drows if x["size_step"][0] <= lo and hi <= x["size_step"][1]]
        assert len(d) == 1, r["size_step"]
        out.append("    [" + ", ".join(f64(d[0][f"IT{g}"]) if d[0][f"IT{g}"] is not None else "f64::NAN" for g in range(3, 9)) + "],")
    out.append("];")
    return out


def oi(v):
    return "None" if v is None else f"Some({int(v)})"


def threads():
    out = []
    fd = load("thread_fd.json")["rows"]
    out.append("/// ISO 965-1 table 1 (IS 14962-1): fundamental deviations in um by pitch:")
    out.append("/// es for e, f, g, h, then EI for G, H.")
    out.append(f"pub const THREAD_FD: [(f64, [Option<i32>; 6]); {len(fd)}] = [")
    for r in fd:
        out.append(f"    ({f64(r['pitch_mm'])}, [" + ", ".join(oi(r[c]) for c in ("e_es", "f_es", "g_es", "h_es", "G_EI", "H_EI")) + "]),")
    out.append("];")
    td1 = load("thread_td1.json")["rows"]
    out.append("/// ISO 965-1 table 3: TD1 (internal minor diameter) in um by pitch, grades 4..8.")
    out.append(f"pub const THREAD_TD1: [(f64, [Option<i32>; 5]); {len(td1)}] = [")
    for r in td1:
        out.append(f"    ({f64(r['pitch_mm'])}, [" + ", ".join(oi(r[f'grade_{g}']) for g in range(4, 9)) + "]),")
    out.append("];")
    td = load("thread_td.json")["rows"]
    out.append("/// ISO 965-1 table 4: Td (external major diameter) in um by pitch, grades 4, 6, 8.")
    out.append(f"pub const THREAD_TD: [(f64, [Option<i32>; 3]); {len(td)}] = [")
    for r in td:
        out.append(f"    ({f64(r['pitch_mm'])}, [" + ", ".join(oi(r[f'grade_{g}']) for g in (4, 6, 8)) + "]),")
    out.append("];")
    td2 = load("thread_td2.json")["rows"]
    for table, name, grades, doc in (("TD2_internal", "THREAD_TD2_INTERNAL", range(4, 9), "table 5: TD2 (internal pitch diameter), grades 4..8"),
                                     ("Td2_external", "THREAD_TD2_EXTERNAL", range(3, 10), "table 6: Td2 (external pitch diameter), grades 3..9")):
        rows = [r for r in td2 if r["table"] == table]
        out.append(f"/// ISO 965-1 {doc}, in um by basic major diameter step (over lower up to and including upper) and pitch.")
        out.append(f"pub const {name}: [(f64, f64, f64, [Option<i32>; {len(grades)}]); {len(rows)}] = [")
        for r in rows:
            lo, hi = r["basic_major_diameter"]
            out.append(f"    ({f64(lo)}, {f64(hi)}, {f64(r['pitch_mm'])}, [" + ", ".join(oi(r[f'grade_{g}']) for g in grades) + "]),")
        out.append("];")
    pit = load("thread_pitches.json")["rows"]
    out.append("/// ISO 261 table 2 (IS 4218-2): nominal diameter, choice column, coarse pitch, fine pitches,")
    out.append("/// and the fine pitches printed in parentheses (to be avoided); NaN coarse where only fine pitches are printed.")
    out.append(f"pub const THREAD_PITCHES: [(f64, u8, f64, &[f64], &[f64]); {len(pit)}] = [")
    for r in pit:
        fine = ", ".join(f64(x) for x in r["fine_pitches_mm"])
        avoid = ", ".join(f64(x) for x in r["fine_pitches_in_parentheses"])
        out.append(f"    ({f64(r['nominal_diameter_mm'])}, {r['choice_column']}, {f64(r['coarse_pitch_mm']) if r['coarse_pitch_mm'] is not None else 'f64::NAN'}, &[{fine}], &[{avoid}]),")
    out.append("];")
    return out


def keys():
    rows = load("keys_parallel.json")["rows"]
    cols = ["key_b", "key_h", "key_tol_b_h9_upper", "key_tol_b_h9_lower", "key_tol_h_upper", "key_tol_h_lower",
            "key_chamfer_s_min", "key_chamfer_s_max", "key_length_min", "key_length_max",
            "running_fit_shaft_H9_upper", "running_fit_shaft_H9_lower", "running_fit_hub_D10_upper", "running_fit_hub_D10_lower",
            "light_drive_fit_shaft_N9_upper", "light_drive_fit_shaft_N9_lower", "light_drive_fit_hub_Js9_upper", "light_drive_fit_hub_Js9_lower",
            "force_fit_shaft_and_hub_P9_upper", "force_fit_shaft_and_hub_P9_lower",
            "t1", "t1_tol_upper", "t1_tol_lower", "t2", "t2_tol_upper", "t2_tol_lower", "r_min", "r_max"]
    out = ["/// IS 2048:1983 parallel keys and keyways (mm), by shaft diameter step (over lower up to and including upper).",
           "/// Columns: " + ", ".join(cols) + "."]
    out.append(f"pub const KEYS: [(f64, f64, [f64; {len(cols)}]); {len(rows)}] = [")
    for r in rows:
        lo, hi = r["shaft_dia"]
        assert r["keyway_b"] == r["key_b"]
        out.append(f"    ({f64(lo)}, {f64(hi)}, [" + ", ".join(f64(r[c]) if r[c] is not None else "f64::NAN" for c in cols) + "]),")
    out.append("];")
    return out


def bearings():
    rows = load("bearing_iso492.json")["rows"]
    out = ["/// IS 5692:1988 (aligned with ISO 492:1986), normal tolerance class: mean diameter deviation",
           "/// (inner ring bore delta_dmp, outer ring outside diameter delta_Dmp) in um: (inner, lower, upper, high, low)."]
    out.append(f"pub const BEARING_DMP: [(bool, f64, f64, i32, i32); {len(rows)}] = [")
    for r in rows:
        lo, hi = r["size_step"]
        out.append(f"    ({str(r['ring'] == 'inner').lower()}, {f64(lo)}, {f64(hi)}, {int(r['dmp_high'])}, {int(r['dmp_low'])}),")
    out.append("];")
    return out


def gears():
    rows = load("gear_modules.json")["rows"]
    out = ["/// ISO 54 (IS 2535-2) modules in mm: (module, series 1 or 2, printed in parentheses: to be avoided)."]
    out.append(f"pub const GEAR_MODULES: [(f64, u8, bool); {len(rows)}] = [")
    for r in rows:
        out.append(f"    ({f64(r['module_mm'])}, {1 if r['series'] == 'I' else 2}, {str(bool(r['in_parentheses'])).lower()}),")
    out.append("];")
    return out


AMPACITY_COLUMNS = [
    "single_core_conduit_2cables_1ph_A", "single_core_conduit_3or4cables_3ph_A",
    "single_core_clipped_2cables_1ph_A", "single_core_clipped_3or4cables_3ph_A",
    "single_core_defined_flat_or_vertical_A", "single_core_defined_trefoil_A",
    "twin_conduit_A", "three_four_core_conduit_A", "twin_clipped_A", "three_four_core_clipped_A",
    "twin_defined_A", "three_four_core_defined_A",
]


def ampacity():
    d = load("ampacity_is3961_5.json")
    rows = d["rows"]
    out = ["/// IS 3961 (Part V):1968 copper PVC cables, single-circuit current ratings in A (40 C ambient,",
           "/// 70 C conductor): (size mm2, close protection table?, columns " + ", ".join(AMPACITY_COLUMNS) + ").",
           "/// Tables 1 and 3 (1-50 mm2) assume coarse excess-current protection, tables 2 and 4 (70-400 mm2) close."]
    out.append(f"pub const AMPACITY: [(f64, bool, [Option<i32>; {len(AMPACITY_COLUMNS)}]); {len(rows)}] = [")
    for r in rows:
        close = r["size_mm2"] >= 70
        out.append(f"    ({f64(r['size_mm2'])}, {str(close).lower()}, [" + ", ".join(oi(r[c]) for c in AMPACITY_COLUMNS) + "]),")
    out.append("];")
    flex = d["flexible_cords_table5"]
    out.append("/// Table 5 flexible cords: (size mm2, rating A).")
    out.append(f"pub const AMPACITY_FLEX: [(f64, i32); {len(flex)}] = [" + ", ".join(f"({f64(r['size_mm2'])}, {int(r['rating_dc_or_1ph_or_3ph_ac_A'])})" for r in flex) + "];")
    t8 = d["rating_factors_table8"]
    a = t8["a_excess_current_protection"]
    out.append(f"/// Table 8 a): rating factor for close protection (on the coarse tables) and coarse (on the close tables).")
    out.append(f"pub const AMPACITY_CLOSE_FACTOR: f64 = {f64(a['close'])};")
    out.append(f"pub const AMPACITY_COARSE_FACTOR: f64 = {f64(a['coarse'])};")
    b = t8["b_ambient_temperature"]
    n = len(b["ambient_C"])
    out.append("/// Table 8 b): ambient temperature (C) and rating factors for coarse-protected cables, close-protected")
    out.append("/// cables and flexible cords (NaN where none is printed).")
    out.append(f"pub const AMPACITY_AMBIENT: [(f64, f64, f64, f64); {n}] = [")
    for i in range(n):
        fl = b["flexible_cords"][i]
        out.append(f"    ({f64(b['ambient_C'][i])}, {f64(b['cables_coarse_protection'][i])}, {f64(b['cables_close_protection'][i])}, {f64(fl) if fl is not None else 'f64::NAN'}),")
    out.append("];")
    c = t8["c_groups"]
    m = len(c["number_of_circuits"])
    out.append("/// Table 8 c): number of circuits and grouping factors for single-core and for twin and multi-core cables.")
    out.append(f"pub const AMPACITY_GROUPING: [(u32, f64, f64); {m}] = [")
    for i in range(m):
        out.append(f"    ({c['number_of_circuits'][i]}, {f64(c['single_core_cables'][i])}, {f64(c['twin_and_multi_core'][i])}),")
    out.append("];")
    return out


def main():
    lines = ["// @generated by scripts/gen_cad_tables_v2.py from full_audit/standards/; do not edit.", ""]
    lines += iso286()
    lines += threads()
    lines += keys()
    lines += bearings()
    lines += gears()
    lines += ampacity()
    text = "\n".join(lines) + "\n"
    if "--check" in sys.argv:
        if OUT.read_text(encoding="utf-8") != text:
            print("src/cad_tables_v2.rs is stale: run scripts/gen_cad_tables_v2.py")
            return 1
        print("src/cad_tables_v2.rs is current")
        return 0
    OUT.write_bytes(text.encode("utf-8"))
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
