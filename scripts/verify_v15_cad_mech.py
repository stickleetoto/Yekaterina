"""Real-process verification of the v1.5 mechanical design aids (CAD week 3).

Threads and clearance holes are checked against full_audit/iso_thread_reference.json,
transcribed from scans of ISO 261, ISO 273, ISO 724 and ISO 898-1 separately
from the Rust tables:

1. The Rust ISO 261 and ISO 273 tables equal the reference transcription.
2. The ISO 261 diameter/pitch pairs for M11..M40 equal the pairs printed on the
   ISO 724 page, a second standard listing the same combinations.
3. Every ISO 261 combination is accepted and every other pitch refused.
4. Pitch and minor diameters equal ISO 724 to its three printed decimals.
5. Tensile stress areas equal ISO 898-1 to its three printed significant figures.
6. Every ISO 273 hole and series.

Sheet metal is checked against plain Python arithmetic, and section properties
against closed forms: a rectangle and an I section drawn as polygons, and a
tube approximated by a 720-sided polygon with a hole.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "golden"))
from mcp_client import StdioMcpClient, mcp_text

REFERENCE = ROOT / "full_audit" / "iso_thread_reference.json"
SOURCE = ROOT / "src" / "cad_mech_v15.rs"


def decode(sample):
    text = mcp_text(sample.response)
    if not text:
        raise AssertionError("empty MCP tool response")
    return json.loads(text)


def rust_tables():
    src = SOURCE.read_text(encoding="utf-8")
    block = lambda name: src.split(f"const {name}")[1].split("];")[0]
    iso261 = []
    for d, coarse, fine in re.findall(r"\(([\d.]+), ([\d.]+), &\[([\d., ]*)\]\)", block("ISO261")):
        iso261.append([float(d), float(coarse) or None, [float(x) for x in fine.split(",") if x.strip()]])
    iso273 = []
    for d, holes in re.findall(r"\(([\d.]+), \[([\d., ]+)\]\)", block("ISO273")):
        iso273.append([float(d)] + [float(x) for x in holes.split(",")])
    return iso261, iso273


def sig3(x: float) -> float:
    """Round half away from zero to three significant figures, as printed."""
    digits = 3 - int(math.floor(math.log10(abs(x)))) - 1
    scale = 10.0 ** digits
    return math.floor(x * scale + 0.5) / scale


def round3(x: float) -> float:
    return math.floor(x * 1000 + 0.5) / 1000


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: verify_v15_cad_mech.py <yekaterina-executable>", file=sys.stderr)
        return 2
    ref = json.loads(REFERENCE.read_text(encoding="utf-8"))
    failures: list[str] = []
    counts = {}

    # 1. Rust tables against the separate transcription.
    iso261, iso273 = rust_tables()
    ref261 = [[float(d), float(c) if c else None, [float(x) for x in f]] for d, c, f in ref["iso261_diameter_coarse_fine"]]
    ref273 = [[float(x) for x in row] for row in ref["iso273_diameter_fine_medium_coarse"]]
    if iso261 != ref261:
        diff = [(a, b) for a, b in zip(iso261, ref261) if a != b][:5]
        failures.append(f"ISO 261 table differs ({len(iso261)} vs {len(ref261)} rows): {diff}")
    if iso273 != ref273:
        diff = [(a, b) for a, b in zip(iso273, ref273) if a != b][:5]
        failures.append(f"ISO 273 table differs ({len(iso273)} vs {len(ref273)} rows): {diff}")

    # 2. ISO 261 pairs against the pairs ISO 724 prints for M11..M40.
    pairs_261 = {(d, p) for d, c, f in ref261 if 11 <= d <= 40 for p in ([c] if c else []) + f}
    pairs_724 = {(float(d), float(p)) for d, p, _, _ in ref["iso724_d_p_d2_d1"]}
    if pairs_261 != pairs_724:
        failures.append(f"ISO 261 vs ISO 724 pairs: only 261 {sorted(pairs_261 - pairs_724)}, "
                        f"only 724 {sorted(pairs_724 - pairs_261)}")

    with StdioMcpClient(sys.argv[1], timeout=30.0) as client:
        def run(op, args):
            out = decode(client.tool_call("yk.compute", {"op": op, "a": args}))
            return out["r"] if "r" in out else ("e", out.get("e"))

        def fmt(x: float) -> str:
            return f"{x:g}"

        # 3. Every combination accepted, other pitches refused.
        series = sorted({p for _, c, f in ref261 for p in ([c] if c else []) + f})
        accepted = refused = 0
        for d, coarse, fine in ref261:
            plain = run("cad.metric_thread", [f"M{fmt(d)}"])
            if coarse:
                if not isinstance(plain, dict) or plain["pitch_mm"] != coarse or not plain["coarse"]:
                    failures.append(f"M{fmt(d)} coarse: {plain}")
            elif plain != ("e", "DOMAIN"):
                failures.append(f"M{fmt(d)} has no coarse pitch but gave {plain}")
            allowed = set(fine) | ({coarse} if coarse else set())
            for p in series:
                got = run("cad.metric_thread", [f"M{fmt(d)}x{fmt(p)}"])
                if p in allowed:
                    accepted += 1
                    if not isinstance(got, dict) or got["pitch_mm"] != p or got["coarse"] != (p == coarse):
                        failures.append(f"M{fmt(d)}x{fmt(p)}: {got}")
                else:
                    refused += 1
                    if got != ("e", "DOMAIN"):
                        failures.append(f"M{fmt(d)}x{fmt(p)} is not in ISO 261 but gave {got}")
        counts["iso261 accepted"] = accepted
        counts["iso261 refused"] = refused

        # 4. ISO 724 basic dimensions.
        for d, p, d2, d1 in ref["iso724_d_p_d2_d1"]:
            got = run("cad.metric_thread", [f"M{fmt(d)}x{fmt(p)}"])
            if round3(got["pitch_diameter_mm"]) != d2 or round3(got["minor_diameter_mm"]) != d1:
                failures.append(f"M{fmt(d)}x{fmt(p)}: d2 {got['pitch_diameter_mm']} d1 {got['minor_diameter_mm']}, "
                                f"ISO 724 {d2} {d1}")
        counts["iso724 rows"] = len(ref["iso724_d_p_d2_d1"])

        # 5. ISO 898-1 stress areas.
        rows = [(d, None, a) for d, a in ref["iso898_1_coarse_stress_area"]] + ref["iso898_1_fine_stress_area"]
        for d, p, area in rows:
            name = f"M{fmt(d)}" + (f"x{fmt(p)}" if p else "")
            got = run("cad.metric_thread", [name])["tensile_stress_area_mm2"]
            if sig3(got) != area:
                failures.append(f"{name}: stress area {got}, ISO 898-1 {area}")
        counts["iso898-1 rows"] = len(rows)

        # 6. ISO 273 clearance holes.
        for d, fine, medium, coarse in ref273:
            for name, expected in (("fine", fine), ("medium", medium), ("coarse", coarse)):
                got = run("cad.clearance_hole", [d, name])
                if got != expected:
                    failures.append(f"clearance hole {fmt(d)} {name}: {got}, ISO 273 {expected}")
        counts["iso273 holes"] = 3 * len(ref273)

        # 7. Sheet metal against plain arithmetic.
        for t, r, deg, k in ((1, 1, 90, 0.33), (2, 0, 45, 0.25), (3, 6, 120, 0.44), (0.8, 0.5, 135, 0.4)):
            th = math.radians(deg)
            ba = th * (r + k * t)
            bd = 2 * (r + t) * math.tan(th / 2) - ba
            got_ba = run("cad.bend_allowance", [t, r, th, k])
            got_bd = run("cad.bend_deduction", [t, r, th, k])
            got_k = run("cad.k_factor", [t, r, th, ba])
            if abs(got_ba - ba) > 1e-9 or abs(got_bd - bd) > 1e-9 or abs(got_k - k) > 1e-9:
                failures.append(f"bend {t},{r},{deg},{k}: {got_ba} {got_bd} {got_k}")
            flanges = [40.0, 25.0, 30.0]
            flat = run("cad.sheet_flat_length", [flanges, [th, th], t, r, k])
            if abs(flat - (sum(flanges) - 2 * bd)) > 1e-9:
                failures.append(f"flat length {t},{r},{deg},{k}: {flat}")
        torque = run("cad.bolt_torque", [35000, 12, 0.18])
        if abs(torque - 0.18 * 35000 * 12 / 1000) > 1e-9:
            failures.append(f"bolt torque: {torque}")

        # 8. Sections against closed forms.
        def near(a, b, rel):
            return abs(a - b) <= rel * max(abs(b), 1.0)

        b, h = 30.0, 80.0
        rect = run("geo.rect_section", [b, h])
        poly = run("geo.polygon_section", [[[5, -7], [5 + b, -7], [5 + b, h - 7], [5, h - 7]], []])
        for key in ("area", "ix", "iy", "sx", "sy", "rx", "ry", "ip"):
            if not near(poly[key], rect[key], 1e-12):
                failures.append(f"rectangle {key}: polygon {poly[key]}, closed form {rect[key]}")
        if not near(rect["ix"], b * h ** 3 / 12, 1e-12):
            failures.append(f"rectangle ix {rect['ix']}")

        B, H, tf, tw = 120.0, 240.0, 12.0, 8.0
        ib = run("geo.i_section", [B, H, tf, tw])
        x0, x1 = (B - tw) / 2, (B + tw) / 2
        outline = [[0, 0], [B, 0], [B, tf], [x1, tf], [x1, H - tf], [B, H - tf], [B, H], [0, H],
                   [0, H - tf], [x0, H - tf], [x0, tf], [0, tf]]
        ip = run("geo.polygon_section", [outline, []])
        for key in ("area", "ix", "iy", "sx", "sy"):
            if not near(ip[key], ib[key], 1e-12):
                failures.append(f"I section {key}: polygon {ip[key]}, closed form {ib[key]}")
        if abs(ip["ixy"]) > 1e-6 * ib["ix"]:
            failures.append(f"I section ixy {ip['ixy']}")

        D, d, n = 50.0, 40.0, 720
        tube = run("geo.circle_section", [D, d])
        circle = lambda rad, k: [[rad * math.cos(2 * math.pi * i / n), rad * math.sin(2 * math.pi * i / n)]
                                 for i in (range(n) if k > 0 else range(n - 1, -1, -1))]
        approx = run("geo.polygon_section", [circle(D / 2, 1), [circle(d / 2, -1)]])
        for key in ("area", "ix", "iy", "ip"):
            if not near(approx[key], tube[key], 1e-4):
                failures.append(f"tube {key}: 720-gon {approx[key]}, closed form {tube[key]}")
        if not near(tube["ix"], math.pi / 64 * (D ** 4 - d ** 4), 1e-12):
            failures.append(f"tube ix {tube['ix']}")

        # A rotated rectangle: principal moments are the rectangle's own.
        a = math.radians(30)
        pts = [[x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)]
               for x, y in ((0, 0), (b, 0), (b, h), (0, h))]
        rot = run("geo.polygon_section", [pts, []])
        if not (near(rot["i1"], rect["ix"], 1e-9) and near(rot["i2"], rect["iy"], 1e-9)):
            failures.append(f"rotated rectangle principal moments {rot['i1']}, {rot['i2']}")
        if abs(abs(rot["principal_angle_rad"]) - a) > 1e-9 and abs(abs(rot["principal_angle_rad"]) - (math.pi / 2 - a)) > 1e-9:
            failures.append(f"rotated rectangle principal angle {rot['principal_angle_rad']}")

        # 9. Discovery.
        for query, expected in {
            "bend allowance": "cad.bend_allowance", "bend deduction": "cad.bend_deduction",
            "flat pattern length": "cad.sheet_flat_length", "k factor": "cad.k_factor",
            "metric thread M8": "cad.metric_thread", "tap drill size": "cad.metric_thread",
            "clearance hole M10": "cad.clearance_hole", "bolt tightening torque": "cad.bolt_torque",
            "section properties": "geo.polygon_section", "rectangular section modulus": "geo.rect_section",
            "tube section": "geo.circle_section", "i beam section": "geo.i_section",
        }.items():
            hits = decode(client.tool_call("yk.find", {"q": query, "l": 5})).get("r", [])
            if not hits or hits[0] != expected:
                failures.append(f"yk.find({query!r}) -> {hits}, expected {expected} first")

    if failures:
        for line in failures[:25]:
            print(f"FAIL: {line}")
        print(f"V1.5 CAD MECHANICAL FAIL: {len(failures)} problems")
        return 1
    print("V1.5 CAD MECHANICAL PASS")
    print("ISO checks: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    print("Sheet metal, bolt torque, section closed forms, principal axes, discovery: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
