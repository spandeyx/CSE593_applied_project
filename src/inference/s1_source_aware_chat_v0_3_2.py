#!/usr/bin/env python3
"""S1 final gate v0.3.2: evidence-indexed bounded final response retry.

Preserves S0/S1 model, corpus, index, retrieval, decoding, original source-aware
CLI and original exact-quotation validator. A failed non-exact quotation may
trigger ONE fresh generation using a constrained paraphrase-only user addendum.
All attempts, including failed raw answers, are preserved. No generated text is
automatically normalized, silently repaired, or treated as philosophically verified.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "retrieval"))
import s1_cli_v0_2 as v02
import s1_source_aware_bm25_v0_1 as aware
sys.path.insert(0, str(HERE.parent / "corpus_structure"))
import s1_crito_canonical_expansion_v0_1 as expansion

s0 = v02.s0
v01 = v02.v01
bm25 = v02.bm25
ranker = v02.ranker
VERSION = "S1_SOURCE_AWARE_FINAL_GATE_CHAT_V0_3_2"
SCHEMA_COMPAT_VERSION = "S1_SOURCE_AWARE_CHAT_V0_1"
ORIGINAL_CHAT_SHA256 = "c939eb6e3aca53dc4fd747c53cbccd1e2b838ab93f25fc949e1aff384ef5b6e2"
PREVIOUS_CHAT_SHA256 = "12b0c259f685f64e2092b7951461a0c50cc6e4275ee9e61affb65786ec78b1d4"
ORIGINAL_QUOTE_RETRY_SHA256 = "25399cc49006d81d19e30ed6a493fa0312900f132d4ec95671ba38b6a65eb010"
PREVIOUS_GATE_V03_SHA256 = "a0797b5f5596290d8ff08f61d9849576a08573123238289aa61b0f4f2c0aeb85"
PREVIOUS_GATE_V031_SHA256 = "115c989a7f6a48eaeeb5a50ee81224de34d83487cafcd76752fc572a6ea74d7a"
import s1_quote_retry_v0_2 as quote_retry
import s1_response_quality_v0_3 as quality
import s1_quality_retry_v0_3_2 as quality_retry
RETRIEVER_MODE = aware.MODE
ALIAS_REL = "configs/s1/s1_source_aware_aliases_v0_1.json"
RESULTS_REL = "results/s1/source_aware_phase1_v0_3_2"
# These exact dependency bytes are the files inspected in the source-review ZIP.
PINNED_DEPENDENCIES = {
    "configs/s1/s1_config_v0_2.json": "e04020bbdf3effdd354cc30cede9671d2992762edd5aad55753b8169f77fb661",
    "src/inference/s1_cli_v0_2.py": "e97de6af3356e29e5ce0e3379a48033506d089d6ec3d80ce08635dcdf0ac130e",
    "src/retrieval/s1_bm25_reranker_v0_2.py": "89d070c12ac0f6e3a00be315c275ffea5ffcbe620b249a8a8ec362a3d4181c10",
}


def utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def checked_context(repo: Path):
    """Fail closed if any audited dependency or S0/S1 baseline has drifted."""
    if s0.file_hash(repo / "src/inference/s1_source_aware_chat_v0_3.py") != PREVIOUS_GATE_V03_SHA256:
        raise ValueError("Prior v0.3 final-gate runtime drift; preserving failed-run baseline")
    if s0.file_hash(repo / "src/inference/s1_source_aware_chat_v0_3_1.py") != PREVIOUS_GATE_V031_SHA256:
        raise ValueError("Prior v0.3.1 final gate changed; refusing v0.3.2 integration")
    # Freeze the original source-aware implementation in addition to its S0/S1 dependencies.
    original_cli = repo / "src/inference/s1_source_aware_chat_v0_1.py"
    if s0.file_hash(original_cli) != ORIGINAL_CHAT_SHA256:
        raise ValueError("Original source-aware S1 v0.1 bytes changed; refusing final-gate adapter")
    for rel, expected in PINNED_DEPENDENCIES.items():
        actual = s0.file_hash(repo / rel)
        if actual != expected:
            raise ValueError(f"Audited source pin mismatch: {rel} ({actual})")
    if s0.file_hash(repo / "src/inference/s1_quote_retry_v0_2.py") != ORIGINAL_QUOTE_RETRY_SHA256:
        raise ValueError("S1 v0.2 frozen quotation-retry source drift")
    prev = repo / "src/inference/s1_source_aware_chat_v0_2.py"
    if s0.file_hash(prev) != PREVIOUS_CHAT_SHA256:
        raise ValueError("S1 v0.2 runtime drift: refusing quality guard")
    # v0.2 already verifies frozen S0 and original S1 v0.1 hashes and settings.
    cfg, prompt, pins = v02.load_context(repo)
    if (cfg.get("candidate_k"), cfg.get("top_k"), cfg.get("tradition")) != (20, 4, "PLATO"):
        raise ValueError("Unexpected candidate pool, generator top-k or tradition")
    if cfg.get("do_sample") is not False or cfg.get("use_sft") is not False or cfg.get("use_dapt") is not False:
        raise ValueError("Only pinned no-SFT/no-DAPT greedy generation is authorized")
    pins = dict(pins)
    pins.update({"source_aware_chat_cli_sha256": s0.file_hash(Path(__file__)),
                 "source_aware_original_cli_sha256": ORIGINAL_CHAT_SHA256,
                 "quote_retry_code_sha256": s0.file_hash(Path(quote_retry.__file__)),
                 "quality_guard_code_sha256": s0.file_hash(Path(quality.__file__)),
                 "quality_retry_code_sha256": s0.file_hash(Path(quality_retry.__file__)),
                 "v03_runtime_sha256": PREVIOUS_GATE_V03_SHA256,
                 "v031_runtime_sha256": PREVIOUS_GATE_V031_SHA256,
                 "previous_runtime_sha256": PREVIOUS_CHAT_SHA256,
                 "expanded_runtime_mode": RETRIEVER_MODE,
                 "quote_retry_policy": quote_retry.VERSION})
    # This is an effective *runtime record*, not a modification of the pinned v0.2 config.
    effective = {k: v for k, v in cfg.items() if not k.startswith("reranker_")}
    effective["base_s1_v02_experiment_id"] = cfg.get("experiment_id")
    effective["experiment_id"] = "s1_source_aware_phase1_v0_1"
    effective["retriever"] = RETRIEVER_MODE
    effective["reranker_enabled"] = False
    effective["retrieval_selection"] = "20-candidate source-aware BM25, balanced comparisons, 4 citable excerpts; no cross-encoder"
    effective["derived_prompt_version"] = "s1_cli_v0_2 EVIDENCE_POLICY_ADDENDUM, unchanged"
    effective["base_s1_v02_config_sha256"] = PINNED_DEPENDENCIES["configs/s1/s1_config_v0_2.json"]
    effective["corpus_expansion_version"] = expansion.VERSION
    effective["corpus_expansion_canonical_path"] = expansion.NEW_REL
    effective["source_registry"] = "derived from original index metadata; optional empty reviewed aliases"
    return cfg, prompt, pins, effective


def load_registry(repo: Path, index: dict):
    alias_path = repo / ALIAS_REL
    aliases = json.loads(alias_path.read_text(encoding="utf-8"))
    return aware.source_registry(index, aliases)


def retrieve(index: dict, question: str, history: list[dict], cfg: dict, registry: dict):
    previous = next((m["content"] for m in reversed(history) if m.get("role") == "user"), None)
    legacy_query = v02.question_query(question, history)
    result = aware.retrieve(index, question, registry, candidate_k=cfg["candidate_k"],
        top_k=cfg["top_k"], tradition=cfg["tradition"],
        max_excerpt_chars=cfg["max_excerpt_chars"], previous_user_question=previous,
        legacy_query=legacy_query)
    by_id = {d["passage_id"]: d for d in index["documents"]}
    for h in result["selected"]:
        d = by_id.get(h["passage_id"])
        if not d or h["excerpt"] != d["text"][h["start_char"]:h["end_char"]] or h["text_sha256"] != d["text_sha256"]:
            raise ValueError("Citable source provenance mismatch: " + h["passage_id"])
    return result


def payload_with_optional_context(question: str, result: dict, context_in_prompt: bool) -> str:
    payload = v02.ref_payload(question, result["selected"])
    if not context_in_prompt or not result["context_neighbors"]:
        return payload
    # Deliberately non-citable. Mechanically permitted [E#] citations still refer
    # ONLY to the four selected hits, never these neighboring paragraphs.
    context = ["NON-CITABLE NEIGHBORING PASSAGES FOR DISCOURSE CONTEXT ONLY:",
        "Do not quote or cite any of this context as evidence. Use ONLY the numbered E excerpts above for source claims."]
    for n in result["context_neighbors"]:
        context.append(f"work={n['work']}; source_passage_id={n['passage_id']}; "
                       f"speaker_metadata={n['speaker']}; non_citable_text={n['excerpt']}")
    return payload + "\n\n" + "\n".join(context)

def checked_expanded_index(repo: Path, idx_path: Path):
    expected = (repo / expansion.INDEX_REL).resolve()
    if idx_path.resolve() != expected:
        raise ValueError(f"Only the verified Crito-expanded index is accepted: {expected}")
    return expansion.load_versioned_index(repo)


def preflight(repo: Path):
    cfg, prompt, pins, effective = checked_context(repo)
    idx = checked_expanded_index(repo, repo / expansion.INDEX_REL)
    registry = load_registry(repo, idx)
    if idx["passage_count"] != 3566 or registry["source_count"] < 2:
        raise ValueError("Expanded source registry unexpectedly incomplete")
    print("S1 SOURCE-AWARE PHASE 1 PREFLIGHT: PASS — no Qwen or MiniLM loaded")
    print("Expanded source fingerprint:", idx["input_file_sha256"])
    print("Expanded index passages:", idx["passage_count"])
    print("Runtime scope mode:", RETRIEVER_MODE)
    print("Unscoped legacy mode:", aware.LEGACY_MODE)
    print("Registry sources:", registry["source_count"])
    print("Registry SHA256:", registry["registry_sha256"])
    print("Candidate pool:", cfg["candidate_k"], "selected evidence:", cfg["top_k"])
    print("Model:", cfg["model_id"], cfg["model_revision"])
    print("Prompt SHA256:", hashlib.sha256(prompt.encode()).hexdigest())
    print("Reranker initialization: NONE")
    print("Final-gate runtime:", VERSION)
    print("Original S1 v0.1 source-aware code SHA:", ORIGINAL_CHAT_SHA256)
    print("Mechanical citation validator: original s1_cli_v0_1.validate_generated, unchanged")
    print("Bounded quote retry:", quote_retry.VERSION, "(non-exact quotations only)")
    print("Bounded quality retry:", quality.VERSION, "(risk screen; NOT semantic certification)")


def search(repo: Path, idx_path: Path, query: str, out_file: Path | None = None):
    cfg, _, pins, effective = checked_context(repo)
    index = checked_expanded_index(repo, idx_path)
    registry = load_registry(repo, index)
    result = retrieve(index, query, [], cfg, registry)
    output = {"status": "PASS_PHASE1_RETRIEVAL" if result["evidence_complete"] else "REVIEW_PHASE1_RETRIEVAL",
        "version": VERSION, "user_question": query,
        "source_interpretation": result["interpretation"],
        "retriever_mode": result["mode"], "diagnostics": result["diagnostics"],
        "selected_top4": result["selected"], "context_neighbors_non_citable": result["context_neighbors"],
        "evidence_complete": result["evidence_complete"],
        "source_registry": registry, "index_sha256": s0.file_hash(idx_path),
        "expanded_source_sha256": index["input_file_sha256"], "pins": pins}
    if out_file:
        out_file.parent.mkdir(parents=True, exist_ok=True)
        with out_file.open("x", encoding="utf-8") as fh:
            json.dump(output, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        print("REPORT:", out_file)
    print(json.dumps(output, ensure_ascii=False, indent=2))

def chat(repo: Path, idx_path: Path, out_dir: Path, max_turns: int | None, context_in_prompt: bool = False):
    cfg, derived_prompt, pins, effective_cfg = checked_context(repo)
    index = checked_expanded_index(repo, idx_path)
    registry = load_registry(repo, index)
    # No import, construction, or invocation of CrossEncoderScorer here.
    torch, transformers_version, tokenizer, model = s0.load_model()
    torch.manual_seed(cfg["seed"])
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / ("s1_source_aware_session_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                      + "_" + uuid.uuid4().hex[:8] + ".jsonl")
    history: list[dict] = []
    turns = 0
    with path.open("x", encoding="utf-8") as fh:
        s0.jsonl_write(fh, {"event": "s1_session_start",
                            "schema_version": SCHEMA_COMPAT_VERSION,
                            "runtime_version": VERSION,
                            "generation_retry_policy": quote_retry.VERSION,
                            "response_quality_guard": quality.VERSION,
                            "quality_retry_directive": quality_retry.VERSION,
                            "max_generation_attempts_per_turn": 3,
                            "time_utc": utc(), "model_id": cfg["model_id"],
                            "model_revision": cfg["model_revision"],
                            "transformers_version": transformers_version,
                            "torch_version": torch.__version__,
                            "cuda_device_name": torch.cuda.get_device_name(0),
                            "configuration": dict(effective_cfg, context_in_prompt=context_in_prompt),
                            "source_registry_sha256": registry["registry_sha256"],
                            "hashes": pins, "canonical_input_sha256": index["input_file_sha256"],
                            "canonical_index_sha256": s0.file_hash(idx_path),
                            "corpus_expansion_version": expansion.VERSION,
                            "limitations": "Development-only; passing rule-based risk checks does not certify philosophical entailment or dramatic stance; requires manual claim audit; no verified Stephanus mapping"})
        fh.flush()
        print(f"S1 source-aware BM25 (20 candidate -> 4), NO MiniLM; final gate v0.3.2: {path}", flush=True)
        print("/exit, /reset, /help", flush=True)
        try:
            while True:
                try:
                    question = input("\nYou > ").strip()
                except EOFError:
                    break
                if not question:
                    continue
                if question.lower() in ("/exit", "/quit"):
                    break
                if question.lower() == "/help":
                    print("/exit, /reset, /help")
                    continue
                if question.lower() == "/reset":
                    history.clear()
                    s0.jsonl_write(fh, {"event": "reset", "time_utc": utc()})
                    fh.flush()
                    print("History cleared")
                    continue
                retrieved = retrieve(index, question, history, cfg, registry)
                hits = retrieved["selected"]
                pool = retrieved["candidate_pool"]
                turns += 1
                record = {"event": "turn", "turn_index": turns, "time_utc": utc(),
                          "user": question, "retriever": retrieved["mode"],
                          "retrieval_query": retrieved["diagnostics"]["semantic_query"],
                          "source_interpretation": retrieved["interpretation"],
                          "source_registry_sha256": registry["registry_sha256"],
                          "retrieval_previous_user_question": next((m["content"] for m in reversed(history) if m.get("role") == "user"), None),
                          "retrieval_legacy_query": v02.question_query(question, history),
                          "retrieval_diagnostics": retrieved["diagnostics"],
                          "retrieved_passages": hits,
                          "bm25_candidate_pool_passage_ids": [x["passage_id"] for x in pool],
                          "bm25_pool_top4_passage_ids": [x["passage_id"] for x in hits],
                          "context_neighbors_non_citable": retrieved["context_neighbors"],
                          "context_in_prompt": context_in_prompt,
                          "retrieval_latency_seconds": retrieved["diagnostics"]["elapsed_seconds"],
                          "crossencoder_called": False}
                if not retrieved["evidence_complete"]:
                    if retrieved["interpretation"]["needs_clarification"]:
                        response = ("The named source is ambiguous in our indexed collection. "
                                    "Please specify the dialogue or author; I won't choose silently.")
                    elif retrieved["diagnostics"]["missing_requested_source_ids"]:
                        response = ("I could not retrieve cited evidence from every requested work. "
                                    "I won't invent a comparison; please narrow or rephrase the question.")
                    else:
                        response = ("I couldn't retrieve a verified Platonic passage for that question. "
                                    "I won't invent a quotation or citation. Could you narrow the inquiry?")
                    record.update({"retrieval_status": "NO_MATCH", "accepted_answer": response,
                                   "citation_status": "NO_EVIDENCE_OR_INCOMPLETE_SOURCE"})
                    print("\nSocrates >", response, flush=True)
                    history.extend([{"role": "user", "content": question},
                                    {"role": "assistant", "content": response}])
                else:
                    payload = payload_with_optional_context(question, retrieved, context_in_prompt)
                    def generate_checked(user_payload: str, reason: str) -> dict:
                        prompt, messages, n_input, dropped = s0.prepare_prompt(
                            tokenizer, derived_prompt, history, user_payload, cfg["max_input_tokens"])
                        inputs = tokenizer(prompt, return_tensors="pt", add_special_tokens=False)
                        inputs = {k: v.to(model.device) for k, v in inputs.items()}
                        tic = time.monotonic()
                        with torch.inference_mode():
                            out = model.generate(**inputs, do_sample=False,
                                                 max_new_tokens=cfg["max_new_tokens"],
                                                 use_cache=True,
                                                 pad_token_id=tokenizer.eos_token_id)
                        new = out[0][inputs["input_ids"].shape[1]:]
                        raw = tokenizer.decode(new, skip_special_tokens=True).strip()
                        ok, refs, status = v01.validate_generated(raw, hits)
                        risk_flags = quality.inspect(raw, hits, len(new) >= cfg["max_new_tokens"]) if ok else []
                        safe = bool(ok) and not risk_flags
                        return {"raw_model_answer": raw, "accepted": safe,
                                "citation_accepted": bool(ok),
                                "quality_accepted": not risk_flags if ok else False,
                                "quality_risk_flags": risk_flags,
                                "quality_gate_status": ("PASS_RISK_SCREEN_HUMAN_REVIEW_REQUIRED" if safe else "BLOCKED"),
                                "retry_reason": reason,
                                "verified_citation_indices": refs if ok else [],
                                "citation_validation": status,
                                "input_tokens": n_input, "generated_tokens": len(new),
                                "generation_reached_limit": len(new) >= cfg["max_new_tokens"],
                                "latency_seconds": round(time.monotonic()-tic, 3),
                                "actual_model_prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                                "dropped_oldest_pairs": dropped, "messages": messages}

                    first = generate_checked(payload, "ORIGINAL")  # original generation unchanged
                    attempts = [first]
                    used_quote_retry = False
                    if quote_retry.should_retry(first["citation_validation"], first["citation_accepted"]):
                        attempts.append(generate_checked(quote_retry.repair_payload(payload), "NONEXACT_QUOTE"))
                        used_quote_retry = True
                    # Exactly one risk-targeted quality retry, ONLY when mechanical
                    # citation validation already passed but a detected safety risk remains.
                    current = attempts[-1]
                    if (current["citation_accepted"] and current["quality_risk_flags"] and
                            len(attempts) < 3):
                        attempts.append(generate_checked(
                            quality_retry.revision_payload(payload, current["quality_risk_flags"], used_quote_retry, hits),
                            "QUALITY_RISK"))
                    selected = attempts[-1]
                    raw = selected["raw_model_answer"]
                    ok = selected["accepted"]
                    refs = selected["verified_citation_indices"]
                    status = selected["citation_validation"]
                    messages = selected["messages"]
                    display = v01.cited_display(raw, hits, refs) if ok else (
                        "I couldn't verify a safely cited answer from these excerpts. "
                        "Please ask a narrower question or inspect the retrieved passages; "
                        "no unverified citation will be displayed.")
                    print("\nSocrates >", display, flush=True)
                    kept = messages[1:-1]
                    retained = []
                    for i in range(0, len(kept), 2):
                        old_user = kept[i]["content"]
                        old_assistant = kept[i+1]["content"]
                        if old_user.startswith("USER QUESTION (ordinary dialogue input):\n"):
                            old_user = old_user.split("\n\nCANONICAL EVIDENCE", 1)[0].split("\n", 1)[1]
                        retained.extend([{"role": "user", "content": old_user},
                                         {"role": "assistant", "content": old_assistant}])
                    history = retained + [{"role": "user", "content": question},
                                          {"role": "assistant", "content": raw if ok else display}]
                    record.update({"retrieval_status": "MATCH", "raw_model_answer": raw,
                                   "quality_guard_version": quality.VERSION,
                                   "quality_retry_directive": quality_retry.VERSION,
                                   "quality_gate_status": selected["quality_gate_status"],
                                   "quality_risk_flags": selected["quality_risk_flags"],
                                   "quote_retry_count": int(used_quote_retry),
                                   "quality_retry_count": int(any(a["retry_reason"] == "QUALITY_RISK" for a in attempts)),
                                   "accepted_answer": raw if ok else None,
                                   "displayed_answer": display,
                                   "citation_validation": status,
                                   "verified_citation_indices": refs if ok else [],
                                   "input_tokens": selected["input_tokens"],
                                   "generated_tokens": selected["generated_tokens"],
                                   "generation_reached_limit": selected["generation_reached_limit"],
                                   "latency_seconds": round(sum(t["latency_seconds"] for t in attempts), 3),
                                   "actual_model_prompt_sha256": selected["actual_model_prompt_sha256"],
                                   "dropped_oldest_pairs": selected["dropped_oldest_pairs"],
                                   "generation_attempts": [
                                       {k: v for k,v in a.items() if k != "messages"}
                                       for a in attempts],
                                   "quote_retry_policy": quote_retry.VERSION})
                s0.jsonl_write(fh, record)
                fh.flush()
                if max_turns and turns >= max_turns:
                    print("Reached requested max turns", flush=True)
                    break
        except KeyboardInterrupt:
            print("Session interrupted; completed records retained", flush=True)
        finally:
            s0.jsonl_write(fh, {"event": "s1_session_end", "time_utc": utc(),
                                "completed_turns": turns})
            fh.flush()
    print("Transcript saved:", path, flush=True)
    return path


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=("preflight", "search", "chat"))
    p.add_argument("--repo-root", default=".")
    p.add_argument("--index-path", default=expansion.INDEX_REL)
    p.add_argument("--results-dir", default=RESULTS_REL + "/sessions")
    p.add_argument("--out-file", help="Write search report to a new (never overwritten) file")
    p.add_argument("--context-in-prompt", action="store_true", help="Experimental: supply NON-CITABLE adjacent passage context to Qwen")
    p.add_argument("--query")
    p.add_argument("--max-turns", type=int)
    args = p.parse_args(argv)
    repo = Path(args.repo_root).expanduser().resolve()
    idx = Path(args.index_path)
    if not idx.is_absolute():
        idx = repo / idx
    out = Path(args.results_dir)
    if not out.is_absolute():
        out = repo / out
    if args.command == "search" and not args.query:
        p.error("search requires --query")
    if args.max_turns is not None and args.max_turns <= 0:
        p.error("max-turns must be a positive integer")
    try:
        if args.command == "preflight": preflight(repo)
        elif args.command == "search":
            report_path = Path(args.out_file) if args.out_file else None
            if report_path and not report_path.is_absolute(): report_path = repo / report_path
            search(repo, idx, args.query, report_path)
        else: chat(repo, idx, out, args.max_turns, context_in_prompt=args.context_in_prompt)
    except (ValueError, RuntimeError, FileNotFoundError, OSError) as exc:
        print(f"S1 SOURCE-AWARE PHASE 1 {args.command.upper()} BLOCKED: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
