"""v2.14 udo state checks the theme format cannot express (agent C, independent of src/).

  persistence   definitions survive a restart; a kill right after a response;
                snapshot generations (keep 3); fallback past a corrupt snapshot
  concurrency   pipelined requests on one server (rmcp runs each tools/call as
                its own task): distinct defines, define/call/remove churn,
                composite under concurrent redefinition of its child (torn
                registry); several processes on one store (documented as
                unsupported: observed, not asserted)
  store failure the store cannot be written: the mutation fails and memory is
                rolled back (ARCHITECTURE.md "If persistence fails, the in-memory
                mutation is rolled back")
  limits        MAX_USER_OPS 4096 exhausted and survived across a restart

Isolation: every server gets YEKATERINA_HOME = <this folder>/tmp/state/<check>
(bench/README.md: YEKATERINA_HOME isolates the UDO registry). The driver
refuses to run if the home is outside <this folder>/tmp, and stops if the
first definition does not appear as <home>/udo/snapshot-*.json.

usage: python udo_state_check.py [exe] [--skip-limits] [--json out.json]
"""
from __future__ import annotations

import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
# every server gets its own YEKATERINA_HOME below a fresh temporary folder
TMP = Path(tempfile.mkdtemp(prefix="yk_udo_state_")) / "state"
DEFAULT_EXE = str(HERE.parent / "target" / "release" / ("yekaterina.exe" if os.name == "nt" else "yekaterina"))

RESULTS: list[dict] = []


def record(group, name, passed, detail="", asserted=True, known_defect=None):
    """known_defect: the note of a defect v2.12.0 had. All were fixed in v2.14, so a
    failing check is a FAIL again (the note is kept for the record)."""
    known_defect = None
    RESULTS.append({"group": group, "check": name, "pass": bool(passed), "asserted": asserted, "detail": detail,
                    "known_defect": known_defect if (known_defect and not passed) else None})
    tag = ("PASS" if passed else ("KNOWN DEFECT" if known_defect else "FAIL")) if asserted else "OBSERVED"
    print(f"  [{tag}] {group}: {name}" + (f" -- {detail}" if detail else ""))


