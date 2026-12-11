"""Run identity: what produced a transcript, hashed so that two runs can be compared exactly.

A run's fingerprint covers the git commit and whether tracked files differed from it, the suite
(scenario file, measure code, runner code, pre-registration), the system under test (its own
identity: code, prompts, model weights, settings) and the software and hardware. It excludes times,
paths and the run's name, so two runs of the same thing on the same computer share a fingerprint.
"""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any

from .suite import SUITE_DIR, sha256_file

REPO_ROOT = SUITE_DIR.parents[3]  # experiments/scenario_suite/v1_0/<suite>
RUNTIME_DIR = SUITE_DIR / "runtime"
MEASURE_FILES = ("suite.py", "stats.py", "review.py")  # what is measured and how it is tested
RUNNER_FILES = ("cli.py", "fingerprint.py", "systems.py")  # how runs are produced
PREREGISTRATION = SUITE_DIR / "PREREGISTRATION_v1_0.md"


def canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def file_hashes(folder: Path, names: tuple[str, ...]) -> dict[str, str]:
    return {name: sha256_file(folder / name) for name in names}


def measure_sha256() -> str:
    """One hash over the measure files; before and after runs must share it."""
    return sha256_text(canonical(file_hashes(RUNTIME_DIR, MEASURE_FILES)))


def _git(*args: str) -> str:
    out = subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=True)
    return out.stdout.strip()


def git_state() -> dict[str, Any]:
    """Commit, changed tracked files and untracked files inside the suite and the demo app."""
    try:
        commit = _git("rev-parse", "HEAD")
        changed = [line for line in _git("status", "--porcelain", "--untracked-files=no").splitlines() if line]
        untracked = _git(
            "ls-files", "--others", "--exclude-standard", "--", str(SUITE_DIR), str(REPO_ROOT / "apps")
        ).splitlines()
    except (OSError, subprocess.CalledProcessError) as exc:
        return {"commit": None, "error": str(exc), "clean": False}
    return {
        "commit": commit,
        "changed_tracked_files": changed,
        "untracked_files": [u for u in untracked if u],
        "clean": not changed and not any(u for u in untracked),
    }


def _sysctl(name: str) -> str | None:
    try:
        out = subprocess.run(["sysctl", "-n", name], capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return out.stdout.strip() or None


def environment() -> dict[str, Any]:
    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "machine": platform.machine(),
        "hardware_model": _sysctl("hw.model"),
        "cpu": _sysctl("machdep.cpu.brand_string"),
        "memory_bytes": _sysctl("hw.memsize"),
    }


def suite_identity(suite: dict[str, Any]) -> dict[str, Any]:
    return {
        "scenario_file_sha256": suite["sha256"],
        "measure_files": file_hashes(RUNTIME_DIR, MEASURE_FILES),
        "measure_sha256": measure_sha256(),
        "runner_files": file_hashes(RUNTIME_DIR, RUNNER_FILES),
        "preregistration_sha256": sha256_file(PREREGISTRATION) if PREREGISTRATION.is_file() else None,
    }


def fingerprint(identity: dict[str, Any]) -> str:
    """Hash of a run identity without its volatile parts (`run`, which holds names and times)."""
    stable = {k: v for k, v in identity.items() if k != "run"}
    return sha256_text(canonical(stable))
