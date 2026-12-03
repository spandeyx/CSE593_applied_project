#!/usr/bin/env python3
"""
Deterministic validator for P1A Evidence v0.5.2 semantic-support adjudication.

This validator checks protocol compliance, provenance, blinding, context escalation,
M/D event sequencing, frozen-theme preservation, exact source-text integrity, and
output-schema validity. It does NOT decide whether a semantic label is philosophically
correct; that remains human semantic review/evaluation.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Iterable

PROTOCOL_VERSION = "P1A_evidence_v0.5.2_protocol_v0.1"
PROTOCOL_FILENAME = "p1a_evidence_v0_5_2_semantic_support_protocol_v0_1.md"
EXPECTED_PROTOCOL_SHA256 = "653ebfd6f48fdf13637b7dd5ac7038aee599d7c83bc9c5ecae1e5b534e2dc300"
ANNOTATOR_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
ANNOTATOR_REVISION = "abcc171021d4f320b2e7f47c6f0deca67ded870c"
PROMPT_VERSION = "P1A_semantic_support_prompts_v0.5.2_v0.1"
MAX_SOURCE_CONTEXT_TOKENS = 1600

SEMANTIC_LABELS = {
    "DIRECT_SUPPORT", "QUALIFIED_SUPPORT", "CONTEXT_REQUIRED",
    "CHALLENGES", "RELATED_ONLY", "NO_SUPPORT",
}
D2_LABELS = SEMANTIC_LABELS - {"CONTEXT_REQUIRED"}
CONTEXT_REASON_CODES = {
    "ANAPHORA_DEIXIS", "ELLIPTICAL_REPLY", "ARGUMENT_DEPENDENCY",
    "SPEAKER_QUOTATION_AMBIGUITY", "CHUNK_BOUNDARY_TRUNCATION",
    "LOCAL_DISCOURSE_DEPENDENCY",
}
CONTEXT_LEVELS = ["C0", "C1", "C2"]
ALLOWED_INPUT_KEYS = {
    "candidate_id", "source_id", "work", "candidate_theme_label",
    "candidate_definition", "target_passage_id", "context_level", "passages",
}
ALLOWED_INPUT_PASSAGE_KEYS = {"role", "passage_id", "text"}
FORBIDDEN_INPUT_KEYS = {
    "brief_theme_rationale", "recurrence_strength", "evidence_ranking_raw",
    "supporting_passage_refs", "supporting_passage_ids", "v0_4_supporting_passage_refs",
    "v0_4_supporting_passage_ids", "v0_5_evidence", "support_reason",
    "support_strength", "evidence_selection_policy", "evidence_refinement_issues",
    "evidence_refinement_status", "structural_validation", "structural_issues",
    "review_status", "review_notes", "human_label", "gold_label",
    "adjudicated_label", "prior_semantic_label", "prior_model_rationale",
}


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--run-tag", default="calibration_smoke")
    p.add_argument(
        "--candidates", type=Path,
        default=Path("data/corpus_structure/themes/candidates/p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl"),
    )
    p.add_argument(
        "--batches", type=Path,
        default=Path("data/corpus_structure/themes/batches/theme_mapping_batches_v0.1.jsonl"),
    )
    p.add_argument(
        "--protocol", type=Path,
        default=Path("docs/methods") / PROTOCOL_FILENAME,
    )
    p.add_argument(
        "--data-dir", type=Path,
        default=Path("data/corpus_structure/semantic_support"),
    )
    p.add_argument(
        "--results-dir", type=Path,
        default=Path("results/corpus_structure"),
    )
    p.add_argument("--items", type=Path, default=None)
    p.add_argument("--judgments", type=Path, default=None)
    p.add_argument("--raw-events", type=Path, default=None)
    p.add_argument("--run-metadata", type=Path, default=None)
    p.add_argument(
        "--require-conditions", choices=("M", "D", "BOTH"), default="BOTH",
        help="Expected condition coverage for every item.",
    )
    p.add_argument(
        "--skip-token-recompute", action="store_true",
        help="Development escape hatch only. On SOL, omit this flag so the 1600-token cap is independently recomputed.",
    )
    return p.parse_args()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def file_sha256(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                raise RuntimeError(f"{path}:{n}: invalid JSON: {e}") from e
            if not isinstance(obj, dict):
                raise RuntimeError(f"{path}:{n}: expected object")
            rows.append(obj)
    return rows


def dedupe(xs: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(xs))


def verify_protocol(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"Frozen protocol missing: {path}")
    observed = file_sha256(path)
    if observed != EXPECTED_PROTOCOL_SHA256:
        raise RuntimeError(
            f"Frozen protocol hash mismatch. Expected {EXPECTED_PROTOCOL_SHA256}, observed {observed}."
        )
    return observed


def passage_sort_key(p: dict[str, Any]) -> tuple[int, str]:
    idx = p.get("paragraph_index")
    if isinstance(idx, int):
        return idx, str(p.get("passage_id", ""))
    m = re.search(r"__p(\d+)$", str(p.get("passage_id", "")))
    return (int(m.group(1)) if m else 10**12, str(p.get("passage_id", "")))


def build_source_index(batches: list[dict[str, Any]]):
    passage_by_id: dict[str, dict[str, Any]] = {}
    by_source: dict[str, list[dict[str, Any]]] = {}
    for batch in batches:
        sid = str(batch.get("source_id", ""))
        for p in batch.get("passages", []):
            pid = str(p.get("passage_id", ""))
            if not sid or not pid:
                raise RuntimeError("Batch/passages missing source_id or passage_id")
            if pid in passage_by_id:
                raise RuntimeError(f"Duplicate passage_id across batches: {pid}")
            q = dict(p)
            q["source_id"] = sid
            q["work"] = batch.get("work")
            passage_by_id[pid] = q
            by_source.setdefault(sid, []).append(q)
    for sid in by_source:
        by_source[sid].sort(key=passage_sort_key)
    return passage_by_id, by_source


def recursive_keys(obj: Any) -> set[str]:
    out: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.add(str(k))
            out |= recursive_keys(v)
    elif isinstance(obj, list):
        for v in obj:
            out |= recursive_keys(v)
    return out


def allowed_neighbor_ids(item: dict[str, Any], by_source: dict[str, list[dict[str, Any]]], level: str) -> list[str]:
    seq = by_source[item["source_id"]]
    ids = [str(p["passage_id"]) for p in seq]
    try:
        pos = ids.index(item["target_passage_id"])
    except ValueError as e:
        raise RuntimeError(f"Target not in source sequence: {item['target_passage_id']}") from e
    radius = {"C0": 0, "C1": 1, "C2": 2}[level]
    allowed = []
    for i in range(max(0, pos-radius), min(len(ids), pos+radius+1)):
        allowed.append(ids[i])
    return allowed


def exact_expected_packet_ids(
    tokenizer: Any, item: dict[str, Any], by_source: dict[str, list[dict[str, Any]]], level: str
) -> tuple[list[str], int]:
    seq = by_source[item["source_id"]]
    ids = [str(p["passage_id"]) for p in seq]
    pos = ids.index(item["target_passage_id"])
    desired: list[tuple[int, int, dict[str, Any]]] = [(0, 0, seq[pos])]
    radius = {"C0": 0, "C1": 1, "C2": 2}[level]
    for d in range(1, radius + 1):
        if pos-d >= 0:
            desired.append((d, 0, seq[pos-d]))   # previous wins tie
        if pos+d < len(seq):
            desired.append((d, 1, seq[pos+d]))
    desired.sort(key=lambda x: (x[0], x[1]))

    chosen: list[dict[str, Any]] = []
    total = 0
    for _, _, p in desired:
        n = len(tokenizer.encode(str(p.get("text", "")), add_special_tokens=False))
        if p["passage_id"] == item["target_passage_id"] and n > MAX_SOURCE_CONTEXT_TOKENS:
            raise RuntimeError(f"Target passage exceeds frozen token cap: {p['passage_id']} ({n})")
        if total + n <= MAX_SOURCE_CONTEXT_TOKENS:
            chosen.append(p)
            total += n
    order = {str(p["passage_id"]): i for i, p in enumerate(seq)}
    chosen.sort(key=lambda p: order[str(p["passage_id"])])
    return [str(p["passage_id"]) for p in chosen], total


def validate_event_schema(event: dict[str, Any], fatal: list[str]) -> None:
    eid = str(event.get("event_id", "<missing-event-id>"))
    if event.get("protocol_version") != PROTOCOL_VERSION:
        fatal.append(f"{eid}: wrong protocol_version")
    if event.get("prompt_version") != PROMPT_VERSION:
        fatal.append(f"{eid}: wrong prompt_version")
    if event.get("condition") not in {"M", "D"}:
        fatal.append(f"{eid}: invalid condition {event.get('condition')}")
    if event.get("context_level") not in CONTEXT_LEVELS:
        fatal.append(f"{eid}: invalid context_level {event.get('context_level')}")
    if event.get("source_context_token_count", 10**9) > MAX_SOURCE_CONTEXT_TOKENS:
        fatal.append(f"{eid}: source context exceeds {MAX_SOURCE_CONTEXT_TOKENS} tokens")

    payload = event.get("sanitized_input")
    if not isinstance(payload, dict):
        fatal.append(f"{eid}: sanitized_input is not an object")
        return
    if set(payload) != ALLOWED_INPUT_KEYS:
        fatal.append(
            f"{eid}: sanitized_input keys differ from frozen allowlist; "
            f"missing={sorted(ALLOWED_INPUT_KEYS-set(payload))}, extra={sorted(set(payload)-ALLOWED_INPUT_KEYS)}"
        )
    leaked = recursive_keys(payload) & FORBIDDEN_INPUT_KEYS
    if leaked:
        fatal.append(f"{eid}: forbidden prior-judgment fields leaked into judge input: {sorted(leaked)}")
    passages = payload.get("passages")
    if not isinstance(passages, list) or not passages:
        fatal.append(f"{eid}: sanitized_input passages missing/empty")
    else:
        for i, p in enumerate(passages, 1):
            if not isinstance(p, dict) or set(p) != ALLOWED_INPUT_PASSAGE_KEYS:
                fatal.append(f"{eid}: passage {i} keys differ from frozen allowlist")
        target_count = sum(
            isinstance(p, dict) and p.get("role") == "TARGET" and p.get("passage_id") == event.get("target_passage_id")
            for p in passages
        )
        if target_count != 1:
            fatal.append(f"{eid}: target passage must appear exactly once with role TARGET")


def validate_parsed_output(event: dict[str, Any], fatal: list[str]) -> None:
    eid = str(event.get("event_id", "<missing-event-id>"))
    if not event.get("parse_ok", False):
        return
    if event.get("hit_generation_limit", False):
        fatal.append(f"{eid}: generation limit hit")
    if event.get("structural_issues"):
        fatal.append(f"{eid}: runner recorded structural issues: {event['structural_issues']}")
    obj = event.get("parsed_output")
    if not isinstance(obj, dict):
        fatal.append(f"{eid}: parse_ok but parsed_output is not an object")
        return
    stage = event.get("stage")
    if stage == "M_SEMANTIC":
        if set(obj) != {"semantic_label", "context_reason_code"}:
            fatal.append(f"{eid}: invalid M output keys")
            return
        label, reason = obj.get("semantic_label"), obj.get("context_reason_code")
        if label not in SEMANTIC_LABELS:
            fatal.append(f"{eid}: invalid M semantic_label {label}")
        if label == "CONTEXT_REQUIRED" and reason not in CONTEXT_REASON_CODES:
            fatal.append(f"{eid}: invalid M context reason {reason}")
        if label != "CONTEXT_REQUIRED" and reason is not None:
            fatal.append(f"{eid}: M context reason must be null for resolved label")
    elif stage == "D1_CONTEXT":
        if set(obj) != {"context_sufficiency", "context_reason_code"}:
            fatal.append(f"{eid}: invalid D1 output keys")
            return
        d, reason = obj.get("context_sufficiency"), obj.get("context_reason_code")
        if d not in {"SUFFICIENT", "CONTEXT_REQUIRED"}:
            fatal.append(f"{eid}: invalid D1 context_sufficiency {d}")
        if d == "CONTEXT_REQUIRED" and reason not in CONTEXT_REASON_CODES:
            fatal.append(f"{eid}: invalid D1 context reason {reason}")
        if d == "SUFFICIENT" and reason is not None:
            fatal.append(f"{eid}: D1 context reason must be null when sufficient")
    elif stage == "D2_RELATION":
        if set(obj) != {"semantic_label"}:
            fatal.append(f"{eid}: invalid D2 output keys")
            return
        if obj.get("semantic_label") not in D2_LABELS:
            fatal.append(f"{eid}: invalid D2 semantic_label {obj.get('semantic_label')}")
    else:
        fatal.append(f"{eid}: invalid stage {stage}")


def main() -> None:
    args = parse_args()
    args.results_dir.mkdir(parents=True, exist_ok=True)
    protocol_hash = verify_protocol(args.protocol)

    items_path = args.items or args.data_dir / f"p1a_semantic_support_items_v0.5.2_{args.run_tag}.jsonl"
    judgments_path = args.judgments or args.data_dir / f"p1a_semantic_support_judgments_v0.5.2_{args.run_tag}.jsonl"
    raw_path = args.raw_events or args.data_dir / f"p1a_semantic_support_raw_events_v0.5.2_{args.run_tag}.jsonl"
    meta_path = args.run_metadata or args.results_dir / f"p1a_semantic_support_run_v0.5.2_{args.run_tag}.json"

    for p in [args.candidates, args.batches, items_path, judgments_path, raw_path, meta_path]:
        if not p.is_file():
            raise FileNotFoundError(p)

    candidates = read_jsonl(args.candidates)
    batches = read_jsonl(args.batches)
    items = read_jsonl(items_path)
    judgments = read_jsonl(judgments_path)
    events = read_jsonl(raw_path)
    meta = json.loads(meta_path.read_text(encoding="utf-8"))

    candidate_by_id = {str(c.get("candidate_id")): c for c in candidates}
    passage_by_id, by_source = build_source_index(batches)
    item_by_id = {str(i.get("item_id")): i for i in items}
    event_by_id = {str(e.get("event_id")): e for e in events}

    fatal: list[str] = []
    warnings: list[str] = []
    review: list[str] = []

    # Run-level reproducibility checks.
    if meta.get("protocol_version") != PROTOCOL_VERSION:
        fatal.append("run metadata: wrong protocol_version")
    if meta.get("protocol_sha256") != protocol_hash:
        fatal.append("run metadata: protocol SHA-256 mismatch")
    if meta.get("annotator_model") != ANNOTATOR_MODEL:
        fatal.append(f"run metadata: unexpected annotator_model {meta.get('annotator_model')}")
    if meta.get("annotator_revision") != ANNOTATOR_REVISION:
        fatal.append("run metadata: annotator revision differs from frozen runner")
    if meta.get("generation", {}).get("do_sample") is not False:
        fatal.append("run metadata: do_sample must be false")
    if meta.get("prompt_version") != PROMPT_VERSION:
        fatal.append("run metadata: wrong prompt_version")
    if meta.get("item_manifest_sha256") != file_sha256(items_path):
        fatal.append("run metadata: item manifest SHA-256 mismatch")
    if meta.get("input_candidates_sha256") != file_sha256(args.candidates):
        fatal.append("run metadata: candidate input SHA-256 mismatch")
    if meta.get("input_batches_sha256") != file_sha256(args.batches):
        fatal.append("run metadata: batch input SHA-256 mismatch")

    # Frozen item/theme/source integrity.
    seen_items: set[str] = set()
    for item in items:
        iid = str(item.get("item_id", ""))
        cid = str(item.get("candidate_id", ""))
        pid = str(item.get("target_passage_id", ""))
        if not iid or iid in seen_items:
            fatal.append(f"item manifest: missing/duplicate item_id {iid}")
        seen_items.add(iid)
        c = candidate_by_id.get(cid)
        p = passage_by_id.get(pid)
        if c is None:
            fatal.append(f"{iid}: unknown candidate {cid}")
            continue
        if p is None:
            fatal.append(f"{iid}: unknown target passage {pid}")
            continue
        if item.get("candidate_theme_label") != c.get("candidate_theme_label"):
            fatal.append(f"{iid}: frozen candidate_theme_label changed")
        if item.get("candidate_definition") != c.get("candidate_definition"):
            fatal.append(f"{iid}: frozen candidate_definition changed")
        if item.get("source_id") != p.get("source_id"):
            fatal.append(f"{iid}: item source_id does not match canonical passage source")
        canonical_hash = str(p.get("text_sha256") or sha256_text(str(p.get("text", ""))))
        if item.get("target_text_sha256") != canonical_hash:
            fatal.append(f"{iid}: target source-text SHA-256 mismatch")

    # Optionally load tokenizer to independently recompute source-context cap and exact packet selection.
    tokenizer = None
    if not args.skip_token_recompute:
        try:
            from transformers import AutoTokenizer
            tokenizer = AutoTokenizer.from_pretrained(
                ANNOTATOR_MODEL, revision=ANNOTATOR_REVISION,
                use_fast=True, trust_remote_code=False,
            )
        except Exception as e:
            fatal.append(f"could not load frozen tokenizer for independent token/context validation: {type(e).__name__}: {e}")

    # Raw-event checks: sanitized inputs, exact source text, context radius/cap.
    seen_events: set[str] = set()
    for e in events:
        eid = str(e.get("event_id", ""))
        if not eid or eid in seen_events:
            fatal.append(f"raw events: missing/duplicate event_id {eid}")
        seen_events.add(eid)
        validate_event_schema(e, fatal)
        validate_parsed_output(e, fatal)

        iid = str(e.get("item_id", ""))
        item = item_by_id.get(iid)
        if item is None:
            fatal.append(f"{eid}: event references unknown item {iid}")
            continue
        for k in ["candidate_id", "source_id", "work", "target_passage_id"]:
            if e.get(k) != item.get(k):
                fatal.append(f"{eid}: event {k} differs from item manifest")

        payload = e.get("sanitized_input")
        if not isinstance(payload, dict):
            continue
        for k in ["candidate_id", "source_id", "work", "candidate_theme_label", "candidate_definition", "target_passage_id", "context_level"]:
            if payload.get(k) != (item.get(k) if k != "context_level" else e.get("context_level")):
                fatal.append(f"{eid}: sanitized payload {k} mismatch")

        shown_ids: list[str] = []
        passages = payload.get("passages", [])
        if isinstance(passages, list):
            for sp in passages:
                if not isinstance(sp, dict):
                    continue
                pid = str(sp.get("passage_id", ""))
                shown_ids.append(pid)
                cp = passage_by_id.get(pid)
                if cp is None:
                    fatal.append(f"{eid}: shown passage not canonical: {pid}")
                    continue
                if cp.get("source_id") != item.get("source_id"):
                    fatal.append(f"{eid}: cross-source context is prohibited: {pid}")
                if sp.get("text") != cp.get("text"):
                    fatal.append(f"{eid}: source text modified for {pid}")
            if shown_ids != e.get("shown_passage_ids"):
                fatal.append(f"{eid}: shown_passage_ids do not match sanitized payload")

        level = str(e.get("context_level"))
        if level in CONTEXT_LEVELS:
            allowed = allowed_neighbor_ids(item, by_source, level)
            if any(pid not in allowed for pid in shown_ids):
                fatal.append(f"{eid}: context contains passage outside frozen {level} neighborhood")
            if item["target_passage_id"] not in shown_ids:
                fatal.append(f"{eid}: target passage missing from context packet")
            # Source order must be canonical.
            canonical_order = [pid for pid in allowed if pid in shown_ids]
            if shown_ids != canonical_order:
                fatal.append(f"{eid}: context packet not in canonical source order")

            if tokenizer is not None:
                expected_ids, expected_tokens = exact_expected_packet_ids(tokenizer, item, by_source, level)
                if shown_ids != expected_ids:
                    fatal.append(f"{eid}: shown passage IDs differ from deterministic frozen packet; expected {expected_ids}, got {shown_ids}")
                if e.get("source_context_token_count") != expected_tokens:
                    fatal.append(f"{eid}: source-context token count mismatch; expected {expected_tokens}, got {e.get('source_context_token_count')}")
            elif e.get("source_context_token_count", 0) > MAX_SOURCE_CONTEXT_TOKENS:
                fatal.append(f"{eid}: stored source-context token count exceeds cap")

    # Judgment coverage and event-sequence validation.
    judgments_by_item_condition: dict[tuple[str, str], dict[str, Any]] = {}
    for j in judgments:
        iid = str(j.get("item_id", ""))
        cond = str(j.get("condition", ""))
        key = (iid, cond)
        if key in judgments_by_item_condition:
            fatal.append(f"duplicate judgment for {iid} condition {cond}")
            continue
        judgments_by_item_condition[key] = j
        item = item_by_id.get(iid)
        if item is None:
            fatal.append(f"judgment references unknown item {iid}")
            continue
        if j.get("protocol_version") != PROTOCOL_VERSION:
            fatal.append(f"{iid}/{cond}: wrong judgment protocol_version")
        for k in ["candidate_id", "source_id", "work", "candidate_theme_label", "candidate_definition", "target_passage_id", "target_text_sha256"]:
            if j.get(k) != item.get(k):
                fatal.append(f"{iid}/{cond}: judgment changed frozen item field {k}")

        event_ids = j.get("event_ids")
        if not isinstance(event_ids, list) or not event_ids:
            fatal.append(f"{iid}/{cond}: judgment missing event_ids")
            continue
        evs = []
        for eid in event_ids:
            e = event_by_id.get(str(eid))
            if e is None:
                fatal.append(f"{iid}/{cond}: missing raw event {eid}")
            else:
                evs.append(e)
        if len(evs) != len(event_ids):
            continue
        if any(e.get("item_id") != iid or e.get("condition") != cond for e in evs):
            fatal.append(f"{iid}/{cond}: event provenance mismatch")
        if j.get("call_count") != len(evs):
            fatal.append(f"{iid}/{cond}: call_count does not match event count")

        levels_visited = j.get("context_levels_visited")
        unique_event_levels = []
        for e in evs:
            lvl = e.get("context_level")
            if not unique_event_levels or unique_event_levels[-1] != lvl:
                unique_event_levels.append(lvl)
        if levels_visited != unique_event_levels:
            fatal.append(f"{iid}/{cond}: context_levels_visited mismatch")
        expected_prefix = CONTEXT_LEVELS[:len(unique_event_levels)]
        if unique_event_levels != expected_prefix:
            fatal.append(f"{iid}/{cond}: context levels skipped/reordered: {unique_event_levels}")

        workflow = j.get("workflow_status")
        final_label = j.get("final_label")
        if workflow not in {"RESOLVED", "HUMAN_CONTEXT_REVIEW", "MODEL_OUTPUT_INVALID"}:
            fatal.append(f"{iid}/{cond}: invalid workflow_status {workflow}")
        if workflow == "RESOLVED" and final_label not in D2_LABELS:
            fatal.append(f"{iid}/{cond}: RESOLVED judgment has invalid final_label {final_label}")
        if workflow == "HUMAN_CONTEXT_REVIEW" and final_label != "CONTEXT_REQUIRED":
            fatal.append(f"{iid}/{cond}: human-context review must end CONTEXT_REQUIRED")
        if workflow == "MODEL_OUTPUT_INVALID" and final_label is not None:
            fatal.append(f"{iid}/{cond}: invalid model output must not have semantic final_label")
        if evs and j.get("final_context_level") != evs[-1].get("context_level"):
            fatal.append(f"{iid}/{cond}: final_context_level differs from final event")
        if evs and j.get("shown_passage_ids_final") != evs[-1].get("shown_passage_ids"):
            fatal.append(f"{iid}/{cond}: final shown passage IDs differ from final event")

        if cond == "M":
            if any(e.get("stage") != "M_SEMANTIC" for e in evs):
                fatal.append(f"{iid}/M: non-M stage present")
            for idx, e in enumerate(evs):
                if not e.get("parse_ok") or e.get("structural_issues") or e.get("hit_generation_limit"):
                    if idx != len(evs)-1 or workflow != "MODEL_OUTPUT_INVALID":
                        fatal.append(f"{iid}/M: invalid event must terminate judgment")
                    break
                label = e.get("parsed_output", {}).get("semantic_label")
                if label == "CONTEXT_REQUIRED":
                    if e.get("context_level") != "C2" and idx == len(evs)-1:
                        fatal.append(f"{iid}/M: CONTEXT_REQUIRED before C2 must escalate")
                else:
                    if idx != len(evs)-1:
                        fatal.append(f"{iid}/M: resolved label must terminate escalation")
                    if final_label != label:
                        fatal.append(f"{iid}/M: final_label does not match resolved event")
            if workflow == "HUMAN_CONTEXT_REVIEW":
                last = evs[-1].get("parsed_output", {})
                if evs[-1].get("context_level") != "C2" or last.get("semantic_label") != "CONTEXT_REQUIRED":
                    fatal.append(f"{iid}/M: invalid HUMAN_CONTEXT_REVIEW terminal state")

        elif cond == "D":
            # D sequence must be D1(C0)[,D1(C1)][,D1(C2)] then optionally D2 at the first sufficient level.
            d2_indices = [i for i,e in enumerate(evs) if e.get("stage") == "D2_RELATION"]
            if len(d2_indices) > 1:
                fatal.append(f"{iid}/D: more than one D2 event")
            for idx, e in enumerate(evs):
                stage = e.get("stage")
                if stage not in {"D1_CONTEXT", "D2_RELATION"}:
                    fatal.append(f"{iid}/D: invalid stage {stage}")
                if not e.get("parse_ok") or e.get("structural_issues") or e.get("hit_generation_limit"):
                    if idx != len(evs)-1 or workflow != "MODEL_OUTPUT_INVALID":
                        fatal.append(f"{iid}/D: invalid event must terminate judgment")
                    break
                if stage == "D1_CONTEXT":
                    decision = e.get("parsed_output", {}).get("context_sufficiency")
                    if decision == "SUFFICIENT":
                        if idx + 1 >= len(evs) or evs[idx+1].get("stage") != "D2_RELATION" or evs[idx+1].get("context_level") != e.get("context_level"):
                            fatal.append(f"{iid}/D: SUFFICIENT D1 must be followed immediately by same-level D2")
                    elif decision == "CONTEXT_REQUIRED":
                        if e.get("context_level") == "C2":
                            if idx != len(evs)-1 or workflow != "HUMAN_CONTEXT_REVIEW":
                                fatal.append(f"{iid}/D: C2 CONTEXT_REQUIRED must terminate in human review")
                        else:
                            if idx == len(evs)-1:
                                fatal.append(f"{iid}/D: pre-C2 CONTEXT_REQUIRED must escalate")
                elif stage == "D2_RELATION":
                    if idx != len(evs)-1:
                        fatal.append(f"{iid}/D: D2 must be terminal")
                    label = e.get("parsed_output", {}).get("semantic_label")
                    if final_label != label:
                        fatal.append(f"{iid}/D: final_label does not match D2 label")
            if workflow == "RESOLVED" and not d2_indices:
                fatal.append(f"{iid}/D: resolved judgment missing D2")
        else:
            fatal.append(f"{iid}: invalid judgment condition {cond}")

    required_conditions = {args.require_conditions} if args.require_conditions in {"M", "D"} else {"M", "D"}
    for iid in item_by_id:
        present = {cond for (item_id, cond) in judgments_by_item_condition if item_id == iid}
        missing = sorted(required_conditions - present)
        extra = sorted(present - {"M", "D"})
        if missing:
            fatal.append(f"{iid}: missing required condition judgments {missing}")
        if extra:
            fatal.append(f"{iid}: unexpected condition judgments {extra}")

    # Audit observability: unresolved/context cases are not structural failures.
    for j in judgments:
        if j.get("workflow_status") == "HUMAN_CONTEXT_REVIEW":
            review.append(f"{j.get('item_id')}/{j.get('condition')}: unresolved after C2; requires human context review")
        if j.get("workflow_status") == "MODEL_OUTPUT_INVALID":
            # Already fatal; retain a human-readable review line too.
            review.append(f"{j.get('item_id')}/{j.get('condition')}: model output invalid")

    # M/D disagreement is expected experimental evidence, not a validation error.
    if required_conditions == {"M", "D"}:
        for iid in item_by_id:
            m = judgments_by_item_condition.get((iid, "M"))
            d = judgments_by_item_condition.get((iid, "D"))
            if m and d and m.get("final_label") and d.get("final_label") and m.get("final_label") != d.get("final_label"):
                warnings.append(
                    f"{iid}: M/D disagreement ({m.get('final_label')} vs {d.get('final_label')}); retain for blinded human evaluation"
                )
            if m and d and m.get("final_context_level") != d.get("final_context_level"):
                warnings.append(
                    f"{iid}: M/D context-level difference ({m.get('final_context_level')} vs {d.get('final_context_level')}); retain for analysis"
                )

    fatal = dedupe(fatal)
    warnings = dedupe(warnings)
    review = dedupe(review)
    status = "PASS_WITH_WARNINGS" if not fatal and warnings else ("PASS" if not fatal else "FAIL")

    result = {
        "validation_version": "P1A_evidence_v0.5.2_validator_v0.1",
        "protocol_version": PROTOCOL_VERSION,
        "protocol_sha256": protocol_hash,
        "run_tag": args.run_tag,
        "status": status,
        "items_checked": len(items),
        "judgments_checked": len(judgments),
        "raw_events_checked": len(events),
        "required_conditions": sorted(required_conditions),
        "token_counts_recomputed": tokenizer is not None,
        "fatal_issue_count": len(fatal),
        "warning_count": len(warnings),
        "review_issue_count": len(review),
        "fatal_issues": fatal,
        "warnings": warnings,
        "review_issues": review,
        "semantic_boundary": (
            "This validator checks protocol/structure/provenance only. It does not certify philosophical correctness or human agreement."
        ),
        "progression_rule": (
            "Proceed to human semantic calibration iff fatal_issue_count == 0. "
            "M/D disagreements are experimental observations, not structural failures."
        ),
    }

    json_path = args.results_dir / f"p1a_semantic_support_validation_v0.5.2_{args.run_tag}.json"
    md_path = args.results_dir / f"p1a_semantic_support_validation_v0.5.2_{args.run_tag}.md"
    json_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    md = [
        "# P1A Evidence v0.5.2 Semantic-Support Validation",
        "",
        f"- Status: **{status}**",
        f"- Protocol: `{PROTOCOL_VERSION}`",
        f"- Protocol SHA-256: `{protocol_hash}`",
        f"- Items checked: **{len(items)}**",
        f"- Judgments checked: **{len(judgments)}**",
        f"- Raw model events checked: **{len(events)}**",
        f"- Token counts independently recomputed: **{tokenizer is not None}**",
        f"- Fatal issues: **{len(fatal)}**",
        f"- Warnings: **{len(warnings)}**",
        f"- Human-review notices: **{len(review)}**",
        "",
        "This validator checks frozen-contract compliance, source integrity, blinding, context rules, and M/D sequencing. It does **not** semantically approve any label.",
        "",
        "## Fatal issues",
    ]
    md += [f"- {x}" for x in fatal] or ["- None."]
    md += ["", "## Warnings / experimental observations"]
    md += [f"- {x}" for x in warnings] or ["- None."]
    md += ["", "## Human-review notices"]
    md += [f"- {x}" for x in review] or ["- None."]
    md += [
        "", "## Progression rule", "",
        "Proceed to human semantic calibration only when fatal issues are zero. M/D disagreement is retained as experimental evidence and must not be auto-resolved by this validator.",
    ]
    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"Status: {status}")
    print(f"Items: {len(items)}")
    print(f"Judgments: {len(judgments)}")
    print(f"Raw events: {len(events)}")
    print(f"Fatal issues: {len(fatal)}")
    print(f"Warnings: {len(warnings)}")
    print(f"Human-review notices: {len(review)}")
    print(f"JSON: {json_path}")
    print(f"MD: {md_path}")
    if fatal:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
