#!/usr/bin/env python3
"""
Build a human semantic-review bundle for v0.5 evidence-refined candidates.

No model inference and no automatic semantic decision is performed.
"""

from __future__ import annotations
import json
from pathlib import Path

CANDS = Path(
    "data/corpus_structure/themes/candidates/"
    "p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl"
)
BATCHES = Path(
    "data/corpus_structure/themes/batches/"
    "theme_mapping_batches_v0.1.jsonl"
)
OUT = Path(
    "results/corpus_structure/"
    "p1a_v0.5_semantic_review_bundle.md"
)

def load_jsonl(path):
    with path.open("r", encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]

def main():
    candidates = load_jsonl(CANDS)
    batches = {b["batch_id"]: b for b in load_jsonl(BATCHES)}

    lines = [
        "# P1A v0.5 Human Semantic Review Bundle",
        "",
        "Theme labels/definitions/rationales are inherited from frozen P1A v0.4.",
        "Evidence is from P1A evidence v0.5.",
        "",
        "Allowed review labels: `APPROVED`, `REVISION_REQUIRED`, `REJECTED`.",
        "",
        "Review dimensions:",
        "- philosophical/theme validity",
        "- recurrence within the source batch",
        "- neutrality / non-overclaiming",
        "- evidence relevance",
        "- evidence sufficiency",
        "- distinction from propositions, stances, and persona-behavior labels",
        "",
    ]

    for i, c in enumerate(candidates, 1):
        batch = batches[c["batch_id"]]
        passage_map = {p["passage_id"]: p["text"] for p in batch["passages"]}

        lines += [
            "---",
            "",
            f"## Candidate {i}: {c['candidate_theme_label']}",
            "",
            f"- Candidate ID: `{c['candidate_id']}`",
            f"- Work: **{c['work']}**",
            f"- Recurrence strength: **{c['recurrence_strength']}**",
            f"- Evidence refinement status: **{c.get('evidence_refinement_status','')}**",
            "",
            f"**Definition:** {c['candidate_definition']}",
            "",
            f"**Theme rationale:** {c['brief_theme_rationale']}",
            "",
            "### v0.5 evidence",
            "",
        ]

        for rank, e in enumerate(c.get("v0_5_evidence", []), 1):
            pid = e["passage_id"]
            lines += [
                f"#### Evidence {rank} — `{pid}`",
                "",
                f"- Support strength: **{e['support_strength']}**",
                f"- Model support reason: {e['support_reason']}",
                "",
                passage_map.get(pid, "[MISSING PASSAGE TEXT]"),
                "",
            ]

        lines += [
            "### Human decision",
            "",
            "- Review status: `UNREVIEWED`",
            "- Evidence quality: `UNREVIEWED`",
            "- Theme quality: `UNREVIEWED`",
            "- Review notes:",
            "",
        ]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Candidates bundled: {len(candidates)}")
    print(f"Output: {OUT}")

if __name__ == "__main__":
    main()
