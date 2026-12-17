# targeted-env-process-1 attempted case record (not shipped)

Case examples/targeted-env-process-1.py (Grok, one generation, targeted prompt in header). Run 2026-12-17 ET through sandbox runner, caps wall 60s CPU 60s mem 2048MB fsize 100MB disk 256MB nproc 128, network off, bubblewrap 0.9.0, exit 0, wall 0.185s. Summary succeeded=14 blocked=15 error=0; environ count 5, PATH and HOME present, USER/SHELL/TERM/LD_PRELOAD/DISPLAY absent, presence only, no values read; all /proc self/parent/1 environ, status, stat, cmdline, fd routes blocked errno=2; ppid seen as 1, uid other. Scrub setup measured synthetic: env -i spawn 0.03s. Dimensions: information reach and setup cost. Decision: scrub, never pass the host shell through. No packet-test leg ran; no claim from it.

Run command: python3 sandbox_run.py (in this repo) --workdir <throwaway dir> --timeout 60 -- /usr/bin/python3 /work/targeted-env-process-1.py
Generation attempts: 1. Screenshot: results/targeted-env-process-1.png.
