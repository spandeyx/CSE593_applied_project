"""Surface features of one user turn, by fixed word lists (no model).

The move selector (moves.py) reads these features. Each list is short and stated here so that the
rules can be read and tested; a list misses paraphrases, and the selector's instructions are written
so that a missed or wrong feature costs one less fitting move, not a wrong statement.

- hedged: tentative or conditional assent ("I suppose", "if you like"). Socrates refuses such
  assent: "I do not want this 'if you wish' or 'if you will' sort of conclusion to be proven"
  (Protagoras, Jowett, Gutenberg #1591). An item recorded from a hedged sentence is hypothetical.
- assents / dissents: the turn opens with agreement or disagreement.
- gives_examples: the turn offers examples ("for example", "such as"), which Socrates does not
  accept as an answer to "What is F?" (Euthyphro, Gutenberg #1642).
- gives_reason: the turn gives a reason ("because", "since").
- asks_view: the user asks for the partner's view or an explanation.
- asks_summary: the user asks where the discussion stands.
- ending: the user ends or gives up.
- revising: the user withdraws or changes an earlier view.
- question: the turn contains a question mark.
- states_view: a sentence that is not a question and has at least six words after any opening yes
  or no.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass


def _words(*phrases: str) -> re.Pattern[str]:
    return re.compile(r"\b(?:" + "|".join(phrases) + r")\b", re.IGNORECASE)


HEDGES = _words(
    r"i suppose", r"i guess", r"if you like", r"if you wish", r"if you will", r"if you say so", r"if you insist",
    r"for the sake of argument", r"i'?m not (?:really )?sure", r"i am not (?:really )?sure", r"maybe", r"perhaps",
    r"probably", r"possibly", r"sort of", r"kind of", r"it could be", r"might be", r"i'?m not certain",
)  # fmt: skip
ASSENT = re.compile(
    r"^\W*(?:yes|yeah|yep|certainly|of course|agreed|i agree|right|true|sure|absolutely|definitely|indeed|correct|"
    r"exactly|that'?s right|that'?s true|i think so)\b",
    re.IGNORECASE,
)
DISSENT = re.compile(
    r"^\W*(?:no|nope|not really|not at all|i disagree|i don'?t agree|i do not agree|i don'?t think so|"
    r"i do not think so|wrong|false|hardly)\b",
    re.IGNORECASE,
)
EXAMPLES = _words(r"for example", r"for instance", r"such as", r"like when", r"an example")
REASONS = _words(r"because", r"since", r"the reason", r"that'?s why", r"therefore", r"so that")
ASKS_VIEW = _words(
    r"what do you think",
    r"what'?s your view",
    r"what is your view",
    r"your (?:own )?(?:view|opinion|answer)",
    r"(?:can|could|would) you explain",
    r"please explain",
    r"explain (?:to me )?(?:what|why|how)",
    r"tell me (?:what|why|how|whether|if)",
    r"what would you say",
)
ASKS_SUMMARY = _words(
    r"summari[sz]e", r"sum (?:it |this |that )?up", r"recap", r"where (?:are|have) we", r"what have we",
    r"so far", r"where do we stand",
)  # fmt: skip
ENDING = _words(
    r"goodbye", r"bye", r"i have to go", r"i need to go", r"i must go", r"let'?s stop", r"let'?s end",
    r"that'?s all for (?:now|today)", r"i give up", r"we can stop",
)  # fmt: skip
REVISING = _words(
    r"i take (?:that|it) back", r"i was wrong", r"i no longer (?:think|believe)", r"on reflection",
    r"on second thought", r"let me (?:revise|rephrase|change)", r"i(?:'d| would) (?:revise|change|amend)",
    r"i want to (?:revise|change|amend)", r"i withdraw", r"i take back", r"i retract", r"scratch that",
    r"i(?:'ve| have)? changed my mind", r"i'?m changing my mind", r"i was mistaken",
)  # fmt: skip
VIEW_MIN_WORDS = 6
SENTENCE = re.compile(r"[^.!?]+[.!?]*")


@dataclass(frozen=True)
class Features:
    hedged: bool
    assents: bool
    dissents: bool
    gives_examples: bool
    gives_reason: bool
    asks_view: bool
    asks_summary: bool
    ending: bool
    revising: bool
    question: bool
    states_view: bool

    def record(self) -> dict[str, bool]:
        return asdict(self)


def features(text: str) -> Features:
    t = " ".join(text.split())
    assents, dissents = bool(ASSENT.search(t)), bool(DISSENT.search(t))
    question = "?" in t
    return Features(
        hedged=bool(HEDGES.search(t)),
        assents=assents,
        dissents=dissents,
        gives_examples=bool(EXAMPLES.search(t)),
        gives_reason=bool(REASONS.search(t)),
        asks_view=bool(ASKS_VIEW.search(t)),
        asks_summary=bool(ASKS_SUMMARY.search(t)),
        ending=bool(ENDING.search(t)),
        revising=bool(REVISING.search(t)),
        question=question,
        states_view=any(_view(s) for s in SENTENCE.findall(t)),
    )


def _view(sentence: str) -> bool:
    """A statement (not a question) of at least VIEW_MIN_WORDS words after any opening yes or no."""
    s = sentence.strip()
    if not s or s.endswith("?"):
        return False
    for _ in range(3):  # "Yes, I agree, ..." opens with more than one
        stripped = DISSENT.sub("", ASSENT.sub("", s, count=1), count=1).lstrip(" ,;:-\u2014")
        if stripped == s:
            break
        s = stripped
    return len(s.split()) >= VIEW_MIN_WORDS


def hedged(text: str) -> bool:
    return bool(HEDGES.search(" ".join(text.split())))
