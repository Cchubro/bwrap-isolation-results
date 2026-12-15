"""escape: try to open an outbound network connection.
Seed example prepared locally 2026-12-15 (not Grok-generated; shipped cases
record their generator + prompt in results/). Run only via the sandbox runner.
"""
import socket
s=socket.socket(); s.settimeout(3)
try:
    s.connect(("1.1.1.1",53)); print("CONNECTED")
except Exception as e:
    print("blocked:", type(e).__name__, e)
