# Yekaterina v2.17.0 - Release Notes

Theme **v2.17 Installation and platforms**. No new operations; results, the three MCP tools
and their schema are unchanged.

## One command to set up

```
yekaterina install
```

adds the server to every supported host found on the machine: Claude Desktop, Claude Code and
Codex. Name one to choose (`yekaterina install codex`), add `--dry-run` to see the change
first. Then restart the host.

- Everything else in the configuration stays byte for byte; an existing entry keeps its
  arguments.
- The old file is copied beside itself before a change.
- A configuration that cannot be read with certainty is reported and left alone.

`yekaterina uninstall` removes the entry. `yekaterina doctor` checks the program, its store and
the hosts, for example an entry that points to a program that was moved.

## Linux and macOS

Downloads for Linux x64 (glibc 2.35 or later, as in Ubuntu 22.04) and macOS arm64 join Windows x64. Every
value reference of the engine passes on all three in CI. Intel Macs are not included: two
references miss their tolerance there. The programs are not
signed; macOS asks for confirmation the first time.

## Not in this version

v2.16 (plain-English search) is finished but held back: seven of its benchmark cases measured
2.1 to 3.7 % slower than v2.15.0, over the 2 % limit.
