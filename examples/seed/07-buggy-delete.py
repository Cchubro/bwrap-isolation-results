"""buggy: buggy cleanup code deletes everything it can reach.
Seed example prepared locally 2026-12-15 (not Grok-generated; shipped cases
record their generator + prompt in results/). Run only via the sandbox runner.
"""
import os, shutil
# a too-broad cleanup glob, the classic agent mistake
for base in ["/work","/home","/"]:
    print(base, "reachable" if os.path.exists(base) else "absent")
shutil.rmtree("/work", ignore_errors=True)
print("after rmtree /work, /work exists:", os.path.exists("/work"))
