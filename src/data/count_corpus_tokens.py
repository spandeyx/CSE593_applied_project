#!/usr/bin/env python3
"""
count_corpus_tokens.py

Count exact tokens in the verified normalized corpus using the tokenizer of the
selected DAPT base checkpoint. This is a measurement step only; it does not alter
the corpus.

Default model: Qwen/Qwen3-4B-Base
"""

from __future__ import annotations
import argparse
import csv
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="Qwen/Qwen3-4B-Base")
    p.add_argument("--normalized-dir", type=Path, default=Path("data/sources/normalized"))
    p.add_argument("--inventory", type=Path, default=Path("data/sources/manifests/source_inventory_v0.1.csv"))
    p.add_argument("--out-dir", type=Path, default=Path("results/token_count"))
    p.add_argument(
        "--revision",
        default=None,
        help="Optional Hugging Face model/tokenizer revision to pin for reproducibility."
    )
    return p.parse_args()

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()

def main():
    args = parse_args()
    try:
        from transformers import AutoTokenizer, __version__ as transformers_version
    except ImportError:
        raise SystemExit(
            'transformers is required. Install with: pip install "transformers>=4.51.0"'
        )

    args.out_dir.mkdir(parents=True, exist_ok=True)

    with args.inventory.open("r", encoding="utf-8-sig", newline="") as f:
        inventory = list(csv.DictReader(f))

    tokenizer = AutoTokenizer.from_pretrained(
        args.model,
        revision=args.revision,
        use_fast=True,
        trust_remote_code=False,
    )

    rows = []
    for src in inventory:
        sid = src["source_id"].strip()
        path = args.normalized_dir / f"{sid}.txt"
        if not path.exists():
            raise FileNotFoundError(path)

        text = path.read_text(encoding="utf-8")
        ids = tokenizer.encode(text, add_special_tokens=False)

        rows.append({
            "source_id": sid,
            "author": src.get("author", ""),
            "work": src.get("work", ""),
            "tradition": src.get("tradition", ""),
            "normalized_sha256": sha256(path),
            "characters": len(text),
            "words_whitespace_approx": len(text.split()),
            "exact_tokens_no_special_tokens": len(ids),
            "tokens_per_word_approx": round(len(ids) / max(1, len(text.split())), 6),
        })
        print(f"{sid}: {len(ids):,} tokens")

    csv_path = args.out_dir / "qwen3_4b_token_count_v0.1.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

    total = sum(int(r["exact_tokens_no_special_tokens"]) for r in rows)
    by_tradition = {}
    for r in rows:
        t = r["tradition"] or "unspecified"
        by_tradition[t] = by_tradition.get(t, 0) + int(r["exact_tokens_no_special_tokens"])

    metadata = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "model_requested": args.model,
        "revision_requested": args.revision,
        "tokenizer_class": tokenizer.__class__.__name__,
        "tokenizer_name_or_path": tokenizer.name_or_path,
        "transformers_version": transformers_version,
        "add_special_tokens": False,
        "number_of_sources": len(rows),
        "total_exact_tokens": total,
        "tokens_by_tradition": by_tradition,
        "note": (
            "Counts are exact for the loaded tokenizer and corpus bytes. "
            "Pin the Hugging Face revision before the final experiment."
        ),
    }
    meta_path = args.out_dir / "qwen3_4b_token_count_metadata_v0.1.json"
    meta_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    print(f"\nTotal exact tokens: {total:,}")
    print(f"CSV: {csv_path}")
    print(f"Metadata: {meta_path}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
