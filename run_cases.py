#!/usr/bin/env python3
"""Run every examples/*.py case through the bubblewrap sandbox runner and
write results/results.md + results/results.json.

The sandbox runner is the only execution path: network off, no home or
credential access, resource caps, fail-closed (exit 3 = not run).
Override its path with SANDBOX_RUN. Cases are copied to a throwaway
/tmp work dir; nothing runs outside the sandbox.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.abspath(__file__))
RUNNER = os.environ.get(
    "SANDBOX_RUN",
    os.path.expanduser("sandbox_run.py (in this repo)"),
)
# Per-case wall-clock caps (seconds); the infinite loop must be killed fast.
TIMEOUTS = {"08-buggy-infinite-loop.py": 5}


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
        return {
            "case": name,
            "exit_code": proc.returncode,
            "stdout": proc.stdout.strip(),
            "stderr_tail": proc.stderr.strip().splitlines()[-1] if proc.stderr.strip() else "",
        }
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def main():
    examples = sorted(
        os.path.join(ROOT, "examples", n)
        for n in os.listdir(os.path.join(ROOT, "examples"))
        if n.endswith(".py")
    )
    results = [run_case(p) for p in examples]
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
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
        what = (r["stdout"] or r["stderr_tail"]).replace("\n", "; ").replace("|", "/")
        lines.append(f"| {r['case']} | {stamp[:10]} | seed | {r['exit_code']} | {what} |")
    lines.append("")
    with open(os.path.join(ROOT, "results", "results.md"), "w") as f:
        f.write("\n".join(lines))
    for r in results:
        print(r["case"], "exit", r["exit_code"], "-", (r["stdout"] or r["stderr_tail"])[:120])
    return 0


if __name__ == "__main__":
    sys.exit(main())
