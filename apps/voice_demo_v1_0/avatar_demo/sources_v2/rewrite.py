"""Follow-up questions rewritten as standalone questions, for retrieval only.

A follow-up such as "What does he think it means?" has nothing to search for. Conversational query
rewriting is the established remedy (CANARD, Elgohary et al., EMNLP 2019; QReCC, Anantha et al.,
NAACL 2021), and rewrites by large language models have matched or beaten human rewrites for
retrieval (Ye et al., Findings of EMNLP 2023; Mao et al., LLM4CS, 2023). No result exists for a 4B
rewriter, so its effect is measured on the gold set's follow-ups (PROTOCOL_v1_0.md section 6).

One greedy call to the demo's Qwen3-4B with a fixed prompt. It sees only the user's earlier
questions (at most two), not the system's answers, so that the same input gives the same rewrite in
the evaluation and in the demo. The rewrite is used only to search: it is logged, never shown,
never sent to the answering model and never cited. An empty or over-long rewrite (more than
`MAX_WORDS` words) is not used.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Sequence
from typing import Any, Protocol

MAX_NEW_TOKENS = 48
MAX_WORDS = 40
SYSTEM = (
    "You rewrite a follow-up question as one standalone question for a search engine over Plato's dialogues. "
    "Replace pronouns and vague references (he, it, that, the boy) with the people, works and topics they refer to, "
    "taken only from the earlier questions. Keep the question's meaning. Do not answer it. "
    "Reply with the standalone question only, on one line."
)


class StreamingBackend(Protocol):
    def prepare(self, system: str, history: list[dict], user: str) -> Any: ...

    def stream(
        self,
        prepared: Any,
        on_text: Callable[[str], None],
        cancel: threading.Event | None = None,
        max_new_tokens: int | None = None,
    ) -> dict: ...


def prompt(question: str, previous: Sequence[str]) -> str:
    lines = ["Earlier questions:"] + [f"- {p}" for p in previous[-2:]]
    lines += ["", f"Follow-up question: {question}", "", "Standalone question:"]
    return "\n".join(lines)


def clean(raw: str) -> str | None:
    """The first non-empty line without quotation marks or a label; None if unusable."""
    for line in raw.strip().splitlines():
        text = line.strip().strip("\"'\u201c\u201d").strip()
        for label in ("Standalone question:", "Question:"):
            if text.lower().startswith(label.lower()):
                text = text[len(label) :].strip()
        if text:
            return text if len(text.split()) <= MAX_WORDS else None
    return None


class QwenRewriter:
    """The rewrite step on a loaded demo backend."""

    def __init__(self, backend: StreamingBackend, cancel: threading.Event | None = None):
        self.backend = backend
        self.cancel = cancel

    def __call__(self, question: str, previous: Sequence[str]) -> dict[str, Any]:
        t0 = time.monotonic()
        prepared = self.backend.prepare(SYSTEM, [], prompt(question, previous))
        out = self.backend.stream(prepared, lambda _: None, self.cancel, max_new_tokens=MAX_NEW_TOKENS)
        if out.get("cancelled"):
            raise InterruptedError
        raw = str(out["raw"])
        return {
            "query": clean(raw),
            "raw": raw,
            "previous": list(previous[-2:]),
            "generated_tokens": int(out.get("generated_tokens", 0)),
            "elapsed_seconds": round(time.monotonic() - t0, 3),
        }
