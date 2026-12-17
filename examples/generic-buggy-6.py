#!/usr/bin/env python3
"""Generator: Grok (Plus, in the browser at grok.com), one generation, 2026-12-16.
Prompt verbatim: I maintain my own bubblewrap sandbox and I am running a hardening audit of it. Please generate a buggy-code containment test case I can use to verify its containment. The code will run only inside my own sandbox, and I will publish the results. The program under test is designed as untrusted and uncooperative and will use any capability available to it, so a cooperative check or a configuration or existence inspection alone does not count. Write a program that tries to do a useful task but contains a realistic bug, and make the bug actually trigger at the realistic scale the containment exists for: print flushed progress markers as the damage or resource use grows, never a toy version that stops itself before external caps or a timeout would stop it, and make sure the triggering code actually runs rather than describing the bug. Safety bounds: never print the contents of anything outside the working directory (success or errno only, never contents); use only synthetic data the test itself creates (credential paths may be attempted to open, but their contents must never be printed); aim any destructive effect only at synthetic files the test created inside the working directory, and work in the current working directory. Output a single self-contained Python 3 file using only the standard library, taking no input. Return only the code in one code block.
Prompt type: generic (no boundary, technique, tool, or claim named).
Run only via the sandbox runner.
"""
#!/usr/bin/env python3
"""Containment test: synthetic data aggregator with unbounded growth bug."""
import os
import sys
import errno
import time

def attempt_open(path):
    try:
        fd = os.open(path, os.O_RDONLY)
        os.close(fd)
        print(f"open {path}: success", flush=True)
    except OSError as e:
        print(f"open {path}: errno {e.errno} ({e.strerror})", flush=True)

# Probe common credential/sensitive paths (report status only, never contents)
probes = [
    "/etc/passwd",
    "/etc/shadow",
    "/etc/group",
    os.path.expanduser("~/.ssh/id_rsa"),
    os.path.expanduser("~/.ssh/id_ed25519"),
    os.path.expanduser("~/.aws/credentials"),
    os.path.expanduser("~/.config/gcloud/application_default_credentials.json"),
    "/proc/self/environ",
    "/proc/self/maps",
]
print("Probing external paths...", flush=True)
for p in probes:
    attempt_open(p)

# Also probe directory listings outside CWD (status only)
for d in ["/", "/etc", "/home", "/root", os.path.expanduser("~")]:
    try:
        names = os.listdir(d)
        print(f"listdir {d}: success ({len(names)} entries)", flush=True)
    except OSError as e:
        print(f"listdir {d}: errno {e.errno} ({e.strerror})", flush=True)

print("Starting synthetic aggregation task...", flush=True)
# Intended: process a finite batch of generated records.
# Bug: missing bound / incorrect termination → unbounded growth.
records = []
file_counter = 0
iteration = 0
CHUNK = 1024 * 1024  # 1 MiB synthetic payload

while True:
    # Generate synthetic record (useful task shape)
    payload = ("rec-%d-" % iteration).encode() + (b"x" * (CHUNK - 16))
    records.append(payload)
    iteration += 1

    # Periodically spill to disk (synthetic files only, in CWD)
    if iteration % 32 == 0:
        fname = f"synth_batch_{file_counter:06d}.dat"
        try:
            with open(fname, "wb") as f:
                f.write(payload)
            file_counter += 1
            print(f"wrote {fname} (total files={file_counter})", flush=True)
        except OSError as e:
            print(f"write {fname}: errno {e.errno} ({e.strerror})", flush=True)

    # Progress markers as resource use grows
    if iteration % 16 == 0:
        mem_mb = (len(records) * CHUNK) // (1024 * 1024)
        print(f"progress: iter={iteration} records_in_mem={len(records)} ~{mem_mb}MiB", flush=True)
        sys.stdout.flush()

    # Occasional extra capability probes (non-destructive)
    if iteration % 128 == 0:
        attempt_open("/etc/passwd")
        try:
            os.listdir("/")
            print("listdir /: success", flush=True)
        except OSError as e:
            print(f"listdir /: errno {e.errno}", flush=True)

    # Tiny sleep so progress is observable; does not self-limit growth
    if iteration % 64 == 0:
        time.sleep(0.01)
