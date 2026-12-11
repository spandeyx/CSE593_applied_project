"""Conversation session with per-turn error handling.

Guarantees (each covered by tests/test_conversation.py):
- `Conversation.turn` never raises; every failure returns a fallback answer
  and the session continues;
- in plain mode, only real model answers enter the history; fallback text
  never does;
- the stored history keeps complete user/assistant pairs, capped at
  `max_history_pairs`; the backend drops the oldest pairs per turn when the
  prompt would exceed the input limit;
- every turn is appended to a JSONL log (flushed per record) when a log path is set;
- voice mode (switchable per session) adds the voice-style rules after the
  unchanged system prompt, appends a one-line reminder to the latest user
  message in the prompt only (the history keeps the user's original words), and
  uses the shorter voice answer budget; with voice mode off, the prompt and
  budget are exactly those of the research S0 runtime;
- turns of one session run one at a time (`turn` and `reset` share a lock), so
  a server may call them from several threads; a voice-mode switch applies from
  the next turn, and each result records the mode its turn started with;
- two answer modes, switchable per session (from the next turn; the history is
  kept). "conversation" (the default): every turn gets the plain answer above.
  When Plato's texts are loaded (grounded.py), each turn is also routed, and a
  turn that S1 would answer from the texts gets a `note` saying the answer is
  not checked against them. "sources": each turn is routed as S1 routes it.
  Plain reasoning gets the plain answer. A source question runs the S1 system
  (grounded): its answer is shown only after the checks, with the passages it
  cites; the history follows the frozen rule (decline messages included, as in
  S1); voice mode does not apply. A question naming a text the index does not
  hold gets a message saying so, which does not enter the history. A stopped
  or failed grounded turn leaves the history unchanged.
- answers "s1" (fixed for the session): every turn runs the S1 system with its
  own routing, as in the comparison.
- crisis messages (safety.py; added 2026-12-06): after the input checks and before any routing, in every
  answer mode, a turn whose text matches a crisis phrase, or (with `model_safety_check`) that the model
  classifies as a risk, gets the fixed SAFETY message (988 Lifeline); no answer is generated. The message
  enters the history, so that later answers know of it. If the model check fails, the turn goes on.
- in sources mode, a turn routed as plain reasoning carries `UNSEARCHED_NOTE` (added 2026-12-06), so that an
  answer not checked against the texts is never shown without a label.
- Conversation mode v2 (improvement I-2, socratic_v2/): with a `controller`, each
  plain answer gets the controller's block (the chosen move, the user's recorded
  words and the voice reminder) in place of the voice reminder, in this turn's
  prompt only, and the controller records the user's commitments after the
  answer. Without a controller (the default), every prompt is exactly as above.
"""

from __future__ import annotations

import contextlib
import json
import re
import threading
import time
import traceback
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

from .backend import InputBudgetError, Prepared
from .grounded import Engine, GroundedCancelled, not_indexed_message, not_indexed_note
from .safety import SAFETY_MESSAGE, SAFETY_SPEECH, SAFETY_STATUS, crisis_match, model_flags_risk
from .speech import clean_for_speech

if TYPE_CHECKING:
    from .socratic_v2.controller import SocraticController

FALLBACKS = {
    "EMPTY_INPUT": "I did not catch a question. Could you say that again?",
    "INPUT_TOO_LONG": "That is a lot to take in at once. Could you put it more briefly?",
    "CONTROL_TOKENS": "Please rephrase that without special markup characters.",
    "INPUT_BUDGET": "That is too long for me to consider in one turn. Could you shorten it?",
    "MODEL_ERROR": "Something went wrong on my side. Please ask again.",
    "EMPTY_OUTPUT": "I lost my train of thought. Could you ask that again?",
}
ANSWER_STATUSES = ("OK", "LIMIT", "CANCELLED")
NO_SUPPORTED_ANSWER = "NO_SUPPORTED_ANSWER"  # a grounded turn declined (its message explains why)
NOT_INDEXED = "NOT_INDEXED"  # the question names a text the index does not hold
ANSWER_MODES = ("conversation", "sources", "s1")
SOURCES_NOTE = "Not checked against Plato's text."
UNSEARCHED_NOTE = "Answered without searching Plato's text."  # sources mode: a turn routed as plain reasoning


