#!/usr/bin/env python3
"""S4 and S4-control v1.1: the frozen S2 QLoRA recipe and data, started from different weights,
plus trainable embedding rows for the two chat tokens.

  s4          DAPT pilot checkpoint (continued pre-training of Qwen3-4B-Base on the corpus)
  s4_control  Qwen3-4B-Base at the pinned revision, no DAPT

Everything else is identical to S2 v1.0 and is taken from the frozen S2 package,
not copied: the 153/25 dialogues (verified by S2's own `verify_frozen`), the
hyperparameters (S2 `config.json`, pinned by SHA-256) and the tokenisation
(S2's own `encode`). Both Base-family models are given S2's exact chat template
(`s2_chat_template_v1_0.jinja`), because the Base model ships a different
(thinking) template; preflight proves that every training sequence and label
mask is identical to S2's.

v1.1 (everything marked `v1.1` below): in Qwen3-4B-Base and the DAPT checkpoint the rows
of <|im_start|> and <|im_end|> are untrained, and the model ties its output layer to its
embedding, so LoRA alone (v1.0) could not teach the model to end a turn. v1.1 also trains
these two rows (PEFT `trainable_token_indices`; the tied output layer uses the same rows),
in their own optimizer group (config `token_rows`), and adds an end-of-turn gate (`check`).
The LoRA part (rate, schedule, clipping, seed, data) is S2's.

Modes (each refuses an existing output directory):
  preflight  CPU; checks data, models, template parity (all 178 dialogues, both
             arms), vocabulary, special tokens, architecture and the DAPT weight hash
  smoke      one GPU, 2 optimizer updates for one arm; requires a passing preflight
  train      one GPU, 78 updates (2 epochs) for one arm; requires a passing smoke of
             the same arm; saves both epoch adapters, selects none
  check      one GPU (v1.1): the end-of-turn gate on the epoch-02 adapter, loaded in BF16
             as the comparison loads it; requires a completed training run of the same arm

Python 3.9+; needs torch, transformers, peft, bitsandbytes and accelerate only for
smoke and train (the S2 environment on Sol). See ../README.md for commands.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import math
import os
import random
import re
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
CONFIG_FILE = HERE / "s4_config_v1_1.json"
ARMS = ("s4", "s4_control")
# Device of the end-of-turn check: CUDA on Sol; the local tests run the same code on a tiny model on the CPU.
CHECK_DEVICE = os.environ.get("S4_CHECK_DEVICE", "cuda")
OWN_FILES = ("s4_train.py", "s4_config_v1_1.json", "s2_chat_template_v1_0.jinja")


class S4Error(RuntimeError):
    """A check failed; nothing was trained or overwritten."""


def require(ok: bool, message: str) -> None:
    if not ok:
        raise S4Error(message)


# ------------------------------------------------------------------ files
def sha256_file(path: Path, chunk: int = 1 << 24) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    Path(path).write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def new_output_dir(path: str) -> Path:
    out = Path(path)
    require(not out.exists(), f"Output directory already exists (never overwritten): {out}")
    out.mkdir(parents=True)
    return out


def code_hashes() -> dict[str, str]:
    return {name: sha256_file(HERE / name) for name in OWN_FILES}


# ----------------------------------------------------------------- config
def load_config() -> tuple[dict[str, Any], str]:
    cfg = read_json(CONFIG_FILE)
    template_path = HERE / cfg["chat_template"]["file"]
    template = template_path.read_bytes().decode("utf-8")
    require(sha256_text(template) == cfg["chat_template"]["sha256"], "Pinned chat template file changed")
    return cfg, template


def import_s2(s2_runtime_dir: str) -> Any:
    """Import the frozen S2 runtime modules (they are only read, never modified)."""
    folder = Path(s2_runtime_dir).resolve()
    for name in ("common.py", "train_qlora.py", "local_snapshot_v0_5_1.py"):
        require((folder / name).is_file(), f"S2 runtime file missing: {folder / name}")
    sys.path.insert(0, str(folder))
    try:
        common = importlib.import_module("common")
        train_qlora = importlib.import_module("train_qlora")
        snapshot = importlib.import_module("local_snapshot_v0_5_1")
    finally:
        sys.path.remove(str(folder))
    require(Path(common.__file__).resolve().parent == folder, "Imported a different 'common' module")
    return argparse.Namespace(
        folder=folder, common=common, train_qlora=train_qlora, local_snapshot=snapshot.local_snapshot
    )


def load_s2_data(s2: Any, cfg: dict[str, Any]) -> tuple[list[dict], list[dict], dict[str, Any]]:
    frozen = s2.folder / "frozen"
    train, dev, _manifest = s2.common.verify_frozen(frozen)  # S2's own checks, incl. its code hashes
    require(sha256_file(frozen / "config.json") == cfg["recipe"]["s2_config_sha256"], "S2 recipe config changed")
    require(
        (len(train), len(dev)) == (cfg["recipe"]["train_examples"], cfg["recipe"]["development_examples"]),
        "Unexpected S2 split sizes",
    )
    return train, dev, read_json(frozen / "config.json")


# ----------------------------------------------------------------- models
def check_dapt_dir(path: str, cfg: dict[str, Any]) -> Path:
    folder = Path(path).expanduser().resolve()
    require(folder.is_dir(), f"DAPT checkpoint directory not found: {folder}")
    for name in ("config.json", "tokenizer.json", "tokenizer_config.json"):
        require((folder / name).is_file(), f"DAPT checkpoint file missing: {name}")
    weights = folder / cfg["dapt_checkpoint"]["expected_weight_file"]
    require(weights.is_file(), f"DAPT weight file missing: {weights}")
    require(not (folder / "model.safetensors.index.json").exists(), "Unexpected sharded DAPT checkpoint")
    size = weights.stat().st_size
    require(size == cfg["dapt_checkpoint"]["expected_weight_bytes"], f"DAPT weight file has {size} bytes")
    return folder


def architecture(model_dir: Path, fields: list[str]) -> dict[str, Any]:
    from transformers import AutoConfig

    c = AutoConfig.from_pretrained(str(model_dir), local_files_only=True, trust_remote_code=False)
    arch = {name: getattr(c, name, None) for name in fields}
    rope = getattr(c, "rope_theta", None)
    params = getattr(c, "rope_parameters", None)
    if rope is None and isinstance(params, dict):
        rope = params.get("rope_theta")
    arch["rope_theta"] = rope
    arch["architectures"] = list(getattr(c, "architectures", None) or [])
    return arch


def load_tokenizer(model_dir: Path, template: str | None) -> Any:
    """The model's tokenizer; with `template`, S2's chat template replaces the shipped one."""
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(str(model_dir), local_files_only=True, trust_remote_code=False)
    if template is not None:
        tok.chat_template = template
    return tok


def check_special_tokens(tok: Any, cfg: dict[str, Any], label: str) -> None:
    for token, expected in cfg["special_token_ids"].items():
        actual = tok.convert_tokens_to_ids(token)
        require(actual == expected, f"{label}: {token} has id {actual}, expected {expected}")


def token_parity(s2: Any, reference: Any, candidate: Any, dialogues: list[dict], limit: int) -> dict[str, Any]:
    """Compare S2's encoding (input ids and label mask) under two tokenizers, dialogue by dialogue."""
    mismatched = []
    for row in dialogues:
        a = s2.train_qlora.encode(reference, row["messages"], limit)
        try:
            b = s2.train_qlora.encode(candidate, row["messages"], limit)
        except Exception as exc:  # noqa: BLE001 - counted as a mismatch and reported
            b = {"error": str(exc)}
        if a != b:
            mismatched.append(row["example_id"])
    return {"total": len(dialogues), "identical": len(dialogues) - len(mismatched), "mismatched": mismatched[:10]}


