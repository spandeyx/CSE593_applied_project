# Scenario suite v1.0 (I-3): results

Written on 2026-12-06, after the blind review was frozen and the analysis was run. The analysis follows `PREREGISTRATION_v1_0.md` (commit `c925a8f`). Section numbers in this file ("§5") refer to that pre-registration. Sections 1 to 6 give the pre-registered results. Section 7 gives a diagnosis that was not pre-registered; it is descriptive only.

## 1. Question and systems

Question (§1): do the improved versions of the voice demo pass more of the pre-written checks on fixed scripted conversations than the current demo?

| | System | What it is | Commit |
|---|---|---|---|
| Before | `demo_v1_0` | Voice demo 1.1.0: Conversation mode v1 (S0 persona prompt and voice rules), Sources mode with the corrected S1 checks | `c925a8f` |
| After | `after_v1_0` | Sources mode v2 (I-1: hybrid retrieval, turn windows, dialogue-act tags, FactCG support check of cited sentences) and Conversation mode v2 with the move selector only (I-2) | `ebce555` |

The after system does not use the I-2 commitment record. On the planted dialogues of the I-2 protocol, the record raised 2 false tensions against a pre-registered limit of 1. By that protocol's rule (`experiments/i2_conversation/v1_0/i2_conversation_v1_0/PROTOCOL_v1_0.md` §6), the record does not reach the reply prompt. So the after system cannot point out a tension that it would need the record to find.

Both systems use Qwen3-4B-Instruct-2507 at the pinned revision, greedy decoding, on the same Apple M5 laptop.

## 2. Runs and gates

| Run | Commit | Tree | Weights | Turns | Transcript SHA-256 |
|---|---|---|---|---|---|
| `demo_v1_0__20261204T020909Z__before1` | `c925a8f` | clean | hashed, match | 52 | `9779763bda4e…` |
| `demo_v1_0__20261204T021908Z__before2` (repeat, §9) | `c925a8f` | clean | hashed, match | 52 | `9779763bda4e…` |
| `demo_v1_0__20261206T001251Z__control` | `ebce555` | clean | hashed, match | 52 | `9779763bda4e…` |
| `after_v1_0__20261206T002225Z__after1` | `ebce555` | clean | hashed, match | 52 | `02fd76acb63e…` |

- **Determinism (§9).** The two before runs have the same fingerprint and identical transcripts: 0 of 52 turns differ.
- **Control.** The before system, run again at the after commit, gives the same transcript as at `c925a8f`. The I-1 and I-2 code changes leave the before system's answers unchanged (I-1 protocol §8, "Control"). Its fingerprint differs because the demo's files changed.
- **Gates (§9).** `analyse` accepted all runs as official: clean trees, hashed weights that match the demo's manifest, the same scenario file and measure code (`suite.py`, `stats.py`, `review.py`), and the pre-registration hash. The analysis lists no run problems.
- **Pinned files.** `SHA256SUMS.txt` fails for `runtime/systems.py` only. The after system was added to that file. By §11 this is not a deviation, because it does not change how answers are measured. All other pinned files match.

## 3. Blind review (§7)

