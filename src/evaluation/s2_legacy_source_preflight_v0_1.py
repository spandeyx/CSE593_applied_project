#!/usr/bin/env python3
"""Read-only S2 persona evidence-bank source preflight; never builds training data.

Checks source roles, normalized file availability and the extent to which
v0.1's speaker-label extraction patterns could operate on current source text.
This is only a structural diagnostic, not semantic speaker validation.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

VERSION = "S2_LEGACY_SOURCE_PREFLIGHT_V0_1"
ROLES = {"TRAIN_EVIDENCE": 8, "SFT_HELDOUT_EVAL_SOURCE": 2,
         "CROSS_TRADITION_REFERENCE_ONLY": 3}
ALLOWED_TRAIN_MODES = {"speaker_label", "narrative_manual"}
SPEAKER_RE = re.compile(
    r"(?m)^\s*([A-Z][A-Z '\-]{1,40}):\s*(.*?)(?=^\s*[A-Z][A-Z '\-]{1,40}:\s*|\Z)",
    re.DOTALL,
)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def inspect(repo: Path, source_plan: Path, normalized_dir: Path) -> dict:
    report = {"version": VERSION,
              "status": "PREFLIGHT_COMPLETE_NOT_TRAINING_APPROVAL",
              "training_examples_created": 0, "models_loaded": 0,
              "source_plan": str(source_plan),
              "source_plan_sha256": None,
              "normalized_root": str(normalized_dir),
              "source_counts": {}, "sources": [],
              "blockers": [], "cautions": []}
    if not source_plan.is_file():
        report["status"] = "BLOCKED_MISSING_SOURCE_PLAN"
        report["blockers"].append(f"Missing source plan: {source_plan}")
        return report
    report["source_plan_sha256"] = sha256(source_plan.read_bytes())
    with source_plan.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"source_id", "author", "work", "tradition",
                    "persona_sft_role", "extraction_mode"}
        if not required.issubset(set(reader.fieldnames or [])):
            report["blockers"].append("Source plan CSV missing mandatory columns")
            report["status"] = "BLOCKED_SOURCE_PLAN"
            return report
        rows = list(reader)
    counts = Counter(row["persona_sft_role"] for row in rows)
    report["source_counts"] = dict(sorted(counts.items()))
    if dict(counts) != ROLES:
        report["blockers"].append(f"Source role counts differ from legacy plan: {dict(counts)}")
    if len({x["source_id"] for x in rows}) != len(rows):
        report["blockers"].append("Duplicate source_id(s) in plan")
    for row in rows:
        sid = row["source_id"].strip()
        role = row["persona_sft_role"].strip()
        mode = row["extraction_mode"].strip()
        item = {"source_id": sid, "work": row["work"], "tradition": row["tradition"],
                "role": role, "mode": mode, "excluded_from_training_bank": role != "TRAIN_EVIDENCE"}
        if role != "TRAIN_EVIDENCE":
            item["inspection"] = "EXCLUDED_BY_SOURCE_PLAN"
            report["sources"].append(item)
            continue
        if mode not in ALLOWED_TRAIN_MODES:
            report["blockers"].append(f"{sid}: unsupported train evidence mode {mode!r}")
            report["sources"].append(item)
            continue
        path = normalized_dir / f"{sid}.txt"
        if not path.is_file():
            report["blockers"].append(f"{sid}: normalized source missing at {path}")
            item["inspection"] = "MISSING_NORMALIZED_SOURCE"
            report["sources"].append(item)
            continue
        raw = path.read_bytes()
        content = raw.decode("utf-8")
        item.update({"normalized_source_sha256": sha256(raw),
                     "normalized_source_bytes": len(raw),
                     "normalized_source_characters": len(content)})
        if mode == "speaker_label":
            matches = list(SPEAKER_RE.finditer(content))
            labels = Counter(m.group(1).strip() for m in matches)
            socrates = sum(n for name, n in labels.items() if name in {"SOCRATES", "SOCR."})
            item.update({"extraction_mode_preview": "legacy_regex", "speaker_blocks_detected": len(matches),
                         "socrates_blocks_detected": socrates,
                         "most_common_speaker_labels": labels.most_common(8),
                         "first_socrates_excerpt_preview": next((m.group(2).strip()[:180] for m in matches if m.group(1).strip() in {"SOCRATES", "SOCR."}), None)})
            if socrates == 0:
                report["blockers"].append(f"{sid}: legacy speaker parser found zero SOCRATES turns")
            else:
                report["cautions"].append(f"{sid}: parsed speaker labels are NOT verified dramatic identities or source spans")
        else:
            paragraphs = [p for p in re.split(r"\n\s*\n", content) if p.strip()]
            item["paragraphs_detected"] = len(paragraphs)
            item["extraction_mode_preview"] = "paragraph_windows_need_manual_review"
            item["first_paragraph_preview"] = paragraphs[0].strip()[:180] if paragraphs else None
            if not paragraphs:
                report["blockers"].append(f"{sid}: no paragraphs to extract")
        report["sources"].append(item)
    report["cautions"].extend([
        "This report neither verifies speaker identity nor philosophical entailment.",
        "Legacy builder cleans/reassembles strings and does not record exact source offsets; it must not be described as canonical span-grounded without repair.",
        "SFT-held-out Crito/Ion were not unseen by the DAPT branch; Crito also appeared in S1 development.",
        "Do not use this report as training approval, evaluation-set freeze, or permission to overwrite prior results.",
    ])
    if report["blockers"]:
        report["status"] = "BLOCKED_STRUCTURAL_PREFLIGHT"
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--source-plan", type=Path,
                        default=Path("docs/archive/persona_sft_v0.1/persona_sft_source_plan_v0.1.csv"))
    parser.add_argument("--normalized-dir", type=Path, default=Path("data/sources/normalized"))
    parser.add_argument("--out-file", type=Path, help="Optional new JSON report path; will never overwrite")
    args = parser.parse_args()
    root = args.repo_root.resolve()
    def locate(x: Path) -> Path:
        return x if x.is_absolute() else root / x
    result = inspect(root, locate(args.source_plan), locate(args.normalized_dir))
    data = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.out_file:
        out = locate(args.out_file)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("x", encoding="utf-8") as fh:
            fh.write(data)
        print(f"Report saved: {out}")
    else:
        print(data, end="")
    print(f"S2 SOURCE PREFLIGHT: {result['status']} | blockers: {len(result['blockers'])}")
    return 0 if not result["blockers"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
