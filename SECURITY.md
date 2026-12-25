# Security

## What the program can do

Yekaterina computes. It reads requests on standard input, answers on standard output, opens no
network connection and starts no other program. It writes to disk in one place, its store of
user-defined operations (`YEKATERINA_HOME`, or the per-user data folder). `yekaterina install`
additionally changes the MCP configuration file of the host it is asked to set up, after copying it.
CI checks these limits in the source (`scripts/static_audit_v15.py`).

A request is untrusted input. It must never end the server, block it for long, or produce a result
that is not a number without saying so. Every operation is tested against damaged input
(`scripts/fuzz_operations.py`), as are malformed lines (`scripts/verify_transport.py`), and the
dependencies are pinned and checked against the RustSec database every week.

## Supported versions

The latest release. Fixes go into the next one. Versions before v2.21.0 contain a serde_json with a
published advisory (RUSTSEC-2026-0650).

## Reporting

Use "Report a vulnerability" on the Security tab of the repository if it is offered. Otherwise open
an issue that says you have a security report, without the details, and a private way to send them
will be arranged. Ordinary wrong results are ordinary issues.

A report should say: the version, the operating system, the request that shows the problem, and what
happened instead of what you expected.
