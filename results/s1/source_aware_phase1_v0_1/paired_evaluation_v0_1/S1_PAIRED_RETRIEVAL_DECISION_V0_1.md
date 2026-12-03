# VideoAvatar S1 — Controlled paired retrieval evaluation v0.1

**Decision:** `PHASE1_SOURCE_AWARE_RETRIEVAL_SUPPORTED_ON_DEVELOPMENT_SET`  
**S1 freeze:** `PENDING_FINAL_LIVE_QWEN_CITATION_AND_CLAIM_SUPPORT_AUDIT`  
**Phase 2 hybrid/semantic retrieval:** `DEFERRED_NOT_AN_AUTOMATIC_FREEZE_BLOCKER`

## Evaluation design

Both systems use the **same 3,566-passage expanded canonical corpus**, fixed 40 development-authored questions, original passage boundaries and frozen retrieved top-four rankings. The original expanded BM25 provides the comparison baseline; source-aware expanded BM25 changes source interpretation/scoping without retraining or changing the BM25 scorer. This analysis **reads only** the existing reviewed CSVs and 40-query retrieval report; it does not execute retrieval, model inference, or any index build.

**Paired integrity**: 156 original results, 160 source-aware results, 81 matching question–passage pairs with *zero conflicting grades, source texts or notes*. The original retriever returned **zero passages on q39**, preserved as a coverage defect. User approval of original-BM25 second-pass v0.2 judgments is recorded; neither arm is represented as an independent blinded annotation study. Source-aware ratings retain their original calibration/individual-acceptance status.

Eight context-dependent questions lack antecedents and have no valid ordinal relevance judgments: q31, q32, q33, q34, q36, q38, q39 and q40. They were **excluded from graded paired metrics**, leaving **32 assessable questions** (10 single-source, 10 comparisons, 10 unscoped, 2 assessable ambiguous queries). Source-routing tests retain all 40 questions.

### Paired relevance metrics (same 32 questions)

| Measure | Original BM25 | Source-aware BM25 | Δ B–A | N |
|---|---:|---:|---:|---:|
| Grade ≥1 Precision@4 | 0.5078 | 0.6172 | +0.1094 | 32 |
| Grade 2 Precision@4 | 0.2266 | 0.3516 | +0.1250 | 32 |
| Hit@4 (at least one Grade 2) | 0.5938 | 0.7812 | +0.1875 | 32 |
| RR@4 (first Grade 2, averaged) | 0.3776 | 0.5547 | +0.1771 | 32 |
| Pooled nDCG@4 | 0.5816 | 0.7682 | +0.1866 | 29 |

**Pooled nDCG@4 definition:** nDCG uses gain `2^grade−1`, log2 rank discounts, and each query's unique *union of A/B top-four judged passages* as the relevance ideal. The pooled ideal is not comprehensive corpus ground truth. **Three questions have no positive judged passage in that pool**, so nDCG means use N=29, not 32. We do not compute corpus-wide Recall@4/20 or MRR@10 from unavailable judgments/ranks.

### Results by query type

| Category | N | A Grade2 P@4 | B Grade2 P@4 | Δ |
|---|---:|---:|---:|---:|
| explicit_single | 10 | 0.2000 | 0.4250 | +0.2250 |
| comparison | 10 | 0.2500 | 0.4250 | +0.1750 |
| unscoped | 10 | 0.2500 | 0.2500 | +0.0000 |
| ambiguous_followup | 2 | 0.1250 | 0.1250 | +0.0000 |

The **unscoped** 10 questions have identical ranking outcomes and relevance scores across both systems by design; the gain concentrates in explicitly named and comparative questions. The query set was authored during development, so the result does **not** establish generalization to new user questions.

### Source correctness versus philosophical sufficiency

| Test | Original A | Source-aware B |
|---|---:|---:|
| 10 explicitly scoped questions with all four from requested dialogue | 6/10 | 10/10 |
| 10 two-dialogue questions with both requested dialogues represented | 3/10 | 10/10 |
| Comparisons with a directly relevant passage from **each** requested dialogue | 0/10 | 3/10 |

Source compliance improves strongly but cannot guarantee claim-level evidence relevance or dramatic speaker attribution. Some comparisons still fail to produce directly useful evidence from both works. Specifically, source-aware `q19`, unscoped `q21` and `q28` lack any positive judged passage in the pooled observed top-four, and unscoped `q26` remains a conceptual retrieval limitation. These are candidates for future diagnostic study, **not** license to silently change the frozen architecture now.

### Latency (reported diagnostic, not whole conversation)

Original BM25 mean 2.145 ms; source-aware BM25 mean 1.425 ms; mean paired difference -0.720 ms across 40 queries. These are single-run, internal BM25 timings from the supplied development probe; no hardware-controlled repeatability or end-to-end Qwen latency inference is justified.

### Research conclusion and bounded next action

1. **Accept Phase 1 as a useful retrieval source-scoping improvement** for the current development set; preserve all previous index and model artifacts.
2. **Do not commence semantic Phase 2 automatically.** It may become relevant if a future held-out evaluation or the final live Qwen session demonstrates consequential failures in unscoped conceptual discovery. Phase 1 is not a semantic reranker.
3. **Complete the outstanding S1 live integration audit:** a frozen-config two-turn Qwen session using source-aware expanded BM25, mechanical citation/source/hash validation, and human review of whether each cited passage supports the claim and properly attributes the speaker. Do not label the S1 system frozen until that gate passes.
4. If final integration passes, freeze the S1 development baseline with these limitations and proceed to **S2 supervised persona fine-tuning**, preserving the previously completed DAPT pilot as a separate experimental artifact.

### Limitations and responsible reporting

- Human signoff of AI-assisted annotation is not independent blinded adjudication; five source-aware passages were individually marked human accepted, the remainder preserve calibrated statuses.
- Development-authored, not held-out questions; eight question contexts unresolved.
- Top-four union incomplete for recall; nDCG's pooled ideal is bounded by observed A/B results.
- No claim that improved retrieval proves philosophical entailment, citation correctness of generated answers, or superior Socratic style.
- Bootstrap uncertainty intervals in the JSON are exploratory descriptive diagnostics; query independence and external validity are unverified.
- No retrieval configuration, corpus, or earlier approved evaluation was changed during this analysis.