def resolve_models(args: argparse.Namespace, cfg: dict[str, Any], s2: Any) -> dict[str, Path]:
    return {
        "reference": s2.local_snapshot(args.instruct_cache_dir, _hub(cfg["reference_tokenizer"])),
        "s4_control": s2.local_snapshot(args.base_cache_dir, _hub(cfg["base_model"])),
        "s4": check_dapt_dir(args.dapt_dir, cfg),
    }


def _hub(entry: dict[str, str]) -> dict[str, str]:
    return {"model_id": entry["model_id"], "revision": entry["revision"]}


# ------------------------------------------------------- v1.1 token rows
def token_row_ids(cfg: dict[str, Any]) -> list[int]:
    """The ids of the two chat tokens whose embedding rows are trained (config `token_rows`)."""
    rows = cfg["token_rows"]
    ids = [int(i) for i in rows["token_ids"]]
    require(
        ids == [cfg["special_token_ids"][name] for name in rows["tokens"]], "token_rows differ from special_token_ids"
    )
    return ids


def check_versions(cfg: dict[str, Any], peft_version: str, transformers_version: str) -> None:
    """Trainable rows with tied embeddings were verified with these library versions only."""
    tested = cfg["token_rows"]["tested_versions"]
    require(
        (peft_version, transformers_version) == (tested["peft"], tested["transformers"]),
        f"peft {peft_version} / transformers {transformers_version} differ from the tested {tested}",
    )


def special_tokens_used(tok: Any, sequences: list[list[int]]) -> dict[str, int]:
    """How often each added (special) token occurs in the given token sequences."""
    added = set(tok.get_added_vocab().values())
    counts: dict[str, int] = {}
    for seq in sequences:
        for t in seq:
            if t in added:
                name = tok.convert_ids_to_tokens(t)
                counts[name] = counts.get(name, 0) + 1
    return dict(sorted(counts.items()))


