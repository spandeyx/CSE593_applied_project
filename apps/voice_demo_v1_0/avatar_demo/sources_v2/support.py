"""The support check: is each cited sentence of an answer supported by the passages it cites?

The frozen checks are mechanical: they test markers, quotations and a few risky phrasings, but not
whether a cited passage supports the sentence that cites it (6 of 20 accepted development answers
misread their sources). This module adds that test, sentence by sentence, with a small entailment
model (a "fact checker"), following ALCE (citation recall: does the cited evidence entail the
statement?) and MiniCheck (sentence-level checking without decomposition into atomic facts).

Pipeline (PROTOCOL_v1_0.md section 7):

1. `split_sentences`: the answer is cut into sentences; markers written after the full stop stay
   with their sentence.
2. Claims: sentences with at least one valid marker that do not end with "?". A question asserts
   nothing; a sentence without a marker makes no source claim to check.
3. `premise`: the cited passages and the 2 turns before each, with their speaker labels, in
   dialogue order, after the work's name. Several cited passages are joined (ALCE).
4. A checker gives each (premise, claim) pair a support probability; long premises are cut into
   chunks of whole sentences and the highest chunk score is kept, as in both checkers' own code.
   A claim is supported if the probability is at least `THRESHOLD` (0.5, not tuned).
5. `decide`: no flagged sentence: pass. Flagged sentences: removed if the first cited sentence is
   supported and at least one supported cited sentence remains; otherwise the draft is rejected
   (`UNSUPPORTED_CITED_SENTENCE`), and the frozen loop retries once, then falls back.

Checkers (all MIT, pinned in models_v1_0.json), each reproducing its authors' inference code:

- `MiniCheckT5` (lytang/MiniCheck-Flan-T5-Large; Tang et al., EMNLP 2024): input
  "predict: " + premise + "</s>" + claim; one decoder step from the start token; softmax over the
  logits of the first tokens of "0" and "1" (ids 3 and 209); support = P("1").
- `FactCG` (yaxili96/FactCG-DeBERTa-v3-Large; Lei et al., NAACL 2025): the premise and claim in
  the authors' instruction template (`FACTCG_TEMPLATE`), a two-class head; support = softmax[1].
- `NLI` (MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli): (premise, claim) pairs; labels
  entailment, neutral, contradiction; support = P(entailment). A second opinion for evaluation only:
  its contradiction probability is reported, it does not decide.
"""

from __future__ import annotations

import re
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from . import models
from .tags import CLOSER_CLASS, CLOSERS
from .windows import cut_end, neighbour

THRESHOLD = 0.5
PREMISE_BEFORE = 2  # turns before each cited passage
PREMISE_NEIGHBOUR_CHARS = 300
CHUNK_WORDS = 350  # a premise longer than this is checked in chunks of whole sentences
UNSUPPORTED = "UNSUPPORTED_CITED_SENTENCE"
MARKER = re.compile(r"\[E([1-9][0-9]{0,5})\]")
_END = re.compile(rf"[.!?]{CLOSER_CLASS}*(?:[ \t]*\[E[1-9][0-9]{{0,5}}\])*(?=\s|$)")
FACTCG_TEMPLATE = (
    '{text_a}\n\nChoose your answer: based on the paragraph above can we conclude that "{text_b}"?\n\n'
    "OPTIONS:\n- Yes\n- No\nI think the answer is "
)


# ------------------------------------------------------------------ sentences
@dataclass(frozen=True)
class Sentence:
    start: int
    end: int  # text[start:end] is the sentence with its markers
    text: str
    refs: tuple[int, ...]

    @property
    def claim(self) -> str:
        """The sentence without markers, the 'LIMITED EVIDENCE:' prefix or extra whitespace."""
        plain = MARKER.sub("", self.text)
        plain = re.sub(r"^\s*LIMITED EVIDENCE:\s*", "", plain)
        plain = " ".join(plain.split())
        return re.sub(r"\s+([.,;:!?])", r"\1", plain)

    @property
    def is_question(self) -> bool:
        return self.claim.rstrip(CLOSERS).endswith("?")