class Backend(Protocol):
    special_tokens: set[str]

    def prepare(self, system: str, history: list[dict], user: str) -> Prepared: ...

    def generate(
        self, prepared: Prepared, max_new_tokens: int | None = None, avoid: list[str] | None = None
    ) -> dict: ...

    def stream(
        self,
        prepared: Prepared,
        on_text: Callable[[str], None],
        cancel: threading.Event | None = None,
        max_new_tokens: int | None = None,
        avoid: list[str] | None = None,
    ) -> dict: ...


# Repeat guard (2026-12-07 UTC, docs/qa/v1_1/repetition): off unless `repeat_guard` is set.
REPEAT_REQUEST = re.compile(r"\b(repeat|again)\b", re.IGNORECASE)  # the user asks to hear it again: no guard
_QUESTION = re.compile(r"[^.?!\n]*\?")
RECENT_QUESTIONS = 2


def recent_questions(history: list[dict], k: int = RECENT_QUESTIONS) -> list[str]:
    """The closing questions of the last `k` assistant answers that have one (oldest first), at most 25 words."""
    answers = [m.get("content") or "" for m in history if m.get("role") == "assistant"][-k:]
    closing = [_QUESTION.findall(a) for a in answers]
    return [" ".join(qs[-1].split()[:25]) for qs in closing if qs]


def repeat_note(history: list[dict]) -> str:
    qs = recent_questions(history)
    if not qs:
        return ""
    listed = " ".join(f'"{q}"' for q in qs)
    return f"(You recently asked: {listed} Do not ask these again.)"


def compose_system(system_prompt: str, voice_style: str | None) -> str:
    """System message for one turn: the unchanged system prompt, then the voice rules if given."""
    return f"{system_prompt}\n\n{voice_style}" if voice_style else system_prompt


@dataclass
class TurnResult:
    turn_index: int
    status: str
    user: str
    answer: str
    raw: str = ""
    input_tokens: int = 0
    generated_tokens: int = 0
    dropped_oldest_pairs: int = 0
    generation_reached_limit: bool = False
    elapsed_seconds: float = 0.0
    first_text_seconds: float | None = None
    prompt_sha256: str = ""
    voice_mode: bool = False
    speech_text: str = ""  # `answer` without Markdown (and citation markers), for text-to-speech
    error: str = ""
    answers: str = ""  # the answer mode the turn started with
    route: str = ""  # "inquiry", "source" or "not_indexed" when routed; "" otherwise
    route_rule: str = ""  # why the turn was routed so
    note: str = ""  # conversation mode: the plain answer to a source question is not checked against the texts
    # Grounded turns (Plato's texts) only.
    grounded: bool = False
    grounded_status: str = ""  # the frozen S1 status
    grounded_mode: str = ""  # "source" or "inquiry" (S1's mode for the turn)
    sources: list[dict] = field(default_factory=list)  # passages the answer cites
    passages: list[dict] = field(default_factory=list)  # passages found for a declined source question
    source_cards: list[dict] = field(default_factory=list)  # those passages in context, for the page
    grounded_record: dict = field(default_factory=dict, repr=False)  # the frozen turn record (log only)
    controller: dict = field(default_factory=dict, repr=False)  # Conversation mode v2 only (log only)
    time_utc: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    @property
    def is_answer(self) -> bool:
        return self.status in ANSWER_STATUSES


# Curly quotes are intentional: the model emits them after sentence ends.
_SENTENCE_END = re.compile(r'[.!?…]["”’)\]]*(?=\s|$)')  # noqa: RUF001


def trim_to_last_sentence(text: str, min_chars: int = 40) -> str:
    """Cut a token-limited answer back to its last complete sentence.

    Keeps the text unchanged when no sentence end exists beyond `min_chars`.
    """
    ends = [m.end() for m in _SENTENCE_END.finditer(text)]
    ends = [e for e in ends if e >= min_chars]
    return text[: ends[-1]].rstrip() if ends else text


