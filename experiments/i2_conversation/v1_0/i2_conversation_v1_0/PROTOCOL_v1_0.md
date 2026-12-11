# Protocol v1.0: Conversation mode v2 (I-2), the commitment record

Written on 2026-12-05, before the commitment record has run on the planted dialogues. The git commit that adds this file is its time stamp. `SHA256SUMS.txt` in the same commit pins this file, the planted dialogues and the evaluator. Every run records the SHA-256 of this file and of the planted file.

## 1. Question

Conversation mode v2 (`apps/voice_demo_v1_0/avatar_demo/socratic_v2/`) adds two parts to the S0 persona prompt and the voice rules, which stay unchanged:

1. **Move selector.** Fixed rules choose one Socratic move per turn. A short instruction for the move, the user's recorded words and the one-question voice reminder go into that turn's prompt only.
2. **Commitment record.** After each answer, a separate call of the same model lists what the user committed to in that turn. Python keeps an item only when its quote is the user's own words, verbatim. Two active items in conflict are put to the user as a question.

This protocol asks one question: **is the record accurate enough to put the user's recorded words, and tensions between them, into the reply prompt?** A misattributed commitment puts words in the user's mouth. The research report rates this as the most harmful error of the design. Its effect on whole conversations is measured by the I-3 scenario suite, not here. The move selector is deterministic. Its rules are covered by unit tests (`tests/test_socratic_v2.py`), and the I-3 suite measures its effect.

## 2. System under test

- `socratic_v2` at the commit of this file: `commitments.py`, `extract.py`, `tensions.py`, `features.py`, `moves.py`, `controller.py`.
- The language model is the demo's Qwen3-4B-Instruct-2507 at the pinned revision, with greedy decoding. The extraction call allows at most 320 new tokens. Its input is the record's active items and one exchange (the partner's message and the user's reply), never the whole transcript.
- Checks on each proposed item (`commitments.Record.apply`):
  - the kind is definition, thesis or admission;
  - the quote is a verbatim part of the user's turn;
  - an admission's partner words are a verbatim part of the partner's message, and the user's words show agreement, not disagreement;
  - the item is not a duplicate;
  - at most 3 items are kept per turn.
- A hedge in the item's sentence ("I suppose", "if you like", "maybe") makes the item hypothetical.
- A withdrawal needs the user's own words of withdrawal.
- Tensions:
  - each new item is paired with the 12 most recent earlier active items that are not hypothetical;
  - a pair is confirmed when the entailment model (`MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli`, pinned in `sources_v2/models_v1_0.json`) gives a contradiction probability of at least 0.9, the higher of the two directions.

## 3. Materials and run conditions

- `planted/dialogues_v1_0.json` holds 8 scripted dialogues. Both sides are fixed, so the record is measured on the same input in every run.
- The partner's messages are written to read like the demo's replies.
- The developer (Claude Code) wrote the dialogues and their planted items on 2026-12-05, before any run of the record on them. The topics are justice, friendship, piety, knowledge, happiness, temperance, whether virtue can be taught, and beauty.
- The file holds:
  - 42 user turns, 6 of them with nothing to record (a greeting, a question, a request);
  - 36 required items, 5 of them hedged, and 4 optional (borderline) items;
  - 15 decoys: partner words that the user does not accept;
  - 3 withdrawals;
  - 4 planted tensions and 16 arguable pairs.
- `i2eval/planted.py` validates the file. Every quote is verbatim in its turn. No user turn repeats a user turn of the I-3 suite (test or development) or of the demo's development material. The check compares strings and reports only counts.
- The evaluation runs once, at a clean commit, with `python -m i2eval.cli evaluate`. It feeds each dialogue to a controller turn by turn, as a conversation would. It records the git state, the hashes of this file, the planted file, the evaluator and `socratic_v2`, and the model identities.
- A technical failure (a crash, not a poor result) allows a rerun at the same commit, reported with its reason.

## 4. Matching

A recorded item matches a planted item when all three conditions hold:

1. both come from the same user turn;
2. the recorded quote covers at least half of the words of one of the planted quotes;
3. when both carry the partner's words, the recorded partner words cover at least half of the planted ones.

Words are lower-case letter and digit runs. Matching is one to one within a turn, best overlap first (`i2eval/evaluate.py`).

