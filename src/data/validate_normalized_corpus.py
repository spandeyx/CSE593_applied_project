#!/usr/bin/env python3
"""
validate_normalized_corpus.py
AI Avatar — Post-Normalization Validation v0.1

Purpose
-------
Validate the 13-source normalized Socratic/Platonic corpus BEFORE it is admitted
to DAPT, RAG, persona-SFT derivation, or final corpus statistics.

This is a read-only QA stage. It does not modify raw or normalized source files.

Validation layers
-----------------
1. File/inventory completeness.
2. Raw-source hash integrity against acquisition and normalization manifests.
3. Normalized-file hash integrity against the normalization output manifest.
4. Approved start/end boundary reproducibility.
5. Deterministic transformation reproducibility.
6. Gutenberg/editorial contamination checks.
7. Text-preservation checks.
8. Editorial-note sidecar checks.
9. Deterministic manual-review samples for boundaries and extracted notes.

Outputs
-------
results/post_normalization_validation/
    validation_results_v0.1.csv
    post_normalization_validation_summary_v0.1.md
    manual_review_checklist_v0.1.csv
    boundary_samples/
        <source_id>__boundary_sample.txt
    note_samples/
        <source_id>__note_sample.txt

Interpretation
--------------
PASS = no automated integrity/reproducibility problem detected.
WARN = no critical corruption detected, but a human review item was flagged.
FAIL = corpus should NOT advance until the issue is resolved.

Important
---------
The note-extraction reproducibility check confirms that normalize_corpus.py
executed the APPROVED rule as specified. It does NOT, by itself, prove that
every extracted note is editorial rather than primary text. That semantic
question is handled by deterministic note sampling and human review.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

VERSION = "0.1"

GUTENBERG_START_RE = re.compile(
    r"^\s*\*{3}\s*START OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?\*{3}\s*$",
    re.IGNORECASE | re.MULTILINE,
)
GUTENBERG_END_RE = re.compile(
    r"^\s*\*{3}\s*END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?\*{3}\s*$",
    re.IGNORECASE | re.MULTILINE,
)

PAREN_NOTE_RE = re.compile(r"^\s*\(\d+\)\s+")
BRACKET_NOTE_RE = re.compile(r"^\s*\[Footnote\s+\d+\s*:", re.IGNORECASE)
WORD_RE = re.compile(r"\b[\w]+(?:[’'\-][\w]+)*\b", re.UNICODE)

# These are diagnostics only. A heading can occur legitimately inside a work.
# We only inspect the beginning of the normalized text for likely residual
# prefatory matter.
FRONT_MATTER_RE = re.compile(
    r"(?im)^\s*(CONTENTS?|PREFACE|INTRODUCTION|INTRODUCTORY\s+(?:NOTE|REMARKS?)|"
    r"ADVERTISEMENT|TRANSLATOR'?S\s+(?:PREFACE|INTRODUCTION))\s*$"
)

GUTENBERG_BOILERPLATE_RE = re.compile(
    r"project gutenberg|www\.gutenberg\.org|gutenberg-tm",
    re.IGNORECASE,
)

CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
SPEAKER_LABEL_RE = re.compile(
    r"(?m)^\s*([A-Z][A-Za-zÀ-ÖØ-öø-ÿ'’\-]{1,24}"
    r"(?:\s+[A-Z][A-Za-zÀ-ÖØ-öø-ÿ'’\-]{1,24}){0,2})[.:]\s+"
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Validate the normalized AI Avatar source corpus."
    )
    p.add_argument("--raw-dir", type=Path, default=Path("data/sources/raw"))
    p.add_argument(
        "--normalized-dir",
        type=Path,
        default=Path("data/sources/normalized"),
    )
    p.add_argument(
        "--inventory",
        type=Path,
        default=Path("data/sources/manifests/source_inventory_v0.1.csv"),
    )
    p.add_argument(
        "--acquisition-manifest",
        type=Path,
        default=Path("data/sources/manifests/acquisition_manifest_v0.1.csv"),
    )
    p.add_argument(
        "--normalization-rules",
        type=Path,
        default=Path("data/sources/manifests/normalization_manifest_v0.1.csv"),
    )
    p.add_argument(
        "--normalization-output-manifest",
        type=Path,
        default=Path(
            "results/normalization/normalization_output_manifest_v0.1.csv"
        ),
    )
    p.add_argument(
        "--out-dir",
        type=Path,
        default=Path("results/post_normalization_validation"),
    )
    p.add_argument(
        "--strict",
        action="store_true",
        help="Return non-zero if any automated validation FAIL occurs.",
    )
    return p.parse_args()


def load_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(path)
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def map_by_source(rows: List[Dict[str, str]]) -> Dict[str, Dict[str, str]]:
    result = {}
    for row in rows:
        sid = (row.get("source_id") or "").strip()
        if not sid:
            continue
        if sid in result:
            raise RuntimeError(f"Duplicate source_id in manifest: {sid}")
        result[sid] = row
    return result


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def decode_bytes(payload: bytes) -> Tuple[str, str]:
    for enc in ("utf-8-sig", "utf-8", "cp1252"):
        try:
            return payload.decode(enc), enc
        except UnicodeDecodeError:
            pass
    raise UnicodeError("Unable to decode source safely with approved encodings.")


def word_count(text: str) -> int:
    return len(WORD_RE.findall(text))


def find_source(raw_dir: Path, source_id: str) -> Optional[Path]:
    matches = list(raw_dir.rglob(f"{source_id}.txt"))
    if len(matches) == 1:
        return matches[0]
    return None


def normalized_path(normalized_dir: Path, source_id: str) -> Path:
    return normalized_dir / f"{source_id}.txt"


def extract_gutenberg_body(text: str, sid: str) -> str:
    starts = list(GUTENBERG_START_RE.finditer(text))
    ends = list(GUTENBERG_END_RE.finditer(text))
    if len(starts) != 1 or len(ends) != 1:
        raise RuntimeError(
            f"{sid}: expected exactly one Gutenberg START/END marker, "
            f"got {len(starts)}/{len(ends)}"
        )
    if ends[0].start() <= starts[0].end():
        raise RuntimeError(f"{sid}: Gutenberg END occurs before START.")
    return text[starts[0].end():ends[0].start()]


def unique_boundary(text: str, pattern: str, sid: str, label: str) -> re.Match:
    try:
        rx = re.compile(pattern, re.MULTILINE)
    except re.error as exc:
        raise RuntimeError(f"{sid}: invalid {label} regex: {exc}") from exc
    matches = list(rx.finditer(text))
    if len(matches) != 1:
        raise RuntimeError(
            f"{sid}: approved {label} boundary must match exactly once; "
            f"matched {len(matches)}."
        )
    return matches[0]


def normalize_whitespace_minimally(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.splitlines()]
    text = "\n".join(lines).strip()
    text = re.sub(r"\n[ \t]*\n(?:[ \t]*\n)+", "\n\n", text)
    return text + "\n"


def split_paragraphs_preserve(text: str) -> List[str]:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return re.split(r"\n\s*\n", text)


def apply_note_rule_for_reproducibility(text: str) -> Tuple[str, List[str]]:
    kept = []
    notes = []
    for para in split_paragraphs_preserve(text):
        stripped = para.strip()
        if not stripped:
            continue
        if PAREN_NOTE_RE.match(stripped) or BRACKET_NOTE_RE.match(stripped):
            notes.append(stripped)
        else:
            cleaned = "\n".join(
                line.rstrip() for line in para.strip("\n").splitlines()
            )
            kept.append(cleaned)
    return "\n\n".join(kept).strip() + "\n", notes


def selected_raw_region(
    raw_text: str, rule: Dict[str, str], sid: str
) -> Tuple[str, str, str]:
    body = extract_gutenberg_body(raw_text, sid)
    start = unique_boundary(body, rule["start_anchor_regex"], sid, "start")
    selected = body[start.start():]

    end_mode = (rule.get("end_mode") or "gutenberg_body_end").strip()
    end_anchor_text = ""

    if end_mode == "before_anchor":
        end_pattern = (rule.get("end_anchor_regex") or "").strip()
        end = unique_boundary(selected, end_pattern, sid, "end")
        end_anchor_text = end.group(0)
        selected = selected[:end.start()]
    elif end_mode != "gutenberg_body_end":
        raise RuntimeError(f"{sid}: unsupported end_mode={end_mode!r}")

    return selected, start.group(0), end_anchor_text


def exact_transformation_expected(
    selected: str, extract_notes: bool
) -> Tuple[str, List[str]]:
    if extract_notes:
        return apply_note_rule_for_reproducibility(selected)
    return normalize_whitespace_minimally(selected), []


def token_sequence_is_subsequence(normalized: str, selected_raw: str) -> bool:
    """
    Independent word-order preservation check.

    Every normalized word token must appear in selected raw source in the same
    order. Raw editorial-note tokens may be skipped. This catches inserted or
    reordered textual material independently of byte/hash checks.
    """
    norm_tokens = [m.group(0).casefold() for m in WORD_RE.finditer(normalized)]
    raw_tokens = [m.group(0).casefold() for m in WORD_RE.finditer(selected_raw)]

    j = 0
    for token in raw_tokens:
        if j < len(norm_tokens) and token == norm_tokens[j]:
            j += 1
    return j == len(norm_tokens)


def parse_note_sidecar(path: Path) -> List[str]:
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    return [
        block.strip()
        for block in re.split(r"\n\s*--- NOTE ---\s*\n", text)
        if block.strip()
    ]


def note_flags(note: str) -> List[str]:
    flags = []
    wc = word_count(note)

    if not (PAREN_NOTE_RE.match(note) or BRACKET_NOTE_RE.match(note)):
        flags.append("unexpected_note_prefix")

    if wc >= 150:
        flags.append("long_note_150plus_words")

    if SPEAKER_LABEL_RE.search(note):
        flags.append("contains_speaker_label")

    if re.search(r"(?im)^\s*(BOOK|CHAPTER)\s+[IVXLCDM0-9]+", note):
        flags.append("contains_book_or_chapter_heading")

    if CONTROL_RE.search(note) or "\ufffd" in note:
        flags.append("encoding_or_control_character")

    return flags


def deterministic_sample_indices(n: int) -> List[int]:
    if n <= 0:
        return []
    candidates = {
        0,
        1,
        2,
        max(0, n // 2 - 1),
        n // 2,
        min(n - 1, n // 2 + 1),
        max(0, n - 3),
        max(0, n - 2),
        n - 1,
    }
    return sorted(i for i in candidates if 0 <= i < n)


def write_boundary_sample(
    path: Path,
    sid: str,
    start_anchor: str,
    end_mode: str,
    end_anchor: str,
    selected: str,
    normalized: str,
) -> None:
    selected_clean = selected.replace("\r\n", "\n").replace("\r", "\n")
    normalized_clean = normalized.replace("\r\n", "\n").replace("\r", "\n")

    def head(s: str, n: int = 1800) -> str:
        return s[:n]

    def tail(s: str, n: int = 1800) -> str:
        return s[-n:]

    content = [
        f"SOURCE: {sid}",
        "",
        "=== APPROVED START ANCHOR MATCH ===",
        start_anchor,
        "",
        "=== SELECTED RAW REGION — FIRST ~1800 CHARACTERS ===",
        head(selected_clean),
        "",
        "=== NORMALIZED TEXT — FIRST ~1800 CHARACTERS ===",
        head(normalized_clean),
        "",
        "=== END MODE ===",
        end_mode,
        "",
        "=== APPROVED END ANCHOR MATCH (if applicable) ===",
        end_anchor or "[Gutenberg body end]",
        "",
        "=== SELECTED RAW REGION — LAST ~1800 CHARACTERS ===",
        tail(selected_clean),
        "",
        "=== NORMALIZED TEXT — LAST ~1800 CHARACTERS ===",
        tail(normalized_clean),
        "",
        "MANUAL REVIEW:",
        "[ ] Start boundary is semantically correct.",
        "[ ] End boundary is semantically correct.",
        "[ ] No translator/editorial introduction remains at the start.",
        "[ ] No primary-text conclusion was accidentally removed.",
        "",
    ]
    path.write_text("\n".join(content), encoding="utf-8")


def write_note_sample(
    path: Path,
    sid: str,
    notes: List[str],
    suspicious: List[Tuple[int, List[str]]],
) -> None:
    chosen = set(deterministic_sample_indices(len(notes)))

    # Also force all suspicious blocks into the review sample, capped at 25
    # additional blocks so reports remain usable.
    for idx, _flags in suspicious[:25]:
        chosen.add(idx)

    lines = [
        f"SOURCE: {sid}",
        f"TOTAL EXTRACTED NOTE BLOCKS: {len(notes)}",
        f"SUSPICIOUS BLOCKS FLAGGED: {len(suspicious)}",
        "",
        "The sample is deterministic: beginning, middle, end, plus flagged blocks.",
        "Human review should judge whether each sampled block is genuinely",
        "translator/editorial apparatus rather than primary philosophical text.",
        "",
    ]

    flag_lookup = {idx: flags for idx, flags in suspicious}

    for idx in sorted(chosen):
        note = notes[idx]
        flags = flag_lookup.get(idx, [])
        lines.extend(
            [
                "=" * 78,
                f"NOTE INDEX: {idx + 1} / {len(notes)}",
                f"WORDS: {word_count(note)}",
                f"FLAGS: {', '.join(flags) if flags else 'none'}",
                "-" * 78,
                note,
                "",
                "MANUAL DECISION: [ ] editorial  [ ] primary text  [ ] uncertain",
                "",
            ]
        )

    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    args = parse_args()

    required = [
        args.inventory,
        args.acquisition_manifest,
        args.normalization_rules,
        args.normalization_output_manifest,
    ]
    missing = [p for p in required if not p.exists()]
    if missing:
        for p in missing:
            print(f"ERROR: required file missing: {p}", file=sys.stderr)
        return 2

    inventory = map_by_source(load_csv(args.inventory))
    acquisition = map_by_source(load_csv(args.acquisition_manifest))
    rules = map_by_source(load_csv(args.normalization_rules))
    output = map_by_source(load_csv(args.normalization_output_manifest))

    expected_ids = set(inventory)
    manifest_sets = {
        "acquisition": set(acquisition),
        "normalization_rules": set(rules),
        "normalization_output": set(output),
    }

    args.out_dir.mkdir(parents=True, exist_ok=True)
    boundary_dir = args.out_dir / "boundary_samples"
    note_dir = args.out_dir / "note_samples"
    boundary_dir.mkdir(parents=True, exist_ok=True)
    note_dir.mkdir(parents=True, exist_ok=True)

    results = []
    checklist = []

    for sid in sorted(expected_ids):
        author = inventory[sid].get("author", "")
        work = inventory[sid].get("work", "")
        tradition = inventory[sid].get("tradition", "")

        failures: List[str] = []
        warnings: List[str] = []

        raw = find_source(args.raw_dir, sid)
        norm = normalized_path(args.normalized_dir, sid)

        if sid not in acquisition:
            failures.append("missing from acquisition manifest")
        if sid not in rules:
            failures.append("missing from normalization rules manifest")
        if sid not in output:
            failures.append("missing from normalization output manifest")
        if raw is None:
            failures.append("raw source missing or ambiguous")
        if not norm.exists():
            failures.append("normalized source missing")

        # Defaults for report.
        raw_hash = ""
        norm_hash = ""
        raw_hash_ok = False
        output_raw_hash_ok = False
        norm_hash_ok = False
        start_boundary_ok = False
        end_boundary_ok = False
        reconstruction_ok = False
        word_order_preserved = False
        gutenberg_boilerplate_found = False
        front_matter_heading_found = False
        replacement_or_control_found = False
        normalized_words = 0
        reported_words = 0
        selected_raw_words = 0
        retention_ratio = 0.0
        note_blocks_reported = 0
        note_blocks_sidecar = 0
        note_blocks_reconstructed = 0
        suspicious_note_blocks = 0
        note_sidecar_reproducible = True
        boundary_sample_path = ""
        note_sample_path = ""

        if not failures:
            try:
                rule = rules[sid]
                outrow = output[sid]
                acqrow = acquisition[sid]

                if (rule.get("review_status") or "").strip() != "APPROVED_v0.1":
                    failures.append("normalization rule is not APPROVED_v0.1")

                raw_payload = raw.read_bytes()
                raw_text, _raw_encoding = decode_bytes(raw_payload)
                normalized_text = norm.read_text(encoding="utf-8")

                raw_hash = sha256_file(raw)
                norm_hash = sha256_file(norm)

                expected_acq_hash = (acqrow.get("sha256") or "").strip().lower()
                expected_output_raw_hash = (
                    outrow.get("raw_sha256") or ""
                ).strip().lower()
                expected_norm_hash = (
                    outrow.get("normalized_sha256") or ""
                ).strip().lower()

                raw_hash_ok = bool(expected_acq_hash) and (
                    raw_hash.lower() == expected_acq_hash
                )
                output_raw_hash_ok = bool(expected_output_raw_hash) and (
                    raw_hash.lower() == expected_output_raw_hash
                )
                norm_hash_ok = bool(expected_norm_hash) and (
                    norm_hash.lower() == expected_norm_hash
                )

                if not raw_hash_ok:
                    failures.append("raw SHA-256 mismatch vs acquisition manifest")
                if not output_raw_hash_ok:
                    failures.append("raw SHA-256 mismatch vs normalization output manifest")
                if not norm_hash_ok:
                    failures.append("normalized SHA-256 mismatch vs output manifest")

                selected, start_anchor, end_anchor = selected_raw_region(
                    raw_text, rule, sid
                )
                selected_raw_words = word_count(selected)

                # Strong start-boundary check: the normalized file should begin
                # with the approved start anchor, allowing only leading whitespace.
                start_rx = re.compile(rule["start_anchor_regex"], re.MULTILINE)
                start_match = start_rx.search(normalized_text[:5000])
                start_boundary_ok = bool(
                    start_match and not normalized_text[:start_match.start()].strip()
                )
                if not start_boundary_ok:
                    failures.append(
                        "normalized file does not begin at approved start boundary"
                    )

                end_mode = (rule.get("end_mode") or "gutenberg_body_end").strip()
                if end_mode == "before_anchor":
                    # selected_raw_region already proves the end anchor matched once
                    # and the selected primary region ends before it.
                    end_boundary_ok = bool(end_anchor)
                else:
                    end_boundary_ok = end_mode == "gutenberg_body_end"
                if not end_boundary_ok:
                    failures.append("approved end boundary was not reproducible")

                extract_notes = (
                    (rule.get("extract_editorial_notes") or "").strip().lower()
                    == "yes"
                )
                expected_primary, expected_notes = exact_transformation_expected(
                    selected, extract_notes
                )

                reconstruction_ok = normalized_text == expected_primary
                if not reconstruction_ok:
                    failures.append(
                        "normalized text does not exactly reproduce approved "
                        "deterministic transformation"
                    )

                # Independent preservation check.
                word_order_preserved = token_sequence_is_subsequence(
                    normalized_text, selected
                )
                if not word_order_preserved:
                    failures.append(
                        "normalized words are not an in-order subsequence of selected raw source"
                    )

                gutenberg_boilerplate_found = bool(
                    GUTENBERG_BOILERPLATE_RE.search(normalized_text)
                )
                if gutenberg_boilerplate_found:
                    failures.append("Project Gutenberg boilerplate remains in normalized text")

                front_probe = normalized_text[:4000]
                front_matter_heading_found = bool(FRONT_MATTER_RE.search(front_probe))
                if front_matter_heading_found:
                    warnings.append(
                        "possible residual front-matter heading near normalized start"
                    )

                replacement_or_control_found = bool(
                    "\ufffd" in normalized_text or CONTROL_RE.search(normalized_text)
                )
                if replacement_or_control_found:
                    failures.append("replacement/control character detected")

                normalized_words = word_count(normalized_text)
                try:
                    reported_words = int(float(outrow.get("normalized_words") or 0))
                except ValueError:
                    reported_words = 0
                if normalized_words != reported_words:
                    failures.append(
                        f"normalized word count mismatch: actual={normalized_words}, "
                        f"manifest={reported_words}"
                    )

                retention_ratio = (
                    normalized_words / selected_raw_words
                    if selected_raw_words
                    else 0.0
                )

                try:
                    note_blocks_reported = int(
                        float(outrow.get("editorial_note_blocks_extracted") or 0)
                    )
                except ValueError:
                    note_blocks_reported = 0

                note_blocks_reconstructed = len(expected_notes)

                notes_path_value = (outrow.get("editorial_notes_path") or "").strip()
                notes_path = Path(notes_path_value) if notes_path_value else None

                # If the recorded path is relative, it should resolve from repo root.
                sidecar_notes: List[str] = []
                if notes_path:
                    if not notes_path.exists():
                        failures.append(
                            f"recorded editorial note sidecar missing: {notes_path}"
                        )
                        note_sidecar_reproducible = False
                    else:
                        sidecar_notes = parse_note_sidecar(notes_path)

                note_blocks_sidecar = len(sidecar_notes)

                if note_blocks_reported != note_blocks_reconstructed:
                    failures.append(
                        f"note count mismatch: manifest={note_blocks_reported}, "
                        f"reconstructed={note_blocks_reconstructed}"
                    )
                    note_sidecar_reproducible = False

                if note_blocks_reported:
                    if note_blocks_sidecar != note_blocks_reported:
                        failures.append(
                            f"note sidecar block count mismatch: sidecar={note_blocks_sidecar}, "
                            f"manifest={note_blocks_reported}"
                        )
                        note_sidecar_reproducible = False

                    if sidecar_notes and sidecar_notes != expected_notes:
                        failures.append(
                            "editorial note sidecar does not exactly reproduce "
                            "the note blocks implied by approved rule"
                        )
                        note_sidecar_reproducible = False

                    suspicious = []
                    for idx, note in enumerate(sidecar_notes):
                        flags = note_flags(note)
                        if flags:
                            suspicious.append((idx, flags))

                    suspicious_note_blocks = len(suspicious)
                    if suspicious_note_blocks:
                        warnings.append(
                            f"{suspicious_note_blocks} extracted note block(s) flagged "
                            "for manual semantic review"
                        )

                    note_sample = note_dir / f"{sid}__note_sample.txt"
                    write_note_sample(note_sample, sid, sidecar_notes, suspicious)
                    note_sample_path = str(note_sample)

                    checklist.append(
                        {
                            "source_id": sid,
                            "review_item": "editorial_note_sample",
                            "artifact": str(note_sample),
                            "manual_status": "TODO",
                            "review_question": (
                                "Are sampled extracted blocks genuinely translator/editorial "
                                "notes rather than primary philosophical text?"
                            ),
                            "reviewer_notes": "",
                        }
                    )

                boundary_sample = boundary_dir / f"{sid}__boundary_sample.txt"
                write_boundary_sample(
                    boundary_sample,
                    sid,
                    start_anchor,
                    end_mode,
                    end_anchor,
                    selected,
                    normalized_text,
                )
                boundary_sample_path = str(boundary_sample)

                checklist.extend(
                    [
                        {
                            "source_id": sid,
                            "review_item": "start_boundary",
                            "artifact": str(boundary_sample),
                            "manual_status": "TODO",
                            "review_question": (
                                "Does the normalized source begin at the actual "
                                "philosophical work, with prefatory editorial matter excluded?"
                            ),
                            "reviewer_notes": "",
                        },
                        {
                            "source_id": sid,
                            "review_item": "end_boundary",
                            "artifact": str(boundary_sample),
                            "manual_status": "TODO",
                            "review_question": (
                                "Does the normalized source preserve the complete ending "
                                "of the philosophical work without trailing editorial apparatus?"
                            ),
                            "reviewer_notes": "",
                        },
                    ]
                )

            except Exception as exc:
                failures.append(f"validation exception: {exc!r}")

        if failures:
            status = "FAIL"
        elif warnings:
            status = "WARN"
        else:
            status = "PASS"

        results.append(
            {
                "source_id": sid,
                "author": author,
                "work": work,
                "tradition": tradition,
                "status": status,
                "raw_sha256_matches_acquisition": raw_hash_ok,
                "raw_sha256_matches_normalization_output": output_raw_hash_ok,
                "normalized_sha256_matches_output": norm_hash_ok,
                "start_boundary_reproduced": start_boundary_ok,
                "end_boundary_reproduced": end_boundary_ok,
                "deterministic_transformation_reproduced": reconstruction_ok,
                "normalized_words_preserve_raw_order": word_order_preserved,
                "gutenberg_boilerplate_found": gutenberg_boilerplate_found,
                "possible_front_matter_heading_found": front_matter_heading_found,
                "replacement_or_control_character_found": replacement_or_control_found,
                "selected_raw_words": selected_raw_words,
                "normalized_words": normalized_words,
                "retention_ratio_after_approved_selection": round(retention_ratio, 6),
                "editorial_note_blocks_reported": note_blocks_reported,
                "editorial_note_blocks_reconstructed": note_blocks_reconstructed,
                "editorial_note_blocks_in_sidecar": note_blocks_sidecar,
                "suspicious_note_blocks": suspicious_note_blocks,
                "note_sidecar_reproducible": note_sidecar_reproducible,
                "boundary_sample": boundary_sample_path,
                "note_sample": note_sample_path,
                "warnings": "; ".join(warnings),
                "failures": "; ".join(failures),
            }
        )

    # Global inventory/manifest coverage.
    global_failures = []
    for name, ids in manifest_sets.items():
        missing_ids = sorted(expected_ids - ids)
        extra_ids = sorted(ids - expected_ids)
        if missing_ids:
            global_failures.append(
                f"{name} missing source IDs: {', '.join(missing_ids)}"
            )
        if extra_ids:
            global_failures.append(
                f"{name} contains unregistered source IDs: {', '.join(extra_ids)}"
            )

    # Extra normalized files are worth surfacing.
    registered_norm = {
        normalized_path(args.normalized_dir, sid).resolve() for sid in expected_ids
    }
    actual_norm = {
        p.resolve()
        for p in args.normalized_dir.glob("*.txt")
        if p.is_file()
    }
    extra_normalized = sorted(actual_norm - registered_norm)
    if extra_normalized:
        global_failures.append(
            "unregistered normalized text files: "
            + ", ".join(str(p) for p in extra_normalized)
        )

    # Write detailed CSV.
    results_path = args.out_dir / "validation_results_v0.1.csv"
    with results_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    checklist_path = args.out_dir / "manual_review_checklist_v0.1.csv"
    checklist_fields = [
        "source_id",
        "review_item",
        "artifact",
        "manual_status",
        "review_question",
        "reviewer_notes",
    ]
    with checklist_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=checklist_fields)
        writer.writeheader()
        writer.writerows(checklist)

    pass_count = sum(r["status"] == "PASS" for r in results)
    warn_count = sum(r["status"] == "WARN" for r in results)
    fail_count = sum(r["status"] == "FAIL" for r in results)
    total_words = sum(int(r["normalized_words"]) for r in results)
    total_notes = sum(int(r["editorial_note_blocks_reported"]) for r in results)
    total_suspicious_notes = sum(int(r["suspicious_note_blocks"]) for r in results)

    summary = [
        "# Post-Normalization Validation Summary v0.1",
        "",
        f"- Generated (UTC): `{datetime.now(timezone.utc).isoformat()}`",
        f"- Validator version: `{VERSION}`",
        f"- Expected sources: **{len(expected_ids)}**",
        f"- PASS / WARN / FAIL: **{pass_count} / {warn_count} / {fail_count}**",
        f"- Global manifest/inventory failures: **{len(global_failures)}**",
        f"- Validated normalized words: **{total_words:,}**",
        f"- Editorial note blocks reported: **{total_notes:,}**",
        f"- Extracted note blocks automatically flagged for semantic review: "
        f"**{total_suspicious_notes:,}**",
        "",
        "## Automated validation",
        "",
        "| Source | Work | Status | Hashes | Boundaries | Reconstruction | "
        "Word order | Notes | Flags |",
        "|---|---|---|---|---|---|---|---:|---|",
    ]

    for r in results:
        hashes = (
            "✓"
            if (
                r["raw_sha256_matches_acquisition"]
                and r["raw_sha256_matches_normalization_output"]
                and r["normalized_sha256_matches_output"]
            )
            else "✗"
        )
        bounds = (
            "✓"
            if r["start_boundary_reproduced"] and r["end_boundary_reproduced"]
            else "✗"
        )
        recon = "✓" if r["deterministic_transformation_reproduced"] else "✗"
        order = "✓" if r["normalized_words_preserve_raw_order"] else "✗"
        flags = "; ".join(
            x for x in [str(r["warnings"]), str(r["failures"])] if x
        ) or "—"

        summary.append(
            f"| `{r['source_id']}` | {r['work']} | **{r['status']}** | "
            f"{hashes} | {bounds} | {recon} | {order} | "
            f"{int(r['editorial_note_blocks_reported']):,} | {flags} |"
        )

    if global_failures:
        summary.extend(["", "## Global failures", ""])
        summary.extend(f"- {item}" for item in global_failures)

    summary.extend(
        [
            "",
            "## Manual semantic review still required",
            "",
            "Automated PASS does **not** freeze the corpus. Before admission to downstream "
            "datasets, a human must review:",
            "",
            "1. The start and end boundary sample for each of the 13 works.",
            "2. The deterministic extracted-note samples for every source with note blocks.",
            "3. Every automatically flagged suspicious note block included in those samples.",
            "",
            f"Checklist: `{checklist_path}`",
            "",
            "## Gate",
            "",
        ]
    )

    if fail_count or global_failures:
        summary.append(
            "**STOP:** automated integrity/reproducibility validation failed. "
            "Resolve all FAIL items before manual semantic approval."
        )
    else:
        summary.append(
            "**AUTOMATED GATE PASSED:** no critical automated failure was detected. "
            "Complete the manual boundary/note review before declaring normalized "
            "corpus v0.1 verified."
        )

    summary_path = args.out_dir / "post_normalization_validation_summary_v0.1.md"
    summary_path.write_text("\n".join(summary) + "\n", encoding="utf-8")

    print("Post-normalization validation complete.")
    print(f"  Expected sources : {len(expected_ids)}")
    print(f"  PASS / WARN / FAIL: {pass_count} / {warn_count} / {fail_count}")
    print(f"  Normalized words : {total_words:,}")
    print(f"  Note blocks      : {total_notes:,}")
    print(f"  Suspicious notes : {total_suspicious_notes:,}")
    print(f"  Results          : {results_path}")
    print(f"  Summary          : {summary_path}")
    print(f"  Manual checklist : {checklist_path}")
    print(f"  Boundary samples : {boundary_dir}")
    print(f"  Note samples     : {note_dir}")

    if args.strict and (fail_count or global_failures):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
