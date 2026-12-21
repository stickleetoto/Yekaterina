"""Theme v2.14 stateful operations: the seven udo.* operations and user / pack calls.

Independent of src/ (deliberately not read). Contract from docs/UDO_PACKS.md,
docs/ARCHITECTURE.md, docs/V11_SAFETY_MODEL.md, KNOWN_ISSUES.md and yk.spec;
expected values are computed here (formula values with expr_v214.ref_eval,
the documented frozen grammar), never copied from the engine.

Isolation. Every state-changing check runs in PROPERTIES against a server this
file starts itself, with YEKATERINA_HOME set to a fresh temporary directory
(bench/README.md: "Every run gets a fresh YEKATERINA_HOME"), so the store of
whoever runs verify_themes.py is never touched. The harness's own server
(CASES / ERRORS) only gets calls that cannot mutate a store. The executable is
the harness's argv[1] (verify_themes.py <exe> ...) or $YK_V214_EXE.

Contract (sources):
- yk.spec: udo.formula {op,p,expr} -> opcode; udo.composite {op,p,pipe} ->
  opcode; udo.remove (user|pack opcode) -> boolean; udo.list () -> opcode[];
  udo.export {name,ops?} -> pack; udo.import (pack) -> integer;
  udo.uninstall (pack name) -> integer. udo.list / udo.remove / udo.uninstall
  results are read as: the names installed, whether something was removed,
  how many operations were removed.
- UDO_PACKS.md: user.<name> local, pack.<pack>.<name> imported; built-in
  namespaces (math, stat, int, dec, udo, expr, ...) cannot be overwritten.
  Composite references $aN (Nth call argument) and $N (Nth prior result);
  forward references rejected at definition (REF, as in batches:
  V11_PARALLEL_MODEL.md). A composite may not depend on unknown operations,
  udo.* control operations (CONTROL, V11_SAFETY_MODEL.md), itself, or a cycle.
  Export: only user.*; a selected composite depending on an unselected user.*
  operation fails with PACK; names rewritten to pack.<name>.* with internal
  references rewritten. Import: all operations under pack.<declared name>.*,
  dependencies only built-ins or the same pack, conflicting installed names
  DUP. Removing an operation used by a composite, or uninstalling a pack used
  by a user.* composite: IN_USE.
- KNOWN_ISSUES.md ceilings, "returned as LIMIT / OUT_LIMIT": MAX_UDO_DEPTH 32,
  MAX_USER_OPS 4096 (udo_state_check.py), MAX_COMPOSITE_STEPS 256,
  MAX_PACK_OPS 1024, MAX_EXPR_LEN 4096, MAX_PARAMS 32.
- Redefinition of a user operation replaces it (V11_DEVELOPMENT_STATUS.md, the
  torn-registry test "a concurrent redefinition of its child"); composites
  bind their children by name at call time (the same test: a coherent run
  returns 3 or 3000 depending on the child definition).
- Formula bodies use the frozen grammar (UDO_PACKS.md "intentionally small"),
  so -x^2 is (-x)^2 (KNOWN_ISSUES.md).
- Contract decisions v2.14 (main agent): a wrong JSON type of op / expr /
  pipe is TYPE; a new definition that would make a chain deeper than
  MAX_UDO_DEPTH is LIMIT at define time, and an over-deep chain is LIMIT at
  call time; an empty formula body stays LIMIT (like empty composites and
  packs). Snapshot loading is not asserted here.
- Isolation is proven, not assumed: every Isolated server first defines a
  probe operation and fails loudly unless its snapshot appears under its own
  temporary home. The harness's own server gets no udo.* call at all (a no-op
  udo.remove writes a snapshot generation on v2.12.0).
- Error vocabulary not named in the docs and pinned as the engine's
  vocabulary: NAME (invalid name), CYCLE (cycle), VAR / EXPR (body). Where the
  docs allow more than one code (for example which of two violated rules is
  reported) a step accepts any of them (REPORT.md lists each).
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import shutil
import sys
import tempfile
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for _p in (_HERE.parents[1] / "golden", _HERE):
    if (_p / "mcp_client.py").exists() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
from mcp_client import StdioMcpClient, mcp_text  # noqa: E402


def _load_expr():
    spec = importlib.util.spec_from_file_location("expr_v214_ref", _HERE / "expr_v214.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_X = _load_expr()
ref_eval, RefError = _X.ref_eval, _X.RefError


def _exe() -> str:
    exe = os.environ.get("YK_V214_EXE") or (sys.argv[1] if len(sys.argv) > 1 else "")
    if not exe or not Path(exe).exists():
        raise RuntimeError("udo_v214: set YK_V214_EXE or run through verify_themes.py <exe>")
    return exe


class Isolated:
    """A server on a fresh temporary YEKATERINA_HOME, removed afterwards."""

    def __init__(self, home: str | None = None, workers: str | None = None):
        self.own = home is None
        self.home = home or tempfile.mkdtemp(prefix="yk_v214_")
        env = {"YEKATERINA_HOME": self.home}
        if workers:
            env["YEKATERINA_WORKERS"] = workers
        self.client = StdioMcpClient(_exe(), timeout=120.0, env=env)

    def __enter__(self):
        self.client.start()
        self._prove_isolation()
        return self

    def _prove_isolation(self):
        """Fail loudly unless a definition is written under this temporary home (reviewer B)."""
        probe = "user.zz_v214_iso_probe"
        got = self.run("udo.formula", [{"op": probe, "p": [], "expr": "1"}])
        snaps = sorted((Path(self.home) / "udo").glob("snapshot-*.json"))
        if got != ("ok", probe) or not snaps or probe not in snaps[-1].read_text(encoding="utf-8"):
            self.client.close()
            raise RuntimeError(f"udo_v214: the server did not write its store under YEKATERINA_HOME={self.home} "
                               f"({got!r}, {[p.name for p in snaps]}); refusing to run state checks")
        if self.run("udo.remove", [probe]) != ("ok", True):
            raise RuntimeError("udo_v214: could not remove the isolation probe")

    def generations(self):
        return sorted(p.name for p in (Path(self.home) / "udo").glob("snapshot-*.json"))

    def __exit__(self, *exc):
        self.client.close()
        if self.own:
            shutil.rmtree(self.home, ignore_errors=True)

    def raw(self, req: dict) -> dict:
        return json.loads(mcp_text(self.client.tool_call("yk.compute", req).response))

    def run(self, op, a):
        out = self.raw({"op": op, "a": a})
        return ("ok", out["r"]) if "r" in out else ("err", out.get("e"))


# --------------------------------------------------------------- step checks

def ok(value, tol=0.0):
    return ("ok", value, tol)


def err(*codes):
    return ("err", codes)


ANY_ERR = ("err", ())


def check(fn, desc):
    return ("check", fn, desc)


def matches(expect, got) -> bool:
    kind = expect[0]
    if kind == "ok":
        if got[0] != "ok":
            return False
        want, tol = expect[1], expect[2]
        if isinstance(want, bool) or not isinstance(want, (int, float)):
            return got[1] == want
        return isinstance(got[1], (int, float)) and not isinstance(got[1], bool) and abs(got[1] - want) <= tol
    if kind == "err":
        return got[0] == "err" and (not expect[1] or got[1] in expect[1])
    if kind == "check":
        return bool(expect[1](got))
    if kind == "oneof":
        return any(matches(e, got) for e in expect[1])
    raise ValueError(expect)


def describe(expect) -> str:
    if expect[0] == "ok":
        return f"ok {expect[1]!r}" + (f" (tol {expect[2]})" if expect[2] else "")
    if expect[0] == "err":
        return "error " + ("/".join(expect[1]) if expect[1] else "(any code)")
    if expect[0] == "check":
        return expect[2]
    return " or ".join(describe(e) for e in expect[1])


def F(name, p, body):
    return ("udo.formula", [{"op": name, "p": p, "expr": body}])


def C(name, p, pipe):
    return ("udo.composite", [{"op": name, "p": p, "pipe": pipe}])


def listed(expected_names, prefix):
    want = set(expected_names)
    return check(lambda g: g[0] == "ok" and isinstance(g[1], list)
                 and {n for n in g[1] if n.startswith(prefix)} == want and len(g[1]) == len(set(g[1])),
                 f"a list whose {prefix}* entries are exactly {sorted(want)} (no duplicates)")


def R(e, **v):
    return ref_eval(e, v)


# ------------------------------------------------------------------ scenarios
# Each scenario: a list of (op, args, expectation) run in order on a fresh store.

U = "user.v214_"


def _params(n):
    return [f"p{i}" for i in range(n)]


def _chain(n):
    return [["math.add", "$a0", 1]] + [["math.add", f"${i}", 1] for i in range(n - 1)]


SCENARIOS: dict[str, list] = {}

SCENARIOS["formula"] = [
    (*F(U + "energy", ["m", "v"], "0.5*m*v^2"), ok(U + "energy")),
    (U + "energy", [2, 3], ok(R("0.5*m*v^2", m=2, v=3))),
    (U + "energy", [0.1, 1e-3], ok(R("0.5*m*v^2", m=0.1, v=1e-3), 2 * math.ulp(R("0.5*m*v^2", m=0.1, v=1e-3)))),
    (U + "energy", [-4, 2.5], ok(R("0.5*m*v^2", m=-4, v=2.5))),
    (U + "energy", [1e300, 1e10], err("NONFINITE")),
    (U + "energy", [], err("ARG")),
    (U + "energy", [1], err("ARG")),
    (U + "energy", [1, 2, 3], err("ARG")),
    (U + "energy", ["2", 3], err("TYPE")),
    (U + "energy", [None, 3], err("TYPE")),
    (U + "energy", [True, 3], err("TYPE")),
    (U + "energy", [[2], 3], err("TYPE")),
    # documented frozen convention: -x^2 is (-x)^2
    (*F(U + "negsq", ["x"], "-x^2"), ok(U + "negsq")),
    (U + "negsq", [3], ok(R("-x^2", x=3))),
    (*F(U + "div", ["x", "y"], "x/y"), ok(U + "div")),
    (U + "div", [1, 3], ok(R("x/y", x=1, y=3))),
    (U + "div", [1, 0], err("DIV0")),
    (*F(U + "const", [], "42"), ok(U + "const")),
    (U + "const", [], ok(42.0)),
    (U + "const", [1], err("ARG")),
    # parameter names may shadow words that are not constants in this grammar
    (*F(U + "pn", ["e", "pi"], "e*pi"), ok(U + "pn")),
    (U + "pn", [2, 3], ok(6.0)),
    # MAX_PARAMS 32
    (*F(U + "p32", _params(32), "+".join(_params(32))), ok(U + "p32")),
    (U + "p32", list(range(1, 33)), ok(float(sum(range(1, 33))))),
    (*F(U + "p33", _params(33), "p0"), err("LIMIT")),
    # MAX_EXPR_LEN 4096 for the body
    (*F(U + "len4096", ["x"], "x" + "+1" * 2047 + " "), ok(U + "len4096")),
    (U + "len4096", [1], ok(2048.0)),
    (*F(U + "len4097", ["x"], "x" + "+1" * 2048), err("LIMIT")),
    # redefinition replaces
    (*F(U + "f", ["x"], "x+1"), ok(U + "f")),
    (U + "f", [2], ok(3.0)),
    (*F(U + "f", ["x"], "x*10"), ok(U + "f")),
    (U + "f", [2], ok(20.0)),
    (*F(U + "f", ["x", "y"], "x-y"), ok(U + "f")),
    (U + "f", [2], err("ARG")),
    (U + "f", [2, 5], ok(-3.0)),
    ("udo.list", [], listed([U + n for n in ["energy", "negsq", "div", "const", "pn", "p32", "len4096", "f"]], U)),
    # remove
    ("udo.remove", [U + "f"], ok(True)),
    (U + "f", [2, 5], err("OP")),
    ("udo.remove", [U + "f"], ok(False)),
    ("udo.remove", [U + "never"], ok(False)),
    ("udo.remove", ["math.add"], ANY_ERR),
    ("math.add", [1, 2], ok(3.0)),
    ("udo.list", [], listed([U + n for n in ["energy", "negsq", "div", "const", "pn", "p32", "len4096"]], U)),
]

SCENARIOS["formula_invalid"] = [
    # names (UDO_PACKS.md namespaces)
    (*F("v214_nons", ["x"], "x"), err("NAME")),
    (*F("math.v214", ["x"], "x"), err("NAME")),
    (*F("stat.v214", ["x"], "x"), err("NAME")),
    (*F("int.v214", ["x"], "x"), err("NAME")),
    (*F("dec.v214", ["x"], "x"), err("NAME")),
    (*F("udo.v214", ["x"], "x"), err("NAME")),
    (*F("expr.v214", ["x"], "x"), err("NAME")),
    (*F("pack.v214.f", ["x"], "x"), err("NAME")),
    (*F("user.", ["x"], "x"), err("NAME")),
    ("math.add", [1, 2], ok(3.0)),
    # bodies: rejected at definition, or at the latest never callable
    (*F(U + "badvar", ["x"], "y"), ("oneof", [err("VAR"), ok(U + "badvar")])),
    (U + "badvar", [1], err("VAR", "OP")),
    (*F(U + "badsyn", ["x"], "x+"), ("oneof", [err("EXPR"), ok(U + "badsyn")])),
    (U + "badsyn", [1], err("EXPR", "OP")),
    (*F(U + "badfn", ["x"], "sin(x)"), ("oneof", [err("VAR", "EXPR"), ok(U + "badfn")])),
    (U + "badfn", [1], err("VAR", "EXPR", "OP")),
    (*F(U + "badpi", ["x"], "pi*x"), ("oneof", [err("VAR"), ok(U + "badpi")])),
    (U + "badpi", [1], err("VAR", "OP")),
    # empty body: LIMIT (as empty composites and packs) or EXPR (as expr.eval ""); see REPORT.md
    (*F(U + "empty", ["x"], ""), ("oneof", [err("LIMIT", "EXPR"), ok(U + "empty")])),
    (U + "empty", [1], err("LIMIT", "EXPR", "OP")),
    # MAX_DEPTH inside a body, asserted only where every reading agrees (as in expr_v214)
    (*F(U + "bdepth20", ["x"], "(" * 20 + "x" + ")" * 20), ok(U + "bdepth20")),
    (U + "bdepth20", [2.5], ok(2.5)),
    (*F(U + "bdepth65", ["x"], "(" * 65 + "x" + ")" * 65), ("oneof", [err("LIMIT"), ok(U + "bdepth65")])),
    (U + "bdepth65", [1], err("LIMIT", "OP")),
    (*F(U + "bneg65", ["x"], "-" * 65 + "x"), ("oneof", [err("LIMIT"), ok(U + "bneg65")])),
    (U + "bneg65", [1], err("LIMIT", "OP")),
    # parameters
    (*F(U + "pbad", ["1x"], "1"), err("NAME")),
    (*F(U + "pdup", ["x", "x"], "x"), ANY_ERR),
    (*F(U + "ptype", "x", "x"), err("TYPE")),
    (*F(U + "ptype2", [1], "1"), err("TYPE")),
    # shape
    ("udo.formula", [{"op": U + "noexpr", "p": ["x"]}], err("ARG")),
    ("udo.formula", [{"p": ["x"], "expr": "x"}], err("ARG")),
    ("udo.formula", [{"op": U + "nop", "expr": "x"}], err("ARG")),
    ("udo.formula", [{"op": U + "t", "p": ["x"], "expr": 1}], err("TYPE")),
    ("udo.formula", [{"op": 1, "p": ["x"], "expr": "x"}], err("TYPE")),
    ("udo.formula", [], err("ARG")),
    ("udo.formula", [U + "s"], err("TYPE")),
    ("udo.formula", [{"op": U + "a", "p": [], "expr": "1"}, {}], err("ARG")),
    ("udo.list", [], listed([U + "bdepth20"], U)),
]

SCENARIOS["composite"] = [
    (*F(U + "dbl", ["x"], "2*x"), ok(U + "dbl")),
    (*C(U + "quad", ["x"], [[U + "dbl", "$a0"], [U + "dbl", "$0"]]), ok(U + "quad")),
    (U + "quad", [3], ok(12.0)),
    (U + "quad", [-0.75], ok(-3.0)),
    (*C(U + "quad2", ["x"], [{"op": U + "dbl", "a": ["$a0"]}, {"op": U + "dbl", "a": ["$0"]}]), ok(U + "quad2")),
    (U + "quad2", [3], ok(12.0)),
    (*C(U + "ain", ["x", "y"], [["math.add", "$a0", "$a1"], ["math.mul", "$0", "$a1"]]), ok(U + "ain")),
    (U + "ain", [2, 3], ok(15.0)),
    (U + "ain", [0.1, 0.2], ok((0.1 + 0.2) * 0.2)),
    # MAX_PARAMS 32 for composites
    (*C(U + "c32", _params(32), [["math.add", "$a0", "$a31"], ["math.mul", "$0", "$a15"]]), ok(U + "c32")),
    (U + "c32", list(range(1, 33)), ok((1.0 + 32.0) * 16.0)),
    (U + "c32", list(range(1, 32)), err("ARG")),
    (*C(U + "c33", _params(33), [["math.add", "$a0", "$a32"]]), err("LIMIT")),
    (U + "c33", list(range(33)), err("OP")),
    (*C(U + "mean10", ["v"], [["stat.mean", "$a0"], ["math.mul", "$0", 10]]), ok(U + "mean10")),
    (U + "mean10", [[1, 2, 3]], ok(20.0)),
    (*C(U + "deep", ["x"], [["math.add", "$a0", 1], ["stat.sum", ["$0", "$a0", ["$0"][0]]]]), ok(U + "deep")),
    (U + "deep", [2], ok(8.0)),
    (*C(U + "ev", ["x"], [["expr.eval", {"e": "y*y-1", "v": {"y": "$a0"}}]]), ok(U + "ev")),
    (U + "ev", [3], ok(8.0)),
    # late binding by name: redefining the child changes the composite
    (*F(U + "dbl", ["x"], "3*x"), ok(U + "dbl")),
    (U + "quad", [1], ok(9.0)),
    # references
    (*C(U + "fwd", ["x"], [[U + "dbl", "$1"], [U + "dbl", "$a0"]]), err("REF")),
    (*C(U + "self0", ["x"], [["math.add", "$0", 1]]), err("REF")),
    (*C(U + "argoob", ["x"], [["math.add", "$a1", 1]]), err("REF")),
    (*C(U + "inp", ["x"], [["math.add", "$input", 1]]), ("oneof", [err("REF"), ok(U + "inp")])),
    (U + "inp", [1], err("REF", "TYPE", "OP")),
    # dependencies
    (*C(U + "unk", ["x"], [[U + "nothere", "$a0"]]), err("OP")),
    (*C(U + "unkb", ["x"], [["math.nothere", "$a0"]]), err("OP")),
    (*C(U + "ctl", ["x"], [["udo.list"]]), err("CONTROL")),
    (*C(U + "ctl2", ["x"], [["udo.formula", {"op": U + "z", "p": [], "expr": "1"}]]), err("CONTROL")),
    (*C(U + "ctl3", ["x"], [["udo.remove", U + "dbl"]]), err("CONTROL")),
    (U + "dbl", [1], ok(3.0)),
    (*C(U + "self", ["x"], [[U + "self", "$a0"]]), err("CYCLE", "OP")),
    (*F(U + "cb", ["x"], "x+1"), ok(U + "cb")),
    (*C(U + "ca", ["x"], [[U + "cb", "$a0"]]), ok(U + "ca")),
    (*C(U + "cb", ["x"], [[U + "ca", "$a0"]]), err("CYCLE")),
    (U + "ca", [1], ok(2.0)),                      # the rejected redefinition left cb alone
    (*C(U + "cc", ["x"], [[U + "ca", "$a0"]]), ok(U + "cc")),
    (*C(U + "cb", ["x"], [[U + "cc", "$a0"]]), err("CYCLE")),
    (U + "cc", [1], ok(2.0)),
    # shape
    (*C(U + "empty", ["x"], []), err("LIMIT", "ARG")),
    ("udo.composite", [{"op": U + "t2", "p": ["x"]}], err("ARG")),
    ("udo.composite", [{"op": U + "t2", "p": ["x"], "pipe": "x"}], err("TYPE")),
    ("udo.composite", [{"op": U + "t2", "p": ["x"], "pipe": [1]}], err("TYPE")),
    ("udo.composite", [{"op": "math.t2", "p": ["x"], "pipe": [["math.add", "$a0", 1]]}], err("NAME")),
    # runtime: arity and the first failing step's error
    (U + "quad", [], err("ARG")),
    (U + "quad", [1, 2], err("ARG")),
    (U + "quad", ["a"], err("TYPE")),
    (*C(U + "err", ["x"], [["math.div", "$a0", 0], ["math.add", "$0", 1]]), ok(U + "err")),
    (U + "err", [1], err("DIV0")),
    (*C(U + "err2", ["x"], [["math.add", "$a0", 1], ["math.div", "$0", 0], ["math.sqrt", -1]]), ok(U + "err2")),
    (U + "err2", [1], err("DIV0")),
    (*C(U + "err3", ["x"], [["math.add", "$a0", 1], [U + "energy_missing_never", 1]]), err("OP")),
    # MAX_COMPOSITE_STEPS 256
    (*C(U + "s255", ["x"], _chain(255)), ok(U + "s255")),
    (U + "s255", [0], ok(255.0)),
    (*C(U + "s256", ["x"], _chain(256)), ok(U + "s256")),
    (U + "s256", [0.5], ok(256.5)),
    (*C(U + "s257", ["x"], _chain(257)), err("LIMIT")),
    (U + "s257", [0], err("OP")),
    # referential integrity
    ("udo.remove", [U + "dbl"], err("IN_USE")),
    (U + "dbl", [2], ok(6.0)),
    ("udo.remove", [U + "quad"], ok(True)),
    ("udo.remove", [U + "dbl"], err("IN_USE")),     # quad2 still uses it
    ("udo.remove", [U + "quad2"], ok(True)),
    ("udo.remove", [U + "dbl"], ok(True)),
    ("udo.remove", [U + "cb"], err("IN_USE")),
    ("udo.list", [], listed([U + n for n in ["ain", "c32", "mean10", "deep", "ev", "ca", "cb", "cc", "err",
                                              "err2", "s255", "s256"]], U)),
]

_PACK_OPS = lambda name, n: [{"k": "f", "op": f"pack.{name}.o{i}", "p": ["x"], "expr": f"x+{i}"} for i in range(n)]


def _is_export(name, members):
    def fn(got):
        if got[0] != "ok" or not isinstance(got[1], dict):
            return False
        pack = got[1]
        ops = {o.get("op"): o for o in pack.get("ops", [])}
        if pack.get("name") != name or set(ops) != {f"pack.{name}.{m}" for m in members}:
            return False
        text = json.dumps(pack)
        return "user." not in text                 # internal references rewritten
    return check(fn, f"a pack named {name} with exactly pack.{name}.{{{', '.join(members)}}}, no user.* reference left")


SCENARIOS["packs"] = [
    (*F(U + "inc", ["x"], "x+1"), ok(U + "inc")),
    (*C(U + "twice", ["x"], [[U + "inc", "$a0"], [U + "inc", "$0"]]), ok(U + "twice")),
    (*F(U + "sq", ["x"], "x*x"), ok(U + "sq")),
    ("udo.export", [{"name": "v214p", "ops": [U + "twice"]}], err("PACK")),
    ("udo.export", [{"name": "v214p", "ops": [U + "never"]}], err("OP")),
    ("udo.export", [{"name": "v214p", "ops": [U + "twice", U + "inc"]}], _is_export("v214p", ["v214_twice", "v214_inc"])),
    ("udo.export", [{"name": "v214p", "ops": ["math.add"]}], ANY_ERR),
    ("udo.export", [{"name": ""}], ANY_ERR),
    ("udo.export", [{}], err("ARG")),
    ("udo.export", [], err("ARG")),
    # round trip: import what export produced (pack built from the documented rewrite rule)
    ("udo.import", [{"v": 1, "name": "v214p", "ops": [
        {"k": "f", "op": "pack.v214p.inc", "p": ["x"], "expr": "x+1"},
        {"k": "c", "op": "pack.v214p.twice", "p": ["x"], "pipe": [["pack.v214p.inc", "$a0"], ["pack.v214p.inc", "$0"]]}]}],
     ok(2)),
    ("pack.v214p.twice", [5], ok(7.0)),
    (U + "twice", [5], ok(7.0)),
    ("pack.v214p.inc", [-1.5], ok(-0.5)),
    # only user.* operations may be exported (UDO_PACKS.md "Pack export")
    ("udo.export", [{"name": "v214x", "ops": ["pack.v214p.inc"]}], ANY_ERR),
    ("udo.export", [{"name": "v214x", "ops": ["pack.v214p.twice", U + "inc"]}], ANY_ERR),
    # a pack composite may call built-ins (UDO_PACKS.md "Pack import")
    ("udo.import", [{"v": 1, "name": "v214bi", "ops": [
        {"k": "c", "op": "pack.v214bi.c", "p": ["x"], "pipe": [["math.mul", "$a0", 3], ["stat.sum", ["$0", 1]]]},
        {"k": "c", "op": "pack.v214bi.e", "p": ["x"], "pipe": [["expr.eval", {"e": "y^2-1", "v": {"y": "$a0"}}],
                                                              ["pack.v214bi.c", "$0"]]}]}], ok(2)),
    ("pack.v214bi.c", [2], ok(7.0)),
    ("pack.v214bi.c", [0.1], ok(0.1 * 3 + 1)),
    ("pack.v214bi.e", [3], ok(25.0)),
    ("udo.uninstall", ["v214bi"], ok(2)),
    ("pack.v214bi.c", [2], err("OP")),
    # conflicts and isolation
    ("udo.import", [{"v": 1, "name": "v214p", "ops": [{"k": "f", "op": "pack.v214p.inc", "p": ["x"], "expr": "x"}]}],
     err("DUP")),
    ("pack.v214p.inc", [1], ok(2.0)),
    ("udo.import", [{"v": 1, "name": "v214q", "ops": [{"k": "f", "op": "pack.v214p.zz", "p": ["x"], "expr": "x"}]}],
     err("PACK", "NAME")),
    ("udo.import", [{"v": 1, "name": "v214q", "ops": [{"k": "f", "op": "user.v214_zz", "p": ["x"], "expr": "x"}]}],
     err("PACK", "NAME")),
    ("udo.import", [{"v": 1, "name": "v214q", "ops": [
        {"k": "c", "op": "pack.v214q.u", "p": ["x"], "pipe": [[U + "inc", "$a0"]]}]}], err("PACK", "OP")),
    ("udo.import", [{"v": 1, "name": "v214q", "ops": [
        {"k": "c", "op": "pack.v214q.u", "p": ["x"], "pipe": [["pack.v214p.inc", "$a0"]]}]}], err("PACK", "OP")),
    ("pack.v214q.u", [1], err("OP")),
    ("udo.import", [], err("ARG")),
    # MAX_PACK_OPS 1024
    ("udo.import", [{"v": 1, "name": "v214big", "ops": _PACK_OPS("v214big", 1024)}], ok(1024)),
    ("pack.v214big.o1023", [1], ok(1024.0)),
    ("udo.import", [{"v": 1, "name": "v214big2", "ops": _PACK_OPS("v214big2", 1025)}], err("LIMIT")),
    ("pack.v214big2.o0", [1], err("OP")),
    ("udo.uninstall", ["v214big"], ok(1024)),
    ("pack.v214big.o0", [1], err("OP")),
    # referential integrity across packs
    (*C(U + "usep", ["x"], [["pack.v214p.inc", "$a0"]]), ok(U + "usep")),
    (U + "usep", [1], ok(2.0)),
    ("udo.uninstall", ["v214p"], err("IN_USE")),
    ("udo.remove", ["pack.v214p.inc"], err("IN_USE")),
    ("pack.v214p.twice", [0], ok(2.0)),
    ("udo.remove", [U + "usep"], ok(True)),
    ("udo.uninstall", ["v214p"], ok(2)),
    ("pack.v214p.twice", [0], err("OP")),
    ("udo.uninstall", ["v214p"], ("oneof", [ok(0), ANY_ERR])),
    ("udo.uninstall", [], err("ARG")),
    ("udo.uninstall", [1], err("TYPE")),
    (U + "twice", [0], ok(2.0)),
    ("udo.list", [], listed([U + "inc", U + "twice", U + "sq"], U)),
    ("udo.list", [], listed([], "pack.v214")),
]


def _run_scenario(name):
    steps = SCENARIOS[name]
    known = {(op, repr(a)): eng for scen, op, a, eng, _, _ in _STILL_OPEN if scen == name}

    def prop(run):
        out = []
        with Isolated() as srv:
            for i, (op, a, expect) in enumerate(steps):
                got = srv.run(op, a)
                if matches(expect, got):
                    continue
                if known.get((op, repr(a))) == got:
                    continue                 # recorded in KNOWN_DEFECTS
                out.append(f"[{name} #{i}] {op}{json.dumps(a)[:120]} -> {got!r}, expected {describe(expect)}")
        return out
    prop.__name__ = f"prop_state_{name}"
    return prop


SCENARIOS["control_errors"] = [
    ("udo.remove", [U + "never_defined_q7"], ok(False)),
    ("udo.list", [1], err("ARG")), ("udo.list", [None], err("ARG")),
    ("udo.remove", [], err("ARG")), ("udo.remove", [1], err("TYPE")), ("udo.remove", [None], err("TYPE")),
    ("udo.remove", [U + "a", U + "b"], err("ARG")),
    ("udo.uninstall", [], err("ARG")), ("udo.uninstall", [1], err("TYPE")),
    ("udo.export", [], err("ARG")), ("udo.export", [{}], err("ARG")), ("udo.export", [1], err("TYPE")),
    ("udo.formula", [], err("ARG")), ("udo.formula", [U + "x"], err("TYPE")), ("udo.formula", [None], err("TYPE")),
    ("udo.composite", [], err("ARG")), ("udo.composite", [5], err("TYPE")),
    ("udo.import", [], err("ARG")),
    ("udo.list", [], listed([], "user.")),
]


# -------------------------------------------------------------- harness-safe
# The harness's own server (no YEKATERINA_HOME) gets only calls that never write a
# store: no udo.* operation at all (a no-op udo.remove writes a generation on v2.12.0).

CASES = []
ERRORS = [
    (U + "never_defined_q7", [1], "OP"), ("pack.v214_none.x", [1], "OP"), ("user.v214_never", [], "OP"),
]

# ------------------------------------------------------------------- defects

_NOTE_TYPE = ("a required key of the wrong JSON type answers ARG; ROADMAP Q2 makes a wrong type TYPE, and the "
              "same request answers TYPE for p of the wrong type. Same cause as expr.eval {e: 1}. Cosmetic.")
_NOTE_DEPTH = ("calling a chain deeper than MAX_UDO_DEPTH 32 answers CYCLE although it has no cycle; "
               "KNOWN_ISSUES.md lists MAX_UDO_DEPTH among the ceilings 'returned as LIMIT' (contract decision "
               "v2.14: LIMIT at call time). Likely cause: the runtime depth guard reuses the cycle error.")
_NOTE_DEPTH_DEF = ("a new definition that makes a chain deeper than MAX_UDO_DEPTH is accepted, so the installed "
                   "operation can never run (contract decision v2.14: LIMIT at define time).")
_NOTE_DEPTH_REDEF = ("redefining the bottom of a 31-level chain as a 3-level composite makes the chain 34 composites "
                     "deep; v2.12.0 accepts it and the whole chain stops working (CYCLE). Contract decision v2.14: "
                     "LIMIT at define time, the old definition kept.")

STATE_DEFECTS = [   # (scenario, op, args, engine result, expected, note)
    ("formula_invalid", "udo.formula", [{"op": U + "t", "p": ["x"], "expr": 1}], ("err", "ARG"), "TYPE", _NOTE_TYPE),
    ("formula_invalid", "udo.formula", [{"op": 1, "p": ["x"], "expr": "x"}], ("err", "ARG"), "TYPE", _NOTE_TYPE),
    ("composite", "udo.composite", [{"op": U + "t2", "p": ["x"], "pipe": "x"}], ("err", "ARG"), "TYPE", _NOTE_TYPE),
    ("composite_depth", "udo.composite", [{"op": U + "d33", "p": ["x"], "pipe": [[U + "d32", "$a0"]]}],
     ("ok", U + "d33"), "LIMIT", _NOTE_DEPTH_DEF),
    ("composite_depth", U + "d33", [0], ("err", "CYCLE"), "LIMIT", _NOTE_DEPTH),
    ("composite_depth", "udo.composite", [{"op": U + "d0", "p": ["x"], "pipe": [[U + "e2", "$a0"]]}],
     ("ok", U + "d0"), "LIMIT", _NOTE_DEPTH_REDEF),
    ("composite_depth", U + "d31", [0], ("err", "CYCLE"), "1.0 (the deepening redefinition is rejected)",
     _NOTE_DEPTH_REDEF),
]

# v2.14 fixed every recorded state defect before release: none is skipped any more
_STILL_OPEN: list = []
_KNOWN_ALL = {(scen, op, repr(a)): eng for scen, op, a, eng, _, _ in _STILL_OPEN}


def _step(out, srv, scen, op, a, good, desc):
    """Run one step; a failure that matches a recorded defect is not reported."""
    got = srv.run(op, a)
    if good(got):
        return got, True
    if _KNOWN_ALL.get((scen, op, repr(a))) == got:
        return got, False
    out.append(f"[{scen}] {op}{json.dumps(a)[:120]} -> {got!r}, expected {desc}")
    return got, False


def prop_state_composite_depth(run):
    """MAX_UDO_DEPTH 32 (KNOWN_ISSUES.md) with the v2.14 decision: a definition that would make a chain
    deeper than the limit is LIMIT at define time; an accepted chain always runs.

    d0 is a formula and dk a composite calling d(k-1). Whether the formula level counts is not documented,
    so the first rejection must come at k = 32 or 33 (both readings) and must be LIMIT; every accepted dk
    must return 1.0 for x = 0. Then the bottom of the d31 chain (31 composites, inside every reading) is
    redefined as a 3-level composite chain, which would make d31 34 composites deep: that must be LIMIT,
    and d31 must still return 1.0."""
    out, scen = [], "composite_depth"
    d = lambda k: f"{U}d{k}"
    with Isolated() as srv:
        _step(out, srv, scen, *F(d(0), ["x"], "x+1"), lambda g: g == ("ok", d(0)), "ok")
        first_reject = None
        for k in range(1, 40):
            op, a = C(d(k), ["x"], [[d(k - 1), "$a0"]])
            got, good = _step(out, srv, scen, op, a,
                              lambda g, k=k: g == ("ok", d(k)) or (k >= 32 and g == ("err", "LIMIT")),
                              "ok (k < 32) or LIMIT (k >= 32)")
            if got == ("err", "LIMIT"):
                first_reject = k
                break
            if got != ("ok", d(k)):
                break
            call, good = _step(out, srv, scen, d(k), [0], lambda g: g == ("ok", 1.0),
                               "1.0 (an accepted chain must run)")
            if call != ("ok", 1.0):
                first_reject = k          # accepted but cannot run (recorded defect on v2.12.0)
                break
            if k > 33:
                out.append(f"[{scen}] a chain of {k} composites was accepted and ran (limit 32)")
                break
        if first_reject not in (32, 33):
            out.append(f"[{scen}] first over-deep definition at k = {first_reject}, expected 32 or 33")
        _step(out, srv, scen, *F(U + "e0", ["x"], "x+1"), lambda g: g == ("ok", U + "e0"), "ok")
        _step(out, srv, scen, *C(U + "e1", ["x"], [[U + "e0", "$a0"]]), lambda g: g == ("ok", U + "e1"), "ok")
        _step(out, srv, scen, *C(U + "e2", ["x"], [[U + "e1", "$a0"]]), lambda g: g == ("ok", U + "e2"), "ok")
        _step(out, srv, scen, *C(d(0), ["x"], [[U + "e2", "$a0"]]), lambda g: g == ("err", "LIMIT"), "LIMIT")
        _step(out, srv, scen, d(31), [0], lambda g: g == ("ok", 1.0), "1.0 (old bottom kept)")
        _step(out, srv, scen, d(1), [0], lambda g: g in (("ok", 1.0), ("ok", 4.0)), "1.0")
    return out


def prop_state_export_import_roundtrip(run):
    """Import exactly what udo.export returned (UDO_PACKS.md: export rewrites names and internal
    references into pack.<name>.*); the imported operations compute what the user operations compute."""
    out = []
    with Isolated() as srv:
        defs = [F(U + "rt_f", ["x", "y"], "x*y-1"),
                F(U + "rt_neg", ["x"], "-x^2"),
                C(U + "rt_g", ["x"], [[U + "rt_f", "$a0", 2], ["math.add", "$0", "$a0"],
                                      ["stat.sum", ["$1", "$0", 0.5]], [U + "rt_neg", "$2"]])]
        for op, a in defs:
            if srv.run(op, a) != ("ok", a[0]["op"]):
                out.append(f"setup {a[0]['op']} failed")
        for name, sel in [("v214rt", [U + "rt_g", U + "rt_f", U + "rt_neg"]), ("v214all", None)]:
            req = {"name": name} if sel is None else {"name": name, "ops": sel}
            kind, pack = srv.run("udo.export", [req])
            if kind != "ok" or not isinstance(pack, dict):
                out.append(f"export {name}: {kind} {pack!r}")
                continue
            n = len(pack.get("ops", []))
            got = srv.run("udo.import", [pack])
            if got != ("ok", n) or n != 3:
                out.append(f"import of exported {name}: {got!r}, expected ok {n} (3 operations)")
            for x in [0.0, 1.5, -2.25, 3e10, 1e-7]:
                f_ref = ref_eval("x*y-1", {"x": x, "y": 2})
                g_ref = ref_eval("-x^2", {"x": (f_ref + x) + f_ref + 0.5})
                for op in (U + "rt_g", f"pack.{name}.v214_rt_g"):
                    r = srv.run(op, [x])
                    if r[0] != "ok" or abs(r[1] - g_ref) > 2 * math.ulp(g_ref):
                        out.append(f"{op}({x}) -> {r!r}, expected {g_ref!r}")
            if srv.run("udo.import", [pack]) != ("err", "DUP"):
                out.append(f"re-import of exported {name} is not DUP")
            if srv.run("udo.uninstall", [name]) != ("ok", 3):
                out.append(f"uninstall {name} did not remove 3")
    return out


PROPERTIES = [_run_scenario(n) for n in SCENARIOS] + [prop_state_composite_depth, prop_state_export_import_roundtrip]

KNOWN_DEFECTS = [(op, a, eng, want, f"[{scen}] {note}") for scen, op, a, eng, want, note in STATE_DEFECTS]

STATE_STEP_COUNTS = {n: len(s) for n, s in SCENARIOS.items()}
STATE_STEP_COUNTS["composite_depth"] = "dynamic: up to 34 defines + calls, 5 redefinition steps"
STATE_STEP_COUNTS["export_import_roundtrip"] = "2 packs x (export, import, 10 calls, DUP, uninstall)"

FIXED_IN_V2_14 = KNOWN_DEFECTS
KNOWN_DEFECTS = []
