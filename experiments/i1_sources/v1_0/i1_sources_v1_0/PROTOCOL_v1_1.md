# I-1 Sources mode v2: evaluation protocol v1.1

Written 2026-12-04, after the retrieval run and before any checker label exists. This version replaces v1.0 (commit `aca7aee`, SHA-256 `09f5c6ab00d5`) for the support checker only. Sections 1-6 and 8 are the same as in v1.0. The retrieval results were obtained under v1.0 (run `20261204T200046Z`, commit `8d35fb5`) and are reported as they are. A change after this file's commit needs a v1.2 of this protocol.

## 0. Changes from v1.0

1. **Labellers (section 7).** In v1.0 the student labels every item. In v1.1 the student labels a seeded random subset of 40 items, ChatGPT labels every item, and the agreement on the subset decides which labels are the reference (section 7, "Labellers and agreement"). Reason: the time left before the deadline (2026-12-07), with improvement I-2 still to build. A second labeller also gives an agreement figure, which v1.0 could not give. Risk: language-model judges are not much more accurate than the checkers under test. On LLM-AggreFact, gpt-4o-2024-05-13 has a balanced accuracy of 75.9 and Bespoke-MiniCheck-7B has 77.4 ([leaderboard](https://llm-aggrefact.github.io/)). For this reason, the student's labels decide whether ChatGPT's labels are used.
2. **Development questions (section 7).** The answers were collected for the demo's `check_comparison.py` questions and 18 new ad hoc development questions. The first Sources turn of the suite's development smoke file is one of the `check_comparison.py` questions. Its follow-up turn ("And how does Socrates answer him?") was left out by mistake. The collection ran before this was found, and it is not repeated.
3. **Constructed hard negatives (section 7).** v1.0 does not say who writes them. The developer writes them: Claude Code, an AI coding assistant, working under the student's direction.

## 1. Question

Does Sources mode v2 (I-1) find, give and cite the right passages more often than the frozen S1 Sources mode, and does its support check remove unsupported sentences without removing too many supported ones?

I-1 has three instruments. Each instrument answers one part of the question:

| Instrument | Measures | Section |
|---|---|---|
| Retrieval gold set (40 questions) | Whether the right passages reach the model | 3-6 |
| Checker labelled set (development answers) | Whether the support check flags unsupported sentences | 7 |
| I-3 scenario suite and development answers | Behaviour of the whole system | 8 |

## 2. Systems

The frozen S1 retrieval and response policy (`experiments/s1_s3/integration_v1_0`, policy v1.1) are not changed. Sources mode v2 is new code in `apps/voice_demo_v1_0/avatar_demo/sources_v2/`. It reuses the frozen turn loop (`integration_v1_1.run_turn`: attempts, retry, fallbacks, history) and replaces four parts:

1. Retrieval (section 4).
2. The evidence given to the model: each primary passage comes with the turns before and after it.
3. The evidence rows carry a rule-based dialogue-act tag (question, statement then question, assent, denial, statement).
4. The check of a draft: the demo's corrected mechanical checks, then a support check of each cited sentence (section 7).

The suite system `demo_v1_0` (the before system of I-3) keeps the frozen path.

## 3. Retrieval gold set

`gold/retrieval_gold_v1_0.json`, 40 questions written on 2026-12-04 from the public Jowett text:

- 15 `famous`: a well-known passage, named in common words (for example, Leon of Salamis).
- 15 `paraphrase`: the question avoids Jowett's distinctive words.
- 10 `follow_up`: the question depends on the previous question (`context`), for example "What does he think it means?".

All nine dialogues are covered: Apology 6, Crito 4, Euthyphro 5, Laches 4, Charmides 2, Lysis 3, Meno 5, Gorgias 7, Protagoras 4.

Gold passages are the turns that state the answer. To find them, the author searched the index for words of the known passage and read the turns around each match. A turn that only sets up the question, or that only says "Yes", is not gold unless it carries the answer. The gold set was not written with any retriever's output.

Separation (`i1eval/gold.py`, tested):

- No gold passage lies within 2 turns of a passage named by the I-3 suite.
- No question repeats a user turn of the I-3 suite or of the demo's development material.
- The private benchmark was not opened. The questions were written without access to it.

The set has no development split. Every retrieval setting below is fixed in advance from the literature, so the set is used once, as a test.

## 4. Retrieval configurations

All configurations rank the turns of the frozen index (3,566 passages). They use the frozen query string: the user question, plus the previous user question when the frozen retriever adds it. They also use the frozen source interpretation: a named work limits the search to that work, and two or more named works are interleaved round-robin. Ties are broken by passage ID.

| ID | Name | Ranking |
|---|---|---|
| R0 | `frozen` | The frozen S1 retrieval, unchanged (BM25 over single turns, 20 candidates, top 4) |
| R1 | `window_bm25` | BM25 over windows. Each turn's window holds the 2 turns before it, the turn and 1 turn after it, with the work's name. The frozen tokenizer and BM25 formula (k1 = 1.2, b = 0.75) are used, with statistics computed over the windows. Each neighbour is cut to 300 characters on the side away from the turn. |
| R2 | `hybrid_lexical` | Reciprocal rank fusion (RRF, k = 60) of the frozen turn BM25 ranking and R1, each to depth 100 |
| R3 | `hybrid` | RRF of the turn BM25, the window BM25 and a dense ranking of the windows, each to depth 100. Dense model: BAAI/bge-small-en-v1.5 (MIT), CLS pooling, normalised vectors, the model's query instruction, on the CPU. |
| R4 | `hybrid_rewrite` (Sources v2) | R3. For a question with a previous user question and no named work, one greedy Qwen3-4B call rewrites it as a standalone question. The three rankings of the rewrite are fused with the three rankings of the frozen query (six lists, RRF k = 60). If the rewrite is empty or longer than 40 words, the frozen query is used alone. |

Primary passages for R1-R4: the first 4 turns of the fused ranking. A turn is skipped if it has fewer than 3 content terms after its speaker label (for example "BOY: Yes."), or if it lies next to a turn already selected. Context for R1-R4: for each primary passage, the 2 turns before it and the 1 turn after it. At most 6 context turns are given, with at most 1,800 characters and at most 440 characters each. R0 uses the frozen evidence rule: at most 4 adjacent turns and 1,000 characters.

The model's revision and the file hashes of the dense model are recorded in `models_v1_0.json` at download, before the first evaluation run.

## 5. Measures

For each question and configuration:

- **Hit@4 (primary measure).** 1 if a gold passage is among the 4 primary passages, else 0. The model is asked to cite these passages first.
- **Hit@given.** 1 if a gold passage is among all the passages given to the model (primary passages and context).
- **MRR@10.** The reciprocal rank of the first gold passage in the ranking, 0 if it is not in the top 10.
- **Recall@20.** The share of the gold passages in the top 20.
- **nDCG@10.** Binary gains.

The characters given to the model are reported for each configuration, so that a gain in Hit@given can be compared with its cost.

## 6. Tests

- **Primary test.** R4 against R0 on Hit@4, with an exact two-sided paired sign-flip test on the 40 differences (for binary data this is the exact McNemar test), at α = 0.05.
- **Secondary tests.** R4 against R0 on Hit@given, MRR@10, Recall@20 and nDCG@10. Each uses a paired randomisation (sign-flip) test, exact when 20 or fewer differences are non-zero and otherwise with 100,000 random sign patterns (seed 20261204). The four p-values are adjusted with Holm's method.
- **Reported for every comparison.** The mean difference with a percentile bootstrap 95% interval (10,000 resamples, seed 20261203), and wins, ties and losses per question.
- **Descriptive only (no claims).** The ladder R0 → R1 → R2 → R3 → R4, results by kind (famous, paraphrase, follow-up), and R3 against R4 on the 10 follow-ups (the effect of the rewrite).

A difference of 1-3 questions out of 40 is not treated as established.

## 7. Support checker

**Candidates.** MiniCheck-Flan-T5-Large (Tang et al., EMNLP 2024) and FactCG-DeBERTa-v3-Large (FactCG, NAACL 2025). The cheap second opinion is MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli (MIT), whose contradiction class is reported. A candidate is used only if its weight licence permits it. Every model is pinned by revision and file hashes.

**Unit.** One cited sentence of an accepted draft. A sentence that ends with "?" and a sentence without a marker are not checked.

**Premise.** The cited passages and the 2 turns before each of them, with their speaker labels, in dialogue order, after the work's name. When a sentence cites several passages, the premise joins all of them (as in ALCE).

**Threshold.** A sentence is supported if the checker's support probability is at least 0.5. The threshold is not tuned.

**Action on a draft.**

1. If no sentence is flagged, the draft passes.
2. If one or more sentences are flagged, they are removed, but only if both of these remain true: the draft's first cited sentence is supported, and at least one supported cited sentence remains. The shortened draft must pass the mechanical checks again.
3. Otherwise the draft is rejected with the finding `UNSUPPORTED_CITED_SENTENCE`. The frozen loop then makes its one retry, and after that it falls back.

**Labelled set.** Cited sentences from development answers only: the demo's `check_comparison.py` questions and 18 new ad hoc development questions (section 0, change 2). No I-3 test answer is used. The collection gave 143 natural pairs. The sheet holds 100 of them (an equal share from each system where possible) and the constructed hard negatives, in a seeded random order (seed 20261205). Each item gets one of these labels: supported, not supported, contradicted, not a claim. The rules are in `labelling/LABELLING_RULES_v1_0.md` and are written before labelling starts. Constructed hard negatives are reported separately: speaker swap, negation, reversed comparison and overstated conclusion. The developer writes each one from a natural sentence that the developer judges supported, and checks it against its premise. The source sentence is never one of the sheet's natural items, so no premise is shown with both a sentence and its changed form. Only 8 of the 43 pairs outside the sheet were judged clearly supported statements, so one source sentence can give items of different types, but never two items of the same type. The file `labelling/constructed_v1_0.jsonl` holds 22 items: 6 speaker swaps, 6 negations, 6 overstated conclusions and 4 reversed comparisons (only 4 source sentences hold a comparison or a relation that can be reversed).

**Labellers and agreement.**

1. **Student subset.** 40 items drawn with seed 20261206: 32 natural items and 2 constructed items of each type. The student labels them first, in `labelling/support_sheet_student_v1_0.html`, and saves the labels before ChatGPT labels any item.
2. **ChatGPT.** ChatGPT labels every item, including the subset items. It gets only sections 1-3 of the rules and the items (ID, premise and claim). It never gets the key, the pairs file, a checker score or the student's labels. The items are sent in batches of at most 25. Each batch goes to a new temporary chat (no memory) as one fixed message (`labelling/chatgpt/`). The same model is used for every batch. The model's name and the date are recorded, and the replies are kept unchanged. A reply that misses an item or gives an unknown label is not corrected by hand: that batch is sent again in a new chat, and the reason is recorded.
3. **Agreement.** On the 40 subset items: Cohen's κ ([Cohen, 1960](https://doi.org/10.1177/001316446002000104)) on three categories: supported; unsupported (not supported or contradicted); not a claim. Also reported: the raw agreement, κ on the four labels and the full agreement table.
4. **Reference.** If κ is above 0.60 (substantial agreement or better; [Landis & Koch, 1977](https://doi.org/10.2307/2529310)), the reference is ChatGPT's labels on all items. The measures against the student's labels on the subset are then reported beside them. Otherwise, the reference is the student's labels on the subset, and the measures against ChatGPT's labels are descriptive only. When most items are supported, κ can be low even when the raw agreement is high ([Feinstein & Cicchetti, 1990](https://doi.org/10.1016/0895-4356(90)90158-L)). In that case the rule keeps the student's labels, as in v1.0.

**Measures.** Balanced accuracy (BAcc) at the fixed threshold, with "not supported" and "contradicted" counted together as unsupported. Also reported: precision and recall of the unsupported class, and the confusion matrix, each with Wilson 95% intervals. Two baselines are reported: accept all, and lexical overlap (supported if at least half of the sentence's content terms appear in the premise). All measures use the reference labels; NOT A CLAIM items are left out. The runtime checker is the candidate with the higher BAcc on the natural items of the reference. A tie within 0.02 goes to MiniCheck, because its licence is documented.

**Speed.** Median and 95th-percentile time per answer, measured cold and warm on this laptop.

## 8. Whole system

- **I-3 scenario suite.** The after run uses the suite's pre-registered measures and tests (`experiments/scenario_suite/v1_0/.../PREREGISTRATION_v1_0.md`). Sources v2 is added there as a new system name. The `demo_v1_0` definition is not changed.
- **Development answers, read before any full run.** For 5-10 development questions, read the v2 answers and their passages. Report descriptively: misreadings before and after, the share of answers changed or declined, and the sentences flagged by the checker.
- **Control.** After all I-1 and I-2 changes, the before system runs once more and its transcript must equal the before runs' transcript. This shows that the frozen path is unchanged.

## 9. Limitations stated in advance

- One author wrote the questions and labelled the gold passages, so the labelling may follow the author's reading. The gold notes give the reason for each label.
- The gold set has 40 questions. Only large differences can be shown.
- The student labels only 40 items, so the measures against the student's labels have wide intervals.
- ChatGPT and the checkers are all trained models, so their errors can be alike. The agreement with the student on 40 items limits this risk but does not remove it.
- The student, who labels the subset, also directed the building of the system. The developer, who wrote the constructed items, also built the checker.
- Gold passages were found by searching for words of the known passage. This can favour passages with distinctive words, for every configuration alike.
