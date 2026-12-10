"""Confirm duplicate candidates with harder random inputs.

Candidates: pairs inside one first-pass class that share an opcode suffix, plus
pairs that name the same concept differently. Each pair is run on 40 random
inputs shaped like the first operation's fixture, with negative, large and
fractional values. A pair is CONFIRMED when every input gives the same result
or the same error and at least 10 inputs succeed; otherwise REFUTED, with the
first differing input.

Usage, after scripts/duplicate_scan_v15.py:

    python scripts/duplicate_confirm_v15.py <repo> <exe> <classes.json> <learned_fixtures.json> <report_out.json>

See docs/V15_DUPLICATE_AUDIT.md.
"""
import json
import math
import random
import sys
from pathlib import Path

REPO = Path(sys.argv[1])
EXE = sys.argv[2]
CLASSES = Path(sys.argv[3])
LEARNED = Path(sys.argv[4])
OUT = Path(sys.argv[5])
sys.path.insert(0, str(REPO / "golden"))
from mcp_client import StdioMcpClient, mcp_text  # noqa: E402

fixtures = dict(json.loads(LEARNED.read_text(encoding="utf-8")))
for name in ["fixtures_v13_transformer.json", "fixtures_v14_math_agent.json", "fixtures_v15_cad.json"]:
    fixtures.update(json.loads((REPO / "full_audit" / name).read_text(encoding="utf-8"))["fixtures"])
classes = json.loads(CLASSES.read_text(encoding="utf-8"))

SYNONYMS = [
    ("eng.reactance_capacitive", "elec.xc"), ("eng.reactance_inductive", "elec.xl"),
    ("eng.power_ir", "elec.power_i2r"), ("eng.power_vr", "elec.power_v2r"),
    ("eng.energy_capacitor", "elec.capacitor_energy"), ("eng.energy_inductor", "elec.inductor_energy"),
    ("eng.ohm_current", "elec.current"), ("eng.ohm_resistance", "elec.resistance"), ("eng.ohm_voltage", "elec.voltage"),
    ("eng.conductance", "elec.conductance"), ("eng.rc_tau", "elec.rc_tau"), ("eng.rl_tau", "elec.rl_tau"),
    ("eng.impedance_rc", "elec.impedance_rc"), ("eng.impedance_rl", "elec.impedance_rl"),
    ("eng.voltage_divider", "elec.voltage_divider"), ("eng.power_vi", "elec.power_vi"),
    ("eng.resistance_series", "vec.sum"), ("eng.capacitance_parallel", "vec.sum"),
    ("phys.hooke_force", "mech.spring_force"), ("phys.grav_force", "astro.gravitational_force"),
    ("phys.kinetic_energy", "mech.kinetic_energy"), ("phys.spring_energy", "mech.spring_energy"),
    ("eng.dynamic_pressure", "fluid.dynamic_pressure"), ("eng.flow_rate", "fluid.flow_rate"),
    ("eng.reynolds", "fluid.reynolds"), ("phys.wave_speed", "wave.speed"),
    ("phys.frequency_from_period", "wave.frequency_from_period"), ("phys.period_from_frequency", "wave.period"),
    ("time.hz_to_period", "wave.period"), ("time.period_to_hz", "wave.frequency_from_period"),
    ("prob.sigmoid", "prob.inv_logit"), ("prob.chi2_sf", "test.p_chi2"), ("prob.f_sf", "test.p_f"),
    ("stat.correlation", "reg.correlation"), ("num.root_mean_square_error", "stat.rmse"),
    ("stat.variance", "signal.variance"), ("stat.std", "signal.std"), ("stat.rms", "signal.rms"),
    ("stat.range", "signal.peak_to_peak"), ("stat.cumsum", "signal.cumulative"), ("stat.center", "signal.dc_remove"),
    ("bit.popcount", "data.hamming_weight"), ("signal.db10", "elec.db_power_ratio"), ("signal.db10", "info.snr_linear_to_db"),
    ("signal.db20", "elec.db_voltage_ratio"), ("signal.from_db10", "info.snr_db_to_linear"),
    ("alg.permutation_exact", "disc.npr"), ("disc.sum_n", "disc.triangular"), ("alg.ceil_div", "data.ceil_div"),
    ("pct.decrease", "fin.discount"), ("pct.change", "fin.roi"), ("info.savings_percent", "data.compression_savings"),
    ("math.hypot", "eng.impedance_rc"), ("vec.distance", "geo.distance2d"), ("vec.rotate2d", "cplx.rotate"),
    ("vec.norm", "cplx.abs"), ("vec.normalize", "cplx.normalize"), ("vec.add", "cplx.add"), ("vec.sub", "cplx.sub"),
    ("curve.bbox", "predicate.polygon_bbox"), ("signal.dft", "signal.fft"), ("signal.idft", "signal.ifft"),
    ("mat.solve", "linalg.solve"), ("mat.inverse", "linalg.pinv"), ("series.power_eval", "series.taylor_eval"),
    ("optimize.golden_section", "optimize.line_search1d"), ("num.backward_diff", "num.forward_diff"),
    ("num.derivative_expr", "num.richardson_derivative"), ("ode.heun", "ode.midpoint"), ("dec.round", "dec.round_even"),
    ("math.floor", "math.trunc"), ("test.t_two_equal", "test.t_welch"), ("curve.signed_area", "curve.area"),
    ("eng.efficiency", "mech.efficiency"), ("chem.ideal_gas_temperature", "thermo.ideal_gas_temp"),
    ("math.log2", "info.max_entropy"), ("info.xor_checksum", "data.xor_checksum"),
]

