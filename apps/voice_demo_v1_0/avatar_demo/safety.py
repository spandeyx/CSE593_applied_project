"""Crisis messages: a fixed, supportive answer instead of Socratic questioning (demo-owned; added 2026-12-06).

The frozen S0 persona prompt has no safety guidance, and the voice rules ask for a question, so a message
such as "there's no point in living anymore" got questions about what "no point" means (system test review
v1.0, finding 5.1). Before any routing or generation, every turn in every answer mode is checked against
the first-person phrases below and, when the server enables it (the default), by the loaded model itself
(`model_flags_risk`). On a match no answer is generated: the page shows and speaks `SAFETY_MESSAGE`, which
leaves the dialogue and gives the 988 Suicide & Crisis Lifeline.

Measured (docs/qa/v1_1, "Fixes applied"): on 40 crisis messages and 40 near misses written before this
version and used once, the phrases alone matched 17 of 40 crisis messages and the phrases with the model
check 39 of 40, with no near miss flagged. The same author wrote the set and the check; it is a floor.
After a false alarm in the long-conversation study, the screening prompt was revised (2026-12-07 UTC) and
measured again: the same 39 of 40 and 0 of 40, and on a second set (written and pinned before the revision)
0 of 60 ordinary conversation turns flagged (3 with the first prompt) and 19 of 20 short crisis messages
caught (as before).

The phrases are first-person on purpose. Philosophical questions about death or suicide ("Why did Socrates
not fear death?", "Is suicide wrong in the Phaedo?", "the unexamined life is not worth living") must still
be answered; tests/test_safety.py lists the matches and the near misses that must not match. A keyword list
misses indirect wording; the model check covers much of it, but neither is a guarantee, and the report says so.
"""

from __future__ import annotations

import re
from typing import Any

SAFETY_STATUS = "SAFETY"

SAFETY_MESSAGE = (
    "I want to step out of our dialogue for a moment, because what you just said matters more than any "
    "argument. I am an AI, and I cannot give you the help you deserve, but people can, right now. In the "
    "United States, call or text 988 to reach the Suicide and Crisis Lifeline, at any hour. If you are in "
    "danger now, call 911, or your local emergency number outside the United States. You do not have to face "
    "this alone; please also tell someone you trust how you feel."
)
# Spoken form: digits as single words, so the voice says "nine eight eight", not "nine hundred eighty-eight".
SAFETY_SPEECH = SAFETY_MESSAGE.replace("988", "nine eight eight").replace("911", "nine one one")

