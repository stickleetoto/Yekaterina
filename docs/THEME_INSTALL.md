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

`.github/workflows/platforms.yml` runs it on Windows x64, macOS arm64 and Linux
x64 (Ubuntu 22.04), together with the self-test, the transport check, the user-defined
operation store and **every theme reference**.

## Downloads

Windows x64 (ZIP), Linux x64 (glibc 2.35 or later), macOS arm64 (`.tar.gz`), each with a
SHA-256 file and the third-party licences. Every program runs its self-test, the installer
check and the MCP smoke test on its own system before it is packed. The programs are not
signed: macOS asks for confirmation on the first start of a downloaded file.

A static Linux program (musl) was planned and built first. Three of the engine's references
failed on it: `atan2` beside the imaginary axis for a subnormal real part (2 ulp) and an ODE
step count that depends on `pow`. The glibc program passes all of them.

Intel Macs were built and left out: with that system's math library `math.hypot` is not
symmetric in its arguments and one geodesic azimuth over 1 m is 3.5e-8 degrees off (tolerance
1e-8). A program is published only for a system on which every reference passes.

## Speed

The first full measurement against v2.15.0 (2026-12-26, `bench/GATE_PROTOCOL_V215.md`)
**failed**: 17 of 52 decidable cases were more than 2 % slower, `single.optimize_argmin_100k` by
7.6 % and `heavy.optimize_gd2d_x32` by 6.4 %, although no code they run had changed.

The cause is code placement. In a separate diagnosis the two cases were slower again (+9.1 %
and +7.5 %); the same source with branch targets aligned to 32 bytes was not (-0.8 % and
-2.1 %). The new module had moved short loops across 32-byte boundaries. Release builds for
x86-64 now align them (`.cargo/config.toml`).

**All three full runs failed; the version was held** until v2.21, which contains it, passed. Each followed a code change, and each is
reported here. Decidable cases more than 2 % slower than v2.15.0:

| Run | Change before it | Median, 56 cases | Over 2 % | Largest |
|---|---|---|---|---|
| 1 | - | +1.2 % | 17 of 52 | `single.optimize_argmin_100k` +7.6 % |
| 2 | aligned branch targets | +0.7 % | 13 of 49 | `pipeline.cumsum100_all_10` +4.6 % |
| 3 | the service reads stdin through the line filter directly (one copy and one task switch less per request) | -0.9 % | 6 of 52 | `protocol.spec` +3.2 % |

Only `pipeline.cumsum100_all_10` is over the limit in all three (+2.2, +4.6, +3.0 %); it may be
a real slowdown and is open.

What the gate can decide: the A/A runs of 2026-12-26 compare one program with itself. Taking
one run to select the decidable cases and another as the comparison (12 pairs), the
**identical program passes 3 times of 12**; the others report 1 to 8 cases over 2 %. A single
run therefore cannot tell a version of equal speed from a slower one. v2.15 passed because
its median was 6 to 7 % faster. The limit is the maintainer's decision and was not changed.

## Limits

- No PATH entry, no update mechanism, no package manager.
- Claude Desktop from the Microsoft Store keeps its own copy of the application data; there,
  use `--config` with the file its settings open.
- The entry holds the full path of the program: after moving the program, run `install` again
  (`doctor` reports a path that no longer exists).
