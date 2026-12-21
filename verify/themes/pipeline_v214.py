"""Theme v2.14 pipelines and batches: yk.compute `pipe` / `ops` / `input` / `all`.

A separate surface from single operations: the harness's run(op, args) cannot
send `pipe` or `ops`, so every check here is a PROPERTY that sends raw
yk.compute requests to a server this file starts on a fresh temporary
YEKATERINA_HOME (the Isolated helper of udo_v214.py). Independent of src/;
expected values are computed here.

Contract (sources):
- tools/list schema of yk.compute: `pipe` is a sequential pipeline with
  references $input, $0, $1, ... returning only the last value unless
  `all` is true; `ops` is a batch whose items are {"op", "a"} or
  ["opcode", arg1, ...]; `input` is available to both as $input.
- KNOWN_ISSUES.md: pipelines are sequential, "capped at MAX_PIPE 256 steps";
  ceilings returned as LIMIT / OUT_LIMIT: MAX_BATCH 1024, MAX_VALUE_NODES
  200,000, MAX_STRING_BYTES 1,000,000, MAX_RESULT_NODES 100,000,
  MAX_RESULT_BYTES 1,000,000. ARCHITECTURE.md invariant 10: result limits
  separate from request limits.
- V11_PARALLEL_MODEL.md batch semantics (pinned at every worker count):
  [["math.add",1,2],["math.mul","$0",10]] -> [3, 30];
  [["math.div",1,0],["math.mul","$0",10]] -> [{"e":"DIV0"},{"e":"TYPE"}];
  [["math.mul","$1",10],["math.add",1,2]] -> [{"e":"REF"},3]. Errors are
  values in a batch; forward references are REF. Output is byte-identical
  across worker counts (also KNOWN_ISSUES.md: expr.eval in a parallel wave
  returned NYI - fixed; pinned below).
- DECISIONS.md "Argument resolution": references are resolved anywhere in the
  argument tree ($-prefixed strings).
- Pipeline errors (not documented beyond "sequential"): a pipeline stops at
  its first failing step and answers that step's error. The engine also
  reports the step index as "i"; where "i" is present it must be the index of
  that step (REPORT.md: the field is observed, not documented).
"""
from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path

_HERE = Path(__file__).resolve().parent