_WORD = re.compile(r"\w")


def split_sentences(answer: str) -> list[Sentence]:
    """Sentences with their character spans.

    A sentence ends at ".", "!" or "?" (with any closing quotation marks) before whitespace or the
    end, or at a line break. Markers written after the full stop ("... courage. [E2]") stay with the
    sentence they follow.
    """
    cuts = sorted({m.end() for m in _END.finditer(answer)} | {m.start() for m in re.finditer(r"\n", answer)})
    out = []
    start = 0
    for cut in [*cuts, len(answer)]:
        if cut <= start:
            continue
        s = _sentence(answer, start, cut)
        if s.text:
            out.append(s)
        start = cut
    return out


def _sentence(answer: str, start: int, end: int) -> Sentence:
    while start < end and answer[start].isspace():
        start += 1
    while end > start and answer[end - 1].isspace():
        end -= 1
    text = answer[start:end]
    refs = tuple(dict.fromkeys(int(x) for x in MARKER.findall(text)))
    return Sentence(start, end, text, refs)


def claims(sentences: Sequence[Sentence], n_hits: int) -> list[Sentence]:
    """Sentences to check: at least one valid marker, some words, not a question.

    A line of markers alone (for example "[E2] [E4] [E6]" after the last paragraph) has no claim to
    check; scored as an empty claim it was flagged as unsupported (I-1 checker evaluation, items
    L036, L097, L107).
    """
    return [
        s
        for s in sentences
        if s.refs and all(1 <= r <= n_hits for r in s.refs) and _WORD.search(s.claim) and not s.is_question
    ]


# ------------------------------------------------------------------ premise
def premise(cited: Sequence[dict], index_by_id: dict) -> str:
    """The cited passages and the turns before each, in dialogue order, grouped by work."""
    parts: dict[str, dict[str, str]] = {}
    for h in cited:
        pid = h["passage_id"]
        work = h["work"]
        lines = parts.setdefault(work, {})
        for delta in range(-PREMISE_BEFORE, 0):
            other = index_by_id.get(neighbour(pid, delta))
            if other is not None and other["source_id"] == h["source_id"] and other["passage_id"] not in lines:
                lines[other["passage_id"]] = cut_end(other["text"], PREMISE_NEIGHBOUR_CHARS)
        lines[pid] = " ".join(h["excerpt"].split())  # the cited text as given to the model
    blocks = []
    for work, lines in parts.items():
        ordered = [lines[k] for k in sorted(lines)]
        blocks.append(f"{work}.\n" + "\n".join(ordered))
    return "\n\n".join(blocks)


def chunk(text: str, words: int = CHUNK_WORDS) -> list[str]:
    """Whole lines and sentences, packed into chunks of at most `words` words (one if short)."""
    if len(text.split()) <= words:
        return [text]
    pieces = [p for line in text.split("\n") for p in re.split(r"(?<=[.!?;])\s+", line) if p.strip()]
    chunks: list[str] = []
    current: list[str] = []
    size = 0
    for p in pieces:
        n = len(p.split())
        if current and size + n > words:
            chunks.append(" ".join(current))
            current, size = [], 0
        current.append(p)
        size += n
    if current:
        chunks.append(" ".join(current))
    return chunks


# ------------------------------------------------------------------ checkers
class Checker(Protocol):
    name: str

    def score(self, pairs: Sequence[tuple[str, str]]) -> list[float]: ...


