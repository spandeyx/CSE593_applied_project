"""Test doubles: a word-level fake tokenizer, a scriptable fake backend, fake speech models."""

from __future__ import annotations

import hashlib
import threading

import numpy as np

from avatar_demo.backend import InputBudgetError, Prepared, build_prompt
from avatar_demo.grounded import GroundedCancelled, GroundedTurn, Route


class FakeTokenizer:
    """Renders a Qwen-like template; one token per whitespace-separated word."""

    eos_token_id = 0
    all_special_tokens = ("<|im_start|>", "<|im_end|>", "<|endoftext|>")

    def __init__(self, accept_enable_thinking: bool = True):
        self.accept_enable_thinking = accept_enable_thinking
        self.calls = []

    def apply_chat_template(self, messages, tokenize=False, add_generation_prompt=True, **kw):
        if "enable_thinking" in kw and not self.accept_enable_thinking:
            raise TypeError("unexpected keyword argument 'enable_thinking'")
        self.calls.append(kw)
        text = "".join(f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n" for m in messages)
        return text + ("<|im_start|>assistant\n" if add_generation_prompt else "")

    def __call__(self, text, add_special_tokens=False):
        return {"input_ids": [int(hashlib.md5(w.encode()).hexdigest()[:4], 16) for w in text.split()]}


class FakeBackend:
    """Scriptable backend. `outputs` items are dicts, or exceptions to raise."""

    special_tokens = frozenset({"<|im_start|>", "<|im_end|>", "<|endoftext|>"})

    def __init__(self, outputs=None, max_input_tokens=10_000, prepare_error=None):
        self.tokenizer = FakeTokenizer()
        self.outputs = list(outputs or [])
        self.max_input_tokens = max_input_tokens
        self.prepare_error = prepare_error
        self.prepared: list[Prepared] = []
        self.generate_calls = 0
        self.max_new_tokens_calls: list[int | None] = []
        self.avoid_calls: list[list[str] | None] = []

    def prepare(self, system, history, user):
        if self.prepare_error:
            raise self.prepare_error
        p = build_prompt(self.tokenizer, system, history, user, self.max_input_tokens)
        self.prepared.append(p)
        return p

    def generate(self, prepared, max_new_tokens=None, avoid=None):
        self.generate_calls += 1
        self.max_new_tokens_calls.append(max_new_tokens)
        self.avoid_calls.append(avoid)
        item = self.outputs.pop(0) if self.outputs else {"raw": "A default answer.", "generated_tokens": 3}
        if isinstance(item, Exception):
            raise item
        return {"generated_tokens": 3, "generation_reached_limit": False, "elapsed_seconds": 0.01, **item}

    def stream(self, prepared, on_text, cancel=None, max_new_tokens=None, avoid=None):
        """Emits the scripted answer word by word, honouring `cancel` like the real backend.

        `cancel_after_words=n` in an output item sets `cancel` after n words,
        simulating a user who interrupts.
        """
        self.generate_calls += 1
        self.max_new_tokens_calls.append(max_new_tokens)
        self.avoid_calls.append(avoid)
        item = self.outputs.pop(0) if self.outputs else {"raw": "A default answer."}
        if isinstance(item, Exception):
            raise item
        words = item["raw"].split(" ")
        sent = []
        for i, word in enumerate(words):
            if cancel is not None and item.get("cancel_after_words") == i:
                cancel.set()
            if cancel is not None and cancel.is_set():
                break
            fragment = word if i == 0 else " " + word
            on_text(fragment)  # exceptions propagate, as in LocalHFBackend.stream
            sent.append(fragment)
        cancelled = cancel is not None and cancel.is_set()
        return {
            "raw": "".join(sent),
            "generated_tokens": len(sent),
            "generation_reached_limit": False,
            "cancelled": cancelled,
            "elapsed_seconds": 0.01,
            "first_text_seconds": 0.001,
        }


__all__ = ["FakeBackend", "FakeGroundedEngine", "FakeTokenizer", "InputBudgetError"]


class FakeGroundedEngine:
    """Stand-in for GroundedEngine. Script items are dicts (below), exceptions to raise, or "block".

    A dict gives `status` (default GROUNDED_CANDIDATE), `mode`, `answer`, `speech`, `sources`,
    `passages` and `history_text` (what the frozen rule stores; default `answer`). "block" waits
    until the turn is cancelled. A cancelled turn raises GroundedCancelled, like the real engine.

    `route`: a question naming "Republic" is not indexed; one naming Socrates, Plato or the Apology
    is a source question; anything else is plain reasoning. `route_error` is raised instead.
    """

    works = ("Apology", "Crito")

    def __init__(self, script=None, route_error=None):
        self.script = list(script or [])
        self.route_error = route_error
        self.calls: list[tuple[list[dict], str, str]] = []
        self.route_calls: list[tuple[list[dict], str]] = []
        self.started = threading.Event()

    def route(self, history, question):
        self.route_calls.append((list(history), question))
        if self.route_error is not None:
            raise self.route_error
        if "Republic" in question:
            return Route("not_indexed", "names a text not indexed", ("Republic",))
        if any(name in question for name in ("Socrates", "Plato", "Apology")):
            return Route("source", "S1 rule")
        return Route("inquiry", "S1 rule")

    def turn(self, history, question, cancel=None, mode="auto"):
        self.calls.append((list(history), question, mode))
        self.started.set()
        if cancel is not None and cancel.is_set():
            raise GroundedCancelled  # stopped before the model ran: the script item stays
        item = self.script.pop(0) if self.script else {"answer": "An answer [E1].", "speech": "An answer."}
        if item == "block":
            if cancel is None or not cancel.wait(10):
                raise RuntimeError("test turn was never cancelled")
            raise GroundedCancelled
        if isinstance(item, BaseException):
            raise item
        answer = item.get("answer", "An answer [E1].")
        return GroundedTurn(
            status=item.get("status", "GROUNDED_CANDIDATE"),
            mode=item.get("mode", "source"),
            answer=answer,
            speech=item.get("speech", answer),
            history=[
                *history,
                {"role": "user", "content": question},
                {"role": "assistant", "content": item.get("history_text", answer)},
            ],
            sources=item.get("sources", []),
            passages=item.get("passages", []),
            source_cards=item.get("source_cards", []),
            record={"status": item.get("status", "GROUNDED_CANDIDATE"), "attempts": [], "history_dropped_pairs": 0},
            elapsed_seconds=0.01,
        )


class FakeTranscriber:
    """Returns a fixed text, or raises `error`; records the audio it was given."""

    def __init__(self, text="What is courage?", error=None):
        self.info = {"model_id": "fake-whisper"}
        self.text = text
        self.error = error
        self.calls = []

    def transcribe(self, audio):
        self.calls.append(audio)
        if self.error is not None:
            raise self.error
        return self.text


class FakeSpeaker:
    """Returns a short tone at 24 kHz, or raises `error`; records the texts it was given."""

    def __init__(self, seconds=0.5, error=None):
        self.info = {"model_id": "fake-kokoro", "voice": "fake"}
        self.seconds = seconds
        self.error = error
        self.calls = []

    def synthesize(self, text):
        self.calls.append(text)
        if self.error is not None:
            raise self.error
        t = np.arange(int(self.seconds * 24000), dtype=np.float32) / 24000
        return (0.2 * np.sin(2 * np.pi * 220.0 * t)).astype(np.float32)
