#!/usr/bin/env python3
"""Transport robustness (v2.2): every request line gets exactly one reply.

- A line that is not JSON (malformed, or a number outside f64) gets a
  JSON-RPC parse error -32700, with the id when it is plainly written.
- A line that is not UTF-8 gets the same parse error and the server keeps
  reading (v2.15; before, it stopped the server with exit code 0 and the
  requests after it were never answered).
- An operation that used to panic answers, and the server keeps serving
  (a panic is the error INTERNAL; unit-tested in engine_v15).
- Closing stdin ends the server with exit code 0.

Usage: python scripts/verify_transport.py <yekaterina binary>
"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time


def main() -> int:
    exe = sys.argv[1]
    p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)

    def send(line: str) -> None:
        p.stdin.write(line + "\n")
        p.stdin.flush()

    send(json.dumps({"jsonrpc": "2.0", "id": 0, "method": "initialize",
                     "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}}))
    p.stdout.readline()
    send(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}))
    replies: dict = {}
    order: list = []

    def reader() -> None:
        for line in iter(p.stdout.readline, ""):
            msg = json.loads(line)
            replies[json.dumps(msg.get("id"))] = msg
            order.append(msg.get("id"))

    threading.Thread(target=reader, daemon=True).start()

    def call(i, op, args) -> str:
        return json.dumps({"jsonrpc": "2.0", "id": i, "method": "tools/call",
                           "params": {"name": "yk.compute", "arguments": {"op": op, "a": args}}})

    send(call(1, "math.abs", [1]).replace("[1]", "[1e400]"))          # number outside f64
    send('{"jsonrpc":"2.0","id":"two","method":"tools/call", BROKEN')  # malformed, id recoverable
    send("not json at all")                                            # malformed, no id
    # not UTF-8, id recoverable (written as bytes, below the text layer)
    p.stdin.flush()
    p.stdin.buffer.write(b'{"jsonrpc":"2.0","id":"utf8","method":"tools/list","x":"\xff\xfe"}\n')
    p.stdin.buffer.flush()
    send(call(3, "series.chebyshev_eval", [{"c": [], "lo": -1, "hi": 1}, 0]))  # panicked before v2.2 (no reply)
    send(call(4, "math.abs", [-4]))
    deadline = time.time() + 10
    while len(order) < 6 and time.time() < deadline:
        time.sleep(0.05)
    p.stdin.close()
    try:
        code = p.wait(timeout=10)
    except subprocess.TimeoutExpired:
        p.kill()
        code = None

    failures = []
    def error_code(key):
        msg = replies.get(key)
        return msg and msg.get("error", {}).get("code")
    def text(key):
        msg = replies.get(key)
        return msg and json.loads(msg["result"]["content"][0]["text"])
    if error_code("1") != -32700:
        failures.append(f"1e400: {replies.get('1')}")
    if error_code('"two"') != -32700:
        failures.append(f"malformed with id: {replies.get(chr(34) + 'two' + chr(34))}")
    if error_code('"utf8"') != -32700:
        failures.append(f"line that is not UTF-8: {replies.get(chr(34) + 'utf8' + chr(34))}")
    if error_code("null") != -32700:
        failures.append(f"malformed without id: {replies.get('null')}")
    # Any answer will do: the panic itself is fixed (ARG), and a panic anywhere
    # else answers INTERNAL (engine_v15 unit test a_panicking_operation_is_an_error).
    if text("3") not in ({"e": "ARG"}, {"e": "INTERNAL"}):
        failures.append(f"former panic: {replies.get('3')}")
    if text("4") != {"r": 4.0}:
        failures.append(f"after the errors: {replies.get('4')}")
    if code != 0:
        failures.append(f"exit code after stdin closed: {code}")
    for f in failures:
        print("FAIL:", f)
    print("TRANSPORT PASS" if not failures else f"TRANSPORT FAIL: {len(failures)}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
