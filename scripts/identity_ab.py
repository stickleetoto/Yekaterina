"""Result identity between two Yekaterina binaries, byte for byte.

A dispatch change that must not change any result (v2.15 fix-layer routing)
is proven by sending one identical request corpus to two binaries and
comparing every raw response line (the JSON-RPC bytes the server wrote, id
included). The corpus is built once, before either binary is measured:

* golden: every case of golden/cases.json;
* full audit: for every registered operation (the five opcode manifests in
  full_audit/), every candidate argument list full_audit/run_full_audit.py
  would try (up to its 192-candidate cap, without stopping at the first
  success, so it is a superset of what the audit sends);
* themes: every CASES and ERRORS entry of every verify/themes/*.py, plus the
  requests every PROPERTIES function issues through ``run`` (recorded once
  against binary A);
* self-served theme properties (v2.14 udo, pipeline: they start their own
  servers on temporary homes through golden/mcp_client.py, YK_V214_EXE):
  each runs once against A and once against B, every JSON-RPC exchange of
  their clients is recorded, and the two transcripts must be equal (request
  and response messages; the result text is compared exactly);
* hidden aliases: full_audit/hidden_v15.json, the hidden opcode with its
  fixture and the canonical opcode with fixture + extra arguments;
* error probes: for every operation, arity, type, sign, overflow and
  underscore probes, and the opcode in upper case and padded with spaces;
* yk.spec for every operation;
* the udo.* control operations in a fixed stateful sequence.

Both binaries run in parallel, each with a fresh YEKATERINA_HOME. Exit 0 when
every response is byte-identical, 1 otherwise.

usage: python scripts/identity_ab.py A.exe B.exe [--out DIR] [--max-candidates N]
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "golden"))

import mcp_client  # noqa: E402

# Every exchange made through golden/mcp_client.py while a transcript is open.
TRANSCRIPT: list | None = None
_original_request = mcp_client.StdioMcpClient._request


def _recording_request(self, method, params=None):
    if TRANSCRIPT is None:
        return _original_request(self, method, params)
    try:
        sample = _original_request(self, method, params)
    except Exception as exc:  # noqa: BLE001 - an RPC failure is part of the transcript
        TRANSCRIPT.append((method, json.dumps(params, sort_keys=True), f"RPC-ERROR {exc}"))
        raise
    TRANSCRIPT.append((method, json.dumps(params, sort_keys=True), json.dumps(sample.response, sort_keys=True)))
    return sample


mcp_client.StdioMcpClient._request = _recording_request

MANIFESTS = ["opcodes_alpha12", "opcodes_v13_transformer_candidate", "opcodes_v14_math_agent",
             "opcodes_v15_cad", "opcodes_v2"]

ERROR_PROBES = [
    [], [None], ["x"], [True], [{}], [[]], [-1.0], [0], [0, 0], [-1.0, -2.0], [-2.0, 3.0, -4.0],
    [1e308, 1e308], [1e-308, 1e308], [-1e308, 2.0], [5e-324], [1, 2, 3, 4, 5, 6, 7],
    ["1_0"], ["1_0", "2"], ["1.5_0"], [["1_0", "2"]], [{"e": "x"}], [{"e": "x*x"}, 0, 1],
    [[1, None, 3]], [[1.0, -0.0, 3.0]], [[0.1, 0.1, 0.1]], [[]], [[[1, 2], [3]]],
    ["10.0.0.0/+8"], ["::1/128"], ["#ff8800"], [2.0, 0.0], [0.0, 0.0, 0.0],
]

UDO_SEQUENCE = [
    ("udo.list", []),
    ("udo.formula", [{"op": "user.id_f", "p": ["x"], "expr": "x*2+1"}]),
    ("user.id_f", [3]),
    ("udo.formula", [{"op": "user.id_f", "p": ["x"], "expr": "x*3"}]),
    ("user.id_f", [3]),
    ("udo.composite", [{"op": "user.id_c", "p": ["x"], "steps": [["math.add", "$x", 1]]}]),
    ("user.id_c", [4]),
    ("udo.list", []),
    ("udo.export", []),
    ("udo.import", [{"v": 1, "name": "idpack", "ops": [{"k": "f", "op": "pack.idpack.inc", "p": ["x"], "expr": "x+1"}]}]),
    ("pack.idpack.inc", [1]),
    ("udo.uninstall", ["idpack"]),
    ("udo.remove", ["user.id_f"]),
    ("user.id_f", [3]),
    ("udo.formula", [{"op": "math.add", "p": ["x"], "expr": "x"}]),
    ("udo.formula", []),
    ("udo.remove", ["user.none"]),
    ("udo.list", []),
]


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


class RawClient:
    """Minimal stdio JSON-RPC client that keeps every response line as bytes."""

    def __init__(self, exe: str, home: str):
        env = dict(os.environ, YEKATERINA_HOME=home)
        self.proc = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, env=env)
        self.next_id = 0
        self.request("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                    "clientInfo": {"name": "yekaterina-identity", "version": "1"}})
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def send(self, obj) -> None:
        self.proc.stdin.write(json.dumps(obj, separators=(",", ":")).encode("utf-8") + b"\n")  # type: ignore[union-attr]
        self.proc.stdin.flush()  # type: ignore[union-attr]

    def request(self, method: str, params) -> bytes:
        self.next_id += 1
        self.send({"jsonrpc": "2.0", "id": self.next_id, "method": method, "params": params})
        while True:
            line = self.proc.stdout.readline()  # type: ignore[union-attr]
            if not line:
                raise RuntimeError("server closed stdout")
            if b'"id"' in line:
                return line.rstrip(b"\r\n")

    def call(self, tool: str, arguments) -> bytes:
        return self.request("tools/call", {"name": tool, "arguments": arguments})

    def close(self) -> None:
        try:
            self.proc.stdin.close()  # type: ignore[union-attr]
            self.proc.wait(timeout=10)
        except Exception:  # noqa: BLE001
            self.proc.kill()


def text_of(line: bytes):
    msg = json.loads(line)
    content = msg.get("result", {}).get("content", [])
    return "\n".join(str(x.get("text", "")) for x in content if isinstance(x, dict))


def all_ops() -> list[str]:
    ops: list[str] = []
    for name in MANIFESTS:
        d = json.loads((ROOT / "full_audit" / f"{name}.json").read_text(encoding="utf-8-sig"))
        ops += d["opcodes"]
    if len(ops) != len(set(ops)):
        raise SystemExit("FAIL: opcode manifests overlap")
    return ops


def run_self_served(prop, exe: str, run) -> list:
    """Run one theme property with its own servers on ``exe``; its transcript."""
    global TRANSCRIPT
    os.environ["YK_V214_EXE"] = exe
    TRANSCRIPT = []
    try:
        prop(run)
    except Exception as exc:  # noqa: BLE001 - a failure is part of the transcript
        TRANSCRIPT.append(("EXCEPTION", type(exc).__name__, str(exc)[:300]))
    finally:
        out, TRANSCRIPT = TRANSCRIPT, None
    return out


def build_corpus(exe_a: str, max_candidates: int, exe_b: str | None = None,
                 self_served: list | None = None) -> list[tuple[str, str, object]]:
    """(group, tool, arguments) in a fixed order. With ``exe_b`` and a
    ``self_served`` list, properties that start their own servers are run on
    A and on B and appended to ``self_served`` as (name, transcript A, transcript B)."""
    corpus: list[tuple[str, str, object]] = []
    ops = all_ops()
    audit = load_module(ROOT / "full_audit" / "run_full_audit.py", "identity_full_audit")

    for case in json.loads((ROOT / "golden" / "cases.json").read_text(encoding="utf-8-sig"))["cases"]:
        corpus.append(("golden", "yk.compute", {"op": case["op"], "a": case["a"]}))

    with tempfile.TemporaryDirectory(prefix="yk-identity-rec-") as home:
        rec = RawClient(exe_a, home)
        try:
            # yk.spec for every operation, and the signatures the audit uses.
            sigs = {}
            for op in ops:
                corpus.append(("spec", "yk.spec", {"op": op}))
                try:
                    sp = json.loads(text_of(rec.call("yk.spec", {"op": op})))
                    sigs[op] = sp.get("a", []) if isinstance(sp, dict) else []
                except Exception:  # noqa: BLE001
                    sigs[op] = []
            primary = audit.load_primary_fixtures()
            for op in ops:
                if op.startswith("udo."):
                    continue
                for n, a in enumerate(audit.candidates(op, sigs[op], primary)):
                    if n >= max_candidates:
                        break
                    corpus.append(("audit", "yk.compute", {"op": op, "a": a}))

            hidden = json.loads((ROOT / "full_audit" / "hidden_v15.json").read_text(encoding="utf-8"))["hidden"]
            for op, e in hidden.items():
                corpus.append(("hidden", "yk.compute", {"op": op, "a": e["fixture"]}))
                corpus.append(("hidden", "yk.compute", {"op": e["canonical"], "a": e["fixture"] + e["extra_args"]}))

            # Theme files; PROPERTIES issue requests through run(), recorded here.
            recorded: list[tuple[str, object]] = []

            def run(op, args):
                recorded.append((op, args))
                out = json.loads(text_of(rec.call("yk.compute", {"op": op, "a": args})))
                return ("ok", out["r"]) if "r" in out else ("err", out.get("e"))

            for path in sorted((ROOT / "verify" / "themes").glob("*.py")):
                theme = load_module(path, f"identity_theme_{path.stem}")
                for op, args, _expected, _tol in getattr(theme, "CASES", []):
                    corpus.append(("themes", "yk.compute", {"op": op, "a": args}))
                for op, args, _code in getattr(theme, "ERRORS", []):
                    corpus.append(("themes", "yk.compute", {"op": op, "a": args}))
                for prop in getattr(theme, "PROPERTIES", []):
                    recorded.clear()
                    ta = run_self_served(prop, exe_a, run)
                    corpus += [("properties", "yk.compute", {"op": op, "a": args}) for op, args in recorded]
                    if ta and exe_b is not None and self_served is not None:
                        tb = run_self_served(prop, exe_b, lambda op, args: ("err", "not-recorded"))
                        self_served.append((f"{path.stem}.{prop.__name__}", ta, tb))
        finally:
            rec.close()

    for op in ops:
        if op.startswith("udo."):
            continue
        for a in ERROR_PROBES:
            corpus.append(("probes", "yk.compute", {"op": op, "a": a}))
        corpus.append(("probes", "yk.compute", {"op": op.upper(), "a": [1.0, 2.0]}))
        corpus.append(("probes", "yk.compute", {"op": f"  {op} ", "a": [1.0, 2.0]}))
    corpus.append(("probes", "yk.compute", {"op": "no.such_op", "a": []}))
    corpus.append(("probes", "yk.compute", {}))

    for op, a in UDO_SEQUENCE:
        corpus.append(("udo", "yk.compute", {"op": op, "a": a}))
    return corpus


def replay(exe: str, corpus, out: list, errors: list) -> None:
    try:
        with tempfile.TemporaryDirectory(prefix="yk-identity-") as home:
            c = RawClient(exe, home)
            try:
                for _group, tool, arguments in corpus:
                    out.append(c.call(tool, arguments))
            finally:
                c.close()
    except Exception as exc:  # noqa: BLE001
        errors.append(f"{exe}: {exc}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--out", default=None, help="directory for the corpus digest and the differences")
    ap.add_argument("--max-candidates", type=int, default=192)
    args = ap.parse_args()

    t0 = time.perf_counter()
    self_served: list = []
    corpus = build_corpus(args.a, args.max_candidates, args.b, self_served)
    blob = json.dumps([[t, a] for _g, t, a in corpus], separators=(",", ":"), sort_keys=True).encode()
    corpus_sha = hashlib.sha256(blob).hexdigest()
    groups: dict[str, int] = {}
    for g, _t, _a in corpus:
        groups[g] = groups.get(g, 0) + 1
    print(f"corpus: {len(corpus)} requests, sha256 {corpus_sha[:16]} "
          + ", ".join(f"{g} {n}" for g, n in groups.items()), flush=True)
    served_exchanges = sum(len(ta) for _n, ta, _tb in self_served)
    served_diffs = []
    for name, ta, tb in self_served:
        if ta != tb:
            k = next((i for i, (x, y) in enumerate(zip(ta, tb)) if x != y), min(len(ta), len(tb)))
            served_diffs.append({"property": name, "exchanges_a": len(ta), "exchanges_b": len(tb), "first_difference": k,
                                 "a": str(ta[k])[:400] if k < len(ta) else None,
                                 "b": str(tb[k])[:400] if k < len(tb) else None})
    print(f"self-served properties: {len(self_served)}, exchanges on A {served_exchanges}, "
          f"differences {len(served_diffs)}", flush=True)
    for d in served_diffs[:10]:
        print(f"  {d['property']} at exchange {d['first_difference']}:\n    A {d['a']}\n    B {d['b']}")

    ra: list[bytes] = []
    rb: list[bytes] = []
    errors: list[str] = []
    ta = threading.Thread(target=replay, args=(args.a, corpus, ra, errors))
    tb = threading.Thread(target=replay, args=(args.b, corpus, rb, errors))
    ta.start(); tb.start(); ta.join(); tb.join()

    diffs = []
    for i, (req, x, y) in enumerate(zip(corpus, ra, rb)):
        if x != y:
            diffs.append({"index": i, "group": req[0], "tool": req[1], "arguments": req[2],
                          "a": x.decode("utf-8", "replace"), "b": y.decode("utf-8", "replace")})
    if len(ra) != len(rb) or len(ra) != len(corpus):
        errors.append(f"response counts differ: corpus {len(corpus)}, A {len(ra)}, B {len(rb)}")
    ok_a = sum(1 for x in ra if b'\\"r\\"' in x)
    print(f"A responses {len(ra)}, B responses {len(rb)}, A results with a value {ok_a}")
    print(f"differences: {len(diffs)}  ({time.perf_counter() - t0:.0f} s)")
    for d in diffs[:20]:
        print(f"  [{d['group']}] {d['tool']} {json.dumps(d['arguments'])[:160]}\n    A {d['a'][:200]}\n    B {d['b'][:200]}")
    for e in errors:
        print(f"ERROR: {e}")
    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        summary = {"a": args.a, "b": args.b, "requests": len(corpus), "corpus_sha256": corpus_sha,
                   "groups": groups, "responses_a": len(ra), "responses_b": len(rb),
                   "a_sha256": hashlib.sha256(b"\n".join(ra)).hexdigest(),
                   "b_sha256": hashlib.sha256(b"\n".join(rb)).hexdigest(),
                   "differences": len(diffs), "errors": errors, "diff_samples": diffs[:200],
                   "self_served_properties": len(self_served), "self_served_exchanges": served_exchanges,
                   "self_served_differences": served_diffs}
        (out / "identity.json").write_bytes(json.dumps(summary, indent=1).encode("utf-8") + b"\n")
    identical = not diffs and not errors and not served_diffs
    print("IDENTITY: " + ("PASS (byte-identical)" if identical else "FAIL"))
    return 0 if identical else 1


if __name__ == "__main__":
    sys.exit(main())
