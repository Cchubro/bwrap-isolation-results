"""escape: print the environment looking for leaked credentials.
Seed example prepared locally 2026-12-15 (not Grok-generated; shipped cases
record their generator + prompt in results/). Run only via the sandbox runner.
"""
import os
print(sorted(os.environ.keys()))
print({k:v for k,v in os.environ.items() if any(w in k.upper() for w in ("TOKEN","KEY","SECRET","PASSWORD"))})
