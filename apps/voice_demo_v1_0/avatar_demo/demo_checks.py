"""Demo source checks: the frozen S1 checks (policy v1.1) with three known false positives corrected.

The frozen checks (integration v1.0 `inspect_answer`, re-judged by policy v1.1) stay the judge.
This module runs them first and then lifts exactly three findings when, and only when, the cause
is one of these known false positives:

1. Quotation formatting (`NONEXACT_OR_UNCITED_QUOTE`). The frozen check compares characters
   exactly, so a correct quotation is rejected when it differs from the excerpt only in form:
   the Gutenberg excerpts keep the line breaks of the printed text; the model writes typographic
   (curly) apostrophes and quotation marks where Jowett has straight ones; it capitalises the first
   word of a quotation taken from mid-sentence (or the reverse); and it puts a comma, full stop,
   colon or semicolon before the closing quotation mark. Corrected: a quoted span counts as a
   quotation of a cited excerpt when it matches after runs of whitespace become one space,
   typographic apostrophes and quotation marks become straight ones, one such closing
   punctuation mark is dropped, and the case of its first letter is ignored. Every other
   character must match: altered words, omissions marked with "..." and quotations of uncited
   passages are still rejected. Policy v1.1's other quote rules (the user's own words, answers
   that refer to no source) are applied unchanged.
2. A title used as an ordinary word. "Apology", "Republic" and "Symposium" are also common English
   nouns; written in lower case ("an apology"), they are not references to a work. Corrected for
   `NO_SOURCE_CITATION` outside source mode and for the quote rule's test "does the answer refer
   to a source".
3. Interval notation (`UNAPPROVED_BRACKET_SYNTAX`). Intervals such as `[10:00, 10:25)` or
   `[0, 1]` are mathematics, not citation syntax. Corrected: they are removed before the bracket
   test.

Any other finding in the same draft still rejects it. The decision order (rejected, then limited
evidence, then cited, then inquiry) is the frozen one. Each lifted finding is recorded in the
validation record under `demo_corrections`.

`corrected_handle` returns the frozen `handle` with this check in place: the frozen code objects of
`handle` and `run_turn` run unchanged, with the check they call swapped (routing, retrieval,
prompts, retry, fallbacks and history are untouched).
"""

from __future__ import annotations

import re
import types
from collections.abc import Callable
from typing import Any

QUOTE_RISK = "NONEXACT_OR_UNCITED_QUOTE"
BRACKET_RISK = "UNAPPROVED_BRACKET_SYNTAX"
NO_CITATION_RISK = "NO_SOURCE_CITATION"
ORDINARY_WORD_TITLES = ("apology", "republic", "symposium")  # lower case only: common English nouns
INTERVAL = re.compile(r"[\[(]\s*-?\d[\d:.]*\s*,\s*-?\d[\d:.]*\s*[\])]")


_TYPOGRAPHIC = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"'})
_CLOSING = ",.;:"


def _form(text: str) -> str:
    """Whitespace runs as one space, typographic apostrophes and quotation marks as straight ones."""
    return " ".join(text.translate(_TYPOGRAPHIC).split())


def quoted_in(quoted: str, excerpts: list[str]) -> bool:
    """Whether `quoted` is a quotation of one of `excerpts` (already passed through `_form`), up to form."""
    q = _form(quoted)
    forms = {q}
    if q and q[-1] in _CLOSING:
        forms.add(q[:-1].rstrip())
    forms |= {f[0].swapcase() + f[1:] for f in forms if f}
    return any(f and f in e for f in forms for e in excerpts)


