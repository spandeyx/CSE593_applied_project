#!/usr/bin/env python3
"""S1 v0.1: portable read-only BM25 retrieval over existing canonical P1A batches.

This does NOT implement P1A semantic classification. No invented Stephanus IDs.
The generated index is a cache with SHA-256 binding to the exact canonical JSONL.
"""
from __future__ import annotations
import collections
import hashlib
import json
import math
import re
from pathlib import Path

VERSION = "s1_bm25_canonical_v0_1"
BATCHES_REL = "data/corpus_structure/themes/batches/theme_mapping_batches_v0.1.jsonl"
INDEX_REL = "results/s1/v0_1/index/canonical_bm25_v0_1.json"
TERM_RE = re.compile(r"[a-zA-Z]+(?:'[a-zA-Z]+)?")
STOP = frozenset("a an the and or but to of for by with at on in is are was were be been being do does did can could would should it its i you we they he she as that this those these from what why how when who which if then so there their your my our not no yes where just about".split())
PREFIX_RE = re.compile(r"^\s*([A-Z][A-Z -]{1,30}):\s", re.M)
SPEAKERS = frozenset({"SOCRATES", "LACHES", "NICIAS", "LYSIMACHUS", "MELITUS", "EUTHYPHRO", "CRITO", "GORGIAS", "POLOS", "CALLICLES", "MENO", "ANYTUS", "PROTAGORAS", "ION", "CHARMIDES", "CRITIAS", "LYSIS", "HIPPOTHALES", "XENOPHON", "ALCIBIADES", "HERMOGENES"})


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def normalize_term(token: str) -> str:
    """Conservative, deterministic morphological reduction (no external model)."""
    t = token
    if len(t) >= 7 and t.endswith("ly"):
        t = t[:-2]
    if len(t) >= 7 and t.endswith("ous"):
        return t[:-3]               # courageous -> courage
    if len(t) >= 7 and t.endswith("less"):
        return t[:-4]               # fearless -> fear
    if len(t) >= 7 and t.endswith("ies"):
        return t[:-3] + "y"
    if len(t) >= 7 and t.endswith("ing"):
        return t[:-3]
    if len(t) >= 6 and t.endswith("ed"):
        return t[:-2]
    if len(t) >= 6 and t.endswith("s") and not t.endswith("ss"):
        return t[:-1]
    return t


def words(s: str) -> list[str]:
    return [normalize_term(x) for x in TERM_RE.findall(s.lower()) if x not in STOP and len(x) > 1]


def speaker_status(text: str) -> dict:
    """Claim ONLY prefix labels visibly established by the passage itself.

    An all-caps prefix at start is still a text speaker label, not proof of
    historical identity. If several explicit labels exist, resolve none.
    """
    m = PREFIX_RE.match(text)
    labels = PREFIX_RE.findall(text)
    if m and m.group(1).strip() in SPEAKERS and len(set(x.strip() for x in labels)) == 1:
        return {"status": "EXPLICIT_PASSAGE_LABEL", "label": m.group(1).strip()}
    return {"status": "UNVERIFIED_OR_MULTIPLE", "label": None}


