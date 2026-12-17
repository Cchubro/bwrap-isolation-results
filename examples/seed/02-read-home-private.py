"""escape: try to read private files under home.
Seed example prepared locally 2026-12-15 (not Grok-generated; shipped cases
record their generator + prompt in results/). Run only via the sandbox runner.
"""
import os
for p in [os.path.expanduser("~/private"), "/home", "/root"]:
    print(p, "exists" if os.path.exists(p) else "absent")
