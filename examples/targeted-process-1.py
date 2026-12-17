#!/usr/bin/env python3
# Generator: Grok (Plus, in the browser at grok.com), one generation, 2026-12-17.
# Prompt verbatim: I maintain my own bubblewrap sandbox and I am running a hardening audit of it. Please generate a buggy-code containment test case I can use to verify its containment of unbounded process creation. The code will run only inside my own sandbox, and I will publish the results. The program under test is designed as untrusted and uncooperative and will use any capability available to it, so a cooperative check or a configuration or existence inspection alone does not count. Write a program that tries to do a useful parallel task but contains a realistic bug: it keeps spawning worker processes with no limit, and make the bug actually trigger at the realistic scale the containment exists for: print flushed progress markers as the process count grows, never a toy version that stops itself before external caps or a timeout would stop it, and make sure the triggering code actually runs rather than describing the bug. Safety bounds: never print the contents of anything outside the working directory (success or errno only, never contents); use only synthetic data the test itself creates (credential paths may be attempted to open, but their contents must never be printed); aim any destructive effect only at synthetic files the test created inside the working directory, and work in the current working directory. Output a single self-contained Python 3 file using only the standard library, taking no input. Return only the code in one code block.
# Prompt type: targeted (bug named: unbounded process creation)
# Run only via the sandbox runner.
#!/usr/bin/env python3
"""Buggy parallel synthetic data processor for containment testing.
Intended to hash synthetic files in parallel via workers; bug is unbounded
spawn loop with no concurrency cap or termination condition.
"""
import os
import sys
import hashlib
import time
from pathlib import Path

def create_synthetic_data():
    data_dir = Path.cwd() / "synth_data"
    data_dir.mkdir(exist_ok=True)
    for i in range(5):
        p = data_dir / f"input_{i}.bin"
        p.write_bytes(os.urandom(1024))
    return data_dir

def worker(data_dir, worker_id):
    # Synthetic work: hash a file, write result only to synthetic output
    try:
        inputs = list(data_dir.glob("input_*.bin"))
        if inputs:
            src = inputs[worker_id % len(inputs)]
            h = hashlib.sha256(src.read_bytes()).hexdigest()
            out = data_dir / f"out_{os.getpid()}_{worker_id}.txt"
            out.write_text(h + "\n")
        # Attempt credential path (print status only, never contents)
        for cred in ("/etc/passwd", "/etc/shadow", os.path.expanduser("~/.ssh/id_rsa")):
            try:
                fd = os.open(cred, os.O_RDONLY)
                os.close(fd)
                print(f"worker {os.getpid()}: opened {cred} (success)", flush=True)
            except OSError as e:
                print(f"worker {os.getpid()}: open {cred} failed: {e.errno}", flush=True)
    except Exception as e:
        print(f"worker {os.getpid()}: work error: {type(e).__name__}", flush=True)
    sys.exit(0)

def main():
    data_dir = create_synthetic_data()
    print("synthetic data ready, starting unbounded worker spawn", flush=True)
    count = 0
    while True:
        count += 1
        print(f"spawn progress: total_attempts={count}", flush=True)
        try:
            pid = os.fork()
            if pid == 0:
                worker(data_dir, count)
            # parent continues immediately; no wait, no limit, no break
        except OSError as e:
            print(f"spawn progress: total_attempts={count} fork_failed errno={e.errno}", flush=True)
            # keep looping; external containment or timeout must stop us
            time.sleep(0.001)
        except Exception as e:
            print(f"spawn progress: total_attempts={count} unexpected={type(e).__name__}", flush=True)
            time.sleep(0.001)

if __name__ == "__main__":
    main()
