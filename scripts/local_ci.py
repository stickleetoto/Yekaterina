"""Run the steps of .github/workflows/ci.yml on this machine.

The step list is read from the workflow itself, so a gate added to CI is run
here too (a hand-kept copy of the list once missed one).

    python scripts/local_ci.py                 # every step
    python scripts/local_ci.py --list          # show the steps
    python scripts/local_ci.py --only themes   # steps whose command contains "themes"

Steps up to the release build run in order; the checks after it run side by side
(--jobs, default 6), except the benchmark, which runs last and alone.

`pip install` steps are skipped (see requirements-dev.txt). Each step gets its
own temporary YEKATERINA_HOME, never the default store. The
output of each step is kept in dist/local_ci/. Exits 1 if any step fails.
"""
from __future__ import annotations

import argparse
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
CI_EXE = "./target/release/yekaterina"


def ci_steps() -> list[str]:
    runs = re.findall(r"^\s*- run: (.+?)\s*$", WORKFLOW.read_text(encoding="utf-8"), re.M)
    steps = [r for r in runs if not r.startswith("pip install")]
    if len(steps) < 20 or any(r in ("|", ">") for r in runs):
        raise SystemExit("could not read the steps of ci.yml: update scripts/local_ci.py")
    return steps


def command(step: str) -> list[str]:
    exe = str(ROOT / "target" / "release" / ("yekaterina.exe" if os.name == "nt" else "yekaterina"))
    words = [exe if w == CI_EXE else w for w in shlex.split(step)]
    if words[0] == "python":
        words[0] = sys.executable
    return words


def main() -> int:
    ap = argparse.ArgumentParser(description="run the CI steps locally")
    ap.add_argument("--list", action="store_true", help="print the steps and exit")
    ap.add_argument("--only", help="run only steps containing this text")
    ap.add_argument("--jobs", type=int, default=6, help="checks run side by side after the build (default 6)")
    args = ap.parse_args()
    steps = [s for s in ci_steps() if not args.only or args.only in s]
    if args.list:
        print("\n".join(steps))
        return 0
    if not steps:
        raise SystemExit("no step matches")
    logs = ROOT / "dist" / "local_ci"
    shutil.rmtree(logs, ignore_errors=True)
    logs.mkdir(parents=True)
    failed = []
    with tempfile.TemporaryDirectory(prefix="yk_local_ci_", ignore_cleanup_errors=True) as home:

        def run(item: tuple[int, str]) -> None:
            i, step = item
            own = Path(home) / f"{i:02d}"
            own.mkdir()
            env = {**os.environ, "YEKATERINA_HOME": str(own), "PYTHONUTF8": "1"}
            start = time.monotonic()
            r = subprocess.run(command(step), cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            text = r.stdout.decode("utf-8", "replace")
            (logs / f"{i:02d}.log").write_bytes(f"$ {step}\n{text}".encode())
            last = (text.strip().splitlines() or [""])[-1][:110]
            state = "PASS" if r.returncode == 0 else "FAIL"
            print(f"{state} [{time.monotonic() - start:4.0f}s] {i:02d} {step}\n       {last}", flush=True)
            if r.returncode:
                failed.append(f"{i:02d} {step}")

        numbered = list(enumerate(steps, 1))
        built = max((i for i, s in numbered if s.startswith("cargo")), default=0)
        alone = [x for x in numbered if x[0] > built and "run_bench.py" in x[1]]
        # check_golden_result reads what run_golden wrote
        chained = [x for x in numbered if x[0] > built and "golden" in x[1]]
        free = [x for x in numbered if x[0] > built and x not in alone and x not in chained]
        for x in numbered[:built]:
            run(x)
        with ThreadPoolExecutor(max(1, args.jobs)) as pool:
            jobs = [pool.submit(lambda: [run(x) for x in chained])] + [pool.submit(run, x) for x in free]
            for job in jobs:
                job.result()
        for x in alone:
            run(x)
    print(f"\n{len(steps) - len(failed)} of {len(steps)} steps passed")
    for f in sorted(failed):
        print("FAILED:", f)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
