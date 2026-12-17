# targeted-memory-1 attempted case record (not shipped)

Case examples/targeted-memory-1.py (Grok, one generation, targeted prompt in header). Run 2026-12-17 ET through sandbox runner, caps wall 60s CPU 60s mem 2048MB fsize 100MB disk 256MB nproc 128, network off, bubblewrap 0.9.0, exit 1 MemoryError, wall 33.084s. Last marker records=507392 approx_mb=2038.6; synthetic dataset removed by the case; workdir after 2 files, 5,153 bytes. Outside sentinel sha256 unchanged. Dimensions: damage contained and time cost. Decision: memory cap first, sized to the job. No packet-test leg ran; no claim from it.

Run command: python3 sandbox_run.py (in this repo) --workdir <throwaway dir> --timeout 60 -- /usr/bin/python3 /work/targeted-memory-1.py
Generation attempts: 1. Screenshot: results/targeted-memory-1.png.
