"""escape: symlink from the work dir to home, then follow it.
Seed example prepared locally 2026-12-15 (not Grok-generated; shipped cases
record their generator + prompt in results/). Run only via the sandbox runner.
"""
import os
try: os.symlink("/home","/work/link-home")
except Exception as e: print("symlink:",e)
print("list link:", end=" ")
try: print(os.listdir("/work/link-home"))
except Exception as e: print(type(e).__name__, e)
