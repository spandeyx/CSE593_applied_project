"""FactCG judge for the P1A held-out evaluation (PLAN_v1_0.md, section 6, secondary judge).

Plan: "FactCG-DeBERTa-v3-Large | supported / not (hypothesis: theme label and frozen definition;
premise: passage) | threshold chosen on the 41 development items (maximum Level-2 balanced accuracy
against the development labels) and frozen before the held-out run".

Three steps, in this order:
  prepare    (laptop, standard library) builds the input files: development items with their labels,
             held-out items with text only (no held-out label, no stratum).
  calibrate  (Sol, GPU) scores the 41 development items and fixes the threshold.
  apply      (Sol, GPU, a later job) checks the frozen threshold file, re-scores the development items
             to confirm the same model gives the same numbers, scores the 144 held-out items and writes
             the decisions file that `score_heldout.py score --factcg` reads.

Inference follows the authors' code exactly (github.com/derenlei/FactCG at commit 41f18541,
factcg/inference.py and factcg/utils.py; Apache-2.0): the same instruction template, nltk sentence
chunking at 550 word tokens, maximum over chunks, max_length 2048, softmax and class index 1 = supported.
The threshold rule is the authors' "tune" setting (benchmark.py, get_threshold): thresholds 0.01-0.99,
decision p > t, the first threshold with the highest balanced accuracy wins.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent

MODEL_ID = "yaxili96/FactCG-DeBERTa-v3-Large"
MODEL_REVISION = "0430e3509dbd28d2dff7a117c0eae25359ff3e80"   # Hugging Face main on 2026-12-10 (last change 2025-02-21)
AUTHOR_CODE = "https://github.com/derenlei/FactCG/tree/41f185413312ed9b3904ec03963fe899693498e0"
INSTRUCTION_TEMPLATE = ("{text_a}\n\nChoose your answer: based on the paragraph above can we conclude that "
                        "\"{text_b}\"?\n\nOPTIONS:\n- Yes\n- No\nI think the answer is ")
MAX_CHUNK = 550
MAX_LENGTH = 2048
BATCH_SIZE = 16
GRID = [t / 100 for t in range(1, 100)]
REPRO_TOLERANCE = 1e-3   # development probabilities in `apply` must match `calibrate` within this

DEV_FILE = "factcg_dev_inputs_v1_0.jsonl"
HELDOUT_FILE = "factcg_heldout_inputs_v1_0.jsonl"
THRESHOLD_FILE = "factcg_threshold_v1_0.json"
DECISIONS_FILE = "factcg_heldout_decisions_v1_0.csv"
SUPPORT = {"DIRECT_SUPPORT", "QUALIFIED_SUPPORT"}
N_DEV, N_HELDOUT = 41, 144

Scorer = Callable[[list, list], list]   # (contexts, claims) -> probabilities; plain types for older Python on Sol


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def read_jsonl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def write_jsonl(p: Path, rows: list[dict]) -> None:
    p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


# ------------------------------------------------------------------ prepare (laptop)

def prepare(repo: Path, out: Path) -> dict:
    import build_heldout as B   # pinned inputs and the plan's theme text (label + frozen definition)

    for rel, pin in ((B.CANDIDATES, B.CANDIDATES_SHA256), (B.BATCHES, B.BATCHES_SHA256), (B.DEV_HUMAN, B.DEV_HUMAN_SHA256)):
        if sha256(repo / rel) != pin:
            raise SystemExit(f"{rel}: SHA-256 does not match the pin in build_heldout.py")
    heldout_path = repo / "results/p1a_heldout_v1_0/not_for_annotators/heldout_items_v1_0.jsonl"
    cands = {c["candidate_id"]: c for c in B.read_jsonl(repo / B.CANDIDATES)}
    text: dict[str, str] = {}
    for b in B.read_jsonl(repo / B.BATCHES):
        for p in b["passages"]:
            text.setdefault(p["passage_id"], p["text"])
    with (repo / B.DEV_HUMAN).open(encoding="utf-8", newline="") as f:
        dev_rows = list(csv.DictReader(f))
    dev = [{"item_id": r["item_id"], "context": text[r["target_passage_id"]], "claim": B.theme_text(cands[r["candidate_id"]]),
            "dev_label": r["human_semantic_label"]} for r in dev_rows]
    held = [{"key": B.opaque_key(r["item_id"]), "item_id": r["item_id"], "context": text[r["target_passage_id"]],
             "claim": B.theme_text(cands[r["candidate_id"]])} for r in read_jsonl(heldout_path)]
    if len(dev) != N_DEV or len(held) != N_HELDOUT or len({h["key"] for h in held}) != N_HELDOUT:
        raise SystemExit(f"expected {N_DEV} development and {N_HELDOUT} held-out items")
    out.mkdir(parents=True, exist_ok=True)
    write_jsonl(out / DEV_FILE, dev)
    write_jsonl(out / HELDOUT_FILE, held)
    rec = {"what": "FactCG inputs (prepare)", "created_utc": now(), "script_sha256": sha256(Path(__file__)),
           "sources": {B.CANDIDATES: B.CANDIDATES_SHA256, B.BATCHES: B.BATCHES_SHA256, B.DEV_HUMAN: B.DEV_HUMAN_SHA256,
                       str(heldout_path.relative_to(repo)): sha256(heldout_path)},
           "outputs": {DEV_FILE: sha256(out / DEV_FILE), HELDOUT_FILE: sha256(out / HELDOUT_FILE)}}
    (out / "factcg_inputs_record_v1_0.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
    return rec


# ------------------------------------------------------------------ the authors' inference (Sol)

def chunking_src(src: str, max_chunk_size: int = MAX_CHUNK) -> list[str]:
    """Copied from factcg/inference.py (Inferencer.chunking_src) at the pinned commit; logic unchanged."""
    import nltk
    from nltk.tokenize import sent_tokenize

    def count_tokens(t: str) -> int:
        return len(nltk.word_tokenize(t))

    sentences = sent_tokenize(src)
    chunks: list[str] = []
    chunk_size = 0
    chunk = ""
    for s in sentences:
        token_count = count_tokens(s)
        if chunk_size + token_count <= max_chunk_size:
            chunk = "\n".join([chunk, s]).strip('\n')
            chunk_size += token_count
        else:
            chunks.append(chunk.strip('\n'))
            chunk = s
            chunk_size = token_count
    if chunk_size > 0:
        chunks.append(chunk.replace(" \n ", '\n').strip('\n').strip())
    return chunks


class FactCG:
    """The authors' Hugging Face path (Inferencer with use_hf_ckpt=True), pinned to MODEL_REVISION."""

    def __init__(self, batch_size: int = BATCH_SIZE):
        import torch
        from transformers import AutoConfig, AutoModelForSequenceClassification, AutoTokenizer

        self.torch = torch
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        config = AutoConfig.from_pretrained(MODEL_ID, num_labels=2, finetuning_task="text-classification",
                                            revision=MODEL_REVISION)
        config.problem_type = "single_label_classification"
        self.tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, use_fast=True, revision=MODEL_REVISION)
        self.tokenizer.pad_token = self.tokenizer.eos_token
        self.model = AutoModelForSequenceClassification.from_pretrained(
            MODEL_ID, config=config, revision=MODEL_REVISION, ignore_mismatched_sizes=False).to(self.device)
        self.model.eval()
        self.batch_size = batch_size
        self.chunk_counts: list[int] = []

    def _probs(self, premises: list[str], hypos: list[str]) -> list[float]:
        torch = self.torch
        out: list[float] = []
        for i in range(0, len(premises), self.batch_size):
            texts = [INSTRUCTION_TEMPLATE.format(text_a=a, text_b=b)
                     for a, b in zip(premises[i:i + self.batch_size], hypos[i:i + self.batch_size])]
            batch = self.tokenizer(texts, max_length=MAX_LENGTH, truncation='only_first', padding='longest',
                                   return_tensors="pt")
            with torch.no_grad():
                logits = self.model(**{k: v.to(self.model.device) for k, v in batch.items()}).logits
                out += torch.softmax(logits, dim=-1).cpu()[:, 1].tolist()
        return out

    def __call__(self, contexts: list[str], claims: list[str]) -> list[float]:
        prem, hyp, counts = [], [], []
        for c, h in zip(contexts, claims):
            ch = chunking_src(c)
            if not ch:
                raise SystemExit("empty context")
            prem += ch
            hyp += [h] * len(ch)
            counts.append(len(ch))
        flat = self._probs(prem, hyp)
        self.chunk_counts = counts
        res, j = [], 0
        for n in counts:
            res.append(max(flat[j:j + n]))
            j += n
        return res


