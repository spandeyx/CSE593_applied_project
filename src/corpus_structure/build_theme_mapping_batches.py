#!/usr/bin/env python3
"""Build deterministic, work-local token-bounded batches for thematic mapping."""
from __future__ import annotations
import argparse, csv, hashlib, json
from datetime import datetime, timezone
from pathlib import Path

TOKENIZER_MODEL = "Qwen/Qwen3-4B-Base"
TOKENIZER_REVISION = "906bfd4b4dc7f14ee4320094d8b41684abff8539"

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--passage-dir", type=Path, default=Path("data/corpus_structure/passages"))
    p.add_argument("--source-plan", type=Path, default=Path("data/corpus_structure/manifests/corpus_structure_source_plan_v0.1.csv"))
    p.add_argument("--out-dir", type=Path, default=Path("data/corpus_structure/themes/batches"))
    p.add_argument("--results-dir", type=Path, default=Path("results/corpus_structure"))
    p.add_argument("--max-source-tokens", type=int, default=8000)
    return p.parse_args()

def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def read_jsonl(path: Path):
    rows = []
    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError as e:
                    raise RuntimeError(f"{path}:{line_no}: invalid JSON: {e}") from e
    return rows

def main():
    args = parse_args()
    if args.max_source_tokens < 1000:
        raise ValueError("--max-source-tokens must be >= 1000")

    from transformers import AutoTokenizer, __version__ as transformers_version
    tokenizer = AutoTokenizer.from_pretrained(
        TOKENIZER_MODEL,
        revision=TOKENIZER_REVISION,
        use_fast=True,
        trust_remote_code=False,
    )

    with args.source_plan.open("r", encoding="utf-8-sig", newline="") as f:
        plan = [r for r in csv.DictReader(f) if r["theme_discovery"].strip().upper() == "INCLUDE"]

    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.results_dir.mkdir(parents=True, exist_ok=True)
    all_batches, summary = [], []

    for src in plan:
        sid, work = src["source_id"].strip(), src["work"].strip()
        passages = read_jsonl(args.passage_dir / f"{sid}.jsonl")
        if not passages:
            raise RuntimeError(f"{sid}: no passages")
        expected = list(range(1, len(passages)+1))
        observed = [int(p["paragraph_index"]) for p in passages]
        if observed != expected:
            raise RuntimeError(f"{sid}: non-contiguous passage indices")

        tok_counts = []
        for p in passages:
            n = len(tokenizer.encode(p["text"], add_special_tokens=False))
            if n > args.max_source_tokens:
                raise RuntimeError(f"{p['passage_id']}: {n} tokens exceeds batch limit")
            tok_counts.append(n)

        batches, current, current_tokens = [], [], 0
        def flush():
            nonlocal current, current_tokens
            if not current:
                return
            idx = len(batches) + 1
            joined = "\n\n".join(f"{p['passage_id']}\n{p['text']}" for p in current)
            batches.append({
                "batch_id": f"{sid}__theme_batch_{idx:03d}",
                "source_id": sid,
                "author": src["author"],
                "work": work,
                "batch_index": idx,
                "first_passage_id": current[0]["passage_id"],
                "last_passage_id": current[-1]["passage_id"],
                "passage_count": len(current),
                "source_token_count": current_tokens,
                "max_source_tokens_policy": args.max_source_tokens,
                "tokenizer_model": TOKENIZER_MODEL,
                "tokenizer_revision": TOKENIZER_REVISION,
                "batch_sha256": sha256_text(joined),
                "passages": current,
                "semantic_status": "UNREVIEWED",
            })
            current, current_tokens = [], 0

        for p, n in zip(passages, tok_counts):
            if current and current_tokens + n > args.max_source_tokens:
                flush()
            current.append({
                "passage_id": p["passage_id"],
                "paragraph_index": p["paragraph_index"],
                "text": p["text"],
                "text_sha256": p["text_sha256"],
                "source_token_count": n,
            })
            current_tokens += n
        flush()

        flattened = [p["passage_id"] for b in batches for p in b["passages"]]
        expected_ids = [p["passage_id"] for p in passages]
        if flattened != expected_ids:
            raise RuntimeError(f"{sid}: coverage/order check failed")

        all_batches.extend(batches)
        summary.append({
            "source_id": sid,
            "work": work,
            "passages": len(passages),
            "source_tokens": sum(tok_counts),
            "batches": len(batches),
            "min_batch_tokens": min(b["source_token_count"] for b in batches),
            "max_batch_tokens": max(b["source_token_count"] for b in batches),
            "mean_batch_tokens": round(sum(b["source_token_count"] for b in batches)/len(batches), 2),
        })

    jsonl = args.out_dir / "theme_mapping_batches_v0.1.jsonl"
    with jsonl.open("w", encoding="utf-8") as f:
        for b in all_batches:
            f.write(json.dumps(b, ensure_ascii=False) + "\n")

    csv_path = args.results_dir / "theme_mapping_batch_summary_v0.1.csv"
    fields = ["source_id","work","passages","source_tokens","batches","min_batch_tokens","max_batch_tokens","mean_batch_tokens"]
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(summary)

    total_passages = sum(r["passages"] for r in summary)
    total_tokens = sum(r["source_tokens"] for r in summary)
    total_batches = sum(r["batches"] for r in summary)
    md = [
        "# Theme Mapping Batch Summary v0.1", "",
        f"- Generated UTC: `{datetime.now(timezone.utc).isoformat()}`",
        f"- Tokenizer: `{TOKENIZER_MODEL}`",
        f"- Tokenizer revision: `{TOKENIZER_REVISION}`",
        f"- Transformers: `{transformers_version}`",
        f"- Maximum source tokens per batch: **{args.max_source_tokens:,}**",
        f"- Theme-discovery works: **{len(summary)}**",
        f"- Stable passages covered: **{total_passages:,}**",
        f"- Source tokens covered: **{total_tokens:,}**",
        f"- Work-local batches emitted: **{total_batches:,}**", "",
        "| Work | Passages | Source tokens | Batches | Min batch tok. | Max batch tok. | Mean batch tok. |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in summary:
        md.append(f"| {r['work']} | {r['passages']} | {r['source_tokens']} | {r['batches']} | {r['min_batch_tokens']} | {r['max_batch_tokens']} | {r['mean_batch_tokens']} |")
    md += ["", "## Interpretation rules", "",
           "- Batches never cross work boundaries.",
           "- Each stable passage appears exactly once.",
           "- Raw passage/batch frequency must **not** be treated as thematic importance.",
           "- These batches contain no inferred themes, propositions, stances, or B1-B5 labels.",
           "- Next: within-work theme-candidate extraction, then within-work consolidation."]
    md_path = args.results_dir / "theme_mapping_batch_summary_v0.1.md"
    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")

    print("Theme-mapping batch build complete.")
    print(f"Works: {len(summary)}")
    print(f"Passages covered: {total_passages}")
    print(f"Source tokens covered: {total_tokens}")
    print(f"Batches emitted: {total_batches}")
    print(f"JSONL: {jsonl}")
    print(f"Summary CSV: {csv_path}")
    print(f"Summary MD: {md_path}")

if __name__ == "__main__":
    main()