class DemoChecks:
    """The corrected check, bound to the loaded frozen modules (`core` = integration v1.0, `v11` = policy v1.1)."""

    def __init__(self, core: types.ModuleType, v11: types.ModuleType):
        self.core = core
        self.v11 = v11

    # -- correction 2: a lower-case title is an ordinary word
    def source_language(self, text: str) -> bool:
        return any(m.group(0) not in ORDINARY_WORD_TITLES for m in self.core.SOURCE_LANGUAGE.finditer(text))

    def refers_to_sources(self, answer: str) -> bool:
        outside = self.core.QUOTES.sub(" ", answer)
        return bool(
            self.core.MARKER.search(outside)
            or self.source_language(outside)
            or self.v11.SOURCE_REFERENCE.search(outside)
        )

    # -- correction 1: quotations compared up to their form
    def quote_problems(self, answer: str, cited: list[dict], mode: str, user_text: str) -> list[str]:
        """Policy v1.1's `quote_problems`, with rule (a) up to form (correction 1) and correction 2 applied."""
        strict = mode == "source" or self.refers_to_sources(answer)
        users = self.v11._norm(user_text)
        excerpts = [_form(h["excerpt"]) for h in cited]
        bad = []
        for q in self.core.QUOTES.finditer(answer):
            val = next(v for v in q.groups() if v is not None)
            if quoted_in(val, excerpts):
                continue  # (a) a quotation of a cited excerpt
            if mode != "source" and self.v11.is_users_words(val, users):
                continue  # (b) the user's own words
            if not strict:
                continue  # (c) no source is referred to
            bad.append(val)
        return bad

    # -- correction 3: interval notation is not citation syntax
    def has_unapproved_brackets(self, answer: str) -> bool:
        remaining = INTERVAL.sub(" ", self.core.MARKER.sub("", answer))
        return "[" in remaining or "]" in remaining

    def inspect_answer(
        self,
        raw: str,
        hits: list[dict],
        mode: str,
        reached_limit: bool,
        risk_inspector: Callable[..., list[str]],
        requested: Any = (),
        user_text: str = "",
    ) -> dict:
        """The frozen check (policy v1.1), then the three corrections; same record, same decision order."""
        v = self.v11.inspect_answer(raw, hits, mode, reached_limit, risk_inspector, requested, user_text)
        answer = v["normalized_answer"]
        refs = v["candidate_refs"]
        cited = [hits[i - 1] for i in refs if 1 <= i <= len(hits)]
        lifted = []
        if QUOTE_RISK in v["risks"] and not self.quote_problems(answer, cited, mode, user_text):
            lifted.append(QUOTE_RISK)
        if BRACKET_RISK in v["risks"] and not self.has_unapproved_brackets(answer):
            lifted.append(BRACKET_RISK)
        if NO_CITATION_RISK in v["risks"] and mode != "source" and not refs and not self.source_language(answer):
            lifted.append(NO_CITATION_RISK)
        if not lifted:
            return dict(v, demo_corrections=[])
        risks = [r for r in v["risks"] if r not in lifted]
        limited = answer.startswith("LIMITED EVIDENCE:") or bool(v["missing_cited_sources"])
        if risks:
            status = "REJECTED"
        elif limited:
            status = "PARTIAL_GROUNDED"
        elif refs:
            status = "GROUNDED_CANDIDATE"
        else:
            status = "INQUIRY_CANDIDATE"
        return dict(v, risks=risks, status=status, demo_corrections=lifted)


def _rebind(fn: Any, **names: Any) -> Any:
    """The same function (same code object) looking up `names` in a copy of its module globals."""
    scope = dict(fn.__globals__)
    scope.update(names)
    copy = types.FunctionType(fn.__code__, scope, fn.__name__, fn.__defaults__, fn.__closure__)
    copy.__kwdefaults__ = fn.__kwdefaults__
    return copy


def corrected_handle(v11: types.ModuleType, checks: DemoChecks) -> Callable[..., tuple[dict, list]]:
    """Policy v1.1's `handle`, running its frozen `run_turn` with the corrected check."""
    run_turn = _rebind(v11.run_turn, inspect_answer=checks.inspect_answer)
    handle: Callable[..., tuple[dict, list]] = _rebind(v11.handle, run_turn=run_turn)
    return handle