class Server:
    """One yekaterina process speaking MCP over stdio; requests may be pipelined."""

    def __init__(self, exe, home: Path, workers=None):
        home = home.resolve()
        if TMP.resolve() not in home.parents:
            raise SystemExit(f"refusing: {home} is not inside {TMP}")
        self.home = home
        env = os.environ.copy()
        env["YEKATERINA_HOME"] = str(home)
        if workers:
            env["YEKATERINA_WORKERS"] = str(workers)
        home.mkdir(parents=True, exist_ok=True)
        self.proc = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     text=True, encoding="utf-8", bufsize=1, env=env)
        self.responses: dict[int, dict] = {}
        self.cv = threading.Condition()
        self.next_id = 0
        threading.Thread(target=self._pump, daemon=True).start()
        threading.Thread(target=lambda: [None for _ in self.proc.stderr], daemon=True).start()
        self.wait(self.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                           "clientInfo": {"name": "v214-state-check", "version": "0"}}))
        self._write({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _pump(self):
        for line in self.proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "id" in msg:
                with self.cv:
                    self.responses[msg["id"]] = msg
                    self.cv.notify_all()

    def _write(self, obj):
        self.proc.stdin.write(json.dumps(obj, separators=(",", ":")) + "\n")
        self.proc.stdin.flush()

    def send(self, method, params):
        self.next_id += 1
        self._write({"jsonrpc": "2.0", "id": self.next_id, "method": method, "params": params})
        return self.next_id

    def compute_async(self, req):
        return self.send("tools/call", {"name": "yk.compute", "arguments": req})

    def wait(self, rid, timeout=120.0):
        deadline = time.monotonic() + timeout
        with self.cv:
            while rid not in self.responses:
                left = deadline - time.monotonic()
                if left <= 0:
                    raise TimeoutError(f"no response to id {rid}")
                self.cv.wait(left)
            return self.responses.pop(rid)

    def result(self, rid, timeout=120.0):
        msg = self.wait(rid, timeout)
        text = "".join(c.get("text", "") for c in msg["result"]["content"])
        return json.loads(text)

    def compute(self, req):
        return self.result(self.compute_async(req))

    def run(self, op, a):
        out = self.compute({"op": op, "a": a})
        return ("ok", out["r"]) if "r" in out else ("err", out.get("e"))

    def close(self):
        try:
            self.proc.stdin.close()
        except Exception:
            pass
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()

    def kill(self):
        self.proc.kill()
        self.proc.wait()


def fresh_home(name) -> Path:
    home = TMP / name
    if home.exists():
        shutil.rmtree(home)
    home.mkdir(parents=True)
    return home


def snapshots(home: Path):
    d = home / "udo"
    return sorted(d.glob("snapshot-*.json")) if d.is_dir() else []


def generation(home: Path) -> tuple[int, int]:
    """(number of snapshot files, newest generation number)."""
    snaps = snapshots(home)
    return len(snaps), max((int(s.stem.split("-")[1]) for s in snaps), default=0)


def F(name, p, body):
    return [{"op": name, "p": p, "expr": body}]


def C(name, p, pipe):
    return [{"op": name, "p": p, "pipe": pipe}]


def listed(srv, prefix=""):
    kind, got = srv.run("udo.list", [])
    assert kind == "ok", got
    return sorted(n for n in got if n.startswith(prefix))


# ------------------------------------------------------------------ isolation

def check_isolation(exe):
    print("isolation")
    home = fresh_home("isolation")
    srv = Server(exe, home)
    try:
        r = srv.run("udo.formula", F("user.iso_probe", ["x"], "x+1"))
        snaps = snapshots(home)
        ok = r == ("ok", "user.iso_probe") and len(snaps) >= 1 and \
            "user.iso_probe" in snaps[-1].read_text(encoding="utf-8")
        record("isolation", "a definition is written under the isolated YEKATERINA_HOME", ok,
               f"{[s.name for s in snaps]}")
        if not ok:
            raise SystemExit("isolation could not be proven; stopping before any further mutation")
        # a second, separate home does not see it
        other = fresh_home("isolation_other")
        srv2 = Server(exe, other)
        try:
            record("isolation", "a different YEKATERINA_HOME does not see the definition",
                   srv2.run("user.iso_probe", [1]) == ("err", "OP"))
        finally:
            srv2.close()
    finally:
        srv.close()


# ---------------------------------------------------------------- persistence

PACK = {"v": 1, "name": "ps", "ops": [
    {"k": "f", "op": "pack.ps.half", "p": ["x"], "expr": "x/2"},
    {"k": "c", "op": "pack.ps.quarter", "p": ["x"], "pipe": [["pack.ps.half", "$a0"], ["pack.ps.half", "$0"]]}]}


def check_persistence(exe):
    print("persistence")
    home = fresh_home("persistence")
    a = Server(exe, home)
    steps = [
        a.run("udo.formula", F("user.ps_f", ["x", "y"], "x*y+1")),
        a.run("udo.formula", F("user.ps_f", ["x", "y"], "x*y-1")),          # redefinition
        a.run("udo.composite", C("user.ps_c", ["x"], [["user.ps_f", "$a0", 3], ["math.mul", "$0", 2]])),
        a.run("udo.formula", F("user.ps_tmp", ["x"], "x")),
        a.run("udo.remove", ["user.ps_tmp"]),
        a.run("udo.import", [PACK]),
        a.run("udo.formula", F("user.ps_neg", ["x"], "-x^2")),
    ]
    want_steps = [("ok", "user.ps_f"), ("ok", "user.ps_f"), ("ok", "user.ps_c"), ("ok", "user.ps_tmp"),
                  ("ok", True), ("ok", 2), ("ok", "user.ps_neg")]
    record("persistence", "setup mutations succeed", steps == want_steps, f"{steps}")
    before = listed(a)
    a.close()

    b = Server(exe, home)
    after = listed(b)
    record("persistence", "udo.list is identical after a restart", after == before, f"{after}")
    record("persistence", "formula redefinition survives (x*y-1)", b.run("user.ps_f", [4, 5]) == ("ok", 19.0))
    record("persistence", "composite survives ((2*3-1)*2)", b.run("user.ps_c", [2]) == ("ok", 10.0))
    record("persistence", "pack composite survives (10/2/2)", b.run("pack.ps.quarter", [10]) == ("ok", 2.5))
    record("persistence", "removed operation stays removed", b.run("user.ps_tmp", [1]) == ("err", "OP"))
    record("persistence", "frozen -x^2 convention survives ((-3)^2)", b.run("user.ps_neg", [3]) == ("ok", 9.0))
    record("persistence", "referential integrity survives (IN_USE)", b.run("udo.remove", ["user.ps_f"]) ==
           ("err", "IN_USE"))
    record("persistence", "DUP against the reloaded pack", b.run("udo.import", [PACK]) == ("err", "DUP"))

    # kill immediately after a response: the snapshot is fsynced before publishing
    r = b.run("udo.formula", F("user.ps_killed", ["x"], "x+7"))
    b.kill()
    c = Server(exe, home)
    record("persistence", "a definition answered just before a hard kill survives",
           r == ("ok", "user.ps_killed") and c.run("user.ps_killed", [1]) == ("ok", 8.0))

    # generations: at most 3 kept
    for k in range(5):
        c.run("udo.formula", F(f"user.ps_gen{k}", [], str(k)))
    snaps = snapshots(home)
    record("persistence", "at most 3 snapshot generations are kept (KEEP_SNAPSHOTS)", len(snaps) <= 3,
           f"{[s.name for s in snaps]}")
    state_prev = listed(c)                       # state after ps_gen4 ...
    c.run("udo.formula", F("user.ps_last", [], "99"))
    state_last = listed(c)
    c.close()

    # corrupt the newest snapshot: startup falls back to the newest valid older one
    snaps = snapshots(home)
    newest = snaps[-1]
    newest.write_text("{ this is not json", encoding="utf-8")
    d = Server(exe, home)
    got = listed(d)
    record("persistence", "a corrupt newest snapshot falls back to the previous generation", got == state_prev,
           f"missing {sorted(set(state_last) - set(got))}, extra {sorted(set(got) - set(state_last))}")
    record("persistence", "the fallback state is usable", d.run("user.ps_gen4", []) == ("ok", 4.0) and
           d.run("user.ps_last", []) == ("err", "OP"))
    d.close()

    # every snapshot corrupt: an empty registry, the server still answers (KNOWN_ISSUES.md)
    for s in snapshots(home):
        s.write_text("garbage", encoding="utf-8")
    e = Server(exe, home)
    record("persistence", "all snapshots corrupt: empty registry, server answers",
           listed(e) == [] and e.run("math.add", [1, 2]) == ("ok", 3.0))
    e.close()


# ---------------------------------------------------------------- concurrency

def check_concurrency(exe):
    print("concurrency")
    home = fresh_home("concurrency")
    srv = Server(exe, home)
    try:
        # 1. 100 distinct definitions pipelined with 100 pure calls
        ids = []
        for i in range(100):
            ids.append(("def", i, srv.compute_async({"op": "udo.formula", "a": F(f"user.cc_{i}", ["x"], f"x+{i}")})))
            ids.append(("add", i, srv.compute_async({"op": "math.add", "a": [i, 0.5]})))
        bad = []
        for kind, i, rid in ids:
            out = srv.result(rid)
            want = {"r": f"user.cc_{i}"} if kind == "def" else {"r": i + 0.5}
            if out != want:
                bad.append((kind, i, out))
        record("concurrency", "200 pipelined requests (100 defines) all answered correctly", not bad, f"{bad[:3]}")
        names = listed(srv, "user.cc_")
        record("concurrency", "no lost update: all 100 definitions listed", len(names) == 100, f"{len(names)}")
        calls = [srv.compute_async({"op": f"user.cc_{i}", "a": [1000]}) for i in range(100)]
        res = [srv.result(r) for r in calls]
        record("concurrency", "each pipelined call uses its own definition",
               res == [{"r": 1000.0 + i} for i in range(100)])

        # 2. torn registry: composite of 3 x user.tr_a under concurrent redefinition (+1 / +1000)
        srv.run("udo.formula", F("user.tr_a", ["x"], "x+1"))
        srv.run("udo.composite", C("user.tr_c", ["x"], [["user.tr_a", "$a0"], ["user.tr_a", "$0"],
                                                         ["user.tr_a", "$1"]]))
        rids = []
        for k in range(400):
            if k % 4 == 0:
                body = "x+1000" if (k // 4) % 2 else "x+1"
                rids.append(("redef", srv.compute_async({"op": "udo.formula", "a": F("user.tr_a", ["x"], body)})))
            rids.append(("call", srv.compute_async({"op": "user.tr_c", "a": [0]})))
        seen = {}
        redef_bad = []
        for kind, rid in rids:
            out = srv.result(rid)
            if kind == "call":
                seen[json.dumps(out)] = seen.get(json.dumps(out), 0) + 1
            elif out != {"r": "user.tr_a"}:
                redef_bad.append(out)
        coherent = set(seen) <= {json.dumps({"r": 3.0}), json.dumps({"r": 3000.0})}
        record("concurrency", "composite never observes a torn registry (only 3 or 3000)", coherent and not redef_bad,
               f"results {seen}")

        # 3. define / call / remove churn on the same names, then memory == listing == disk
        rids = []
        for k in range(300):
            n = f"user.ch_{k % 10}"
            m = k % 3
            if m == 0:
                rids.append(srv.compute_async({"op": "udo.formula", "a": F(n, ["x"], f"x*{k}")}))
            elif m == 1:
                rids.append(srv.compute_async({"op": n, "a": [1]}))
            else:
                rids.append(srv.compute_async({"op": "udo.remove", "a": [n]}))
        outs = [srv.result(r) for r in rids]
        allowed = all(("r" in o) or o.get("e") in ("OP",) for o in outs)
        record("concurrency", "churn: every response is a value or OP (no other error, no hang)", allowed,
               f"{[o for o in outs if not (('r' in o) or o.get('e') == 'OP')][:3]}")
        names = listed(srv, "user.ch_")
        callable_ = sorted(f"user.ch_{j}" for j in range(10) if "r" in srv.compute({"op": f"user.ch_{j}", "a": [1]}))
        record("concurrency", "after churn: listed exactly when callable", names == callable_, f"{names}")
        mem = listed(srv)
    finally:
        srv.close()
    srv2 = Server(exe, home)
    try:
        record("concurrency", "after churn: the reloaded store equals memory", listed(srv2) == mem)
    finally:
        srv2.close()

    # 4. workers > 1: pipelined udo mutations mixed with distributed batches
    home4 = fresh_home("concurrency_w4")
    srv = Server(exe, home4, workers=4)
    try:
        dft = [float((k * 7) % 13) for k in range(256)]
        rids = []
        for k in range(40):
            rids.append(("def", k, srv.compute_async({"op": "udo.formula", "a": F(f"user.w4_{k}", ["x"], f"x-{k}")})))
            rids.append(("batch", k, srv.compute_async({"ops": [["signal.dft", dft], ["expr.eval", {"e": "2^10"}],
                                                                ["udo.list"]]})))
        bad = []
        for kind, k, rid in rids:
            out = srv.result(rid)
            if kind == "def" and out != {"r": f"user.w4_{k}"}:
                bad.append(out)
            if kind == "batch" and (not isinstance(out.get("r"), list) or out["r"][1] != 1024.0
                                    or not isinstance(out["r"][2], list)):
                bad.append(str(out)[:100])
        record("concurrency", "workers=4: defines pipelined with distributed batches (expr.eval slot 1024)", not bad,
               f"{bad[:2]}")
        record("concurrency", "workers=4: all 40 definitions present", len(listed(srv, "user.w4_")) == 40)
    finally:
        srv.close()

    # 5. several processes on one store: documented unsupported (single writer), observed only
    homep = fresh_home("multiprocess")
    procs = [Server(exe, homep) for _ in range(3)]
    try:
        rids = []
        for k in range(20):
            for j, p in enumerate(procs):
                rids.append((p, p.compute_async({"op": "udo.formula", "a": F(f"user.mp{j}_{k}", [], str(k))})))
        answers = [p.result(r) for p, r in rids]
        errs = [a for a in answers if "r" not in a]
    finally:
        for p in procs:
            p.close()
    q = Server(exe, homep)
    try:
        survivors = listed(q, "user.mp")
    finally:
        q.close()
    by_proc = {j: sum(1 for n in survivors if n.startswith(f"user.mp{j}_")) for j in range(3)}
    record("concurrency", "3 processes x 20 defines on one store (unsupported: single-writer design)", True,
           f"answers ok {len(answers) - len(errs)}/{len(answers)}, survivors after reload per process {by_proc} "
           f"(60 written)", asserted=False)


# --------------------------------------------------------------- store failure

def check_store_failure(exe):
    print("store failure")
    home = fresh_home("storefail")
    srv = Server(exe, home)
    try:
        srv.run("udo.formula", F("user.sf_keep", ["x"], "x+1"))
        srv.run("udo.composite", C("user.sf_comp", ["x"], [["user.sf_keep", "$a0"]]))
        before = listed(srv)
        store = home / "udo"
        moved = home / "udo_moved"
        store.rename(moved)
        store.write_text("not a directory", encoding="utf-8")      # the store path cannot be written

        r_def = srv.run("udo.formula", F("user.sf_new", ["x"], "x*2"))
        record("store failure", "a definition that cannot be persisted fails", r_def[0] == "err", f"{r_def}")
        record("store failure", "...and is rolled back (not callable)", srv.run("user.sf_new", [1]) == ("err", "OP"))
        r_redef = srv.run("udo.formula", F("user.sf_keep", ["x"], "x+100"))
        record("store failure", "a redefinition that cannot be persisted fails and keeps the old body",
               r_redef[0] == "err" and srv.run("user.sf_keep", [1]) == ("ok", 2.0), f"{r_redef}")
        r_rm = srv.run("udo.remove", ["user.sf_comp"])
        record("store failure", "a removal that cannot be persisted fails and keeps the operation",
               r_rm[0] == "err" and srv.run("user.sf_comp", [1]) == ("ok", 2.0), f"{r_rm}")
        r_imp = srv.run("udo.import", [PACK])
        record("store failure", "an import that cannot be persisted fails and installs nothing",
               r_imp[0] == "err" and srv.run("pack.ps.half", [1]) == ("err", "OP"), f"{r_imp}")
        record("store failure", "udo.list is unchanged", listed(srv) == before, f"{listed(srv)}")
        codes = sorted({r_def[1], r_redef[1], r_rm[1], r_imp[1]})
        record("store failure", "error code used for a persistence failure", True, f"{codes}", asserted=False)
        record("store failure", "pure computation unaffected", srv.run("math.add", [1, 2]) == ("ok", 3.0))

        store.unlink()
        moved.rename(store)
        r_ok = srv.run("udo.formula", F("user.sf_new", ["x"], "x*2"))
        record("store failure", "after the store is writable again, the definition succeeds",
               r_ok == ("ok", "user.sf_new") and srv.run("user.sf_new", [4]) == ("ok", 8.0))
        final = listed(srv)
    finally:
        srv.close()
    srv = Server(exe, home)
    try:
        record("store failure", "the reloaded store equals memory (no failed mutation leaked to disk)",
               listed(srv) == final and srv.run("user.sf_keep", [1]) == ("ok", 2.0), f"{listed(srv)}")
    finally:
        srv.close()


# ------------------------------------------------- mutations that change nothing

NOTE_NOOP = ("contract decision v2.14: a no-op udo.remove (operation absent) or udo.uninstall (pack absent) must "
             "not write a new snapshot generation; v2.12.0 writes one, and with KEEP_SNAPSHOTS = 3 three no-op "
             "calls evict every older generation (the fallback history).")


def check_no_write(exe):
    print("no-op and rejected mutations write no generation")
    home = fresh_home("nowrite")
    srv = Server(exe, home)
    try:
        srv.run("udo.formula", F("user.nw_a", ["x"], "x+1"))
        srv.run("udo.composite", C("user.nw_c", ["x"], [["user.nw_a", "$a0"]]))
        srv.run("udo.import", [PACK])
        base = generation(home)

        def same(label, op, a, want, known=None, documented=True):
            before = generation(home)
            got = srv.run(op, a)
            after = generation(home)
            record("no write", f"{label}: answers {want!r} and writes no generation",
                   got == want and after == before, f"{got!r}, (files, newest) {before} -> {after}",
                   known_defect=known)

        same("udo.remove of an absent operation", "udo.remove", ["user.nw_absent"], ("ok", False), NOTE_NOOP)
        same("udo.uninstall of an absent pack", "udo.uninstall", ["nw_absent_pack"], ("ok", 0), NOTE_NOOP)
        # rejected before persistence (ARCHITECTURE.md invariant 5; UDO_PACKS.md clone -> mutate/validate -> persist)
        same("a cycle rejected at definition", "udo.composite", C("user.nw_a", ["x"], [["user.nw_c", "$a0"]]),
             ("err", "CYCLE"))
        same("DUP import", "udo.import", [PACK], ("err", "DUP"))
        same("IN_USE removal", "udo.remove", ["user.nw_a"], ("err", "IN_USE"))
        same("forward reference", "udo.composite", C("user.nw_f", ["x"], [["math.add", "$1", 1]]), ("err", "REF"))
        same("over-limit composite", "udo.composite", C("user.nw_l", ["x"], [["math.add", "$a0", 1]] * 257),
             ("err", "LIMIT"))
        same("invalid name", "udo.formula", F("math.nw", ["x"], "x"), ("err", "NAME"))
        same("pure computation", "math.add", [1, 2], ("ok", 3.0))
        before = generation(home)
        names = listed(srv)
        record("no write", "udo.list lists the unchanged state and writes no generation",
               names == ["pack.ps.half", "pack.ps.quarter", "user.nw_a", "user.nw_c"] and generation(home) == before,
               f"{names}, {before} -> {generation(home)}")
        record("no write", "state unchanged after all no-op / rejected calls",
               srv.run("user.nw_c", [1]) == ("ok", 2.0) and srv.run("pack.ps.quarter", [8]) == ("ok", 2.0),
               f"generations {base} -> {generation(home)}")
    finally:
        srv.close()


# --------------------------------------------------------------------- limits

def check_limits(exe):
    print("limits (MAX_USER_OPS 4096)")
    home = fresh_home("limits")
    srv = Server(exe, home)
    t0 = time.monotonic()
    try:
        bad = []
        for start in range(0, 4096, 512):
            ops = [["udo.formula", {"op": f"user.lim_{i}", "p": ["x"], "expr": f"x+{i}"}]
                   for i in range(start, start + 512)]
            out = srv.compute({"ops": ops})
            for i, o in zip(range(start, start + 512), out.get("r", [out])):
                if o != f"user.lim_{i}":
                    bad.append((i, o))
        record("limits", "4096 user operations can be defined", not bad, f"{bad[:3]} ({time.monotonic() - t0:.1f} s)")
        r4097 = srv.run("udo.formula", F("user.lim_4096", ["x"], "x"))
        record("limits", "the 4097th user operation is LIMIT", r4097 == ("err", "LIMIT"), f"{r4097}")
        record("limits", "...and is not installed", srv.run("user.lim_4096", [1]) == ("err", "OP"))
        r_redef = srv.run("udo.formula", F("user.lim_7", ["x"], "x*1000"))
        record("limits", "redefining an existing operation at the limit is allowed",
               r_redef == ("ok", "user.lim_7") and srv.run("user.lim_7", [2]) == ("ok", 2000.0), f"{r_redef}")
        r_comp = srv.run("udo.composite", C("user.lim_c", ["x"], [["user.lim_1", "$a0"]]))
        record("limits", "a new composite at the limit is LIMIT", r_comp == ("err", "LIMIT"), f"{r_comp}")
        r_imp = srv.run("udo.import", [{"v": 1, "name": "limp", "ops": [
            {"k": "f", "op": "pack.limp.a", "p": ["x"], "expr": "x"}]}])
        record("limits", "import of a pack at the user-op limit (whether packs count is not documented)", True,
               f"{r_imp}", asserted=False)
        record("limits", "removing one frees a slot", srv.run("udo.remove", ["user.lim_0"]) == ("ok", True) and
               srv.run("udo.formula", F("user.lim_new", ["x"], "x")) == ("ok", "user.lim_new"))
        mem = listed(srv, "user.lim")
    finally:
        srv.close()
    srv = Server(exe, home)
    try:
        record("limits", "the full registry reloads after a restart", listed(srv, "user.lim") == mem,
               f"{len(listed(srv, 'user.lim'))} user.lim* operations")
        record("limits", "still LIMIT after the restart",
               srv.run("udo.formula", F("user.lim_more", ["x"], "x")) == ("err", "LIMIT"))
        record("limits", "values intact after reload", srv.run("user.lim_4095", [1]) == ("ok", 4096.0)
               and srv.run("user.lim_7", [1]) == ("ok", 1000.0))
    finally:
        srv.close()


def main():
    argv = sys.argv[1:]
    json_out = None
    if "--json" in argv:
        k = argv.index("--json")
        json_out = argv[k + 1]
        del argv[k:k + 2]
    args = [a for a in argv if not a.startswith("--")]
    exe = args[0] if args else DEFAULT_EXE
    skip_limits = "--skip-limits" in sys.argv
    TMP.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    check_isolation(exe)
    check_persistence(exe)
    check_concurrency(exe)
    check_store_failure(exe)
    check_no_write(exe)
    if not skip_limits:
        check_limits(exe)
    shutil.rmtree(TMP.parent, ignore_errors=True)
    asserted = [r for r in RESULTS if r["asserted"]]
    known = [r for r in asserted if r["known_defect"]]
    failed = [r for r in asserted if not r["pass"] and not r["known_defect"]]
    print(f"\nudo state check: {len(asserted) - len(failed) - len(known)}/{len(asserted)} asserted checks pass, "
          f"{len(known)} known defects, {len(failed)} unexpected failures, "
          f"{len(RESULTS) - len(asserted)} observations, {time.monotonic() - t0:.1f} s")
    if json_out:
        Path(json_out).write_text(json.dumps({"exe": exe, "results": RESULTS}, indent=1), encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
