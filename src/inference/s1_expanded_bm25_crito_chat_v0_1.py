#!/usr/bin/env python3
"""Crito-expanded S1 integration: BM25 20-candidate pool -> top 4 -> pinned Qwen chat.

Versioned adapter only. Does NOT alter BM25 scores, original baselines, persona, corpus,
index, decoding, validation logic, or the previously tested MiniLM reranker.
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
sys.path.insert(0, str(HERE.parent / "corpus_structure"))
import s1_crito_canonical_expansion_v0_1 as expansion

s0 = v02.s0
v01 = v02.v01
bm25 = v02.bm25
ranker = v02.ranker
VERSION = "S1_EXPANDED_BM25_CRITO_CHAT_V0_1"
RETRIEVER_MODE = "BM25_POOL20_EXPANDED_ONLY_V0_1"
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
    for rel, expected in PINNED_DEPENDENCIES.items():
        actual = s0.file_hash(repo / rel)
        if actual != expected:
            raise ValueError(f"Audited source pin mismatch: {rel} ({actual})")
    # v0.2 already verifies frozen S0 and original S1 v0.1 hashes and settings.
    cfg, prompt, pins = v02.load_context(repo)
    if (cfg.get("candidate_k"), cfg.get("top_k"), cfg.get("tradition")) != (20, 4, "PLATO"):
        raise ValueError("Unexpected candidate pool, generator top-k or tradition")
    if cfg.get("do_sample") is not False or cfg.get("use_sft") is not False or cfg.get("use_dapt") is not False:
        raise ValueError("Only pinned no-SFT/no-DAPT greedy generation is authorized")
    pins = dict(pins)
    pins.update({"expanded_chat_cli_sha256": s0.file_hash(Path(__file__)),
                 "expanded_runtime_mode": RETRIEVER_MODE})
    # This is an effective *runtime record*, not a modification of the pinned v0.2 config.
    effective = {k: v for k, v in cfg.items() if not k.startswith("reranker_")}
    effective["base_s1_v02_experiment_id"] = cfg.get("experiment_id")
    effective["experiment_id"] = "s1_expanded_bm25_crito_chat_v0_1"
    effective["retriever"] = RETRIEVER_MODE
    effective["reranker_enabled"] = False
    effective["retrieval_selection"] = "first 4 of original BM25 20-candidate pool; no cross-encoder"
    effective["derived_prompt_version"] = "s1_cli_v0_2 EVIDENCE_POLICY_ADDENDUM, unchanged"
    effective["base_s1_v02_config_sha256"] = PINNED_DEPENDENCIES["configs/s1/s1_config_v0_2.json"]
    effective["corpus_expansion_version"] = expansion.VERSION
    effective["corpus_expansion_canonical_path"] = expansion.NEW_REL
    return cfg, prompt, pins, effective


def retrieve(index: dict, question: str, history: list[dict], cfg: dict):
    """Use the existing expanded BM25 candidate_pool without ever scoring with MiniLM."""
    query = v02.question_query(question, history)
    t0 = time.monotonic()
    pool = ranker.candidate_pool(index, query, candidate_k=cfg["candidate_k"],
                                 tradition=cfg["tradition"],
                                 max_excerpt_chars=cfg["max_excerpt_chars"])
    elapsed = time.monotonic() - t0
    hits = pool[:cfg["top_k"]]
    # Built-in defensive verification; downstream comprehensive audit remains separate.
    by_id = {doc["passage_id"]: doc for doc in index["documents"]}
    for h in hits:
        doc = by_id.get(h["passage_id"])
        if doc is None:
            raise ValueError(f"Unknown passage from BM25: {h['passage_id']}")
        text = doc["text"]
        a, b = h["start_char"], h["end_char"]
        if not isinstance(a, int) or not isinstance(b, int) or not (0 <= a < b <= len(text)):
            raise ValueError(f"Invalid source character offsets for {h['passage_id']}")
        if (h["excerpt"] != text[a:b] or h["text_sha256"] != hashlib.sha256(text.encode()).hexdigest()
                or h["source_id"] != doc["source_id"] or h["work"] != doc["work"]
                or h["speaker"] != doc["explicit_speaker"]):
            raise ValueError(f"Canonical passage mismatch for {h['passage_id']}")
    return query, pool, hits, elapsed


def checked_expanded_index(repo: Path, idx_path: Path):
    expected = (repo / expansion.INDEX_REL).resolve()
    if idx_path.resolve() != expected:
        raise ValueError(f"Only the verified Crito-expanded index is accepted: {expected}")
    return expansion.load_versioned_index(repo)


def preflight(repo: Path):
    cfg, prompt, pins, effective = checked_context(repo)
    idx = checked_expanded_index(repo, repo / expansion.INDEX_REL)
    print("S1 CRITO-EXPANDED BM25 CHAT PREFLIGHT: PASS — no Qwen or MiniLM loaded")
    print("Expanded source fingerprint:", idx["input_file_sha256"])
    print("Expanded index passage count:", idx["passage_count"])
    print("Runtime mode:", effective["retriever"])
    print("Candidate pool:", cfg["candidate_k"], "select:", cfg["top_k"])
    print("Reranker initialization: NONE")
    print("Model:", cfg["model_id"], cfg["model_revision"])
    print("Persona/evidence prompt SHA256:", hashlib.sha256(prompt.encode()).hexdigest())
    print("Adapter SHA256:", pins["expanded_chat_cli_sha256"])
    print("Frozen S0/S1v0.1 checks: delegated to S1 v0.2 load_context")


def search(repo: Path, idx_path: Path, query: str):
    cfg, prompt, pins, effective = checked_context(repo)
    index = checked_expanded_index(repo, idx_path)
    q, pool, hits, elapsed = retrieve(index, query, [], cfg)
    print(json.dumps({"status": "PASS_CRITO_EXPANDED_BM25_ONLY_SEARCH",
                      "retriever": RETRIEVER_MODE, "query": q,
                      "candidate_pool_count": len(pool), "candidate_ids": [x["passage_id"] for x in pool],
                      "selected_top4": hits, "bm25_seconds": elapsed,
                      "canonical_source_sha256": index["input_file_sha256"],
                      "index_sha256": s0.file_hash(idx_path), "pins": pins},
                     ensure_ascii=False, indent=2))


def chat(repo: Path, idx_path: Path, out_dir: Path, max_turns: int | None):
    cfg, derived_prompt, pins, effective_cfg = checked_context(repo)
    index = checked_expanded_index(repo, idx_path)
    # No import, construction, or invocation of CrossEncoderScorer here.
    torch, transformers_version, tokenizer, model = s0.load_model()
    torch.manual_seed(cfg["seed"])
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / ("s1_crito_expanded_bm25_session_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                      + "_" + uuid.uuid4().hex[:8] + ".jsonl")
    history: list[dict] = []
    turns = 0
    with path.open("x", encoding="utf-8") as fh:
        s0.jsonl_write(fh, {"event": "s1_session_start", "schema_version": VERSION,
                            "time_utc": utc(), "model_id": cfg["model_id"],
                            "model_revision": cfg["model_revision"],
                            "transformers_version": transformers_version,
                            "torch_version": torch.__version__,
                            "cuda_device_name": torch.cuda.get_device_name(0),
                            "configuration": effective_cfg,
                            "hashes": pins, "canonical_input_sha256": index["input_file_sha256"],
                            "canonical_index_sha256": s0.file_hash(idx_path),
                            "corpus_expansion_version": expansion.VERSION,
                            "limitations": "Development-only; source citation mechanics do not certify philosophical entailment; no verified Stephanus mapping"})
        fh.flush()
        print(f"S1 expanded BM25 (20 candidate -> top 4), NO MiniLM; session: {path}", flush=True)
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
                query, pool, hits, retrieval_sec = retrieve(index, question, history, cfg)
                turns += 1
                record = {"event": "turn", "turn_index": turns, "time_utc": utc(),
                          "user": question, "retriever": RETRIEVER_MODE,
                          "retrieval_query": query, "retrieved_passages": hits,
                          "bm25_candidate_pool_passage_ids": [x["passage_id"] for x in pool],
                          "bm25_pool_top4_passage_ids": [x["passage_id"] for x in hits],
                          "retrieval_latency_seconds": retrieval_sec,
                          "crossencoder_called": False}
                if not hits:
                    response = ("I couldn't retrieve a verified Platonic passage for that question. "
                                "I won't invent a quotation or a citation. Could you narrow the inquiry?")
                    record.update({"retrieval_status": "NO_MATCH", "accepted_answer": response,
                                   "citation_status": "NO_EVIDENCE"})
                    print("\nSocrates >", response, flush=True)
                    history.extend([{"role": "user", "content": question},
                                    {"role": "assistant", "content": response}])
                else:
                    payload = v02.ref_payload(question, hits)
                    prompt, messages, n_input, dropped = s0.prepare_prompt(
                        tokenizer, derived_prompt, history, payload, cfg["max_input_tokens"])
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
                                   "accepted_answer": raw if ok else None,
                                   "displayed_answer": display,
                                   "citation_validation": status,
                                   "verified_citation_indices": refs if ok else [],
                                   "input_tokens": n_input,
                                   "generated_tokens": len(new),
                                   "generation_reached_limit": len(new) >= cfg["max_new_tokens"],
                                   "latency_seconds": round(time.monotonic()-tic, 3),
                                   "actual_model_prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                                   "dropped_oldest_pairs": dropped})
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
    p.add_argument("--results-dir", default="results/s1/crito_expansion_v0_1/sessions")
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
        elif args.command == "search": search(repo, idx, args.query)
        else: chat(repo, idx, out, args.max_turns)
    except (ValueError, RuntimeError, FileNotFoundError, OSError) as exc:
        print(f"S1 CRITO EXPANDED BM25 {args.command.upper()} BLOCKED: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
