# P1A v0.5.2 held-out evaluation v1.0: pre-registered plan

Status: FROZEN before any held-out label was collected and before any model was run on the held-out items.
Date: 2026-12-07.

## 1. Purpose

The frozen P1A v0.5.2 semantic-support protocol (`docs/methods/p1a_evidence_v0_5_2_semantic_support_protocol_v0_1.md`, SHA-256 `653ebfd6…2dc300`) specifies a confirmatory step that was never run: a frozen held-out manifest (§11), two independent human reviewers with an anchor set (§10.4–10.5), agreement reporting and adjudication (§10.6–10.7), and a decision rule for the two prompt conditions (§12). The 41-item calibration was a single-reviewer development pilot. This experiment runs the confirmatory step and adds one new hypothesis suggested by the re-score of the pilot (`experiments/p1a_rescore/v1_0/`).

## 2. What is unchanged

- The judge: the frozen runner `src/corpus_structure/run_p1a_semantic_support_v0_5_2.py`, prompts `P1A_semantic_support_prompts_v0.5.2_v0.1`, Qwen3-4B-Instruct-2507 at revision `abcc1710…`, greedy decoding, 80 new tokens, context ladder C0 → C1 → C2. It is run with `--items-manifest` on the held-out items, on Sol. No prompt, label, context rule or threshold is changed.
- The six labels and their precedence (protocol §5).
- The model's C0 label: an item that escalates past C0 counts as CONTEXT_REQUIRED (the study's rule, as in the re-score).

## 3. Declared deviations from protocol v0.1

1. **Question-themes.** The labelling guide (`LABELLING_GUIDE_v1_0.md`) adds one clarification for themes framed as questions, taken from the project's frozen global policy v0.3 (`INQUIRY`: a challenge must deny or undermine the framing of the inquiry; disagreement with one possible answer is not a challenge). The model prompts do not have this clarification. The test therefore measures the frozen judge against the clarified human standard.
2. **Fields.** Humans record the six-way label and, for CONTEXT_REQUIRED, one reason code. Episode identifiers and the theme-level overclaim test (§10.2) are not collected.
3. **Collection.** Labels are collected through Google Forms (one per annotator, built by the generated Apps Script) or, if needed, the offline HTML sheets. Both show the same items in the same per-annotator order.

## 4. Items (protocol §11)

Built by `build_heldout.py` (seed 20261208) from the frozen theme candidates and passage batches (SHA-256 pinned in the script). For each of the 12 themes:

- 6 **retrieved**: the top eligible passages of the theme's own work by BM25 (query: theme label and frozen definition);
- 4 **same-work random**: random eligible passages of the same work below BM25 rank 30;
- 2 **other-work random**: random eligible passages from the other three themed works.

Eligible: 15–250 words and not one of the 32 development passages. Total 144 items (72 / 48 / 24), 116 distinct passages. The manifest `p1a_v0_5_2_heldout_manifest_v0_1.json` records the item IDs, works, method, seed, model revision, prompt and protocol versions, context policy and decoding. BM25 is a neutral lexical retriever, not the judge under test.

## 5. Annotation (protocol §10)

1. Two people annotate. The project author may be one of them; this is reported.
2. Blinding: annotators see only the item key, work, theme label, frozen definition and passage. They do not see the stratum, any model output or the other annotator's labels. Each has a different seeded item order.
3. Anchor set: both first label the same 8 development items alone, then compare and discuss. The guide's definitions do not change after this discussion (§10.4). Anchor labels are not part of any analysis.
4. Independence: no discussion of held-out items and no AI tools, search or translation until both have submitted.
5. When both have submitted, their labels are exported and frozen by SHA-256 (pre-adjudication labels).
6. Adjudication (§10.7): the two annotators discuss each disagreement and agree a final label, recorded per item with the pre-adjudication labels kept. If they cannot agree, the item is labelled CONTEXT_REQUIRED and counted in a separate tally.
7. The model is run only after step 5.

## 6. Judges

| Judge | Output | Role |
|---|---|---|
| M | six labels (frozen runner, single prompt) | protocol decision rule; primary hypothesis H2 |
| D | six labels (frozen runner, two-step prompt) | protocol decision rule |
| M∧D | SUPPORTED only when both say DIRECT or QUALIFIED | secondary |
| FactCG-DeBERTa-v3-Large | supported / not (hypothesis: theme label and frozen definition; premise: passage) | secondary; threshold chosen on the 41 development items (maximum Level-2 balanced accuracy against the development labels) and frozen before the held-out run |

## 7. Analyses

Label levels as in the re-score: Level 1 three-way (SUPPORTED = DIRECT or QUALIFIED; NOT_SUPPORTED = RELATED_ONLY, NO_SUPPORT or CHALLENGES; CONTEXT_REQUIRED). Level 2 supported-or-not on items whose gold label is not CONTEXT_REQUIRED. All bootstrap intervals: items resampled, 10,000 resamples, seed 20261208, percentile 95 %.

**A. Human agreement (§10.6), before adjudication.** Raw agreement, Cohen's kappa (six-way and Level 1) with bootstrap intervals, Gwet's AC1, per-label disagreement counts. This is the human ceiling against which the judges are read.

**B. Protocol decision rule (§12), unchanged.** Macro-F1 of M and D against the adjudicated six-way gold, averaged over the labels that occur in the gold or in either judge's output. Paired bootstrap 95 % interval for D − M. False-support rate for each: gold CHALLENGES, RELATED_ONLY or NO_SUPPORT predicted as DIRECT or QUALIFIED. "Decomposition improved adjudication" only if D's macro-F1 is higher, the interval excludes zero in D's favour, and D's false-support rate is not higher; if the point estimate improves but the interval includes zero, the result is "inconclusive".

**C. Primary new hypothesis H2: the single prompt is a high-precision support filter.** Precision of M's SUPPORTED calls (DIRECT or QUALIFIED) against gold SUPPORTED, over all 144 items. H2 is supported if M makes at least 15 SUPPORTED calls and the Wilson 95 % lower bound of its precision is at least 0.70. Fewer than 15 calls: "inconclusive (too few calls)". Coverage (the share of gold SUPPORTED items M calls SUPPORTED) is reported with its Wilson interval; it has no threshold.

**D. Secondary.** Precision and coverage for D, M∧D and FactCG; Level-1 and Level-2 kappa of each judge against the gold, next to the human–human kappa; all of the above by stratum and with the 24 other-work items left out; six-way confusion matrices.

## 8. Rules

- No change to items, guide, judges, thresholds or analyses after labels or model outputs are seen, without a new version.
- Every result in sections 7A–7D is reported, whatever its direction.
- If an annotator cannot finish, the evaluation is reported as a single-reviewer pilot (§10.5), not as a two-annotator gold standard.
