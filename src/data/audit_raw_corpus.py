#!/usr/bin/env python3
"""
audit_raw_corpus.py
AI Avatar — Raw Corpus Audit v0.1

Purpose
-------
Audit the immutable raw source corpus BEFORE normalization, chunking, splitting,
RAG indexing, SFT construction, or training.

The script:
  • verifies expected source files from source_inventory_v0.1.csv
  • compares SHA-256 hashes with acquisition_manifest_v0.1.csv when available
  • measures raw and Project-Gutenberg-body size
  • reports characters, words, lines, and MODEL-AGNOSTIC token estimates
  • detects Project Gutenberg START/END markers
  • flags likely editorial/front matter headings for later manual review
  • reports simple dialogue/speaker-label structure diagnostics
  • reports simple Stephanus-style citation signals (e.g. 21d, 190c)
  • identifies extra/unregistered .txt files and exact duplicate files
  • writes a machine-readable CSV and a human-readable Markdown summary

Important
---------
This script DOES NOT modify any raw source file.

The token counts are deliberately labelled estimates. Exact token counts depend
on the tokenizer of the model family eventually selected for the experiment.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

VERSION = "0.1"

GUTENBERG_START_RE = re.compile(
    r"^\s*\*{3}\s*START OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?\*{3}\s*$",
    re.IGNORECASE | re.MULTILINE,
)
GUTENBERG_END_RE = re.compile(
    r"^\s*\*{3}\s*END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?\*{3}\s*$",
    re.IGNORECASE | re.MULTILINE,
)

WORD_RE = re.compile(r"\b[\w]+(?:[’'\-][\w]+)*\b", re.UNICODE)

# Diagnostics only. These are NOT used to delete anything automatically.
EDITORIAL_HEADING_PATTERNS = [
    ("contents", re.compile(r"^\s*CONTENTS?\s*$", re.IGNORECASE | re.MULTILINE)),
    ("preface", re.compile(r"^\s*PREFACE\s*$", re.IGNORECASE | re.MULTILINE)),
    ("introduction", re.compile(r"^\s*INTRODUCTION\s*$", re.IGNORECASE | re.MULTILINE)),
    (
        "introductory_note",
        re.compile(r"^\s*INTRODUCTORY\s+(?:NOTE|REMARKS?)\s*$", re.IGNORECASE | re.MULTILINE),
    ),
    ("notes", re.compile(r"^\s*NOTES?\s*$", re.IGNORECASE | re.MULTILINE)),
    ("appendix", re.compile(r"^\s*APPENDI(?:X|CES)\s*$", re.IGNORECASE | re.MULTILINE)),
    ("advertisement", re.compile(r"^\s*ADVERTISEMENT\s*$", re.IGNORECASE | re.MULTILINE)),
]

# Broad enough for forms such as "SOCRATES:" and "Socrates."
# We require a repeated label later before treating it as meaningful structure.
SPEAKER_LABEL_RE = re.compile(
    r"(?m)^\s*([A-Z][A-Za-zÀ-ÖØ-öø-ÿ'’\-]{1,24}"
    r"(?:\s+[A-Z][A-Za-zÀ-ÖØ-öø-ÿ'’\-]{1,24}){0,2})[.:]\s+"
)

STEPHANUS_RE = re.compile(r"\b([1-9]\d{1,2}[a-e])\b", re.IGNORECASE)

MIN_REASONABLE_BYTES = 1000


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit the raw Socratic/Platonic source corpus without modifying it."
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=Path("data/sources/raw"),
        help="Raw source root (default: data/sources/raw)",
    )
    parser.add_argument(
        "--inventory",
        type=Path,
        default=Path("data/sources/manifests/source_inventory_v0.1.csv"),
        help="Source inventory CSV",
    )
    parser.add_argument(
        "--acquisition-manifest",
        type=Path,
        default=Path("data/sources/manifests/acquisition_manifest_v0.1.csv"),
        help="Acquisition manifest CSV; optional but recommended",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("results/corpus_audit"),
        help="Output directory (default: results/corpus_audit)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Return non-zero if any expected source has a critical integrity failure.",
    )
    return parser.parse_args()


def load_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(path)
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def decode_bytes(payload: bytes) -> Tuple[str, str, Optional[str]]:
    """
    Return (text, encoding, warning).
    Raw bytes are never rewritten.
    """
    for encoding in ("utf-8-sig", "utf-8"):
        try:
            return payload.decode(encoding), encoding, None
        except UnicodeDecodeError:
            pass

    # Last-resort diagnostic decode. This is a warning because we do not want
    # normalization decisions made silently.
    try:
        return (
            payload.decode("cp1252"),
            "cp1252",
            "UTF-8 decoding failed; diagnostic CP1252 decode used.",
        )
    except UnicodeDecodeError:
        return (
            payload.decode("latin-1", errors="replace"),
            "latin-1-replacement",
            "UTF-8/CP1252 decoding failed; Latin-1 replacement decode used.",
        )


def normalize_for_search(value: str) -> str:
    return re.sub(r"\s+", " ", value.casefold()).strip()


def count_words(text: str) -> int:
    return len(WORD_RE.findall(text))


def estimate_tokens_chars(text: str) -> int:
    """
    Model-agnostic heuristic only.

    Rough English-language estimate: approximately 4 Unicode characters/token.
    This MUST NOT be reported as an exact tokenizer count.
    """
    return int(math.ceil(len(text) / 4.0))


def estimate_tokens_words(text: str) -> int:
    """
    Second independent heuristic: approximately 1.33 tokens/English word.
    Keeping both estimates makes the uncertainty visible.
    """
    return int(math.ceil(count_words(text) * 1.33))


def extract_gutenberg_body(text: str) -> Dict[str, object]:
    start = GUTENBERG_START_RE.search(text)
    end = GUTENBERG_END_RE.search(text)

    if start:
        body_start = start.end()
    else:
        body_start = 0

    if end and end.start() >= body_start:
        body_end = end.start()
    else:
        body_end = len(text)

    body = text[body_start:body_end]

    return {
        "start_detected": bool(start),
        "end_detected": bool(end),
        "body": body,
        "front_chars": body_start,
        "back_chars": max(0, len(text) - body_end),
    }


def editorial_headings(text: str) -> List[str]:
    # Scan only an early portion. We merely flag possible editorial material;
    # no automatic removal occurs at audit time.
    early = text[: max(20000, min(len(text), int(len(text) * 0.25)))]
    found = []
    for name, pattern in EDITORIAL_HEADING_PATTERNS:
        if pattern.search(early):
            found.append(name)
    return found


def speaker_diagnostics(text: str) -> Tuple[int, int, str, str]:
    labels = [m.group(1).strip() for m in SPEAKER_LABEL_RE.finditer(text)]
    counts = Counter(labels)

    # Only repeated labels are useful evidence of dialogue formatting.
    repeated = {label: n for label, n in counts.items() if n >= 2}
    repeated_count = sum(repeated.values())

    if repeated_count >= 20 and len(repeated) >= 2:
        structure = "strong"
    elif repeated_count >= 5:
        structure = "partial"
    elif repeated_count > 0:
        structure = "sparse"
    else:
        structure = "not_detected"

    top = ", ".join(f"{k}:{v}" for k, v in counts.most_common(10))
    return len(labels), len(repeated), structure, top


def stephanus_diagnostics(text: str) -> Tuple[int, int, str]:
    refs = [m.group(1).lower() for m in STEPHANUS_RE.finditer(text)]
    unique = sorted(set(refs))
    return len(refs), len(unique), ", ".join(unique[:30])


def detect_expected_terms(text: str, row: Dict[str, str]) -> Tuple[bool, bool, bool]:
    haystack = normalize_for_search(text[:30000])
    work = normalize_for_search(row.get("work", ""))
    author = normalize_for_search(row.get("author", ""))
    translator = normalize_for_search(row.get("translator", ""))

    return (
        bool(work and work in haystack),
        bool(author and author in haystack),
        bool(translator and translator in haystack),
    )


def build_acquisition_map(path: Path) -> Dict[str, Dict[str, str]]:
    if not path.exists():
        return {}
    result = {}
    for row in load_csv(path):
        sid = (row.get("source_id") or "").strip()
        if sid:
            result[sid] = row
    return result


def find_source_file(raw_dir: Path, source_id: str) -> Optional[Path]:
    # Preferred canonical filename from our acquisition pipeline.
    exact = list(raw_dir.rglob(f"{source_id}.txt"))
    if len(exact) == 1:
        return exact[0]
    if len(exact) > 1:
        # Duplicate filenames are an integrity issue. Return one here; the audit
        # adds an explicit ambiguity flag.
        return sorted(exact)[0]

    # Diagnostic fallback: allow common text extensions if a user saved one
    # source manually.
    candidates = []
    for ext in (".txt", ".text"):
        candidates.extend(raw_dir.rglob(f"{source_id}{ext}"))
    return sorted(candidates)[0] if candidates else None


def classify_integrity(
    exists: bool,
    size: int,
    hash_status: str,
    decode_warning: str,
) -> Tuple[str, List[str]]:
    issues: List[str] = []

    if not exists:
        return "FAIL", ["expected source file missing"]

    if size < MIN_REASONABLE_BYTES:
        issues.append(f"file suspiciously small (<{MIN_REASONABLE_BYTES} bytes)")

    if hash_status == "mismatch":
        issues.append("SHA-256 does not match acquisition manifest")

    if decode_warning:
        issues.append(decode_warning)

    critical = (
        size < MIN_REASONABLE_BYTES
        or hash_status == "mismatch"
    )

    if critical:
        return "FAIL", issues

    if issues:
        return "WARN", issues

    return "PASS", []


def md_escape(value: object) -> str:
    return str(value).replace("|", r"\|").replace("\n", " ")


def main() -> int:
    args = parse_args()

    try:
        inventory = load_csv(args.inventory)
    except Exception as exc:
        print(f"ERROR: cannot load inventory {args.inventory}: {exc}", file=sys.stderr)
        return 2

    if not inventory:
        print("ERROR: source inventory is empty.", file=sys.stderr)
        return 2

    if not args.raw_dir.exists():
        print(f"ERROR: raw directory not found: {args.raw_dir}", file=sys.stderr)
        return 2

    acquisition = build_acquisition_map(args.acquisition_manifest)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    audit_rows: List[Dict[str, object]] = []
    expected_paths = set()

    for inv in inventory:
        source_id = (inv.get("source_id") or "").strip()
        path = find_source_file(args.raw_dir, source_id)

        row: Dict[str, object] = {
            "source_id": source_id,
            "author": inv.get("author", ""),
            "work": inv.get("work", ""),
            "tradition": inv.get("tradition", ""),
            "translator": inv.get("translator", ""),
            "file_path": "",
            "exists": False,
            "integrity_status": "FAIL",
            "integrity_issues": "",
            "raw_bytes": 0,
            "sha256": "",
            "expected_sha256": "",
            "hash_status": "not_available",
            "encoding": "",
            "raw_lines": 0,
            "raw_characters": 0,
            "raw_words": 0,
            "raw_token_est_chars4": 0,
            "raw_token_est_words133": 0,
            "gutenberg_start_detected": False,
            "gutenberg_end_detected": False,
            "front_matter_characters": 0,
            "back_matter_characters": 0,
            "body_characters": 0,
            "body_words": 0,
            "body_token_est_chars4": 0,
            "body_token_est_words133": 0,
            "body_fraction_of_raw": 0.0,
            "work_title_detected_near_header": False,
            "author_detected_near_header": False,
            "translator_detected_near_header": False,
            "editorial_heading_flags": "",
            "speaker_label_occurrences": 0,
            "repeated_speaker_labels": 0,
            "speaker_structure": "not_detected",
            "top_speaker_labels": "",
            "stephanus_occurrences": 0,
            "unique_stephanus_refs": 0,
            "sample_stephanus_refs": "",
            "duplicate_filename_count": 0,
        }

        if path is None:
            row["integrity_issues"] = "expected source file missing"
            audit_rows.append(row)
            continue

        expected_paths.add(path.resolve())
        row["exists"] = True
        row["file_path"] = str(path)

        filename_matches = list(args.raw_dir.rglob(f"{source_id}.txt"))
        row["duplicate_filename_count"] = len(filename_matches)

        payload = path.read_bytes()
        size = len(payload)
        digest = sha256_file(path)
        text, encoding, decode_warning = decode_bytes(payload)

        row["raw_bytes"] = size
        row["sha256"] = digest
        row["encoding"] = encoding

        acquisition_row = acquisition.get(source_id, {})
        expected_hash = (
            acquisition_row.get("sha256")
            or acquisition_row.get("hash_sha256")
            or ""
        ).strip().lower()
        row["expected_sha256"] = expected_hash

        if expected_hash:
            hash_status = "match" if digest.lower() == expected_hash else "mismatch"
        else:
            hash_status = "not_available"
        row["hash_status"] = hash_status

        row["raw_lines"] = text.count("\n") + (1 if text else 0)
        row["raw_characters"] = len(text)
        row["raw_words"] = count_words(text)
        row["raw_token_est_chars4"] = estimate_tokens_chars(text)
        row["raw_token_est_words133"] = estimate_tokens_words(text)

        body_info = extract_gutenberg_body(text)
        body = str(body_info["body"])

        row["gutenberg_start_detected"] = body_info["start_detected"]
        row["gutenberg_end_detected"] = body_info["end_detected"]
        row["front_matter_characters"] = body_info["front_chars"]
        row["back_matter_characters"] = body_info["back_chars"]
        row["body_characters"] = len(body)
        row["body_words"] = count_words(body)
        row["body_token_est_chars4"] = estimate_tokens_chars(body)
        row["body_token_est_words133"] = estimate_tokens_words(body)
        row["body_fraction_of_raw"] = (
            round(len(body) / len(text), 4) if text else 0.0
        )

        title_ok, author_ok, translator_ok = detect_expected_terms(text, inv)
        row["work_title_detected_near_header"] = title_ok
        row["author_detected_near_header"] = author_ok
        row["translator_detected_near_header"] = translator_ok

        row["editorial_heading_flags"] = "; ".join(editorial_headings(body))

        (
            speaker_occ,
            repeated_speakers,
            speaker_structure,
            top_speakers,
        ) = speaker_diagnostics(body)
        row["speaker_label_occurrences"] = speaker_occ
        row["repeated_speaker_labels"] = repeated_speakers
        row["speaker_structure"] = speaker_structure
        row["top_speaker_labels"] = top_speakers

        steph_occ, steph_unique, steph_samples = stephanus_diagnostics(body)
        row["stephanus_occurrences"] = steph_occ
        row["unique_stephanus_refs"] = steph_unique
        row["sample_stephanus_refs"] = steph_samples

        integrity, issues = classify_integrity(
            exists=True,
            size=size,
            hash_status=hash_status,
            decode_warning=decode_warning or "",
        )

        if len(filename_matches) > 1:
            integrity = "FAIL"
            issues.append(f"multiple files found for source_id ({len(filename_matches)})")

        # Gutenberg markers are important diagnostics, but absence is not a
        # critical failure: some legitimate mirrors/editions may differ.
        if not body_info["start_detected"]:
            issues.append("Project Gutenberg START marker not detected")
            if integrity == "PASS":
                integrity = "WARN"

        if not body_info["end_detected"]:
            issues.append("Project Gutenberg END marker not detected")
            if integrity == "PASS":
                integrity = "WARN"

        if not title_ok:
            issues.append("work title not detected near file header")
            if integrity == "PASS":
                integrity = "WARN"

        row["integrity_status"] = integrity
        row["integrity_issues"] = "; ".join(issues)
        audit_rows.append(row)

    # Detect extra/unregistered text files.
    all_txt = {p.resolve() for p in args.raw_dir.rglob("*.txt") if p.is_file()}
    extras = sorted(all_txt - expected_paths)

    # Detect exact duplicate file contents.
    hash_groups: Dict[str, List[str]] = defaultdict(list)
    for row in audit_rows:
        digest = str(row.get("sha256") or "")
        path = str(row.get("file_path") or "")
        if digest and path:
            hash_groups[digest].append(path)
    duplicate_groups = {h: ps for h, ps in hash_groups.items() if len(ps) > 1}

    # Write CSV.
    csv_path = args.out_dir / "corpus_audit_v0.1.csv"
    fieldnames = list(audit_rows[0].keys())
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(audit_rows)

    # Aggregate summary.
    found = [r for r in audit_rows if r["exists"]]
    pass_count = sum(r["integrity_status"] == "PASS" for r in audit_rows)
    warn_count = sum(r["integrity_status"] == "WARN" for r in audit_rows)
    fail_count = sum(r["integrity_status"] == "FAIL" for r in audit_rows)

    total_raw_bytes = sum(int(r["raw_bytes"]) for r in found)
    total_raw_words = sum(int(r["raw_words"]) for r in found)
    total_body_words = sum(int(r["body_words"]) for r in found)
    total_body_chars_tokens = sum(int(r["body_token_est_chars4"]) for r in found)
    total_body_word_tokens = sum(int(r["body_token_est_words133"]) for r in found)

    by_tradition: Dict[str, Dict[str, int]] = defaultdict(
        lambda: {"sources": 0, "body_words": 0, "token_chars4": 0, "token_words133": 0}
    )
    for r in found:
        t = str(r["tradition"] or "unspecified")
        by_tradition[t]["sources"] += 1
        by_tradition[t]["body_words"] += int(r["body_words"])
        by_tradition[t]["token_chars4"] += int(r["body_token_est_chars4"])
        by_tradition[t]["token_words133"] += int(r["body_token_est_words133"])

    generated = datetime.now(timezone.utc).isoformat()

    md_lines = [
        "# Raw Corpus Audit Summary v0.1",
        "",
        f"- Generated (UTC): `{generated}`",
        f"- Audit script version: `{VERSION}`",
        f"- Inventory: `{args.inventory}`",
        f"- Raw corpus root: `{args.raw_dir}`",
        f"- Acquisition manifest: `{args.acquisition_manifest}`"
        + ("" if args.acquisition_manifest.exists() else " **(not found; hash comparison unavailable)**"),
        "",
        "## Integrity overview",
        "",
        f"- Expected sources: **{len(inventory)}**",
        f"- Source files found: **{len(found)}**",
        f"- PASS: **{pass_count}**",
        f"- WARN: **{warn_count}**",
        f"- FAIL: **{fail_count}**",
        f"- Extra/unregistered `.txt` files: **{len(extras)}**",
        f"- Exact duplicate-content groups: **{len(duplicate_groups)}**",
        "",
        "## Corpus volume",
        "",
        f"- Raw bytes: **{total_raw_bytes:,}**",
        f"- Raw words: **{total_raw_words:,}**",
        f"- Gutenberg-body words: **{total_body_words:,}**",
        f"- Estimated body tokens (characters ÷ 4): **{total_body_chars_tokens:,}**",
        f"- Estimated body tokens (words × 1.33): **{total_body_word_tokens:,}**",
        "",
        "> **Token-count warning:** these are model-agnostic estimates, not exact tokenizer counts. "
        "Exact counts must be produced after the model family/tokenizer is selected.",
        "",
        "## Volume by source tradition",
        "",
        "| Tradition | Sources | Body words | Token est. chars/4 | Token est. words×1.33 |",
        "|---|---:|---:|---:|---:|",
    ]

    for tradition, vals in sorted(by_tradition.items()):
        md_lines.append(
            f"| {md_escape(tradition)} | {vals['sources']} | "
            f"{vals['body_words']:,} | {vals['token_chars4']:,} | "
            f"{vals['token_words133']:,} |"
        )

    md_lines.extend([
        "",
        "## Per-source audit",
        "",
        "| Source | Work | Tradition | Integrity | Body words | Token est. chars/4 | "
        "Gutenberg markers | Speaker structure | Stephanus refs | Editorial flags |",
        "|---|---|---|---|---:|---:|---|---|---:|---|",
    ])

    for r in audit_rows:
        markers = (
            ("START✓" if r["gutenberg_start_detected"] else "START✗")
            + " / "
            + ("END✓" if r["gutenberg_end_detected"] else "END✗")
        )
        md_lines.append(
            f"| `{md_escape(r['source_id'])}` | {md_escape(r['work'])} | "
            f"{md_escape(r['tradition'])} | **{r['integrity_status']}** | "
            f"{int(r['body_words']):,} | {int(r['body_token_est_chars4']):,} | "
            f"{markers} | {md_escape(r['speaker_structure'])} | "
            f"{int(r['unique_stephanus_refs']):,} | "
            f"{md_escape(r['editorial_heading_flags'] or '—')} |"
        )

    issue_rows = [r for r in audit_rows if r["integrity_status"] != "PASS"]
    if issue_rows:
        md_lines.extend(["", "## Integrity issues requiring review", ""])
        for r in issue_rows:
            md_lines.append(
                f"- `{r['source_id']}` — **{r['integrity_status']}**: "
                f"{r['integrity_issues'] or 'unspecified issue'}"
            )

    if extras:
        md_lines.extend(["", "## Extra/unregistered raw text files", ""])
        for p in extras:
            md_lines.append(f"- `{p}`")

    if duplicate_groups:
        md_lines.extend(["", "## Exact duplicate-content groups", ""])
        for digest, paths in duplicate_groups.items():
            md_lines.append(f"- SHA-256 `{digest}`")
            for p in paths:
                md_lines.append(f"  - `{p}`")

    md_lines.extend([
        "",
        "## Interpretation rules",
        "",
        "- This audit is **read-only** with respect to `data/sources/raw/`.",
        "- Gutenberg START/END detection defines a *diagnostic body region* only; "
        "no material is deleted automatically.",
        "- Editorial headings are flags for manual normalization review, not proof "
        "that the associated material should be removed.",
        "- Speaker-label detection is heuristic and is not yet a reliable speaker annotation.",
        "- Stephanus-style references are diagnostic signals only. Absence here does not "
        "mean canonical alignment is impossible; alignment can later use Perseus/Scaife.",
        "- DAPT sufficiency must **not** be decided from file count alone. Use corpus "
        "volume, quality, held-out design, and later exact tokenizer counts.",
        "",
        "## Gate to the next stage",
        "",
    ])

    if fail_count:
        md_lines.append(
            "**STOP:** one or more critical integrity failures are present. Resolve them "
            "before corpus normalization."
        )
    else:
        md_lines.append(
            "**READY FOR NORMALIZATION REVIEW:** no critical integrity failure was detected. "
            "Review WARN items and editorial/structure diagnostics before creating normalized copies."
        )

    summary_path = args.out_dir / "corpus_audit_summary_v0.1.md"
    summary_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print("Raw corpus audit complete.")
    print(f"  Expected sources : {len(inventory)}")
    print(f"  Found            : {len(found)}")
    print(f"  PASS / WARN / FAIL: {pass_count} / {warn_count} / {fail_count}")
    print(f"  Body words       : {total_body_words:,}")
    print(
        f"  Token estimates  : {total_body_chars_tokens:,} (chars/4), "
        f"{total_body_word_tokens:,} (words×1.33)"
    )
    print(f"  CSV              : {csv_path}")
    print(f"  Summary          : {summary_path}")

    if args.strict and fail_count:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
