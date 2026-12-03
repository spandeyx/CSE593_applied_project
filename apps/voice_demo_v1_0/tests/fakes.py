"""Test doubles: a word-level fake tokenizer, a scriptable fake backend, fake speech models."""

from __future__ import annotations

import hashlib

import numpy as np

from avatar_demo.backend import InputBudgetError, Prepared, build_prompt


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

    def prepare(self, system, history, user):
        if self.prepare_error:
            raise self.prepare_error
        p = build_prompt(self.tokenizer, system, history, user, self.max_input_tokens)
        self.prepared.append(p)
        return p

    def generate(self, prepared, max_new_tokens=None):
        self.generate_calls += 1
        self.max_new_tokens_calls.append(max_new_tokens)
        item = self.outputs.pop(0) if self.outputs else {"raw": "A default answer.", "generated_tokens": 3}
        if isinstance(item, Exception):
            raise item
        return {"generated_tokens": 3, "generation_reached_limit": False, "elapsed_seconds": 0.01, **item}

    def stream(self, prepared, on_text, cancel=None, max_new_tokens=None):
        """Emits the scripted answer word by word, honouring `cancel` like the real backend.

        `cancel_after_words=n` in an output item sets `cancel` after n words,
        simulating a user who interrupts.
        """
        self.generate_calls += 1
        self.max_new_tokens_calls.append(max_new_tokens)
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


__all__ = ["FakeBackend", "FakeTokenizer", "InputBudgetError"]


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
