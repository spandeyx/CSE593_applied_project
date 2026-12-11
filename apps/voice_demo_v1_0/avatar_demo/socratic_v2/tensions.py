"""Possible tensions between the user's commitments, put to the user only as a question.

The elenchus, on the reading this design follows (Benson; research report, I-2), exposes
inconsistency among the interlocutor's own commitments; it does not prove a thesis false. A tension
is therefore never stated as a refutation: the reply asks the user whether the two things fit, and
the user may keep, revise or drop either.

Each new item is paired with every earlier active, non-hypothetical item (the most recent
`MAX_EARLIER`), as DECODE compares utterance pairs (research report, I-2). A pair is confirmed when
an entailment model gives a contradiction probability of at least `THRESHOLD` for the two
propositions (the higher of the two directions). The model is the I-1 NLI candidate
(MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli, MIT), already pinned in
sources_v2/models_v1_0.json. Hypothetical and withdrawn items never take part.

The research report proposed raising a pair only when the extraction model also lists it. In the
development smoke (PROTOCOL_v1_0.md section 7) the extraction model listed no conflict at all, not
even a plain one ("A moderate person is always honest" against "a moderate person has to be
dishonest", NLI 0.998), so that rule would never raise a tension. The NLI scores were bimodal (0.98
or more, or 0.11 or less). The run-time rule is therefore the NLI alone with the stricter threshold
0.9; the model's list is still recorded, so the evaluation reports the model-only and combined rules
too. False tensions are limited by asking, never asserting, and by raising each pair once.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from .commitments import Commitment

THRESHOLD = 0.9
MAX_EARLIER = 12


class Contradiction(Protocol):
    def contradiction(self, pairs: Sequence[tuple[str, str]]) -> list[float]: ...


@dataclass
class Tension:
    new: str  # id of the later item
    earlier: str
    nli: float | None  # None: no entailment model loaded
    model_listed: bool
    raised_turn: int | None = None

    @property
    def confirmed(self) -> bool:
        return self.nli is not None and self.nli >= THRESHOLD

    def record(self) -> dict[str, Any]:
        return {
            "new": self.new,
            "earlier": self.earlier,
            "nli": None if self.nli is None else round(self.nli, 4),
            "model_listed": self.model_listed,
            "confirmed": self.confirmed,
            "raised_turn": self.raised_turn,
        }


def eligible(c: Commitment) -> bool:
    return c.active and c.kind != "hypothetical"


def scores(nli: Contradiction, pairs: Sequence[tuple[Commitment, Commitment]]) -> list[float]:
    """Contradiction probability per (earlier, new) pair: the higher of both directions."""
    if not pairs:
        return []
    forward = [(a.proposition, b.proposition) for a, b in pairs]
    backward = [(b.proposition, a.proposition) for a, b in pairs]
    probs = nli.contradiction([*forward, *backward])
    n = len(pairs)
    return [max(probs[i], probs[n + i]) for i in range(n)]


def assess(
    nli: Contradiction | None,
    items: Sequence[Commitment],
    added: Sequence[Commitment],
    listed: set[tuple[str, str]],
) -> list[Tension]:
    """Every pair (new item, earlier eligible item); `listed` holds the model's (new, earlier) pairs.

    Without an NLI model nothing is scored, so no tension is confirmed.
    """
    new_ids = {c.id for c in added}
    pairs = []
    for new in added:
        if not eligible(new):
            continue
        earlier = [c for c in items if eligible(c) and c.id not in new_ids and c.turn < new.turn]
        pairs += [(e, new) for e in earlier[-MAX_EARLIER:]]
    probs: list[float | None] = [None] * len(pairs)
    if nli is not None and pairs:
        probs = list(scores(nli, pairs))
    return [
        Tension(new=new.id, earlier=earlier.id, nli=p, model_listed=(new.id, earlier.id) in listed)
        for (earlier, new), p in zip(pairs, probs, strict=True)
    ]
