#!/usr/bin/env python3
"""
validate_p1a_v0_4_1.py

Validation-only patch for P1A v0.4 outputs.

This script DOES NOT alter, repair, trim, rewrite, or regenerate any model output.
It reclassifies validation findings into:
- FATAL: integrity/reproducibility failures that block progression;
- WARNING: non-fatal format/policy deviations preserved for audit.

Rationale:
v0.4 already deterministically selects the top-N valid ranked evidence refs.
Therefore a raw ranked list longer than requested is auditable but not a final
candidate-integrity failure. Likewise, a slightly overlong rationale is a style/
compactness deviation, not a source-integrity failure.

Inputs:
  data/corpus_structure/themes/candidates/p1a_raw_outputs_v0.4_smoke.jsonl
  data/corpus_structure/themes/candidates/p1a_theme_candidates_v0.4_smoke.jsonl

Outputs:
  results/corpus_structure/p1a_v0.4.1_validation_summary.json
  results/corpus_structure/p1a_v0.4.1_validation_summary.md
"""

from __future__ import annotations
import json
from pathlib import Path

RAW = Path(
    "data/corpus_structure/themes/candidates/"
    "p1a_raw_outputs_v0.4_smoke.jsonl"
)
CANDS = Path(
    "data/corpus_structure/themes/candidates/"
    "p1a_theme_candidates_v0.4_smoke.jsonl"
)
RESULTS = Path("results/corpus_structure")

FATAL_SUBSTRINGS = (
    "parse",
    "generation limit",
    "unknown refs",
    "unknown local",
    "fewer than 2",
    "missing evidence row",
    "duplicate evidence row",
    "duplicate refs",
    "invalid candidate_index",
)

WARNING_SUBSTRINGS = (
    "more than 6 ranked refs",
    "brief_theme_rationale exceeds 35 words",
)

def load_jsonl(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

def classify(issue: str) -> str:
    low = issue.lower()
    if any(x in low for x in FATAL_SUBSTRINGS):
        return "FATAL"
    if any(x in low for x in WARNING_SUBSTRINGS):
        return "WARNING"
    return "REVIEW"

def main():
    RESULTS.mkdir(parents=True, exist_ok=True)

    raw = load_jsonl(RAW)
    cands = load_jsonl(CANDS)

    fatal = []
    warnings = []
    review = []

    # Run-level integrity checks from raw audit records.
    for row in raw:
        bid = row["batch_id"]

        if not row.get("theme_parse_ok", False):
            fatal.append(f"{bid}: theme parse failed: {row.get('theme_parse_error','')}")
        if row.get("theme_limit_hit", False):
            fatal.append(f"{bid}: theme generation limit hit")
        if not row.get("evidence_parse_ok", False):
            fatal.append(f"{bid}: evidence parse failed: {row.get('evidence_parse_error','')}")
        if row.get("evidence_limit_hit", False):
            fatal.append(f"{bid}: evidence generation limit hit")

        for issue in row.get("issues", []):
            item = f"{bid}: {issue}"
            cls = classify(issue)
            if cls == "FATAL":
                fatal.append(item)
            elif cls == "WARNING":
                warnings.append(item)
            else:
                review.append(item)

    # Final-candidate integrity checks.
    for c in cands:
        cid = c["candidate_id"]
        selected_refs = c.get("supporting_passage_refs", [])
        selected_ids = c.get("supporting_passage_ids", [])
        raw_ranked = c.get("evidence_ranking_raw", [])

        if len(selected_refs) < 2:
            fatal.append(f"{cid}: fewer than 2 selected supporting refs")
        if len(selected_refs) > 4:
            fatal.append(f"{cid}: more than 4 selected supporting refs")
        if len(selected_refs) != len(selected_ids):
            fatal.append(f"{cid}: selected refs / canonical IDs length mismatch")
        if len(set(selected_refs)) != len(selected_refs):
            fatal.append(f"{cid}: duplicate selected refs")

        # Auditable but not fatal: the model may rank more candidates than requested.
        if len(raw_ranked) > 6:
            warnings.append(
                f"{cid}: raw evidence ranking contains {len(raw_ranked)} refs; "
                f"final deterministic selection retained {len(selected_refs)}"
            )

    # Deduplicate while preserving order.
    def dedupe(xs):
        return list(dict.fromkeys(xs))

    fatal = dedupe(fatal)
    warnings = dedupe(warnings)
    review = dedupe(review)

    status = "PASS_WITH_WARNINGS" if not fatal else "FAIL"

    result = {
        "validation_version": "v0.4.1",
        "scope": "validation-only; v0.4 model outputs unchanged",
        "status": status,
        "batches_checked": len(raw),
        "candidates_checked": len(cands),
        "fatal_issue_count": len(fatal),
        "warning_count": len(warnings),
        "review_issue_count": len(review),
        "fatal_issues": fatal,
        "warnings": warnings,
        "review_issues": review,
        "progression_rule": (
            "May proceed to human semantic audit iff fatal_issue_count == 0. "
            "Warnings remain documented and do not constitute automatic acceptance "
            "of theme semantics."
        ),
    }

    json_path = RESULTS / "p1a_v0.4.1_validation_summary.json"
    json_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    md = [
        "# P1A v0.4.1 Validation Summary",
        "",
        f"- Status: **{status}**",
        f"- Batches checked: **{len(raw)}**",
        f"- Candidates checked: **{len(cands)}**",
        f"- Fatal issues: **{len(fatal)}**",
        f"- Warnings: **{len(warnings)}**",
        f"- Other review issues: **{len(review)}**",
        "",
        "This is a validation-only patch. No v0.4 model output was regenerated, "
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
        "Warnings are retained in the audit trail and do not imply semantic approval."
    ]

    md_path = RESULTS / "p1a_v0.4.1_validation_summary.md"
    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"Status: {status}")
    print(f"Fatal issues: {len(fatal)}")
    print(f"Warnings: {len(warnings)}")
    print(f"Other review issues: {len(review)}")
    print(f"JSON: {json_path}")
    print(f"MD: {md_path}")

if __name__ == "__main__":
    main()
