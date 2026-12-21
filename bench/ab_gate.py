"""Paired A/B speed gate between two Yekaterina binaries, case by case.

``paired_ab.py`` prints one verdict from the median of all per-case ratios, so
one case can be 8 % slower while the verdict says "no difference". A release
gate (ROADMAP v2.15: "within +/-2 % on every bench case") needs the verdict per
case, so this script:

* runs A and B interleaved inside one wall-clock window (the same method as
  ``paired_ab.py``: each round flips which binary goes first, every workload
  keeps its own warmup and reps, the per-round statistic is the median of the
  reps);
* reports, per case, the median of the per-round medians for A and B, the
  ratio B/A, the paired sign count and the spread of the per-round ratios;
* passes or fails each case against ``--threshold`` (default 0.02): a case
  fails when B/A > 1 + threshold, and also when B/A < 1 - threshold with
  ``--two-sided``;
* lists the failing cases and the missing cases (a case with no samples on
  one side, because the binary errored or the workload is unknown to it);
* includes ``stateful.udo_formula_define`` (a driver-implemented workload that
  ``paired_ab.py`` skips); ``--only stateful.udo`` isolates it;
* saves every raw sample to ``<out>/ab_raw.json`` and ``<out>/ab_raw.csv``
  plus the per-case table to ``<out>/ab_cases.csv``;
* exits 0 when every selected case passes, 1 when a case fails, 2 when a case
  is missing or errored.

Per-process placement: on a hybrid CPU (performance and efficiency cores) one
server process can spend a whole run on slower cores, which shows up as a
consistent difference of several percent between two copies of the same
binary. ``--sessions N`` restarts both servers N times (rounds split evenly,
start order alternating) so placement averages out instead of deciding the
verdict, and ``--affinity 0-11`` pins the client and both servers to the same
logical CPUs (psutil). ``--priority high`` raises all three processes.

``--reanalyze <ab_raw.json>`` recomputes the verdict from saved samples (with
another threshold, for example) without running anything.

Only the ratio is meaningful: both servers are alive at once and every number
includes the Python harness. Quantify the noise first with an A/A run (the same
binary as A and B); if A/A ratios already leave the threshold, the machine is
too noisy for a verdict and the result must not be used as one.

Usage:
    python bench/ab_gate.py --a old.exe --b new.exe --out runs/ab1
    python bench/ab_gate.py --a x.exe --b x.exe --only batch.scalar_10000,cheap. --out runs/aa
    python bench/ab_gate.py --reanalyze runs/ab1/ab_raw.json --threshold 0.03
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import platform
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bench"))

from bench_client import BenchClient, mcp_text  # noqa: E402
import workloads as W  # noqa: E402

SIDES = ("a", "b")


def pct(xs: list[float], q: float) -> float:
    ys = sorted(xs)
    k = (len(ys) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return ys[lo] if lo == hi else ys[lo] * (hi - k) + ys[hi] * (k - lo)


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def is_error(resp: dict) -> bool:
    if "error" in resp:
        return True
    result = resp.get("result", {})
    if result.get("isError"):
        return True
    text = mcp_text(resp)
    return text.startswith('{"e"')


class Runner:
    """One server process and the counters a driver workload needs."""

    def __init__(self, client: BenchClient, tag: str, udo_counter: int = 0):
        self.client = client
        self.tag = tag
        self.udo_counter = udo_counter

    def sample(self, wl, plan, reps: int) -> tuple[list[float], str]:
        """Warmup then ``reps`` timed iterations; returns (ms samples, digest of
        the last iteration's response text)."""
        if wl.special == "udo_define":
            # Each iteration defines a distinct opcode (a redefinition is the
            # overwrite path, a different code path). Names never repeat within
            # one server process, so every round measures a fresh insert.
            out: list[float] = []
            for i in range(wl.warmup + reps):
                self.udo_counter += 1
                args = {"op": "udo.formula",
                        "a": [{"op": f"user.bench_{self.udo_counter}", "p": ["x"], "expr": "x*2"}]}
                t0 = time.perf_counter_ns()
                r = self.client.tool_call("yk.compute", args)
                dt = (time.perf_counter_ns() - t0) / 1e6
                if is_error(r.response):
                    raise RuntimeError(f"udo.formula failed: {mcp_text(r.response)[:200]}")
                if i >= wl.warmup:
                    out.append(dt)
            return out, "udo_define (name varies; not fingerprinted)"

        def issue() -> list[dict]:
            resps = []
            for tool, args in plan:
                if tool == "__tools_list__":
                    resps.append(self.client.tools_list().response)
                else:
                    resps.append(self.client.tool_call(tool, args).response)
            return resps

        last: list[dict] = []
        for _ in range(wl.warmup):
            last = issue()
        ts = []
        for _ in range(reps):
            t0 = time.perf_counter_ns()
            last = issue()
            ts.append((time.perf_counter_ns() - t0) / 1e6)
        if not wl.expect_error and any(is_error(r) for r in last):
            bad = next(r for r in last if is_error(r))
            raise RuntimeError(f"error response: {(mcp_text(bad) or json.dumps(bad))[:200]}")
        h = hashlib.sha256()
        for r in last:
            h.update(json.dumps(r.get("result", r.get("error")), sort_keys=True,
                                separators=(",", ":")).encode())
        return ts, h.hexdigest()


def select(only: str | None):
    filters = [x.strip() for x in only.split(",") if x.strip()] if only else []
    wls = [x for x in W.build_workloads()
           if (x.calls is not None or x.special == "udo_define")
           and (not filters or any(f in x.id for f in filters))]
    return wls, filters


def parse_cpus(spec: str) -> list[int]:
    cpus: list[int] = []
    for part in spec.split(","):
        lo, _, hi = part.strip().partition("-")
        cpus += list(range(int(lo), int(hi or lo) + 1))
    return cpus


def place(pid: int, cpus: list[int] | None, priority: str | None) -> None:
    if not cpus and not priority:
        return
    try:
        import psutil  # type: ignore
    except ImportError as exc:
        raise SystemExit("FAIL: --affinity/--priority need psutil") from exc
    proc = psutil.Process(pid)
    if cpus:
        proc.cpu_affinity(cpus)
    if priority == "high":
        proc.nice(getattr(psutil, "HIGH_PRIORITY_CLASS", -10))
    elif priority == "above":
        proc.nice(getattr(psutil, "ABOVE_NORMAL_PRIORITY_CLASS", -5))


def run(args) -> dict:
    wls, filters = select(args.only)
    if not wls:
        raise SystemExit("FAIL: no workloads matched --only")
    plans = {x.id: (x.calls() if x.calls is not None else None) for x in wls}
    cases = {x.id: {"category": x.category,
                    "a_rounds": [], "b_rounds": [],
                    "a_samples": [], "b_samples": [],
                    "a_digest": None, "b_digest": None,
                    "a_error": None, "b_error": None} for x in wls}
    started = time.strftime("%Y-%m-%dT%H:%M:%S")
    t_start = time.perf_counter()
    cpus = parse_cpus(args.affinity) if args.affinity else None
    place(os.getpid(), cpus, args.priority)
    sessions = max(1, min(args.sessions, args.rounds))
    bounds = [round(i * args.rounds / sessions) for i in range(sessions + 1)]
    udo = {"a": 0, "b": 0}
    with tempfile.TemporaryDirectory(prefix="yk-gate-a-") as ha, \
            tempfile.TemporaryDirectory(prefix="yk-gate-b-") as hb:
        for sess in range(sessions):
            first, second = (("a", args.a, args.argv_a, ha), ("b", args.b, args.argv_b, hb))
            if sess % 2:
                first, second = second, first
            clients = {}
            for tag, exe, argv, home in (first, second):
                cl = BenchClient(exe, argv=argv.split() or None, env={"YEKATERINA_HOME": home}, timeout=600)
                cl.start()
                place(cl.proc.pid, cpus, args.priority)
                clients[tag] = cl
            try:
                run_rounds(args, wls, plans, cases, clients, udo, range(bounds[sess], bounds[sess + 1]))
            finally:
                for cl in clients.values():
                    cl.close()
    return {
        "tool": "bench/ab_gate.py",
        "workload_set_version": W.WORKLOAD_SET_VERSION,
        "started": started,
        "elapsed_s": round(time.perf_counter() - t_start, 1),
        "a": {"path": str(args.a), "label": args.label_a, "sha256": sha256_file(args.a), "argv": args.argv_a},
        "b": {"path": str(args.b), "label": args.label_b, "sha256": sha256_file(args.b), "argv": args.argv_b},
        "rounds": args.rounds,
        "sessions": sessions,
        "affinity": cpus,
        "priority": args.priority,
        "reps_override": args.reps,
        "only": filters,
        "host": {"platform": platform.platform(), "python": platform.python_version(),
                 "cpu_count": os.cpu_count()},
        "argv": sys.argv,
        "cases": cases,
    }


def run_rounds(args, wls, plans, cases, clients, udo, rounds) -> None:
    runners = {tag: Runner(cl, tag, udo[tag]) for tag, cl in clients.items()}
    try:
        for r in rounds:
            order = ["a", "b"] if r % 2 == 0 else ["b", "a"]
            for wl in wls:
                reps = args.reps or wl.reps
                c = cases[wl.id]
                for tag in order:
                    if c[f"{tag}_error"]:
                        continue
                    try:
                        ts, digest = runners[tag].sample(wl, plans[wl.id], reps)
                    except Exception as exc:  # noqa: BLE001 - reported, gate fails
                        c[f"{tag}_error"] = f"round {r + 1}: {exc}"
                        continue
                    c[f"{tag}_samples"].append(ts)
                    c[f"{tag}_rounds"].append(pct(ts, 0.50))
                    c[f"{tag}_digest"] = digest
            print(f"  round {r + 1}/{args.rounds}", flush=True)
    finally:
        for tag, runner in runners.items():
            udo[tag] = runner.udo_counter


def analyze(raw: dict, threshold: float, two_sided: bool) -> tuple[list[dict], list[str], list[str]]:
    rows, failing, missing = [], [], []
    for cid, c in raw["cases"].items():
        a, b = c["a_rounds"], c["b_rounds"]
        row = {"case": cid, "category": c.get("category", ""),
               "rounds_a": len(a), "rounds_b": len(b)}
        if not a or not b or c.get("a_error") or c.get("b_error"):
            why = []
            if not a or c.get("a_error"):
                why.append(f"A: {c.get('a_error') or 'no samples'}")
            if not b or c.get("b_error"):
                why.append(f"B: {c.get('b_error') or 'no samples'}")
            row.update(status="MISSING", note="; ".join(why))
            missing.append(cid)
            rows.append(row)
            continue
        ma, mb = statistics.median(a), statistics.median(b)
        ratio = mb / ma if ma > 0 else float("nan")
        paired = [y / x for x, y in zip(a, b) if x > 0]
        slower = sum(1 for x, y in zip(a, b) if y > x)
        lo, hi = 1 - threshold, 1 + threshold
        if ratio > hi:
            status = "FAIL"
        elif ratio < lo:
            status = "FAIL" if two_sided else "PASS-FASTER"
        else:
            status = "PASS"
        # Uncertain: the verdict would flip inside the inter-quartile range of
        # the per-round paired ratios.
        q1, q3 = pct(paired, 0.25), pct(paired, 0.75)
        uncertain = status.startswith("PASS") and (q3 > hi or (two_sided and q1 < lo))
        uncertain = uncertain or (status == "FAIL" and lo <= q1 <= hi and q3 >= lo)
        digest_note = "" if c.get("a_digest") == c.get("b_digest") else "responses differ"
        row.update(a_ms=ma, b_ms=mb, ratio=ratio, pct=(ratio - 1) * 100,
                   paired_q1=q1, paired_q3=q3, slower=f"{slower}/{len(paired)}",
                   status=status, uncertain=uncertain, note=digest_note)
        if status == "FAIL":
            failing.append(cid)
        rows.append(row)
    return rows, failing, missing


def report(raw: dict, rows: list[dict], failing: list[str], missing: list[str],
           threshold: float, two_sided: bool) -> None:
    la, lb = raw["a"]["label"], raw["b"]["label"]
    print()
    print(f"A = {la}  {raw['a']['path']}  sha256 {raw['a']['sha256'][:16]}")
    print(f"B = {lb}  {raw['b']['path']}  sha256 {raw['b']['sha256'][:16]}")
    print(f"sessions {raw.get('sessions', 1)}, affinity {raw.get('affinity')}, priority {raw.get('priority')}")
    print(f"rounds {raw['rounds']}, threshold +/-{threshold * 100:.1f} % "
          f"({'two-sided' if two_sided else 'slower side only'})")
    print()
    print(f'{"case":<34}{"A ms":>10}{"B ms":>10}{"B/A":>8}{"pct":>8}{"IQR of round ratios":>22}{"slower":>8}  status')
    print("-" * 112)
    for r in rows:
        if r["status"] == "MISSING":
            print(f'{r["case"]:<34}{"":>66}  MISSING  {r["note"]}')
            continue
        flag = r["status"] + (" ?" if r["uncertain"] else "")
        note = f'  {r["note"]}' if r["note"] else ""
        print(f'{r["case"]:<34}{r["a_ms"]:>10.4f}{r["b_ms"]:>10.4f}{r["ratio"]:>8.4f}{r["pct"]:>+7.2f}%'
              f'{f"{r["paired_q1"]:.4f} .. {r["paired_q3"]:.4f}":>22}{r["slower"]:>8}  {flag}{note}')
    measured = [r for r in rows if r["status"] != "MISSING"]
    if measured:
        med = statistics.median(r["ratio"] for r in measured)
        print()
        print(f"median of case ratios: {med:.4f} ({(med - 1) * 100:+.2f} %); "
              f"worst: {max(measured, key=lambda r: r['ratio'])['case']} "
              f"{max(r['ratio'] for r in measured):.4f}")
    print(f"cases: {len(rows)}, passed: {sum(1 for r in rows if r['status'].startswith('PASS'))}, "
          f"failed: {len(failing)}, missing: {len(missing)}, "
          f"uncertain ('?'): {sum(1 for r in measured if r['uncertain'])}")
    if failing:
        print("FAILING CASES: " + ", ".join(failing))
    if missing:
        print("MISSING CASES: " + ", ".join(missing))
    print("GATE: " + ("FAIL (missing cases)" if missing else "FAIL" if failing else "PASS"))


def save(out: Path, raw: dict, rows: list[dict]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "ab_raw.json").write_bytes(json.dumps(raw, indent=1).encode("utf-8") + b"\n")
    lines = ["case,side,round,rep,ms"]
    for cid, c in raw["cases"].items():
        for side in SIDES:
            for rnd, samples in enumerate(c[f"{side}_samples"], 1):
                lines += [f"{cid},{side},{rnd},{i},{ms:.6f}" for i, ms in enumerate(samples, 1)]
    (out / "ab_raw.csv").write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    cols = ["case", "category", "rounds_a", "rounds_b", "a_ms", "b_ms", "ratio", "pct",
            "paired_q1", "paired_q3", "slower", "status", "uncertain", "note"]
    with open(out / "ab_cases.csv", "w", encoding="utf-8", newline="\n") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in cols})


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--a", help="baseline binary")
    ap.add_argument("--b", help="candidate binary")
    ap.add_argument("--label-a", default="A")
    ap.add_argument("--label-b", default="B")
    ap.add_argument("--rounds", type=int, default=9)
    ap.add_argument("--reps", type=int, default=0,
                    help="override reps per round; 0 uses each workload's own value")
    ap.add_argument("--only", default=None,
                    help="comma-separated substrings of workload ids (stateful.udo isolates udo.formula)")
    ap.add_argument("--threshold", type=float, default=0.02, help="allowed |B/A - 1| (default 0.02)")
    ap.add_argument("--two-sided", action="store_true",
                    help="also fail cases where B is faster than 1 - threshold")
    ap.add_argument("--sessions", type=int, default=1,
                    help="restart both servers this many times across the rounds (default 1)")
    ap.add_argument("--affinity", default=None, help="logical CPUs for client and servers, e.g. 0-11")
    ap.add_argument("--priority", choices=["above", "high"], default=None,
                    help="process priority for client and servers")
    ap.add_argument("--argv-a", default="", help="space separated argv for A")
    ap.add_argument("--argv-b", default="", help="space separated argv for B")
    ap.add_argument("--out", default=None, help="directory for ab_raw.json, ab_raw.csv, ab_cases.csv")
    ap.add_argument("--reanalyze", default=None, help="ab_raw.json from an earlier run; nothing is run")
    args = ap.parse_args()

    if args.reanalyze:
        raw = json.loads(Path(args.reanalyze).read_text(encoding="utf-8"))
    else:
        if not args.a or not args.b:
            ap.error("--a and --b are required unless --reanalyze is given")
        for p in (args.a, args.b):
            if not Path(p).is_file():
                ap.error(f"binary not found: {p}")
        raw = run(args)
    rows, failing, missing = analyze(raw, args.threshold, args.two_sided)
    report(raw, rows, failing, missing, args.threshold, args.two_sided)
    if args.out and not args.reanalyze:
        save(Path(args.out), raw, rows)
        print(f"raw samples: {Path(args.out) / 'ab_raw.json'}")
    if missing:
        return 2
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
