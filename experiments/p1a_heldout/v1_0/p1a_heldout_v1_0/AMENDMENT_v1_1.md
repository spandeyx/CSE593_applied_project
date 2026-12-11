# P1A held-out evaluation: amendment v1.1

Date: 2026-12-10, about 19:40 MST.

Written before any output of judges M or D on a held-out item existed, and before any held-out FactCG output had been read. At this time the following were already frozen: the human labels (both annotators, before adjudication), the adjudicated gold, the human-agreement result (7A), and the FactCG threshold, fixed on the 41 development items (`results/p1a_heldout_v1_0/factcg/calibrate/`, SHA-256 `da0c7a21…`). `PLAN_v1_0.md` is not changed. This file records the deviation, as section 8 of the plan requires.

## 1. What happened

The first Sol job for judges M and D (job 3659692, 2026-12-10) stopped before loading the model. The frozen runner `src/corpus_structure/run_p1a_semantic_support_v0_5_2.py` (SHA-256 `bd6d1552…`, unchanged) refuses any item whose passage comes from a different work than the theme:

`RuntimeError: Item …theme_cand_v04_01__target__plato_gorgias_jowett_gutenberg_1672__p00545: candidate source plato_apology_jowett_gutenberg_1656 != passage source plato_gorgias_jowett_gutenberg_1672`

The 24 "other-work random" items of plan section 4 are therefore outside what the frozen judges accept. This is a design error in the plan: the runner's same-source rule was not checked when the strata were chosen. The plan forbids changing the runner (sections 2 and 8), so the runner is not changed.

## 2. Change

1. **Judges M and D run on the 120 same-work items:** 72 retrieved and 48 same-work random, every theme keeping its 6 + 4 items. The manifest is the frozen held-out manifest with the 24 other-work items removed. The unchanged runner was checked on it with `--prepare-only` (120 items accepted).
2. **Primary analyses on the 120 items.** The protocol decision rule (7B) and H2 (7C) are computed on the 120 items, with every rule and threshold unchanged (H2: at least 15 SUPPORTED calls and a Wilson 95 % lower bound of at least 0.70). The frozen `score_heldout.py score` is used without change, on 120-item versions of its inputs.
3. **Human ceiling on the same items.** Human agreement (7A) is reported for all 144 items (already computed) and again for the 120 items with the frozen `score_heldout.py agreement`. The 120-item Level-1 kappa is the ceiling for the 120-item judge results.
4. **FactCG.** It accepts any pair, so it keeps all 144 items. Its decisions are reported:
   - on the 120 items, next to M and D (through the frozen scorer);
   - on all 144 and per stratum, including the 24 other-work items, with the frozen scorer's own measures (`precision_block`, Level-2 kappa).
5. **Unchanged:** items, gold labels, guide, annotators, judges, prompts, model, decoding, the FactCG threshold, all decision rules, and the bootstrap settings.
6. **Lost:** M and D cannot be tested on passages from another work, the easiest negative case. This stays a limitation in the report, together with the reason.

## 3. Files

- `amend_v1_1.py`:
  - `subset` writes the 120-item inputs to `results/p1a_heldout_v1_0/samework/`: the manifest, stratum key, gold, both annotators' labels, and a record with every input checksum;
  - `factcg` writes the FactCG results on all 144 items and the 120-item FactCG decisions file.
- `tests/test_amend.py`: runs the frozen scorer end to end on the 120-item files with synthetic judge outputs.
- `jobs/heldout_judges_job.sbatch` now reads `results/p1a_heldout_v1_0/judges/heldout_items_samework_v1_1.jsonl`, with run tag `heldout_v1_1_samework`.
