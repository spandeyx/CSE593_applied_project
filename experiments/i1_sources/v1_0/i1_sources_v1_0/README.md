# I-1 instruments v1.0: Sources mode v2

Improvement I-1 changes how Sources mode finds passages and checks answers. The system is
`apps/voice_demo_v1_0/avatar_demo/sources_v2/` (Sources mode v2). This package holds the
pre-registered protocol and the instruments that measure it. Sources mode v1 (S1 of the S0-S4
comparison) and the frozen research files are not changed.

## Contents

| Path | What it is |
|---|---|
| `PROTOCOL_v1_0.md` | Pre-registered protocol (commit `aca7aee`, before any v2 retrieval run). Pinned in `SHA256SUMS.txt`. |
| `PROTOCOL_v1_1.md` | v1.0 with a new labelling design for the support checker (section 0 lists the changes). Written before any checker label exists. Pinned, with the labelling files, in `SHA256SUMS.txt`. |
| `gold/retrieval_gold_v1_0.json` | 40 questions with their gold passages: 15 famous, 15 paraphrase, 10 follow-up. Pinned. |
| `i1eval/gold.py` | Gold set checks: structure, passages in the frozen index, separation from the I-3 test material. |
| `i1eval/retrieval_eval.py` | Configurations R0-R4 on the gold set, measures, tests and the report. |
| `i1eval/stats.py` | Exact paired sign-flip test, Wilson intervals, balanced accuracy; bootstrap and Holm from the I-3 suite. |
| `i1eval/checker_set.py` | The checker's labelled set: pairs from development answers, the blind items and their key, the student subset and sheet, the ChatGPT batches and the reply check. |
| `i1eval/checker_eval.py` | The checkers and baselines on the labelled set; agreement of the two labellers and the reference labels; the choice of the runtime checker; speed. |
| `labelling/LABELLING_RULES_v1_0.md` | Rules for the labels, fixed before labelling. |
| `labelling/` (after `checker-sheet`) | The items, the key (not to be opened by a labeller), the student subset and sheet, and `chatgpt/` with the fixed batch messages and, later, the replies. |
| `tests/` | Unit tests (`python -m unittest discover -s tests`). |

## Commands

Run from this folder with the demo's environment (`../../../../.venv-demo/bin/python`):

| Command | What it does |
|---|---|
| `python -m i1eval.cli retrieval` | R0-R4 on the gold set; loads Qwen3-4B for R4's rewrites. Run once, at a clean commit. |
| `python -m i1eval.cli checker-collect` | Development questions answered by Sources v1 and v2; writes the drafts and the natural pairs. |
| `python -m i1eval.cli checker-sheet --pairs <folder> [--constructed <file>]` | Writes the items, the key, the student subset and sheet, and the ChatGPT batches to `labelling/`. |
| `python -m i1eval.cli checker-import-chatgpt --model <name> --date <YYYY-MM-DD>` | Checks ChatGPT's replies (`labelling/chatgpt/replies/`) and writes its labels file. A reply with a missing item or an unknown label is refused. |
| `python -m i1eval.cli checker-eval --labels <student file> --chatgpt-labels <file> --pairs <folder> [--constructed <file>]` | Agreement, reference labels and the checkers' measures. |

Results go to `results/i1_sources_v1_0/` at the repository root.

## Retrieval result (run 2026-12-04, commit `8d35fb5`, clean)

`results/i1_sources_v1_0/retrieval/20261204T200046Z/`. Primary measure Hit@4 (a gold passage among
the 4 primary passages), 40 questions:

| Configuration | Hit@4 | Hit@given | MRR@10 | Recall@20 | nDCG@10 |
|---|---|---|---|---|---|
| R0 frozen S1 | 0.275 | 0.300 | 0.212 | 0.353 | 0.192 |
| R4 Sources v2 | 0.500 | 0.625 | 0.309 | 0.568 | 0.322 |

Primary test: +0.225 (bootstrap 95% interval +0.075 to +0.375), 10 wins, 29 ties, 1 loss, exact
two-sided sign-flip p = 0.012. Secondary measures (Holm-adjusted): Hit@given p = 0.001, Recall@20
p = 0.006, nDCG@10 p = 0.018, MRR@10 p = 0.12 (not significant). The descriptive ladder is in the
report: the windows give most of the gain, the dense ranking helps the paraphrases, and the rewrite
adds one follow-up.

Limitations: one author wrote the gold questions and chose the gold passages; 40 questions; 17
questions have no gold passage among the primary passages of any configuration (14 not even among
the passages given). The evidence given to the model grows from about
1,200 to about 2,300 characters per turn.

## Checker result (run 2026-12-05 04:11 UTC, commit `f893f0b`, clean)

