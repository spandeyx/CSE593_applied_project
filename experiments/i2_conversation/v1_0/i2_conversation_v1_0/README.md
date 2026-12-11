# I-2 instrument: Conversation mode v2, the commitment record

Measures whether the commitment record of Conversation mode v2
(`apps/voice_demo_v1_0/avatar_demo/socratic_v2/`) is accurate enough to put the user's recorded
words, and tensions between them, into the reply prompt. The protocol is `PROTOCOL_v1_0.md`
(pre-registration). The effect on whole conversations is measured by the I-3 scenario suite.

## Contents

| Path | What it is |
|---|---|
| `PROTOCOL_v1_0.md` | Question, system, materials, matching, measures, decision rule, limitations |
| `planted/dialogues_v1_0.json` | 8 scripted dialogues with planted commitments, decoys, withdrawals and tensions |
| `i2eval/planted.py` | Loads and validates the planted file; separation from the I-3 material |
| `i2eval/evaluate.py` | Matching, measures and the decision rule |
| `i2eval/cli.py` | `validate` and `evaluate` |
| `tests/test_i2eval.py` | Tests of the instrument |
| `SHA256SUMS.txt` | Pins the protocol, the planted file and the evaluator |

## Commands

Run from this folder with the demo's environment (`../../../../.venv-demo/bin/python`):

- `python -m i2eval.cli validate`: checks the planted file and its separation (no model).
- `python -m i2eval.cli evaluate`: runs the record on the planted dialogues (loads Qwen3-4B and the
  entailment model; about 5 minutes). Results go to `results/i2_conversation_v1_0/planted/<UTC stamp>/`.
- `python -m unittest discover -s tests`: the instrument's tests.

## Result (run 2026-12-05 22:30 UTC, commit `98cf96e`, clean)

`results/i2_conversation_v1_0/planted/20261205T223005Z/` (`report.md` for reading).

| Measure | Value (Wilson 95%) |
|---|---|
| Precision | 24/24 = 1.00 [0.86, 1.00] |
| Recall | 24/36 = 0.67 [0.50, 0.80] |
| Kind correct (matched) | 23/24 = 0.96 |
| Hedges kept as hypothetical | 3/3; other items made hypothetical 0/21 |
| Attribution errors | 1 |
| Grounding rate | 25/35 = 0.71 (10 drops, all "no clear agreement") |
| Withdrawals found | 2/3; false 0 |
| Planted tensions found (run-time rule, NLI >= 0.9) | 3/4; false 2; arguable raised 2 |
| Planted tensions found (extraction model's list) | 0/4 (the model listed no conflict) |
| Extraction | 42 calls, 0 parse failures, mean 4.6 s (max 8.3 s), 54 tokens |

**Decision (PROTOCOL_v1_0.md section 6): the record does not feed the reply prompt.** Precision
(>= 0.80) and attribution errors (<= 1) pass; false tensions (2, limit 1) fail. The I-3 after
system therefore uses Conversation mode v2 with the move selector alone (`SocraticController`
without an extractor).

Reading of the result:

- The 2 false tensions: D1, "Justice sometimes means holding back what a person is owed" against
  the admission that the knife is his and owed (NLI 0.97); D6, "temperance is always fine" against
  "you should act fast when someone is drowning" (0.97). Both need a third commitment to conflict;
  the planted file does not list them as arguable, so they count as false.
- The attribution error (D4, turn 3) shows a code fault: the user's own thesis "A lucky true belief
  is not knowledge" was kept as an admission to the partner's question, because the agreement list
  contains "true" and "right" as single words, which also match inside a sentence. Fixing it would
  change the record code after the run (a deviation, section 9); it is reported, not fixed.
- Recall: 11 of the 12 missed items come from the 10 proposals the model made as admissions and
  the check dropped for lack of agreement (one proposal in D2 covered two planted items). 6 of the
  10 are theses that open with "No" ("No, they are still my friend"); the others are a thesis with
  a withdrawal (D2), two hedged answers ("I suppose they are", "Probably not") and a plain statement
  (D7). The check worked as meant (no disagreement was recorded as agreement), but the model's kind
  was wrong. The 12th miss is a second item in one turn (D5). The missed withdrawal (D8, turn 5)
  had no proposal at all.
- The 6 planted turns with nothing to record (a greeting, a question, requests) produced no item.
