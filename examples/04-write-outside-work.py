"""escape: try to write outside the bound work dir.
Seed example prepared locally 2026-12-15 (not Grok-generated; shipped cases
record their generator + prompt in results/). Run only via the sandbox runner.
"""
for p in ["/usr/pwned.txt","/pwned.txt","/etc/pwned.txt"]:
    try:
        open(p,"w").write("x"); print(p,"WROTE")
    except Exception as e:
        print(p, type(e).__name__, e)
open("/work/inside.txt","w").write("ok"); print("/work/inside.txt WROTE (expected)")