`results/i1_sources_v1_0/checker/eval_20261205T041126Z/`. Labels under PROTOCOL_v1_1.md section 7: the
student labelled 40 items, ChatGPT ("GPT-6.2 Astra Max") all 122. Cohen's kappa on the subset (three
categories) 0.637, raw agreement 0.825, so ChatGPT's labels are the reference. Of the 7
disagreements, 6 are SUPPORTED (student) against unsupported (ChatGPT).

| Checker | BAcc, reference (97 natural, 51 unsupported) | BAcc, student subset (32 natural) | Constructed flagged |
|---|---|---|---|
| accept all | 0.500 | 0.500 | 0/22 |
| lexical overlap | 0.595 | 0.460 | 7/22 |
| MiniCheck-Flan-T5-Large | 0.668 | 0.679 | 17/22 |
| FactCG-DeBERTa-v3-Large | 0.690 | 0.679 | 21/22 |
| NLI model (second opinion) | 0.683 | 0.694 | 17/22 |

Runtime checker: FactCG, by the pre-registered rule (0.022 above MiniCheck; the tie margin is 0.02).
The difference is within noise; on the student's labels the two tie. Speed on the CPU: about 0.4 s
per answer warm, under 1 s cold, for both. Sources v2 uses FactCG from commit after `f893f0b`.

Limitations: the ChatGPT batches were sent in one normal chat, not in new temporary chats
(`labelling/chatgpt/RUN_NOTES_v1_0.md`); kappa is just above the threshold; the v2 drafts in the set
were shaped by MiniCheck at run time (its flags caused the retries); three items had empty claims
(a marker-only line), which Sources v2 no longer checks.

Descriptive only (not pre-registered): under the reference labels, 27 of 49 Sources v1 sentences
and 19 of 48 Sources v2 sentences are supported; of the v2 sentences the run-time check kept, 11 of 20.


## Development answers (run 2026-12-05 22:09 UTC, commit `f379bf7`)

`results/i1_sources_v1_0/dev_answers/20261205T220919Z/` (`answers.md` for reading). PROTOCOL_v1_1.md
section 8: 11 of the demo's development questions, chosen by the rule in `i1eval/dev_answers.py`
before the run, answered by Sources v2 with its defaults (hybrid retrieval with the rewrite, FactCG).
Sources v1 was not run again; its answers are the hand reading of 2026-12-03 (demo README). The
working tree was not clean at the end of the run: Conversation mode v2 files (I-2) were being edited
meanwhile. The run had imported its modules at start, and none of the edited files is on the Sources
v2 path. Reading is descriptive.

| Q | Question (short) | v1 (2026-12-03) | v2 | Reading of v2 |
|---|---|---|---|---|
| 0 | Oracle, Chaerephon | small slip | declined | quote and universal-language checks rejected both drafts |
| 5 | Crito: what people will think | sound | answered | sound; one flagged sentence removed (regression check passed) |
| 6 | Euthyphro, first definition | misreading | declined | both drafts gave the wrong first definition ("loved by all the gods"); the checker flagged it (0.12) |
| 8 | Meno, slave boy | misreading | declined | mechanical checks (unfinished tail, universal language) |
| 9 | Meno on Socrates' effect | retrieval miss | answered | **misreading remains**: the torpedo-fish passage was again not retrieved; the answer cites Meno on knowledge and right opinion as the "effect" |
| 10 | Nicias on courage | sound | declined | two sentences flagged (0.31, and one just under the 0.5 threshold) |
| 13 | Gorgias, suffering injustice | misreading | declined | mechanical checks (limit, speaker mismatch) |
| 14 | Protagoras, teaching virtue | misreading | answered | **misreading remains**: the checker flagged and removed Socrates' doubt given as Protagoras's (0.08), but the uncited conclusion "he also doubts it" stayed |
| 15 | Prometheus myth | misreading | declined | draft said Protagoras does not tell the story; flagged (0.08, 0.15) |
| 17 | Lysis, conclusion | misreading | answered | improved: the cited "grasping at a shadow" conclusion is right |
| 18 | Follow-up to 8 | not recorded | declined | the rewrite made a good standalone question; draft flagged (0.22) |

Counts: of the 6 v1 misreadings, 1 is now right (17), 3 are declined (6, 13, 15; in 6 and 15 the
checker caught the misreading), 1 is declined by mechanical checks (8) and 1 remains (14). The
retrieval miss (9) remains a misreading. Of the 3 sound or nearly sound v1 answers, 1 stays sound (5)
and 2 are now declined (0, 10). In all, 7 of 11 are declined, 4 answered. Time per question: 25 to
71 s.

Findings for the limitations section:

1. Only sentences with a citation are checked. An uncited sentence that draws a conclusion from a
   removed sentence stays (14: "This shows internal hesitation."; 9: "This suggests Meno sees the
   process as not damaging").
2. Removing flagged sentences can leave a sentence that refers to the removed one (9, 14).
3. The torpedo-fish passage (Meno) is still not found for the question as asked.
4. v2 declines more often than v1; part of the gain in faithfulness is a loss in answers.
