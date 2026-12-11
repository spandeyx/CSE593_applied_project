# P1A calibration re-score v1.0

Re-analysis of the P1A Evidence v0.5.2 semantic-support calibration run (41 items, prompt conditions M and D, one human reviewer) with a two-stage label scheme and confidence intervals. It runs no model and changes no label. The analysis is fixed in `PLAN_v1_0.md`, which was frozen with this package before the per-item model outputs were copied to the laptop.

Why: the theme review (`reports/Theme support calibration review.md`) found the original study's mechanics sound but its analysis thin: six-label agreement only, no intervals, no confusion matrix, no false-support rate. This package adds those. It cannot fix the design limits (model-selected items, one reviewer, no held-out set).

## Files

| File | What |
|---|---|
| `PLAN_v1_0.md` | Frozen analysis plan: C0 rule, reproduction gate, label levels, measures |
| `rescore.py` | The analysis (standard library only) |
| `tests/test_rescore.py` | Statistics checks and an end-to-end test on synthetic model labels built from the study's published counts |
| `SHA256SUMS.txt` | Checksums of the three files above |

## Run

1. Copy the model's summary from the original Sol run (one file, about 41 × 2 rows; your password and Duo are needed):

```bash
mkdir -p results/p1a_rescore_v1_0/inputs
scp ASURITE@sol.asu.edu:/scratch/ASURITE/VideoAvatar/results/corpus_structure/p1a_semantic_support_summary_v0.5.2_calibration_smoke.csv results/p1a_rescore_v1_0/inputs/
```

   If that file is missing, the judgments file has the same fields: `/scratch/ASURITE/VideoAvatar/data/corpus_structure/semantic_support/p1a_semantic_support_judgments_v0.5.2_calibration_smoke.jsonl`.

2. Check the package and run:

```bash
cd experiments/p1a_rescore/v1_0/p1a_rescore_v1_0 && shasum -a 256 -c SHA256SUMS.txt && python3 -m unittest discover -s tests && cd -
python3 experiments/p1a_rescore/v1_0/p1a_rescore_v1_0/rescore.py --human p1a_v0_5_2_human_judgments_calibration_smoke_reviewer1.csv --model results/p1a_rescore_v1_0/inputs/p1a_semantic_support_summary_v0.5.2_calibration_smoke.csv --out results/p1a_rescore_v1_0
```

The script first checks that it reproduces the study's six-label figures (M 16/41, kappa 0.226; D 18/41, kappa 0.273). If not, it stops and writes only the gate result.

## Results (run 2026-12-07, `results/p1a_rescore_v1_0/rescore_20261207T205738Z.json`)

**Inputs.** Model summary copied from Sol (job 1628207, 2026-11-15, run tag `calibration_smoke_blind_r1frozen_v1`; the plan's file names assumed the tag `calibration_smoke`, the fields are the same), SHA-256 `91472eb3…aa00fdd5`. The run record shows blinding on (human labels not visible), greedy decoding, 41 items, 82 judgments, 0 invalid. Human labels: SHA-256 matches the pin and the `.sha256` file stored beside them on Sol.

**Reproduction gate: passed.** M 16/41, kappa 0.2264; D 18/41, kappa 0.2735 (study: 16, 0.226; 18, 0.273).

| Level | Condition | n | Agreement (Wilson 95 %) | Kappa (bootstrap 95 %) | AC1 | Baseline (always the human's most common class) |
|---|---|---|---|---|---|---|
| Six labels | M | 41 | 16 = 0.39 (0.26–0.54) | 0.23 | 0.28 | 0.34 |
| Six labels | D | 41 | 18 = 0.44 (0.30–0.59) | 0.27 | 0.34 | 0.34 |
| 1: three-way | M | 41 | 23 = 0.56 (0.41–0.70) | 0.29 (0.10–0.49) | 0.37 | 0.63 |
| 1: three-way | D | 41 | 25 = 0.61 (0.46–0.74) | 0.31 (0.06–0.55) | 0.46 | 0.63 |
| 2: supported or not | M | 33 | 20 = 0.61 (0.44–0.75) | 0.25 (0.05–0.47) | 0.31 | 0.79 |
| 2: supported or not | D | 33 | 22 = 0.67 (0.50–0.80) | 0.22 (−0.11–0.54) | 0.44 | 0.79 |
| 3: direct vs qualified | M | 17 | 11 = 0.65 (0.41–0.83) | 0.27 (−0.21–0.72) | 0.32 | 0.59 |
| 3: direct vs qualified | D | 18 | 11 = 0.61 (0.39–0.80) | 0.16 (−0.21–0.56) | 0.32 | 0.56 |

Level 2, error types (human SUPPORTED 26, NOT_SUPPORTED 7):

| | M | D |
|---|---|---|
| False support (human not supported, model supported) | 0/7 (Wilson 0–0.35) | 3/7 (0.16–0.75) |
| Missed support (human supported, model not) | 9/26 (0.19–0.54) | 8/26 (0.17–0.50) |
| Model CHALLENGES labels (all wrong); on human-supported passages | 6; 5 | 5; 5 |

Prompt comparison: Level 1, M right/D wrong 3, D right/M wrong 5, exact McNemar p = 0.73, difference +0.05 (bootstrap −0.10 to +0.20). Level 2: 1 vs 3, p = 0.63.

**Reading (as fixed in the plan, §7).**

1. Collapsing the labels raises agreement (six labels 0.39/0.44 → three-way 0.56/0.61) and kappa a little (0.23/0.27 → 0.29/0.31; both bootstrap intervals exclude 0 at Level 1). Neither condition beats the baseline of always answering SUPPORTED (0.63 at Level 1, 0.79 at Level 2). Because the items were already selected as support, that baseline is high by construction.
2. The disagreement is not spread evenly. Of M's 25 six-label errors, 6 are DIRECT/QUALIFIED swaps (Level 3 is near chance) and 5 are CHALLENGES labels on passages the human read as support; D shows the same pattern (6 + 1 swaps, 5 CHALLENGES). The CHALLENGES confusion is consistent with 11 of the 12 themes being open questions, which the later policy v0.3 separated (INQUIRY vs PROPOSITION).
3. The two prompts fail differently. M is conservative: no false support on 7 items, but it misses a third of supported passages. D says SUPPORTED more often and gives 3 false supports in 7. With 7 human NOT_SUPPORTED items, these rates are counts, not estimates.
4. No difference between the prompts at any level.

Not pre-registered, descriptive only: when M said SUPPORTED, the human agreed on 17 of 18 (Wilson 0.74–0.99; D 18 of 23, 0.58–0.90). On a set where 63 % of items are support anyway, this is not evidence that M is a reliable evidence filter on general passages; it is the case for testing M as a high-precision filter on a held-out set with real negatives.

The design limits stand: model-selected items, one human reviewer, no held-out set.
