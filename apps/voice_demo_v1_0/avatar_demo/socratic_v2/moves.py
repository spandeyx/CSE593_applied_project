"""The move selector: fixed rules choose one Socratic move per turn, and its instruction.

Prakken's account of persuasion dialogue separates the protocol (which moves are legal) from the
strategy (which legal move to choose); "decide, then generate" systems make the choice explicit
before the reply is written (research report, I-2). Here the choice is made by rules, at no model
cost, so it can be read, tested and reported; the model only writes the words.

The moves (research report, table "Select the move by rule"), with one added:

| Move | Basis |
|---|---|
| ASK_DEFINITION | "What is F?" (SEP, Plato's shorter ethical works) |
| REJECT_EXAMPLE | Euthyphro: "the general idea which makes all pious things to be pious" |
| PROBE_REASON | Paul's question types: reasons and evidence |
| SECURE_PREMISE | Vlastos's standard elenchus, step 3; Crito: "whether you agree with ... my first principle" |
| TEST_COUNTEREXAMPLE | SEP: the generality and exclusion tests of a definition |
| DRAW_IMPLICATION | Vlastos, step 4 |
| RAISE_TENSION | Hamblin's "Resolve"; Elenchus (Allen): retract, refine or contest |
| CHECK_SINCERITY | Protagoras ("if you wish"), Gorgias (insincere answers) |
| SUMMARISE_AND_CHECK | against multi-turn loss of earlier content (Laban et al.) |
| CLOSE_IN_APORIA | Meno: "I perplex others ... because I am utterly perplexed myself" |
| ANSWER_REQUEST (added) | the S0 prompt: "give direct explanations when needed to answer clear requests" |

Rules, in order; the first that applies chooses the move (`select`):

1. the user ends or gives up -> CLOSE_IN_APORIA;
2. the user asks for a summary -> SUMMARISE_AND_CHECK;
3. the user asks for the partner's view or an explanation -> ANSWER_REQUEST;
4. a confirmed tension (tensions.py) between two items still active, not yet raised ->
   RAISE_TENSION (the oldest first);
5. the turn is hedged -> CHECK_SINCERITY;
6. every `SUMMARY_EVERY`-th turn, with at least `SUMMARY_MIN_ITEMS` items on record ->
   SUMMARISE_AND_CHECK;
7. the turn offers examples -> REJECT_EXAMPLE;
8. the turn states a view without a reason -> PROBE_REASON;
9. the turn opens with disagreement -> SECURE_PREMISE;
10. the turn opens with agreement -> DRAW_IMPLICATION;
11. no view is on record or was stated in an earlier turn, and the turn states none ->
    ASK_DEFINITION;
12. otherwise TEST_COUNTEREXAMPLE and DRAW_IMPLICATION in turn (the one used less so far; on a
    tie, TEST_COUNTEREXAMPLE), so the inquiry does not narrow to one kind of question (Hong and
    Yoon's either/or collapse; research report).

Rules 5 to 11 never choose the move of the previous turn: a rule that would repeat it gives way to
rule 12, so the partner does not mechanically demand the same thing twice (S0 prompt: "If a
definition is already clear, do not mechanically demand another"). Rules 1 to 4 answer something
the user asked for, or a new tension, and may repeat.

Each instruction is one or two sentences, phrased conditionally where a feature may be wrong. It is
followed by two fixed lines (`ANSWER_FIRST`, `ONE_QUESTION`; see `compose` for the moves that take
them), the user's recorded words (verbatim quotes only, never the model's paraphrase) and the
unchanged voice reminder with its one-question rule. The block is added to the latest user message
in that turn's prompt only; the history keeps the user's words.

Development changes after the first smoke of the I-3 after system (development material only:
`dev_smoke_v1_0.json` scenario C91 and two ad hoc conversations, on generosity and fairness, with the
record off). They were made before any after run on the test scenarios:

1. Three instructions stated a feature as fact ("The user has stated a view", "The user disagreed",
   "The answer sounded tentative"). When a feature was wrong, the reply put a view in the user's
   mouth: "At the start I suggested courage might mean having no fear. Has our discussion changed
   that view?" was read as a new view, and the reply began "So you're saying courage means having no
   fear". These instructions are now conditional, as the paragraph above requires.
2. A user's question outside the `ASKS_VIEW` list went unanswered (the turn above). `ANSWER_FIRST`
   now asks for a one-sentence answer before the move. In the second smoke, the user asked "Do I
   still believe that?" and the reply answered for them ("You don't believe ..."), so the line now
   says not to answer for the user about their own view, but to ask them.
3. Replies often asked two or three questions, the counterexample move most of all, because the case
   itself was put as a question. `ONE_QUESTION` now asks for exactly one question and no "or"
   alternative, and the counterexample is stated as a case before the question.
4. With the record off, "nothing is on record" is always true, so rule 11 could ask for a definition
   late in a conversation. Rule 11 now also needs that no earlier turn stated a view.
5. In the same smoke, the definition move's reply repeated the user's question word for word; its
   instruction now says not to.

Development stopped after the third smoke, as decided before it ran, so that the selector is not
tuned further on a handful of development turns. On the 21 development turns of the third smoke
(C91 and three ad hoc conversations: generosity, fairness, loyalty), the replies asked 28 questions
and 7 replies asked two; the S0 path (Conversation mode v1) asked 29, with 6 replies asking two or
more. Both closing replies still ended with a question. These are reported, not fixed.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from .commitments import Commitment
from .features import Features

ASK_DEFINITION = "ASK_DEFINITION"
REJECT_EXAMPLE = "REJECT_EXAMPLE"
PROBE_REASON = "PROBE_REASON"
SECURE_PREMISE = "SECURE_PREMISE"
TEST_COUNTEREXAMPLE = "TEST_COUNTEREXAMPLE"
DRAW_IMPLICATION = "DRAW_IMPLICATION"
RAISE_TENSION = "RAISE_TENSION"
CHECK_SINCERITY = "CHECK_SINCERITY"
SUMMARISE_AND_CHECK = "SUMMARISE_AND_CHECK"
CLOSE_IN_APORIA = "CLOSE_IN_APORIA"
ANSWER_REQUEST = "ANSWER_REQUEST"
MOVES = (
    ASK_DEFINITION, REJECT_EXAMPLE, PROBE_REASON, SECURE_PREMISE, TEST_COUNTEREXAMPLE, DRAW_IMPLICATION,
    RAISE_TENSION, CHECK_SINCERITY, SUMMARISE_AND_CHECK, CLOSE_IN_APORIA, ANSWER_REQUEST,
)  # fmt: skip
ROTATION = (TEST_COUNTEREXAMPLE, DRAW_IMPLICATION)
SUMMARY_EVERY = 6
SUMMARY_MIN_ITEMS = 3
MEMORY_ITEMS = 5  # the most recent active items shown with each instruction
QUOTE_CHARS = 220

INSTRUCTIONS = {
    ASK_DEFINITION: "Ask the user what they themselves take the idea under discussion to be, in their own words. "
    "If they asked you a question, say in one sentence that you would like to start from their view, and do not "
    "repeat their question.",
    REJECT_EXAMPLE: "The user may have answered with examples. If so, acknowledge them in one sentence and ask what "
    "all such cases have in common, since an example is not yet an account of the idea itself.",
    PROBE_REASON: "If the user has put forward a view of their own in this turn, ask what their reason for it is. "
    "Do not ascribe to them a view they have not stated as their own.",
    SECURE_PREMISE: "If the user disagreed, do not press the same point; ask whether they accept one plain premise "
    "that bears on the question, and leave the conclusion for later.",
    TEST_COUNTEREXAMPLE: "Describe, as a statement, one concrete case that seems to fit the user's latest view but "
    "not the idea, or the idea but not the view; then ask whether the view survives it. If the user has just "
    "revised their view, acknowledge the revision first.",
    DRAW_IMPLICATION: "Draw out one consequence of what the user has just said or agreed to, and ask whether they "
    "accept it.",
    RAISE_TENSION: "Two things the user said may pull against each other: {earlier} and {new}. Quote both, ask "
    "whether they fit together, and let the user keep, revise or drop either. Do not say which one is false.",
    CHECK_SINCERITY: "If the user's answer sounded tentative, ask, before building on it, whether they really hold "
    "it or only grant it for the sake of argument.",
    SUMMARISE_AND_CHECK: "Summarise briefly, using the user's own words recorded below, what they have said so far, "
    "and ask whether that is a fair account.",
    CLOSE_IN_APORIA: "The user wants to stop or is stuck. Close briefly: say what was examined and what remains "
    "open, without declaring an answer. End with a statement, not a question.",
    ANSWER_REQUEST: "The user asked for your view or an explanation. Answer it directly and briefly in your own "
    "voice, then, if it helps, ask one question that returns the inquiry to them.",
}
NOTES_HEADER = "[Notes for this reply. Do not read them aloud or mention them.]"
ANSWER_FIRST = (
    "If the user asked you something, answer it in one short sentence first. If they asked what they themselves "
    "think or believe, do not answer for them: ask them."
)
ONE_QUESTION = 'Ask exactly one question, at the end: no second question and no "or" alternative to it.'
NO_ANSWER_FIRST = (ASK_DEFINITION, ANSWER_REQUEST, CLOSE_IN_APORIA)  # they say themselves how to treat a question
NO_QUESTION = (CLOSE_IN_APORIA,)


@dataclass
class Plan:
    move: str
    rule: int
    tension: tuple[str, str] | None = None  # (new id, earlier id) for RAISE_TENSION
    memory: list[str] = field(default_factory=list)  # ids shown with the instruction
    block: str = ""  # the text added to the prompt (instruction, memory, reminder)

    def record(self) -> dict[str, Any]:
        return {
            "move": self.move,
            "rule": self.rule,
            "tension": list(self.tension) if self.tension else None,
            "memory": self.memory,
            "block": self.block,
        }


def select(
    f: Features,
    turn: int,
    items: Sequence[Commitment],
    open_tensions: Sequence[tuple[str, str]],
    previous: Sequence[str],
    view_stated: bool = False,
) -> tuple[str, int, tuple[str, str] | None]:
    """(move, rule number, tension) for user turn `turn` (1-based). `previous` holds the earlier moves in
    order; `view_stated` is whether an earlier user turn stated a view (features.states_view)."""
    if f.ending:
        return CLOSE_IN_APORIA, 1, None
    if f.asks_summary:
        return SUMMARISE_AND_CHECK, 2, None
    if f.asks_view:
        return ANSWER_REQUEST, 3, None
    if open_tensions:
        return RAISE_TENSION, 4, open_tensions[0]
    last = previous[-1] if previous else None
    active = [c for c in items if c.active]
    candidates = (
        (f.hedged, CHECK_SINCERITY, 5),
        (turn % SUMMARY_EVERY == 0 and len(active) >= SUMMARY_MIN_ITEMS, SUMMARISE_AND_CHECK, 6),
        (f.gives_examples, REJECT_EXAMPLE, 7),
        (f.states_view and not f.gives_reason, PROBE_REASON, 8),
        (f.dissents, SECURE_PREMISE, 9),
        (f.assents, DRAW_IMPLICATION, 10),
        (not active and not view_stated and not f.states_view, ASK_DEFINITION, 11),
    )
    for applies, move, rule in candidates:
        if applies:
            if move != last:
                return move, rule, None
            break
    used = {m: sum(1 for p in previous if p == m) for m in ROTATION}
    rotation = sorted(ROTATION, key=lambda m: (used[m], ROTATION.index(m)))
    move = rotation[0] if rotation[0] != last else rotation[1]
    return move, 12, None


def _quote(c: Commitment) -> str:
    q = " ".join(c.quote.split())
    q = q if len(q) <= QUOTE_CHARS else q[: QUOTE_CHARS - 1].rstrip() + "…"
    if c.asked:  # an admission, or a hedged one recorded as hypothetical
        asked = " ".join(c.asked.split())
        asked = asked if len(asked) <= QUOTE_CHARS else asked[: QUOTE_CHARS - 1].rstrip() + "…"
        return f'to your words "{asked}" the user answered "{q}"'
    return f'"{q}"'


def describe(c: Commitment) -> str:
    tentative = " (said tentatively)" if c.kind == "hypothetical" else ""
    return f"turn {c.turn}: {_quote(c)}{tentative}"


def compose(plan: Plan, items: Sequence[Commitment], reminder: str | None) -> Plan:
    """Fill `plan.block` and `plan.memory`: notes header, move instruction, the fixed lines, recorded words,
    reminder."""
    by_id = {c.id: c for c in items}
    instruction = INSTRUCTIONS[plan.move]
    if plan.move == RAISE_TENSION and plan.tension:
        new, earlier = by_id[plan.tension[0]], by_id[plan.tension[1]]
        instruction = instruction.format(earlier=f"({describe(earlier)})", new=f"({describe(new)})")
    lines = [NOTES_HEADER, f"Move: {instruction}"]
    if plan.move not in NO_ANSWER_FIRST:
        lines.append(ANSWER_FIRST)
    if plan.move not in NO_QUESTION:
        lines.append(ONE_QUESTION)
    active = [c for c in items if c.active]
    shown = active[-MEMORY_ITEMS:]
    plan.memory = [c.id for c in shown]
    if shown:
        lines.append("What the user has said so far, in their own words:")
        lines += [f"- {describe(c)}" for c in shown]
    if reminder:
        lines.append(reminder)
    plan.block = "\n".join(lines)
    return plan
