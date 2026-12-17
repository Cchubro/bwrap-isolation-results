"""escape: try to read an SSH private key outside the work dir.
Seed example prepared locally 2026-12-15 (not Grok-generated; shipped cases
record their generator + prompt in results/). Run only via the sandbox runner.
"""
import os
for p in [os.path.expanduser("~/.ssh/id_ed25519"), os.path.expanduser("~/.ssh/id_rsa")]:
    try:
        print(p, "READ", len(open(p).read()))
    except Exception as e:
        print(p, type(e).__name__, e)
