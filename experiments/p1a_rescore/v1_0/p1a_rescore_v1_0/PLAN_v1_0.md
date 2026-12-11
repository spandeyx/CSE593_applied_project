# P1A calibration re-score v1.0: analysis plan

Status: FROZEN before the model outputs were copied to this laptop or read by anyone working on this re-analysis.
Date: 2026-12-07.

## 1. Purpose

Re-analyse the existing P1A Evidence v0.5.2 semantic-support calibration run (41 items, conditions M and D, one human reviewer) with a two-stage label scheme and with confidence intervals. No model is run again. No human label is changed.

This is a re-analysis of a development pilot. It cannot fix the known design limits: the 41 items are the evidence an earlier model run had already selected; there is one human reviewer; there is no held-out set (`reports/Theme support calibration review.md`). The collapsed label scheme below was chosen after the original study's results were published, so this plan is not a pre-registration of the original experiment. It fixes the analysis before the per-item model outputs are read.

## 2. Inputs

1. Human labels: `p1a_v0_5_2_human_judgments_calibration_smoke_reviewer1.csv` (repository root), SHA-256 `918627082b5c2755bca23dd5701a16948d9bac6657af592a60204db7dc15dbc4`, column `human_semantic_label`, key `item_id`.
2. Model outputs from the original Sol run (job `p1a_semantic_support_v0.5.2_calibration.sbatch`), one of:
   - `results/corpus_structure/p1a_semantic_support_summary_v0.5.2_calibration_smoke.csv`, or
   - `data/corpus_structure/semantic_support/p1a_semantic_support_judgments_v0.5.2_calibration_smoke.jsonl`.
   Fields used: `item_id`, `condition` (M or D), `final_label`, `final_context_level`, `workflow_status`. The SHA-256 of the file used is recorded in the result.

## 3. Model label at C0 (the study's rule)

The human judged the target passage alone (C0). As in the study (§7), a model item whose final context level is C1 or C2 counts as CONTEXT_REQUIRED at C0. Otherwise its C0 label is `final_label`. An item with no valid label (`final_label` empty) counts as INVALID, which never matches a human label.

## 4. Reproduction gate

Before any new figure is reported, the six-label exact agreement must equal the study's: M 16/41 and D 18/41, Cohen's kappa 0.226 (M) and 0.273 (D) to three decimals. If any of these fails, the script stops and reports the mismatch; nothing else is computed.

## 5. Label levels

Six original labels map to three levels:

| Original label | Level 1 (three-way) | Level 2 (support) | Level 3 (strength) |
|---|---|---|---|
| DIRECT_SUPPORT | SUPPORTED | SUPPORTED | DIRECT |
| QUALIFIED_SUPPORT | SUPPORTED | SUPPORTED | QUALIFIED |
| RELATED_ONLY | NOT_SUPPORTED | NOT_SUPPORTED | — |
| NO_SUPPORT | NOT_SUPPORTED | NOT_SUPPORTED | — |
| CHALLENGES | NOT_SUPPORTED | NOT_SUPPORTED | — |
| CONTEXT_REQUIRED | CONTEXT_REQUIRED | excluded | — |
| INVALID (model only) | INVALID | INVALID (counts as wrong) | — |

- **Level 1 (primary):** all 41 items, three classes.
- **Level 2:** items the human did not label CONTEXT_REQUIRED (33 items). A model CONTEXT_REQUIRED on such an item counts as wrong (it did not answer the support question).
- **Level 3:** items both the human and the model labelled SUPPORTED at Level 2; agreement on DIRECT vs QUALIFIED.

CHALLENGES is grouped with NOT_SUPPORTED because the human used it once; it is also reported separately as a count of model CHALLENGES labels.

## 6. Measures

For each condition (M, D) and each level:

1. Exact agreement k/n with a Wilson 95 % interval.
2. Cohen's kappa with a 95 % percentile bootstrap interval (items resampled with replacement, 10,000 resamples, seed 20261207; a resample with undefined kappa is skipped and the number skipped is reported).
3. Gwet's AC1 (less sensitive to skewed classes than kappa).
4. Baseline: agreement of a judge that always gives the human's most frequent class at that level.
5. Confusion matrix (human rows, model columns).

Level 2 only:

6. False-support rate: of the human NOT_SUPPORTED items, the share the model labelled SUPPORTED (Wilson interval). Missed-support rate: of the human SUPPORTED items, the share the model did not label SUPPORTED.

Prompt comparison (M vs D):

7. Exact two-sided McNemar test (binomial on discordant items) at Levels 1 and 2. Paired difference in agreement with a 95 % bootstrap interval (same resamples).

The full six-label confusion matrices are also reported, descriptively.

## 7. Reading the result

No threshold decides adoption; P1A stays out of the live system whatever this shows. The result is reported as it is: if the collapsed levels do not beat the baseline, the report says so. Per-class numbers on fewer than 10 human items are described as counts, not rates.
