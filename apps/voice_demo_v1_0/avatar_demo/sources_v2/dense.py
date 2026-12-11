"""Dense ranking of the turn windows with BAAI/bge-small-en-v1.5 (33M parameters, MIT).

The model card prescribes CLS pooling, unit-length vectors, a 512-token limit and an instruction
before short queries (`QUERY_INSTRUCTION`); passages are encoded without it. The embedder runs on
the CPU: it is small, it leaves the Apple GPU to Qwen3-4B, and a query takes milliseconds. A window
ranking is a flat dot product over 3,566 vectors.

The window vectors take about half a minute to compute, so they are cached in
`runtime_outputs/sources_v2/` (not versioned) under a key: the SHA-256 of the model's weight hash,
the pooling settings and every window text. A cache with another key is not used.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Collection, Sequence
from pathlib import Path
from typing import Any

from . import models

QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "
MAX_TOKENS = 512
BATCH = 32


def cache_key(texts: Sequence[str]) -> str:
    h = hashlib.sha256()
    h.update(json.dumps(models.identity(models.EMBEDDER), sort_keys=True).encode())
    h.update(json.dumps({"pooling": "cls", "normalise": True, "max_tokens": MAX_TOKENS}).encode())
    for t in texts:
        h.update(hashlib.sha256(t.encode("utf-8")).digest())
    return h.hexdigest()


class Embedder:
    """bge-small-en-v1.5 on the CPU."""

    def __init__(self, hf_cache: Path, full_check: bool = False):
        import torch
        from transformers import AutoModel, AutoTokenizer

        snap = models.snapshot(hf_cache, models.EMBEDDER, full=full_check)
        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(str(snap), local_files_only=True)
        self.model = AutoModel.from_pretrained(str(snap), local_files_only=True)
        self.model.requires_grad_(False)
        self.model.eval()

    def encode(self, texts: Sequence[str], query: bool = False) -> Any:
        """Unit-length float32 vectors (a numpy array, one row per text)."""
        torch = self.torch
        rows = []
        for i in range(0, len(texts), BATCH):
            batch = [QUERY_INSTRUCTION + t if query else t for t in texts[i : i + BATCH]]
            enc = self.tokenizer(batch, padding=True, truncation=True, max_length=MAX_TOKENS, return_tensors="pt")
            with torch.inference_mode():
                cls = self.model(**enc).last_hidden_state[:, 0]
            rows.append(torch.nn.functional.normalize(cls.float(), dim=-1))
        return torch.cat(rows).numpy()


class DenseIndex:
    """Window vectors with their keys (window anchors), loaded from the cache or computed."""

    def __init__(self, embedder: Embedder, keys: Sequence[str], texts: Sequence[str], cache_dir: Path):
        import numpy as np

        if len(keys) != len(texts):
            raise ValueError("One key per text")
        self.embedder = embedder
        self.keys = list(keys)
        self.key = cache_key(texts)
        cache_dir = Path(cache_dir)
        vectors_path = cache_dir / f"bge_small_windows_{self.key[:16]}.npy"
        meta_path = vectors_path.with_suffix(".json")
        vectors = None
        if vectors_path.is_file() and meta_path.is_file():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if meta.get("key") == self.key and meta.get("keys") == self.keys:
                vectors = np.load(vectors_path)
        if vectors is None:
            vectors = embedder.encode(texts)
            cache_dir.mkdir(parents=True, exist_ok=True)
            np.save(vectors_path, vectors)
            meta_path.write_text(json.dumps({"key": self.key, "keys": self.keys}), encoding="utf-8")
        if vectors.shape != (len(self.keys), vectors.shape[1]):
            raise ValueError("Cached vectors do not match the windows")
        self.vectors = vectors
        self.cached = vectors_path

    def rank(self, query: str, depth: int, allowed: Collection[str] | None = None) -> list[tuple[str, float]]:
        """The `depth` best (key, cosine) pairs, best first; ties broken by key."""
        q = self.embedder.encode([query], query=True)[0]
        scores = self.vectors @ q
        pairs = [(key, float(s)) for key, s in zip(self.keys, scores, strict=True) if allowed is None or key in allowed]
        pairs.sort(key=lambda x: (-x[1], x[0]))
        return pairs[:depth]
