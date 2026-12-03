#!/usr/bin/env python3
"""
prepare_dapt_dataset.py

Deterministically prepares the frozen DAPT work-level split for Qwen3-4B-Base.

Academic/reproducibility safeguards
-----------------------------------
- verifies every normalized source SHA-256 against the frozen split manifest;
- tokenizes each work independently;
- verifies exact pre-EOS token count against the previously frozen tokenizer count;
- applies train/validation assignment BEFORE chunking;
- never crosses work boundaries;
- adds exactly one EOS token at the end of each work;
- retains the final partial chunk;
- writes JSONL plus hashes and preparation metadata.

This script does not train a model.
"""

from __future__ import annotations
import argparse, csv, hashlib, json, math
from pathlib import Path
from datetime import datetime, timezone

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--config", type=Path, default=Path("configs/dapt/dapt_pilot_qwen3_4b_v0.1.json"))
    return p.parse_args()

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()

def read_csv(path: Path):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def write_jsonl(path: Path, rows):
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, separators=(",", ":")) + "\n")

def main():
    args = parse_args()
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    model_cfg = cfg["model"]
    data_cfg = cfg["data"]

    from transformers import AutoTokenizer, __version__ as transformers_version

    split_path = Path(data_cfg["split_manifest"])
    normalized_dir = Path(data_cfg["normalized_dir"])
    out_dir = Path(data_cfg["prepared_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)

    rows = read_csv(split_path)
    if not rows:
        raise RuntimeError("Frozen split manifest is empty.")

    tokenizer = AutoTokenizer.from_pretrained(
        model_cfg["name_or_path"],
        revision=model_cfg["revision"],
        use_fast=True,
        trust_remote_code=False,
    )
    if tokenizer.eos_token_id is None:
        raise RuntimeError("Tokenizer has no EOS token; refusing implicit behavior.")

    max_len = int(data_cfg["max_seq_length"])
    all_source_tokens = 0
    prepared = {"train": [], "validation": []}
    source_stats = []

    for row in rows:
        sid = row["source_id"].strip()
        split = row["split"].strip()
        if split not in prepared:
            raise RuntimeError(f"{sid}: invalid frozen split {split!r}")

        path = normalized_dir / f"{sid}.txt"
        if not path.exists():
            raise FileNotFoundError(path)

        actual_hash = sha256_file(path)
        expected_hash = row["normalized_sha256"].strip().lower()
        if actual_hash.lower() != expected_hash:
            raise RuntimeError(f"{sid}: normalized SHA-256 mismatch.")

        text = path.read_text(encoding="utf-8")
        ids = tokenizer.encode(text, add_special_tokens=False)
        expected_tokens = int(row["exact_tokens_no_special_tokens"])
        if len(ids) != expected_tokens:
            raise RuntimeError(
                f"{sid}: tokenizer count changed: current={len(ids)}, frozen={expected_tokens}. "
                "Check tokenizer revision before proceeding."
            )

        all_source_tokens += len(ids)
        ids = ids + [tokenizer.eos_token_id]  # one real document terminator

        n_chunks = math.ceil(len(ids) / max_len)
        for chunk_index, start in enumerate(range(0, len(ids), max_len)):
            chunk = ids[start:start + max_len]
            prepared[split].append({
                "source_id": sid,
                "work": row["work"],
                "tradition": row["tradition"],
                "chunk_index": chunk_index,
                "num_tokens": len(chunk),
                "input_ids": chunk,
            })

        source_stats.append({
            "source_id": sid,
            "split": split,
            "source_tokens_before_eos": expected_tokens,
            "tokens_after_eos": len(ids),
            "chunks": n_chunks,
            "normalized_sha256": actual_hash,
        })

    if all_source_tokens != int(model_cfg["expected_source_token_total"]):
        raise RuntimeError(
            f"Total source-token mismatch: {all_source_tokens} != "
            f"{model_cfg['expected_source_token_total']}"
        )

    train_path = out_dir / "train.jsonl"
    val_path = out_dir / "validation.jsonl"
    write_jsonl(train_path, prepared["train"])
    write_jsonl(val_path, prepared["validation"])

    meta = {
        "prepared_utc": datetime.now(timezone.utc).isoformat(),
        "experiment_id": cfg["experiment_id"],
        "model": model_cfg["name_or_path"],
        "revision": model_cfg["revision"],
        "tokenizer_class": tokenizer.__class__.__name__,
        "transformers_version": transformers_version,
        "max_seq_length": max_len,
        "cross_document_packing": False,
        "one_eos_appended_per_work": True,
        "all_source_tokens_before_eos": all_source_tokens,
        "train_examples": len(prepared["train"]),
        "validation_examples": len(prepared["validation"]),
        "train_jsonl_sha256": sha256_file(train_path),
        "validation_jsonl_sha256": sha256_file(val_path),
        "source_stats": source_stats,
    }
    meta_path = out_dir / "preparation_metadata_v0.1.json"
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    print("DAPT dataset preparation complete.")
    print(f"Train chunks      : {len(prepared['train'])}")
    print(f"Validation chunks : {len(prepared['validation'])}")
    print(f"Source tokens     : {all_source_tokens:,}")
    print(f"Train JSONL       : {train_path}")
    print(f"Validation JSONL  : {val_path}")
    print(f"Metadata          : {meta_path}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
