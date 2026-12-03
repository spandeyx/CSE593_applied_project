#!/usr/bin/env python3
"""
build_persona_evidence_bank.py
AI Avatar — Persona SFT evidence candidate builder v0.1

This script does NOT create SFT targets.
It creates source-grounded evidence CANDIDATES for later semantic review.

Modes:
- speaker_label: extract Socrates turns with preceding turn context.
- narrative_manual: emit stable paragraph windows for manual-assisted selection.
- reference_only / SFT_HELDOUT_EVAL_SOURCE: excluded from training evidence bank.

Expected repository defaults:
  data/sources/normalized/
  data/persona_sft/manifests/persona_sft_source_plan_v0.1.csv

Outputs:
  data/persona_sft/evidence/persona_evidence_candidates_v0.1.jsonl
  results/persona_sft/evidence_bank_summary_v0.1.csv
  results/persona_sft/evidence_bank_summary_v0.1.md
"""

from __future__ import annotations
import argparse, csv, hashlib, json, re
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter

SPEAKER_RE = re.compile(
    r"(?m)^\s*([A-Z][A-Z '\-]{1,40}):\s*(.*?)(?=^\s*[A-Z][A-Z '\-]{1,40}:\s*|\Z)",
    re.DOTALL
)

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--normalized-dir", type=Path, default=Path("data/sources/normalized"))
    p.add_argument("--source-plan", type=Path, default=Path("data/persona_sft/manifests/persona_sft_source_plan_v0.1.csv"))
    p.add_argument("--out-dir", type=Path, default=Path("data/persona_sft/evidence"))
    p.add_argument("--results-dir", type=Path, default=Path("results/persona_sft"))
    p.add_argument("--narrative-window-paragraphs", type=int, default=3)
    p.add_argument("--narrative-stride-paragraphs", type=int, default=2)
    return p.parse_args()

def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def load_plan(path: Path):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def clean(s: str) -> str:
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = "\n".join(line.rstrip() for line in s.splitlines())
    return re.sub(r"\n{3,}", "\n\n", s).strip()

def split_paragraphs(text: str):
    return [clean(p) for p in re.split(r"\n\s*\n", text) if clean(p)]

def speaker_candidates(text: str, row: dict):
    turns = []
    for m in SPEAKER_RE.finditer(text):
        speaker = clean(m.group(1)).upper()
        content = clean(m.group(2))
        if content:
            turns.append({"speaker": speaker, "content": content})

    candidates = []
    socrates_names = {"SOCRATES", "SOCR."}

    for i, turn in enumerate(turns):
        if turn["speaker"] not in socrates_names:
            continue

        previous = turns[max(0, i-2):i]
        context = [
            {"speaker": t["speaker"], "content": t["content"]}
            for t in previous
        ]
        evidence_text = "\n\n".join(
            [f"{t['speaker']}: {t['content']}" for t in previous] +
            [f"{turn['speaker']}: {turn['content']}"]
        )

        candidates.append({
            "candidate_kind": "speaker_turn",
            "context_turns": context,
            "socrates_turn": turn["content"],
            "evidence_text": evidence_text,
        })
    return candidates, len(turns)

def narrative_candidates(text: str, row: dict, window: int, stride: int):
    paras = split_paragraphs(text)
    candidates = []
    if window < 1 or stride < 1:
        raise ValueError("narrative window and stride must be >= 1")
    for start in range(0, len(paras), stride):
        chunk = paras[start:start+window]
        if not chunk:
            continue
        evidence_text = "\n\n".join(chunk)
        candidates.append({
            "candidate_kind": "narrative_window",
            "paragraph_start": start,
            "paragraph_end_exclusive": start + len(chunk),
            "evidence_text": evidence_text,
        })
        if start + window >= len(paras):
            break
    return candidates, len(paras)

