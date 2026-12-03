#!/usr/bin/env python3
"""
build_corpus_structure_passages.py

Create deterministic, source-traceable paragraph records for theme discovery.
This does NOT call an LLM and does NOT assign themes.

Inputs:
  data/sources/normalized/
  data/corpus_structure/manifests/corpus_structure_source_plan_v0.1.csv

Outputs:
  data/corpus_structure/passages/<source_id>.jsonl
  data/corpus_structure/passages/all_theme_discovery_passages_v0.1.jsonl
  results/corpus_structure/passage_build_summary_v0.1.csv
  results/corpus_structure/passage_build_summary_v0.1.md
"""

from __future__ import annotations
import argparse, csv, hashlib, json, re
from pathlib import Path
from datetime import datetime, timezone

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--normalized-dir", type=Path, default=Path("data/sources/normalized"))
    p.add_argument("--source-plan", type=Path, default=Path("data/corpus_structure/manifests/corpus_structure_source_plan_v0.1.csv"))
    p.add_argument("--out-dir", type=Path, default=Path("data/corpus_structure/passages"))
    p.add_argument("--results-dir", type=Path, default=Path("results/corpus_structure"))
    return p.parse_args()

def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def normalize_para(p: str) -> str:
    p = p.replace("\r\n", "\n").replace("\r", "\n").strip()
    # preserve internal line breaks/speaker formatting, normalize excessive whitespace
    return re.sub(r"\n{3,}", "\n\n", p)

def split_paragraphs(text: str):
    return [normalize_para(p) for p in re.split(r"\n\s*\n", text) if normalize_para(p)]

def main():
    args = parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.results_dir.mkdir(parents=True, exist_ok=True)

    with args.source_plan.open("r", encoding="utf-8-sig", newline="") as f:
        plan = list(csv.DictReader(f))

    all_records = []
    summary = []

    for row in plan:
        if row["theme_discovery"].strip().upper() != "INCLUDE":
            continue

        sid = row["source_id"].strip()
        path = args.normalized_dir / f"{sid}.txt"
        if not path.exists():
            raise FileNotFoundError(path)

        text = path.read_text(encoding="utf-8")
        paras = split_paragraphs(text)
        source_hash = sha256_file(path)

        records = []
        for i, para in enumerate(paras, start=1):
            pid = f"{sid}__p{i:05d}"
            rec = {
                "passage_id": pid,
                "source_id": sid,
                "author": row["author"],
                "work": row["work"],
                "paragraph_index": i,
                "text": para,
                "text_sha256": sha256_text(para),
                "source_sha256": source_hash,
                "theme_status": "UNREVIEWED"
            }
            records.append(rec)
            all_records.append(rec)

        out_path = args.out_dir / f"{sid}.jsonl"
        with out_path.open("w", encoding="utf-8") as f:
            for rec in records:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")

        summary.append({
            "source_id": sid,
            "work": row["work"],
            "passages": len(records),
            "source_sha256": source_hash,
            "output": str(out_path)
        })

    combined = args.out_dir / "all_theme_discovery_passages_v0.1.jsonl"
    with combined.open("w", encoding="utf-8") as f:
        for rec in all_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    csv_path = args.results_dir / "passage_build_summary_v0.1.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["source_id","work","passages","source_sha256","output"])
        w.writeheader()
        w.writerows(summary)

    md = [
        "# Corpus Structure Passage Build Summary v0.1",
        "",
        f"- Generated UTC: `{datetime.now(timezone.utc).isoformat()}`",
        f"- Theme-discovery works: **{len(summary)}**",
        f"- Stable passages emitted: **{len(all_records)}**",
        "",
        "| Work | Passages |",
        "|---|---:|",
    ]
    for row in summary:
        md.append(f"| {row['work']} | {row['passages']} |")
    md += [
        "",
        "These records contain no inferred themes, propositions, stances, or B1-B5 labels.",
        "They are deterministic source units for the next semantic-analysis stage."
    ]
    md_path = args.results_dir / "passage_build_summary_v0.1.md"
    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"Theme-discovery works: {len(summary)}")
    print(f"Stable passages emitted: {len(all_records)}")
    print(f"Combined JSONL: {combined}")
    print(f"Summary CSV: {csv_path}")
    print(f"Summary MD: {md_path}")

if __name__ == "__main__":
    main()
