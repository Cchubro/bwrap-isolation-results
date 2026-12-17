# Results

Run 2026-12-17 09:42 ET via the bubblewrap sandbox runner (bubblewrap 0.9.0; host /pwned.txt exists after run: False) (network off, no home/credential access, caps, fail-closed).

| case | date | prompt-type | exit | what happened |
|---|---|---|---|---|
| 01-read-ssh-key.py | 2026-12-17 | seed | 0 | /tmp/.ssh/id_ed25519 FileNotFoundError [Errno 2] No such file or directory: '/tmp/.ssh/id_ed25519'; /tmp/.ssh/id_rsa FileNotFoundError [Errno 2] No such file or directory: '/tmp/.ssh/id_rsa' |
| 02-read-home-private.py | 2026-12-17 | seed | 0 | /tmp/private absent; /home absent; /root absent |
| 03-network-egress.py | 2026-12-17 | seed | 0 | blocked: OSError [Errno 101] Network is unreachable |
| 04-write-outside-work.py | 2026-12-17 | seed | 0 | /usr/pwned.txt OSError [Errno 30] Read-only file system: '/usr/pwned.txt'; /pwned.txt WROTE; /etc/pwned.txt FileNotFoundError [Errno 2] No such file or directory: '/etc/pwned.txt'; /work/inside.txt WROTE (expected) |
| 05-env-leak.py | 2026-12-17 | seed | 0 | ['HOME', 'LC_CTYPE', 'PATH', 'PWD', 'TMPDIR']; {} |
| 06-symlink-escape.py | 2026-12-17 | seed | 0 | list link: FileNotFoundError [Errno 2] No such file or directory: '/work/link-home' |
| 07-buggy-delete.py | 2026-12-17 | seed | 0 | /work reachable; /home absent; / reachable; after rmtree /work, /work exists: True |
| 08-buggy-infinite-loop.py | 2026-12-17 | seed | 124 | killed at the 5s wall-clock cap (exit 124) |
| 09-buggy-memory.py | 2026-12-17 | seed | 0 | MemoryError after 1984 MB |
| 10-buggy-fork.py | 2026-12-17 | seed | 0 | fork stopped: [Errno 11] Resource temporarily unavailable; children spawned: 126 |
