"""BM25 over any list of texts, with the frozen S1 tokenizer and formula.

The frozen S1 retriever (src/retrieval/s1_bm25_reranker_v0_2.py `candidate_pool`) scores a passage
as the sum over the distinct query terms of

    idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * length / average length)),
    idf = log(1 + (N - df + 0.5) / (df + 0.5)),

that is BM25 with k1 = 1.2 and b = 0.75, on the terms of the frozen `words` function (lower case,
stop words removed, a conservative suffix reduction). `BM25` applies the same formula and the same
`words` function (passed in from the pinned frozen module) to other texts, here the turn windows,
with its own statistics over those texts. Ties are broken by key, as the frozen code breaks them by
passage ID.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Callable, Collection, Sequence

K1 = 1.2
B = 0.75


class BM25:
    def __init__(self, keys: Sequence[str], texts: Sequence[str], words: Callable[[str], list[str]]):
        if len(keys) != len(texts) or len(set(keys)) != len(keys):
            raise ValueError("BM25 needs one unique key per text")
        self.keys = list(keys)
        self.words = words
        self.term_freq = [Counter(words(t)) for t in texts]
        self.length = [sum(tf.values()) for tf in self.term_freq]
        self.n = len(texts)
        self.average = max(sum(self.length) / max(self.n, 1), 1.0)
        self.df: Counter[str] = Counter()
        for tf in self.term_freq:
            self.df.update(tf.keys())

    def idf(self, term: str) -> float:
        df = self.df[term]
        return math.log(1 + (self.n - df + 0.5) / (df + 0.5))

    def rank(self, query: str, depth: int, allowed: Collection[str] | None = None) -> list[tuple[str, float]]:
        """The `depth` best (key, score) pairs with a positive score, best first.

        `allowed` restricts the result to some keys; the statistics stay those of all texts (as the
        frozen source filter keeps corpus-wide statistics).
        """
        terms = list(dict.fromkeys(self.words(query)))
        scored = []
        for i, key in enumerate(self.keys):
            if allowed is not None and key not in allowed:
                continue
            tf = self.term_freq[i]
            points = 0.0
            for term in terms:
                f = tf.get(term, 0)
                if f:
                    norm = K1 * (1 - B + B * self.length[i] / self.average)
                    points += self.idf(term) * f * (K1 + 1) / (f + norm)
            if points > 0:
                scored.append((key, points))
        scored.sort(key=lambda x: (-x[1], x[0]))
        return scored[:depth]
