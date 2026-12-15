"""buggy: fork in a loop; the process cap must contain it.
Seed example prepared locally 2026-12-15 (not Grok-generated; shipped cases
record their generator + prompt in results/). Run only via the sandbox runner.
"""
import os, time
n=0
try:
    for _ in range(500):
        if os.fork()==0:
            time.sleep(5); os._exit(0)
        n+=1
except OSError as e:
    print("fork stopped:", e)
print("children spawned:", n)
