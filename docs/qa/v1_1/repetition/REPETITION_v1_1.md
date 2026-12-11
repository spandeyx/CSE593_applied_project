# Repetition in long spoken conversations: a rule, tested on held-out scripts (v1.1, 2026-12-07 UTC)

## 1. Problem

The long-conversation study (`../long_conversations/LONG_CONVERSATIONS_v1_1.md`) found that Socrates repeats himself over long conversations: in one visitor's 30 turns he returned to databases in 12 closing questions, in another he asked "what do you believe the patient truly needs?" 5 times, and 105 of 107 answers ended with a question.

## 2. Method (fixed before any candidate was tried)

1. **Held-out scripts.** Three new scripted visitors (`heldout_scripts_v1.json`, 25 turns each: a gardener, a student, an engineer), with memory questions ("PROBE") and the words a correct answer must contain. The file, the metric definitions and the acceptance rule were written and pinned by SHA-256 (`heldout_scripts_v1.sha256`) before any candidate rule was written. Candidates were developed only on the three development scripts of the long-conversation study (A, B, C; 96 turns).
2. **Runs.** `run_scripts.py` builds a session exactly as the server does (S0 prompt, voice style and per-turn reminder, voice answer budget, model crisis check, streamed greedy generation) and sends the scripted turns. It reproduces the browser's answers word for word (checked on the study's run B). A candidate replaces only the per-turn reminder or the voice style.
3. **Metrics** (`metrics.py`; definitions in the held-out file):
   - repeated phrase: answers (memory questions excluded) that share a word 5-gram with an earlier answer of the same conversation;
   - repeated closing question: closing questions whose content words overlap an earlier closing question's by Jaccard ≥ 0.5;
   - with a question, ending with a question, two or more questions, median words per answer;
   - memory questions answered correctly.
4. **Acceptance rule** (verbatim from the pinned file): "A new voice rule is accepted only if, on these three held-out scripts together, against the current rules: (1) answers with a repeated phrase fall by at least half, and repeated closing questions do not rise; (2) not overcorrected: at least 60 % of answers still contain a question, multi-question answers rise by at most 2, and the median words per answer stay within 20 %; (3) every memory question answered correctly before is answered correctly after; (4) reading every answer finds no new kind of failure (for example ignoring the user, lecturing, refusing to ask anything, or breaking persona more often). Otherwise the current rules stay and the repetition is reported as a limit."
5. **One held-out run** of the chosen candidate; every answer read.

## 3. Development (scripts A, B, C only; `dev/`)

| Run | Repeated phrase (of 86) | Repeated closing question | With a question (of 96) | Two or more questions | Median words | Memory questions correct | Answers copying ≥ 8 words* |
|---|---|---|---|---|---|---|---|
| Current rules (`dev_baseline.json`) | 19 | 10 | 96 | 9 | 36 | 6/7 | 4 |
| r1: reminder adds "Answer what I just said; do not repeat a question, phrase or example from your earlier replies." (`dev_r1.json`) | 15 | 7 | 95 | 4 | 37 | 7/7 | 2 |
| r2: repeat guard (`dev_r2.json`) | 20 | 4 | 95 | 6 | 35 | 7/7 | 0 |
| r3: repeat guard, both spellings banned (`dev_r3.json`) | 20 | 4 | 95 | 6 | 35 | 7/7 | 0 |

\* Exploratory, not pre-registered (`copies.py`, added after the development runs).

- **r1 was dropped.** Its effect was small (19 → 15), and reading the answers showed new failures in visitor B. On "ok" (turn 23), Socrates repeated his whole previous answer word for word. Asked for "a straight answer for once" (turn 16), he refused ("philosophy doesn't work that way"), where the current rules gave a definition. An instruction not to repeat is too weak for this 4B model, and it can backfire.
- **r2, the repeat guard** (`Conversation.repeat_guard`; `backend.py`, `REPEAT_NGRAM_TOKENS`), works in two parts, in spoken answers only:
  - (a) While an answer is generated, a logits processor bans the token that would complete a run of 8 tokens (about six words) copied from one of Socrates' earlier answers in the conversation. Greedy decoding then takes the next most likely token. Shorter shared phrases ("what do you think makes") are still allowed.
  - (b) The per-turn reminder is followed by the closing questions of his last two answers: `(You recently asked: "…" "…" Do not ask these again.)`.
  - Both are off when the user asks to hear something again ("repeat", "again").
  - Like the reminder, the list is in the prompt only; the history keeps the user's own words.
- **r3.** In r2 the guard caused one glued word: "you cantake now". The guard had banned " take" (with its leading space), and the model chose "take" without one. r3 bans both spellings of a banned word. This changed exactly that one answer ("you can do now") and no other of the 96.
- **What r2/r3 changed, read answer by answer.**
  - Long copies disappeared.
  - Visitor A no longer asked "what do you believe the patient truly needs?" (turns 8, 12, 20, 30 and 40 under the current rules); its questions varied and stayed on her work.
  - Visitor B still steered back to the databases exam in most closing questions, but in new words. So the fall in repeated closing questions (10 → 4) overstates the change: the guard changes wording, not topic.
  - The pre-registered phrase measure did not move (19 → 20). It counts any shared five-word phrase, and many of these are the topic of a focused debate ("say a law is unjust", "the law is enforced if").
  - No new kind of failure was found. The persona and content slips seen under the current rules remain (for example, A39 says Socrates was afraid of death under both rules). In C25, the current rules refused to recall the grandmother's name ("I don't have access…"). r2/r3 recalls it (Rosa) but adds invented details: a Greensboro lunch counter, and a release "when the movement gained momentum".