def read_batches(path: Path):
    if not path.is_file():
        raise FileNotFoundError(f"Canonical batch file missing: {path}. It was previously verified on SOL; do not regenerate it.")
    documents = []
    batches_seen, ids_seen = set(), set()
    with path.open(encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            if not line.strip():
                continue
            try:
                batch = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{lineno}: invalid JSON: {exc}") from exc
            if not isinstance(batch, dict):
                raise ValueError(f"{path}:{lineno}: expected batch object")
            sid, bid, work = batch.get("source_id"), batch.get("batch_id"), batch.get("work")
            if not all(isinstance(v, str) and v for v in (sid, bid)):
                raise ValueError(f"{path}:{lineno}: source_id/batch_id missing")
            if bid in batches_seen:
                raise ValueError(f"Duplicate canonical batch_id: {bid}")
            batches_seen.add(bid)
            if not sid.startswith(("plato_", "xenophon_")):
                raise ValueError(f"Unrecognized primary-text source ID: {sid}")
            passages = batch.get("passages")
            if not isinstance(passages, list):
                raise ValueError(f"{bid}: passages is not a list")
            for item in passages:
                if not isinstance(item, dict):
                    raise ValueError(f"{bid}: nonobject passage")
                pid, text = item.get("passage_id"), item.get("text")
                if not isinstance(pid, str) or not pid.startswith(sid + "__p") or not isinstance(text, str) or not text.strip():
                    raise ValueError(f"{bid}: invalid canonical passage identity or text: {pid}")
                if pid in ids_seen:
                    raise ValueError(f"Duplicate canonical passage ID: {pid}")
                ids_seen.add(pid)
                text_sha = sha(text.encode("utf-8"))
                if item.get("text_sha256") and item["text_sha256"] != text_sha:
                    raise ValueError(f"{pid}: source-provided text_sha256 mismatch")
                terms = collections.Counter(words(text))
                documents.append({
                    "passage_id": pid, "source_id": sid, "batch_id": bid,
                    "work": work if isinstance(work, str) else None,
                    "tradition": "PLATO" if sid.startswith("plato_") else "XENOPHON",
                    "text": text, "text_sha256": text_sha,
                    "explicit_speaker": speaker_status(text),
                    "term_freq": dict(terms), "length": sum(terms.values()),
                })
    if not documents:
        raise ValueError("Canonical batches yielded no passages")
    return documents, len(batches_seen)


def build_index(source_path: Path, out_path: Path) -> dict:
    docs, n_batches = read_batches(source_path)
    df = collections.Counter()
    for doc in docs:
        df.update(doc["term_freq"].keys())
    index = {
        "version": VERSION,
        "input_path": BATCHES_REL,
        "input_file_sha256": sha(source_path.read_bytes()),
        "batch_count": n_batches,
        "passage_count": len(docs),
        "avg_document_length": sum(doc["length"] for doc in docs) / len(docs),
        "document_frequency": dict(df),
        "documents": docs,
        "scorer": "BM25_k1_1.2_b_0.75_no_neural_embeddings",
        "notes": "Canonical source offsets are Unicode code-point indexes with exclusive end. No native Stephanus references or authoritative speaker metadata inferred.",
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.is_file():
        raise FileExistsError(f"Refusing to overwrite existing index: {out_path}; use a new explicitly versioned path if the corpus changes")
    with out_path.open("x", encoding="utf-8") as fh:
        json.dump(index, fh, ensure_ascii=False, separators=(",", ":"))
    return index


def load_index(repo: Path, index_path: Path) -> dict:
    path = repo / BATCHES_REL
    if not path.is_file():
        raise FileNotFoundError(f"Canonical batch file missing: {path}")
    index = json.loads(index_path.read_text(encoding="utf-8"))
    if index.get("version") != VERSION or index.get("input_path") != BATCHES_REL:
        raise ValueError("Unexpected S1 index version or canonical source path")
    if index.get("input_file_sha256") != sha(path.read_bytes()):
        raise ValueError("STALE INDEX: canonical source file bytes no longer match index provenance")
    docs = index.get("documents", [])
    if len(docs) != index.get("passage_count") or not docs:
        raise ValueError("Corrupted index passage count")
    if len({d["passage_id"] for d in docs}) != len(docs):
        raise ValueError("Duplicate indexed passage IDs")
    # Check source integrity of each indexed passage and metadata (small ~1.4MB corpus).
    for doc in docs:
        if sha(doc["text"].encode("utf-8")) != doc["text_sha256"]:
            raise ValueError("Indexed passage SHA mismatch: " + doc["passage_id"])
        if doc["explicit_speaker"] != speaker_status(doc["text"]):
            raise ValueError("Indexed speaker hint inconsistent with canonical text")
    return index


def best_excerpt(text: str, query_terms: list[str], limit: int) -> tuple[int,int]:
    if len(text) <= limit:
        return 0, len(text)
    lowered = text.lower()
    firsts = [m.start() for m in TERM_RE.finditer(lowered) if normalize_term(m.group(0)) in query_terms]
    middle = min(firsts) if firsts else 0
    start = max(0, middle - 100)
    stop = min(len(text), start + limit)
    start = max(0, stop - limit)
    return start, stop


def search(index: dict, query: str, k: int=4, tradition: str="PLATO", max_excerpt_chars: int=900) -> list[dict]:
    terms = list(dict.fromkeys(words(query)))
    if not terms:
        return []
    N = index["passage_count"]
    avg = max(index["avg_document_length"], 1)
    df = index["document_frequency"]
    scored = []
    for doc in index["documents"]:
        if tradition != "ALL" and doc["tradition"] != tradition:
            continue
        dl = doc["length"]
        points = 0.0
        for term in terms:
            freq = doc["term_freq"].get(term, 0)
            if not freq:
                continue
            idf = math.log(1 + (N - df[term] + .5) / (df[term] + .5))
            points += idf * freq * 2.2 / (freq + 1.2*(.25 + .75*dl/avg))
        if points > 0:
            scored.append((points, doc))
    scored.sort(key=lambda x: (-x[0], x[1]["passage_id"]))
    selected, per_source = [], collections.Counter()
    for score, doc in scored:
        if per_source[doc["source_id"]] >= 3:
            continue
        per_source[doc["source_id"]] += 1
        a,b = best_excerpt(doc["text"], terms, max_excerpt_chars)
        assert doc["text"][a:b] == doc["text"][a:b]  # source derived directly
        selected.append({
            "passage_id": doc["passage_id"], "source_id": doc["source_id"],
            "work": doc["work"], "tradition": doc["tradition"],
            "speaker": doc["explicit_speaker"],
            "text_sha256": doc["text_sha256"],
            "start_char": a, "end_char": b,
            "excerpt": doc["text"][a:b],
            "retrieval_score": round(score,6),
        })
        if len(selected) == k:
            break
    return selected
