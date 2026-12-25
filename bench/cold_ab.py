"""Interleaved cold-start A/B: spawn, initialize, one yk.compute, exit.

    python bench/cold_ab.py A.exe B.exe [ROUNDS=31]

Prints the ratio of the medians B/A. Run A against itself first: on a laptop the
spread between two copies of one binary can reach several percent.
"""
import json, os, statistics, subprocess, sys, tempfile, time
if len(sys.argv) < 3:
    raise SystemExit(__doc__)
ENV = {**os.environ, "YEKATERINA_HOME": tempfile.mkdtemp(prefix="yk_cold_ab_")}
a, b, rounds = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 31
msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "ab", "version": "0"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "yk.compute", "arguments": {"op": "stat.mean", "a": [[1, 2, 3]]}}}]
def once(exe):
    t = time.perf_counter()
    p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=ENV)
    p.stdin.write(("\n".join(json.dumps(m) for m in msgs) + "\n").encode()); p.stdin.flush()
    got = 0
    while got < 2:
        if not p.stdout.readline(): break
        got += 1
    dt = time.perf_counter() - t
    p.stdin.close(); p.wait()
    assert got == 2, exe
    return dt
ta, tb = [], []
for i in range(rounds):
    for exe, out in ((a, ta), (b, tb)) if i % 2 == 0 else ((b, tb), (a, ta)):
        out.append(once(exe))
ma, mb = statistics.median(ta), statistics.median(tb)
print(f"A {ma*1e3:.2f} ms  B {mb*1e3:.2f} ms  ratio B/A {mb/ma:.3f}")
