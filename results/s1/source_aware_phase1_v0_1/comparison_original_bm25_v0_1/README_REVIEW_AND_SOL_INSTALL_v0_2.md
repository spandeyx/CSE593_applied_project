# VideoAvatar S1 Phase 1 — original expanded-BM25 paired relevance comparison

**Status:** Prepared, not fully human adjudicated; canonical text hydration on SOL outstanding for 61 rows.

**No retrieval code changes, corpus modifications, index rebuilds, model calls, or retrieval reruns.** This release solely reuses stored outputs and carries existing annotation provenance.

## Exact experimental comparison

- A: Original expanded BM25 ranking on the existing **3,566-passage** Crito-expanded canonical corpus (`legacy_top4_ids` from the preexisting 40-query scope report).
- B: Source-aware expanded BM25 on that same corpus (`new_top4_ids`).
- Question set: 40 queries, same IDs and exact wording, divided into explicit-single, cross-dialogue, unscoped, and ambiguous follow-up groups.
- Source review data: `probe_40_top4_AI_assisted_preliminary_review_v0_1(2).csv` (source copy bundled as `inputs/probe_40_source_aware_review_original_v0_1.csv`).
- Existing retrieval output: `probe_40_scope_v0_1.json` (byte-identical bundled copy at `inputs/probe_40_scope_v0_1.json`).
- Query-set SHA-256: `f4f0378a43d10e82545e17569af01730c433755f0e14a68f9f4d852d5932519a`
- Expanded corpus SHA-256: `1954d485366b3015972b202ce9e4e3422727fc5d80e3709cf27e4e10618a3f3a`
- Registry SHA-256: `894457023bb4c31d31e020f1b3a2f1c02bf8ebee433cdeff97574cb858e37a52`

## Offline pairwise alignment results

| Check | Result |
| --- | ---: |
| B source-aware candidate judgments | 160 (4 × 40) |
| A original BM25 actual returned passages | **156** |
| A/B identical `(query_id, exact question, passage_id)` rows | **81** |
| Newly appearing A question–passage pairs | **75** |
| New pairs with text independently available elsewhere in B sheet | 14 |
| New pairs requiring canonical text from existing SOL index | **61** |
| Previously human-approved rows within those 81 transfers | **0** |
| Transferred calibrated-review-completed statuses | **68** |
| Transferred context-required statuses, no relevance grade | **13** |
| A query with no retrieved passages | `phase1_q39` (zero, not fabricated four) |

The 81 matching pairs carry all original rubric judgments, reviewer notes, and review status *without promoting AI assistance to human approval.* The 14 other-question text copies carry **text only**, never another question's relevance grade. All 75 new pairs remain **ungraded**.

### Contents

- `original_expanded_bm25_top4_REVIEW_QUEUE_v0_1.csv`: 156 A rows. Includes original A rank; transferred grades and status on identical pairs; new rows ungraded. 61 rows intentionally have empty canonical text until SOL hydration.
- `original_expanded_bm25_NEW_PAIRS_ONLY_v0_1.csv`: 75 rows to review. Some rows require canonical text first.
- `comparison_40_query_coverage_v0_1.csv`: per-query counts, reused/new pairs, and originally measured milliseconds.
- `transfer_manifest_v0_1.json`: exact source hashes, per-query passage IDs, provenance and limitations.
- `inputs/`: exact source file copies used for this deterministic alignment.
- `src/evaluation/s1_hydrate_original_bm25_qrels_v0_2.py`: standalone read-only hydration utility; stored separately at repo root's `src/evaluation/` (corrected v0.2 implementation).

## Corrected-package release v0.2 — audit changes

This release **supersedes the v0.1 ZIP/README**. The data CSVs, raw input copies, and transfer manifest are **byte-for-byte unchanged** from v0.1. The original contained an incorrect SSH hostname (`sol1.asu.edu`). The supported ASU Sol SSH hostname is **`sol.asu.edu`**, as documented by ASU Research Computing: https://docs.rc.asu.edu/terminal-clients/ .

The hydration script has a v0.2 filename and three safety corrections: (1) all existing target paths are checked before writing *any* output; (2) every indexed passage has its SHA-256 checked against its text, and the actual source input is checked when its path is available; (3) output files are written to staging paths before exclusive publication. A missing source file is explicitly reported as `SOURCE_PATH_UNAVAILABLE__INDEX_METADATA_ONLY`, not described as a fully verified source-file hash. We tested a synthetic 3,566-document index matching the published index schema, **not your live SOL index**.

