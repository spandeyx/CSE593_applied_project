#!/usr/bin/env python3
"""
build_p1a_semantic_review_bundle.py

Build a human-reviewable Markdown bundle that combines each v0.4 theme candidate
with the exact selected source passages from the immutable batch file.

No semantic decisions are made by this script.
"""

from __future__ import annotations
import json
from pathlib import Path

CANDS = Path(
    "data/corpus_structure/themes/candidates/"
    "p1a_theme_candidates_v0.4_smoke.jsonl"
)
BATCHES = Path(
    "data/corpus_structure/themes/batches/"
    "theme_mapping_batches_v0.1.jsonl"
)
OUT = Path(
    "results/corpus_structure/"
    "p1a_v0.4_semantic_review_bundle.md"
)

def load_jsonl(path):
    with path.open("r", encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]

def main():
    candidates = load_jsonl(CANDS)
    batches = {b["batch_id"]: b for b in load_jsonl(BATCHES)}

    lines = [
        "# P1A v0.4 Human Semantic Review Bundle",
        "",
        "Review each candidate using the frozen semantic audit rubric.",
        "",
        "Allowed labels: `APPROVED`, `REVISION_REQUIRED`, `REJECTED`.",
        "",
    ]

    for n, c in enumerate(candidates, 1):
        batch = batches[c["batch_id"]]
        passage_map = {
            p["passage_id"]: p["text"]
            for p in batch["passages"]
        }

        lines += [
            "---",
            "",
            f"## Candidate {n}: {c['candidate_theme_label']}",
            "",
            f"- Candidate ID: `{c['candidate_id']}`",
            f"- Work: **{c['work']}**",
            f"- Recurrence strength: **{c['recurrence_strength']}**",
            f"- Evidence policy: `{c['evidence_selection_policy']}`",
            "",
            f"**Definition:** {c['candidate_definition']}",
            "",
            f"**Theme rationale:** {c['brief_theme_rationale']}",
            "",
            "**Selected evidence:**",
            "",
        ]

        for rank, pid in enumerate(c["supporting_passage_ids"], 1):
            lines += [
                f"### Evidence {rank} — `{pid}`",
                "",
                passage_map.get(pid, "[MISSING PASSAGE TEXT]"),
                "",
            ]

        lines += [
            "**Human review:** `UNREVIEWED`",
            "",
            "**Review notes:**",
            "",
        ]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Candidates bundled: {len(candidates)}")
    print(f"Output: {OUT}")

if __name__ == "__main__":
    main()