class _Model:
    """Shared loading: pinned snapshot, offline, eval mode, one device."""

    model_id = ""

    def __init__(self, hf_cache: Path, device: str = "cpu", full_check: bool = False):
        import torch

        self.torch = torch
        self.device = device
        self.snap = models.snapshot(hf_cache, self.model_id, full=full_check)
        self.name = self.model_id

    def _finish(self, model: Any) -> Any:
        model.requires_grad_(False)
        model.eval()
        return model.to(self.device)

    def score(self, pairs: Sequence[tuple[str, str]]) -> list[float]:
        """Support probability per pair: the highest over the premise's chunks."""
        flat: list[tuple[str, str]] = []
        owner: list[int] = []
        for i, (premise_text, claim_text) in enumerate(pairs):
            for piece in chunk(premise_text):
                flat.append((piece, claim_text))
                owner.append(i)
        probs = self._probs(flat) if flat else []
        best = [0.0] * len(pairs)
        for i, prob in zip(owner, probs, strict=True):
            best[i] = max(best[i], prob)
        return best

    def _probs(self, pairs: Sequence[tuple[str, str]]) -> list[float]:
        raise NotImplementedError


class MiniCheckT5(_Model):
    model_id = models.MINICHECK
    # The authors' label tokens (minicheck/inference.py): "0" is tokenised as "\u2581" + "0", so the
    # first decoder token of "0" is "\u2581" (id 3); "1" is the single token "\u25811" (id 209).
    LABEL_TOKENS = (3, 209)

    def __init__(self, hf_cache: Path, device: str = "cpu", full_check: bool = False):
        super().__init__(hf_cache, device, full_check)
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        self.tokenizer = AutoTokenizer.from_pretrained(str(self.snap), local_files_only=True)
        self.model = self._finish(AutoModelForSeq2SeqLM.from_pretrained(str(self.snap), local_files_only=True))
        tokens = self.tokenizer.convert_ids_to_tokens(list(self.LABEL_TOKENS))
        if tokens != ["\u2581", "\u25811"]:
            raise models.ModelError(f"Unexpected label tokens {tokens}")

    def _probs(self, pairs: Sequence[tuple[str, str]]) -> list[float]:
        torch = self.torch
        eos = self.tokenizer.eos_token
        texts = ["predict: " + eos.join([p, c]) for p, c in pairs]
        enc = self.tokenizer(texts, max_length=2048, truncation=True, padding=True, return_tensors="pt")
        enc = {k: v.to(self.device) for k, v in enc.items()}
        start = torch.zeros((len(texts), 1), dtype=torch.long, device=self.device)
        with torch.inference_mode():
            logits = self.model(**enc, decoder_input_ids=start).logits[:, 0, :]
        probs = torch.softmax(logits[:, list(self.LABEL_TOKENS)].float(), dim=-1)[:, 1]
        return [float(x) for x in probs.cpu()]


class FactCG(_Model):
    model_id = models.FACTCG

    def __init__(self, hf_cache: Path, device: str = "cpu", full_check: bool = False):
        super().__init__(hf_cache, device, full_check)
        from transformers import AutoConfig, AutoModelForSequenceClassification, AutoTokenizer

        config = AutoConfig.from_pretrained(
            str(self.snap), num_labels=2, finetuning_task="text-classification", local_files_only=True
        )
        config.problem_type = "single_label_classification"
        self.tokenizer = AutoTokenizer.from_pretrained(str(self.snap), use_fast=True, local_files_only=True)
        self.tokenizer.pad_token = self.tokenizer.eos_token  # as the authors' inference code
        self.model = self._finish(
            AutoModelForSequenceClassification.from_pretrained(str(self.snap), config=config, local_files_only=True)
        )

    def _probs(self, pairs: Sequence[tuple[str, str]]) -> list[float]:
        torch = self.torch
        texts = [FACTCG_TEMPLATE.format(text_a=p, text_b=c) for p, c in pairs]
        enc = self.tokenizer(texts, max_length=2048, truncation=True, padding="longest", return_tensors="pt")
        enc = {k: v.to(self.device) for k, v in enc.items()}
        with torch.inference_mode():
            logits = self.model(**enc).logits
        return [float(x) for x in torch.softmax(logits.float(), dim=-1)[:, 1].cpu()]