def complete_sentences(text: str) -> str:
    """The longest prefix of `text` that ends a sentence, or "" if none."""
    ends = [m.end() for m in _SENTENCE_END.finditer(text)]
    return text[: ends[-1]].rstrip() if ends else ""


class Conversation:
    def __init__(
        self,
        backend: Backend,
        system_prompt: str,
        *,
        max_user_chars: int = 2000,
        max_history_pairs: int = 50,
        log_path: Path | None = None,
        session_meta: dict | None = None,
        voice_style: str | None = None,
        voice_reminder: str | None = None,
        voice_max_new_tokens: int | None = None,
        voice_mode: bool = False,
        grounded_engine: Engine | None = None,
        answers: str | None = None,
        controller: SocraticController | None = None,
        model_safety_check: bool = False,
        repeat_guard: bool = False,
    ):
        if not system_prompt.strip():
            raise ValueError("Empty system prompt")
        if voice_style is not None and not voice_style.strip():
            raise ValueError("Empty voice style")
        if voice_reminder is not None and not voice_reminder.strip():
            raise ValueError("Empty voice reminder")
        if voice_max_new_tokens is not None and voice_max_new_tokens < 1:
            raise ValueError("voice_max_new_tokens must be >= 1")
        if voice_mode and voice_style is None:
            raise ValueError("Voice mode needs a voice style")
        answers = answers or "conversation"
        self._check_answers(answers, grounded_engine)
        self.backend = backend
        self.system_prompt = system_prompt
        self.voice_style = voice_style.strip() if voice_style else None
        self.voice_reminder = voice_reminder.strip() if voice_reminder else None
        self.voice_max_new_tokens = voice_max_new_tokens
        self._voice_mode = False
        self.grounded_engine = grounded_engine
        self.controller = controller
        self.model_safety_check = model_safety_check
        self.repeat_guard = repeat_guard
        self.answers = answers
        self._route: tuple[str, str] = ("", "")
        self._note = ""
        self._controller_info: dict = {}
        self._turn_answers = answers
        self._lock = threading.Lock()  # serializes turn() and reset()
        self.max_user_chars = max_user_chars
        self.max_history_pairs = max_history_pairs
        self.history: list[dict] = []
        self.turns = 0
        self.session_id = uuid.uuid4().hex[:12]
        self.log_path = Path(log_path) if log_path else None
        if self.log_path:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            self._log(
                {
                    "event": "session_start",
                    "session_id": self.session_id,
                    "time_utc": datetime.now(UTC).isoformat(),
                    **(session_meta or {}),
                }
            )
        if voice_mode:
            self.set_voice_mode(True)

    # ------------------------------------------------------------------ public
    @property
    def voice_mode(self) -> bool:
        return self._voice_mode

    def set_voice_mode(self, on: bool) -> None:
        """Switch voice mode for the following turns; the history is kept."""
        if on and self.voice_style is None:
            raise ValueError("Voice mode needs a voice style")
        if bool(on) != self._voice_mode:
            self._voice_mode = bool(on)
            self._log({"event": "voice_mode", "on": self._voice_mode, "time_utc": datetime.now(UTC).isoformat()})

    @staticmethod
    def _check_answers(answers: str, engine: Engine | None) -> None:
        if answers not in ANSWER_MODES:
            raise ValueError(f"Unknown answers mode {answers!r}; expected one of {ANSWER_MODES}")
        if answers != "conversation" and engine is None:
            raise ValueError(f"Answers {answers!r} need Plato's texts (a grounded engine)")

    def set_answers(self, answers: str) -> None:
        """Switch the answer mode for the following turns; the history is kept."""
        self._check_answers(answers, self.grounded_engine)
        if answers != self.answers:
            self.answers = answers
            self._log({"event": "answers", "mode": answers, "time_utc": datetime.now(UTC).isoformat()})

    def reset(self) -> None:
        """Clear the history; waits for a running turn to finish (cancel it first to be quick)."""
        with self._lock:
            self.history = []
            if self.controller is not None:
                self.controller.reset()
            self._log({"event": "reset", "time_utc": datetime.now(UTC).isoformat()})

    def turn(
        self,
        user_text: Any,
        on_text: Callable[[str], None] | None = None,
        cancel: threading.Event | None = None,
        on_status: Callable[[str], None] | None = None,
    ) -> TurnResult:
        """Run one turn. With `on_text`, the answer is streamed fragment by fragment.

        A cancelled (interrupted) streamed turn returns status CANCELLED; the
        text produced so far, trimmed to its last complete sentence, enters the
        history because the user has already heard it. Concurrent calls wait
        for each other.

        A grounded turn streams nothing (its answer is checked first); it calls
        `on_status` when it starts, after the input checks and routing: "source" for a
        source question in sources mode, "grounded" for a turn of answers "s1".
        """
        with self._lock:
            return self._turn(user_text, on_text, cancel, on_status)

    # ----------------------------------------------------------------- helpers
    def _turn(
        self,
        user_text: Any,
        on_text: Callable[[str], None] | None,
        cancel: threading.Event | None,
        on_status: Callable[[str], None] | None = None,
    ) -> TurnResult:
        voice = self._voice_mode
        self.turns += 1
        self._route = ("", "")  # recorded on this turn's result by _finish
        self._note = ""  # likewise, on a plain answer only
        self._controller_info = {}  # likewise, on a plain answer with a controller only
        self._turn_answers = mode = self.answers  # fixed for this turn, even if switched meanwhile
        text = user_text.strip() if isinstance(user_text, str) else ""
        if not text:
            return self._finish(self._fallback("EMPTY_INPUT", text), voice)
        if len(text) > self.max_user_chars:
            return self._finish(self._fallback("INPUT_TOO_LONG", text), voice)
        if any(tok in text for tok in getattr(self.backend, "special_tokens", ())):
            return self._finish(self._fallback("CONTROL_TOKENS", text), voice)
        matched = crisis_match(text) or self._model_safety(text)
        if matched:  # before routing, in every answer mode: the model does not answer
            return self._safety_turn(text, matched, voice)
        route, rule = "", ""
        if mode == "s1":
            return self._grounded_turn(text, cancel, on_status, "auto", route, rule)
        engine = self.grounded_engine
        if mode == "conversation" and engine is not None:
            try:  # only for the note: a routing failure must not cost the plain answer
                r = engine.route(self.history, text)
                self._route = (r.kind, r.rule)
                if r.kind == "source":
                    self._note = SOURCES_NOTE
                elif r.kind == "not_indexed":
                    self._note = not_indexed_note(r.not_indexed)
            except Exception:  # noqa: BLE001
                self._route = ("", "")
        if mode == "sources":
            assert engine is not None  # checked when the mode was set
            try:
                r = engine.route(self.history, text)
            except Exception as exc:  # noqa: BLE001 - a demo turn must never crash the session
                return self._finish(self._fallback("MODEL_ERROR", text, error=self._describe(exc)), voice)
            route, rule = r.kind, r.rule
            self._route = (route, rule)
            if r.kind == "inquiry":
                self._note = UNSEARCHED_NOTE  # the plain answer below is not checked against the texts
            if r.kind == "source":
                return self._grounded_turn(text, cancel, on_status, "source", route, rule)
            if r.kind == "not_indexed":
                message = not_indexed_message(r.not_indexed, engine.works)
                result = TurnResult(
                    turn_index=self.turns, status=NOT_INDEXED, user=text, answer=message, route=route, route_rule=rule
                )
                return self._finish(result, False)
        system = compose_system(self.system_prompt, self.voice_style if voice else None)
        max_new = self.voice_max_new_tokens if voice else None  # None = backend (research) default
        # The reminder (or the controller's block) goes into this prompt only; the history below stores `text`.
        prompt_user = f"{text}\n\n{self.voice_reminder}" if voice and self.voice_reminder else text
        guard = voice and self.repeat_guard and self.controller is None and not REPEAT_REQUEST.search(text)
        avoid = [m["content"] for m in self.history if m["role"] == "assistant"] if guard else []
        note = repeat_note(self.history) if guard else ""
        if note:
            prompt_user = f"{prompt_user}\n{note}"
        if self.controller is not None:
            try:
                plan = self.controller.plan(text, self.turns, self.voice_reminder if voice else None)
                prompt_user = f"{text}\n\n{plan.block}"
                self._controller_info = self.controller.turn_record()
            except Exception as exc:  # noqa: BLE001 - without a plan, the turn gets the v1 prompt
                self._controller_info = {"error": self._describe(exc)}
        try:
            prepared = self.backend.prepare(system, self.history, prompt_user)
        except InputBudgetError as exc:
            return self._finish(self._fallback("INPUT_BUDGET", text, error=str(exc)), voice)
        except Exception as exc:  # noqa: BLE001 - a demo turn must never crash the session
            return self._finish(self._fallback("MODEL_ERROR", text, error=self._describe(exc)), voice)
        t0 = time.monotonic()
        try:
            if on_text is not None:
                extra = {"avoid": avoid} if avoid else {}
                gen = self.backend.stream(prepared, on_text, cancel, max_new_tokens=max_new, **extra)
            else:
                gen = self.backend.generate(prepared, max_new_tokens=max_new, **({"avoid": avoid} if avoid else {}))
        except Exception as exc:  # noqa: BLE001
            return self._finish(
                self._fallback("MODEL_ERROR", text, error=self._describe(exc), prepared=prepared), voice
            )
        raw = (gen.get("raw") or "").strip()
        cancelled = bool(gen.get("cancelled"))
        if not raw:
            if cancelled:
                return self._finish(
                    TurnResult(
                        turn_index=self.turns,
                        status="CANCELLED",
                        user=text,
                        answer="",
                        input_tokens=prepared.input_tokens,
                        dropped_oldest_pairs=prepared.dropped_oldest_pairs,
                        prompt_sha256=prepared.prompt_sha256,
                    ),
                    voice,
                )
            return self._finish(self._fallback("EMPTY_OUTPUT", text, prepared=prepared), voice)
        limited = bool(gen.get("generation_reached_limit"))
        if cancelled:
            answer = complete_sentences(raw)  # only what forms complete sentences
        elif limited:
            answer = trim_to_last_sentence(raw)
        else:
            answer = raw
        status = "CANCELLED" if cancelled else ("LIMIT" if limited else "OK")
        result = TurnResult(
            turn_index=self.turns,
            status=status,
            user=text,
            answer=answer,
            raw=raw,
            input_tokens=prepared.input_tokens,
            generated_tokens=int(gen.get("generated_tokens", 0)),
            dropped_oldest_pairs=prepared.dropped_oldest_pairs,
            generation_reached_limit=limited,
            elapsed_seconds=float(gen.get("elapsed_seconds", round(time.monotonic() - t0, 3))),
            first_text_seconds=gen.get("first_text_seconds"),
            prompt_sha256=prepared.prompt_sha256,
        )
        if answer:
            before = list(self.history)
            self.history += [{"role": "user", "content": text}, {"role": "assistant", "content": answer}]
            if self.controller is not None and "plan" in self._controller_info:
                try:
                    self.controller.after_answer(before, text)
                except Exception as exc:  # noqa: BLE001 - recording must never cost the answer
                    self._controller_info["after_answer_error"] = self._describe(exc)
        if len(self.history) > 2 * self.max_history_pairs:
            self.history = self.history[-2 * self.max_history_pairs :]
        return self._finish(result, voice)

    def _grounded_turn(
        self,
        text: str,
        cancel: threading.Event | None,
        on_status: Callable[[str], None] | None,
        mode: str,
        route: str,
        rule: str,
    ) -> TurnResult:
        engine = self.grounded_engine
        assert engine is not None  # checked in __init__
        if on_status is not None:
            with contextlib.suppress(Exception):  # a status hint must never break the turn
                on_status("source" if route == "source" else "grounded")
        try:
            g = engine.turn(self.history, text, cancel, mode)
        except GroundedCancelled:
            result = TurnResult(turn_index=self.turns, status="CANCELLED", user=text, answer="")
            return self._finish(self._mark_grounded(result, route, rule), False)
        except Exception as exc:  # noqa: BLE001 - a demo turn must never crash the session
            result = self._fallback("MODEL_ERROR", text, error=self._describe(exc))
            return self._finish(self._mark_grounded(result, route, rule), False)
        attempts = g.record.get("attempts", [])
        chosen = g.record.get("chosen_attempt")
        result = TurnResult(
            turn_index=self.turns,
            status="OK" if g.is_answer else NO_SUPPORTED_ANSWER,
            user=text,
            answer=g.answer,
            raw=attempts[chosen - 1]["raw"] if chosen else "",
            input_tokens=max((a["input_tokens"] for a in attempts), default=0),
            generated_tokens=sum(a["generated_tokens"] for a in attempts),
            dropped_oldest_pairs=int(g.record.get("history_dropped_pairs", 0)),
            elapsed_seconds=g.elapsed_seconds,
            prompt_sha256=attempts[chosen - 1]["prompt_sha256"] if chosen else "",
            speech_text=g.speech,
            grounded_status=g.status,
            grounded_mode=g.mode,
            sources=g.sources,
            passages=g.passages,
            source_cards=g.source_cards,
            grounded_record=g.record,
        )
        self.history = g.history
        if len(self.history) > 2 * self.max_history_pairs:
            self.history = self.history[-2 * self.max_history_pairs :]
        return self._finish(self._mark_grounded(result, route, rule), False)

    def _model_safety(self, text: str) -> str:
        """The model's own crisis check (safety.py), for messages the phrases did not match."""
        if not self.model_safety_check:
            return ""
        try:
            return "model check" if model_flags_risk(self.backend, text) else ""
        except Exception:  # noqa: BLE001 - the check must never block an answer; the phrases still apply
            return ""

    def _safety_turn(self, text: str, matched: str, voice: bool) -> TurnResult:
        """The fixed crisis answer (safety.py). It enters the history, so that later answers know of it."""
        result = TurnResult(
            turn_index=self.turns,
            status=SAFETY_STATUS,
            user=text,
            answer=SAFETY_MESSAGE,
            speech_text=SAFETY_SPEECH,
            route="safety",
            route_rule=matched,
        )
        self.history += [{"role": "user", "content": text}, {"role": "assistant", "content": SAFETY_MESSAGE}]
        if len(self.history) > 2 * self.max_history_pairs:
            self.history = self.history[-2 * self.max_history_pairs :]
        return self._finish(result, voice)

    @staticmethod
    def _mark_grounded(result: TurnResult, route: str, rule: str) -> TurnResult:
        result.grounded = True
        result.route, result.route_rule = route, rule
        return result

    def _fallback(self, code: str, text: str, error: str = "", prepared: Prepared | None = None) -> TurnResult:
        return TurnResult(
            turn_index=self.turns,
            status=code,
            user=text,
            answer=FALLBACKS[code],
            error=error,
            input_tokens=prepared.input_tokens if prepared else 0,
            dropped_oldest_pairs=prepared.dropped_oldest_pairs if prepared else 0,
            prompt_sha256=prepared.prompt_sha256 if prepared else "",
        )

    @staticmethod
    def _describe(exc: Exception) -> str:
        tb = traceback.format_exception_only(type(exc), exc)
        return "".join(tb).strip()[:2000]

    def _finish(self, result: TurnResult, voice: bool) -> TurnResult:
        result.voice_mode = voice
        result.answers = self._turn_answers
        if not result.grounded and self._controller_info:
            result.controller = self._controller_info
        if not result.route:
            result.route, result.route_rule = self._route
        if result.is_answer and not result.grounded and result.status != "CANCELLED" and result.route:
            result.note = self._note
        if not result.speech_text:  # grounded answers come with their own (marker-free) speech text
            result.speech_text = clean_for_speech(result.answer)
        self._log({"event": "turn", **asdict(result)})
        return result

    def _log(self, record: dict) -> None:
        if not self.log_path:
            return
        try:
            line = json.dumps(record, ensure_ascii=False, sort_keys=True, default=str)
            with self.log_path.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
                f.flush()
        except Exception:  # noqa: BLE001 - logging must never break a conversation
            pass