def main():
    args = parse_args()
    plan = load_plan(args.source_plan)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.results_dir.mkdir(parents=True, exist_ok=True)

    out_jsonl = args.out_dir / "persona_evidence_candidates_v0.1.jsonl"
    summary_rows = []
    all_records = []
    counter = Counter()

    for row in plan:
        role = row["persona_sft_role"].strip()
        mode = row["extraction_mode"].strip()
        sid = row["source_id"].strip()

        # Training evidence bank only. Held-out and reference sources are never
        # emitted here, which reduces accidental training leakage.
        if role != "TRAIN_EVIDENCE":
            summary_rows.append({
                "source_id": sid,
                "work": row["work"],
                "role": role,
                "mode": mode,
                "source_sha256": "",
                "structural_units_detected": 0,
                "candidates_emitted": 0,
                "status": "EXCLUDED_BY_SOURCE_PLAN",
            })
            continue

        path = args.normalized_dir / f"{sid}.txt"
        if not path.exists():
            raise FileNotFoundError(path)

        text = path.read_text(encoding="utf-8")
        file_hash = sha256_file(path)

        if mode == "speaker_label":
            candidates, structural_count = speaker_candidates(text, row)
        elif mode == "narrative_manual":
            candidates, structural_count = narrative_candidates(
                text, row,
                args.narrative_window_paragraphs,
                args.narrative_stride_paragraphs
            )
        else:
            raise RuntimeError(f"{sid}: unsupported TRAIN_EVIDENCE extraction mode {mode!r}")

        for idx, cand in enumerate(candidates, start=1):
            evidence_text = cand["evidence_text"]
            record = {
                "candidate_id": f"{sid}__cand_{idx:05d}",
                "source_id": sid,
                "author": row["author"],
                "work": row["work"],
                "tradition": row["tradition"],
                "persona_sft_role": role,
                "prior_dapt_role": row["prior_dapt_role"],
                "extraction_mode": mode,
                **cand,
                "evidence_sha256": sha256_text(evidence_text),
                "behavior_label_status": "UNREVIEWED",
                "primary_behavior": None,
                "secondary_behaviors": [],
                "review_status": "UNREVIEWED",
                "review_notes": "",
            }
            all_records.append(record)
            counter[row["work"]] += 1

        summary_rows.append({
            "source_id": sid,
            "work": row["work"],
            "role": role,
            "mode": mode,
            "source_sha256": file_hash,
            "structural_units_detected": structural_count,
            "candidates_emitted": len(candidates),
            "status": "CANDIDATES_EMITTED" if candidates else "NO_CANDIDATES_REVIEW_REQUIRED",
        })

    with out_jsonl.open("w", encoding="utf-8") as f:
        for rec in all_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    summary_csv = args.results_dir / "evidence_bank_summary_v0.1.csv"
    with summary_csv.open("w", encoding="utf-8", newline="") as f:
        fields = [
            "source_id","work","role","mode","source_sha256",
            "structural_units_detected","candidates_emitted","status"
        ]
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(summary_rows)

    total = len(all_records)
    md = [
        "# Persona Evidence Bank Candidate Summary v0.1",
        "",
        f"- Generated UTC: `{datetime.now(timezone.utc).isoformat()}`",
        f"- Training-evidence candidates emitted: **{total}**",
        f"- Evidence JSONL: `{out_jsonl}`",
        "",
        "## Candidates by work",
        "",
        "| Work | Candidates |",
        "|---|---:|",
    ]
    for work, n in sorted(counter.items()):
        md.append(f"| {work} | {n} |")
    md += [
        "",
        "## Interpretation",
        "",
        "These are evidence candidates, not SFT examples and not approved B1–B5 labels.",
        "Speaker-label extraction is structural only. Narrative windows require manual-assisted review.",
        "SFT-held-out and cross-tradition reference sources were intentionally not emitted.",
    ]
    summary_md = args.results_dir / "evidence_bank_summary_v0.1.md"
    summary_md.write_text("\n".join(md) + "\n", encoding="utf-8")

    print("Persona evidence-bank candidate build complete.")
    print(f"Candidates: {total}")
    print(f"JSONL: {out_jsonl}")
    print(f"Summary CSV: {summary_csv}")
    print(f"Summary MD: {summary_md}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