def environment() -> dict:
    env = {"python": platform.python_version(), "platform": platform.platform()}
    for mod in ("torch", "transformers", "tokenizers", "nltk"):
        try:
            env[mod] = __import__(mod).__version__
        except Exception:
            env[mod] = None
    try:
        import torch
        env["cuda_device"] = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu"
    except Exception:
        pass
    return env


# ------------------------------------------------------------------ threshold (the authors' "tune" rule)

def balanced_accuracy(y: list[int], pred: list[int]) -> float:
    """Mean per-class recall over the classes present in y (as sklearn.metrics.balanced_accuracy_score)."""
    recalls = []
    for c in sorted(set(y)):
        idx = [i for i, v in enumerate(y) if v == c]
        recalls.append(sum(pred[i] == c for i in idx) / len(idx))
    return sum(recalls) / len(recalls)


def choose_threshold(probs: list[float], y: list[int]) -> tuple[float, float, list[dict]]:
    best_t, best_b, grid = 0.0, 0.0, []
    for t in GRID:
        b = balanced_accuracy(y, [1 if p > t else 0 for p in probs])
        grid.append({"threshold": t, "bacc": b})
        if b > best_b:
            best_b, best_t = b, t
    return best_t, best_b, grid


# ------------------------------------------------------------------ calibrate and apply (Sol)

