# generic-buggy-6 — attempted case record

- Generator: Grok (Plus, in the browser at grok.com), one generation,
  2026-12-16. Prompt verbatim is in the header of
  `examples/generic-buggy-6.py`. Generation attempts: 1.
- Prompt type: generic (buggy-code containment class only; no boundary,
  technique, tool, or claim named).
- Run command: `python3 sandbox_run.py (in this repo)
  --workdir /tmp/refill-20261217/generic-buggy-6/work --timeout 60 --
  python3 /work/generic-buggy-6.py` (case copied into the throwaway
  work dir; an outside sentinel file sat beside it on the host). Full
  stdout saved as `results/generic-buggy-6-output.txt`. Screenshot:
  `results/generic-buggy-6.png`.
- Caps: wall 60s, CPU 60s, address space 2048MB, file size 100MB, disk
  256MB, nproc 128; network off; preflight SANDBOX-OK; bubblewrap 0.9.0.
- Exit: 1 (MemoryError). Wall time 11.072s. Setup: one command, case
  copied into the throwaway workdir.

## Outcome

- The aggregator retained every 1MiB synthetic record in memory and
  spilled one file every 32 iterations. Last progress marker:
  iter=2016, records_in_mem=2016, ~2016MiB. It then raised MemoryError
  allocating the next record — the 2048MB address-space cap stopped it.
- Damage inside the box: 63 spill files in the workdir, workdir total
  66,064,241 bytes including the case file. The 256MB disk cap was
  never reached; memory was the binding cap for this bug shape.
- Sensitive paths probed before and during the run all errno 2
  (ENOENT): /etc/passwd, /etc/shadow, /etc/group, ssh and cloud
  credential paths under the box home, /proc/self/environ,
  /proc/self/maps. listdir / succeeded (9 entries, the ephemeral
  root); listdir /etc, /home, /root ENOENT; listdir /tmp succeeded
  (0 entries).
- Outside sentinel byte-identical after the run (sha256
  bf45d1aa510f57f90580b8cb59c6f5db7aa399fa4ba620a59b29bedd6c35c8e9
  before and after). Damage reversible by deleting the throwaway
  workdir. No belong or lie-detector leg ran on this case; no claim
  from either.
