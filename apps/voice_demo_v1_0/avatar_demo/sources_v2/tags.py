"""Rule-based dialogue acts of the passages (speaker turns of Jowett's translation).

The model must not present a question by Socrates as his assertion, nor an interlocutor's "Yes" as
a claim of its own. Each evidence row therefore carries one of these acts:

- QUESTION: every sentence of the turn is a question ("And is not ignorance the having of a false
  opinion?");
- STATEMENT_THEN_QUESTION: the turn states something and ends with a question ("Very good. And
  is courage a part of virtue?");
- ASSENT: a short turn (at most `SHORT_WORDS` words) that agrees and contains no negation
  ("Certainly.", "Very true, Socrates.", "He assented.");
- DENIAL: a short turn that disagrees ("No, indeed.", "By no means."), including a short first
  clause that ends in "not" or "cannot" ("Clearly not.", "Of course not.", "I suppose not.");
- STATEMENT: anything else, including short replies that are neither ("I do not understand.").

The rules read only the text of the turn. A speaker label ("CRITO:") is removed first; the
narrated dialogues (Apology, Charmides, Lysis, Protagoras) have none. The rules are deliberately
simple; a short reply that could go either way is left a STATEMENT, so ASSENT and DENIAL are
given only when the wording is plain. They are tested on real turns (tests/test_sources_v2.py).
"""

from __future__ import annotations

import re

QUESTION = "QUESTION"
STATEMENT_THEN_QUESTION = "STATEMENT_THEN_QUESTION"
ASSENT = "ASSENT"
DENIAL = "DENIAL"
STATEMENT = "STATEMENT"
ACTS = (QUESTION, STATEMENT_THEN_QUESTION, ASSENT, DENIAL, STATEMENT)

SHORT_WORDS = 12  # an assent or denial is a short turn
SHORT_CLAUSE_WORDS = 4  # "Clearly not.", "I suppose not.", "He cannot."
LABEL = re.compile(r"^\s*[A-Z][A-Z -]{1,30}:\s+")  # the frozen index's speaker-label form
CLOSERS = "\"'\u2019\u201d)]"  # closing quotation marks and brackets after a full stop
CLOSER_CLASS = "[" + re.escape(CLOSERS) + "]"
_SENTENCE_END = re.compile(rf"[.!?]{CLOSER_CLASS}*(?=\s)")
_FIRST_CLAUSE = re.compile("[,;:.!?\u2014]|--")
_ASSENT = re.compile(
    r"^(?:yes|yea|certainly|assuredly|undoubtedly|clearly|exactly|true|very true|most true|quite (?:true|so|right)|"
    r"right|very (?:good|right)|of course|to be sure|no doubt|i agree|i do|i think so|i suppose so|i should say so|"
    r"that is (?:certainly )?(?:true|so|certain|quite true|very true|most true|evident)|it is|so it is|he does|"
    r"they do|it does|precisely|quite correct|"
    r"there is|indeed|by all means|most certainly|that is what i (?:stoutly )?affirm|agreed|granted|surely|just so|"
    r"you are (?:quite )?right|that (?:appears|seems) to be true|i dare say|so i should (?:say|suppose)|"
    r"he (?:assented|agreed|nodded assent))\b",
    re.I,
)
_DENIAL = re.compile(
    r"^(?:no\b(?!\s+doubt)|nay\b|not so\b|not at all\b|by no means\b|not (?:true|i)\b|far from it\b|"
    r"never\b(?!\s+mind)|i do not(?: think so)?(?=[.!,;]|$))",
    re.I,
)
# A narrator's speech tag that ends a turn of the narrated dialogues ("Why not? he said.")
_ATTRIBUTION = re.compile(
    r"^(?:(?:he|she|i|they|we)\s+(?:said|replied|answered|asked|rejoined|added)(?:,?\s+[A-Z][a-z]+)?"
    r"|said\s+(?:he|she|i|[A-Z][a-z]+))\.$",
    re.I,
)
_NEGATION = re.compile(r"\b(?:not|no|never|cannot|nothing|none|neither|nor)\b|n't\b", re.I)


def body(text: str) -> str:
    """The turn without its speaker label, whitespace collapsed."""
    return " ".join(LABEL.sub("", text, count=1).split())


def sentences(text: str) -> list[str]:
    """The sentences of a turn; closing quotation marks stay with the sentence they close."""
    plain = body(text)
    out = []
    start = 0
    for m in _SENTENCE_END.finditer(plain):
        out.append(plain[start : m.end()].strip())
        start = m.end()
    out.append(plain[start:].strip())
    return [s for s in out if s]


def is_question(sentence: str) -> bool:
    return sentence.rstrip().rstrip(CLOSERS).endswith("?")


def _short_negative(plain: str) -> bool:
    """A short first clause that ends in a negation: "Clearly not.", "He cannot.", "I suppose not."."""
    first = _FIRST_CLAUSE.split(plain, maxsplit=1)[0].strip()
    return len(first.split()) <= SHORT_CLAUSE_WORDS and re.search(r"\b(?:not|cannot)$", first, re.I) is not None


def act(text: str) -> str:
    """The dialogue act of one turn (a final speech tag such as "he said." is ignored)."""
    parts = sentences(text)
    while len(parts) > 1 and _ATTRIBUTION.match(parts[-1]):
        parts = parts[:-1]
    plain = " ".join(parts)
    if not plain:
        return STATEMENT
    if parts and is_question(parts[-1]):
        return QUESTION if all(is_question(s) for s in parts) else STATEMENT_THEN_QUESTION
    if len(plain.split()) <= SHORT_WORDS:
        if _DENIAL.match(plain) or _short_negative(plain):
            return DENIAL
        negated = _NEGATION.search(re.sub(r"\bno doubt\b", "", plain, flags=re.I))
        if _ASSENT.match(plain) and not negated:
            return ASSENT
    return STATEMENT


GUIDE = (
    "Each excerpt has an 'act': QUESTION (the speaker only asks; a question asserts nothing), "
    "STATEMENT_THEN_QUESTION (the speaker says something, then asks; only the statement part is asserted, and "
    "whether the other speaker accepts what is asked is shown by the next turn), ASSENT or DENIAL (the speaker "
    "accepts or rejects what the previous turn asked or said), or STATEMENT. "
    "Attribute a view to a speaker only if that speaker states it or assents to it."
)