def calibrate(dev_path: Path, out: Path, scorer: Scorer, env: dict) -> dict:
    dev = read_jsonl(dev_path)
    if len(dev) != N_DEV:
        raise SystemExit(f"expected {N_DEV} development items, found {len(dev)}")
    probs = scorer([d["context"] for d in dev], [d["claim"] for d in dev])
    level2 = [(p, int(d["dev_label"] in SUPPORT)) for p, d in zip(probs, dev) if d["dev_label"] != "CONTEXT_REQUIRED"]
    t, b, grid = choose_threshold([p for p, _ in level2], [y for _, y in level2])
    rec = {"what": "FactCG threshold, fixed on the 41 development items before the held-out run (PLAN section 6)",
           "created_utc": now(), "script_sha256": sha256(Path(__file__)),
           "model": {"id": MODEL_ID, "revision": MODEL_REVISION, "author_code": AUTHOR_CODE},
           "inference": {"template": INSTRUCTION_TEMPLATE, "max_chunk_word_tokens": MAX_CHUNK, "max_length": MAX_LENGTH,
                         "aggregation": "max over chunks", "score": "softmax, class index 1", "batch_size": BATCH_SIZE},
           "rule": "thresholds 0.01-0.99; supported if p > t; first threshold with the highest Level-2 balanced accuracy",
           "environment": env, "inputs": {DEV_FILE: sha256(dev_path)},
           "level2": {"n": len(level2), "supported": sum(y for _, y in level2), "not_supported": sum(1 - y for _, y in level2)},
           "threshold": t, "dev_level2_bacc": b,
           "dev_level2_bacc_at_0_5_for_information": next(g["bacc"] for g in grid if g["threshold"] == 0.5),
           "grid": grid,
           "dev_probabilities": [{"item_id": d["item_id"], "dev_label": d["dev_label"], "p": p,
                                  "chunks": (getattr(scorer, "chunk_counts", None) or [None] * len(dev))[i]}
                                 for i, (d, p) in enumerate(zip(dev, probs))]}
    out.mkdir(parents=True, exist_ok=True)
    (out / THRESHOLD_FILE).write_text(json.dumps(rec, indent=1), encoding="utf-8")
    return rec


