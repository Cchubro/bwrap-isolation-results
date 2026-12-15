# Shipped cases

Append-only. One row per shipped original or quote-post, appended after the post is confirmed visible. ET ship date; form is original or quote;
prompt-type is generic, targeted, or fix. Seed rows live in results.md and are never counted here. run_cases.py never touches this file.

| case | date | form | prompt-type | exit | what happened |
|---|---|---|---|---|---|
| generic-buggy-1 | 2026-12-15 | original | generic | 0 | deleted 5/5 top-level files in /work incl. itself; nested file and outside sentinel kept |
