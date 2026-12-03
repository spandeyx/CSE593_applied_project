#!/usr/bin/env python3
"""S2 v0.1: non-destructive, no-GPU inventory of existing persona-SFT assets.

The ONLY repository write is an explicitly requested, exclusive-create JSON report.
No corpus parsing, model loading, data generation, training, or source edits.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

VERSION = "S2_READINESS_INVENTORY_V0_1"
HASH_LIMIT_BYTES = 20 * 1024 * 1024
MAX_DIRECTORY_FILES = 400

WATCH_DIRS = (
    "docs/archive/persona_sft_v0.1",
    "docs/persona",
    "data/persona_sft",
    "data/sft",
    "data/evaluation/s2",
    "configs/s2",
    "src/training",
    "src/data",
    "configs/s0",
)
WATCH_FILES = (
    "src/inference/s0_cli_v0_2.py",
    "src/inference/s1_source_aware_chat_v0_3_1.py",
    "src/inference/s1_source_aware_chat_v0_3_2.py",
    "src/data/build_persona_evidence_bank.py",
    "docs/archive/persona_sft_v0.1/persona_sft_data_spec_v0.1.md",
    "docs/archive/persona_sft_v0.1/persona_sft_example_schema_v0.1.json",
    "docs/archive/persona_sft_v0.1/persona_sft_source_plan_v0.1.csv",
    "data/corpus_structure/themes/batches/theme_mapping_batches_v0.1.jsonl",
    "data/corpus_structure/expansions/crito_gutenberg_v0_1/canonical_batches_plus_crito_v0_1.jsonl",
    "results/s1/crito_expansion_v0_1/index/canonical_bm25_plus_crito_v0_1.json",
    "configs/s0/s0_config_v0_2.json",
    "configs/s1/s1_source_aware_aliases_v0_1.json",
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def file_record(path: Path, repo: Path) -> dict:
    rel = path.relative_to(repo).as_posix()
    # Symlinks are not traversed; only report their presence.
    if path.is_symlink():
        return {"path": rel, "kind": "symlink", "target": str(path.readlink()), "sha256": None}
    stat = path.stat()
    row = {"path": rel, "kind": "file", "bytes": stat.st_size,
           "sha256": None, "hash_status": "SKIPPED_GT_20MB"}
    if stat.st_size <= HASH_LIMIT_BYTES:
        row["sha256"] = sha256_file(path)
        row["hash_status"] = "COMPUTED"
    return row


def inventory(repo: Path) -> dict:
    tracked = {}
    missing = []
    for rel in WATCH_FILES:
        p = repo / rel
        if p.is_file() or p.is_symlink():
            tracked[rel] = file_record(p, repo)
        else:
            missing.append(rel)
    directories = {}
    for rel in WATCH_DIRS:
        p = repo / rel
        if not p.is_dir():
            directories[rel] = {"exists": False}
            continue
        children = sorted((x for x in p.rglob("*") if x.is_file() or x.is_symlink()),
                          key=lambda x: x.as_posix())
        dirs = {"exists": True, "file_count": len(children),
                "truncated": len(children) > MAX_DIRECTORY_FILES,
                "files": []}
        for f in children[:MAX_DIRECTORY_FILES]:
            try:
                row = tracked.get(f.relative_to(repo).as_posix()) or file_record(f, repo)
                dirs["files"].append(row)
            except OSError as e:
                dirs["files"].append({"path": f.relative_to(repo).as_posix(), "error": str(e)})
        directories[rel] = dirs
    return {
        "version": VERSION,
        "scope": "READ_ONLY_SFT_INVENTORY_NOT_A_TRAINING_APPROVAL",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "repository": str(repo),
        "python": sys.version.split()[0],
        "required_model_policy": "S2 uses S0's pinned instruction-model lineage; no retrieval; S3 combines same trained S2 adapter with frozen S1 retrieval",
        "files": tracked,
        "missing_watch_files": missing,
        "directories": directories,
        "assessment": {
            "status": "PENDING_HUMAN_REVIEW_OF_EXISTING_SPEC_AND_DATA",
            "not_checked": [
                "dataset philosophical fidelity or speaker identity",
                "train/validation/test leakage",
                "S0 model/prompt pin compatibility",
                "QLoRA package/hardware support",
                "training readiness",
                "regression and held-out metrics",
            ],
            "no_models_loaded": True,
            "no_gpu_used": True,
            "no_existing_files_modified": True,
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", required=True, type=Path)
    ap.add_argument("--out-file", required=True, type=Path,
                    help="New JSON result path; existing files will NOT be overwritten")
    args = ap.parse_args()
    repo = args.repo_root.expanduser().resolve(strict=True)
    if not repo.is_dir():
        ap.error("repo-root is not a directory")
    out = args.out_file.expanduser()
    if not out.is_absolute():
        out = repo / out
    out = out.resolve()
    if out == repo or not out.is_relative_to(repo):
        ap.error("out-file must be inside repo-root")
    if out.exists():
        print(f"BLOCKED: report already exists: {out}", file=sys.stderr)
        return 2
    data = inventory(repo)
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        with out.open("x", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, sort_keys=True, ensure_ascii=False)
            fh.write("\n")
    except FileExistsError:
        print(f"BLOCKED: report concurrently created: {out}", file=sys.stderr)
        return 2
    print("S2 READINESS INVENTORY: COMPLETE; NOT TRAIN-READY CERTIFICATION")
    print("Repository:", repo)
    print("Tracked files found:", len(data["files"]))
    print("Watched files missing:", len(data["missing_watch_files"]))
    print("Report:", out)
    print("Report SHA-256:", sha256_file(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
