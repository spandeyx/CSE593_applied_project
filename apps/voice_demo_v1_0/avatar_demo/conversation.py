"""Conversation session with per-turn error handling.

Guarantees (each covered by tests/test_conversation.py):
- `Conversation.turn` never raises; every failure returns a fallback answer
  and the session continues;
- only real model answers enter the history; fallback text never does;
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
  the next turn, and each result records the mode its turn started with.
"""

from __future__ import annotations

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
from typing import Any, Protocol

from .backend import InputBudgetError, Prepared
from .speech import clean_for_speech

FALLBACKS = {
    "EMPTY_INPUT": "I did not catch a question. Could you say that again?",
    "INPUT_TOO_LONG": "That is a lot to take in at once. Could you put it more briefly?",
    "CONTROL_TOKENS": "Please rephrase that without special markup characters.",
    "INPUT_BUDGET": "That is too long for me to consider in one turn. Could you shorten it?",
    "MODEL_ERROR": "Something went wrong on my side. Please ask again.",
    "EMPTY_OUTPUT": "I lost my train of thought. Could you ask that again?",
}
ANSWER_STATUSES = ("OK", "LIMIT", "CANCELLED")


class Backend(Protocol):
    special_tokens: set[str]

    def prepare(self, system: str, history: list[dict], user: str) -> Prepared: ...

    def generate(self, prepared: Prepared, max_new_tokens: int | None = None) -> dict: ...

    def stream(
        self,
        prepared: Prepared,
        on_text: Callable[[str], None],
        cancel: threading.Event | None = None,
        max_new_tokens: int | None = None,
    ) -> dict: ...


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
    speech_text: str = ""  # `answer` without Markdown, for text-to-speech
    error: str = ""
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
        self.backend = backend
        self.system_prompt = system_prompt
        self.voice_style = voice_style.strip() if voice_style else None
        self.voice_reminder = voice_reminder.strip() if voice_reminder else None
        self.voice_max_new_tokens = voice_max_new_tokens
        self._voice_mode = False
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

    def reset(self) -> None:
        """Clear the history; waits for a running turn to finish (cancel it first to be quick)."""
        with self._lock:
            self.history = []
            self._log({"event": "reset", "time_utc": datetime.now(UTC).isoformat()})

    def turn(
        self, user_text: Any, on_text: Callable[[str], None] | None = None, cancel: threading.Event | None = None
    ) -> TurnResult:
        """Run one turn. With `on_text`, the answer is streamed fragment by fragment.

        A cancelled (interrupted) streamed turn returns status CANCELLED; the
        text produced so far, trimmed to its last complete sentence, enters the
        history because the user has already heard it. Concurrent calls wait
        for each other.
        """
        with self._lock:
            return self._turn(user_text, on_text, cancel)

    # ----------------------------------------------------------------- helpers
    def _turn(
        self, user_text: Any, on_text: Callable[[str], None] | None, cancel: threading.Event | None
    ) -> TurnResult:
        voice = self._voice_mode  # fixed for this turn, even if switched meanwhile
        self.turns += 1
        text = user_text.strip() if isinstance(user_text, str) else ""
        if not text:
            return self._finish(self._fallback("EMPTY_INPUT", text), voice)
        if len(text) > self.max_user_chars:
            return self._finish(self._fallback("INPUT_TOO_LONG", text), voice)
        if any(tok in text for tok in getattr(self.backend, "special_tokens", ())):
            return self._finish(self._fallback("CONTROL_TOKENS", text), voice)
        system = compose_system(self.system_prompt, self.voice_style if voice else None)
        max_new = self.voice_max_new_tokens if voice else None  # None = backend (research) default
        # The reminder goes into this prompt only; the history below stores `text`.
        prompt_user = f"{text}\n\n{self.voice_reminder}" if voice and self.voice_reminder else text
        try:
            prepared = self.backend.prepare(system, self.history, prompt_user)
        except InputBudgetError as exc:
            return self._finish(self._fallback("INPUT_BUDGET", text, error=str(exc)), voice)
        except Exception as exc:  # noqa: BLE001 - a demo turn must never crash the session
            return self._finish(self._fallback("MODEL_ERROR", text, error=self._describe(exc)), voice)
        t0 = time.monotonic()
        try:
            if on_text is not None:
                gen = self.backend.stream(prepared, on_text, cancel, max_new_tokens=max_new)
            else:
                gen = self.backend.generate(prepared, max_new_tokens=max_new)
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
            self.history += [{"role": "user", "content": text}, {"role": "assistant", "content": answer}]
        if len(self.history) > 2 * self.max_history_pairs:
            self.history = self.history[-2 * self.max_history_pairs :]
        return self._finish(result, voice)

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
