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
- A client may write all its requests before it reads the first reply (v2.21.1;
  v2.21.0 stopped reading after some 350, and both sides waited for ever).

Usage: python scripts/verify_transport.py <yekaterina binary>
"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time


def stress(exe: str) -> list[str]:
    """Lines no client should send, each between two valid requests of one session."""
    def call(i: int) -> bytes:
        return json.dumps({"jsonrpc": "2.0", "id": i, "method": "tools/call",
                           "params": {"name": "yk.compute", "arguments": {"op": "math.add", "a": [i, 1]}}}).encode()

    start = [json.dumps({"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {
        "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}}).encode(),
        b'{"jsonrpc":"2.0","method":"notifications/initialized"}']
    nested = b'{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"yk.compute","arguments":{"op":"math.abs","a":[%s1%s]}}}'
    lines = {
        "100,000 nested lists": [nested % (b"[" * 100_000, b"]" * 100_000)],
        "a 5 MB line that is not JSON": [b"x" * 5_000_000],
        "a 3 MB list": [nested % (b"[" + b"1," * 1_500_000, b"]")],
        "1 MB of bytes that are not UTF-8": [b"\xff" * 1_000_000],
        "control characters": [b"\x00\x01\x02", b"\r", b"\x1b[31m"],
        "JSON that is no request": [b"[]", b"{}", b"3", b"null", b'"text"', b'{"jsonrpc":"2.0"}'],
        "an unknown method and tool": [b'{"jsonrpc":"2.0","id":7,"method":"no/such"}',
                                       b'{"jsonrpc":"2.0","id":8,"method":"tools/call","params":{"name":"no.such","arguments":{}}}'],
        "Windows line ends": [call(7) + b"\r", b"\r"],
        # written in one go, before a single reply is read
        "5,000 requests at once": [call(i) for i in range(100, 5_100)],
    }
    failures = []
    for name, middle in lines.items():
        p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            # the last request has no newline: the input just ends
            out, _ = p.communicate(b"\n".join([*start, call(1), *middle, call(99)]), timeout=60)
        except subprocess.TimeoutExpired:
            p.kill()
            failures.append(f"{name}: no end within 60 s")
            continue
        replies = {}
        for line in out.splitlines():
            msg = json.loads(line)
            replies[json.dumps(msg.get("id"))] = msg
        expected = {1, 99} | ({*range(100, 5_100)} if len(middle) > 1000 else set())
        wrong = [i for i in expected
                 if json.loads(replies.get(str(i), {}).get("result", {}).get("content", [{"text": "null"}])[0]["text"]) != {"r": i + 1.0}]
        if wrong or p.returncode != 0:
            failures.append(f"{name}: exit code {p.returncode}, {len(wrong)} valid requests without their answer")
    return failures


def write_all_then_read(exe: str, count: int = 20_000) -> list[str]:
    """A client that reads nothing until every request is written."""
    p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    lines = [{"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {
        "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"}]
    lines += [{"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {
        "name": "yk.compute", "arguments": {"op": "math.add", "a": [i, 1]}}} for i in range(1, count + 1)]
    watchdog = threading.Timer(20, p.kill)
    watchdog.start()
    try:
        for m in lines:
            p.stdin.write(json.dumps(m).encode() + b"\n")
        p.stdin.flush()
    except OSError:
        return [f"{count} requests before the first read: the server stopped reading"]
    ids = set()
    for line in p.stdout:
        ids.add(json.loads(line)["id"])
        if len(ids) == count + 1:
            break
    watchdog.cancel()
    p.kill()
    return [] if len(ids) == count + 1 else [f"{count} requests before the first read: {len(ids)} replies"]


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
    failures += stress(exe)
    failures += write_all_then_read(exe)
    for f in failures:
        print("FAIL:", f)
    print("TRANSPORT PASS" if not failures else f"TRANSPORT FAIL: {len(failures)}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
