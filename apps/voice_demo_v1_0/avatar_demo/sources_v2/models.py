"""The small models of Sources mode v2, pinned by revision and by the SHA-256 of every file.

`models_v1_0.json` was written when the models were downloaded (2026-12-04): for each model, the
Hugging Face revision, the licence and every file with its size and SHA-256. The SHA-256 of each
weight file equals the name Hugging Face stores it under, so the files are those the Hub serves.

`snapshot` checks a model before it is loaded: the folder of the pinned revision exists and holds
exactly the listed files with their sizes (fast), and, with `full=True`, their SHA-256 (a few
seconds for the large checkers). Loading is offline (`local_files_only`).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

MANIFEST = Path(__file__).with_name("models_v1_0.json")

EMBEDDER = "BAAI/bge-small-en-v1.5"
MINICHECK = "lytang/MiniCheck-Flan-T5-Large"
FACTCG = "yaxili96/FactCG-DeBERTa-v3-Large"
NLI = "MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli"


class ModelError(RuntimeError):
    """A pinned model is missing or differs from its manifest."""


def manifest() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return data


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot(hf_cache: Path, model_id: str, full: bool = False) -> Path:
    """The checked snapshot folder of a pinned model."""
    spec = manifest()["models"].get(model_id)
    if spec is None:
        raise ModelError(f"{model_id} is not pinned in {MANIFEST.name}")
    revision: str = spec["revision"]
    snap: Path = Path(hf_cache) / ("models--" + model_id.replace("/", "--")) / "snapshots" / revision
    if not snap.is_dir():
        raise ModelError(f"{model_id} at {revision} is not in {hf_cache}")
    present = {str(p.relative_to(snap)) for p in snap.rglob("*") if p.is_file()}
    if present != set(spec["files"]):
        raise ModelError(f"{model_id}: files differ from the manifest ({sorted(present ^ set(spec['files']))})")
    for name, info in spec["files"].items():
        path = snap / name
        if path.stat().st_size != info["bytes"]:
            raise ModelError(f"{model_id}: {name} has the wrong size")
        if full and _sha256(path) != info["sha256"]:
            raise ModelError(f"{model_id}: {name} differs from its SHA-256")
    return snap


def identity(model_id: str) -> dict[str, Any]:
    """Revision and weight hashes of a pinned model, for run records."""
    spec = manifest()["models"][model_id]
    weights = {k: v["sha256"] for k, v in spec["files"].items() if k.endswith((".safetensors", ".bin"))}
    return {"model_id": model_id, "revision": spec["revision"], "weights_sha256": weights}
