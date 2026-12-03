#!/usr/bin/env python3
"""
Build the blind C0 human-calibration review sheet for P1A Evidence v0.5.2.

Implements the frozen P1A Evidence v0.5.2 Semantic-Support Gate Protocol v0.1.
This generator intentionally exposes only information permitted to a human reviewer
at the initial C0 state. It does NOT expose prior model labels, rankings, support
reasons, recurrence fields, structural-validation verdicts, or downstream decisions.

Outputs
-------
1) A randomized Markdown review sheet for C0 passage-level labeling.
2) A CSV judgment template keyed to the randomized review-item IDs.
3) An audit metadata JSON recording hashes, seed, and item-order mapping.

Important: The theme-level overclaim review is NOT performed in this sheet. It comes
only after passage-level semantic judgments and recurrence episodes are established.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROTOCOL_VERSION = "P1A_evidence_v0.5.2_protocol_v0.1"
PROTOCOL_FILENAME = "p1a_evidence_v0_5_2_semantic_support_protocol_v0_1.md"
EXPECTED_PROTOCOL_SHA256 = "653ebfd6f48fdf13637b7dd5ac7038aee599d7c83bc9c5ecae1e5b534e2dc300"

SEMANTIC_LABELS = (
    "DIRECT_SUPPORT",
    "QUALIFIED_SUPPORT",
    "CONTEXT_REQUIRED",
    "CHALLENGES",
    "RELATED_ONLY",
    "NO_SUPPORT",
)

CONTEXT_REASON_CODES = (
    "ANAPHORA_DEIXIS",
    "ELLIPTICAL_REPLY",
    "ARGUMENT_DEPENDENCY",
    "SPEAKER_QUOTATION_AMBIGUITY",
    "CHUNK_BOUNDARY_TRUNCATION",
    "LOCAL_DISCOURSE_DEPENDENCY",
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument(
        "--items",
        type=Path,
        default=Path(
            "data/corpus_structure/semantic_support/"
            "p1a_semantic_support_items_v0.5.2_calibration_smoke.jsonl"
        ),
        help="Frozen 41-item calibration manifest produced by the v0.5.2 runner.",
    )
    p.add_argument(
        "--batches",
        type=Path,
        default=Path(
            "data/corpus_structure/themes/batches/"
            "theme_mapping_batches_v0.1.jsonl"
        ),
        help="Canonical source-passage batches used to resolve target text.",
    )
    p.add_argument(
        "--protocol",
        type=Path,
        default=Path("docs/methods") / PROTOCOL_FILENAME,
    )
    p.add_argument(
        "--out-dir",
        type=Path,
        default=Path("results/corpus_structure/human_calibration_v0.5.2"),
    )
    p.add_argument(
        "--human-reference-dir",
        type=Path,
        default=Path(
            "data/corpus_structure/semantic_support/human_reference"
        ),
    )
    p.add_argument(
        "--run-tag",
        default="calibration_smoke",
    )
    p.add_argument(
        "--seed",
        type=int,
        default=20261114,
        help="Deterministic shuffle seed. Record and freeze it; do not reshuffle after reviewing outputs.",
    )
    p.add_argument("--overwrite", action="store_true")
    return p.parse_args()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def file_sha256(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                raise RuntimeError(f"Invalid JSONL at {path}:{line_no}: {e}") from e
            if not isinstance(obj, dict):
                raise RuntimeError(f"Expected JSON object at {path}:{line_no}")
            rows.append(obj)
    return rows


def build_passage_map(batch_rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    passages: dict[str, dict[str, Any]] = {}
    for batch in batch_rows:
        source_id = str(batch.get("source_id", ""))
        work = str(batch.get("work", ""))
        for p in batch.get("passages", []):
            if not isinstance(p, dict):
                continue
            pid = str(p.get("passage_id", ""))
            if not pid:
                raise RuntimeError("A passage is missing passage_id")
            if pid in passages:
                raise RuntimeError(f"Duplicate canonical passage_id across batches: {pid}")
            text = str(p.get("text", ""))
            passages[pid] = {
                "passage_id": pid,
                "text": text,
                "source_id": str(p.get("source_id") or source_id),
                "work": str(p.get("work") or work),
                "speaker": p.get("speaker"),
            }
    return passages


def fail_if_exists(paths: list[Path], overwrite: bool) -> None:
    existing = [str(p) for p in paths if p.exists()]
    if existing and not overwrite:
        joined = "\n".join(existing)
        raise FileExistsError(
            "Refusing to overwrite existing review artifacts. "
            "Use --overwrite only for an intentional rerun:\n" + joined
        )


def validate_inputs(
    items: list[dict[str, Any]],
    passages: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    required = {
        "item_id",
        "candidate_id",
        "source_id",
        "work",
        "candidate_theme_label",
        "candidate_definition",
        "target_passage_id",
        "target_text_sha256",
    }

    seen_item_ids: set[str] = set()
    sanitized: list[dict[str, Any]] = []

    for idx, item in enumerate(items, 1):
        missing = sorted(k for k in required if not item.get(k))
        if missing:
            raise RuntimeError(f"Item {idx} missing required fields: {missing}")

        item_id = str(item["item_id"])
        if item_id in seen_item_ids:
            raise RuntimeError(f"Duplicate item_id: {item_id}")
        seen_item_ids.add(item_id)

        pid = str(item["target_passage_id"])
        if pid not in passages:
            raise RuntimeError(f"Unknown target_passage_id for {item_id}: {pid}")

        canonical = passages[pid]
        observed_hash = sha256_text(canonical["text"])
        expected_hash = str(item["target_text_sha256"])
        if observed_hash != expected_hash:
            raise RuntimeError(
                f"Target-text hash mismatch for {item_id} / {pid}: "
                f"expected {expected_hash}, observed {observed_hash}"
            )

        # Strong blinding: construct a fresh object from the explicit allow-list.
        # Nothing else in the original item record is propagated to the reviewer.
        sanitized.append(
            {
                "item_id": item_id,
                "candidate_id": str(item["candidate_id"]),
                "source_id": str(item["source_id"]),
                "work": str(item["work"]),
                "candidate_theme_label": str(item["candidate_theme_label"]),
                "candidate_definition": str(item["candidate_definition"]),
                "target_passage_id": pid,
                "target_text_sha256": expected_hash,
                "target_text": canonical["text"],
                "speaker": canonical.get("speaker"),
            }
        )

    return sanitized


def write_review_sheet(path: Path, ordered: list[dict[str, Any]], seed: int) -> None:
    lines: list[str] = []
    lines += [
        "# P1A Evidence v0.5.2 — Blind Human Calibration Review Sheet (C0)",
        "",
        f"- Protocol: `{PROTOCOL_VERSION}`",
        "- Purpose: calibration of the frozen six-way semantic-support rubric.",
        "- Context state: **C0 — target passage only**.",
        f"- Randomized item order seed: `{seed}`",
        "- This is a development/calibration set, not held-out confirmatory evidence.",
        "",
        "## Reviewer instructions",
        "",
        "Judge only whether the **TARGET passage** provides an evidentiary relation to the frozen theme as written.",
        "Do not use outside philosophical knowledge to rescue or strengthen the theme.",
        "Do not infer a settled Socratic/Platonic doctrine merely because an issue is discussed.",
        "",
        "Choose exactly one first-pass label:",
        "",
        "- `DIRECT_SUPPORT` — clear affirmative evidence for the theme substantially as written.",
        "- `QUALIFIED_SUPPORT` — genuine support only for a narrower, conditional, partial, or more cautious version.",
        "- `CONTEXT_REQUIRED` — the relation cannot responsibly be determined because necessary local discourse information is missing.",
        "- `CHALLENGES` — materially contradicts, undermines, limits, or supplies counterevidence against the theme.",
        "- `RELATED_ONLY` — topically related but neither materially supports nor challenges the theme.",
        "- `NO_SUPPORT` — no meaningful evidentiary relationship to the theme.",
        "",
        "Label precedence: `CONTEXT_REQUIRED` → `CHALLENGES` → `DIRECT_SUPPORT` → `QUALIFIED_SUPPORT` → `RELATED_ONLY` → `NO_SUPPORT`.",
        "",
        "If and only if you select `CONTEXT_REQUIRED`, record exactly one reason code:",
        "`ANAPHORA_DEIXIS`, `ELLIPTICAL_REPLY`, `ARGUMENT_DEPENDENCY`, `SPEAKER_QUOTATION_AMBIGUITY`, `CHUNK_BOUNDARY_TRUNCATION`, or `LOCAL_DISCOURSE_DEPENDENCY`.",
        "",
        "Do **not** request context merely because more text might make the theme easier to support. C1 context will be generated separately only for valid `CONTEXT_REQUIRED` cases.",
        "",
        "For `DIRECT_SUPPORT` or `QUALIFIED_SUPPORT`, assign a provisional episode identifier only if you can do so without seeing additional passages; otherwise leave it blank for the recurrence-consolidation stage.",
        "",
        "The theme-level overclaim test is deliberately **not** part of this C0 sheet. It will be performed only after passage-level judgments and recurrence episodes are established.",
        "",
        "---",
        "",
    ]

    for i, item in enumerate(ordered, 1):
        key = f"H{i:03d}"
        lines += [
            f"## {key}",
            "",
            f"- Work: **{item['work']}**",
            f"- Source ID: `{item['source_id']}`",
            f"- Target passage ID: `{item['target_passage_id']}`",
            f"- Theme: **{item['candidate_theme_label']}**",
            "",
            f"**Frozen definition:** {item['candidate_definition']}",
            "",
            "### TARGET passage",
            "",
            "```text",
            item["target_text"].rstrip(),
            "```",
            "",
            "### Human decision",
            "",
            "- Semantic label: `UNREVIEWED`",
            "- Context reason code: `NONE`",
            "- Provisional episode ID: `NONE`",
            "- Review note:",
            "",
            "---",
            "",
        ]

    path.write_text("\n".join(lines), encoding="utf-8")


def write_judgment_csv(path: Path, ordered: list[dict[str, Any]]) -> None:
    fieldnames = [
        "review_item_key",
        "item_id",
        "candidate_id",
        "work",
        "target_passage_id",
        "human_semantic_label",
        "context_reason_code",
        "provisional_episode_id",
        "review_note",
        "review_status",
    ]
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for i, item in enumerate(ordered, 1):
            w.writerow(
                {
                    "review_item_key": f"H{i:03d}",
                    "item_id": item["item_id"],
                    "candidate_id": item["candidate_id"],
                    "work": item["work"],
                    "target_passage_id": item["target_passage_id"],
                    "human_semantic_label": "UNREVIEWED",
                    "context_reason_code": "NONE",
                    "provisional_episode_id": "NONE",
                    "review_note": "",
                    "review_status": "UNREVIEWED",
                }
            )


def write_metadata(
    path: Path,
    ordered: list[dict[str, Any]],
    args: argparse.Namespace,
    protocol_hash: str,
) -> None:
    meta = {
        "generated_utc": utc_now(),
        "protocol_version": PROTOCOL_VERSION,
        "protocol_sha256": protocol_hash,
        "item_manifest": str(args.items),
        "item_manifest_sha256": file_sha256(args.items),
        "batches": str(args.batches),
        "batches_sha256": file_sha256(args.batches),
        "run_tag": args.run_tag,
        "context_state": "C0",
        "shuffle_seed": args.seed,
        "item_count": len(ordered),
        "allowed_semantic_labels": list(SEMANTIC_LABELS),
        "allowed_context_reason_codes": list(CONTEXT_REASON_CODES),
        "blinding": {
            "prior_model_labels_exposed": False,
            "prior_model_rationales_exposed": False,
            "prior_rankings_exposed": False,
            "prior_recurrence_exposed": False,
            "prior_structural_verdicts_exposed": False,
            "human_labels_exposed": False,
            "downstream_acceptance_exposed": False,
        },
        "review_order": [
            {
                "review_item_key": f"H{i:03d}",
                "item_id": item["item_id"],
                "candidate_id": item["candidate_id"],
                "target_passage_id": item["target_passage_id"],
                "target_text_sha256": item["target_text_sha256"],
            }
            for i, item in enumerate(ordered, 1)
        ],
    }
    path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    args = parse_args()

    for p in (args.items, args.batches, args.protocol):
        if not p.exists():
            raise FileNotFoundError(p)

    protocol_hash = file_sha256(args.protocol)
    if protocol_hash != EXPECTED_PROTOCOL_SHA256:
        raise RuntimeError(
            "Frozen protocol hash mismatch. Refusing to generate a review sheet from a changed protocol.\n"
            f"Expected: {EXPECTED_PROTOCOL_SHA256}\n"
            f"Observed: {protocol_hash}\n"
            f"File: {args.protocol}"
        )

    items = read_jsonl(args.items)
    batches = read_jsonl(args.batches)
    passages = build_passage_map(batches)
    sanitized = validate_inputs(items, passages)

    rng = random.Random(args.seed)
    ordered = list(sanitized)
    rng.shuffle(ordered)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.human_reference_dir.mkdir(parents=True, exist_ok=True)

    review_md = args.out_dir / f"p1a_v0_5_2_blind_human_calibration_review_{args.run_tag}.md"
    judgments_csv = args.human_reference_dir / f"p1a_v0_5_2_human_judgments_{args.run_tag}_reviewer1.csv"
    metadata_json = args.out_dir / f"p1a_v0_5_2_blind_human_calibration_review_{args.run_tag}_metadata.json"

    fail_if_exists([review_md, judgments_csv, metadata_json], args.overwrite)

    write_review_sheet(review_md, ordered, args.seed)
    write_judgment_csv(judgments_csv, ordered)
    write_metadata(metadata_json, ordered, args, protocol_hash)

    unique_targets = len({x["target_passage_id"] for x in ordered})
    unique_candidates = len({x["candidate_id"] for x in ordered})

    print("P1A v0.5.2 blind human calibration review generated.")
    print(f"Protocol hash verified: {protocol_hash}")
    print(f"Items: {len(ordered)}")
    print(f"Unique candidates: {unique_candidates}")
    print(f"Unique target passages: {unique_targets}")
    print(f"Shuffle seed: {args.seed}")
    print(f"Review sheet: {review_md}")
    print(f"Judgment template: {judgments_csv}")
    print(f"Audit metadata: {metadata_json}")
    print("\nNEXT: Review C0 items only. Do not generate C1 context until CONTEXT_REQUIRED items are identified.")


if __name__ == "__main__":
    main()
