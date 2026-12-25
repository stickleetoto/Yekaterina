# Theme v2.17: Installation and platforms

From the downloaded program to a working MCP server in one command, on Windows, macOS and
Linux.

## Commands

| Command | Effect |
|---|---|
| `yekaterina install [host]` | adds this program to the MCP configuration of the host; without a host, of every host found |
| `yekaterina uninstall [host]` | removes that entry |
| `yekaterina doctor` | checks the program (self-test), its store and each host's entry; changes nothing; exit code 1 when something is wrong |

`--dry-run` shows the change without making it. `--config PATH` edits another file (with a
host). `install --print` shows the entry to paste by hand.

| Host | File |
|---|---|
| `claude-desktop` | `%APPDATA%\Claude\claude_desktop_config.json`; macOS `~/Library/Application Support/Claude/`; Linux `$XDG_CONFIG_HOME` or `~/.config/Claude/` |
| `claude-code` | `~/.claude.json` (user scope), or in `CLAUDE_CONFIG_DIR` |
| `codex` | `~/.codex/config.toml`, or in `CODEX_HOME` |

A host counts as found when its directory exists (for Claude Code: when its file exists).

## How a file is changed (`src/install.rs`)

The file is the user's; it holds other servers, settings and sometimes keys.

- It is edited **as text**. Key order, spacing, number spelling, comments in TOML and line
  endings outside the entry stay as they are. Installing into a file and uninstalling gives
  the same bytes back, unless the file had no `mcpServers` (an empty one stays) or no final
  line break (TOML gets one).
- An existing `yekaterina` entry keeps its arguments and environment; only `command` changes.
- After the edit both versions are parsed and compared: everything except the entry must be
  equal, or nothing is written.
- **Left alone and reported:** a file that is not valid JSON or UTF-8, has the key twice, or
  (Codex) writes the entry in a form other than the table `[mcp_servers.yekaterina]`. TOML is
  checked for strings, brackets and headers, not completely.
- The old file is copied beside itself (`NAME.yekaterina-SECONDS.bak`), byte for byte and with
  its permissions. The new one is written to a temporary file and renamed into place. If the
  file changed in the meantime (a running host writes its own), nothing is written.
- A symbolic link stays a link; the file it points to is changed.
- Only the program paths of the entry are printed, never other content of the file.

## Checks

`scripts/verify_install.py` runs the real program in temporary homes (31 checks, 33 on
Unix): all variables that lead to a configuration point there, so no real configuration is
read. Results are read back with Python's own JSON and TOML parsers, and the server is
started from the path that was written.

`.github/workflows/platforms.yml` runs it on Windows x64, macOS arm64, macOS x64 and Linux
x64 (Ubuntu 22.04), together with the self-test, the transport check, the user-defined
operation store and **every theme reference**.

## Downloads

Windows x64 (ZIP), Linux x64 (glibc 2.35 or later), macOS arm64 and macOS x64 (`.tar.gz`), each with a
SHA-256 file and the third-party licences. Every program runs its self-test, the installer
check and the MCP smoke test on its own system before it is packed. The programs are not
signed: macOS asks for confirmation on the first start of a downloaded file.

A static Linux program (musl) was planned and built first. Three of the engine's references
failed on it: `atan2` beside the imaginary axis for a subnormal real part (2 ulp) and an ODE
step count that depends on `pow`. The glibc program passes all of them.

## Limits

- No PATH entry, no update mechanism, no package manager.
- Claude Desktop from the Microsoft Store keeps its own copy of the application data; there,
  use `--config` with the file its settings open.
- The entry holds the full path of the program: after moving the program, run `install` again
  (`doctor` reports a path that no longer exists).
