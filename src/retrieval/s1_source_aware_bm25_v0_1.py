#!/usr/bin/env python3
"""Additive, corpus-derived source interpretation for S1 expanded BM25.

Never edits the index, tokenizer, term frequencies, corpus statistics or original
BM25 scorer. It treats a user's source restriction as search scope, not as a
philosophical claim. Unscoped retrieval is delegated verbatim to S1 v0.2.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import s1_bm25_reranker_v0_2 as ranker

VERSION = "S1_SOURCE_AWARE_BM25_V0_1"
MODE = "BM25_POOL20_SOURCE_AWARE_V0_1"
LEGACY_MODE = "BM25_POOL20_EXPANDED_ONLY_V0_1"
MAX_WORKS = 4
WORD = r"[\w]"
ANCHOR_BEFORE = re.compile(r"(?:\b(?:in|within|from)\s+(?:(?:plato|xenophon)(?:'s|’s)?\s+)?(?:the\s+)?|\b(?:dialogue|work|text)\s+(?:called\s+|named\s+|entitled\s+)?|\b(?:plato|xenophon)(?:'s|’s)\s+)$", re.I)
COMPARATIVE = re.compile(r"\b(compare|comparison|compared|contrast|contrasts|contrasting|differ|differs|difference|differences|versus|vs\.?|between|both|similarities|similarity|relationship)\b", re.I)
ANAPHORA = re.compile(r"\b(?:it|its|that|this|he|his|they|their|these|those|there)\b", re.I)
PAIR_GAP = re.compile(r"^\s*(?:and|&|,|or|versus|vs\.?|/|\+)\s*$", re.I)


def sha_json(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def source_registry(index: dict, aliases: dict | None = None) -> dict:
    """Derive work catalog from indexed metadata only, never a title->topic table."""
    seen: dict[str, dict] = {}
    for d in index["documents"]:
        sid = d["source_id"]
        if not isinstance(d.get("work"), str) or not d["work"].strip():
            raise ValueError(f"Missing work metadata for {d['passage_id']}")
        tradition = d.get("tradition")
        if tradition not in ("PLATO", "XENOPHON"):
            raise ValueError(f"Unrecognized indexed tradition: {sid}")
        source = seen.setdefault(sid, {"source_id": sid, "work": d["work"], "tradition": tradition, "author": "Plato" if tradition == "PLATO" else "Xenophon", "passages": 0, "aliases": []})
        if (source["work"], source["tradition"]) != (d["work"], tradition):
            raise ValueError(f"Conflicting source metadata: {sid}")
        source["passages"] += 1
    if not seen:
        raise ValueError("Empty source registry")
    aliases = aliases or {"version": VERSION, "aliases": []}
    if aliases.get("version") != VERSION or not isinstance(aliases.get("aliases"), list):
        raise ValueError("Aliases manifest has wrong version or shape")
    for entry in aliases["aliases"]:
        if not isinstance(entry, dict) or entry.get("source_id") not in seen or not isinstance(entry.get("alias"), str):
            raise ValueError("Aliases must refer to existing indexed source IDs")
        alias = entry["alias"].strip()
        if not (2 <= len(alias) <= 80) or not re.fullmatch(r"[\w][\w'’ \-]*", alias):
            raise ValueError("Malformed alias")
        if alias.casefold() != seen[entry["source_id"]]["work"].casefold():
            seen[entry["source_id"]]["aliases"].append(alias)
    entries = [seen[k] for k in sorted(seen)]
    for e in entries:
        e["aliases"] = sorted(set(e["aliases"]), key=str.casefold)
    return {"version": VERSION, "source_count": len(entries), "sources": entries,
            "registry_sha256": sha_json(entries), "provenance": "index.documents source_id/work/tradition; aliases are reviewed explicit additions"}


def _mentions(question: str, registry: dict) -> list[dict]:
    labels: dict[str, set[str]] = defaultdict(set)
    for item in registry["sources"]:
        for name in [item["work"], *item["aliases"]]:
            labels[name.casefold()].add(item["source_id"])
    author_by_id = {s["source_id"]: s["author"].casefold() for s in registry["sources"]}
    matches = []
    for label, sources in labels.items():
        pattern = re.compile(r"(?<![\w])" + re.escape(label) + r"(?![\w])", re.I)
        for m in pattern.finditer(question):
            before = question[max(0,m.start()-45):m.start()]
            qualifier = re.search(r"\b(plato|xenophon)(?:'s|’s)?\s+(?:the\s+)?$",before,re.I)
            narrowed = sorted(sid for sid in sources if
                not qualifier or author_by_id[sid] == qualifier.group(1).casefold())
            if not narrowed:
                narrowed = []  # Contradictory author qualifier is unresolved, not global.
            matches.append({"start": m.start(), "end": m.end(),
                "matched_title": question[m.start():m.end()],
                "author_qualifier": qualifier.group(1).casefold() if qualifier else None,
                "candidate_source_ids": narrowed})
    # Longer aliases win when overlapping with a shorter title.
    matches.sort(key=lambda x: (x["start"], -(x["end"]-x["start"])))
    selected = []
    for m in matches:
        if not any(m["start"] < prev["end"] and m["end"] > prev["start"] for prev in selected):
            selected.append(m)
    return sorted(selected, key=lambda x: x["start"])


def interpret_query(question: str, registry: dict) -> dict:
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Empty user question")
    mentions = _mentions(question, registry)
    anchored = [m for m in mentions if ANCHOR_BEFORE.search(question[max(0, m["start"]-75):m["start"]])]
    # An explicit pair such as 'in Apology and Meno' is a two-source query.
    paired = []
    for start in anchored:
        paired.append(start)
        last = start
        for m in mentions:
            if m["start"] <= last["start"]:
                continue
            if PAIR_GAP.fullmatch(question[last["end"]:m["start"]]):
                paired.append(m)
                last = m
            else:
                break
    comparative = bool(COMPARATIVE.search(question))
    # Possessives of character/work-homonyms ("Crito's view") are not
    # automatically document references; only an explicit title anchor can
    # make such a span a source constraint.
    usable_for_comparison = [m for m in mentions if m in anchored or not
        re.match(r"(?:'s|’s)\b", question[m["end"]:m["end"]+2], re.I)]
    if comparative and len(usable_for_comparison) >= 2:
        chosen = usable_for_comparison
        decision = "EXPLICIT_COMPARISON"
    elif len({sid for m in paired for sid in m["candidate_source_ids"]}) >= 2:
        chosen = paired
        decision = "EXPLICIT_COMPARISON"
    elif anchored:
        chosen = anchored
        decision = "EXPLICIT_SINGLE"
    else:
        chosen = []
        decision = "UNSCOPED" if not mentions else "UNSCOPED_AMBIGUOUS_REFERENCE"
    candidates = sorted({sid for m in chosen for sid in m["candidate_source_ids"]})
    ambiguous_aliases = [m["matched_title"] for m in chosen if len(m["candidate_source_ids"]) > 1]
    unresolved_qualified = [m["matched_title"] for m in chosen if not m["candidate_source_ids"]]
    if len(candidates) > MAX_WORKS:
        decision = "AMBIGUOUS_TOO_MANY_SOURCES"
        candidates = []
    elif ambiguous_aliases or unresolved_qualified:
        # It is unsafe to silently choose Plato over Xenophon, for example.
        decision = "AMBIGUOUS_SOURCE_IDENTITY"
        candidates = []
    elif decision == "EXPLICIT_SINGLE" and len(candidates) > 1:
        decision = "EXPLICIT_COMPARISON"
    chosen_spans = {(m["start"],m["end"]) for m in chosen} if candidates else set()
    # Strip only source-title occurrences that were explicitly resolved.
    # Do not remove an unrelated mention of a character with the same name.
    if chosen_spans:
        reformulated = question
        for a,b in sorted(chosen_spans, reverse=True):
            reformulated = reformulated[:a] + " " + reformulated[b:]
        reformulated = re.sub(r"\s+", " ", reformulated).strip(" ,;:-")
    else:
        reformulated = question
    # Preserve legacy equivalence for unscoped queries; do not change BM25 tokenization.
    return {"decision": decision, "explicit_source_ids": candidates,
            "matched_source_spans": [dict(m, anchored=m in anchored) for m in mentions],
            "semantic_query": reformulated or question, "original_query": question,
            "scope_applied": bool(candidates), "needs_clarification": decision.startswith("AMBIGUOUS"),
            "parser_version": VERSION, "registry_sha256": registry["registry_sha256"]}


def _filtered_pool(index: dict, ids: set[str], query: str, *, candidate_k: int, tradition: str, max_excerpt_chars: int):
    # Only documents are filtered. Corpus-wide N, avgdl, and DF stay unchanged,
    # preserving original BM25 scoring for every surviving passage.
    view = dict(index)
    view["documents"] = [d for d in index["documents"] if d["source_id"] in ids]
    return ranker.candidate_pool(view, query, candidate_k=candidate_k, tradition=tradition, max_excerpt_chars=max_excerpt_chars)


def _context_neighbors(index: dict, hits: list[dict], radius: int = 1, max_chars: int = 440) -> list[dict]:
    if not radius:
        return []
    idmap = {d["passage_id"]: d for d in index["documents"]}
    selected = {h["passage_id"] for h in hits}
    result: list[dict] = []
    seen = set()
    for hit in hits:
        match = re.fullmatch(r"(.+__p)(\d{5})", hit["passage_id"])
        if not match:
            continue
        prefix, number = match.group(1), int(match.group(2))
        for delta in range(-radius, radius + 1):
            if delta == 0 or number+delta < 1:
                continue
            pid = f"{prefix}{number+delta:05d}"
            d = idmap.get(pid)
            if not d or d["source_id"] != hit["source_id"] or pid in selected or pid in seen:
                continue
            seen.add(pid)
            excerpt = d["text"][:max_chars]
            result.append({"passage_id": pid, "source_id": d["source_id"], "work": d["work"],
                           "speaker": d["explicit_speaker"], "text_sha256": d["text_sha256"],
                           "start_char": 0, "end_char": len(excerpt), "excerpt": excerpt,
                           "citable": False, "context_only": True, "neighbor_of": hit["passage_id"]})
    return result


def retrieve(index: dict, question: str, registry: dict, *, candidate_k: int=20, top_k: int=4,
             tradition: str="PLATO", max_excerpt_chars: int=900, context_radius: int=1,
             previous_user_question: str | None = None, legacy_query: str | None = None) -> dict:
    if candidate_k != 20 or top_k != 4:
        raise ValueError("Frozen Phase 1 evaluation policy uses 20 candidates and top 4")
    interpretation = interpret_query(question, registry)
    if (interpretation["decision"] == "UNSCOPED" and previous_user_question
            and ANAPHORA.search(question)):
        past = interpret_query(previous_user_question, registry)
        if past["scope_applied"] and not past["needs_clarification"]:
            interpretation = dict(interpretation, decision="CONTEXT_INHERITED_SOURCE",
                                  scope_applied=True, explicit_source_ids=past["explicit_source_ids"],
                                  inherited_from_previous_user=True,
                                  semantic_query=question + " " + past["semantic_query"])
    query = interpretation["semantic_query"]
    source_ids = interpretation["explicit_source_ids"]
    t0 = time.monotonic()
    by_source = {}
    missing = []
    if interpretation["needs_clarification"]:
        pool = []
        selected = []
        mode = "AMBIGUOUS_NO_SILENT_FILTER"
    elif not source_ids:
        # Exact legacy behavior for every unscoped query.
        pool = ranker.candidate_pool(index, legacy_query or question, candidate_k=candidate_k,
                     tradition=tradition, max_excerpt_chars=max_excerpt_chars)
        selected = pool[:top_k]
        mode = LEGACY_MODE
    elif len(source_ids) == 1:
        pool = _filtered_pool(index, set(source_ids), query, candidate_k=candidate_k,
                     tradition=tradition, max_excerpt_chars=max_excerpt_chars)
        selected = pool[:top_k]
        mode = MODE
        if not pool:
            missing = source_ids[:]
    else:
        # Per-source candidate quota guarantees each requested work can compete;
        # balanced top 4 avoids collapsing comparison to just one dialogue.
        quota = (candidate_k + len(source_ids) - 1) // len(source_ids)
        for sid in source_ids:
            by_source[sid] = _filtered_pool(index, {sid}, query, candidate_k=quota,
                       tradition=tradition, max_excerpt_chars=max_excerpt_chars)
            if not by_source[sid]:
                missing.append(sid)
        pool = []
        for r in range(quota):
            for sid in source_ids:
                if r < len(by_source[sid]) and len(pool) < candidate_k:
                    pool.append(by_source[sid][r])
        pool = [dict(p, bm25_pool_rank=i) for i,p in enumerate(pool,1)]
        selected = pool[:top_k]
        mode = MODE
    elapsed = time.monotonic() - t0
    # Do not allow a partial comparison to be mistaken for complete evidence.
    complete = not missing and bool(selected) and not interpretation["needs_clarification"]
    available_counts = {sid: sum(h["source_id"] == sid for h in selected) for sid in source_ids}
    diagnostics = {"retriever": mode, "candidate_pool_count": len(pool),
                   "candidate_pool_passage_ids": [h["passage_id"] for h in pool],
                   "selected_top4_passage_ids": [h["passage_id"] for h in selected],
                   "requested_source_ids": source_ids, "selected_counts_by_requested_source": available_counts,
                   "missing_requested_source_ids": missing, "source_compliance": all(h["source_id"] in source_ids for h in selected) if source_ids else None,
                   "selection_policy": "round_robin_by_source" if len(source_ids)>1 else "original_BM25_rank",
                   "bm25_scoring_unchanged": True, "semantic_query": (legacy_query or question) if mode == LEGACY_MODE else query,
                   "registry_sha256": registry["registry_sha256"], "elapsed_seconds": elapsed}
    return {"interpretation": interpretation, "mode": mode, "candidate_pool": pool, "selected": selected,
            "context_neighbors": _context_neighbors(index, selected, radius=context_radius),
            "evidence_complete": complete, "diagnostics": diagnostics}
