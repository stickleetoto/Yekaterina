"""Real-process check of `yekaterina install`, `uninstall` and `doctor`.

    python scripts/verify_install.py EXE

Every run gets a new temporary home: all variables the configuration paths come
from (USERPROFILE, HOME, APPDATA, LOCALAPPDATA, XDG_*, CLAUDE_CONFIG_DIR,
CODEX_HOME, YEKATERINA_HOME) point into it, so no real configuration is read or
written. JSON and TOML results are read back with Python's own parsers.
"""
from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

EXE = str(Path(sys.argv[1]).resolve())
if os.name == "nt" and not EXE.lower().endswith(".exe"):
    EXE += ".exe"
FAILURES: list[str] = []
COUNT = 0


def check(name: str, ok: bool, detail: object = "") -> None:
    global COUNT
    COUNT += 1
    if not ok:
        FAILURES.append(f"{name}: {detail}")


class Home:
    def __init__(self, root: Path):
        self.root = root
        for d in ("roaming", "local", "config", "data", "store"):
            (root / d).mkdir()
        self.env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_CONFIG_DIR", "CODEX_HOME")}
        self.env.update(USERPROFILE=str(root), HOME=str(root), APPDATA=str(root / "roaming"), LOCALAPPDATA=str(root / "local"),
                        XDG_CONFIG_HOME=str(root / "config"), XDG_DATA_HOME=str(root / "data"), YEKATERINA_HOME=str(root / "store"))
        base = {"win32": root / "roaming", "darwin": root / "Library" / "Application Support"}.get(sys.platform, root / "config")
        self.desktop = base / "Claude" / "claude_desktop_config.json"
        self.code = root / ".claude.json"
        self.codex = root / ".codex" / "config.toml"

    def run(self, *args: str) -> tuple[int, str]:
        r = subprocess.run([EXE, *args], env=self.env, capture_output=True, timeout=60, stdin=subprocess.DEVNULL)
        return r.returncode, (r.stdout + r.stderr).decode("utf-8")

    def files(self) -> dict[str, bytes]:
        return {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}


