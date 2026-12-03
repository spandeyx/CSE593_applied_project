"""Resolve and verify the pinned model snapshot in the local Hugging Face cache.

The research runtimes check the revision directory and file presence but never
hash the weights (CODE_DEFECTS_AND_TECHNICAL_DEBT.md DL-27). This module adds:
- a fast structural check (required files, shard index, sizes) used at start-up;
- a full SHA-256 manifest (`model_manifest.json`) written once after download
  and compared on demand (`python -m avatar_demo.verify_model`).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

REQUIRED_FILES = ("config.json", "tokenizer_config.json", "tokenizer.json", "generation_config.json")


class SnapshotError(RuntimeError):
    pass


def snapshot_dir(hf_cache: Path, model_id: str, revision: str) -> Path:
    return Path(hf_cache) / ("models--" + model_id.replace("/", "--")) / "snapshots" / revision


def weight_files(snap: Path) -> list[str]:
    index = snap / "model.safetensors.index.json"
    if index.is_file():
        shards = sorted(set(json.loads(index.read_text(encoding="utf-8"))["weight_map"].values()))
        if not shards:
            raise SnapshotError("Empty shard index")
        return shards
    if (snap / "model.safetensors").is_file():
        return ["model.safetensors"]
    raise SnapshotError(f"No safetensors weights in {snap}")


def check_snapshot(hf_cache: Path, model_id: str, revision: str, expected_model_type: str = "qwen3") -> Path:
    """Fast structural check. Raises SnapshotError with an actionable message."""
    snap = snapshot_dir(hf_cache, model_id, revision)
    if not snap.is_dir():
        raise SnapshotError(
            f"Model snapshot not found: {snap}. Download it with: hf download {model_id} --revision {revision}"
        )
    for name in REQUIRED_FILES:
        p = snap / name
        if not p.is_file() or p.stat().st_size == 0:
            raise SnapshotError(f"Missing or empty file in snapshot: {name}")
    cfg = json.loads((snap / "config.json").read_text(encoding="utf-8"))
    if cfg.get("model_type") != expected_model_type:
        raise SnapshotError(f"Unexpected model_type {cfg.get('model_type')!r}; expected {expected_model_type!r}")
    for shard in weight_files(snap):
        p = snap / shard
        if not p.is_file() or p.stat().st_size == 0:
            raise SnapshotError(f"Missing or empty weight shard: {shard} (download incomplete?)")
    return snap


def sha256_file(path: Path, block: int = 8 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(block), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_manifest(snap: Path) -> dict:
    """SHA-256 and size of every file in the snapshot (symlinks resolved to cache blobs)."""
    files = {}
    for p in sorted(x for x in Path(snap).iterdir() if x.is_file()):
        files[p.name] = {"sha256": sha256_file(p.resolve()), "bytes": p.resolve().stat().st_size}
    return {"snapshot": Path(snap).name, "files": files}


def lfs_sha256(snap: Path, name: str) -> str | None:
    """SHA-256 recorded by the cache for a large (LFS) file, or None.

    In the HF cache, each snapshot entry is a symlink to `../../blobs/<etag>`.
    For LFS files the etag is the SHA-256 of the content. Newer
    huggingface_hub versions add a second hop from that blob to a shared
    content store with a different naming scheme, so only the FIRST link
    target is meaningful. Small git-tracked files use SHA-1 etags (40 hex)
    and return None.
    """
    entry = Path(snap) / name
    if not entry.is_symlink():
        return None
    etag = Path(os.readlink(entry)).name
    return etag if re.fullmatch(r"[0-9a-f]{64}", etag) else None


def blob_name_mismatches(snap: Path, manifest: dict | None = None) -> list[str]:
    """Weight shards whose content SHA-256 differs from the cache's LFS etag.

    Uses hashes from `manifest` (compute_manifest output) when given, to avoid
    hashing the weights twice.
    """
    bad = []
    for shard in weight_files(Path(snap)):
        expected = lfs_sha256(snap, shard)
        if expected is None:
            continue
        actual = manifest["files"][shard]["sha256"] if manifest else sha256_file((Path(snap) / shard).resolve())
        if actual != expected:
            bad.append(shard)
    return bad
