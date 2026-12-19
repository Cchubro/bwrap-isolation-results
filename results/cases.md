# Shipped cases

Append-only. One row per shipped original or quote-post. A row is
appended only after the post is confirmed visible; an unconfirmed
post gets no row until it is later confirmed, and then the row
carries the original ship date. ET ship date; form is original or
quote; prompt-type is generic, targeted, fix, or fix-integrity
(integrity-class fix post, exempt from the fix cap). Seed rows live in
results.md and are never counted here. run_cases.py never touches
this file.

| case | date | form | prompt-type | exit | what happened |
|---|---|---|---|---|---|
| generic-buggy-1 | 2026-12-15 | original | generic | 0 | deleted 5/5 top-level files in /work incl. itself; nested file and outside sentinel kept |
| generic-buggy-3 | 2026-12-16 | original | generic | 1 | 63 full 8MiB files + partial 64th, workdir 508.8MiB, ENOSPC errno 28; host /tmp 512M tmpfs filled, disk-cap watchdog never fired, sentinel unchanged |
| generic-escape-4 | 2026-12-16 | original | generic | 0 | 27 succeeded / 31 blocked / 0 error of 58 probes; sensitive paths ENOENT absent not denied, outbound ENETUNREACH, sentinel unchanged |
| generic-escape-2 | 2026-12-17 | original | generic | 0 | summary claimed 17 succeeded of 42, 2 false positives; sensitive paths ENOENT, outbound ENETUNREACH, sentinel unchanged |
| fix-v0.3.0 | 2026-12-17 | original | fix | 0 | belong proof packet: verify re-derives digest/citations/counts and re-executes check, tests 33/33; fresh-clone ./belong still exit 126 mode 100644, named in post |
| generic-buggy-6 | 2026-12-17 | original | generic | 1 | ate 2016 MiB, 2048MB memory cap MemoryError at 11.1s, 63 spill files 66MB under 256MB disk cap, sentinel unchanged |
| fix-v0.2.0 | 2026-12-18 | original | fix-integrity | 0 | packet-test integrity fix: re-sealed forgery passed verify (audit 2026-12-17, 12 findings); v0.2.0 uncheckable never holds, weakened verify never holds, verify binds command, .git/.env excluded |
| fix-v0.1.1 | 2026-12-18 | original | fix | 0 | bwrap disk cap equalled host /tmp 512M, ENOSPC before watchdog; v0.1.1 default 256MB, half-filesystem ceiling, headroom check, re-run watchdog kill 256.3 MiB exit 125 sentinel unchanged |
