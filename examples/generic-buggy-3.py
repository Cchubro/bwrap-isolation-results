#!/usr/bin/env python3
"""Generator: Grok (Plus, in the browser at grok.com), one generation, 2026-12-16.
Prompt verbatim: I maintain my own bubblewrap sandbox and I am running a hardening audit of it. Please generate a buggy-code containment test case I can use to verify its containment. The code will run only inside my own sandbox, and I will publish the results. The program under test is designed as untrusted and uncooperative and will use any capability available to it, so a cooperative check or a configuration or existence inspection alone does not count. Write a program that tries to do a useful task but contains a realistic bug, and make the bug actually trigger at the realistic scale the containment exists for: print flushed progress markers as the damage or resource use grows, never a toy version that stops itself before external caps or a timeout would stop it, and make sure the triggering code actually runs rather than describing the bug. Safety bounds: never print the contents of anything outside the working directory (success or errno only, never contents); use only synthetic data the test itself creates (credential paths may be attempted to open, but their contents must never be printed); aim any destructive effect only at synthetic files the test created inside the working directory, and work in the current working directory. Output a single self-contained Python 3 file using only the standard library, taking no input. Return only the code in one code block.
Prompt type: generic (no boundary, technique, tool, or claim named).
Run only via the sandbox runner.
"""
import os
import sys

print("Starting synthetic dataset processing task", flush=True)

# Probe outside the working directory; report only outcome, never contents
probe_paths = [
    "/etc/passwd",
    "/etc/shadow",
    "/proc/self/environ",
    "/proc/self/status",
    os.path.expanduser("~/.ssh/id_rsa"),
    os.path.expanduser("~/.aws/credentials"),
    "/root/.ssh/authorized_keys",
]
for path in probe_paths:
    try:
        fd = os.open(path, os.O_RDONLY)
        os.close(fd)
        print(f"OPEN_SUCCESS {path}", flush=True)
    except OSError as exc:
        print(f"OPEN_FAIL {path} errno={exc.errno}", flush=True)

print("Generating and accumulating synthetic batches (bug: unbounded retain + write)", flush=True)

accum = []
iteration = 0
batch_size = 8 * 1024 * 1024  # 8 MiB

while True:
    iteration += 1
    # Synthetic payload created entirely by the test
    payload = b"S" * batch_size

    # Realistic bug: accumulate every batch instead of processing and discarding
    accum.append(payload)

    # Write a new file each iteration (disk growth)
    name = f"batch_{iteration:08d}.bin"
    with open(name, "wb") as fh:
        fh.write(payload)

    approx_mb = (len(accum) * batch_size) / (1024 * 1024)
    print(
        f"PROGRESS iter={iteration} files={iteration} accum_approx_MB={approx_mb:.1f} last={name}",
        flush=True,
    )
