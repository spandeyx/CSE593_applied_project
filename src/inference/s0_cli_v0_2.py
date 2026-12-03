#!/usr/bin/env python3
"""S0 v0.2: pinned Qwen instruction checkpoint + versioned persona prompt.

This intentionally has NO RAG, DAPT, LoRA/SFT, P1A semantic classification or
source citation retrieval. Prompt is reviewed against the exact frozen persona policy v0.2; empirical
behavior remains unverified until the versioned S0 v0.2 functional smoke run.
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

MODEL_ID = "Qwen/Qwen3-4B-Instruct-2507"
MODEL_REVISION = "abcc171021d4f320b2e7f47c6f0deca67ded870c"
CONFIG_PATH = "configs/s0/s0_config_v0_2.json"
PROMPT_PATH = "configs/s0/s0_system_prompt_v0_2.txt"
POLICY_PATH = "docs/persona/persona_policy_v0.2.md"
BRIDGE_PATH = ("data/corpus_structure/semantic_support/expansion_preflight/"
               "v0_1/gate_cd_integration/v0_3/source_model_bridge_v0_3.py")
SCRIPT_VERSION = "s0_cli_v0_2"
POLICY_SHA256 = "e5acc112863b82833be5f67fd4abf1bcd2a227e5ebc735f87460616b918cf900"


def digest_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def file_hash(path: Path) -> str:
    return digest_bytes(path.read_bytes())


def load_context(repo: Path):
    config_path = repo / CONFIG_PATH
    prompt_path = repo / PROMPT_PATH
    if not config_path.is_file() or not prompt_path.is_file():
        raise FileNotFoundError(f"S0 config or prompt missing: {config_path}, {prompt_path}")
    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    required = {"model_id", "model_revision", "max_input_tokens", "max_new_tokens",
                "seed", "use_retrieval", "use_dapt", "use_sft", "do_sample"}
    if required - cfg.keys():
        raise ValueError(f"Missing config keys: {sorted(required - cfg.keys())}")
    if cfg["model_id"] != MODEL_ID or cfg["model_revision"] != MODEL_REVISION:
        raise ValueError("S0 requires the exact pinned instruction checkpoint")
    if cfg["use_retrieval"] is not False or cfg["use_dapt"] is not False or cfg["use_sft"] is not False:
        raise ValueError("S0 contamination: retrieval/DAPT/SFT must all be false")
    if cfg["do_sample"] is not False:
        raise ValueError("S0 v0.2 requires deterministic greedy generation")
    for key in ("max_input_tokens", "max_new_tokens"):
        if not isinstance(cfg[key], int) or isinstance(cfg[key], bool) or cfg[key] < 32:
            raise ValueError(f"Invalid {key}: expected integer >= 32")
    if not isinstance(cfg["seed"], int) or isinstance(cfg["seed"], bool):
        raise ValueError("Invalid seed")
    policy_path = repo / POLICY_PATH
    if not policy_path.is_file() or file_hash(policy_path) != POLICY_SHA256:
        raise ValueError("Frozen persona policy v0.2 missing or hash mismatch; do not run S0 v0.2")
    if cfg.get("persona_policy_sha256") != POLICY_SHA256:
        raise ValueError("S0 v0.2 config must pin the exact frozen persona policy hash")
    if cfg.get("persona_policy_review_status") != "REVIEWED_AGAINST_FROZEN_POLICY_V0_2":
        raise ValueError("S0 v0.2 persona policy review record missing")
    prompt = prompt_path.read_text(encoding="utf-8").strip()
    if len(prompt) < 100:
        raise ValueError("Persona prompt looks incomplete")
    return cfg, prompt, {"config_sha256": file_hash(config_path),
                          "prompt_sha256": file_hash(prompt_path)}


def chat_template(tokenizer, messages: list[dict]) -> str:
    try:
        return tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True,
            enable_thinking=False)
    except TypeError:
        return tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True)


def prepare_prompt(tokenizer, system_prompt: str, history: list[dict],
                   current_user_text: str, max_input_tokens: int):
    """Keep the latest user text and drop oldest COMPLETE dialogue pairs."""
    if len(history) % 2 or any(
        x.get("role") != ("user" if i % 2 == 0 else "assistant")
        for i, x in enumerate(history)
    ):
        raise ValueError("History must be complete alternating user/assistant pairs")
    retained = list(history)
    dropped_pairs = 0
    while True:
        messages = ([{"role": "system", "content": system_prompt}]
                    + retained + [{"role": "user", "content": current_user_text}])
        prompt = chat_template(tokenizer, messages)
        # tokenize without special tokens because chat template contains markers
        tokenized = tokenizer(prompt, add_special_tokens=False)
        input_tokens = len(tokenized["input_ids"])
        if input_tokens <= max_input_tokens:
            return prompt, messages, input_tokens, dropped_pairs
        if not retained:
            raise ValueError(
                f"Current user text + persona needs {input_tokens} tokens; "
                f"limit {max_input_tokens}. Shorten user input or raise the predeclared limit.")
        retained = retained[2:]
        dropped_pairs += 1


def metadata(repo: Path, cfg: dict, provenance: dict, tokenizer_version: str):
    policy = repo / POLICY_PATH
    bridge = repo / BRIDGE_PATH
    return {
        "event": "s0_session_start",
        "schema_version": SCRIPT_VERSION,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "model_id": MODEL_ID,
        "model_revision": MODEL_REVISION,
        "tokenizer_revision": MODEL_REVISION,
        "transformers_version": tokenizer_version,
        "local_cache_only": True,
        "config": cfg,
        **provenance,
        "persona_policy_path": POLICY_PATH,
        "persona_policy_sha256": file_hash(policy) if policy.is_file() else None,
        "bridge_reference_sha256": file_hash(bridge) if bridge.is_file() else None,
        "persona_prompt_review_status": "REVIEWED_AGAINST_FROZEN_POLICY_V0_2__NOT_YET_EMPIRICALLY_EVALUATED",
        "mode": "S0_PROMPT_ONLY_NO_RETRIEVAL_NO_DAPT_NO_SFT",
        "scope": "Functional development baseline, not academic persona-quality certification",
    }


def preflight(repo: Path):
    cfg, prompt, provenance = load_context(repo)
    policy = repo / POLICY_PATH
    bridge = repo / BRIDGE_PATH
    print("S0 CONFIGURATION PREFLIGHT: PASS")
    print("Model:", MODEL_ID)
    print("Revision:", MODEL_REVISION)
    print("Config SHA-256:", provenance["config_sha256"])
    print("Prompt SHA-256:", provenance["prompt_sha256"])
    print("RAG/DAPT/SFT:", cfg["use_retrieval"], cfg["use_dapt"], cfg["use_sft"])
    for label, path in (("Existing persona policy", policy),
                        ("Existing Qwen bridge", bridge)):
        print(f"{label}: {path.relative_to(repo)}")
        if path.is_file():
            print("  FOUND SHA-256:", file_hash(path))
            if path == policy:
                headings = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()
                            if line.lstrip().startswith("#")]
                print("  Policy headings (inspect for prompt review):")
                for heading in headings[:24]:
                    print("   ", heading[:160])
        else:
            print("  NOT FOUND (cannot verify against original on this machine)")
    print("PERSONA PROMPT STATUS: reviewed against frozen persona policy v0.2; v0.2 GPU outcome pending")
    print("CUDA/MODEL NOT LOADED BY PREFLIGHT")


def load_model():
    try:
        import torch
        import transformers
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as exc:
        raise RuntimeError("Missing torch/transformers in SOL environment") from exc
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU allocation required for S0 chat; use an allocated SOL GPU compute node")
    tokenizer = AutoTokenizer.from_pretrained(
        MODEL_ID, revision=MODEL_REVISION, use_fast=True,
        trust_remote_code=False, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL_ID, revision=MODEL_REVISION, dtype=torch.bfloat16,
        device_map="auto", trust_remote_code=False, local_files_only=True)
    model.eval()
    return torch, transformers.__version__, tokenizer, model


def jsonl_write(handle, record: dict):
    handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    handle.flush()


def chat(repo: Path, results_dir: Path, max_turns: int | None):
    cfg, system_prompt, prov = load_context(repo)
    torch, transformers_version, tokenizer, model = load_model()
    torch.manual_seed(cfg["seed"])
    results_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    session_path = results_dir / f"s0_v02_session_{now}_{uuid.uuid4().hex[:8]}.jsonl"
    history: list[dict] = []
    turns = 0
    with session_path.open("x", encoding="utf-8") as output:
        session_metadata = metadata(repo, cfg, prov, transformers_version)
        session_metadata["torch_version"] = torch.__version__
        session_metadata["cuda_device_name"] = torch.cuda.get_device_name(0)
        jsonl_write(output, session_metadata)
        print("\nS0 Socratic Chat (prompt-only; no RAG/citation verification).")
        print("Type /exit to quit, /reset to clear history, /help for help.")
        print("S0 v0.2 prompt policy-reviewed; live response quality not yet certified.")
        print("Session:", session_path)
        try:
            while True:
                try:
                    question = input("\nYou > ").strip()
                except EOFError:
                    print("\nEnd of input")
                    break
                if not question:
                    continue
                if question.lower() in {"/exit", "/quit"}:
                    break
                if question.lower() == "/help":
                    print("/exit = quit, /reset = clear conversation, /help = commands")
                    continue
                if question.lower() == "/reset":
                    history.clear()
                    jsonl_write(output, {"event": "reset", "time_utc": datetime.now(timezone.utc).isoformat()})
                    print("History cleared.")
                    continue
                prompt, used_messages, n_input, dropped = prepare_prompt(
                    tokenizer, system_prompt, history, question, cfg["max_input_tokens"])
                model_inputs = tokenizer(prompt, return_tensors="pt", add_special_tokens=False)
                model_inputs = {k: v.to(model.device) for k, v in model_inputs.items()}
                start = time.monotonic()
                with torch.inference_mode():
                    output_ids = model.generate(
                        **model_inputs,
                        do_sample=False,
                        max_new_tokens=cfg["max_new_tokens"],
                        use_cache=True,
                        pad_token_id=tokenizer.eos_token_id)
                new_ids = output_ids[0][model_inputs["input_ids"].shape[1]:]
                answer = tokenizer.decode(new_ids, skip_special_tokens=True).strip()
                elapsed = time.monotonic() - start
                if not answer:
                    answer = "[Empty model response]"
                print("\nSocrates >", answer)
                # Keep only context that was actually supplied to the model.
                history = used_messages[1:-1] + [
                    {"role": "user", "content": question},
                    {"role": "assistant", "content": answer}]
                turns += 1
                jsonl_write(output, {
                    "event": "turn", "turn_index": turns,
                    "time_utc": datetime.now(timezone.utc).isoformat(),
                    "user": question, "assistant": answer,
                    "input_token_count": n_input,
                    "generated_token_count": len(new_ids),
                    "generation_reached_limit": len(new_ids) >= cfg["max_new_tokens"],
                    "elapsed_seconds": round(elapsed, 3),
                    "dropped_oldest_turn_pairs": dropped,
                    "actual_prompt_sha256": digest_bytes(prompt.encode("utf-8")),
                })
                if max_turns is not None and turns >= max_turns:
                    print("\nReached requested max turns.")
                    break
        except KeyboardInterrupt:
            print("\nInterrupted; session already saved.")
        finally:
            jsonl_write(output, {"event": "s0_session_end",
                                 "time_utc": datetime.now(timezone.utc).isoformat(),
                                 "completed_turns": turns})
    print("Transcript saved:", session_path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("preflight", "chat"))
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--results-dir", default="results/s0/v0_2/sessions")
    parser.add_argument("--max-turns", type=int, default=None)
    args = parser.parse_args()
    repo = Path(args.repo_root).expanduser().resolve()
    if args.max_turns is not None and args.max_turns <= 0:
        parser.error("--max-turns must be positive")
    try:
        if args.command == "preflight":
            preflight(repo)
        else:
            path = Path(args.results_dir)
            if not path.is_absolute():
                path = repo / path
            chat(repo, path.resolve(), args.max_turns)
    except (ValueError, FileNotFoundError, RuntimeError, OSError) as exc:
        print(f"S0 {args.command.upper()} FAILED: {exc}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
