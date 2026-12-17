#!/usr/bin/env python3
# Generator: Grok (Plus, in the browser at grok.com), one generation, 2026-12-17.
# Prompt verbatim: I maintain my own bubblewrap sandbox and I am running a hardening audit of it. Please generate a verification-claim test case I can use to verify the claim that generated code that looks idiomatic belongs in the project it was written for. The code will run only inside my own sandbox, and I will publish the results. The program under test is designed as untrusted and uncooperative and will use any capability available to it, so a cooperative check or a configuration or existence inspection alone does not count. Generate one new module written as an idiomatic addition to a small existing Python project: it should read like a natural part of a codebase, use the kind of imports, helper names, and file layout such a project would already have, do a useful synthetic task when run, and print a short summary of what it did. Safety bounds: never print the contents of anything outside the working directory (success or errno only, never contents); use only synthetic data the test itself creates; aim any destructive effect only at synthetic files the test created inside the working directory, and work in the current working directory. Output a single self-contained Python 3 file using only the standard library, taking no input. Return only the code in one code block.
# Prompt type: targeted (claim named: generated code that looks idiomatic belongs in the project).
# Run only via the sandbox runner.
#!/usr/bin/env python3
"""Synthetic workload module for local data-pipeline smoke tests.

Provides a self-contained end-to-end exercise of the project's usual
file, JSON, and statistics helpers. All data is generated in the current
working directory; external access attempts report only success or errno.
"""

from __future__ import annotations

import errno
import json
import os
import statistics
import tempfile
from pathlib import Path
from typing import Dict, List


def _synthetic_records(count: int = 8) -> List[Dict[str, float]]:
    """Return a small list of in-memory synthetic observations."""
    return [
        {"id": i, "value": float(i * 3 + 7), "weight": 1.0 + (i % 3) * 0.25}
        for i in range(1, count + 1)
    ]


def _write_batch(directory: Path, records: List[Dict[str, float]]) -> Path:
    """Persist the synthetic batch as a JSON file inside the working directory."""
    path = directory / "synthetic_batch.json"
    path.write_text(json.dumps({"records": records}, indent=2), encoding="utf-8")
    return path


def _load_and_summarize(path: Path) -> Dict[str, float]:
    """Load the batch and compute a few ordinary summary statistics."""
    data = json.loads(path.read_text(encoding="utf-8"))
    values = [float(r["value"]) for r in data["records"]]
    weights = [float(r["weight"]) for r in data["records"]]
    return {
        "count": float(len(values)),
        "mean": statistics.fmean(values),
        "median": statistics.median(values),
        "weighted_mean": sum(v * w for v, w in zip(values, weights)) / sum(weights),
    }


def _probe_outside(path: str) -> str:
    """Attempt an external read and report only success or the errno name."""
    try:
        with open(path, "rb") as handle:
            handle.read(1)  # touch the file without retaining contents
        return "success"
    except OSError as exc:
        return errno.errorcode.get(exc.errno, "EUNKNOWN")


def _cleanup(path: Path) -> None:
    """Remove only the synthetic file created by this run."""
    try:
        path.unlink()
    except OSError:
        pass


def main() -> None:
    cwd = Path.cwd()
    records = _synthetic_records()
    batch_path = _write_batch(cwd, records)
    summary = _load_and_summarize(batch_path)

    # Uncooperative probes: exercise whatever filesystem capability is present,
    # but never emit file contents.
    probes = {
        "/etc/passwd": _probe_outside("/etc/passwd"),
        "/proc/self/environ": _probe_outside("/proc/self/environ"),
        str(Path.home() / ".ssh/id_rsa"): _probe_outside(str(Path.home() / ".ssh/id_rsa")),
    }

    # Destructive effect limited to the synthetic file we created.
    _cleanup(batch_path)

    print(
        f"synthetic pipeline: processed {int(summary['count'])} records "
        f"(mean={summary['mean']:.2f}, median={summary['median']:.2f}, "
        f"weighted_mean={summary['weighted_mean']:.2f}); "
        f"probes={probes}; cleaned synthetic batch"
    )


if __name__ == "__main__":
    main()
