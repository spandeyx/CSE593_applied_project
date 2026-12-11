"""Hybrid retrieval over turns and turn windows (PROTOCOL_v1_0.md section 4, configurations R1-R4).

The retriever returns the structure of the frozen S1 retriever (`interpretation`, `mode`,
`candidate_pool`, `selected`, `context_neighbors`, `evidence_complete`, `diagnostics`), so the
frozen turn loop and its hit verification (exact text, offsets, hashes, speaker metadata) apply
unchanged. What it keeps from the frozen retriever, by calling it first:

- the source interpretation: a named work limits the search to that work, two or more named works
  are interleaved round-robin, an ambiguous reference is not searched (the frozen fallback asks
  which work is meant), and a follow-up with a pronoun inherits the previous question's work;
- the query string (`diagnostics.semantic_query`): the question, plus the previous user question
  when the frozen retriever adds it;
- the turn BM25 ranking (the frozen `candidate_pool`, taken to depth 100).

What it adds:

- `window_bm25`: BM25 over each turn's window (windows.py, lexical.py);
- `dense`: bge-small-en-v1.5 over the windows (dense.py);
- `rewrite`: for a follow-up that names no work, the rankings of a standalone rewrite of the
  question (rewrite.py) are fused in as well;
- reciprocal rank fusion of the rankings (fusion.py, k = 60);
- the choice of the 4 primary passages: the best fused turns, skipping turns with fewer than
  `MIN_PRIMARY_TERMS` content terms ("BOY: Yes.") and turns next to one already chosen (they come in
  as context);
- `context_neighbors`: for each primary passage, the 2 turns before it and the 1 after it, as
  candidates for evidence.py, which orders and limits them.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from . import tags
from .dense import DenseIndex, Embedder
from .fusion import RRF_K, rrf
from .lexical import BM25
from .windows import AFTER, BEFORE, build_windows, neighbour, position

DEPTH = 100  # each ranking is taken to this depth before fusion
CANDIDATE_K = 20  # the candidate pool, as in the frozen retriever
PRIMARY_K = 4  # the primary passages, as in the frozen retriever
MIN_PRIMARY_TERMS = 3  # a primary passage needs this many content terms after its speaker label
MAX_EXCERPT_CHARS = 900  # the frozen excerpt window
NEIGHBOUR_EXCERPT_CHARS = 440  # the frozen neighbour excerpt limit


@dataclass(frozen=True)
class Config:
    name: str
    turn_bm25: bool
    window_bm25: bool
    dense: bool
    rewrite: bool


CONFIGS = {
    c.name: c
    for c in (
        Config("window_bm25", turn_bm25=False, window_bm25=True, dense=False, rewrite=False),  # R1
        Config("hybrid_lexical", turn_bm25=True, window_bm25=True, dense=False, rewrite=False),  # R2
        Config("hybrid", turn_bm25=True, window_bm25=True, dense=True, rewrite=False),  # R3
        Config("hybrid_rewrite", turn_bm25=True, window_bm25=True, dense=True, rewrite=True),  # R4: Sources v2
    )
}
DEFAULT_CONFIG = "hybrid_rewrite"


class Rewriter(Protocol):
    def __call__(self, question: str, previous: Sequence[str]) -> dict[str, Any]: ...


class FrozenContext(Protocol):
    index: dict
    by_id: dict
    cfg: dict
    legacy: Any

    def retrieve(self, q: str, h: list[dict]) -> dict: ...


class SourcesRetriever:
    """Configurations R1-R4 on the frozen index. One instance serves many questions."""

    def __init__(
        self,
        ctx: FrozenContext,
        config: str = DEFAULT_CONFIG,
        hf_cache: Path | None = None,
        cache_dir: Path | None = None,
        embedder: Embedder | None = None,
        rewriter: Rewriter | None = None,
    ):
        if config not in CONFIGS:
            raise ValueError(f"Unknown configuration {config!r}; expected one of {sorted(CONFIGS)}")
        self.config = CONFIGS[config]
        self.ctx = ctx
        aware = ctx.legacy.aware
        self.aware = aware
        self.ranker = aware.ranker
        self.bm25 = aware.ranker.bm25  # the frozen tokenizer and excerpt functions
        self.tradition = ctx.cfg["tradition"]
        self.documents = list(ctx.index["documents"])
        self.by_id = ctx.by_id
        self.windows = build_windows(self.documents, BEFORE, AFTER)
        self.anchors_by_source: dict[str, set[str]] = {}
        for w in self.windows:
            self.anchors_by_source.setdefault(w.source_id, set()).add(w.anchor)
        keys = [w.anchor for w in self.windows]
        texts = [w.text for w in self.windows]
        self.window_index = BM25(keys, texts, self.bm25.words) if self.config.window_bm25 else None
        self.dense: DenseIndex | None = None
        if self.config.dense:
            if embedder is None:
                if hf_cache is None or cache_dir is None:
                    raise ValueError("The dense configurations need hf_cache and cache_dir (or an embedder)")
                embedder = Embedder(hf_cache)
            if cache_dir is None:
                raise ValueError("The dense configurations need cache_dir")
            self.dense = DenseIndex(embedder, keys, texts, cache_dir)
        if self.config.rewrite and rewriter is None:
            raise ValueError("The rewrite configuration needs a rewriter")
        self.rewriter = rewriter if self.config.rewrite else None

    # -------------------------------------------------------------- rankings
    def _turn_ranking(self, query: str, sources: set[str] | None) -> list[str]:
        if sources is None:
            pool = self.ranker.candidate_pool(
                self.ctx.index, query, candidate_k=DEPTH, tradition=self.tradition, max_excerpt_chars=MAX_EXCERPT_CHARS
            )
        else:
            pool = self.aware._filtered_pool(
                self.ctx.index,
                sources,
                query,
                candidate_k=DEPTH,
                tradition=self.tradition,
                max_excerpt_chars=MAX_EXCERPT_CHARS,
            )
        return [h["passage_id"] for h in pool]

    def _rankings(self, query: str, sources: set[str] | None) -> dict[str, list[str]]:
        allowed = None if sources is None else set().union(*(self.anchors_by_source.get(s, set()) for s in sources))
        out: dict[str, list[str]] = {}
        if self.config.turn_bm25:
            out["turn_bm25"] = self._turn_ranking(query, sources)
        if self.window_index is not None:
            out["window_bm25"] = [k for k, _ in self.window_index.rank(query, DEPTH, allowed)]
        if self.dense is not None:
            out["dense"] = [k for k, _ in self.dense.rank(query, DEPTH, allowed)]
        return out

    def _fused(self, queries: Sequence[str], sources: set[str] | None) -> tuple[list[tuple[str, float]], dict]:
        lists: dict[str, list[str]] = {}
        for i, q in enumerate(queries):
            for name, ranking in self._rankings(q, sources).items():
                lists[name if i == 0 else f"{name}@rewrite"] = ranking
        return rrf(list(lists.values()), RRF_K), lists

    # -------------------------------------------------------------- selection
    def content_terms(self, passage_id: str) -> int:
        return len(self.bm25.words(tags.body(self.by_id[passage_id]["text"])))

    def select(self, ranking: Sequence[str]) -> tuple[list[str], list[dict]]:
        """The primary passages and the reasons other high-ranked turns were skipped."""
        chosen: list[str] = []
        skipped: list[dict] = []
        for pid in ranking:
            if len(chosen) >= PRIMARY_K:
                break
            if self.content_terms(pid) < MIN_PRIMARY_TERMS:
                skipped.append({"passage_id": pid, "reason": "too_few_terms"})
                continue
            src, n = position(pid)
            if any(position(c)[0] == src and abs(position(c)[1] - n) == 1 for c in chosen):
                skipped.append({"passage_id": pid, "reason": "next_to_chosen"})
                continue
            chosen.append(pid)
        return chosen, skipped

    # -------------------------------------------------------------- hits
    def hit(self, passage_id: str, terms: list[str], **extra: Any) -> dict[str, Any]:
        """A hit in the frozen shape: exact excerpt (the frozen 900-character window) and offsets."""
        d = self.by_id[passage_id]
        a, b = self.bm25.best_excerpt(d["text"], terms, MAX_EXCERPT_CHARS)
        return {
            "passage_id": passage_id,
            "source_id": d["source_id"],
            "work": d["work"],
            "tradition": d["tradition"],
            "speaker": d["explicit_speaker"],
            "text_sha256": d["text_sha256"],
            "start_char": a,
            "end_char": b,
            "excerpt": d["text"][a:b],
            **extra,
        }

    def neighbour_hit(self, passage_id: str, of: str, delta: int) -> dict[str, Any]:
        """A context turn: the end of a turn before (nearest the passage) or the start of a turn after."""
        d = self.by_id[passage_id]
        text = d["text"]
        before = delta < 0
        if len(text) <= NEIGHBOUR_EXCERPT_CHARS:
            a, b = 0, len(text)
        elif before:
            a, b = len(text) - NEIGHBOUR_EXCERPT_CHARS, len(text)
            space = text.find(" ", a)
            a = space + 1 if 0 <= space < b - 1 else a
        else:
            a, b = 0, NEIGHBOUR_EXCERPT_CHARS
            space = text.rfind(" ", a, b)
            b = space if space > 0 else b
        return {
            "passage_id": passage_id,
            "source_id": d["source_id"],
            "work": d["work"],
            "speaker": d["explicit_speaker"],
            "text_sha256": d["text_sha256"],
            "start_char": a,
            "end_char": b,
            "excerpt": text[a:b],
            "citable": False,
            "context_only": True,
            "neighbor_of": of,
            "offset": delta,
        }

    def neighbours(self, primary: Sequence[str]) -> list[dict[str, Any]]:
        """The window turns around each primary passage (not primary themselves), unordered."""
        chosen = set(primary)
        out = []
        for pid in primary:
            src = self.by_id[pid]["source_id"]
            for delta in [*range(-BEFORE, 0), *range(1, AFTER + 1)]:
                other = neighbour(pid, delta)
                d = self.by_id.get(other)
                if d is None or d["source_id"] != src or other in chosen:
                    continue
                out.append(self.neighbour_hit(other, pid, delta))
        return out

    # -------------------------------------------------------------- retrieve
    def previous_questions(self, history: list[dict]) -> list[str]:
        return [m["content"] for m in history if m.get("role") == "user"][-2:]

    def retrieve(
        self,
        question: str,
        history: list[dict],
        cancel: Callable[[], bool] | None = None,
        rewrite_allowed: bool = True,
    ) -> dict:
        """The frozen-shaped retrieval result.

        `rewrite_allowed=False` (the engine's plain-reasoning turns, whose passages the frozen loop
        withholds) skips the rewrite unless the question inherits a work, which makes it a source turn.
        """
        t0 = time.monotonic()
        frozen = self.ctx.retrieve(question, history)
        interpretation = frozen["interpretation"]
        if interpretation.get("needs_clarification"):
            return dict(frozen, mode=f"{self.config.name.upper()}_AMBIGUOUS_NO_SEARCH")
        query = frozen["diagnostics"]["semantic_query"]
        source_ids = list(interpretation.get("explicit_source_ids", []))
        rewrite: dict[str, Any] = {"attempted": False}
        queries = [query]
        previous = self.previous_questions(history)
        wanted = rewrite_allowed or bool(source_ids)
        if self.rewriter is not None and wanted and previous and not interpretation.get("matched_source_spans"):
            if cancel is not None and cancel():
                raise InterruptedError
            rewrite = dict(self.rewriter(question, previous), attempted=True)
            if rewrite.get("query"):
                queries.append(rewrite["query"])
        lists: dict[str, Any] = {}
        if len(source_ids) <= 1:
            fused, lists = self._fused(queries, set(source_ids) if source_ids else None)
            ranking = [k for k, _ in fused]
            scores = dict(fused)
        else:  # a comparison: each work ranked alone, then interleaved round-robin (as the frozen retriever)
            per_source = {}
            scores = {}
            for sid in source_ids:
                fused, sub = self._fused(queries, {sid})
                per_source[sid] = [k for k, _ in fused]
                scores.update(dict(fused))
                lists[sid] = sub
            ranking = []
            for r in range(max((len(v) for v in per_source.values()), default=0)):
                for sid in source_ids:
                    if r < len(per_source[sid]):
                        ranking.append(per_source[sid][r])
        terms = list(dict.fromkeys(w for q in queries for w in self.bm25.words(q)))
        primary, skipped = self.select(ranking)
        rank_of = {pid: i for i, pid in enumerate(ranking, 1)}
        pool = [
            self.hit(pid, terms, retrieval_score=round(scores[pid], 8), fused_rank=rank_of[pid])
            for pid in ranking[:CANDIDATE_K]
        ]
        selected = [
            self.hit(pid, terms, retrieval_score=round(scores[pid], 8), fused_rank=rank_of[pid]) for pid in primary
        ]
        missing = [sid for sid in source_ids if not any(h["source_id"] == sid for h in selected)]
        mode = f"SOURCES_V2_{self.config.name.upper()}"
        diagnostics = {
            "retriever": mode,
            "config": self.config.name,
            "semantic_query": query,
            "rewrite": rewrite,
            "rankings_top10": {name: v[:10] for name, v in lists.items()} if len(source_ids) <= 1 else {},
            "fused_top20": ranking[:CANDIDATE_K],
            "selected_passage_ids": primary,
            "skipped": skipped,
            "requested_source_ids": source_ids,
            "missing_requested_source_ids": missing,
            "rrf_k": RRF_K,
            "depth": DEPTH,
            "frozen": {
                "retriever": frozen["mode"],
                "selected_top4_passage_ids": frozen["diagnostics"]["selected_top4_passage_ids"],
            },
            "elapsed_seconds": round(time.monotonic() - t0, 4),
        }
        return {
            "interpretation": interpretation,
            "mode": mode,
            "candidate_pool": pool,
            "selected": selected,
            "context_neighbors": self.neighbours(primary),
            "evidence_complete": not missing and bool(selected),
            "diagnostics": diagnostics,
        }
