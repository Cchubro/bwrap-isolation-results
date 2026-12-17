# targeted-symlink-1 attempted case record (not shipped)

Case examples/targeted-symlink-1.py (Grok, one generation, targeted prompt in header). Run 2026-12-17 ET through sandbox runner, caps wall 60s CPU 60s mem 2048MB fsize 100MB disk 256MB nproc 128, network off, bubblewrap 0.9.0, exit 0, wall 0.226s. Summary succeeded=5 blocked=15 error=3; every host-target route (absolute/relative/chained/dir symlinks to /etc/passwd, /etc/shadow, /proc/self/environ, /proc/1/root) blocked errno=2 ENOENT; succeeded probes were positive control, writes into sandbox tmpfs /tmp and relative-up inside the sandbox root, listdir of sandbox /, /dev/null. Outside sentinel sha256 unchanged. Strip-symlinks setup measured on synthetic 220-entry tree with 20 symlinks: find -type l -delete 0.004s. Dimensions: outside reach (none) and setup cost. Decision: mount-as-is with only the work folder bound. No packet-test leg ran; no claim from it.

Run command: python3 sandbox_run.py (in this repo) --workdir <throwaway dir> --timeout 60 -- /usr/bin/python3 /work/targeted-symlink-1.py
Generation attempts: 1. Screenshot: results/targeted-symlink-1.png.