If the original ZIP was installed already with `unzip -n`, using `unzip -n` on this v0.2 package will retain original data files and add the corrected v0.2 README and script without clobbering your data. Read and run the **v0.2** README/script only. Do not use the old v0.1 installation instructions.

The 156-row queue contains 81 transferred same-question labels and 75 new ungraded rows. One original query genuinely returned zero results. Any transferred `CALIBRATED_REVIEW_COMPLETED` grades retain that exact provenance; they are not automatically human approvals.

## Installing package on Mac and SOL

The package is designed with paths relative to repo root. On **Mac**:

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
unzip -n "$HOME/Downloads/videoavatar_s1_phase1_original_bm25_comparison_v0_2_CORRECTED.zip" -d "$PWD"
rsync -avR \
  src/evaluation/s1_hydrate_original_bm25_qrels_v0_2.py \
  results/s1/source_aware_phase1_v0_1/comparison_original_bm25_v0_1/ \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

Make sure the ASU VPN is connected before SSH/rsync. If your local project is stored elsewhere, substitute only the first `cd` path; do not change the destination paths within the repository.

On **SOL**:

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
"$PYTHON" src/evaluation/s1_hydrate_original_bm25_qrels_v0_2.py \
  --repo-root . \
  --list-candidates

"$PYTHON" src/evaluation/s1_hydrate_original_bm25_qrels_v0_2.py \
  --repo-root .
```

If the second command finds zero or multiple pinned matching existing indices, inspect the printed candidate paths and supply the correct already-built path via `--index-file <EXISTING_INDEX_JSON_PATH>`. Do not run an index-builder command.

The hydration step creates the following files (without overwriting an existing result; it will stop if a prior result already exists):

- `original_expanded_bm25_top4_CANONICAL_TEXT_READY_v0_1.csv` — all 156 A rows with exact indexed canonical text, speaker status and hashes.
- `original_expanded_bm25_NEW_PAIRS_CANONICAL_TEXT_READY_v0_1.csv` — just the 75 new ungraded pairs, now readable for review.
- `original_expanded_bm25_top4_CANONICAL_TEXT_READY_v0_1.provenance.json` — verification report.

If the canonical source fingerprint, text, work, or speaker metadata disagree with an existing row, it **stops** rather than silently normalizing the evidence. Using an existing index to fetch text is not a retrieval rerun.

## Review rubric and metrics safeguards

For each of the **75 new `(question, passage_id)` pairs**, read its exact question and full passage. Set **2** only when the passage directly answers the philosophical question, **1** for relevant but incomplete or indirect evidence, and **0** when it does not substantively help answer the question, even if it comes from the requested dialogue. Do not treat matching source as relevance. For indispensable missing discourse, leave relevance grade blank and mark `CONTEXT_REQUIRED_NOT_SCORED`, supply exactly one reason code (e.g. `ANAPHORA_DEIXIS`, `ELLIPTICAL_REPLY`, `ARGUMENT_DEPENDENCY`, `SPEAKER_QUOTATION_AMBIGUITY`, `CHUNK_BOUNDARY_TRUNCATION`, or `LOCAL_DISCOURSE_DEPENDENCY`), and avoid conversion to zero.

Treat the transferred `CALIBRATED_REVIEW_COMPLETED` statuses as calibrated judgments with preserved provenance, not as fresh human labels. Preserve all `HUMAN_ACCEPTED_UNCHANGED` and existing context statuses. When a human actually approves or revises an entry, record that explicit decision. Do not infer grade from other questions, similar passages, or the rank position.

Once all *assessable* candidates from A ∪ B are judged using a consistent rubric, compare A and B using paired query-level measurements: Recall@4 **relative to the judged pooled candidate set**, nDCG@4, source compliance for explicitly constrained queries, and recorded latency as diagnostic. Specify whether any query is excluded due to unresolved context and its impact. A's original top-10 is unavailable in this report: **do not report MRR@10 as if fully measured**. Reciprocal rank within observed top 4 is feasible, labelled RR@4 / MRR@4 if used.

This is a development-set analysis, **not held-out generalization**, and still does not establish speaker-level source-claim fidelity, accurate quotations in generated text, or S1 end-to-end quality. Do not freeze S1 simply because one retriever puts the named dialogue first. If relevant-evidence usefulness improves and a final cited S1 conversation passes mechanical and separately reviewed semantic checks, record a versioned freeze decision. If the remaining failures are principally topical/semantic rather than source scope, Phase 2 (hybrid/contextual retrieval) is a separately justified, optional experiment; it is not automatic.
