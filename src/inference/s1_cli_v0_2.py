#!/usr/bin/env python3
"""S1 v0.2 research candidate: canonical BM25 (20) -> pinned cross-encoder -> 4 excerpts.

S0 v0.2 model and generation unchanged. S1 v0.1 kept as a frozen comparison.
Speaker-aware evidence instructions are advisory; only mechanical citation checks are certified.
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
import s0_cli_v0_2 as s0
import s1_cli_v0_1 as v01
import s1_canonical_bm25_v0_1 as bm25
import s1_bm25_reranker_v0_2 as ranker

VERSION = "s1_cli_v0_2"
CONFIG_REL = "configs/s1/s1_config_v0_2.json"
EVIDENCE_POLICY_ADDENDUM = """S1 v0.2 EVIDENCE-TO-CLAIM INFERENCE RULES (not a new philosophical policy):
- FIRST distinguish textual speech act and speaker: a QUESTION is not an endorsement; a proposal by NICIAS or LACHES is not necessarily SOCRATES' view. Only cite what the specific excerpt establishes.
- Distinguish four operations: (1) character explicitly PROPOSES a position; (2) character ASKS whether another holds a position; (3) character CHALLENGES an implication; (4) narrator/assistant OFFERS an interpretation. Do not silently replace one with another.
- Treat an isolated passage as a limited source. Do not claim philosophical proof, settled contradiction, or unanimous Platonic endorsement without explicit evidence. Contradictions between commitments justify further inquiry, not automatic proof one premise is false.
- When making a historical or dialogue attribution, name the dramatic speaker correctly and place the appropriate [E#] marker immediately after the supported claim. If no passage suffices, explain the limitation instead of inventing support. The citation validator checks IDs, not entailment.
- Keep Socratic turns interactive: examine the user's current commitment with a focused question when useful, rather than answering your own next question. Direct answers remain permitted when the user genuinely requests one.
- Do not output a separate evidence-analysis section; give a coherent, modestly scoped user-facing response. Never issue Stephanus references without aligned evidence.
"""


def load_context(repo: Path):
    old, old_prompt, old_pin = v01.load_context(repo)
    path = repo / CONFIG_REL
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if cfg.get("s1_v01_config_sha256") != s0.file_hash(repo / v01.CONFIG_REL):
        raise ValueError("S1 v0.1 config bytes changed; no longer a matched comparator")
    if cfg.get("s1_v01_script_sha256") != s0.file_hash(Path(v01.__file__)):
        raise ValueError("S1 v0.1 CLI bytes changed")
    if cfg.get("s1_v01_bm25_sha256") != s0.file_hash(Path(bm25.__file__)):
        raise ValueError("S1 v0.1 BM25 bytes changed")
    for key in ("model_id", "model_revision", "do_sample", "seed", "max_input_tokens", "max_new_tokens",
                "tradition", "top_k", "s0_config_sha256", "s0_prompt_sha256", "s0_script_sha256"):
        if cfg.get(key) != old.get(key):
            raise ValueError(f"S1 v0.2 broke frozen S0 / S1 baseline field: {key}")
    if cfg.get("use_retrieval") is not True or cfg.get("use_dapt") is not False or cfg.get("use_sft") is not False:
        raise ValueError("Only retrieval changes are allowed")
    if cfg.get("retriever") != "BM25_POOL20_MINILM_CROSSENCODER_V0_2" or cfg.get("candidate_k") != 20:
        raise ValueError("Unapproved candidate pool / reranker configuration")
    if cfg.get("reranker_model_id") != ranker.RERANK_MODEL_ID or cfg.get("reranker_revision") != ranker.RERANK_REVISION:
        raise ValueError("Reranker identity must be pinned")
    if cfg.get("reranker_device") != "cpu" or not 1 <= int(cfg.get("reranker_batch_size", 0)) <= 32:
        raise ValueError("Reranker execution setting invalid")
    prompt = old_prompt + "\n\n" + EVIDENCE_POLICY_ADDENDUM
    pins = dict(old_pin)
    pins.update({"s1_v01_config_sha256": cfg["s1_v01_config_sha256"],
                 "s1_v01_script_sha256": cfg["s1_v01_script_sha256"],
                 "s1_v01_bm25_sha256": cfg["s1_v01_bm25_sha256"],
                 "s1_v02_config_sha256": s0.file_hash(path),
                 "s1_v02_script_sha256": s0.file_hash(Path(__file__)),
                 "s1_v02_reranker_code_sha256": s0.file_hash(Path(ranker.__file__)),
                 "s1_v02_derived_prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest()})
    return cfg, prompt, pins


def question_query(question: str, history: list[dict]) -> str:
    users = [m["content"] for m in history if m["role"] == "user"]
    return question + (" " + users[-1] if users else "")


def retrieve(index: dict, question: str, history: list[dict], cfg: dict, scorer):
    query = question_query(question, history)
    arms = ranker.retrieve_three_arms(index, query, scorer, candidate_k=cfg["candidate_k"],
                                      top_k=cfg["top_k"], tradition=cfg["tradition"],
                                      max_excerpt_chars=cfg["max_excerpt_chars"])
    return query, arms["bm25_reranked_v02"], arms


def ref_payload(question: str, hits: list[dict]) -> str:
    return v01.ref_payload(question, hits) + (
        "\n\nSPEAKER-AND-STANCE CHECK FOR THIS TURN: Before attributing an idea, notice which character "
        "speaks and whether the excerpt asks a question, proposes an account, objects, or draws a conclusion. "
        "For example, 'Socrates asks whether Nicias proposes X' DOES NOT establish 'Socrates endorses X'. "
        "Cite only excerpts supporting each stated claim; say when the evidence permits multiple readings. "
        "This is source-use guidance, not a claim that the model has verified philosophical entailment."
    )


def preflight(repo: Path):
    cfg, prompt, pins = load_context(repo)
    print("S1 v0.2 PREFLIGHT: PASS — no model loaded")
    print("S0 and S1 v0.1 invariants pinned:", pins["s0_prompt_sha256"], pins["s1_v01_config_sha256"])
    print("S1 v0.2 derived prompt SHA256:", pins["s1_v02_derived_prompt_sha256"])
    print("Reranker:", cfg["reranker_model_id"], "revision", cfg["reranker_revision"])
    print("BM25 candidate pool:", cfg["candidate_k"], "send to generator:", cfg["top_k"])
    print("NOTE: model cache availability checked separately; no downloading at preflight")


def scorer_for(cfg):
    try:
        return ranker.CrossEncoderScorer(
            model_id=cfg["reranker_model_id"], revision=cfg["reranker_revision"],
            device=cfg["reranker_device"], batch_size=cfg["reranker_batch_size"])
    except Exception as exc:
        raise RuntimeError("Pinned reranker cache unavailable / incompatible. See S1 v0.2 runbook; "
                           "do not substitute lexical scores silently. Root: " + repr(exc)) from exc


def search_cmd(repo: Path, idx_path: Path, query: str):
    cfg, _, pins = load_context(repo)
    index = bm25.load_index(repo, idx_path)
    scorer = scorer_for(cfg)
    arms = ranker.retrieve_three_arms(index, query, scorer,
                                       candidate_k=cfg["candidate_k"], top_k=cfg["top_k"],
                                       tradition=cfg["tradition"], max_excerpt_chars=cfg["max_excerpt_chars"])
    print(json.dumps({"query": query, "canonical_source_sha256": index["input_file_sha256"],
                      "v01": arms["bm25_v01"], "pool_only": arms["bm25_poolonly_v02"],
                      "reranked": arms["bm25_reranked_v02"],
                      "candidate_pool_passage_ids": [h["passage_id"] for h in arms["candidate_pool"]],
                      "reranked_top10_passage_ids": [h["passage_id"] for h in arms["reranked_full"][:10]],
                      "latency_seconds": arms["latency_seconds"], "pins": pins}, indent=2, ensure_ascii=False))


def utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def chat(repo: Path, idx_path: Path, max_turns: int | None, out_dir: Path):
    cfg, derived_prompt, pins = load_context(repo)
    index = bm25.load_index(repo, idx_path)
    scorer = scorer_for(cfg)
    torch, transformers_version, tokenizer, model = s0.load_model()
    torch.manual_seed(cfg["seed"])
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / ("s1_v02_session_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                       + "_" + uuid.uuid4().hex[:8] + ".jsonl")
    history = []
    turns = 0
    with path.open("x", encoding="utf-8") as fh:
        s0.jsonl_write(fh, {"event":"s1_v02_session_start", "schema_version":VERSION, "time_utc":utc(),
                           "model_id": cfg["model_id"], "model_revision": cfg["model_revision"],
                           "transformers_version": transformers_version, "torch_version":torch.__version__,
                           "cuda_device_name":torch.cuda.get_device_name(0), "configuration":cfg,
                           "hashes":pins, "canonical_input_sha256": index["input_file_sha256"],
                           "canonical_index_sha256":s0.file_hash(idx_path),
                           "limitations":"Unverified philosophical entailment; no native Stephanus alignment; development use only"})
        print("S1 v0.2: pinned 20-candidate MiniLM reranking. /exit, /reset, /help. Session:",path)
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
                    history.clear(); s0.jsonl_write(fh, {"event":"reset", "time_utc":utc()}); print("History cleared"); continue
                query,hits,arms = retrieve(index, question, history, cfg, scorer)
                turns += 1
                rec = {"event":"turn", "turn_index":turns, "time_utc":utc(), "user":question,
                       "retrieval_query":query,"retrieved_passages":hits,
                       "reranking_timings_seconds":arms["latency_seconds"],
                       "v01_baseline_passage_ids":[x["passage_id"] for x in arms["bm25_v01"]],
                       "poolonly_passage_ids":[x["passage_id"] for x in arms["bm25_poolonly_v02"]],
                       "bm25_candidate_pool_passage_ids":[x["passage_id"] for x in arms["candidate_pool"]]}
                if not hits:
                    response = ("I couldn't retrieve a matching verified Platonic passage. "
                                "I won't invent a source reference. Could you clarify the concept or question?")
                    rec.update({"retrieval_status":"NO_MATCH","accepted_answer":response,"citation_status":"NO_EVIDENCE"})
                    print("\nSocrates >",response)
                    history.extend([{"role":"user","content":question},{"role":"assistant","content":response}])
                else:
                    payload = ref_payload(question,hits)
                    prompt,messages,n_input,dropped = s0.prepare_prompt(
                        tokenizer,derived_prompt,history,payload,cfg["max_input_tokens"])
                    inputs=tokenizer(prompt,return_tensors="pt",add_special_tokens=False)
                    inputs={k:v.to(model.device) for k,v in inputs.items()}
                    tic=time.monotonic()
                    with torch.inference_mode():
                        out=model.generate(**inputs,do_sample=False,max_new_tokens=cfg["max_new_tokens"],
                                           use_cache=True,pad_token_id=tokenizer.eos_token_id)
                    new=out[0][inputs["input_ids"].shape[1]:]
                    raw=tokenizer.decode(new,skip_special_tokens=True).strip()
                    ok,refs,status=v01.validate_generated(raw,hits)
                    display=v01.cited_display(raw,hits,refs) if ok else (
                        "I couldn't verify a safely cited answer from these excerpts. "
                        "Please ask a narrower question or inspect the retrieved passages; no unverified citation will be displayed.")
                    print("\nSocrates >",display)
                    kept=messages[1:-1]
                    retained=[]
                    for i in range(0,len(kept),2):
                        old_user=kept[i]["content"]
                        old_assistant=kept[i+1]["content"]
                        if old_user.startswith("USER QUESTION (ordinary dialogue input):\n"):
                            old_user=old_user.split("\n\nCANONICAL EVIDENCE",1)[0].split("\n",1)[1]
                        retained.extend([{"role":"user","content":old_user},
                                         {"role":"assistant","content":old_assistant}])
                    history=retained+[{"role":"user","content":question},
                                      {"role":"assistant","content":raw if ok else display}]
                    rec.update({"retrieval_status":"MATCH","raw_model_answer":raw,
                                "accepted_answer":raw if ok else None,"displayed_answer":display,
                                "citation_validation":status,"verified_citation_indices":refs if ok else [],
                                "input_tokens":n_input,"generated_tokens":len(new),
                                "generation_reached_limit":len(new)>=cfg["max_new_tokens"],
                                "latency_seconds":round(time.monotonic()-tic,3),
                                "actual_model_prompt_sha256":hashlib.sha256(prompt.encode()).hexdigest(),
                                "dropped_oldest_pairs":dropped})
                s0.jsonl_write(fh,rec)
                if max_turns and turns >= max_turns:
                    print("Reached requested max turns"); break
        except KeyboardInterrupt:
            print("Session interrupted; records preserved")
        finally:
            s0.jsonl_write(fh,{"event":"s1_v02_session_end","time_utc":utc(),"completed_turns":turns})
    print("Transcript saved:",path)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command",choices=("preflight","search","chat"))
    p.add_argument("--repo-root",default=".")
    p.add_argument("--index-path",default=bm25.INDEX_REL)
    p.add_argument("--results-dir",default="results/s1/v0_2/sessions")
    p.add_argument("--query")
    p.add_argument("--max-turns",type=int,default=None)
    args=p.parse_args()
    repo=Path(args.repo_root).expanduser().resolve()
    idx=Path(args.index_path)
    if not idx.is_absolute(): idx=repo/idx
    out=Path(args.results_dir)
    if not out.is_absolute(): out=repo/out
    if args.max_turns is not None and args.max_turns <= 0:p.error("max-turns must be positive")
    if args.command == "search" and not args.query: p.error("search requires --query")
    try:
        if args.command == "preflight": preflight(repo)
        elif args.command == "search": search_cmd(repo,idx,args.query)
        elif args.command == "chat": chat(repo,idx,args.max_turns,out)
    except (ValueError,RuntimeError,FileNotFoundError,OSError) as exc:
        print(f"S1 v0.2 {args.command.upper()} FAILED: {exc}",file=sys.stderr)
        sys.exit(2)


if __name__=="__main__":main()
