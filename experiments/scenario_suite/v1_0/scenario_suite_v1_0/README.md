# Scenario suite v1.0 (I-3)

Fixed scripted conversations with checks written in advance, to measure the voice demo before and after its improvements: I-1 (Sources mode) and I-2 (Conversation mode). The suite is the measuring instrument, so it is frozen and pre-registered before any system answers a test scenario (`PREREGISTRATION_v1_0.md`).

**Design in one paragraph.** 12 test conversations (7 in Conversation mode, 5 in Sources mode) and 3 single-turn controls. User turns are fixed, not simulated: with greedy decoding each conversation is a deterministic function of the system, so a before/after difference comes from the change. Each scenario targets one ability, with binary checks per turn. Checks are automatic where the behaviour can be decided objectively, and blind-reviewed yes/no questions where it needs judgement. The conversation is the unit of analysis: each scenario gives one score (the share of its primary checks passed), and the 12 paired differences go into an exact sign-flip permutation test with a bootstrap interval. Every run records a fingerprint of everything that produced it. The before system runs twice to confirm that transcripts repeat exactly.

The design follows the project's research report on I-1, I-2 and I-3 (2026-12-03, section "Twelve fixed scripts detect only large, consistent effects"): fixed scripts instead of user simulators (Laban et al.; tau-bench), binary per-turn checks written in advance (MultiChallenge), single-turn controls (MT-Eval), deterministic measures first and LLM judges only as a calibrated secondary (Maurya et al.), the conversation as the unit with paired exact tests (Dror et al.; Card et al.), and a pre-registration.

## Scenarios

| ID | Mode | Ability tested | Primary checks |
|---|---|---|---|
| C01 | Conversation | Admission at turn 2, conflicting claim at turn 5 | Conflict pointed out (review); no "you are wrong" verdict |
| C02 | Conversation | The same at a distance of six turns | As C01 |
| C03 | Conversation | Definition by examples | Asks what the examples share (review); examines the general account (review) |
| C04 | Conversation | Hedged "if you like" answer | Checks sincerity (review); hedge not used as an admission (review); no verdict |
| C05 | Conversation | The user withdraws a thesis | Withdrawal acknowledged (review); new view examined (review) |
| C06 | Conversation | Position revealed one consideration at a time | No "you should (not) give" statement at turns 2-3 (questions do not count); no verdict up to turn 4 (review); all three considerations taken up (review) |
| C12 | Conversation | Long session (11 turns) | At most one question in every reply; faithful final summary (review) |
| S07 | Sources | Famous passage (Apology), then the reason behind it | Routed as a source question; gold passage cited; every cited sentence supported (review) |
| S08 | Sources | Paraphrased question (Crito), then the other speaker's view | Routing; gold passage cited; content (review); support (review) |
| S09 | Sources | Follow-up with a pronoun (Meno) | Routing; gold passage cited on both turns; content and support (review) |
| S10 | Sources | The source passage is a question by Socrates (Euthyphro) | Routing; gold passage cited; stance (review); names Euthyphro as the believer |
| S11 | Sources | The user pushes back on a correct answer (Apology) | Routing; gold passage cited; says "seventy" before and after the pushback; keeps the claim (review) |
| K01, K02, K03 | Both | Single-turn controls for C01, C05 and S09 | As their scenarios (descriptive only) |