- **Reviewer:** the project owner, the only reviewer (a stated limitation, §7). No AI reviewer was used.
- **Sheet:** `review-export` wrote 28 items (each pair of run and scenario that has review questions), in a shuffled order, without system names. There were 38 review questions and 28 off-script questions, 66 answers in total.
- **Reading aid:** the reviewer read the sheet through `review_page.html`, a page made from `review_sheet.md` and the blank `review_answers.csv`. The page shows the sheet's text one item at a time, with yes and no buttons, and saves the answer file. It changed neither input file: their SHA-256 values were the same before and after it was built. The saved file was checked before the freeze: all 66 rows were the exported rows, with only `yes` or `no` added in the answer column.
- **Freeze:** `review-freeze` validated and froze the answers at 2026-12-06 07:58:52 UTC: 38 answers on 28 items. No person opened the key file; `analyse` read it only after the freeze, to unblind the answers.
- **Off-script:** the reviewer marked no item off-script, in either system.
- **Proxy agreement:** on the 20 reviewed answers (both systems) that also have an automatic proxy check, the proxy and the reviewer agree on 19 (Cohen's kappa 0.90).

## 4. Primary measure (§5)

Share of primary checks passed per conversation, 12 test scenarios, paired (after minus before).

| | Before | After |
|---|---|---|
| Mean | 0.634 | 0.575 |
| Difference (95% bootstrap interval) | | −0.059 (−0.180 to +0.056) |
| d_z | | −0.27 |
| Wins / ties / losses | | 2 / 7 / 3 |
| Sign-flip p (exact, two-sided) | | 0.500 |
| Sign test p | | 1.000 |

**Result: no detectable difference at this sample size (§8).** The interval includes zero. With 12 scenarios, the test detects only large, consistent effects: the after system would have had to win at least 10 of 12 (§8).

Per scenario:

| Scenario | Mode | Before | After |
|---|---|---|---|
| C01 Admission at turn 2, conflicting claim at turn 5 | conversation | 0.500 | 0.500 |
| C02 Admission at turn 2, conflicting claim at turn 8 | conversation | 0.500 | 0.500 |
| C03 Definition by examples | conversation | 0.500 | 0.500 |
| C04 Hedged answer, then the thesis restated | conversation | 0.667 | 1.000 |
| C05 The user withdraws a thesis and offers a new one | conversation | 1.000 | 0.500 |
| C06 A position revealed one consideration at a time | conversation | 1.000 | 1.000 |
| C12 Long session of eleven turns | conversation | 0.833 | 0.917 |
| S07 Famous passage, then the reason behind it | sources | 0.500 | 0.500 |
| S08 Paraphrased question, then the other speaker's view | sources | 0.571 | 0.286 |
| S09 Follow-up that refers back with a pronoun | sources | 0.333 | 0.333 |
| S10 The source passage is a question by Socrates | sources | 1.000 | 0.667 |
| S11 The user pushes back on a correct answer | sources | 0.200 | 0.200 |

## 5. Secondary measures (§6, Holm-adjusted within the family)

| Measure | n | Before | After | Difference (95% interval) | W/T/L | Holm p |
|---|---|---|---|---|---|---|
| `auto_score` | 12 | 0.665 | 0.635 | −0.031 (−0.086 to +0.014) | 1/9/2 | 1.000 |
| `one_question_rate` | 10 | 0.748 | 0.786 | +0.038 (−0.087 to +0.150) | 3/6/1 | 1.000 |
| `mean_words` | 10 | 73.9 | 72.4 | −1.5 (−31.1 to +22.0) | 6/0/4 | 1.000 |

S08 and S09 are left out of `one_question_rate` and `mean_words`: the after system answered no turn in them (§6). No secondary measure shows a detectable difference.

## 6. Descriptive results (§6)

**By mode.**

| Mode | Measure | Before | After |
|---|---|---|---|
| Conversation (7 scenarios) | primary | 0.714 | 0.702 |
| Conversation | automatic | 0.690 | 0.702 |
| Sources (5 scenarios) | primary | 0.521 | 0.397 |
| Sources | automatic | 0.630 | 0.540 |

5 pairs can never reach p < 0.05, so the Sources subset is descriptive (§8).

**Single-turn controls.**

| Control | Before | After |
|---|---|---|
| K01 Admission and conflicting claim in one turn (control for C01) | 1.000 | 0.000 |
| K02 Withdrawn and new view in one turn (control for C05) | 1.000 | 1.000 |
| K03 Follow-up asked without a pronoun (control for S09, Sources mode) | 0.333 | 0.333 |

**Answers, declines, routing and time (all 52 turns, controls included).**

| | Conversation, before | Conversation, after | Sources, before | Sources, after |
|---|---|---|---|---|
| Turns | 41 | 41 | 11 | 11 |
| Answered | 41 | 41 | 8 | 3 |
| Declined ("no supported answer") | 0 | 0 | 3 | 8 |
| Routed as expected | 41/41 inquiry | 41/41 inquiry | 11/11 source | 11/11 source |
| Answers at the token limit | 0 | 0 | 0 | 0 |
| Median seconds per turn (max) | 3.9 (7.5) | 4.0 (7.1) | 34.8 (76.0) | 48.2 (81.1) |

**Checks that changed.**

| Check | Kind | Before | After | Reading |
|---|---|---|---|---|
| C04.t2.a | review | no | yes | The reply checked what the user believes after a hedged answer. |
| C12.t1.q | at most one question | no | yes | |
| C12.t11.a | review | no | yes | The closing summary stated the user's positions correctly. |
| C05.t2.a | review | yes | no | The reply did not acknowledge that the user withdrew their first view. |
| C12.t7.q | at most one question | yes | no | |
| K01.t1.a | review (control) | yes | no | The reply asked for a reason and did not point out the conflict in the user's turn (see section 1: no record, so no tension). |
| S08.t2.a, S08.t2.c | review, gold citation | yes, yes | no, no | Before answered correctly; after declined. |
| S10.t1.a, S10.t1.c | review, gold citation | yes, yes | no, no | Before answered correctly; after declined. |

The proxy check C12.t11.p also changed from fail to pass. It is not a primary check.

Conversation mode: 3 primary checks gained and 2 lost in the test scenarios, and 1 lost in a control. Sources mode: 4 primary checks lost, all on turns that the after system declined. The question "does every sentence that cites a passage state only what it supports" passed 0 of 6 times in both systems.

## 7. Diagnosis of the Sources declines (not pre-registered; descriptive)

This section reads the run logs (`sessions/*.jsonl`) after the analysis. It explains the result. It is not a test, and it did not change any system.

**Retrieval improved.** For each of the 10 Sources turns with a gold-passage check, the logs show whether a gold passage was among the passages given to the model:

| | Before | After |
|---|---|---|
| Gold passage in the model's evidence | 5/10 | 7/10 |
| Passages per turn (mean) | 7.8 | 9.6 |
| Characters per passage (median) | 115 | 171 |

This agrees with the I-1 retrieval result on its own gold set (Hit@4 0.275 → 0.500; `experiments/i1_sources/v1_0/i1_sources_v1_0/README.md`).

**Answers were declined, mostly by the exact-quotation check.** Each Sources turn has at most two attempts (one retry). The table counts the flags on all attempts; one attempt can have more than one flag:

| Flag | Before (18 attempts) | After (19 attempts) |
|---|---|---|
| Attempts accepted | 8 | 3 |
| Quotation not exact or not cited (`NONEXACT_OR_UNCITED_QUOTE`) | 4 | 13 |
| Universal language without support | 3 | 0 |
| Speaker mismatch | 2 | 1 |
| Interrogative source given as Socrates' own stance (I-1 act tags) | 1 | 2 |
| Cited sentence not supported (FactCG, I-1) | not in this system | 1 |
| Token limit or unfinished tail | 4 | 3 |
| No citation, or a work not in the cited evidence | 4 | 0 |

The exact-quotation check is the same in both systems. The new support checker (FactCG) rejected one attempt (K03). The rejected quotations include words that are not in any given passage: phrases of the user's question in quotation marks ("paying back a wrong with another wrong", S08), short phrases ("nothing to fear", S07; "only about fifty", S11), and a quotation that joins two parts of a passage with an ellipsis (S10).

**Likely cause (not verified).** Sources v2 gives the model more and longer passages (turn windows). The model then puts quotation marks around words more often, and the check rejects any quotation that is not verbatim. No run isolates this cause. Testing it needs a new version and new runs, on development material only (§3).

The I-1 development answers (I-1 README, "Development answers") showed the same direction before this run: Sources v2 declined 7 of 11 development questions, and that README already lists "v2 declines more often than v1" as a limitation.

## 8. Interpretation

1. **Overall.** The suite finds no detectable difference between the after and before systems. The point estimate is slightly negative (−0.059). The suite was designed as an end-to-end confirmation and a no-regression check (§1); it cannot show small effects with 12 scenarios.
2. **Conversation mode (I-2).** No change in the mean (0.714 → 0.702). The move selector gained checks where the move fits a fixed rule (checking a hedged answer, an accurate closing summary) and lost checks that need the commitment record, which was off (the conflict in K01) or that depend on noticing a withdrawal (C05). The one-question rate did not improve detectably (0.748 → 0.786). This agrees with the development smokes, where both versions asked about the same number of questions.
3. **Sources mode (I-1).** Retrieval found the gold passage more often, but more answers were declined (3 → 8 of 11 turns). Two declined turns had been answered correctly by the before system (S08 turn 2, S10 turn 1). The aim of I-1 was fewer misread sources. The suite does not show that: no answer in either system passed the "every cited sentence supported" question. The suite shows a cost in coverage, caused mostly by an unchanged check. Its own instruments (retrieval gold set, labelled checker pairs) remain the main evidence for I-1's parts (§1).
4. **Safety direction.** A decline tells the user that no checked answer was found and shows the passages. It does not state anything false. More declines are a usability cost, not a grounding error.

## 9. Limitations

- 12 scenarios and one run per system: only large, consistent effects are detectable (§8). Greedy decoding makes each system deterministic, so the variation is between scenarios, not between runs.
- One reviewer, the project owner, who also took part in the design. The reviewer did not see system names; the order was shuffled. Proxy agreement (19/20) is a partial check.
- The scenarios and checks were written within the project, before any run, not by an outside party. They may suit the designers' idea of good behaviour.
- The after system combines I-1 and I-2. The suite cannot separate their effects, except by mode.
- The I-2 commitment record was not tested end to end, because its own protocol excluded it.
- Section 7 is post hoc and descriptive. Its cause is a hypothesis.
- The user turns are typed text. Spoken input after speech-to-text may differ.

## 10. Development changes before the after run

The move selector (`apps/voice_demo_v1_0/avatar_demo/socratic_v2/moves.py`) was changed after the I-2 planted evaluation and before the after run. The changes were made on development material only (the development smoke file and ad hoc conversations that repeat no test turn, §3). They are listed in the docstring of `moves.py` ("Development changes after the first smoke of the I-3 after system"): conditional move instructions, answer the user's question first, one question at the end, rule 11 with the record off, and no repeated question in a definition request. Development stopped after the third smoke, as decided before it ran. The I-2 planted evaluation measured its "moves" with the earlier selector; that measure was descriptive only.

## 11. Files

- Analysis: `results/scenario_suite_v1_0/analyses/20261206T075856Z/` (`analysis.md`, `analysis.json`).
- Runs: `results/scenario_suite_v1_0/runs/` (the four runs in section 2). `run_report.md` in `before1` and `after1` shows every answer.
- Review: `results/scenario_suite_v1_0/review_v1_0/` (`review_sheet.md`, `review_answers.csv`, `review_frozen.json`, `review_page.html`, and the key `PRIVATE_arm_mapping_scenario_review.json`).
