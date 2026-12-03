# S1 Phase 1 — Original expanded-BM25 new-pair review v0.1

**Status:** AI-assisted passage reading complete; **human adjudication pending**. No retrieval code or corpus was touched.

## Exact input and output

- New pairs: `original_expanded_bm25_NEW_PAIRS_CANONICAL_TEXT_READY_v0_1.csv` — 75 rows.
- All original-BM25 results: `original_expanded_bm25_top4_CANONICAL_TEXT_READY_v0_1(1).csv` — 156 rows, 81 existing matches and 75 new pairs.
- Reviewed new-pair output: `original_expanded_bm25_NEW_PAIRS_AI_REVIEWED_v0_1.csv` — 75 rows.
- Combined updated comparison: `original_expanded_bm25_top4_AI_REVIEWED_v0_1.csv` — 156 rows.
- Review manifest: `original_expanded_bm25_NEW_PAIRS_REVIEW_AUDIT_v0_1.json` — exact source and output fingerprints.

## Rubric and grading boundary

- **2:** Passage itself provides direct evidence for the requested philosophical proposition, and, for comparative questions, the requested issue within its own dialogue.
- **1:** Passage supplies a meaningful, incomplete premise or substantive background but cannot by itself establish the requested proposition. A closely related argument from another work may be partial context **only where substantively relevant**; that does not meet an explicit work constraint.
- **0:** Passage is unrelated, has mere keyword overlap, discusses a different issue, or has no recoverable claim relevant to the question.
- **blank:** The query refers to a missing preceding utterance or inference, so the intended claim is not identifiable. These rows are **not** treated as irrelevant.

**Speaker rule:** A claim made by Nicias, Crito, Gorgias, or another dramatic character is not Socrates’ adopted view. A work is not automatically one speaker. Dialogue labels and passage text were left intact.

## Row-level outcome

| Label | Count | Meaning |
|---|---:|---|
| 2 | 7 | Direct evidence |
| 1 | 21 | Substantive but incomplete |
| 0 | 32 | Not useful for stated proposition |
| blank | 15 | Context missing (q32, q33, q36, q38) |

All 75 new passages have individual reviewer explanations and provenance; all 81 transferred question–passage judgments remain unchanged. New grades carry `AI_ASSISTED_PRELIMINARY_NEEDS_HUMAN_APPROVAL`, not a human-approved status. The 15 context-dependent records use `CONTEXT_REQUIRED_NOT_SCORED` and a reason code.

## Philosophical examples that require care

- **q01:** A text in *Charmides* distinguishes genuine from pretended knowledge (partial conceptual background), but cannot prove what Socrates says in *Apology*.
- **q08:** Two *Protagoras* passages are directly relevant to the unity/parts of virtue even though unrelated passages from *Meno* and *Gorgias* appear in the same legacy list.
- **q11:** *Crito* contains both Crito’s position in favor of heeding the many and Socrates’ critique. Both may be directly relevant but have **different speaker stances**.
- **q14:** Mentioning *Euthyphro* in a parenthetical aside does not establish any position on religious knowledge.
- **q32, q33, q36, q38:** Unspecified prior turns prevent warranted relevance scores; keep these blank until the antecedents are supplied.

## Necessary follow-on evaluation precautions

1. Have a human reviewer approve or revise all 60 new numerical judgments. The 15 context rows need antecedents, or must remain outside graded metrics.
2. Do not upgrade previously transferred `CALIBRATED_REVIEW_COMPLETED` judgments to human-approved by relabeling.
3. Keep the two retrieval configurations, exact question IDs, source hashes, and ranks fixed. If a pair appears in both systems, **its grade must agree**.
4. Report graded P@4 and nDCG@4 using the **same qrels** and explicitly state how one query with no legacy results is treated. A query with missing context should not be assigned relevance 0 by default.
5. Recall@4/20 needs a defensible judged-pool denominator, not just the displayed top four. No MRR@10 is possible from a legacy top-four-only export.
6. Citation/attribution fidelity of generated responses still requires a live end-to-end audit; these are retrieval relevance grades only.