def put(path: Path, data: bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


DESKTOP = b'{\r\n    "theme": "dark",\r\n    "mcpServers": {\r\n        "files": {"command": "npx", "args": ["-y", "x"], "env": {"KEY": "s\\u0065cret"}}\r\n    },\r\n    "n": 1.50\r\n}\r\n'
CODE = json.dumps({"numStartups": 7, "projects": {"/a": {"mcpServers": {"yekaterina": {"command": "keep"}}}}}, separators=(",", ":")).encode()
CODEX = b'model = "m"\n\n[mcp_servers.docs]\ncommand = "docs"\n\n# last\n[tui]\nx = [\n  1,\n]\n'


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        def home(name: str) -> Home:
            root = Path(tmp).resolve() / name
            root.mkdir()
            return Home(root)

        h = home("all")
        put(h.desktop, DESKTOP), put(h.code, CODE), put(h.codex, CODEX)
        before = h.files()
        code, out = h.run("install", "--dry-run")
        check("dry run", code == 0 and h.files() == before and out.count("would change") == 3, out)
        code, out = h.run("doctor")
        check("doctor before", code == 0 and h.files() == before and out.count("no entry") == 3, out)
        code, out = h.run("install")
        check("install", code == 0 and out.count("backup:") == 3 and "cret" not in out, out)
        d, c, x = json.loads(h.desktop.read_bytes()), json.loads(h.code.read_bytes()), tomllib.loads(h.codex.read_text(encoding="utf-8"))
        for name, servers in (("desktop", d["mcpServers"]), ("code", c["mcpServers"]), ("codex", x["mcp_servers"])):
            check(f"{name} entry", servers["yekaterina"] == {"command": EXE}, servers)
        check("others kept", d["mcpServers"]["files"]["env"]["KEY"] == "secret" and c["projects"]["/a"]["mcpServers"]["yekaterina"]["command"] == "keep"
              and x["tui"]["x"] == [1] and x["mcp_servers"]["docs"]["command"] == "docs")
        backups = {k: v for k, v in h.files().items() if k.endswith(".bak")}
        check("backups are exact", sorted(backups.values()) == sorted(before.values()), list(backups))
        check("no temporary file left", not any(k.endswith(".tmp") for k in h.files()))
        installed = h.files()
        code, out = h.run("install")
        check("idempotent", code == 0 and h.files() == installed and out.count("already set up") == 3, out)
        code, out = h.run("doctor")
        check("doctor after", code == 0 and out.count("runs this program") == 3 and "(writable)" not in out and h.files() == installed, out)
        # The command that was written starts a working server.
        ask = b'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"t","version":"1"}}}\n'
        r = subprocess.run([d["mcpServers"]["yekaterina"]["command"]], input=ask, env=h.env, capture_output=True, timeout=60)
        check("configured server answers", b'"serverInfo"' in r.stdout, r.stdout[:200])
        code, out = h.run("uninstall", "claude-desktop")
        check("uninstall one", code == 0 and h.desktop.read_bytes() == DESKTOP and "yekaterina" in json.loads(h.code.read_bytes())["mcpServers"], out)
        code, out = h.run("uninstall")
        check("uninstall", code == 0 and h.codex.read_bytes() == CODEX and json.loads(h.code.read_bytes()) == {**json.loads(CODE), "mcpServers": {}}, out)

        h = home("none")
        code, out = h.run("install")
        check("no host", code == 1 and not h.files(), out)
        code, out = h.run("install", "claude-desktop")
        check("new file", code == 0 and json.loads(h.desktop.read_bytes()) == {"mcpServers": {"yekaterina": {"command": EXE}}} and len(h.files()) == 1, out)
        code, out = h.run("install", "codex", "--config", str(h.root / "x" / "c.toml"))
        check("--config", code == 0 and tomllib.loads((h.root / "x" / "c.toml").read_text(encoding="utf-8"))["mcp_servers"]["yekaterina"]["command"] == EXE and not h.codex.exists(), out)
        code, out = h.run("install", "--print")
        check("--print", code == 0 and out.count("# c") == 3 and len(h.files()) == 2, out)

        h = home("bad")
        put(h.desktop, b'{"mcpServers": {'), put(h.code, b'\xff\xfe{}'), put(h.codex, b'a = "open\n')
        before = h.files()
        for args in (("install",), ("uninstall",), ("install", "--dry-run")):
            code, out = h.run(*args)
            check(f"malformed {args}", code == 1 and out.count("LEFT UNCHANGED") == 3 and h.files() == before, out)
        code, out = h.run("doctor")
        check("doctor malformed", code == 1 and out.count("FAIL") == 3 and h.files() == before, out)

        h = home("moved")
        gone = str(h.root / "gone" / "yekaterina.exe")
        put(h.desktop, json.dumps({"mcpServers": {"yekaterina": {"command": gone, "args": ["--workers", "2"]}}}).encode())
        code, out = h.run("doctor")
        check("doctor missing program", code == 1 and "does not exist" in out, out)
        code, out = h.run("install")
        check("update keeps arguments", code == 0 and json.loads(h.desktop.read_bytes())["mcpServers"]["yekaterina"] == {"command": EXE, "args": ["--workers", "2"]}, out)
        (h.root / "store" / "udo").mkdir()
        code, out = h.run("doctor")
        check("doctor store", code == 0 and "(writable)" in out and not list((h.root / "store" / "udo").iterdir()), out)

        for args in (("install", "word"), ("install", "--config", "x"), ("install", "--config"), ("uninstall", "--print"), ("doctor", "x"), ("instal",)):
            before = h.files()
            code, out = h.run(*args)
            check(f"usage {args}", code == 2 and h.files() == before, (code, out))

        if os.name == "posix":
            h = home("posix")
            real = put(h.root / "dotfiles" / "claude.json", CODE)
            real.chmod(0o600)
            h.code.symlink_to(real)
            code, out = h.run("install", "claude-code")
            check("link kept", code == 0 and h.code.is_symlink() and "yekaterina" in json.loads(real.read_bytes())["mcpServers"], out)
            modes = {stat.S_IMODE(p.stat().st_mode) for p in real.parent.iterdir()}
            check("private mode kept", modes == {0o600}, modes)
    for f in FAILURES:
        print("FAIL:", f)
    print(f"INSTALL {'FAIL' if FAILURES else 'PASS'}: {COUNT - len(FAILURES)} of {COUNT} checks")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
