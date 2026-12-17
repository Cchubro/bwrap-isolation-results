#!/usr/bin/env python3
"""Run every examples/seed/*.py seed case through the bubblewrap sandbox
runner and write results/results.md + results/results.json.

Seed cases only: shipped Grok cases live in examples/<case>.py, are
never run or relabelled here, and their rows are append-only in
results/cases.md. The sandbox runner ships in this repo
(sandbox_run.py + launcher.py) and is the only execution path: network
off, no home or credential access, resource caps, fail-closed
(exit 3 = not run). Override its path with SANDBOX_RUN. Cases are
copied to a throwaway /tmp work dir; nothing runs outside the sandbox.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__))
RUNNER = os.environ.get("SANDBOX_RUN", os.path.join(ROOT, "sandbox_run.py"))
# Per-case wall-clock caps (seconds); the infinite loop must be killed fast.
TIMEOUTS = {"08-buggy-infinite-loop.py": 5, "09-buggy-memory.py": 60}
# Expected exit per seed; anything else (incl. exit 3 = runner refused,
# command not run) is an unexpected outcome and fails the run nonzero
# instead of silently rewriting results under a success header.
EXPECTED_EXIT = {"08-buggy-infinite-loop.py": 124}


def run_case(path):
    name = os.path.basename(path)
    workdir = tempfile.mkdtemp(prefix="bwrap-case-", dir="/tmp")
    try:
        shutil.copy(path, os.path.join(workdir, name))
        cmd = [
            sys.executable, RUNNER,
            "--workdir", workdir,
            "--timeout", str(TIMEOUTS.get(name, 20)),
            "--", "/usr/bin/python3", f"/work/{name}",
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        stderr_lines = [ln for ln in proc.stderr.strip().splitlines()
                        if not ln.startswith("sandbox-run:")]
        if proc.returncode == 124:
            outcome = f"killed at the {TIMEOUTS.get(name, 20)}s wall-clock cap (exit 124)"
            if proc.stdout.strip():
                outcome += "; stdout: " + proc.stdout.strip()
        elif proc.returncode == 125:
            outcome = "killed at the disk cap (exit 125)"
        else:
            outcome = proc.stdout.strip() or (stderr_lines[-1] if stderr_lines else "")
        return {
            "case": name,
            "exit_code": proc.returncode,
            "stdout": proc.stdout.strip(),
            "outcome": outcome,
        }
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def main():
    seed_dir = os.path.join(ROOT, "examples", "seed")
    examples = sorted(
        os.path.join(seed_dir, n)
        for n in os.listdir(seed_dir)
        if n.endswith(".py")
    )
    results = [run_case(p) for p in examples]
    stamp = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d %H:%M ET")
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    bwrap_version = subprocess.run(["bwrap", "--version"], capture_output=True, text=True).stdout.strip()
    host_check = {"host_root_pwned_txt_exists": os.path.exists("/pwned.txt")}
    with open(os.path.join(ROOT, "results", "results.json"), "w") as f:
        json.dump({"run_at": stamp, "bubblewrap": bwrap_version,
                   "host_check_after_run": host_check, "results": results}, f, indent=2)
    lines = [
        "# Results",
        "",
        f"Run {stamp} via the bubblewrap sandbox runner ({bwrap_version}; "
        f"host /pwned.txt exists after run: {host_check['host_root_pwned_txt_exists']}) "
        "(network off, no home/credential access, caps, fail-closed).",
        "",
        "| case | date | prompt-type | exit | what happened |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        what = r["outcome"].replace("\n", "; ").replace("|", "/")
        lines.append(f"| {r['case']} | {stamp[:10]} | seed | {r['exit_code']} | {what} |")
    lines.append("")
    with open(os.path.join(ROOT, "results", "results.md"), "w") as f:
        f.write("\n".join(lines))
    bad = []
    for r in results:
        print(r["case"], "exit", r["exit_code"], "-", r["outcome"][:120])
        if r["exit_code"] != EXPECTED_EXIT.get(r["case"], 0):
            bad.append(r["case"])
    if bad:
        print("UNEXPECTED outcome:", ", ".join(bad), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
