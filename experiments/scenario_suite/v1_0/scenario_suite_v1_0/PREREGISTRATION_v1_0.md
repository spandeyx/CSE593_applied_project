# Pre-registration: scenario suite v1.0 (I-3)

Written on 2026-12-03, before any system has answered a test scenario. The git commit that adds this file is its time stamp. `SHA256SUMS.txt` in the same commit pins this file, the scenario file and the measure code. Every run records the SHA-256 of this file, and the official analysis refuses a run whose recorded hash differs from the file.

## 1. Question

Do the improved versions of the voice demo ("after": I-1 Sources mode and I-2 Conversation mode) pass more of the pre-written checks on fixed scripted conversations than the current demo ("before")?

This suite gives end-to-end confirmation and a no-regression check. It does not replace each improvement's own, larger instrument: the retrieval query set and the hand-labelled checker pairs for I-1, and the scripts with planted commitments for I-2. With 12 conversations, the suite detects only large, consistent effects (section 8).

## 2. Systems

- **Before:** `demo_v1_0` in `runtime/systems.py`, at the commit of this file. This is the voice demo 1.1.0 as a page session uses it: answers "modes", voice mode on, Sources mode with the corrected S1 checks, Qwen3-4B-Instruct-2507 at the pinned revision, greedy decoding.
- **After:** the final demo version with I-1 and I-2, added to `runtime/systems.py` as a new, separately named system before its run. Its name and commit go into the results. Runs of intermediate versions (for example, I-1 only) are descriptive.

## 3. Materials

- `scenarios/scenarios_v1_0.json`: 12 test scenarios (7 in Conversation mode, 5 in Sources mode) and 3 single-turn controls. Each turn's checks were written with the scripts, before any run.
- The scripts are a test set. Nobody develops or tunes a system on them. Development uses the demo's development material (`tests/fixtures/*.json`, `avatar_demo/check_comparison.py`), `scenarios/dev_smoke_v1_0.json` and new ad hoc prompts. A unit test checks that no test turn repeats a development turn. If a test script is used during development, the results are reported as development results.
- The test transcripts of the before runs are not read in full until the after run is complete. Before then, only their statuses, routing and automatic outcomes are checked, to confirm that the runs worked. The behavioural read of real answers before the runs uses the development smoke file.

## 4. Unit of analysis

The scenario (one conversation). Each test scenario gives one score per system. The analysis uses the 12 paired differences (after minus before). Turns are never treated as independent.

## 5. Primary measure and test

- **Measure:** for each test scenario, the share of its primary checks that pass. Primary checks are automatic where the behaviour can be decided objectively (routing, citation of a gold passage, a required or forbidden phrase, the number of questions) and blind-reviewed where it needs judgement (section 7).
- **Hypothesis (two-sided):** the mean paired difference differs from 0.
- **Test:** exact two-sided paired sign-flip permutation test on the 12 differences, all 4,096 sign patterns, alpha 0.05.
- **Effect sizes, always reported:** mean difference with a 95% percentile bootstrap interval (10,000 resamples of scenarios, seed 20261203); d_z; wins, ties and losses; the exact sign test p-value (reported, not the decision rule).

## 6. Secondary measures

One family of three tests, each the paired sign-flip test above, with Holm adjustment within the family:

1. `auto_score`: share of the automatic checks that pass (primary automatic checks and proxies). This measure needs no reviewer.
2. `one_question_rate`: share of a scenario's answers that contain at most one question (the demo's voice rule).
3. `mean_words`: mean words per answer. No direction is "better"; the result is reported as a change.

A scenario with no answer in either run is left out of measures 2 and 3, and the number left out is reported.

Descriptive only (no tests): means by mode; the three controls; per-mode counts of answers, declines, routing, token-limit truncation and latency; agreement of each proxy check with the reviewer (Cohen's kappa); off-script flags.

## 7. Blind review

- **Reviewer:** the project owner. A second human reviewer is not available; single-reviewer judgement is a stated limitation.
- **Procedure:** `review-export` puts every (run, scenario) pair with review questions on one sheet, without system names, in an order shuffled with a random seed. The reviewer answers every question yes or no, following `review/REVIEWER_INSTRUCTIONS_v1_0.md`. If the reviewer cannot decide, the answer is no. The reviewer also marks each item off-script (yes or no). The reviewer does not open the key file. `review-freeze` validates and freezes the answers before `analyse` unblinds them.
- **Citations:** a review question about support (`needs_citations`) is scored no, without review, when the answer cites no passage.
- **AI reviewer:** optional and secondary. If used, it answers the same sheet, and its agreement with the human reviewer is reported as Cohen's kappa. It never replaces the human answers in the primary measure.

## 8. Sample size and interpretation

- 12 test scenarios. The smallest possible p of the sign-flip test is 2/4,096. When all differences have the same size, the test equals the sign test: the after version must win at least 10 of 12 (p = 0.039); 9 of 12 gives p = 0.146.
- A paired t-test with n = 12 has 80% power only for d_z of about 0.9 or more (simulated: 0.81 at d_z = 0.9).
- A non-significant result is reported as "no detectable difference at this sample size", with its interval. Subsets (for example, the 5 Sources scenarios) are descriptive: 5 pairs can never reach p < 0.05.

## 9. Determinism and run conditions

- The before system runs twice at the same commit. `same` compares the two fingerprints and transcripts. If the transcripts are identical, the analysis proceeds. If not, the number of differing turns is reported, the first run is the before run, and the analysis is repeated with the second run as a sensitivity check.
- An official run needs: a clean working tree (no changed tracked files and no untracked files in the suite or the demo), the model weights hashed and matching the demo's manifest, the scenario file and measure code of this commit, and this file's hash recorded. `analyse` refuses runs that fail these gates; `--development` analyses are labelled as such.

## 10. Exclusions and failures

None. Every test scenario counts. A failed turn (decline, fallback or error) fails every automatic check about the answer. Off-script items count and are reported.

## 11. Deviations

Any change to the scenario file or the measure code (`runtime/suite.py`, `runtime/stats.py`, `runtime/review.py`) after this commit is a deviation. A deviation needs a new suite version (v1.1) with its own pre-registration, and both versions' results are reported. A change to `runtime/systems.py` that adds a system is not a deviation, because it does not change how answers are measured.