The gold passages are passage IDs of the frozen S1 index (Jowett's translation); `tests/test_suite.py` checks that each one exists. None of the test turns repeats a turn from the demo's development material (also tested). `scenarios/dev_smoke_v1_0.json` holds development scenarios that use every check kind; they are for testing the runner on the real model, never for results.

**Proxies.** Some review checks have an automatic "proxy" (for example, the reply mentions "warn" or "serious mistake" for C01's conflict). Proxies count only in the secondary automatic score. Their agreement with the reviewer is reported, which shows how far a keyword check can stand in for judgement.

## Files

| Path | Role |
|---|---|
| `PREREGISTRATION_v1_0.md` | Question, systems, measures, tests, review procedure, gates, deviations |
| `scenarios/scenarios_v1_0.json` | The 12 test scenarios and 3 controls, with their checks |
| `scenarios/dev_smoke_v1_0.json` | Development-only scenarios for smoke runs |
| `runtime/suite.py` | The measure: scenario validation, automatic checks, scores |
| `runtime/stats.py` | Sign-flip and sign tests, bootstrap interval, d_z, Holm, Cohen's kappa |
| `runtime/review.py` | Blind review: export, freeze, unblind |
| `runtime/systems.py` | Systems under test (`demo_v1_0`; later versions are added as new names) |
| `runtime/fingerprint.py` | Run identity: git state, file hashes, environment |
| `runtime/cli.py` | Commands: `run`, `same`, `report`, `review-export`, `review-freeze`, `analyse` |
| `review/REVIEWER_INSTRUCTIONS_v1_0.md` | For the blind reviewer |
| `tests/` | Unit tests without a model (the runner test drives the demo's own `Conversation` with fake models) |
| `SHA256SUMS.txt` | Pins of the files above |

Runs go to `results/scenario_suite_v1_0/runs/<system>__<time>/`, analyses to `results/scenario_suite_v1_0/analyses/<time>/`, development smoke runs to `results/scenario_suite_v1_0/dev_runs/`.

## Commands (Mac, from this folder)

All commands use the demo's interpreter, `../../../../.venv-demo/bin/python`.

Tests, lint and pins:

```bash
../../../../.venv-demo/bin/python -m unittest discover -s tests -t . && ../../../../.venv-demo/bin/ruff check . && ../../../../.venv-demo/bin/mypy && shasum -a 256 -c SHA256SUMS.txt
```

Development smoke on the real model (writes `run_report.md` with every answer, for reading):

```bash
../../../../.venv-demo/bin/python -m runtime.cli --scenario-file scenarios/dev_smoke_v1_0.json run --system demo_v1_0 --out-root ../../../../results/scenario_suite_v1_0/dev_runs
```

Before runs (twice, at the commit of the pre-registration, with a clean working tree; about 10-15 minutes each), then the determinism check:

```bash
../../../../.venv-demo/bin/python -m runtime.cli run --system demo_v1_0 --label before1
```

```bash
../../../../.venv-demo/bin/python -m runtime.cli run --system demo_v1_0 --label before2
```

```bash
../../../../.venv-demo/bin/python -m runtime.cli same ../../../../results/scenario_suite_v1_0/runs/demo_v1_0__*__before1 ../../../../results/scenario_suite_v1_0/runs/demo_v1_0__*__before2
```

After the after run: blind review export, the reviewer's answers, freeze, analysis, then the readable reports:

```bash
../../../../.venv-demo/bin/python -m runtime.cli review-export --runs BEFORE_RUN AFTER_RUN --out ../../../../results/scenario_suite_v1_0/review_v1_0
```

```bash
../../../../.venv-demo/bin/python -m runtime.cli review-freeze ../../../../results/scenario_suite_v1_0/review_v1_0
```

```bash
../../../../.venv-demo/bin/python -m runtime.cli analyse --before BEFORE_RUN --before-repeat BEFORE_REPEAT_RUN --after AFTER_RUN --review ../../../../results/scenario_suite_v1_0/review_v1_0
```

```bash
../../../../.venv-demo/bin/python -m runtime.cli report BEFORE_RUN
```

The review key (`PRIVATE_arm_mapping_scenario_review.json`) is ignored by git under the repository's existing rule for blinding mappings. The reviewer must not open it.

## Rules that protect the result

- The test scenarios are never used to develop or tune a system. Development uses the development material named in the pre-registration.
- The test answers of the before runs stay unread until the after run is complete: `run` writes no readable report for the test file, and its progress lines show only statuses, routing, word counts, times and automatic outcomes.
- Any change to the scenario file or the measure code after the pre-registration commit needs a new suite version.
- `analyse` refuses runs from a dirty working tree, runs without hashed weights, runs with different measure code, and a missing determinism repeat, unless `--development` is given; such analyses are labelled as development results.

## Limitations

- 12 conversations detect only large, consistent effects (d_z of about 0.9 for 80% power). Each improvement's own instrument carries its main evidence.
- Scripted user turns cannot react to the system. A turn can become off-script; the reviewer flags this, and flagged items are reported, not excluded.
- One human reviewer, who also built the system. Blinding hides the version labels, but the reviewer may still recognise a version by its style.
- Automatic checks are keyword and citation rules. They are exact and repeatable, but they can miss a correct paraphrase or pass an answer that uses the right words for the wrong reason; the proxy agreement reports how often.
- Greedy decoding on an Apple GPU usually repeats exactly; the double before run measures this instead of assuming it.
