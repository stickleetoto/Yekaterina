"""Real-process verification of the v1.5 CAD standards and drafting operations.

ISO 286: every row of full_audit/iso286_2_reference.json (an independent
transcription of the ISO 286-2 limit-deviation tables, 59 classes up to
500 mm) must equal cad.hole_limits / cad.shaft_limits at the middle and at the
upper end of its size step, apart from the documented known_differences.
The IT values are also checked against the ISO 286-1 tolerance-factor
formulas and the fundamental deviations of d, e, f, g, n against their
formulas, both within rounding.

Tolerance stacks, inch fractions and degrees-minutes-seconds are checked
against plain Python arithmetic.
"""
from __future__ import annotations

import json
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "golden"))
from mcp_client import StdioMcpClient, mcp_text

REFERENCE = ROOT / "full_audit" / "iso286_2_reference.json"
IT_STEPS = [0, 3, 6, 10, 18, 30, 50, 80, 120, 180, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150]
IT_FACTOR = {5: 7, 6: 10, 7: 16, 8: 25, 9: 40, 10: 64, 11: 100}


def decode(sample):
    text = mcp_text(sample.response)
    if not text:
        raise AssertionError("empty MCP tool response")
    return json.loads(text)


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: verify_v15_cad_std.py <yekaterina-executable>", file=sys.stderr)
        return 2
    ref = json.loads(REFERENCE.read_text(encoding="utf-8"))
    known = {(d["class"], d["above"], d["up_to"]): d for d in ref["known_differences"]}
    failures: list[str] = []
    rows = 0

    with StdioMcpClient(sys.argv[1], timeout=30.0) as client:
        def run(op, args):
            out = decode(client.tool_call("yk.compute", {"op": op, "a": args}))
            return out["r"] if "r" in out else ("e", out.get("e"))

        # 1. Independent ISO 286-2 transcription.
        for cls, table in ref["classes"].items():
            op = "cad.hole_limits" if cls[0].isupper() else "cad.shaft_limits"
            for above, up_to, upper, lower in table:
                k = known.get((cls, above, up_to))
                expected = k["engine"] if k else [upper, lower]
                for size in ((above + up_to) / 2, up_to):
                    got = run(op, [size, cls])
                    rows += 1
                    if not isinstance(got, list) or any(abs(g - e) > 1e-9 for g, e in zip(got, expected)):
                        failures.append(f"{cls} at {size} mm: engine {got}, ISO 286-2 {expected}")

        # 2. IT values within rounding of the ISO 286-1 tolerance-factor formula.
        # The first step (up to 3 mm) is skipped here and in 3: its printed
        # values do not follow the formulas (for example IT9 = 25 against 21.7);
        # those rows are covered by the ISO 286-2 transcription above.
        for lo, hi in zip(IT_STEPS[1:], IT_STEPS[2:]):
            d = math.sqrt(max(lo, 1) * hi)
            unit = 0.45 * d ** (1 / 3) + 0.001 * d if hi <= 500 else 0.004 * d + 2.1
            for grade, factor in IT_FACTOR.items():
                got = run("cad.it_tolerance", [hi, grade])
                if not (abs(got - factor * unit) <= 0.12 * factor * unit + 0.5):
                    failures.append(f"IT{grade} up to {hi} mm: {got} vs formula {factor * unit:.2f}")

        # 3. Shaft fundamental deviations within rounding of the ISO 286-1 formulas.
        formulas = {
            "d": lambda d: -16 * d ** 0.44, "e": lambda d: -11 * d ** 0.41,
            "f": lambda d: -5.5 * d ** 0.41, "g": lambda d: -2.5 * d ** 0.34,
        }
        for lo, hi in zip(IT_STEPS[1:], IT_STEPS[2:]):
            d = math.sqrt(max(lo, 1) * hi)
            for letter, fn in formulas.items():
                es = run("cad.shaft_limits", [hi, f"{letter}7"])[0]
                if abs(es - fn(d)) > 0.15 * abs(fn(d)) + 1:
                    failures.append(f"{letter} es up to {hi} mm: {es} vs formula {fn(d):.2f}")
            if hi <= 500:
                ei = run("cad.shaft_limits", [hi, "n6"])[1]
                if abs(ei - 5 * d ** 0.34) > 0.15 * 5 * d ** 0.34 + 1:
                    failures.append(f"n ei up to {hi} mm: {ei} vs formula {5 * d ** 0.34:.2f}")

        # 4. Fits follow from the limits.
        for size, hole, shaft, kind in ((25, "H7", "g6", "clearance"), (25, "H7", "h6", "clearance"),
                                        (25, "H7", "k6", "transition"), (25, "H7", "n6", "transition"),
                                        (25, "H7", "p6", "interference"), (25, "H7", "s6", "interference"),
                                        (110, "H8", "f7", "clearance"), (60, "H11", "c11", "clearance")):
            fit = run("cad.fit", [size, hole, shaft])
            h, s = run("cad.hole_limits", [size, hole]), run("cad.shaft_limits", [size, shaft])
            if fit.get("fit") != kind or fit["max_clearance_um"] != h[0] - s[1] or fit["min_clearance_um"] != h[1] - s[0]:
                failures.append(f"fit {size} {hole}/{shaft}: {fit}")

        # 5. Tolerance stacks against plain arithmetic.
        rng = random.Random(286)
        for _ in range(25):
            dims = []
            for _ in range(rng.randint(1, 6)):
                n = rng.uniform(1, 100)
                up, lo = rng.uniform(0, 0.3), -rng.uniform(0, 0.3)
                dims.append([n, up, lo, rng.choice([1, -1])])
            got = run("cad.tolerance_stack", [dims])
            wc_max = sum(n + u if s > 0 else -(n + l) for n, u, l, s in dims)
            wc_min = sum(n + l if s > 0 else -(n + u) for n, u, l, s in dims)
            mean = sum(s * (n + (u + l) / 2) for n, u, l, s in dims)
            half = math.sqrt(sum(((u - l) / 2) ** 2 for _, u, l, _ in dims))
            exp = [wc_max, wc_min, mean + half, mean - half]
            have = got["worst_case"] + got["rss"]
            if any(abs(a - b) > 1e-9 for a, b in zip(have, exp)):
                failures.append(f"tolerance_stack {dims}: {got}")

        # 6. Inch fractions: nearest 1/den, reduced, and back again.
        for mm in (30.1625, 12.7, 25.4, 3.0, 100.0, 0.3, -7.9375, 1234.5678):
            for den in (2, 8, 16, 64):
                got = run("unit.mm_to_inch_fraction", [mm, den])
                exact = Fraction(mm).limit_denominator(10 ** 12) / Fraction(254, 10)
                units = math.floor(abs(exact) * den + Fraction(1, 2))  # halves round away from zero
                expected = Fraction(units, den) * (-1 if mm < 0 and units else 1)
                if abs(got["inches"] - float(expected)) > 1e-12:
                    failures.append(f"mm_to_inch_fraction {mm} /{den}: {got}")
                back = run("unit.inch_fraction_to_mm", [got["text"]])
                if abs(back - float(expected) * 25.4) > 1e-9:
                    failures.append(f"inch_fraction_to_mm {got['text']!r}: {back}")

        # 7. Degrees-minutes-seconds round trip.
        for deg in (0.0, 12.5042, -0.5, 359.999999, 45.0, -123.456789):
            dms = run("unit.deg_to_dms", [deg])
            sign = -1 if dms["negative"] else 1
            back = run("unit.dms_to_deg", [sign * dms["degrees"] if dms["degrees"] else 0,
                                           sign * dms["minutes"] if not dms["degrees"] else dms["minutes"],
                                           dms["seconds"]])
            if dms["negative"] and not dms["degrees"] and not dms["minutes"]:
                back = -abs(back)
            if abs(back - deg) > 1e-9:
                failures.append(f"dms round trip {deg}: {dms} -> {back}")

        # 8. Discovery.
        for query, expected in {
            "iso fit H7 g6": "cad.fit", "limits and fits": "cad.fit", "shaft tolerance g6": "cad.shaft_limits",
            "hole tolerance H7": "cad.hole_limits", "it tolerance grade": "cad.it_tolerance",
            "tolerance stack up": "cad.tolerance_stack", "mm to inch fraction": "unit.mm_to_inch_fraction",
            "inch fraction to mm": "unit.inch_fraction_to_mm", "degrees minutes seconds": "unit.deg_to_dms",
            "dms to degrees": "unit.dms_to_deg",
        }.items():
            hits = decode(client.tool_call("yk.find", {"q": query, "l": 5})).get("r", [])
            if not hits or hits[0] != expected:
                failures.append(f"yk.find({query!r}) -> {hits}, expected {expected} first")

    if failures:
        for line in failures[:25]:
            print(f"FAIL: {line}")
        print(f"V1.5 CAD STANDARDS FAIL: {len(failures)} problems")
        return 1
    print("V1.5 CAD STANDARDS PASS")
    print(f"ISO 286-2 reference rows: {rows} checks over {len(ref['classes'])} classes "
          f"({len(known)} documented differences)")
    print("IT and fundamental-deviation formulas, fits, stacks, inch fractions, DMS, discovery: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
