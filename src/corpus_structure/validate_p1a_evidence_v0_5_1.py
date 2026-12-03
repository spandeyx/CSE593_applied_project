#!/usr/bin/env python3
"""
P1A evidence v0.5.1 validation-only pass.

This script does NOT regenerate or modify v0.5 evidence.
It classifies failures into:
  FATAL    - source/integrity/reproducibility failures
  WARNING  - format/compliance deviations that do not invalidate a candidate
             when 2-4 valid evidence passages remain

Expected inputs:
  data/corpus_structure/themes/candidates/p1a_evidence_raw_outputs_v0.5_smoke.jsonl
  data/corpus_structure/themes/candidates/p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl

Outputs:
  results/corpus_structure/p1a_evidence_v0.5.1_validation_summary.json
  results/corpus_structure/p1a_evidence_v0.5.1_validation_summary.md
"""

from __future__ import annotations
import json
from pathlib import Path

RAW = Path(
    "data/corpus_structure/themes/candidates/"
    "p1a_evidence_raw_outputs_v0.5_smoke.jsonl"
)
REFINED = Path(
    "data/corpus_structure/themes/candidates/"
    "p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl"
)
RESULTS = Path("results/corpus_structure")

def load_jsonl(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

def dedupe(items):
    return list(dict.fromkeys(items))

def main():
    RESULTS.mkdir(parents=True, exist_ok=True)

    raw_rows = load_jsonl(RAW)
    refined_rows = load_jsonl(REFINED)
    refined_by_id = {r["candidate_id"]: r for r in refined_rows}

    fatal = []
    warnings = []
    review = []

    for raw in raw_rows:
        cid = raw["candidate_id"]
        refined = refined_by_id.get(cid)

        if refined is None:
            fatal.append(f"{cid}: missing refined candidate record")
            continue

        if not raw.get("parse_ok", False):
            fatal.append(f"{cid}: evidence parse failed: {raw.get('parse_error','')}")
        if raw.get("hit_generation_limit", False):
            fatal.append(f"{cid}: evidence generation limit hit")

        valid_count = len(refined.get("v0_5_evidence", []))

        if valid_count < 2:
            fatal.append(f"{cid}: fewer than 2 valid evidence passages remain")
        if valid_count > 4:
            fatal.append(f"{cid}: more than 4 valid evidence passages remain")

        refs = refined.get("supporting_passage_refs", [])
        ids = refined.get("supporting_passage_ids", [])

        if len(refs) != len(ids):
            fatal.append(f"{cid}: local-ref/canonical-ID count mismatch")
        if len(set(refs)) != len(refs):
            fatal.append(f"{cid}: duplicate final evidence refs")
        if any(not x for x in ids):
            fatal.append(f"{cid}: missing canonical passage ID")

        # Classify model-output deviations.
        for issue in raw.get("structural_issues", []):
            low = issue.lower()

            if "support_reason exceeds 25 words" in low:
                warnings.append(f"{cid}: {issue}")
                continue

            if "missing fields: ['support_reason']" in issue:
                if 2 <= valid_count <= 4:
                    warnings.append(
                        f"{cid}: malformed surplus evidence row discarded; {issue}"
                    )
                else:
                    fatal.append(f"{cid}: {issue}")
                continue

            if "invalid support_strength:" in issue:
                if 2 <= valid_count <= 4:
                    warnings.append(
                        f"{cid}: malformed surplus evidence row discarded; {issue}"
                    )
                else:
                    fatal.append(f"{cid}: {issue}")
                continue

            # Unknown/invalid passage refs remain fatal.
            if (
                "unknown passage_ref" in low
                or "duplicate passage_ref" in low
                or "fewer than 2 selected evidence" in low
                or "more than 4 selected evidence" in low
            ):
                fatal.append(f"{cid}: {issue}")
                continue

            review.append(f"{cid}: {issue}")

    fatal = dedupe(fatal)
    warnings = dedupe(warnings)
    review = dedupe(review)

    status = "PASS_WITH_WARNINGS" if not fatal else "FAIL"

    result = {
        "validation_version": "P1A_evidence_v0.5.1",
        "scope": "validation-only; v0.5 evidence outputs unchanged",
        "status": status,
        "candidates_checked": len(refined_rows),
        "fatal_issue_count": len(fatal),
        "warning_count": len(warnings),
        "review_issue_count": len(review),
        "fatal_issues": fatal,
        "warnings": warnings,
        "review_issues": review,
        "progression_rule": (
            "Proceed to human semantic audit iff fatal_issue_count == 0. "
            "Warnings are preserved in the audit trail and do not imply semantic approval."
        ),
    }

    json_path = RESULTS / "p1a_evidence_v0.5.1_validation_summary.json"
    md_path = RESULTS / "p1a_evidence_v0.5.1_validation_summary.md"

    json_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    md = [
        "# P1A Evidence v0.5.1 Validation Summary",
        "",
        f"- Status: **{status}**",
        f"- Candidates checked: **{len(refined_rows)}**",
        f"- Fatal issues: **{len(fatal)}**",
        f"- Warnings: **{len(warnings)}**",
        f"- Other review issues: **{len(review)}**",
        "",
        "This is a validation-only pass. No v0.5 model output was regenerated, "
        "rewritten, trimmed, or repaired.",
        "",
        "## Fatal issues",
    ]
    md += [f"- {x}" for x in fatal] or ["- None."]
    md += ["", "## Warnings"]
    md += [f"- {x}" for x in warnings] or ["- None."]
    md += ["", "## Other review issues"]
    md += [f"- {x}" for x in review] or ["- None."]
    md += [
        "",
        "## Progression rule",
        "",
        "Proceed to human semantic audit only if there are zero fatal issues. "
        "Warnings remain documented and do not constitute semantic acceptance."
    ]

    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"Status: {status}")
    print(f"Fatal issues: {len(fatal)}")
    print(f"Warnings: {len(warnings)}")
    print(f"Other review issues: {len(review)}")
    print(f"JSON: {json_path}")
    print(f"MD: {md_path}")

if __name__ == "__main__":
    main()