class NLI(_Model):
    model_id = models.NLI

    def __init__(self, hf_cache: Path, device: str = "cpu", full_check: bool = False):
        super().__init__(hf_cache, device, full_check)
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self.tokenizer = AutoTokenizer.from_pretrained(str(self.snap), use_fast=True, local_files_only=True)
        self.model = self._finish(
            AutoModelForSequenceClassification.from_pretrained(str(self.snap), local_files_only=True)
        )
        labels = {v.lower(): int(k) for k, v in self.model.config.id2label.items()}
        self.entail, self.contradict = labels["entailment"], labels["contradiction"]

    def _three(self, pairs: Sequence[tuple[str, str]]) -> Any:
        torch = self.torch
        enc = self.tokenizer(
            [p for p, _ in pairs], [c for _, c in pairs], truncation="only_first", max_length=512, padding=True,
            return_tensors="pt",
        )  # fmt: skip
        enc = {k: v.to(self.device) for k, v in enc.items()}
        with torch.inference_mode():
            return torch.softmax(self.model(**enc).logits.float(), dim=-1).cpu()

    def _probs(self, pairs: Sequence[tuple[str, str]]) -> list[float]:
        return [float(x) for x in self._three(pairs)[:, self.entail]]

    def contradiction(self, pairs: Sequence[tuple[str, str]]) -> list[float]:
        """Contradiction probability per pair (the highest over chunks)."""
        flat, owner = [], []
        for i, (p, c) in enumerate(pairs):
            for ch in chunk(p):
                flat.append((ch, c))
                owner.append(i)
        best = [0.0] * len(pairs)
        if flat:
            for i, row in zip(owner, self._three(flat), strict=True):
                best[i] = max(best[i], float(row[self.contradict]))
        return best


CHECKERS = {"minicheck": MiniCheckT5, "factcg": FactCG, "nli": NLI}


# ------------------------------------------------------------------ decision
@dataclass
class SupportResult:
    """What the support check found in one draft and what it does with it."""

    action: str  # "pass", "repair" (flagged sentences removed), "reject", "not_applicable"
    checker: str
    sentences: list[dict] = field(default_factory=list)
    repaired: str | None = None
    elapsed_seconds: float = 0.0

    def record(self) -> dict[str, Any]:
        return {
            "action": self.action,
            "checker": self.checker,
            "threshold": THRESHOLD,
            "sentences": self.sentences,
            "repaired": self.repaired,
            "elapsed_seconds": self.elapsed_seconds,
        }


def check(answer: str, hits: Sequence[dict], index_by_id: dict, checker: Checker) -> SupportResult:
    """Check the cited sentences of `answer` (markers refer to `hits`, 1-based) and decide."""
    t0 = time.monotonic()
    sentences = split_sentences(answer)
    todo = claims(sentences, len(hits))
    if not todo:
        return SupportResult("not_applicable", checker.name, elapsed_seconds=round(time.monotonic() - t0, 4))
    pairs = [(premise([hits[r - 1] for r in s.refs], index_by_id), s.claim) for s in todo]
    scores = checker.score(pairs)
    rows = [
        {
            "sentence": s.text,
            "claim": s.claim,
            "refs": list(s.refs),
            "support": round(p, 6),
            "supported": p >= THRESHOLD,
        }
        for s, p in zip(todo, scores, strict=True)
    ]
    elapsed = round(time.monotonic() - t0, 4)
    flagged = [s for s, r in zip(todo, rows, strict=True) if not r["supported"]]
    if not flagged:
        return SupportResult("pass", checker.name, rows, elapsed_seconds=elapsed)
    first_ok = rows[0]["supported"]
    if first_ok and len(flagged) < len(todo):
        return SupportResult("repair", checker.name, rows, remove(answer, flagged), elapsed)
    return SupportResult("reject", checker.name, rows, elapsed_seconds=elapsed)


def remove(answer: str, drop: Sequence[Sentence]) -> str:
    """`answer` without the given sentences, spacing kept tidy."""
    out = answer
    for s in sorted(drop, key=lambda s: s.start, reverse=True):
        out = out[: s.start] + out[s.end :]
    out = re.sub(r"[ \t]{2,}", " ", out)
    out = re.sub(r" +\n", "\n", out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()