## 5. Measures

All measures are pooled over the 8 dialogues, with Wilson 95% intervals:

- **Precision:** matched recorded items / recorded items. Items matched to an optional planted item are left out of both counts.
- **Recall:** matched required items / required items.
- **Kind:** the share of matched items with an accepted kind. **Hedges kept:** planted hedges recorded as hypothetical. **False hedges:** other items recorded as hypothetical.
- **Attribution errors:** recorded items whose partner words cover at least half of a decoy of the same turn. These are the partner's words, recorded as agreed by a user who did not agree.
- **Grounding rate:** items that passed the checks / items the model proposed, with the drop reasons.
- **Withdrawals:** planted withdrawals found, and false withdrawals.
- **Tensions:** planted tensions found and false tensions, under four rules:
  - the run-time rule (NLI ≥ 0.9);
  - the NLI at 0.5;
  - the extraction model's list alone;
  - both (the model's list and NLI ≥ 0.9).

  A false tension is a pair that maps to no planted tension and to no arguable pair.
- **By turn position:** planted, recorded and matched items per turn number, to see drift.
- **Extraction:** parse failures, token-limit hits, seconds and tokens per call.
- **Moves:** the moves chosen on the scripted user turns, descriptive only.
- **Listings:** every recorded item with no planted match, and every planted item not recorded, for reading.

## 6. Decision rule

The after system of the I-3 suite uses Conversation mode v2 with the record (recorded words and tensions in the reply prompt) only if all three conditions hold:

1. precision ≥ 0.80;
2. at most 1 attribution error;
3. at most 1 false tension under the run-time rule.

Otherwise the after system uses the move selector alone: no record, so no recorded words and no tensions reach the prompt (`SocraticController` without an extractor).

The thresholds are a judgement, made before the run. No published accuracy exists for models of 8B or smaller on commitment extraction (research report, I-2). A precision of 0.80 allows at most one recorded item in five that the user did not make. Recall is reported, not used in the decision: a missed commitment costs a less fitting question, while a false one costs the user's trust.

## 7. Development before this protocol

The record was developed from the research report. It was then tried on 7 ad hoc exchanges about moderation and honesty, which are not in the planted file and not in the I-3 material. Three smoke runs were made. The smoke led to these changes:

1. **Quotes.** The model quoted whole user turns. The prompt now asks for the shortest exact words that state the item.
2. **Hedged agreement.** "I guess so, if you put it that way" was dropped as no agreement. Hedged agreement ("I guess so", "I suppose so", "I think so") now counts as agreement, and the hedge then makes the item hypothetical.
3. **Withdrawals.** The model quoted the withdrawn item instead of the user's withdrawing words, so every withdrawal was dropped. A withdrawal is now also accepted when the user's turn contains a revision phrase ("I take back", "I no longer think").
4. **Tensions.** The research report proposed raising a pair only when the extraction model also lists it. In all three smoke runs the model listed no conflict, not even a plain one: "A moderate person is always honest" against "a moderate person has to be dishonest" scored 0.998. The NLI scores of the pairs were bimodal: 0.98 or more, or 0.11 or less. The run-time rule is therefore the NLI alone, with the threshold raised from 0.5 to 0.9 to keep false tensions down. The model's list is still recorded and reported (section 5).

The planted dialogues were not used for any of this.

## 8. Limitations stated in advance

- The developer wrote both the system and the planted dialogues, so the dialogues may suit the system's view of a commitment. Each planted item lists the accepted kinds and quotes, and borderline items are marked optional.
- The partner's messages are scripted. In use, they are the model's own replies, which can be longer and less clear.
- 42 turns and 36 required items give wide intervals. Only 4 tensions are planted, so the tension results are descriptive.
- The user turns are short, typed English. Spoken input after speech-to-text may differ.
- The hedge and revision word lists miss paraphrases.
- Tensions are found only between two items. A conflict that needs three items is not found.
- The record cannot check which item a withdrawal names; a wrong choice counts as a false withdrawal.

## 9. Deviations

Any change to the planted file, the evaluator (`i2eval/`) or the record code (`socratic_v2/commitments.py`, `extract.py`, `tensions.py`, and the hedge and revision lists in `features.py`) after this commit is a deviation. A deviation needs a new protocol version (v1.1), and the results of both versions are reported.