def lora_config_kwargs(c: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    """S2's LoRA settings plus the two trainable rows."""
    return {
        "r": c["lora_r"],
        "lora_alpha": c["lora_alpha"],
        "lora_dropout": c["lora_dropout"],
        "target_modules": c["target_modules"],
        "bias": "none",
        "task_type": "CAUSAL_LM",
        "trainable_token_indices": token_row_ids(cfg),
    }


def token_row_layers(model: Any, ids: list[int]) -> dict[str, Any]:
    """The rows are wrapped on the input embedding and, tied to the same values, on the output layer."""
    from peft.utils.other import TrainableTokensWrapper

    emb, out = model.get_input_embeddings(), model.get_output_embeddings()
    require(
        isinstance(emb, TrainableTokensWrapper) and isinstance(out, TrainableTokensWrapper),
        "Trainable token rows are not on both the input embedding and the output layer",
    )
    require(out.token_adapter.tied_adapter is emb.token_adapter, "Output layer is not tied to the trained rows")
    require(list(emb.token_adapter.token_indices["default"]) == ids, "Unexpected trained token indices")
    return {"embedding": emb, "output": out}


def split_trainable(model: Any, ids: list[int], hidden: int) -> tuple[list[Any], Any]:
    """LoRA parameters and the single tensor holding the trainable rows; anything else is refused."""
    lora, rows, other = [], [], []
    for name, p in model.named_parameters():
        if not p.requires_grad:
            continue
        if "lora_" in name:
            lora.append(p)
        elif name.endswith("token_adapter.trainable_tokens_delta.default"):
            rows.append(p)
        else:
            other.append(name)
    require(bool(lora) and len(rows) == 1 and not other, f"Unexpected trainable parameters: {other[:5]}")
    require(tuple(rows[0].shape) == (len(ids), hidden), f"Unexpected token-row shape {tuple(rows[0].shape)}")
    return lora, rows[0]


def make_optimizer(torch: Any, lora: list[Any], rows: Any, c: dict[str, Any], cfg: dict[str, Any]) -> Any:
    """AdamW with S2's group for LoRA and a separate group for the token rows (config `token_rows`)."""
    t = cfg["token_rows"]
    return torch.optim.AdamW(
        [
            {"params": lora, "lr": c["learning_rate"], "weight_decay": c["weight_decay"], "base_lr": c["learning_rate"],
             "name": "lora"},
            {"params": [rows], "lr": t["learning_rate"], "weight_decay": t["weight_decay"],
             "base_lr": t["learning_rate"], "name": "token_rows"},
        ]
    )  # fmt: skip


def set_learning_rates(optimizer: Any, factor: float) -> dict[str, float]:
    """S2's schedule multiplier applied to each group's own rate (the LoRA rate is exactly S2's)."""
    rates = {}
    for g in optimizer.param_groups:
        g["lr"] = g["base_lr"] * factor
        rates[g["name"]] = g["lr"]
    return rates


def end_of_turn_counts(pred: list[int], labels: list[int], end_id: int) -> tuple[int, int, int, int]:
    """Teacher-forced counts: `pred[t]` is the most likely token after position t.

    Returns (end positions, of which predicted <|im_end|>, other supervised positions, of which
    predicted <|im_end|>).
    """
    ends = hits = others = early = 0
    for t, label in enumerate(labels[1:]):
        if label == -100:
            continue
        if label == end_id:
            ends += 1
            hits += pred[t] == end_id
        else:
            others += 1
            early += pred[t] == end_id
    return ends, hits, others, early


def end_of_turn_summary(ends: int, hits: int, others: int, early: int) -> dict[str, Any]:
    return {
        "end_positions": ends,
        "end_recall": round(hits / ends, 4) if ends else None,
        "other_positions": others,
        "premature_end_rate": round(early / others, 5) if others else None,
    }


JUNK = re.compile(r"[\u0400-\u04ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\ufffd]|[\U00010000-\U0010ffff]")


def has_junk(text: str) -> bool:
    """CJK, Cyrillic, replacement or astral characters: the v1.0 failure signature (Greek is allowed)."""
    return JUNK.search(text) is not None


# --------------------------------------------------------------- preflight
def preflight(args: argparse.Namespace) -> None:
    cfg, template = load_config()
    s2 = import_s2(args.s2_runtime_dir)
    train, dev, recipe = load_s2_data(s2, cfg)
    dialogues = train + dev
    models = resolve_models(args, cfg, s2)
    out = new_output_dir(args.output)

    reference = load_tokenizer(models["reference"], None)  # S2's tokenizer with its own template
    require(sha256_text(reference.chat_template) == cfg["chat_template"]["sha256"], "Reference template differs")
    check_special_tokens(reference, cfg, "reference")
    report: dict[str, Any] = {"arms": {}}
    for arm in ARMS:
        tok = load_tokenizer(models[arm], template)
        check_special_tokens(tok, cfg, arm)
        require(tok.get_vocab() == reference.get_vocab(), f"{arm}: vocabulary differs from S2's tokenizer")
        parity = token_parity(s2, reference, tok, dialogues, recipe["max_seq_length"])
        require(parity["identical"] == parity["total"], f"{arm}: token parity failed for {parity['mismatched']}")
        report["arms"][arm] = {"model_dir": str(models[arm]), "token_parity": parity}
        print(f"{arm}: token parity {parity['identical']}/{parity['total']}", flush=True)

    # v1.1: the trained rows are exactly the special tokens that occur in the training sequences.
    import peft
    import transformers

    check_versions(cfg, peft.__version__, transformers.__version__)
    encoded = [s2.train_qlora.encode(tok, row["messages"], recipe["max_seq_length"]) for row in dialogues]
    used_inputs = special_tokens_used(tok, [x["input_ids"] for x in encoded])
    used_labels = special_tokens_used(tok, [[t for t in x["labels"] if t != -100] for x in encoded])
    rows = cfg["token_rows"]["tokens"]
    require(sorted(used_inputs) == sorted(rows), f"Special tokens in the training inputs: {used_inputs}")
    require(set(used_labels) <= set(rows), f"Special tokens in the training labels: {used_labels}")
    report["token_rows"] = {
        "token_ids": token_row_ids(cfg),
        "special_tokens_in_inputs": used_inputs,
        "special_tokens_in_labels": used_labels,
        "versions": {"peft": peft.__version__, "transformers": transformers.__version__},
    }
    print(f"token rows {rows}: inputs {used_inputs}, labels {used_labels}", flush=True)

    shipped = load_tokenizer(models["s4_control"], None)  # Base's own (thinking) template, for the record
    report["base_shipped_template_parity"] = token_parity(s2, reference, shipped, dialogues, recipe["max_seq_length"])

    fields = list(cfg["architecture_fields"])
    arch_base, arch_dapt = architecture(models["s4_control"], fields), architecture(models["s4"], fields)
    require(arch_base == arch_dapt, f"DAPT architecture differs from Base: {arch_base} vs {arch_dapt}")
    require(arch_base["architectures"] == ["Qwen3ForCausalLM"], "Unexpected architecture")
    report["architecture"] = arch_base

    print("Hashing the DAPT weights (about 8 GB) …", flush=True)
    t0 = time.monotonic()
    weights = models["s4"] / cfg["dapt_checkpoint"]["expected_weight_file"]
    report["arms"]["s4"]["weights_sha256"] = sha256_file(weights)
    report["arms"]["s4_control"]["revision"] = cfg["base_model"]["revision"]
    report.update(
        status="S4_PREFLIGHT_PASS",
        code_hashes=code_hashes(),
        chat_template_sha256=cfg["chat_template"]["sha256"],
        s2_config_sha256=cfg["recipe"]["s2_config_sha256"],
        s2_runtime_dir=str(s2.folder),
        generation_stop_token_ids=cfg["generation_stop_token_ids"],
        hash_seconds=round(time.monotonic() - t0, 1),
    )
    write_json(out / "result.json", report)
    print("S4_PREFLIGHT_PASS", flush=True)


# ------------------------------------------------------------ lineage checks
def verify_preflight(folder: str, arm: str, model_dir: Path, cfg: dict[str, Any]) -> dict[str, Any]:
    result = read_json(Path(folder) / "result.json")
    require(result.get("status") == "S4_PREFLIGHT_PASS", "Preflight did not pass")
    require(result["code_hashes"] == code_hashes(), "Code changed since preflight")
    require(result["chat_template_sha256"] == cfg["chat_template"]["sha256"], "Template changed since preflight")
    require(result["s2_config_sha256"] == cfg["recipe"]["s2_config_sha256"], "Recipe changed since preflight")
    require(Path(result["arms"][arm]["model_dir"]) == model_dir, f"{arm}: model directory differs from preflight")
    return result


def model_identity(arm: str, model_dir: Path, cfg: dict[str, Any], preflight_result: dict[str, Any]) -> dict[str, Any]:
    identity: dict[str, Any] = {"arm": arm, "model_dir": str(model_dir)}
    if arm == "s4":
        weights = model_dir / cfg["dapt_checkpoint"]["expected_weight_file"]
        print("Re-hashing the DAPT weights …", flush=True)
        digest = sha256_file(weights)
        require(digest == preflight_result["arms"]["s4"]["weights_sha256"], "DAPT weights changed since preflight")
        identity["weights_sha256"] = digest
    else:
        identity.update(model_id=cfg["base_model"]["model_id"], revision=cfg["base_model"]["revision"])
    return identity


def verify_smoke(folder: str, arm: str, identity: dict[str, Any], preflight_sha: str, s2: Any) -> None:
    path = Path(folder)
    result, meta = read_json(path / "result.json"), read_json(path / "run_metadata.json")
    require(result.get("status") == "SMOKE_PASS" and result.get("arm") == arm, f"No passing smoke for {arm}")
    require(result["steps"] == 2 and result["parameter_updated"] is True, "Smoke incomplete")
    require(meta["mode"] == "smoke" and meta["code_hashes"] == code_hashes(), "Smoke code lineage mismatch")
    require(meta["model_identity"] == identity and meta["preflight_result_sha256"] == preflight_sha, "Smoke lineage")
    s2.train_qlora.verify_adapter(path / "epoch-01")


# ---------------------------------------------------------------- training
def learning_rate(step: int, total_steps: int, warm: int, base_lr: float) -> float:
    """S2's schedule: linear warm-up, then cosine decay to 10 % of the base rate."""
    if step < warm:
        return base_lr * min(1.0, (step + 1) / warm)
    return base_lr * max(0.1, 0.5 * (1 + math.cos(math.pi * (step - warm) / max(1, total_steps - warm))))


def train(args: argparse.Namespace) -> None:
    cfg, template = load_config()
    s2 = import_s2(args.s2_runtime_dir)
    train_rows, dev_rows, c = load_s2_data(s2, cfg)
    require(c["micro_batch_size"] == 1, "Only micro-batch 1 is implemented (as in S2)")
    model_dir = (
        check_dapt_dir(args.dapt_dir, cfg)
        if args.arm == "s4"
        else s2.local_snapshot(args.base_cache_dir, _hub(cfg["base_model"]))
    )
    preflight_result = verify_preflight(args.preflight_dir, args.arm, model_dir, cfg)
    preflight_sha = sha256_file(Path(args.preflight_dir) / "result.json")
    identity = model_identity(args.arm, model_dir, cfg, preflight_result)
    if args.mode == "train":
        require(bool(args.smoke_dir), "Training requires --smoke-dir")
        verify_smoke(args.smoke_dir, args.arm, identity, preflight_sha, s2)

    tok = load_tokenizer(model_dir, template)
    tr, dv, token_stats = s2.train_qlora.tokenize_all(tok, train_rows, dev_rows, c)

    import accelerate
    import bitsandbytes
    import peft
    import torch
    import transformers
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import AutoModelForCausalLM, BitsAndBytesConfig

    require(torch.cuda.is_available() and torch.cuda.device_count() == 1, "Require exactly one visible CUDA GPU")
    require(torch.cuda.is_bf16_supported(), "BF16 unsupported on this GPU")
    random.seed(c["seed"])
    torch.manual_seed(c["seed"])
    torch.cuda.manual_seed_all(c["seed"])
    out = new_output_dir(args.output)
    log = out / "metrics.jsonl"

    def emit(record: dict[str, Any]) -> None:
        record = dict(record, time_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        print(json.dumps(record), flush=True)
        with log.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")

    write_json(
        out / "run_metadata.json",
        {
            "mode": args.mode,
            "arm": args.arm,
            "config": c,
            "model_identity": identity,
            "preflight_result_sha256": preflight_sha,
            "chat_template_sha256": cfg["chat_template"]["sha256"],
            "s2_config_sha256": cfg["recipe"]["s2_config_sha256"],
            "code_hashes": code_hashes(),
            "gpu": torch.cuda.get_device_name(0),
            "versions": {
                "python": sys.version.split()[0],
                "torch": torch.__version__,
                "transformers": transformers.__version__,
                "peft": peft.__version__,
                "bitsandbytes": bitsandbytes.__version__,
                "accelerate": accelerate.__version__,
            },
        },
    )
    emit(dict(token_stats, stage="tokenization"))

    bnb = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.bfloat16,
    )
    dtype_kw = {"dtype" if int(transformers.__version__.split(".")[0]) >= 5 else "torch_dtype": torch.bfloat16}
    model = AutoModelForCausalLM.from_pretrained(
        str(model_dir),
        local_files_only=True,
        trust_remote_code=False,
        quantization_config=bnb,
        device_map={"": 0},
        **dtype_kw,
    )
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    modules = {name.split(".")[-1] for name, _ in model.named_modules()}
    require(set(c["target_modules"]) <= modules, "LoRA target modules missing")
    check_versions(cfg, peft.__version__, transformers.__version__)  # v1.1
    ids = token_row_ids(cfg)  # v1.1
    end_id = cfg["special_token_ids"]["<|im_end|>"]  # v1.1
    lora = LoraConfig(**lora_config_kwargs(c, cfg))  # v1.1: S2's settings plus the two token rows
    model = get_peft_model(model, lora)
    params, rows = split_trainable(model, ids, model.config.hidden_size)  # v1.1: LoRA parameters, token rows
    token_row_layers(model, ids)  # v1.1: rows on the input embedding and, tied, on the output layer
    rows_initial = rows.detach().clone()
    emit(
        {
            "stage": "model",
            "trainable_parameters": sum(p.numel() for p in params) + rows.numel(),
            "trainable_token_row_values": rows.numel(),
            "total_parameters": sum(p.numel() for p in model.parameters()),
        }
    )

    def forward_of(x: dict[str, Any]) -> Any:
        ids = torch.tensor([x["input_ids"]], device="cuda", dtype=torch.long)
        labels = torch.tensor([x["labels"]], device="cuda", dtype=torch.long)
        with torch.autocast("cuda", dtype=torch.bfloat16):
            return model(input_ids=ids, attention_mask=torch.ones_like(ids), labels=labels)

    def loss_of(x: dict[str, Any]) -> Any:
        return forward_of(x).loss

    def evaluate(items: list[dict[str, Any]]) -> tuple[float, dict[str, Any]]:
        model.eval()
        total, tokens = 0.0, 0
        counts = (0, 0, 0, 0)  # v1.1: teacher-forced end-of-turn counts from the same forward pass
        with torch.no_grad():
            for x in items:
                out = forward_of(x)
                value = float(out.loss.item())
                require(math.isfinite(value), "Non-finite validation loss")
                total += value * x["n"]
                tokens += x["n"]
                pred = out.logits[0, :-1].argmax(-1).tolist()
                counts = tuple(a + b for a, b in zip(counts, end_of_turn_counts(pred, x["labels"], end_id)))
        model.train()
        return total / tokens, end_of_turn_summary(*counts)

    def save(path: Path) -> str:
        model.save_pretrained(path, safe_serialization=True)
        tok.save_pretrained(path)  # carries S2's chat template
        write_json(
            path / "s4_generation.json",
            {
                "arm": args.arm,
                "stop_token_ids": cfg["generation_stop_token_ids"],
                "chat_template_sha256": cfg["chat_template"]["sha256"],
                "model_identity": identity,
                "package": cfg["package"],
                "token_row_ids": ids,
            },
        )
        hashes = {str(p.relative_to(path)): sha256_file(p) for p in path.rglob("*") if p.is_file()}
        write_json(path / "adapter_file_hashes.json", hashes)
        return s2.train_qlora.verify_adapter(path)

    optimizer = make_optimizer(torch, params, rows, c, cfg)  # v1.1: S2's LoRA group plus the token-row group
    acc = c["gradient_accumulation_steps"]
    smoke = args.mode == "smoke"
    epochs = 1 if smoke else c["epochs"]
    total_steps = 2 if smoke else math.ceil(len(tr) / acc) * epochs
    warm = max(1, int(total_steps * c["warmup_fraction"]))
    dev_items = dv[:2] if smoke else dv
    step = 0
    checkpoints = []
    baseline, baseline_end = evaluate(dev_items)
    emit({"stage": "baseline_dev", "loss": baseline, "subset": smoke, "end_of_turn": baseline_end})
    probe = next(p for n, p in model.named_parameters() if "lora_B" in n and p.requires_grad)
    initial = probe.detach().clone()
    for epoch in range(1, epochs + 1):
        order = list(range(len(tr)))
        random.Random(c["seed"] + epoch).shuffle(order)
        if smoke:
            order = order[: 2 * acc]
        for i in range(0, len(order), acc):
            group = [tr[j] for j in order[i : i + acc]]
            tokens = sum(x["n"] for x in group)
            optimizer.zero_grad(set_to_none=True)
            rates = set_learning_rates(optimizer, learning_rate(step, total_steps, warm, 1.0))  # v1.1: per group
            lr = rates["lora"]
            running = 0.0
            for x in group:
                value = loss_of(x)
                require(bool(torch.isfinite(value).item()), "Non-finite training loss")
                running += float(value.detach()) * x["n"]
                (value * x["n"] / tokens).backward()
            norm = torch.nn.utils.clip_grad_norm_(params, c["max_grad_norm"])
            row_norm = torch.nn.utils.clip_grad_norm_([rows], cfg["token_rows"]["max_grad_norm"])  # v1.1: separately
            require(bool(torch.isfinite(norm).item()) and bool(torch.isfinite(row_norm).item()), "Non-finite gradient")
            optimizer.step()
            step += 1
            emit(
                {
                    "stage": "update",
                    "epoch": epoch,
                    "step": step,
                    "loss": running / tokens,
                    "lr": lr,
                    "gradient_norm": float(norm),
                    "token_rows_lr": rates["token_rows"],
                    "token_rows_gradient_norm": float(row_norm),
                    "peak_gpu_GiB": torch.cuda.max_memory_allocated() / 2**30,
                }
            )
        dev_loss, dev_end = evaluate(dev_items)
        path = out / f"epoch-{epoch:02}"
        manifest_sha = save(path)
        emit({"stage": "epoch", "epoch": epoch, "dev_loss": dev_loss, "end_of_turn": dev_end, "checkpoint": str(path)})
        checkpoints.append(
            {
                "epoch": epoch,
                "name": path.name,
                "dev_loss": dev_loss,
                "end_of_turn": dev_end,
                "adapter_hash_manifest_sha256": manifest_sha,
            }
        )
    require(step == total_steps and not torch.equal(probe.detach(), initial), "Step count or LoRA update failure")
    require(not torch.equal(rows.detach(), rows_initial), "Token rows were not updated")  # v1.1
    write_json(
        out / "result.json",
        {
            "status": "SMOKE_PASS" if smoke else "TRAIN_COMPLETE",
            "arm": args.arm,
            "steps": step,
            "baseline_dev_loss": baseline,
            "baseline_end_of_turn": baseline_end,
            "checkpoints": checkpoints,
            "token_rows": {
                "token_ids": ids,
                "learning_rate": cfg["token_rows"]["learning_rate"],
                "initial_norms": [round(float(v), 4) for v in rows_initial.float().norm(dim=1)],
                "final_norms": [round(float(v), 4) for v in rows.detach().float().norm(dim=1)],
            },
            "parameter_updated": True,
            "selection": "NONE: development NLL is recorded, not used to choose an adapter",
        },
    )
    print("PASS", args.mode, args.arm, flush=True)


# ------------------------------------------------------------ v1.1 check
def check(args: argparse.Namespace) -> None:
    """End-of-turn gate: the epoch-02 adapter, loaded in BF16 as the comparison loads it, must end its turns."""
    cfg, template = load_config()
    gate = cfg["end_of_turn_gate"]
    s2 = import_s2(args.s2_runtime_dir)
    train_rows, dev_rows, c = load_s2_data(s2, cfg)
    model_dir = (
        check_dapt_dir(args.dapt_dir, cfg)
        if args.arm == "s4"
        else s2.local_snapshot(args.base_cache_dir, _hub(cfg["base_model"]))
    )
    preflight_result = verify_preflight(args.preflight_dir, args.arm, model_dir, cfg)
    preflight_sha = sha256_file(Path(args.preflight_dir) / "result.json")
    identity = model_identity(args.arm, model_dir, cfg, preflight_result)
    run = Path(args.train_dir)
    result, meta = read_json(run / "result.json"), read_json(run / "run_metadata.json")
    require(
        result.get("status") == "TRAIN_COMPLETE" and result.get("arm") == args.arm,
        f"No completed training of {args.arm}",
    )
    require(meta["mode"] == "train" and meta["code_hashes"] == code_hashes(), "Training code lineage mismatch")
    require(meta["model_identity"] == identity and meta["preflight_result_sha256"] == preflight_sha, "Training lineage")
    ckpt = {x["name"]: x for x in result["checkpoints"]}[gate["adapter"]]
    adapter = run / gate["adapter"]
    manifest = s2.train_qlora.verify_adapter(adapter)
    require(manifest == ckpt["adapter_hash_manifest_sha256"], "Adapter differs from its training record")
    ids = token_row_ids(cfg)
    end_id = cfg["special_token_ids"]["<|im_end|>"]
    require(
        read_json(adapter / "adapter_config.json").get("trainable_token_indices") == ids, "Adapter lacks token rows"
    )
    stops = list(cfg["generation_stop_token_ids"])

    import peft
    import torch
    import transformers
    from peft import PeftModel
    from transformers import AutoModelForCausalLM

    check_versions(cfg, peft.__version__, transformers.__version__)
    device = CHECK_DEVICE
    if device == "cuda":
        require(torch.cuda.is_available() and torch.cuda.device_count() == 1, "Require exactly one visible CUDA GPU")
        require(torch.cuda.is_bf16_supported(), "BF16 unsupported on this GPU")
        torch.cuda.manual_seed_all(c["seed"])
    random.seed(c["seed"])
    torch.manual_seed(c["seed"])
    out = new_output_dir(args.output)
    tok = load_tokenizer(model_dir, template)
    check_special_tokens(tok, cfg, args.arm)
    dtype_kw = {"dtype" if int(transformers.__version__.split(".")[0]) >= 5 else "torch_dtype": torch.bfloat16}
    model = AutoModelForCausalLM.from_pretrained(
        str(model_dir),
        local_files_only=True,
        trust_remote_code=False,
        device_map={"": 0 if device == "cuda" else device},
        **dtype_kw,
    )
    model.generation_config.eos_token_id = stops
    model.requires_grad_(False)
    model.eval()
    probe_msgs = [
        dev_rows[0]["messages"][0],
        {"role": "user", "content": "What distinguishes a definition from an example?"},
    ]
    require(probe_msgs[0]["role"] == "system", "Unexpected development dialogue format")
    probe_ids = torch.tensor([s2.train_qlora.ids(tok, probe_msgs, True)], device=device)

    def probe() -> Any:
        with torch.inference_mode():
            return model(input_ids=probe_ids, attention_mask=torch.ones_like(probe_ids)).logits[0, -1].float().cpu()

    base = probe()
    model = PeftModel.from_pretrained(model, str(adapter), is_trainable=False, local_files_only=True)
    model.eval()
    layers = token_row_layers(model, ids)
    with model.disable_adapter():
        off = float((probe() - base).abs().max())
    on = float((probe() - base).abs().max())
    require(off <= 0.02 and on > 0.02, f"Adapter activation probe failed (off {off}, on {on})")
    require(list(model.generation_config.eos_token_id) == stops, "Stop tokens lost")
    adapter_rows = layers["embedding"].token_adapter
    trained = adapter_rows.trainable_tokens_delta["default"].detach().float()
    original = adapter_rows.trainable_tokens_original["default"].detach().float()

    # Teacher-forced end-of-turn counts on the 25 development dialogues (BF16, as generation runs).
    _tr, dv, _stats = s2.train_qlora.tokenize_all(tok, train_rows[:1], dev_rows, c)
    counts = (0, 0, 0, 0)
    with torch.inference_mode():
        for x in dv:
            t = torch.tensor([x["input_ids"]], device=device)
            pred = model(input_ids=t, attention_mask=torch.ones_like(t)).logits[0, :-1].argmax(-1).tolist()
            counts = tuple(a + b for a, b in zip(counts, end_of_turn_counts(pred, x["labels"], end_id)))
    teacher = end_of_turn_summary(*counts)

    # Free generation: first user turn of each development dialogue, as the comparison generates.
    answers = []
    for row in dev_rows:
        msgs = row["messages"][:2]
        require([m["role"] for m in msgs] == ["system", "user"], "Unexpected development dialogue format")
        inp = s2.train_qlora.ids(tok, msgs, True)
        t = torch.tensor([inp], device=device)
        with torch.inference_mode():
            gen = model.generate(
                input_ids=t,
                attention_mask=torch.ones_like(t),
                do_sample=False,
                max_new_tokens=gate["max_new_tokens"],
                use_cache=True,
                pad_token_id=tok.eos_token_id,
            )
        new = gen[0, len(inp) :].tolist()
        text = tok.decode(new, skip_special_tokens=True).strip()
        answers.append(
            {
                "example_id": row["example_id"],
                "user": msgs[1]["content"],
                "assistant": text,
                "generated_tokens": len(new),
                "generation_reached_limit": len(new) >= gate["max_new_tokens"],
                "stop_token": new[-1] if new and new[-1] in stops else None,
                "empty_response": not text,
                "junk_characters": has_junk(text),
            }
        )
    n = len(answers)
    limit = sum(a["generation_reached_limit"] for a in answers)
    empty = sum(a["empty_response"] for a in answers)
    ok = limit / n <= gate["max_limit_share"] and empty <= gate["max_empty_answers"]
    status = "END_OF_TURN_PASS" if ok else "END_OF_TURN_FAIL"
    with (out / "answers.jsonl").open("x", encoding="utf-8") as f:  # development dialogues only
        for a in answers:
            f.write(json.dumps(a, ensure_ascii=False, sort_keys=True) + "\n")
    write_json(
        out / "result.json",
        {
            "status": status,
            "arm": args.arm,
            "adapter": gate["adapter"],
            "adapter_hash_manifest_sha256": manifest,
            "train_result_sha256": sha256_file(run / "result.json"),
            "preflight_result_sha256": preflight_sha,
            "code_hashes": code_hashes(),
            "model_identity": identity,
            "versions": {
                "torch": torch.__version__,
                "transformers": transformers.__version__,
                "peft": peft.__version__,
                "device": torch.cuda.get_device_name(0) if device == "cuda" else device,
            },
            "probe": {"disabled_max_abs_delta": off, "enabled_max_abs_delta": on},
            "token_rows": {
                "token_ids": ids,
                "original_norms": [round(float(v), 4) for v in original.norm(dim=1)],
                "trained_norms": [round(float(v), 4) for v in trained.norm(dim=1)],
                "moved_by": [round(float(v), 4) for v in (trained - original).norm(dim=1)],
            },
            "teacher_forced": teacher,
            "generation": {
                "answers": n,
                "calls_at_limit": limit,
                "empty_answers": empty,
                "stopped_by": {str(k): sum(a["stop_token"] == k for a in answers) for k in [*stops, None]},
                "answers_with_junk_characters": sum(a["junk_characters"] for a in answers),
                "mean_words": round(sum(len(a["assistant"].split()) for a in answers) / n, 1),
            },
            "gate": {"max_limit_share": gate["max_limit_share"], "max_empty_answers": gate["max_empty_answers"]},
            "answers_sha256": sha256_file(out / "answers.jsonl"),
        },
    )
    print(
        f"{args.arm} {status}: limit {limit}/{n}, empty {empty}, junk {sum(a['junk_characters'] for a in answers)}, "
        f"end recall {teacher['end_recall']}, premature {teacher['premature_end_rate']}",
        flush=True,
    )
    require(ok, f"End-of-turn gate failed for {args.arm}; see {out / 'result.json'}")


# --------------------------------------------------------------------- CLI
def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--mode", choices=["preflight", "smoke", "train", "check"], required=True)
    p.add_argument("--arm", choices=ARMS, help="Required for smoke and train")
    p.add_argument("--s2-runtime-dir", required=True, help="Frozen S2 runtime folder (with frozen/)")
    p.add_argument("--instruct-cache-dir", help="HF hub cache with Qwen3-4B-Instruct-2507 (preflight)")
    p.add_argument("--base-cache-dir", required=True, help="HF hub cache with Qwen3-4B-Base")
    p.add_argument("--dapt-dir", required=True, help="DAPT pilot best_model directory")
    p.add_argument("--preflight-dir", help="Passing preflight output (smoke and train)")
    p.add_argument("--smoke-dir", help="Passing smoke output of the same arm (train)")
    p.add_argument("--train-dir", help="Completed training run of the same arm (check)")
    p.add_argument("--output", required=True)
    a = p.parse_args(argv)
    if a.mode == "preflight" and not a.instruct_cache_dir:
        p.error("preflight needs --instruct-cache-dir (S2's tokenizer is the reference)")
    if a.mode in ("smoke", "train", "check") and not (a.arm and a.preflight_dir):
        p.error(f"{a.mode} needs --arm and --preflight-dir")
    if a.mode == "train" and not a.smoke_dir:
        p.error("train needs --smoke-dir (a passing smoke of the same arm)")
    if a.mode == "check" and not a.train_dir:
        p.error("check needs --train-dir (a completed training run of the same arm)")
    return a


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
    try:
        if args.mode == "preflight":
            preflight(args)
        elif args.mode == "check":
            check(args)
        else:
            train(args)
    except S4Error as exc:
        print(f"FAILED: {exc}", file=sys.stderr, flush=True)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
