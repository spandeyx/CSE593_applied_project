"""Reciprocal rank fusion (Cormack, Clarke and Buettcher, SIGIR 2009).

Each ranked list gives an item 1 / (k + rank), with rank counted from 1; the scores are summed over
the lists. k = 60 is the value of the original paper and the usual default; it is not tuned here
(PROTOCOL_v1_0.md section 4). Ties are broken by the best rank the item reached in any list, then by
its key, so that the order is deterministic.
"""

from __future__ import annotations

from collections.abc import Sequence

RRF_K = 60


def rrf(rankings: Sequence[Sequence[str]], k: int = RRF_K) -> list[tuple[str, float]]:
    """Fused (key, score) pairs, best first. Each ranking lists keys best first, without repeats."""
    if k <= 0:
        raise ValueError("k must be positive")
    score: dict[str, float] = {}
    best: dict[str, int] = {}
    for ranking in rankings:
        if len(set(ranking)) != len(ranking):
            raise ValueError("A ranking repeats a key")
        for rank, key in enumerate(ranking, 1):
            score[key] = score.get(key, 0.0) + 1.0 / (k + rank)
            best[key] = min(best.get(key, rank), rank)
    return sorted(score.items(), key=lambda kv: (-kv[1], best[kv[0]], kv[0]))
