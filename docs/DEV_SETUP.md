# Setting up a development machine (Windows)

## 1. Programs

Git, rustup, the Visual Studio C++ build tools, Python 3.11 or newer and the GitHub
CLI. The setup script says which are missing and prints the `winget` command for each.

```powershell
git clone https://github.com/stickleetoto/Yekaterina.git
cd Yekaterina
git switch dev/v2          # the development line
powershell -ExecutionPolicy Bypass -File scripts\setup_dev.ps1
```

## 2. This clone

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup_dev.ps1 -Install -GitName NAME -GitEmail ID+NAME@users.noreply.github.com
```

installs the pinned Rust toolchain (`rust-toolchain.toml`) and `requirements-dev.txt`,
sets the commit identity of this clone only, and enables `.githooks/pre-push`, which
refuses commits whose author or committer is not a GitHub noreply address. The
repository is public, and a rebase takes the committer from the git configuration.

## 3. Check the machine

```powershell
python scripts/local_ci.py
```

runs every step of `.github/workflows/ci.yml` (51 on 2026-12-22); the checks after the
build run side by side, the benchmark last and alone. All must pass before
any work on the new machine; logs are in `dist/local_ci/`.

## Tools

| Tool | Use |
|---|---|
| `scripts/local_ci.py` | the CI steps on this machine; `--only TEXT`, `--list` |
| `scripts/register_v2_ops.py` | register new v2 operations |
| `scripts/check_known_defects.py` | are the defects a theme reference records fixed? |
| `scripts/release_bump.py` | version and status documents of a theme release |
| `scripts/check_release_ready.py` | placeholders left before a release (CI runs it for `main`) |
| `scripts/fetch_release.py` | published binaries, checksum verified, into `dist/releases/` |
| `scripts/identity_ab.py` | raw-response identity between two binaries |
| `bench/ab_gate.py`, `bench/cold_ab.py` | per-case speed gate, cold start |

## What does not move with a clone

- User operations: `%LOCALAPPDATA%\yekaterina\udo` (or `YEKATERINA_HOME`). Export them
  with `udo.export` when needed; development does not use the default store.
- Notes kept by assistants on another machine. The state of the project is in
  `CURRENT_STATE.md`, the plan in `docs/ROADMAP.md` and `docs/PLAN_TO_V4.md`.
