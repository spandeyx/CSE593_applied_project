#!/usr/bin/env python3
"""
inspect_normalization_boundaries.py
AI Avatar — Normalization Boundary Review v0.1

Purpose
-------
Inspect each immutable raw Project Gutenberg source and create review artifacts
that help a human decide exactly what should be retained or removed during
normalization.

This script DOES NOT modify raw files and DOES NOT create normalized texts.

Outputs
-------
results/normalization_review/
  normalization_manifest_v0.1.csv
  normalization_review_summary_v0.1.md
  excerpts/
    <source_id>__front.txt
    <source_id>__back.txt

The manifest is intentionally a DRAFT. Human review must fill/approve the
normalization decisions before normalize_corpus.py is written/run.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

GUTENBERG_START_RE = re.compile(
    r"^\s*\*{3}\s*START OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?\*{3}\s*$",
    re.IGNORECASE | re.MULTILINE,
)
GUTENBERG_END_RE = re.compile(
    r"^\s*\*{3}\s*END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?\*{3}\s*$",
    re.IGNORECASE | re.MULTILINE,
)

HEADING_PATTERNS = [
    ("contents", re.compile(r"^\s*CONTENTS?\s*$", re.IGNORECASE)),
    ("preface", re.compile(r"^\s*PREFACE\s*$", re.IGNORECASE)),
    ("introduction", re.compile(r"^\s*INTRODUCTION\s*$", re.IGNORECASE)),
    ("introductory_note", re.compile(r"^\s*INTRODUCTORY\s+(?:NOTE|REMARKS?)\s*$", re.IGNORECASE)),
    ("notes", re.compile(r"^\s*NOTES?\s*$", re.IGNORECASE)),
    ("appendix", re.compile(r"^\s*APPENDI(?:X|CES)\s*$", re.IGNORECASE)),
    ("advertisement", re.compile(r"^\s*ADVERTISEMENT\s*$", re.IGNORECASE)),
    ("dramatis_personae", re.compile(r"^\s*(?:PERSONS OF THE DIALOGUE|DRAMATIS PERSONAE)\s*$", re.IGNORECASE)),
]

PRIMARY_TEXT_HINTS = [
    re.compile(r"^\s*SOCRATES[.:]\s*", re.IGNORECASE),
    re.compile(r"^\s*EUTHYPHRO[.:]\s*", re.IGNORECASE),
    re.compile(r"^\s*CRITO[.:]\s*", re.IGNORECASE),
    re.compile(r"^\s*MENO[.:]\s*", re.IGNORECASE),
    re.compile(r"^\s*LACHES[.:]\s*", re.IGNORECASE),
    re.compile(r"^\s*GORGIAS[.:]\s*", re.IGNORECASE),
    re.compile(r"^\s*PROTAGORAS[.:]\s*", re.IGNORECASE),
    re.compile(r"^\s*PHAEDO[.:]\s*", re.IGNORECASE),
]

def parse_args():
    p = argparse.ArgumentParser(description="Create normalization-boundary review artifacts.")
    p.add_argument("--raw-dir", type=Path, default=Path("data/sources/raw"))
    p.add_argument("--inventory", type=Path, default=Path("data/sources/manifests/source_inventory_v0.1.csv"))
    p.add_argument("--audit-csv", type=Path, default=Path("results/corpus_audit/corpus_audit_v0.1.csv"))
    p.add_argument("--out-dir", type=Path, default=Path("results/normalization_review"))
    p.add_argument("--context-lines", type=int, default=140,
                   help="Number of body lines to include in each front/back excerpt.")
    return p.parse_args()

def load_csv(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def find_source_file(raw_dir: Path, source_id: str) -> Optional[Path]:
    matches = list(raw_dir.rglob(f"{source_id}.txt"))
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        return sorted(matches)[0]
    return None

def decode(payload: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "cp1252"):
        try:
            return payload.decode(enc)
        except UnicodeDecodeError:
            pass
    return payload.decode("latin-1", errors="replace")

def extract_body(text: str) -> Tuple[str, bool, bool]:
    start = GUTENBERG_START_RE.search(text)
    end = GUTENBERG_END_RE.search(text)
    s = start.end() if start else 0
    e = end.start() if end and end.start() >= s else len(text)
    return text[s:e], bool(start), bool(end)

def heading_hits(lines: List[str]) -> List[Tuple[int, str, str]]:
    hits = []
    for idx, line in enumerate(lines, start=1):
        for label, pat in HEADING_PATTERNS:
            if pat.match(line):
                hits.append((idx, label, line.strip()))
    return hits

def first_primary_text_hints(lines: List[str], limit: int = 20) -> List[Tuple[int, str]]:
    hits = []
    for idx, line in enumerate(lines, start=1):
        if any(pat.match(line) for pat in PRIMARY_TEXT_HINTS):
            hits.append((idx, line.strip()))
            if len(hits) >= limit:
                break
    return hits

def numbered_excerpt(lines: List[str], start: int, end: int) -> str:
    out = []
    for i in range(start, min(end, len(lines))):
        out.append(f"{i+1:06d}: {lines[i]}")
    return "\n".join(out)

def main():
    args = parse_args()
    if not args.inventory.exists():
        print(f"ERROR: missing inventory: {args.inventory}", file=sys.stderr)
        return 2
    if not args.raw_dir.exists():
        print(f"ERROR: missing raw dir: {args.raw_dir}", file=sys.stderr)
        return 2

    inventory = load_csv(args.inventory)
    audit = {r["source_id"]: r for r in load_csv(args.audit_csv)} if args.audit_csv.exists() else {}

    args.out_dir.mkdir(parents=True, exist_ok=True)
    excerpts_dir = args.out_dir / "excerpts"
    excerpts_dir.mkdir(parents=True, exist_ok=True)

    manifest_rows = []
    summary = [
        "# Normalization Boundary Review v0.1",
        "",
        "This review does **not** alter the raw corpus. It prepares explicit, source-by-source "
        "normalization decisions before any primary text is cleaned.",
        "",
        "## Review status",
        "",
    ]

    for inv in inventory:
        sid = inv["source_id"].strip()
        path = find_source_file(args.raw_dir, sid)
        if not path:
            manifest_rows.append({
                "source_id": sid, "author": inv.get("author",""), "work": inv.get("work",""),
                "tradition": inv.get("tradition",""), "raw_path": "",
                "gutenberg_start_detected": "", "gutenberg_end_detected": "",
                "candidate_front_matter": "", "candidate_back_matter": "",
                "candidate_primary_text_start_line": "", "candidate_primary_text_end_line": "",
                "remove_gutenberg_wrapper": "yes",
                "remove_translator_editorial_material": "REVIEW",
                "preserve_title": "REVIEW",
                "preserve_speaker_labels": "yes",
                "preserve_section_headings": "REVIEW",
                "preserve_footnotes_notes": "REVIEW",
                "normalization_status": "MISSING_RAW_FILE",
                "review_notes": "Raw source file not found."
            })
            continue

        text = decode(path.read_bytes())
        body, has_start, has_end = extract_body(text)
        lines = body.splitlines()

        front_end = min(len(lines), args.context_lines)
        back_start = max(0, len(lines) - args.context_lines)

        front_path = excerpts_dir / f"{sid}__front.txt"
        back_path = excerpts_dir / f"{sid}__back.txt"
        front_path.write_text(numbered_excerpt(lines, 0, front_end) + "\n", encoding="utf-8")
        back_path.write_text(numbered_excerpt(lines, back_start, len(lines)) + "\n", encoding="utf-8")

        heads_front = heading_hits(lines[: min(len(lines), 500)])
        heads_back = heading_hits(lines[max(0, len(lines)-500):])
        hints = first_primary_text_hints(lines[: min(len(lines), 800)])

        front_labels = "; ".join(f"{n}:{lab}:{txt}" for n, lab, txt in heads_front[:20])
        # Rebase back heading line numbers to body-global line numbers.
        back_offset = max(0, len(lines)-500)
        back_labels = "; ".join(
            f"{back_offset+n}:{lab}:{txt}" for n, lab, txt in heads_back[:20]
        )
        primary_hint = hints[0][0] if hints else ""

        audit_row = audit.get(sid, {})
        editorial_flags = audit_row.get("editorial_heading_flags", "")

        manifest_rows.append({
            "source_id": sid,
            "author": inv.get("author",""),
            "work": inv.get("work",""),
            "tradition": inv.get("tradition",""),
            "raw_path": str(path),
            "gutenberg_start_detected": has_start,
            "gutenberg_end_detected": has_end,
            "candidate_front_matter": front_labels,
            "candidate_back_matter": back_labels,
            "candidate_primary_text_start_line": primary_hint,
            "candidate_primary_text_end_line": "",
            "remove_gutenberg_wrapper": "yes",
            "remove_translator_editorial_material": "REVIEW",
            "preserve_title": "REVIEW",
            "preserve_speaker_labels": "yes",
            "preserve_section_headings": "REVIEW",
            "preserve_footnotes_notes": "REVIEW",
            "normalization_status": "MANUAL_REVIEW_REQUIRED",
            "review_notes": (
                f"Audit editorial flags: {editorial_flags or 'none detected'}. "
                f"Review excerpts/{sid}__front.txt and __back.txt before approval."
            ),
        })

        summary.extend([
            f"### {inv.get('author','')} — {inv.get('work','')}",
            "",
            f"- Source ID: `{sid}`",
            f"- Gutenberg markers: START={'yes' if has_start else 'no'}, END={'yes' if has_end else 'no'}",
            f"- Body lines: **{len(lines):,}**",
            f"- Audit editorial flags: `{editorial_flags or 'none detected'}`",
            f"- First heuristic primary-text line: `{primary_hint or 'not detected'}`",
            f"- Front excerpt: `excerpts/{sid}__front.txt`",
            f"- Back excerpt: `excerpts/{sid}__back.txt`",
            "",
        ])

    fields = [
        "source_id","author","work","tradition","raw_path",
        "gutenberg_start_detected","gutenberg_end_detected",
        "candidate_front_matter","candidate_back_matter",
        "candidate_primary_text_start_line","candidate_primary_text_end_line",
        "remove_gutenberg_wrapper","remove_translator_editorial_material",
        "preserve_title","preserve_speaker_labels","preserve_section_headings",
        "preserve_footnotes_notes","normalization_status","review_notes"
    ]

    manifest_path = args.out_dir / "normalization_manifest_v0.1.csv"
    with manifest_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(manifest_rows)

    summary.extend([
        "## What must be decided manually",
        "",
        "For each source, inspect the front/back excerpts and decide:",
        "",
        "1. Where the actual philosophical work begins.",
        "2. Where the actual philosophical work ends.",
        "3. Which translator/editorial introductions, contents pages, notes, or appendices should be excluded.",
        "4. Which titles, dramatic-personae lists, section headings, speaker labels, and footnotes should be preserved.",
        "5. Whether any source needs a source-specific normalization rule.",
        "",
        "Do **not** edit the raw files. Approved decisions belong in the manifest; "
        "normalization will later create new files under `data/sources/normalized/`.",
    ])

    summary_path = args.out_dir / "normalization_review_summary_v0.1.md"
    summary_path.write_text("\n".join(summary) + "\n", encoding="utf-8")

    print("Normalization boundary review artifacts created.")
    print(f"  Sources reviewed : {len(inventory)}")
    print(f"  Manifest         : {manifest_path}")
    print(f"  Summary          : {summary_path}")
    print(f"  Excerpts         : {excerpts_dir}")
    print("")
    print("Next action: review the generated front/back excerpts and approve source-specific")
    print("normalization boundaries. Raw source files have not been modified.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
