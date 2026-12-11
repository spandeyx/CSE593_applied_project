"""One conversation's controller: plan the move before a reply, record commitments after it.

`Conversation` (conversation.py) calls, for each plain (not source-checked) answer:

1. `plan(user_text, turn, reminder)` before the reply (`turn` is the conversation's turn index):
   waits for the previous turn's extraction, reads the user's words (features.py) and the record,
   chooses the move (moves.py) and returns the block to add to this turn's prompt;
2. `after_answer(history_before, user_text)` once the answer has entered the history: starts
   the extraction for this user turn (the partner's message it answered is the last assistant message
   of `history_before`). With `background=True` (the server) it runs on a thread while the answer is
   spoken; with `background=False` (evaluation) it runs at once. Either way the next `plan` waits for
   it, so the record a turn sees does not depend on timing.

The backend's GPU lock serialises the extraction with the replies and with speech-to-text.
Source-checked turns (Sources mode) neither plan nor record: their questions are about Plato's texts,
not the user's commitments.

Without an extractor (`extractor=None`) the controller is the move selector alone: nothing is
recorded, so no recorded words and no tensions reach the prompt. This is the fallback setting that
the I-2 protocol names for the case where the record fails its pre-registered bar.

`record()` is the state for the turn log: the items, every extraction with what it added or dropped,
and every tension with its scores.
"""

from __future__ import annotations

import threading
import time
from typing import Any

from . import VERSION, extract, moves, tensions
from .commitments import Record
from .extract import Extraction, Extractor
from .features import features
from .tensions import Contradiction, Tension


class SocraticController:
    def __init__(
        self,
        extractor: Extractor | None,
        nli: Contradiction | None,
        *,
        background: bool = True,
    ):
        self.extractor = extractor
        self.nli = nli
        self.background = background
        self.record_ = Record()
        self.moves: list[str] = []
        self.view_stated = False  # an earlier user turn stated a view (moves rule 11)
        self.tensions: list[Tension] = []
        self.log: list[dict[str, Any]] = []  # one entry per extraction
        self.turn = 0  # the conversation's index of the turn last planned
        self._last_plan: dict[str, Any] = {}
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ public
    @property
    def info(self) -> dict[str, Any]:
        return {
            "version": VERSION,
            "record": self.extractor is not None,
            "extraction_max_new_tokens": self.extractor.max_new_tokens if self.extractor is not None else None,
            "extraction_system_sha256": _sha256(extract.SYSTEM),
            "nli": getattr(self.nli, "model_id", None) if self.nli is not None else None,
            "tension_threshold": tensions.THRESHOLD,
            "summary_every": moves.SUMMARY_EVERY,
            "memory_items": moves.MEMORY_ITEMS,
            "background": self.background,
        }

    def plan(self, user_text: str, turn: int, reminder: str | None) -> moves.Plan:
        self.wait()
        self.turn = turn
        f = features(user_text)
        with self._lock:
            items = list(self.record_.items)
            open_pairs = [(t.new, t.earlier) for t in self.tensions if t.confirmed and t.raised_turn is None]
            open_pairs = [p for p in open_pairs if all(_active(self.record_.get(i)) for i in p)]
            move, rule, tension = moves.select(f, self.turn, items, open_pairs, self.moves, self.view_stated)
            if tension is not None:
                for t in self.tensions:
                    if (t.new, t.earlier) == tension:
                        t.raised_turn = self.turn
            self.moves.append(move)
            self.view_stated = self.view_stated or f.states_view
            plan = moves.compose(moves.Plan(move=move, rule=rule, tension=tension), items, reminder)
        plan_record = plan.record() | {"turn": self.turn, "features": f.record()}
        self._last_plan = plan_record
        return plan

    def after_answer(self, history_before: list[dict], user_text: str) -> None:
        if self.extractor is None:
            return
        partner = next((m["content"] for m in reversed(history_before) if m.get("role") == "assistant"), "")
        turn = self.turn
        if self.background:
            self._thread = threading.Thread(
                target=self._extract, args=(partner, user_text, turn), name="socratic-extract", daemon=True
            )
            self._thread.start()
        else:
            self._extract(partner, user_text, turn)

    def wait(self, timeout: float | None = None) -> None:
        t = self._thread
        if t is not None:
            t.join(timeout)
            if not t.is_alive():
                self._thread = None

    def reset(self) -> None:
        self.wait()
        with self._lock:
            self.record_.reset()
            self.moves, self.tensions, self.log, self.turn, self._last_plan = [], [], [], 0, {}
            self.view_stated = False

    def record(self) -> dict[str, Any]:
        with self._lock:
            return {
                "items": self.record_.snapshot(),
                "tensions": [t.record() for t in self.tensions],
                "extractions": list(self.log),
            }

    def last_plan(self) -> dict[str, Any]:
        return dict(self._last_plan)

    def turn_record(self) -> dict[str, Any]:
        """For the turn log: this turn's plan, the record it saw and the extraction it waited for."""
        with self._lock:
            return {
                "version": VERSION,
                "plan": dict(self._last_plan),
                "items": self.record_.snapshot(),
                "tensions": [t.record() for t in self.tensions],
                "last_extraction": self.log[-1] if self.log else None,
            }

    # ----------------------------------------------------------------- helpers
    def _extract(self, partner: str, user_text: str, turn: int) -> None:
        t0 = time.monotonic()
        assert self.extractor is not None  # after_answer returns early without one
        with self._lock:
            active = self.record_.active()
        ex: Extraction = self.extractor(active, partner, user_text, turn)
        entry: dict[str, Any] = {"extraction": ex.record()}
        try:
            if ex.parsed is not None:
                with self._lock:
                    applied = self.record_.apply(ex.parsed, turn, user_text, partner)
                    items = list(self.record_.items)
                found = tensions.assess(self.nli, items, applied.added, set(applied.conflicts))
                with self._lock:
                    self.tensions += found
                entry |= {"applied": applied.record(), "tensions": [t.record() for t in found]}
        except Exception as exc:  # noqa: BLE001 - a failed update must never break the conversation
            entry["error"] = f"{type(exc).__name__}: {exc}"[:500]
        entry["seconds"] = round(time.monotonic() - t0, 3)
        with self._lock:
            self.log.append(entry)


def _active(c: Any) -> bool:
    return c is not None and c.active and c.kind != "hypothetical"


def _sha256(text: str) -> str:
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class ControllerFactory:
    """Builds one controller per conversation; the entailment model is loaded once and shared."""

    def __init__(self, backend: Any, hf_cache: Any, device: str = "cpu", background: bool = True, record: bool = True):
        from ..sources_v2.support import NLI

        self.backend = backend
        self.record = record
        self.nli = NLI(hf_cache, device=device) if record else None
        self.background = background

    def __call__(self) -> SocraticController:
        extractor = Extractor(self.backend) if self.record else None
        return SocraticController(extractor, self.nli, background=self.background)
