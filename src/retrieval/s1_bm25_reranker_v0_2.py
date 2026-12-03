#!/usr/bin/env python3
"""S1 v0.2: BM25 candidate-pool expansion + pinned MiniLM cross-encoder reranking.

Never edits the v0.1 index or canonical source; this does not certify philosophical claims.
"""
from __future__ import annotations
import collections
import hashlib
import json
import math
import re
import time
from pathlib import Path

import s1_canonical_bm25_v0_1 as bm25

RERANK_MODEL_ID = "cross-encoder/ms-marco-MiniLM-L6-v2"
RERANK_REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"


def candidate_pool(index: dict, query: str, candidate_k: int = 20,
                   tradition: str = "PLATO", max_excerpt_chars: int = 900) -> list[dict]:
    """Same BM25 scoring as v0.1, but NO per-source diversity cap for the candidate pool.

    Ranking differences from v0.1 must be isolated as an explicit pool-only ablation.
    """
    if candidate_k < 1:
        raise ValueError("candidate_k must be positive")
    terms = list(dict.fromkeys(bm25.words(query)))
    if not terms:
        return []
    N = index["passage_count"]
    avg = max(index["avg_document_length"], 1)
    df = index["document_frequency"]
    scored = []
    for doc in index["documents"]:
        if tradition != "ALL" and doc["tradition"] != tradition:
            continue
        points = 0.0
        for term in terms:
            freq = doc["term_freq"].get(term, 0)
            if not freq:
                continue
            idf = math.log(1 + (N - df[term] + .5) / (df[term] + .5))
            points += idf * freq * 2.2 / (freq + 1.2 * (.25 + .75 * doc["length"] / avg))
        if points > 0:
            scored.append((points, doc))
    scored.sort(key=lambda x: (-x[0], x[1]["passage_id"]))
    out = []
    for rank, (score, doc) in enumerate(scored[:candidate_k], 1):
        a, b = bm25.best_excerpt(doc["text"], terms, max_excerpt_chars)
        out.append({
            "passage_id": doc["passage_id"], "source_id": doc["source_id"],
            "work": doc["work"], "tradition": doc["tradition"],
            "speaker": doc["explicit_speaker"], "text_sha256": doc["text_sha256"],
            "start_char": a, "end_char": b, "excerpt": doc["text"][a:b],
            "retrieval_score": round(score, 6), "bm25_pool_rank": rank,
        })
    return out


class CrossEncoderScorer:
    """Transformers-native 22.7M reranker; local HF cache, pinned revision, CPU by default."""
    def __init__(self, model_id: str = RERANK_MODEL_ID,
                 revision: str = RERANK_REVISION, device: str = "cpu", batch_size: int = 8):
        if model_id != RERANK_MODEL_ID or revision != RERANK_REVISION:
            raise ValueError("Unknown or unpinned reranker model identity")
        if device not in ("cpu", "cuda"):
            raise ValueError("device must be cpu or cuda")
        if not 1 <= batch_size <= 32:
            raise ValueError("Batch size outside validated range")
        import torch
        from transformers import AutoTokenizer, AutoModelForSequenceClassification
        self.torch = torch
        self.device = device
        self.batch_size = batch_size
        # Explicit local-only loading; never download during a SOL job.
        self.tokenizer = AutoTokenizer.from_pretrained(model_id, revision=revision, local_files_only=True)
        self.model = AutoModelForSequenceClassification.from_pretrained(
            model_id, revision=revision, local_files_only=True
        ).to(device).eval()

    def predict(self, pairs: list[tuple[str, str]]) -> list[float]:
        vals = []
        for start in range(0, len(pairs), self.batch_size):
            batch = pairs[start:start + self.batch_size]
            tokens = self.tokenizer(
                [q for q, _ in batch], [t for _, t in batch],
                padding=True, truncation=True, max_length=512, return_tensors="pt",
            )
            tokens = {k: v.to(self.device) for k, v in tokens.items()}
            with self.torch.inference_mode():
                logits = self.model(**tokens).logits.reshape(-1).detach().cpu().tolist()
            if len(logits) != len(batch) or not all(math.isfinite(float(s)) for s in logits):
                raise ValueError("Cross-encoder produced invalid scores")
            vals.extend(float(s) for s in logits)
        return vals


def rerank(query: str, candidates: list[dict], scorer, top_k: int = 4,
           max_rerank_text_chars: int = 1800) -> tuple[list[dict], float]:
    """Keep source references unchanged; attach only numerical score and model ranking."""
    if top_k < 1:
        raise ValueError("top_k must be positive")
    if not candidates:
        return [], 0.0
    t0 = time.monotonic()
    pairs = [(query, f"{c['work'] or c['source_id']} — {c['excerpt'][:max_rerank_text_chars]}")
             for c in candidates]
    scores = scorer.predict(pairs)
    if len(scores) != len(candidates) or not all(math.isfinite(float(s)) for s in scores):
        raise ValueError("Reranker must produce one finite score per candidate")
    ranked = [dict(c, reranker_score=round(float(score), 6)) for c, score in zip(candidates, scores)]
    ranked.sort(key=lambda h: (-h["reranker_score"], h["bm25_pool_rank"], h["passage_id"]))
    for position, h in enumerate(ranked, 1):
        h["reranker_rank"] = position
    return ranked[:top_k], time.monotonic() - t0


def retrieve_three_arms(index: dict, question: str, scorer, *, candidate_k: int = 20,
                        top_k: int = 4, tradition: str = "PLATO", max_excerpt_chars: int = 900):
    t0 = time.monotonic()
    old = bm25.search(index, question, k=top_k, tradition=tradition,
                      max_excerpt_chars=max_excerpt_chars)
    baseline_time = time.monotonic() - t0
    t1 = time.monotonic()
    pool = candidate_pool(index, question, candidate_k=candidate_k,
                          tradition=tradition, max_excerpt_chars=max_excerpt_chars)
    pool_time = time.monotonic() - t1
    full_reranked, rerank_time = rerank(question, pool, scorer, top_k=len(pool) or top_k)
    reranked = full_reranked[:top_k]
    return {
        "bm25_v01": old, "bm25_poolonly_v02": pool[:top_k],
        "bm25_reranked_v02": reranked, "reranked_full": full_reranked, "candidate_pool": pool,
        "latency_seconds": {"bm25_v01": baseline_time,
                            "pool_bm25": pool_time, "crossencoder": rerank_time,
                            "pool_plus_reranker": pool_time + rerank_time},
    }
