# VideoAvatar S1 — Original expanded BM25, independent second pass v0.2

**Scope:** Re-examination of all 60 previously scored new question–passage pairs, retaining 15 unresolved context-dependent rows. This is AI verification for the user to inspect; it is not independent human adjudication. No retrieval, model inference, corpus, or index changes.

## What changed

| Query / rank | Before | After | Reason |
|---|---|---|---|
| q07 / 1 | 1 | 0 | This remark refers to an unnamed definition; it cannot identify which temperance account is challenged. |
| q12 / 2 | 1 | 0 | “That” rejected account is absent; the passage cannot establish a recoverable position for comparison. |
| q20 / 4 | 1 | 2 | The passage directly reports Socrates' specific account of rhetoric as counterfeit political art. Direct evidence for the *Gorgias* side, not the *Meno* side. |

Nine further explanations were refined to clarify incomplete support, dialogue-specific evidence, and speaker attribution. All 60 scored new records now carry `AI_SECOND_PASS_VERIFIED_PENDING_USER_APPROVAL`; all 15 context-dependent records retain blank grades and their original reason codes.

## Boundary conditions

- **All 81 transferred judgments remain identical** in the full comparison sheet, including their original provenance and their previous approval statuses.
- The canonical passage text, passage IDs, source fields, query IDs and ranks remain identical in all 156 original-BM25 results; exact text SHA-256 checks were repeated.
- There are 156 original-BM25 results, not 160. Question q39 originally returned no results; never insert invented results.
- This review does not repair ambiguous q32/q33/q36/q38 by guessing missing antecedents. It also does not upgrade prior calibrated labels to human-approved labels.
- For paired evaluation, same question–passage pairs across both retrieval systems must retain the same grades. The earlier source-aware grades are preserved; no new disagreement was introduced for transferred pairs.
- Keep this v0.2 beside the v0.1 review. Never overwrite the existing files.

## Next step

The user can read the full 156-row `original_expanded_bm25_top4_INDEPENDENT_SECOND_PASS_v0_2.csv` and accept or make corrections. If approved, label the record **user-approved AI-assisted judgments**, not independently blind human annotations. Only then produce a paired results report with explicit query eligibility, unscored context-dependent queries, P@4/nDCG@4, source compliance and timings. Do not claim Recall@20 or MRR@10 from the top-four-only original-BM25 export.

## Install (Mac; after saving ZIP in Downloads)

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/videoavatar_s1_original_bm25_second_pass_v0_2.zip"
test -s "$ZIP" || exit 1
unzip -l "$ZIP"
unzip -n "$ZIP" -d "$PWD"
```

## Transfer to SOL (from Mac)

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
rsync -avR \
  ./results/s1/source_aware_phase1_v0_1/comparison_original_bm25_v0_1/review_v0_2/ \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```
