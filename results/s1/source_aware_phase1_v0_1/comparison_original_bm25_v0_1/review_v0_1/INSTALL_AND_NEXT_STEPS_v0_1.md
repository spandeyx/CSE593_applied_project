# Original BM25 — new-pair relevance review v0.1

This is a **review-only**, additive release. It does **not** alter corpus, prior qrels, model, retrievers, scripts, or existing results.

- All 75 new pairs have received textual review, and 60 have provisional 0/1/2 relevance grades.
- The other 15 rows remain intentionally ungraded due to missing antecedent/discourse context.
- The 81 previously transferred judgments in the full 156-row comparison are untouched.
- **No new human review is claimed**; `AI_ASSISTED_PRELIMINARY_NEEDS_HUMAN_APPROVAL` is explicit for new graded pairs.

## Install ZIP on Mac from Downloads

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/videoavatar_s1_original_bm25_new_pair_review_v0_1.zip"
test -s "$ZIP" || { echo "Missing ZIP in Downloads"; exit 1; }
unzip -l "$ZIP"
unzip -n "$ZIP" -d "$PWD"
```

## Transfer additive review artifacts to SOL

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
rsync -avR \
  ./results/s1/source_aware_phase1_v0_1/comparison_original_bm25_v0_1/review_v0_1/ \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

## Next tasks

1. Independently adjudicate the 60 new preliminary grades and document changes; do not rename AI review as human approval.
2. Resolve missing question antecedents for the 15 new context-required rows or keep them excluded from relevance metrics.
3. Merge/verify same question-passage relevance judgments across both systems, and calculate *paired* metrics on an explicitly selected comparable subset.
4. The 40-query original report returned zero passages for `phase1_q39`; preserve that zero-result outcome and document how metrics treat it.
5. Complete S1 end-to-end Qwen source/citation audit before any final S1 freeze. Phase 2 should remain an evidence-driven decision.