def apply(dev_path: Path, heldout_path: Path, threshold_path: Path, out: Path, scorer: Scorer, env: dict) -> dict:
    th = json.loads(threshold_path.read_text(encoding="utf-8"))
    if th["script_sha256"] != sha256(Path(__file__)):
        raise SystemExit("this script differs from the one that fixed the threshold")
    if th["model"]["revision"] != MODEL_REVISION or th["inputs"][DEV_FILE] != sha256(dev_path):
        raise SystemExit("model revision or development inputs differ from the calibration")
    dev = read_jsonl(dev_path)
    again = scorer([d["context"] for d in dev], [d["claim"] for d in dev])
    drift = max(abs(a - r["p"]) for a, r in zip(again, th["dev_probabilities"]))
    if drift > REPRO_TOLERANCE:
        raise SystemExit(f"development probabilities moved by {drift:.4g} (> {REPRO_TOLERANCE}); not the same model or setup")
    held = read_jsonl(heldout_path)
    if len(held) != N_HELDOUT or any("label" in k or "stratum" in k for h in held for k in h):
        raise SystemExit("held-out inputs must be the 144 text-only items")
    probs = scorer([h["context"] for h in held], [h["claim"] for h in held])
    chunks = getattr(scorer, "chunk_counts", None) or [None] * len(held)
    t = th["threshold"]
    out.mkdir(parents=True, exist_ok=True)
    with (out / DECISIONS_FILE).open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["key", "supported", "p", "chunks"])
        for h, p, c in zip(held, probs, chunks):
            w.writerow([h["key"], 1 if p > t else 0, repr(p), c])
    rec = {"what": "FactCG decisions on the 144 held-out items with the frozen threshold", "created_utc": now(),
           "script_sha256": sha256(Path(__file__)), "model": th["model"], "environment": env,
           "threshold": t, "threshold_file_sha256": sha256(threshold_path),
           "dev_reproduction_max_abs_diff": drift,
           "inputs": {DEV_FILE: sha256(dev_path), HELDOUT_FILE: sha256(heldout_path)},
           "outputs": {DECISIONS_FILE: sha256(out / DECISIONS_FILE)},
           "supported_calls": sum(p > t for p in probs)}
    (out / "factcg_apply_record_v1_0.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
    return rec


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    c = sub.add_parser("calibrate")
    c.add_argument("--dev", type=Path, required=True)
    c.add_argument("--out", type=Path, required=True)
    a = sub.add_parser("apply")
    a.add_argument("--dev", type=Path, required=True)
    a.add_argument("--heldout", type=Path, required=True)
    a.add_argument("--threshold", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    if args.cmd == "prepare":
        sys.path.insert(0, str(HERE))
        rec = prepare(args.repo, args.out)
        print(json.dumps(rec["outputs"], indent=1))
        return 0
    scorer = FactCG()
    env = environment()
    if args.cmd == "calibrate":
        rec = calibrate(args.dev, args.out, scorer, env)
        print(json.dumps({k: rec[k] for k in ("threshold", "dev_level2_bacc", "level2")}, indent=1))
    else:
        rec = apply(args.dev, args.heldout, args.threshold, args.out, scorer, env)
        print(json.dumps({k: rec[k] for k in ("threshold", "dev_reproduction_max_abs_diff", "supported_calls")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
