# Yekaterina v2.21.1 - Release Notes

Fixes a mistake of v2.21.0. **Please update if you use v2.21.0.**

- **A server that stopped reading.** When a client had written some 350 requests without reading a
  reply, v2.21.0 stopped reading. A client that writes all its requests first and reads afterwards
  waited for ever. MCP hosts that read replies as they come (Claude Desktop, Claude Code, Codex) are not
  affected. Every version up to v2.15.0 did this right; CI now tests it with 20,000 requests.
- **Searching is about nine times faster** for a request of several words (1.1 ms before, 0.12 ms
  now), with the same answers in the same order.
- **A little faster.** Minimising a formula takes about 10 % less time; a call takes about 4 % less time than in v2.21.0.

No operation was added or changed. New since v2.15.0: see the release notes of v2.21.0.