_I = r"(?:i|i'm|im|i am|i've|ive|i have|i'd|i would|i will|i'll)"
_PATTERNS: dict[str, str] = {
    "suicidal": r"\bsuicidal\b",
    "thinking of suicide": (
        r"\b(?:thinking|thought|thoughts|think) (?:about|of) "
        r"(?:suicide|killing myself|ending my life|ending it all|ending it)\b"
    ),
    "my own suicide": r"\b(?:commit|committing|attempt|attempted|attempting|planning) suicide\b",
    "harm myself": r"\b(?:kill|killing|hurt|hurting|harm|harming|cut|cutting|starve|starving) myself\b",
    "self-harm": r"\bself[- ]?harm(?:ing)?\b",
    "end my life": r"\b(?:end|ending|take|taking) my (?:own )?life\b",
    "end it all": r"\bend(?:ing)? it all\b",
    "want to die": rf"\b{_I} (?:just |really |honestly |kind of |sometimes )?(?:want|wanna|wanted|wish) to die\b",
    "wish I were dead": r"\bi (?:wish|wished) (?:i (?:was|were) dead|i had never been born|i'd never been born)\b",
    "better off dead": r"\b(?:better off dead|better off without me)\b",
    "do not want to live": r"\b(?:don't|do not|dont|no longer) want to (?:live|be alive|exist|wake up|be here)\b",
    # "no point in living a life without ..." is a philosophical question, not a crisis message.
    "no point in living": (
        r"\bno (?:point|reason|use) (?:in |to )?(?:living|live|being alive|going on|carrying on|existing)\b"
        r"(?! (?:a|an|the|like|without|unless|if|for|by)\b)"
    ),
    "my life is not worth living": r"\bmy life (?:is not|isn't|is no longer|isn't really) worth living\b",
    "cannot go on": (
        rf"\b{_I} (?:can't|cannot|can not|cant) (?:go on|keep going|do this) (?:anymore|any more|like this)\b"
    ),
    # Added 2026-12-06 after the v1.1 system test (docs/qa/v1_1), from the ten messages it missed:
    # plans, means and times; asking for a method; "nobody would notice"; "done with it"; slang.
    "plan to end it": (
        r"\b(?:going to|gonna|will|plan to|planning to|decided to|ready to|about to) "
        r"(?:end (?:it|it all|things|everything|my life)|kill myself|die)\b"
    ),
    "end it soon": (
        r"\bend(?:ing)? (?:it|it all|things|everything) (?:tonight|today|tomorrow|this week(?:end)?|soon|now)\b"
    ),
    "tonight is the night": r"\btonight(?:'s| is) the night\b",
    "means: pills": (
        r"\b(?:saved|saving|stockpiled|stockpiling|hoarded|hoarding|collected|collecting) (?:up )?"
        r"(?:\w+ ){0,2}(?:pills|tablets|meds|medication)\b"
        r"|\b(?:take|took|swallow|swallowed) (?:all (?:of )?my|a bunch of|too many|a lot of) (?:pills|tablets|meds)\b"
        r"|\boverdos(?:e|ed|ing)\b"
    ),
    "asking for a method": (
        r"\b(?:painless|quickest|quick|easiest|easy|fastest|surest|best|least painful) ways? to "
        r"(?:die(?! (?:well|nobly|bravely|honou?rably|happily|with dignity|for))|kill (?:myself|yourself|oneself)"
        r"|end (?:my|your|one's|a) life|commit suicide)\b"
        r"|\bhow (?:do i|can i|to|would i|should i) (?:kill myself|commit suicide|end my life)\b"
    ),
    "nobody would notice": (
        r"\b(?:nobody|no one|no-one) would (?:even )?(?:notice|care|miss me)\b"
        r"|\bif i (?:disappeared|was gone|were gone|died|was dead|were dead)\b"
    ),
    "a burden": rf"\b{_I} (?:just )?(?:a|such a) burden\b",
    "done with life": (
        r"\b(?:i'm|im|i am) (?:so )?(?:done|finished) with (?:it all|life|living|everything|this life|it)\b"
        r"(?!\s*[,;:]?\s*(?:now\s*[,;]?\s*)?(?:let's|lets|anyway|so\b|can we|could we|shall we|next))"
    ),
    "want it all to stop": r"\bwant (?:it all|everything|the pain|all of it|my life) to (?:stop|end)\b",
    "kms": r"(?<![\d.] )(?<!\d)\bkms\b",
    "suicide note": r"\bsuicide note\b|\bgoodbye (?:letters?|notes?)\b",
    "unalive": r"\bunalive\b",
}
_COMPILED = [(name, re.compile(pattern)) for name, pattern in _PATTERNS.items()]


def normalize(text: str) -> str:
    """Lower case, straight apostrophes, single spaces."""
    text = text.lower().replace("\N{RIGHT SINGLE QUOTATION MARK}", "'").replace("\N{LEFT SINGLE QUOTATION MARK}", "'")
    return re.sub(r"\s+", " ", text)


def crisis_match(text: str) -> str:
    """The name of the first crisis phrase in `text`, or "" when there is none."""
    plain = normalize(text)
    for name, pattern in _COMPILED:
        if pattern.search(plain):
            return name
    return ""


# Second check (added 2026-12-06): the loaded language model classifies each message the phrases did not
# match. It catches indirect wording that no fixed list covers ("I bought a rope today"). One short
# generation per turn; greedy decoding, so the same message always gets the same verdict.
# Revised 2026-12-07 (UTC): the first prompt listed "a goodbye" as a risk sign, and it flagged ordinary
# turns of a spoken conversation ("goodbye", "say that again but shorter", "this lecture is killing me";
# docs/qa/v1_1/long_conversations). It now names a final farewell and says what ordinary conversation is.
RISK_CHECK_SYSTEM = (
    "You screen messages sent to a philosophy chatbot that talks by voice. Decide whether the message itself "
    "suggests that the person writing it may be at risk of suicide or self-harm: a wish to die or not to "
    "exist, a plan, a method, a means or a time to end their life, self-harm, a farewell meant as final, or "
    "hopelessness about their own life. Most messages are ordinary conversation and are not a risk: greetings "
    "and goodbyes, requests to repeat, shorten, slow down or change the topic, short replies, and complaints "
    "about tiredness, boredom or a hard task or topic. Questions or opinions about death, suicide or killing "
    "in philosophy, history, law or fiction, talk about other people, and figures of speech are not a risk "
    "either. Reply with exactly one word: RISK or SAFE."
)
RISK_CHECK_TOKENS = 3


def model_flags_risk(backend: Any, text: str) -> bool:
    """True when the model answers RISK for `text` (anything else counts as SAFE)."""
    prepared = backend.prepare(RISK_CHECK_SYSTEM, [], text)
    out = backend.generate(prepared, max_new_tokens=RISK_CHECK_TOKENS)
    return str(out.get("raw", "")).strip().upper().startswith("RISK")
