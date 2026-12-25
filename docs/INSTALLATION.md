# Installation

1. Download the archive for your system and its `.sha256.txt` file from
   [GitHub Releases](https://github.com/stickleetoto/Yekaterina/releases/latest):
   `windows-x64.zip`, and from v2.17.0 on `linux-x64.tar.gz` (glibc 2.35 or later) and
   `macos-arm64.tar.gz`.
2. Verify the checksum.
3. Extract the archive to the directory where the program should stay, for example
   `C:\Tools\Yekaterina`.
4. From v2.17.0 on, run `yekaterina install` there: it adds the server to Claude Desktop,
   Claude Code and Codex, where found (`--dry-run` shows the change first). For another MCP
   host, or an older version, see [MCP setup](MCP_SETUP.md).

`yekaterina selftest` checks fixed operations against known values; `yekaterina doctor`
(v2.17.0) also checks the store and the entries of the hosts.
