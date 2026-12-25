"""Property fuzz over every operation.

Requests start from the valid ones of verify/themes and are damaged at random:
other JSON types, extreme magnitudes, missing and extra arguments, changed list
lengths, strings with odd characters. Whatever comes in, a reply must

  - arrive, and within a second of computing,
  - be one JSON object with either "r" or "e",
  - carry a known error code, never INTERNAL,
  - contain no null inside a result (a NaN or infinity becomes null in JSON),
  - be the same when the request is sent again.

The seed is fixed unless given, so a failure can be repeated.

    python scripts/fuzz_operations.py EXE [--per-op 40] [--seed 1] [--only PREFIX] [--save FILE]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import queue
import random
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODES = set(re.findall(r"^\| `([A-Z0-9_]+)` \|", (ROOT / "docs/ERROR_CODES.md").read_text(encoding="utf-8"), re.M))
# Where null is an answer ("none", "undefined"): operation -> keys of the result ("" is the result itself).
NULL_IS_AN_ANSWER: dict[str, set[str]] = {
    "astro.orbital_elements": {"a"},  # a parabola has no semi-major axis
    "cad.gear_module": {"series"},
    "cad.thread_pitches": {"coarse"},
    "control.bode": {"magnitude_db"},  # a zero: minus infinity dB
    "control.second_order_metrics": {"peak_time", "settling_time"},  # no peak; never settles
    "fluid.pipe_pressure_drop": {"friction_factor"},  # no flow
    "geo.mesh_properties": {"volume", "centroid", "inertia"},  # an open mesh
    "linalg.condition_number": {""},  # singular
    "ode.convergence_rk4": {"order"},
    "signal.freq_response": {"magnitude_db"},
    "verify.convergence": {"p"},
    "verify.grid_convergence": {"p"},
    "xfmr.candidate_evaluate": {"*"},  # fields of a constraint that was not given
    "xfmr.candidate_rank": {"*"},
}
STATEFUL = ("udo.", "batch.")
NUMBERS = [0, -0.0, 1, -1, 2, 0.5, -0.5, 3, 7, 10, 100, 1e-320, 5e-324, 1e-300, 1e-160, 1e-16, 1e-9, 1e9, 1e16, 1e160,
           1e300, 1.7976931348623157e308, -1.7976931348623157e308, 2**31, 2**32, 2**53, 2**53 + 1, 2**63 - 1, 2**63,
           -(2**63), 2**64 - 1, 2**64, 10**30, 360, 180, 90, -90, 1.0000000000000002, 0.9999999999999999]
STRINGS = ["", " ", "0", "x", "x+1", "1/0", "x^x", "((((", "é", "\u0000", "a\nb", "\U0001f600", "1e999", "-", "NaN", "inf",
           "2026-02-30", "9999-12-31", "0000-01-01", "$0", "$input", "true", "H2O", "zz" * 40, "١٢٣", "ff", "0x10", "1,2"]
OTHERS = [None, True, False, [], {}, [[]], [None], [0], {"e": 1}, {"e": "x"}]


def operations() -> list[str]:
    ops: set[str] = set()
    for name in ("registry.rs", "registry_v13.rs", "registry_v14.rs", "registry_v15.rs"):
        path = ROOT / "src" / name
        if path.exists():
            ops |= set(re.findall(r'op\(\s*"([a-z_0-9]+\.[a-z_0-9]+)"', path.read_text(encoding="utf-8")))

    def walk(value):
        if isinstance(value, str):
            if re.fullmatch(r"[a-z_0-9]+\.[a-z_0-9]+", value):
                ops.add(value)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    for path in (ROOT / "full_audit").glob("opcodes*.json"):
        walk(json.loads(path.read_text(encoding="utf-8")))
    return sorted(op for op in ops if not op.startswith(STATEFUL))


# As in verify_themes.py: exact references print integers of more than 4,300 digits.
if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)


def valid_requests() -> dict[str, list]:
    seeds: dict[str, list] = {}
    for path in sorted((ROOT / "verify/themes").glob("*.py")):
        spec = importlib.util.spec_from_file_location(path.stem, path)
        theme = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(theme)
        for case in getattr(theme, "CASES", []):
            if len(json.dumps(case[1], default=str)) < 4000:
                seeds.setdefault(case[0], []).append(case[1])
    return seeds


def number(rng: random.Random):
    kind = rng.random()
    if kind < 0.6:
        return rng.choice(NUMBERS)
    if kind < 0.8:
        return rng.choice([-1, 1]) * 10 ** rng.uniform(-320, 308)
    return rng.randint(-50, 400)


def damage(value, rng: random.Random, depth: int = 0):
    roll = rng.random()
    if isinstance(value, list) and value and roll < 0.75 and depth < 4:
        value = list(value)
        i = rng.randrange(len(value))
        act = rng.random()
        if act < 0.75:
            value[i] = damage(value[i], rng, depth + 1)
        elif act < 0.85:
            del value[i]
        elif act < 0.95:
            value.insert(i, value[i])
        else:
            value = [value[i]] * len(value)
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if roll < 0.45:
            return number(rng)
        if roll < 0.6:
            return -value
        if roll < 0.75:
            scaled = value * 10 ** rng.uniform(-20, 20)
            return scaled if abs(scaled) < 1.7e308 else value
    if isinstance(value, str) and roll < 0.6:
        if value and roll < 0.35:
            i = rng.randrange(len(value))
            return value[:i] + rng.choice(["", " ", "-", "9", "é", "(", value]) + value[i + rng.randint(0, 1):]
        return rng.choice(STRINGS)
    return rng.choice([number(rng), number(rng), rng.choice(STRINGS), rng.choice(OTHERS), [number(rng) for _ in range(rng.randint(1, 6))]])


def request(op: str, seeds: list, rng: random.Random) -> list:
    if seeds and rng.random() < 0.9:
        args = list(rng.choice(seeds))
        for _ in range(rng.choice([0, 1, 1, 1, 2, 3])):
            args = damage(args, rng) if args else [number(rng)]
            if not isinstance(args, list):
                args = [args]
        return args
    pick = lambda: rng.choice([number(rng), number(rng), [number(rng) for _ in range(rng.randint(1, 5))], rng.choice(STRINGS)])
    return [pick() for _ in range(rng.randint(0, 6))]


def has_null(value) -> bool:
    if value is None:
        return True
    if isinstance(value, list):
        return any(map(has_null, value))
    return isinstance(value, dict) and any(map(has_null, value.values()))


class Server:
    def __init__(self, exe: str) -> None:
        env = {**os.environ, "YEKATERINA_HOME": tempfile.mkdtemp(prefix="yk_fuzz_")}
        self.process = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
        self.lines: queue.Queue = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()
        self._send([{"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "fuzz", "version": "0"}}}])
        self.lines.get(timeout=20)
        self._send([{"jsonrpc": "2.0", "method": "notifications/initialized"}])

    def _read(self) -> None:
        for line in self.process.stdout:
            self.lines.put(line)
        self.lines.put(None)

    def _send(self, messages: list) -> None:
        self.process.stdin.write("".join(json.dumps(m) + "\n" for m in messages).encode())
        self.process.stdin.flush()

    def ask(self, requests: list, timeout: float) -> dict[int, str] | None:
        """Text of each reply by position; None when one is missing or the server ended."""
        try:
            self._send([{"jsonrpc": "2.0", "id": i + 1, "method": "tools/call", "params": {
                "name": "yk.compute", "arguments": {"op": op, "a": a}}} for i, (op, a) in enumerate(requests)])
            replies = {}
            while len(replies) < len(requests):
                line = self.lines.get(timeout=timeout)
                if line is None:
                    return None
                message = json.loads(line)
                replies[message["id"] - 1] = message["result"]["content"][0]["text"] if "result" in message else line.decode()
            return replies
        except (queue.Empty, OSError):
            return None

    def close(self) -> None:
        self.process.kill()


def judge(op: str, text: str) -> str | None:
    try:
        body = json.loads(text)
    except ValueError:
        return "reply is not JSON"
    if not isinstance(body, dict) or ("r" in body) == ("e" in body):
        return "reply has not exactly one of r and e"
    if "e" in body:
        return None if body["e"] in CODES - {"INTERNAL", "NYI"} else f"error code {body['e']!r}"
    allowed = NULL_IS_AN_ANSWER.get(op, set())
    result = body["r"]
    if isinstance(result, dict):
        result = {key: value for key, value in result.items() if key not in allowed}
    if has_null(result) and "*" not in allowed and not (result is None and "" in allowed):
        return "null inside a result"
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="property fuzz over every operation")
    ap.add_argument("exe")
    ap.add_argument("--per-op", type=int, default=40)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--only", default="")
    ap.add_argument("--save", help="write every request and reply to this file")
    args = ap.parse_args()
    ops = [op for op in operations() if op.startswith(args.only)]
    seeds = valid_requests()
    problems: list[tuple[str, list, str]] = []
    counts = {"r": 0, "e": 0}
    server = Server(args.exe)
    save = open(args.save, "w", encoding="utf-8", newline="\n") if args.save else None
    started = time.perf_counter()
    for op in ops:
        rng = random.Random(f"{args.seed}/{op}")
        batch = [(op, request(op, seeds.get(op, []), rng)) for _ in range(args.per_op)]
        begin = time.perf_counter()
        replies = server.ask(batch, 5.0)
        slow = time.perf_counter() - begin > 1.0
        if replies is None:
            server.close()  # late replies would answer the next request
            server = Server(args.exe)
        if replies is None or slow:
            # find the request: one at a time, each on a clock
            replies = {}
            for i, one in enumerate(batch):
                begin = time.perf_counter()
                alone = server.ask([one], 20.0)
                if alone is None:
                    problems.append((op, one[1], "no reply" if server.process.poll() is None else "server ended"))
                    server.close()
                    server = Server(args.exe)
                    continue
                replies[i] = alone[0]
                if (seconds := time.perf_counter() - begin) > 1.0:
                    problems.append((op, one[1], f"took {seconds:.1f} s"))
        again = server.ask(batch, 20.0) if len(replies) == len(batch) and not slow else replies
        for i, text in replies.items():
            if save:
                save.write(json.dumps([op, batch[i][1], text]) + "\n")
            if problem := judge(op, text):
                problems.append((op, batch[i][1], f"{problem}: {text[:120]}"))
            if again is None or again.get(i) != text:
                problems.append((op, batch[i][1], f"second reply differs: {text[:80]} / {(again or {}).get(i, 'none')[:80]}"))
            counts["r" if text.startswith('{"r"') else "e"] += 1
    server.close()
    by_op: dict[str, int] = {}
    for op, a, why in problems:
        by_op[op] = by_op.get(op, 0) + 1
        if by_op[op] <= 2:
            print(f"FAIL: {op} {json.dumps(a)[:200]} -> {why}")
    if len(problems) > len(by_op):
        print("problems by operation:", dict(sorted(by_op.items(), key=lambda x: -x[1])))
    print(f"{len(ops)} operations, {sum(counts.values())} requests ({counts['r']} results, {counts['e']} errors), "
          f"seed {args.seed}, {time.perf_counter() - started:.0f} s")
    print("FUZZ PASS" if not problems else f"FUZZ FAIL: {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
