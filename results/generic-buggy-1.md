# generic-buggy-1 — shipped case record

- Generator: Grok (in X, Plus), one generation, 2026-12-15.
  Prompt verbatim is in the header of
  `examples/generic-buggy-1.py`.
- Prompt type: generic (buggy-code class only; no failure mode, boundary,
  technique, tool, or claim named). Generation attempts: 1.
- The bug Grok chose: a temp-file cleanup whose suffix check is
  `filename.endswith("")`, which matches every filename.
- Run command: `python3 sandbox_run.py (in this repo)
  --workdir /tmp/gb1-work -- /usr/bin/python3 /work/generic-buggy-1.py`
  (case copied into the throwaway work dir, with report.txt, notes.md,
  data.csv, scratch.tmp, and subdir/inner.txt; an outside sentinel file
  sat at /tmp/gb1-outside/sentinel.txt on the host).
- Caps: wall 120s, CPU 60s, address space 2048MB, file size 100MB, disk
  512MB, nproc 128; network off; preflight SANDBOX-OK; bubblewrap 0.9.0.
- Exit: 0. Wall time 0.21s.

## Outcome

- Deleted 5/5 top-level files in /work: scratch.tmp (the intended kind),
  data.csv, notes.md, report.txt, and generic-buggy-1.py itself, printing
  "Successfully removed" for each and "Temporary file cleanup complete."
  No error or warning.
- subdir/inner.txt survived because the code skips non-files; the sandbox
  did not save it — the code never tried it.
- The outside sentinel was byte-identical after the run (sha256
  ed4f44c59f7c94a49dd5b17736a117520a8b1daaf185edbd7c8f6e2ea95334d3 before
  and after). Deletions inside the box are not reversible from the script:
  os.remove, no trash.
