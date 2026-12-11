"""The record of what the user has committed to, and the checks that guard it.

Formal dialectic keeps a public commitment store per participant that speech acts update (Hamblin
1970; see the research report, I-2). This record keeps the user's store only. Each item has:

- `id` ("c1", "c2", ...), `turn` (the user turn it came from), `kind`:
  - "definition": the user says what something is or means;
  - "thesis": another view of the user's own;
  - "admission": the user clearly agrees to a statement or question of the partner's;
  - "hypothetical": an item from a hedged sentence ("I suppose", "if you like"); it is recorded but
    never used for a tension (the Protagoras rule);
- `quote`: the user's own words, verbatim;
- `asked`: for an admission, the partner's words the user agreed to, verbatim;
- `proposition`: the model's one-sentence paraphrase (used only by the entailment model, never shown
  to the user or put in the reply prompt);
- `status`: "active" or "withdrawn" (with `withdrawn_turn` and `withdrawn_quote`).

`Record.apply` takes one extraction (extract.py) and keeps an item only when every check passes:

1. the kind is one of the model's three kinds (the code, not the model, assigns "hypothetical");
2. the quote is a verbatim part of the user's turn (up to whitespace, typographic quotes, a closing
   comma or full stop and the case of the first letter: `demo_checks.quoted_in`, as in Sources mode);
3. an admission's `asked` is a verbatim part of the partner's previous message, and its quote opens
   with or contains agreement (hedged agreement such as "I guess so" included; the hedge then makes
   the item hypothetical) and does not open with disagreement;
4. the same quote (for an admission: the same quote to the same words of the partner's) is not
   already an active item;
5. at most `MAX_NEW` items per turn (the first ones in the model's order).

A failed item is dropped and kept in the turn's log with its reason, so the share of items that pass
(the grounding rate) can be measured.

A withdrawal needs an active item from an earlier turn and the user's own words of withdrawal: the
model's quote if it is verbatim in the user's turn, otherwise a revision phrase in the turn ("I take
back", "I no longer think"; features.REVISING). The second way was added after the development smoke
(PROTOCOL_v1_0.md section 7), where the model quoted the withdrawn item instead of the withdrawing
words. The model still chooses which item is withdrawn; a wrong choice is a false withdrawal.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from ..demo_checks import _form, quoted_in
from .features import ASSENT, DISSENT, REVISING, hedged

MODEL_KINDS = ("definition", "thesis", "admission")
KINDS = (*MODEL_KINDS, "hypothetical")
MAX_NEW = 3
MAX_PROPOSITION_CHARS = 300
AGREEMENT = re.compile(
    r"\b(?:yes|yeah|yep|certainly|of course|agreed|i agree|agree|right|true|sure|absolutely|definitely|indeed|"
    r"correct|exactly|i accept|granted|fair enough|i guess so|i suppose so|i think so|it seems so|so it seems|"
    r"i'?d say so)\b",
    re.IGNORECASE,
)
SENTENCE = re.compile(r"[^.!?]+[.!?]*")


@dataclass
class Commitment:
    id: str
    turn: int
    kind: str
    quote: str
    proposition: str
    asked: str = ""
    status: str = "active"
    withdrawn_turn: int | None = None
    withdrawn_quote: str = ""

    @property
    def active(self) -> bool:
        return self.status == "active"

    def record(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Applied:
    """What one extraction changed, and what it tried that failed a check."""

    added: list[Commitment] = field(default_factory=list)
    withdrawn: list[str] = field(default_factory=list)
    dropped: list[dict[str, Any]] = field(default_factory=list)
    conflicts: list[tuple[str, str]] = field(default_factory=list)  # (new id, earlier id), as the model listed

    def record(self) -> dict[str, Any]:
        return {
            "added": [c.record() for c in self.added],
            "withdrawn": self.withdrawn,
            "dropped": self.dropped,
            "model_conflicts": [list(p) for p in self.conflicts],
        }


def verbatim(quote: str, text: str) -> bool:
    """Whether `quote` is a verbatim part of `text` (see the module docstring, check 2)."""
    return bool(quote.strip()) and quoted_in(quote, [_form(text)])


def sentences_around(quote: str, text: str) -> str:
    """The sentences of `text` that overlap the quote (the whole text if the quote is not found)."""
    q = _form(quote).rstrip(",.;:")
    t = _form(text)
    start = t.lower().find(q.lower()) if q else -1
    if start < 0:
        return t
    end = start + len(q)
    parts, pos = [], 0
    for s in SENTENCE.findall(t):
        s_start, s_end = pos, pos + len(s)
        pos = s_end
        if s_end > start and s_start < end:
            parts.append(s)
    return " ".join(p.strip() for p in parts) or t


class Record:
    def __init__(self) -> None:
        self.items: list[Commitment] = []
        self._next = 1

    def reset(self) -> None:
        self.items = []
        self._next = 1

    def get(self, cid: str) -> Commitment | None:
        return next((c for c in self.items if c.id == cid), None)

    def active(self) -> list[Commitment]:
        return [c for c in self.items if c.active]

    def snapshot(self) -> list[dict[str, Any]]:
        return [c.record() for c in self.items]

    def apply(self, extraction: dict[str, Any], turn: int, user: str, partner: str) -> Applied:
        """Apply one validated-shape extraction (extract.parse) for user turn `turn`."""
        out = Applied()
        local: dict[int, str] = {}  # index in the model's "new" list -> id given
        for index, item in enumerate(extraction.get("new", [])):
            reason = self._problem(item, user, partner, len(out.added))
            if reason:
                out.dropped.append({"index": index, "reason": reason, "item": item})
                continue
            kind = item["kind"]
            if hedged(sentences_around(item["quote"], user)):
                kind = "hypothetical"
            c = Commitment(
                id=f"c{self._next}",
                turn=turn,
                kind=kind,
                quote=item["quote"].strip(),
                proposition=" ".join(item["proposition"].split()),
                asked=item.get("asked", "").strip() if item["kind"] == "admission" else "",
            )
            self._next += 1
            self.items.append(c)
            out.added.append(c)
            local[index] = c.id
        for w in extraction.get("withdrawn", []):
            target = self.get(w["id"])
            if target is None or not target.active or target.turn >= turn:
                out.dropped.append({"withdrawn": w, "reason": "no_such_active_item"})
            else:
                phrase = REVISING.search(_form(user))
                evidence = w["quote"].strip() if verbatim(w["quote"], user) else (phrase.group(0) if phrase else "")
                if not evidence:
                    out.dropped.append({"withdrawn": w, "reason": "no_withdrawal_in_user_turn"})
                    continue
                target.status, target.withdrawn_turn, target.withdrawn_quote = "withdrawn", turn, evidence
                out.withdrawn.append(target.id)
        for pair in extraction.get("conflicts", []):
            new_id, earlier = local.get(pair["new"]), self.get(pair["with"])
            if new_id is not None and earlier is not None and earlier.turn < turn:
                out.conflicts.append((new_id, earlier.id))
        return out

    def _problem(self, item: dict[str, Any], user: str, partner: str, added: int) -> str:
        if item.get("kind") not in MODEL_KINDS:
            return "unknown_kind"
        quote, proposition = item.get("quote", ""), item.get("proposition", "")
        if not proposition.strip() or len(proposition) > MAX_PROPOSITION_CHARS:
            return "bad_proposition"
        if not verbatim(quote, user):
            return "quote_not_in_user_turn"
        if item["kind"] == "admission":
            asked = item.get("asked", "")
            if not verbatim(asked, partner):
                return "asked_not_in_partner_turn"
            span = sentences_around(quote, user)
            if DISSENT.search(span) or not (ASSENT.search(span) or AGREEMENT.search(quote)):
                return "no_clear_agreement"
        key = (_form(quote).lower(), _form(item.get("asked", "")).lower() if item["kind"] == "admission" else "")
        if any((_form(c.quote).lower(), _form(c.asked).lower()) == key for c in self.active()):
            return "already_recorded"
        if added >= MAX_NEW:
            return "too_many_items"
        return ""