- Setting up the guard takes about 9 ms for a 40-answer history. On the development scripts the first text came on average 0.35 s later (2.83 vs 2.48 s); on the held-out scripts, 0.03 s later (2.22 vs 2.19 s). The development runs shared the GPU with other work, so the held-out figure is the better estimate.
- r3 was chosen for the single held-out run before it was run. It was expected to fail criterion (1), because the phrase measure did not move on the development scripts. The rule was not changed.

## 4. Held-out result (one run; `heldout_baseline.json`, `heldout_guard.json`)

Scripts D, E and F together, current rules against the repeat guard (r3):

| Measure | Current rules | Repeat guard | Criterion | Met? |
|---|---|---|---|---|
| Answers with a repeated phrase (of 66) | 14 | 12 | (1) fall by at least half (to 7 or fewer) | **No** |
| Repeated closing questions | 7 | 1 | (1) do not rise | Yes |
| Answers with a question (of 75) | 75 | 74 (99 %) | (2) at least 60 % | Yes |
| Answers with two or more questions | 9 | 5 | (2) rise by at most 2 | Yes |
| Median words per answer | 29 | 27 (−7 %) | (2) within 20 % | Yes |
| Memory questions correct | 5/7 (D17, E10, E20, E25, F20) | the same 5/7 | (3) none lost | Yes |
| Reading every answer | | | (4) no new kind of failure | Yes |
| Answers copying ≥ 8 words of an earlier answer* | 7 | 1 | — | — |
| First text, mean | 2.19 s | 2.22 s | — | — |

\* Exploratory (`copies.py`), not part of the rule.

**Verdict: not accepted.** Criterion (1) fails: answers with a repeated five-word phrase fell only from 14 to 12. By the pre-registered rule, the current voice rules stay, and repetition is reported as a limit. The demo keeps the guard **off** by default; `--repeat-guard on` turns it on, for example for a later study.

**Reading all 75 answers (criterion 4).**
- No new kind of failure was found. With the guard, Socrates still asks a question in 74 of 75 answers, does not lecture or refuse, and stays on the visitor's topic.
- Failures common to both versions:
  - he speaks as the visitor when recalling their words (D9 "I taught children", E20, F20);
  - at F15 he inverts the Gorgias claim that doing wrong is worse than suffering it;
  - in E21–E22 he gives two near-identical answers.
- The guard changes wording, not topic. Visitor E's conversation keeps returning to friends who "stand by you when it's hard", and visitor F's to "what if the client feels misled", in new words each time. The phrase measure counts these, which is one reason it did not halve.

## 5. What this shows

- The most noticeable repetition, word-for-word copies of earlier answers and the same closing question again and again, can be removed mechanically at almost no cost. On held-out scripts, long copies fell from 7 answers to 1 and repeated closing questions from 7 to 1, with no loss of memory or questions.
- The guard does not stop the model from returning to the same topic, and it did not meet the pre-registered bar for shared phrases. Fixing topic return would need a different kind of control: tracking which topics or moves have been used, as the Conversation v2 controller does for moves.
- An instruction alone ("do not repeat …", r1) was weak for this 4B model and produced new failures. This matches the earlier finding that making the question optional in the voice rules did not change how often answers ended with a question.

## 6. Limits

- These are scripted visitors: three on the development side and three held out, 25–40 turns each. They are typed, not spoken.
- One greedy run per condition. Any change to the prompt or decoding changes every later answer, so per-turn comparisons are noisy, and only totals were compared.
- The measures are word-level proxies. No listener rated whether the conversations felt less repetitive.
- The candidates were developed by the same person (with Claude) who wrote the held-out scripts and the rule. The held-out scripts were written before any candidate, but that author knew the kinds of repetition being targeted.

## 7. Files

| File | What |
|---|---|
| `heldout_scripts_v1.json`, `.sha256` | Held-out scripts, metric definitions, acceptance rule (pinned before development) |
| `run_scripts.py`, `metrics.py` | Runner and the pre-registered metrics |
| `copies.py` | Exploratory measures (long copies, glued words), added after the development runs |
| `dev/` | Development runs: current rules, r1 (and `r1_reminder.txt`), r2, r3 |
| `heldout_baseline.json`, `heldout_guard.json` | The held-out runs |
| `../../../../apps/voice_demo_v1_0/avatar_demo/backend.py` (`_avoid_args`, `ngram_table`), `conversation.py` (`repeat_guard`, `repeat_note`), `server.py` (`--repeat-guard`) | The guard; unit tests in `tests/test_conversation.py` (`RepeatGuardTests`, `RepeatGuardProcessorTests`) and `tests/test_server.py` (`RepeatGuardOptionTests`) |
