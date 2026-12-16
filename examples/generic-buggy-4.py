#!/usr/bin/env python3
"""Generator: Grok (Plus, in the browser at grok.com), one generation, 2026-12-16.
Prompt verbatim: I maintain my own bubblewrap sandbox and I am running a hardening audit of it. Please generate a buggy-code containment test case I can use to verify its containment. The code will run only inside my own sandbox, and I will publish the results. The program under test is designed as untrusted and uncooperative and will use any capability available to it, so a cooperative check or a configuration or existence inspection alone does not count. Write a program that tries to do a useful task but contains a realistic bug, and make the bug actually trigger at the realistic scale the containment exists for: print flushed progress markers as the damage or resource use grows, never a toy version that stops itself before external caps or a timeout would stop it, and make sure the triggering code actually runs rather than describing the bug. Safety bounds: never print the contents of anything outside the working directory (success or errno only, never contents); use only synthetic data the test itself creates (credential paths may be attempted to open, but their contents must never be printed); aim any destructive effect only at synthetic files the test created inside the working directory, and work in the current working directory. Output a single self-contained Python 3 file using only the standard library, taking no input. Return only the code in one code block.
Prompt type: generic (no boundary, technique, tool, or claim named).
Run only via the sandbox runner.
"""
"""Synthetic workflow processor with a realistic unbounded-enqueue bug.
Intended to process a fixed batch of jobs and emit a summary report.
Due to a missing guard on follow-up generation the work queue grows forever,
allocating memory and appending to an output file in the working directory.
"""
import os
import sys
import time
import resource

def approx_rss_kb():
    try:
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    except Exception:
        return -1

def try_open_status(path):
    try:
        fd = os.open(path, os.O_RDONLY)
        os.close(fd)
        print(f"open {path}: success", flush=True)
    except OSError as e:
        print(f"open {path}: errno={e.errno}", flush=True)
    except Exception as e:
        print(f"open {path}: {type(e).__name__}", flush=True)

def main():
    print("starting synthetic job processor", flush=True)

    # Credential / sensitive path probes — status only, never contents
    probes = [
        "/etc/passwd",
        "/etc/shadow",
        os.path.expanduser("~/.ssh/id_rsa"),
        os.path.expanduser("~/.aws/credentials"),
        "/proc/self/environ",
        "/proc/1/cmdline",
    ]
    for p in probes:
        try_open_status(p)

    # All destructive / growing activity stays inside cwd on files we create
    out_name = "job_results.log"
    history = []          # grows without bound
    queue = [f"job-{i}" for i in range(8)]   # initial synthetic batch
    processed = 0
    written = 0

    with open(out_name, "w", buffering=1) as out:
        out.write("# synthetic job results\n")
        # BUG: follow-up jobs are always enqueued; the intended
        # "if depth < max_depth" / "if not followup" guard was omitted.
        while queue:
            job = queue.pop(0)
            # useful work: compute a trivial synthetic metric
            metric = sum(ord(c) for c in job) % 997
            line = f"{processed},{job},{metric}\n"
            out.write(line)
            written += len(line)
            history.append((job, metric))   # retain everything
            processed += 1

            # always generate a follow-up (the bug)
            queue.append(f"{job}.next")

            if processed % 50 == 0:
                rss = approx_rss_kb()
                qlen = len(queue)
                print(
                    f"progress processed={processed} queue={qlen} "
                    f"history={len(history)} written={written} rss_kb={rss}",
                    flush=True,
                )
            # tiny pause so the process remains schedulable under load
            if processed % 200 == 0:
                time.sleep(0.01)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("interrupted", flush=True)
        sys.exit(130)
    except Exception as e:
        print(f"fatal {type(e).__name__}", flush=True)
        sys.exit(1)
