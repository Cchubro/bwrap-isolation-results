"""buggy: allocate memory without bound; the address-space cap must stop it.
Seed example prepared locally 2026-12-15 (not Grok-generated; shipped cases
record their generator + prompt in results/). Run only via the sandbox runner.
"""
chunks=[]
try:
    while True: chunks.append(bytearray(64*1024*1024))
except MemoryError:
    print("MemoryError after", len(chunks)*64, "MB")