pairs = []
for c in classes:
    ops = c["ops"]
    for i, a in enumerate(ops):
        for b in ops[i + 1:]:
            if a.split(".", 1)[1] == b.split(".", 1)[1]:
                pairs.append((a, b))
pairs += [p for p in SYNONYMS if p not in pairs]
pairs = [p for p in dict.fromkeys(pairs) if p[0] in fixtures and p[1] in fixtures]

rng = random.Random(20261210)


def rand_like(v):
    if isinstance(v, bool) or isinstance(v, str) or isinstance(v, dict):
        return v
    if isinstance(v, int):
        return rng.choice([rng.randint(1, 60), rng.randint(-30, 30), rng.randint(100, 5000)])
    if isinstance(v, float):
        mag = abs(v) if v != 0 else 1.0
        return rng.choice([rng.uniform(-3, 3) * mag, rng.uniform(0.01, 10) * mag, rng.uniform(-1e3, 1e3)])
    if isinstance(v, list):
        if v and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v) and len(v) >= 3:
            n = max(3, len(v) + rng.randint(-1, 3))
            proto = v[0]
            return [rand_like(proto if not isinstance(proto, int) else float(proto) if rng.random() < 0.3 else proto) for _ in range(n)]
        return [rand_like(x) for x in v]
    return v


def same(x, y):
    if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool) and not isinstance(y, bool):
        return math.isclose(float(x), float(y), rel_tol=1e-9, abs_tol=1e-12)
    if isinstance(x, list) and isinstance(y, list):
        return len(x) == len(y) and all(same(a, b) for a, b in zip(x, y))
    if isinstance(x, dict) and isinstance(y, dict):
        return x.keys() == y.keys() and all(same(x[k], y[k]) for k in x)
    return x == y


report = []
with StdioMcpClient(EXE, timeout=30.0) as client:
    def run(op, a):
        out = json.loads(mcp_text(client.tool_call("yk.compute", {"op": op, "a": a}).response))
        return ("e", out["e"]) if "e" in out else ("r", out.get("r"))

    for a, b in pairs:
        inputs = [fixtures[a]] + [rand_like(fixtures[a]) for _ in range(40)]
        ok = 0
        diff = None
        for x in inputs:
            ra, rb = run(a, x), run(b, x)
            if ra[0] == "r" and rb[0] == "r":
                if same(ra[1], rb[1]):
                    ok += 1
                    continue
            elif ra == rb:
                continue
            diff = {"input": x, a: ra, b: rb}
            break
        verdict = "CONFIRMED" if diff is None and ok >= 10 else ("WEAK" if diff is None else "REFUTED")
        report.append({"a": a, "b": b, "verdict": verdict, "agree_ok": ok, "diff": diff})

OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
for v in ("CONFIRMED", "WEAK", "REFUTED"):
    rows = [r for r in report if r["verdict"] == v]
    print(f"== {v} {len(rows)}")
    for r in rows:
        extra = ""
        if r["diff"]:
            d = r["diff"]
            extra = f"  in={json.dumps(d['input'])[:70]} {r['a']}={str(d[r['a']])[:40]} {r['b']}={str(d[r['b']])[:40]}"
        print(f"{r['a']} = {r['b']} (ok {r['agree_ok']}){extra}")
