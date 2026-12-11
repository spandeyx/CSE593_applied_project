# P1A held-out evaluation: results (plan v1.0 with amendment v1.1)

Run 2026-12-10. Every analysis below was fixed before the model outputs existed (`PLAN_v1_0.md`, `AMENDMENT_v1_1.md`). All are reported, whatever their direction. Checksums of the outputs: `SHA256SUMS_model_outputs.txt` and `SHA256SUMS_scores.txt`.

## Setup

- **Items.** 144 items, 12 themes, 4 Plato dialogues. Judges M and D: 120 same-work items (72 retrieved, 48 same-work random), because the frozen runner refuses the 24 other-work items (amendment v1.1). FactCG: all 144.
- **Gold.** Two annotators, then joint adjudication. SP is the project author; LM is an MBA student. Neither has studied Plato. Both did the practice items first, and neither used AI tools. On the 120 items the gold has: NO_SUPPORT 58, RELATED_ONLY 28, DIRECT 18, QUALIFIED 8, CONTEXT_REQUIRED 7, CHALLENGES 1. All 26 supported items are in the retrieved stratum.
- **Judges.**
  - M and D: Qwen3-4B-Instruct-2507 at revision `abcc1710…`, the frozen v0.5.2 runner and prompts, greedy decoding, 80 tokens, blinded. 240 judgments, 0 invalid. Sol job 3660602.
  - FactCG-DeBERTa-v3-Large at revision `0430e350…`. Threshold 0.23, fixed on the 41 development items. Sol jobs 3659552 (calibrate) and 3660604 (apply); the development scores were reproduced exactly.

## 7A. Human agreement before adjudication

| Items | Six labels: agreement, kappa (95 % CI), AC1 | Level 1: agreement, kappa (95 % CI), AC1 |
|---|---|---|
| 144 | 102 (70.8 %), 0.53 (0.44–0.63), 0.67 | 113 (78.5 %), 0.48 (0.32–0.62), 0.73 |
| 120 | 80 (66.7 %), 0.52 (0.42–0.62), 0.61 | 90 (75.0 %), 0.46 (0.29–0.61), 0.68 |

## 7B. Protocol decision rule (120 items)

| | M | D |
|---|---|---|
| Macro-F1 (six labels) | 0.320 | 0.220 |
| False support (gold RELATED_ONLY, NO_SUPPORT or CHALLENGES called DIRECT or QUALIFIED) | 7/87 (Wilson 0.04–0.16) | 19/87 (0.14–0.32) |

D − M = −0.100, bootstrap 95 % CI −0.174 to −0.021. **Verdict: "not supported".** Decomposition did not improve adjudication. The single prompt scored higher, the interval excludes zero, and D made more false-support calls.

## 7C. H2: the single prompt is a high-precision support filter (120 items)

M made 23 SUPPORTED calls, 16 of them correct: precision 0.70 (Wilson 0.49–0.84). Coverage is 16/26 = 0.62 (0.43–0.78). The rule requires a Wilson lower bound of at least 0.70. **Verdict: "not supported".** The point estimate is 0.70, but with 23 calls the interval is too wide.

## 7D. Secondary

**Support calls, 120 items**

| Judge | Calls | Precision (Wilson 95 %) | Coverage of 26 gold-supported (Wilson 95 %) |
|---|---|---|---|
| M | 23 | 0.70 (0.49–0.84) | 0.62 (0.43–0.78) |
| D | 45 | 0.53 (0.39–0.67) | 0.92 (0.76–0.98) |
| M∧D | 23 | 0.70 (0.49–0.84) | 0.62 (0.43–0.78); identical to M, since every M support call was also a D support call |
| FactCG | 17 | 0.47 (0.26–0.69) | 0.31 (0.17–0.50) |

**Agreement with the gold, 120 items**

| Measure | M | D | FactCG | Human vs human |
|---|---|---|---|---|
| Level-1 kappa (95 % CI) | 0.42 (0.26–0.56) | 0.24 (0.13–0.34) | n/a (binary judge) | 0.46 (0.29–0.61) |
| Level-2 kappa | 0.42 | 0.24 | 0.25 | |

The human figure compares two single annotators, before adjudication. The judges are compared with the adjudicated gold, which is less noisy than one annotator. The judge kappas are therefore not directly comparable with the human ceiling: they flatter the judges.

**By stratum**

| Stratum | Support calls (none correct unless stated) |
|---|---|
| Retrieved, 72 items | M 23 (16 correct); D 43 (24 correct); FactCG 14 (8 correct) |
| Same-work random, 48 items, no gold support | M 0; D 2; FactCG 3 |
| Other-work random, 24 items, FactCG only, no gold support | FactCG 5 |

**FactCG on all 144 items.** 22 calls, 8 correct: precision 0.36 (0.20–0.57), coverage 0.31, Level-2 kappa 0.21.

**Error patterns (six-way confusion, 120 items)**

- M:
  - called CHALLENGES 22 times and was never right (the gold has one CHALLENGES item, which M called QUALIFIED);
  - turned 4 DIRECT and 3 QUALIFIED gold items into CHALLENGES;
  - escalated 18 items past C0, and the study's rule counts those as CONTEXT_REQUIRED.
- D:
  - escalated 42 items past C0, so 36 of the 58 gold NO_SUPPORT items became CONTEXT_REQUIRED;
  - called 15 gold RELATED_ONLY items supported.

## Notes for the write-up

1. **Amendment v1.1** was written at 19:23:45 MST on 2026-12-10 (file modification time), before the judges job started (19:28:14) and before the FactCG held-out job (19:32:42).
2. **Environment.** The Sol environment had torch 2.14.1 and transformers 5.17.0. The frozen runner's model, revision, prompts and decoding are unchanged; the library versions are recorded in the run files.
3. **Annotators.** SP is the project author, as plan section 5.1 requires to be reported. Neither annotator has studied Plato.