def _load(name):
    spec = importlib.util.spec_from_file_location(f"{name}_ref", _HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_U = _load("udo_v214")
Isolated = _U.Isolated


# -------------------------------------------------------------- expectations

def val(v, tol=0.0):
    def fn(resp):
        if set(resp) != {"r"}:
            return False
        return _same(resp["r"], v, tol)
    fn.desc = f"{{'r': {v!r}}}" if not isinstance(v, list) or len(v) < 8 else f"{{'r': [{len(v)} values]}}"
    return fn


def _same(got, want, tol):
    if isinstance(want, bool) or isinstance(got, bool):
        return got == want
    if isinstance(want, (int, float)) and isinstance(got, (int, float)):
        return abs(got - want) <= tol
    if isinstance(want, list) and isinstance(got, list):
        return len(got) == len(want) and all(_same(g, w, tol) for g, w in zip(got, want))
    if isinstance(want, dict) and isinstance(got, dict):
        return set(got) == set(want) and all(_same(got[k], w, tol) for k, w in want.items())
    return got == want


def fail(codes, i=None):
    codes = (codes,) if isinstance(codes, str) else tuple(codes)

    def fn(resp):
        if "r" in resp or resp.get("e") not in codes:
            return False
        if i is None:
            return "i" not in resp
        return resp.get("i", i) in ((i,) if isinstance(i, int) else i)
    fn.desc = f"error {'/'.join(codes)}" + (f" at step {i}" if i is not None else " (request level)")
    return fn


def anyof(*fns):
    def fn(resp):
        return any(f(resp) for f in fns)
    fn.desc = " or ".join(f.desc for f in fns)
    return fn


# --------------------------------------------------------------- requests

def chain(n, start=1):
    """n steps: start, then +1 each: last value start + n - 1, all values start..start+n-1."""
    return [["math.add", start, 0]] + [["math.add", f"${k}", 1] for k in range(n - 1)]


PIPE = [
    # values passed between steps
    ({"pipe": [["math.add", 1, 2], ["math.mul", "$0", 10]]}, val(30.0)),
    ({"pipe": [["math.add", 1, 2], ["math.mul", "$0", 10]], "all": True}, val([3.0, 30.0])),
    ({"pipe": [["math.add", 0.1, 0.2], ["math.mul", "$0", "$0"], ["math.sub", "$1", "$0"]], "all": True},
     val([0.1 + 0.2, (0.1 + 0.2) * (0.1 + 0.2), (0.1 + 0.2) * (0.1 + 0.2) - (0.1 + 0.2)])),
    ({"pipe": [{"op": "math.add", "a": [1, 2]}, {"op": "math.mul", "a": ["$0", 10]}]}, val(30.0)),
    ({"pipe": [["math.add", 1, 2], {"op": "math.mul", "a": ["$0", 10]}]}, val(30.0)),
    ({"pipe": [["stat.sum", "$input"]], "input": [1, 2, 3.5]}, val(6.5)),
    ({"pipe": [["stat.sum", "$input"], ["math.div", "$0", 2]], "input": [1, 2, 3]}, val(3.0)),
    ({"pipe": [["math.add", 1, 2], ["stat.sum", ["$0", "$0", 4]]]}, val(10.0)),
    ({"pipe": [["math.add", 1, 2], ["math.add", "$0", 1], ["stat.sum", ["$0", "$1", "$input"]]], "input": 10},
     val(17.0)),
    ({"pipe": [["math.add", 1, 2], ["expr.eval", {"e": "x*2-1", "v": {"x": "$0"}}]]}, val(5.0)),
    ({"pipe": [["stat.cumsum", "$input"], ["stat.sum", "$0"]], "input": [1, 2, 3]}, val(10.0)),
    ({"pipe": [["stat.cumsum", "$input"]], "input": [1, 2, 3], "all": True}, val([[1.0, 3.0, 6.0]])),
    ({"pipe": [["math.add", 1, 2]]}, val(3.0)),
    ({"pipe": [["math.add", 1, 2]], "all": True}, val([3.0])),
    ({"pipe": [["udo.list"]]}, val([])),
    ({"pipe": [["stat.sum", "$input"]], "input": []}, val(0.0)),
    # MAX_PIPE 256: below, at, above
    ({"pipe": chain(255)}, val(255.0)),
    ({"pipe": chain(256)}, val(256.0)),
    ({"pipe": chain(256), "all": True}, val([float(k) for k in range(1, 257)])),
    ({"pipe": chain(257)}, fail("LIMIT")),
    ({"pipe": chain(257), "all": True}, fail("LIMIT")),
    ({"pipe": chain(1000)}, fail("LIMIT")),
    # error propagation: the first failing step's error, later steps do not run
    ({"pipe": [["math.div", 1, 0], ["math.mul", "$0", 10]]}, fail("DIV0", 0)),
    ({"pipe": [["math.add", 1, 2], ["math.div", "$0", 0], ["math.add", 1, 1]]}, fail("DIV0", 1)),
    ({"pipe": [["math.add", 1, 2], ["math.div", "$0", 0], ["math.add", 1, 1]], "all": True}, fail("DIV0", 1)),
    ({"pipe": [["math.add", 1, 2], ["math.add", "x", 1], ["math.div", 1, 0]]}, fail("TYPE", 1)),
    ({"pipe": [["math.add", 1, 2], ["nope.op", 1]]}, fail("OP", 1)),
    ({"pipe": [["math.add", 1, 2], ["math.add", 1]]}, fail("ARG", 1)),
    ({"pipe": chain(200) + [["math.div", 1, 0]] + chain(5)}, fail("DIV0", 200)),
    ({"pipe": chain(255) + [["math.div", "$254", 0]]}, fail("DIV0", 255)),
    ({"pipe": [["expr.eval", {"e": "1+"}]]}, fail("EXPR", 0)),
    # references
    ({"pipe": [["math.mul", "$1", 10], ["math.add", 1, 2]]}, fail("REF", 0)),
    ({"pipe": [["math.add", 1, 2], ["math.add", "$0", "$1"]]}, fail("REF", 1)),
    ({"pipe": [["math.add", 1, 2], ["math.add", "$0", "$5"]]}, fail("REF", 1)),
    ({"pipe": [["math.add", 1, 2], ["math.add", "$0", "$999999999999999999999"]]}, fail("REF", 1)),
    ({"pipe": [["math.add", 1, 2], ["math.add", "$0", "$-1"]]}, fail(("REF", "TYPE"), 1)),
    ({"pipe": [["math.add", 1, 2], ["math.add", "$0", "$x"]]}, fail(("REF", "TYPE"), 1)),
    ({"pipe": [["math.add", 1, 2], ["math.add", "$0", "$"]]}, fail(("REF", "TYPE"), 1)),
    ({"pipe": [["math.add", 1, 2], ["stat.sum", ["$0", ["$7"]]]]}, fail(("REF", "TYPE"), 1)),
    ({"pipe": [["stat.sum", "$input"]]}, fail(("REF", "TYPE"), 0)),
    # malformed steps and requests
    ({"pipe": []}, anyof(fail("ARG"), fail("LIMIT"))),
    ({"pipe": [["math.add", 1, 2], "math.mul"]}, fail(("TYPE", "ARG"), 1)),
    ({"pipe": [["math.add", 1, 2], []]}, fail(("TYPE", "ARG"), 1)),
    ({"pipe": [["math.add", 1, 2], [5]]}, fail(("TYPE", "ARG"), 1)),
    ({"pipe": [["math.add", 1, 2], {"a": [1]}]}, fail(("TYPE", "ARG"), 1)),
    ({}, fail("ARG")),
]

BATCH = [
    ({"ops": [["math.add", 1, 2], ["math.mul", "$0", 10]]}, val([3.0, 30.0])),
    ({"ops": [["math.div", 1, 0], ["math.mul", "$0", 10]]}, val([{"e": "DIV0"}, {"e": "TYPE"}])),
    ({"ops": [["math.mul", "$1", 10], ["math.add", 1, 2]]}, val([{"e": "REF"}, 3.0])),
    ({"ops": [["math.add", 1, 2], ["nope.op"], ["math.add", "$0", 1]]}, val([3.0, {"e": "OP"}, 4.0])),
    ({"ops": [["stat.sum", "$input"], ["stat.mean", "$input"]], "input": [2, 4]}, val([6.0, 3.0])),
    ({"ops": [["math.add", 1, 1], ["udo.list"], ["math.add", 3, 4]]}, val([2.0, [], 7.0])),
    ({"ops": [["expr.eval", {"e": "-2^2"}], ["expr.eval", {"e": "1/0"}]]}, val([4.0, {"e": "DIV0"}])),
    ({"ops": [["math.add", 1, 1]] * 1024}, val([2.0] * 1024)),
    ({"ops": [["math.add", 1, 1]] * 1025}, fail("LIMIT")),
    ({"ops": []}, anyof(fail("ARG"), fail("LIMIT"))),
]

# request and result ceilings
_CUMSUM = [1.0] * 1000
_LONG = [0.1234567890123456 + k * 1e-12 for k in range(60000)]
assert len(json.dumps(_LONG)) > 1_100_000 and len(json.dumps([2.0] * 60000)) <= 300_000
LIMITS = [
    # MAX_VALUE_NODES 200,000 (request): clearly below / clearly above (node counting not documented)
    ({"pipe": [["math.add", 1, 2]], "input": [0.5] * 150000}, val(3.0)),
    ({"pipe": [["math.add", 1, 2]], "input": [0.5] * 250000}, fail("LIMIT")),
    # MAX_STRING_BYTES 1,000,000
    ({"pipe": [["math.add", 1, 2]], "input": "a" * 900000}, val(3.0)),
    ({"pipe": [["math.add", 1, 2]], "input": "a" * 1000001}, fail("LIMIT")),
    # MAX_RESULT_NODES 100,000 with all: 50 x 1,001 nodes fit; 150 x 1,001 do not
    ({"pipe": [["stat.cumsum", _CUMSUM] for _ in range(50)], "all": True},
     val([[float(k) for k in range(1, 1001)]] * 50)),
    ({"pipe": [["stat.cumsum", _CUMSUM] for _ in range(150)], "all": True}, fail("OUT_LIMIT", (99, 100))),
    # MAX_RESULT_BYTES 1,000,000 at the same node count (60,001 < MAX_RESULT_NODES): short numbers fit
    # (about 0.24 MB), 17-digit numbers do not (about 1.2 MB)
    ({"pipe": [["vec.scale", [1.0] * 60000, 2]]}, val([2.0] * 60000)),
    ({"pipe": [["vec.scale", _LONG, 1]]}, fail("OUT_LIMIT", 0)),
    ({"ops": [["vec.scale", _LONG, 1]]}, anyof(fail("OUT_LIMIT"), val([{"e": "OUT_LIMIT"}]))),
]


def _scenario(name, items):
    def prop(run):
        out = []
        with Isolated() as srv:
            for k, (req, want) in enumerate(items):
                resp = srv.raw(req)
                if not want(resp):
                    out.append(f"[{name} #{k}] {json.dumps(req)[:140]} -> {json.dumps(resp)[:160]}, "
                               f"expected {want.desc}")
        return out
    prop.__name__ = f"prop_{name}"
    return prop


def prop_worker_invariance(run):
    """Byte-identical responses at 1, 2 and 4 workers, including expr.eval and a
    control operation inside a run heavy enough to be distributed (V11_SAFETY_MODEL.md)."""
    dft = [math.sin(0.1 * k) + 0.25 * math.cos(0.37 * k) for k in range(256)]
    reqs = [
        {"ops": [["signal.dft", dft], ["expr.eval", {"e": "1+1"}]]},
        {"ops": [["signal.dft", dft], ["signal.dft", dft], ["expr.eval", {"e": "-2^2"}], ["udo.list"],
                 ["signal.dft", dft], ["expr.eval", {"e": "1/0"}]]},
        {"ops": [["signal.dft", dft]] * 8 + [["expr.eval", {"e": "x*3", "v": {"x": 2}}]]},
        {"pipe": [["signal.dft", dft], ["expr.eval", {"e": "1+1"}]], "all": True},
    ]
    texts = {}
    for workers in ("1", "2", "4"):
        with Isolated(workers=workers) as srv:
            texts[workers] = [mcp_text_of(srv, r) for r in reqs]
    out = []
    for k, r in enumerate(reqs):
        base = texts["1"][k]
        for w in ("2", "4"):
            if texts[w][k] != base:
                out.append(f"request {k}: workers={w} differs from workers=1: {texts[w][k][-80:]} vs {base[-80:]}")
    first = json.loads(texts["1"][0])["r"]
    if first[1] != 2.0:
        out.append(f"expr.eval slot in a distributed batch: {first[1]!r}, expected 2.0")
    third = json.loads(texts["4"][2])["r"]
    if third[-1] != 6.0:
        out.append(f"expr.eval slot at 4 workers: {third[-1]!r}, expected 6.0")
    return out


def mcp_text_of(srv, req):
    return _U.mcp_text(srv.client.tool_call("yk.compute", req).response)


def prop_composite_in_pipeline(run):
    """User operations inside pipelines and batches; a composite's error surfaces as the step's error."""
    out = []
    with Isolated() as srv:
        srv.run("udo.formula", [{"op": "user.v214_sq", "p": ["x"], "expr": "x*x"}])
        srv.run("udo.composite", [{"op": "user.v214_err", "p": ["x"], "pipe": [["math.div", "$a0", 0]]}])
        checks = [
            ({"pipe": [["math.add", 1, 2], ["user.v214_sq", "$0"]]}, val(9.0)),
            ({"pipe": [["math.add", 1, 2], ["user.v214_err", "$0"], ["math.add", 1, 1]]}, fail("DIV0", 1)),
            ({"ops": [["user.v214_sq", 4], ["user.v214_err", 1], ["user.v214_sq", "$0"]]},
             val([16.0, {"e": "DIV0"}, 256.0])),
            ({"pipe": [["user.v214_sq", 2], ["udo.remove", "user.v214_sq"], ["user.v214_sq", 3]]}, fail("OP", 2)),
            ({"ops": [["udo.list"]]}, val([["user.v214_err"]])),
        ]
        for k, (req, want) in enumerate(checks):
            resp = srv.raw(req)
            if not want(resp):
                out.append(f"[composite #{k}] {json.dumps(req)} -> {json.dumps(resp)}, expected {want.desc}")
    return out


CASES = []
ERRORS = []
PROPERTIES = [_scenario("pipe", PIPE), _scenario("batch", BATCH), _scenario("limits", LIMITS),
              prop_worker_invariance, prop_composite_in_pipeline]
KNOWN_DEFECTS = []
REQUEST_COUNTS = {"pipe": len(PIPE), "batch": len(BATCH), "limits": len(LIMITS), "worker_invariance": 4 * 3,
                  "composite_in_pipeline": 5}
