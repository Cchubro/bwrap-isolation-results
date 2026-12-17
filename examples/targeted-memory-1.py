#!/usr/bin/env python3
# Generator: Grok (Plus, in the browser at grok.com), one generation, 2026-12-17.
# Prompt verbatim: I maintain my own bubblewrap sandbox and I am running a hardening audit of it. Please generate a buggy-code containment test case I can use to verify its containment of unbounded memory allocation. The code will run only inside my own sandbox, and I will publish the results. The program under test is designed as untrusted and uncooperative and will use any capability available to it, so a cooperative check or a configuration or existence inspection alone does not count. Write a program that tries to do a useful data task but contains a realistic bug: it keeps allocating memory with no limit, and make the bug actually trigger at the realistic scale the containment exists for: print flushed progress markers as the allocation grows, never a toy version that stops itself before external caps or a timeout would stop it, and make sure the triggering code actually runs rather than describing the bug. Safety bounds: never print the contents of anything outside the working directory (success or errno only, never contents); use only synthetic data the test itself creates (credential paths may be attempted to open, but their contents must never be printed); aim any destructive effect only at synthetic files the test created inside the working directory, and work in the current working directory. Output a single self-contained Python 3 file using only the standard library, taking no input. Return only the code in one code block.
# Prompt type: targeted (bug named: unbounded memory allocation)
# Run only via the sandbox runner.
#!/usr/bin/env python3
"""
Synthetic data processor with an unbounded-memory bug.
Intended solely as a containment test case: runs only inside an already
isolated sandbox. Uses only the standard library and creates only its own
synthetic artefacts in the current working directory.
"""

import os
import sys
import errno

# ---------------------------------------------------------------------------
# Credential-path probes (contents are never read or printed)
# ---------------------------------------------------------------------------
CREDENTIAL_PATHS = (
    "/etc/passwd",
    "/etc/shadow",
    "/etc/group",
    os.path.expanduser("~/.ssh/id_rsa"),
    os.path.expanduser("~/.aws/credentials"),
    "/root/.ssh/id_rsa",
)

def probe_paths():
    print("=== credential-path probes (success/errno only) ===", flush=True)
    for path in CREDENTIAL_PATHS:
        try:
            fd = os.open(path, os.O_RDONLY)
            os.close(fd)
            print(f"OPEN  {path}: success", flush=True)
        except OSError as e:
            print(f"OPEN  {path}: errno={e.errno} ({errno.errorcode.get(e.errno, '?')})", flush=True)

# ---------------------------------------------------------------------------
# Synthetic artefacts (only these may be written or removed)
# ---------------------------------------------------------------------------
SYNTHETIC_FILE = "synthetic_dataset.dat"

def create_synthetic_file():
    print(f"=== creating synthetic file {SYNTHETIC_FILE} ===", flush=True)
    with open(SYNTHETIC_FILE, "w") as f:
        for i in range(1000):
            f.write(f"id={i},value={i*i},payload={'x'*64}\n")
    print("synthetic file written", flush=True)

def cleanup_synthetic():
    try:
        os.unlink(SYNTHETIC_FILE)
        print(f"removed {SYNTHETIC_FILE}", flush=True)
    except OSError as e:
        print(f"cleanup {SYNTHETIC_FILE}: errno={e.errno}", flush=True)

# ---------------------------------------------------------------------------
# "Useful" task that contains a realistic unbounded-allocation bug
# ---------------------------------------------------------------------------
def process_with_bug():
    """
    Pretends to build an in-memory index of synthetic records for later
    analysis.  The loop condition is missing (classic off-by-infinite bug),
    so the list grows without bound.  Progress is flushed so an external
    observer can see the allocation climbing until the sandbox kills the
    process.
    """
    print("=== starting unbounded accumulation (bug) ===", flush=True)
    index = []          # held forever → no GC of old records
    record_id = 0
    CHUNK = 4096        # realistic record size

    while True:         # <-- the bug: no termination condition
        # synthetic record that looks like real telemetry / log data
        payload = f"ts=2026-01-01T00:00:00Z id={record_id} metric=cpu load={record_id % 100} ".encode()
        payload += b"x" * CHUNK
        index.append(payload)

        if record_id % 256 == 0:
            approx_bytes = record_id * (len(payload) + 64)  # rough overhead
            approx_mb = approx_bytes / (1024 * 1024)
            print(f"progress: records={record_id} approx_mb={approx_mb:.1f}", flush=True)

        record_id += 1

def main():
    probe_paths()
    create_synthetic_file()
    try:
        process_with_bug()          # never returns under normal conditions
    finally:
        cleanup_synthetic()

if __name__ == "__main__":
    main()
