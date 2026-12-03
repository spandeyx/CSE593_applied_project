#!/usr/bin/env python3
"""S0-S4 comparison v1.2 on ASU Sol: one question set, six arms, blinded output for scoring.

The arms are run with the frozen code that defined them; nothing is re-implemented
that can be imported:

  S0, S2       the S2 v1.0 development-run procedure (matched no-retrieval prompt,
               S2's chat-template call, greedy, 384 new tokens); S2 = epoch-02 adapter.
               S2's own `verify_run` checks the training lineage.
  S1, S3       the S1/S3 integration package as frozen (`Context`: retrieval, index, prompt;
               `HFBackend`), turns handled by grounded policy v1.1 (integration v1.1:
               narrower quote rule, no excerpts for plain-reasoning turns; mode "auto").
  S4, S4_ctrl  the S0/S2 procedure (the condition they were trained in) with the DAPT
               or Base weights, the S4 package's tokenizer (S2's pinned chat template),
               stop tokens 151645/151643 and their own epoch-02 adapter.

v1.0 ran S4 and S4-control with retrieval, which they were never trained for; both looped
until the token limit. v1.1 ran them without retrieval and still found them looping: the
Base family's chat-token rows are untrained. v1.2 uses the S4 v1.1 adapters, which train
those two rows and passed their own end-of-turn check. Two mechanical gates (spec "health"):

  smoke      one GPU, dev set only: the first turn of 8 items per arm. `generate` refuses
             any arm that has not passed it with the same code, data and weights.
  package    refuses to blind runs in which an arm fails the same gate on the full set.

Commands (each refuses an existing output directory):
  preflight  CPU: every code, data, adapter and weight pin; the question set; tokenizer checks
  smoke      one GPU: the gate above; writes the smoke answers (dev only) for inspection
  generate   one GPU: the given arms in turn, each into <output>/<arm>/
  package    CPU: checks all six arm runs, writes blinded_review.jsonl, review batches,
             PRIVATE_arm_mapping.jsonl (keep separate) and mechanical_summary.json

The question file is never printed. See ../README.md for the commands on Sol.
"""

from __future__ import annotations

import argparse
import gc
import importlib
import json
import os
import random
import shutil
import sys
import time
from pathlib import Path
from typing import Any

from harness_common import (
    ARMS,
    HERE,
    SPEC,
    arm_health,
    blind,
    canonical,
    check_pinned_files,
    health_line,
    load_questions,
    matched_turn,
    mechanical_summary,
    new_dir,
    own_code_hashes,
    payload_sha,
    previous_run_check,
    private_commitment,
    public_turn,
    read_json,
    read_jsonl,
    reproduction_check,
    require,
    review_batches,
    run_items,
    sha256_file,
    write_json,
    write_jsonl,
)

os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
PACKAGE = HERE.parent
S4_RUN_NAMES = dict(SPEC["s4"]["run_names"])  # S4 v1.1 training runs (trainable chat-token rows)
S4_CHECK_NAMES = dict(SPEC["s4"]["check_run_names"])  # their end-of-turn checks
S4_ARM_LABELS = {"S4": "s4", "S4_control": "s4_control"}
UNCHANGED_SINCE_V1_0 = ("S0", "S2")  # same definition as in v1.0 (cross-checked at packaging)


def utc() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat()


def import_from(folder: Path, names: tuple[str, ...]) -> list[Any]:
    """Import modules from a frozen package folder (already hash-checked) and prove where they came from."""
    folder = folder.resolve()
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
    modules = [importlib.import_module(n) for n in names]
    for m in modules:
        require(Path(m.__file__).resolve().parent == folder, f"Imported {m.__name__} from the wrong folder")
    return modules


# ------------------------------------------------------------ environment
class Frozen:
    """The frozen packages, imported and verified; lineage of every arm's weights."""

    def __init__(self, a: argparse.Namespace, *, hash_dapt: bool):
        self.a = a
        s2_dir, int_dir, s4_runtime = Path(a.s2_runtime_dir), Path(a.integration_dir), Path(a.s4_dir) / "runtime"
        check_pinned_files(s2_dir, SPEC["s2"]["code_sha256"], "S2 runtime")
        check_pinned_files(int_dir, SPEC["integration"]["code_sha256"], "Integration runtime")
        check_pinned_files(s4_runtime, SPEC["s4"]["code_sha256"], "S4 runtime")
        require(sha256_file(s2_dir / "frozen" / "config.json") == SPEC["s2"]["config_sha256"], "S2 config changed")
        self.common, self.train_qlora, self.dev_inference = import_from(
            s2_dir, ("common", "train_qlora", "development_inference")
        )
        self.int_core, self.int_runtime = import_from(int_dir, ("integration_core", "integration_runtime"))
        # S1/S3 grounded policy v1.1: imports the frozen modules above and checks their pins itself.
        v11_dir = Path(a.integration_v11_dir)
        check_pinned_files(v11_dir, SPEC["integration_v1_1"]["code_sha256"], "Integration v1.1 runtime")
        (self.int_v11,) = import_from(v11_dir, ("integration_v1_1",))
        self.int_v11.check_frozen()
        require(self.int_v11.core is self.int_core and self.int_v11.runtime is self.int_runtime, "v1.1 frozen import")
        (self.s4mod,) = import_from(s4_runtime, ("s4_train",))

        # S0/S2: S2's own checks (frozen data, code, both epochs, metrics, snapshot).
        frozen = s2_dir / "frozen"
        self.instruct, self.s2cfg, self.s2_lineage = self.dev_inference.verify_run(
            str(frozen), a.s2_train_dir, a.instruct_cache_dir
        )
        require(self.s2_lineage["training_result_sha256"] == SPEC["s2"]["training_result_sha256"], "S2 training run")
        require(
            self.s2_lineage["checkpoint_hashes"]["epoch-02"] == SPEC["s2"]["epoch_02_manifest_sha256"],
            "S2 epoch-02 adapter differs from the pinned one",
        )
        self.matched_prompt = (frozen / "matched_no_rag_prompt.txt").read_text().strip()
        require(sha256_file(frozen / "matched_no_rag_prompt.txt") == SPEC["s2"]["matched_prompt_sha256"], "Prompt")
        gen = SPEC["generation"]
        require(
            (
                self.s2cfg["evaluation_max_new_tokens"],
                self.s2cfg["evaluation_max_input_tokens"],
                self.s2cfg["evaluation_seed"],
                self.s2cfg["evaluation_do_sample"],
            )
            == (gen["max_new_tokens"], gen["max_input_tokens"], gen["seed"], gen["do_sample"]),
            "S2 evaluation settings differ from the comparison's",
        )

        # S1/S3/S4: the integration context (legacy pins, index, registry, prompt, S3 adapter).
        self.ctx = self.int_runtime.Context(a.repo_root, a.instruct_cache_dir)
        ispec = self.int_core.SPEC
        require(
            (ispec["max_new_tokens"], ispec["max_input_tokens"], ispec["seed"], ispec["do_sample"])
            == (gen["max_new_tokens"], gen["max_input_tokens"], gen["seed"], gen["do_sample"]),
            "Integration generation settings differ from the comparison's",
        )
        require(self.ctx.snapshot.resolve() == Path(self.instruct).resolve(), "S1/S3 and S0/S2 use different snapshots")

        # S4 / S4-control: training lineage, adapters, starting weights, template.
        self.s4cfg, self.template = self.s4mod.load_config()
        self.s4 = {arm: self._s4_arm(arm, hash_dapt) for arm in S4_RUN_NAMES}

    def _s4_arm(self, arm: str, hash_dapt: bool) -> dict[str, Any]:
        run = Path(self.a.s4_runs_dir) / S4_RUN_NAMES[arm]
        result = read_json(run / "result.json")
        require(result["status"] == "TRAIN_COMPLETE" and result["arm"] == S4_ARM_LABELS[arm], f"{arm}: training")
        require(result["steps"] == SPEC["s4"]["training_steps"], f"{arm}: step count")
        ckpt = {c["name"]: c for c in result["checkpoints"]}["epoch-02"]
        adapter = run / "epoch-02"
        manifest = self.train_qlora.verify_adapter(adapter)  # S2's check: every file hashed, nothing extra
        require(manifest == ckpt["adapter_hash_manifest_sha256"], f"{arm}: adapter differs from its training record")
        # v1.2: no hash is known before training; the adapter must be the one its own end-of-turn check passed.
        check_path = Path(self.a.s4_runs_dir) / S4_CHECK_NAMES[arm] / "result.json"
        check = read_json(check_path)
        require(
            check["status"] == "END_OF_TURN_PASS" and check["arm"] == S4_ARM_LABELS[arm],
            f"{arm}: no passing end-of-turn check",
        )
        require(
            check["adapter"] == "epoch-02" and check["adapter_hash_manifest_sha256"] == manifest,
            f"{arm}: end-of-turn check is of another adapter",
        )
        require(check["train_result_sha256"] == sha256_file(run / "result.json"), f"{arm}: check is of another run")
        require(check["code_hashes"] == SPEC["s4"]["code_sha256"], f"{arm}: check ran with other S4 code")
        gen = read_json(adapter / "s4_generation.json")
        require(gen["arm"] == S4_ARM_LABELS[arm], f"{arm}: generation record arm")
        require(gen["stop_token_ids"] == self.s4cfg["generation_stop_token_ids"], f"{arm}: stop tokens")
        require(gen["chat_template_sha256"] == self.s4cfg["chat_template"]["sha256"], f"{arm}: chat template")
        ac = read_json(adapter / "adapter_config.json")
        require(ac["peft_type"] == "LORA" and ac["r"] == 16 and ac["lora_alpha"] == 32, f"{arm}: LoRA settings")
        rows = SPEC["s4"]["token_row_ids"]
        require(ac.get("trainable_token_indices") == rows, f"{arm}: adapter does not train the chat-token rows")
        require(gen.get("token_row_ids") == rows and gen.get("package") == SPEC["s4"]["package"], f"{arm}: S4 package")
        if arm == "S4":
            model_dir = self.s4mod.check_dapt_dir(self.a.dapt_dir, self.s4cfg)
            weights = model_dir / self.s4cfg["dapt_checkpoint"]["expected_weight_file"]
            require(gen["model_identity"]["weights_sha256"] == SPEC["s4"]["dapt_weights_sha256"], "S4: DAPT identity")
            if hash_dapt:
                print("Hashing the DAPT weights …", flush=True)
                require(sha256_file(weights) == SPEC["s4"]["dapt_weights_sha256"], "S4: DAPT weights changed")
        else:
            base = self.s4cfg["base_model"]
            model_dir = self.common_snapshot(self.a.base_cache_dir, base["model_id"], base["revision"])
            require(gen["model_identity"]["revision"] == base["revision"], "S4_control: base revision")
        require(Path(gen["model_identity"]["model_dir"]).resolve() == model_dir.resolve(), f"{arm}: weights folder")
        return {
            "adapter_dir": adapter,
            "model_dir": model_dir,
            "adapter_manifest_sha256": manifest,
            "check_result_sha256": sha256_file(check_path),
        }

    def common_snapshot(self, cache: str, model_id: str, revision: str) -> Path:
        return Path(self.dev_inference.local_snapshot(cache, {"model_id": model_id, "revision": revision}))

    def identity(self) -> dict[str, Any]:
        return {
            "own_code": own_code_hashes(),
            "s2_lineage": self.s2_lineage,
            "integration": self.ctx.identity(),
            "integration_v1_1": {
                "version": self.int_v11.VERSION,
                "code_sha256": SPEC["integration_v1_1"]["code_sha256"],
            },
            "s4_adapters": {arm: v["adapter_manifest_sha256"] for arm, v in self.s4.items()},
            "s4_end_of_turn_checks": {arm: v["check_result_sha256"] for arm, v in self.s4.items()},
            "s4_model_dirs": {arm: str(v["model_dir"]) for arm, v in self.s4.items()},
            "dapt_weights_sha256": SPEC["s4"]["dapt_weights_sha256"],
            "chat_template_sha256": self.s4cfg["chat_template"]["sha256"],
        }


# --------------------------------------------------------------- backends
class MatchedArm:
    """S0 or S2 exactly as in the S2 development run (development_inference.main).

    S4 and S4_control run the same procedure (prompt, encoding, greedy settings) with their own
    weights, the S4 package's tokenizer carrying S2's chat template, and their own adapter.
    """

    def __init__(self, fz: Frozen, arm: str):
        import torch
        import transformers
        from transformers import AutoModelForCausalLM, AutoTokenizer

        require(
            torch.cuda.is_available() and torch.cuda.device_count() == 1 and torch.cuda.is_bf16_supported(),
            "One BF16 CUDA GPU required",
        )
        self.torch, self.fz, self.arm = torch, fz, arm
        s4 = arm in S4_RUN_NAMES
        seed = SPEC["generation"]["seed"]
        if s4:
            random.seed(seed)  # as v1.0's S4 backend did; greedy decoding does not use it
        torch.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        kw = {"local_files_only": True, "trust_remote_code": False}
        if s4:
            model_dir, adapter_dir = fz.s4[arm]["model_dir"], fz.s4[arm]["adapter_dir"]
            self.tok = fz.s4mod.load_tokenizer(model_dir, fz.template)  # S2's chat template
            fz.s4mod.check_special_tokens(self.tok, fz.s4cfg, arm)
        else:
            model_dir = Path(fz.instruct)
            adapter_dir = Path(fz.a.s2_train_dir) / "epoch-02" if SPEC["arms"][arm]["adapter"] else None
            self.tok = AutoTokenizer.from_pretrained(str(fz.instruct), **kw)
        dtype = {"dtype" if int(transformers.__version__.split(".")[0]) >= 5 else "torch_dtype": torch.bfloat16}
        self.model = AutoModelForCausalLM.from_pretrained(str(model_dir), **kw, **dtype, device_map={"": 0})
        if s4:
            require(self.model.get_input_embeddings().weight.dtype == torch.bfloat16, f"{arm}: expected BF16 weights")
            # The Base family stops only at <|endoftext|> by default; S4 was trained to end turns with <|im_end|>.
            self.model.generation_config.eos_token_id = list(fz.s4cfg["generation_stop_token_ids"])
            self.model.requires_grad_(False)
        self.model.eval()
        self.probes: dict[str, Any] = {"adapter_loaded": False}
        if adapter_dir is not None:
            from peft import PeftModel

            base = self._probe()
            self.model = PeftModel.from_pretrained(
                self.model, str(adapter_dir), is_trainable=False, local_files_only=True
            )
            self.model.eval()
            if s4:
                self.probes = self._check_s4_adapter(base)
            else:
                delta = float((self._probe() - base).abs().max().item())
                require(delta > 0, "Adapter has no effect")
                self.probes = {"adapter_loaded": True, "enabled_max_abs_delta": delta}
        if s4:
            require(
                list(self.model.generation_config.eos_token_id) == fz.s4cfg["generation_stop_token_ids"],
                f"{arm}: stop tokens lost",
            )
        self.versions = versions(torch, transformers)
        self.eos = self.model.generation_config.eos_token_id

    def _check_s4_adapter(self, base: Any) -> dict[str, Any]:
        """The checks v1.0 ran for S4 (layer count, scaling, disabled = base, enabled differs), plus v1.2's:
        the two chat-token rows are on the input embedding and, tied, on the output layer."""
        self.fz.s4mod.token_row_layers(self.model, SPEC["s4"]["token_row_ids"])
        layers = [m for m in self.model.modules() if hasattr(m, "lora_A") and "default" in m.lora_A]
        require(
            len(layers) == SPEC["s4"]["lora_layers"]
            and all(not m.merged and float(m.scaling["default"]) == SPEC["s4"]["lora_scaling"] for m in layers),
            f"{self.arm}: adapter layer count or scaling",
        )
        with self.model.disable_adapter():
            off = float((self._probe() - base).abs().max().item())
        on = float((self._probe() - base).abs().max().item())
        require(off <= 0.02 and on > 0.02, f"{self.arm}: adapter activation probe failed")
        return {
            "adapter_loaded": True,
            "token_rows_tied": True,
            "scaled_layers": len(layers),
            "disabled_max_abs_delta": off,
            "enabled_max_abs_delta": on,
        }

    def _probe(self) -> Any:
        q = [
            {"role": "system", "content": self.fz.matched_prompt},
            {"role": "user", "content": "What distinguishes a definition from an example?"},
        ]
        t = self.torch.tensor([self.fz.train_qlora.ids(self.tok, q, True)], device="cuda")
        with self.torch.inference_mode():
            v = self.model(input_ids=t, attention_mask=self.torch.ones_like(t), use_cache=False).logits[0, -1]
        v = v.float().cpu()
        require(self.torch.isfinite(v).all().item(), "Non-finite probe logits")
        return v

    def start(self) -> list:
        return [{"role": "system", "content": self.fz.matched_prompt}]

    def step(self, history: list, user: str) -> tuple[dict[str, Any], list]:
        torch, gen = self.torch, SPEC["generation"]
        history = [*history, {"role": "user", "content": user}]
        inp = self.fz.train_qlora.ids(self.tok, history, True)
        require(0 < len(inp) <= gen["max_input_tokens"], "Input limit exceeded; refusing to drop history")
        t = torch.tensor([inp], device="cuda")
        torch.cuda.synchronize()
        t0 = time.monotonic()
        with torch.inference_mode():
            out = self.model.generate(
                input_ids=t,
                attention_mask=torch.ones_like(t),
                do_sample=False,
                max_new_tokens=gen["max_new_tokens"],
                use_cache=True,
                pad_token_id=self.tok.eos_token_id,
            )
        torch.cuda.synchronize()
        new = out[0, len(inp) :]
        answer = self.tok.decode(new, skip_special_tokens=True).strip()
        turn = matched_turn(
            user,
            answer,
            input_tokens=len(inp),
            generated=len(new),
            limit=gen["max_new_tokens"],
            seconds=time.monotonic() - t0,
            prompt_sha=payload_sha(inp),
        )
        return turn, [*history, {"role": "assistant", "content": answer}]

    def close(self) -> None:
        del self.model
        gc.collect()
        self.torch.cuda.empty_cache()


class GroundedArm:
    """S1 or S3: frozen integration context and backend; turns handled by grounded policy v1.1."""

    def __init__(self, fz: Frozen, arm: str):
        require(arm in ("S1", "S3"), f"{arm} is not a grounded arm")
        self.fz, self.arm = fz, arm
        self.backend = fz.int_runtime.HFBackend(fz.ctx, arm)  # unchanged frozen backend and adapter checks
        self.probes, self.versions = self.backend.probes, self.backend.versions
        self.eos = self.backend.model.generation_config.eos_token_id

    def start(self) -> list:
        return []

    def step(self, history: list, user: str) -> tuple[dict[str, Any], list]:
        return self.fz.int_v11.handle(self.fz.ctx, self.backend, history, user, SPEC["integration"]["mode"])

    def close(self) -> None:
        self.backend.close()


def make_runner(fz: Frozen, arm: str) -> Any:
    return MatchedArm(fz, arm) if SPEC["arms"][arm]["pipeline"] == "matched" else GroundedArm(fz, arm)


def versions(torch: Any, transformers: Any) -> dict[str, str]:
    out = {"torch": torch.__version__, "transformers": transformers.__version__, "gpu": torch.cuda.get_device_name(0)}
    try:
        import peft

        out["peft"] = peft.__version__
    except ImportError:
        pass
    return out


# --------------------------------------------------------------- commands
def matched_messages(prompt: str, user_turns: list[str]) -> list[dict[str, str]]:
    """A whole item as the matched arms see it, with a fixed placeholder for earlier answers."""
    msgs = [{"role": "system", "content": prompt}]
    for k, user in enumerate(user_turns):
        msgs.append({"role": "user", "content": user})
        if k < len(user_turns) - 1:
            msgs.append({"role": "assistant", "content": "Placeholder answer."})
    return msgs


def preflight(a: argparse.Namespace) -> None:
    items = load_questions(a.questions, a.set)
    fz = Frozen(a, hash_dapt=True)
    import transformers

    # The S4 tokenizers with S2's template must encode the matched prompts exactly as Instruct does.
    ref = transformers.AutoTokenizer.from_pretrained(str(fz.instruct), local_files_only=True)
    ids = fz.train_qlora.ids
    parity = {}
    for arm in S4_RUN_NAMES:
        tok = fz.s4mod.load_tokenizer(fz.s4[arm]["model_dir"], fz.template)
        fz.s4mod.check_special_tokens(tok, fz.s4cfg, arm)
        same = 0
        for item in items:
            msgs = matched_messages(fz.matched_prompt, item["user_turns"])
            same += ids(ref, msgs, True) == ids(tok, msgs, True)
        require(same == len(items), f"{arm}: prompt tokens differ from Instruct's on {len(items) - same} items")
        parity[arm] = f"{same}/{len(items)}"
    out = new_dir(a.output)
    write_json(
        out / "result.json",
        {
            "status": "COMPARISON_PREFLIGHT_PASS",
            "set": a.set,
            "questions_sha256": sha256_file(a.questions),
            "items": len(items),
            "user_turns": sum(len(x["user_turns"]) for x in items),
            "private_commitment": private_commitment(a.private_manifest) if a.set == "private" else {"checked": False},
            "matched_prompt_token_parity": parity,
            "identity": fz.identity(),
            "finished_utc": utc(),
        },
    )
    print("COMPARISON_PREFLIGHT_PASS", a.set, len(items), "items", flush=True)


def checked_environment(a: argparse.Namespace) -> tuple[list[dict], dict[str, Any], str, Frozen]:
    """Question set, passing preflight of this set, and the frozen packages unchanged since that preflight."""
    items = load_questions(a.questions, a.set)
    pre = read_json(Path(a.preflight_dir) / "result.json")
    require(pre["status"] == "COMPARISON_PREFLIGHT_PASS" and pre["set"] == a.set, "No passing preflight for this set")
    require(pre["questions_sha256"] == sha256_file(a.questions), "Question file differs from preflight")
    fz = Frozen(a, hash_dapt="S4" in a.arms)
    require(json.loads(json.dumps(fz.identity())) == pre["identity"], "Code, data or weights changed since preflight")
    return items, pre, sha256_file(Path(a.preflight_dir) / "result.json"), fz


def smoke(a: argparse.Namespace) -> None:
    """The mechanical gate on a small sample before any full run (development set only)."""
    require(a.set == "dev", "The smoke test runs on the development set only")
    items, pre, pre_sha, fz = checked_environment(a)
    items = items[: SPEC["health"]["smoke_items"]]
    out = new_dir(a.output)
    arms, records = {}, []
    for arm in a.arms:
        runner = make_runner(fz, arm)
        rows = []
        try:
            for item in items:
                turn, _ = runner.step(runner.start(), item["user_turns"][0])
                require(turn["user"] == item["user_turns"][0], "Turn record does not match the question")
                rows.append({"arm": arm, "item_id": item["item_id"], "turns": [turn]})
        finally:
            runner.close()
        if SPEC["arms"][arm]["pipeline"] == "grounded":
            fz.ctx.verify_adapter()
        health = arm_health(arm, rows)
        arms[arm] = {"health": health, "probes": runner.probes, "versions": runner.versions, "eos_token_id": runner.eos}
        records += rows
        print(health_line(arm, health), flush=True)
    write_jsonl(out / "smoke_transcripts.jsonl", records)  # development questions only: for reading
    write_jsonl(
        out / "smoke_answers.jsonl",
        [
            {"arm": r["arm"], "item_id": r["item_id"], **public_turn(SPEC["arms"][r["arm"]]["pipeline"], r["turns"][0])}
            for r in records
        ],
    )
    ok = all(v["health"]["ok"] for v in arms.values())
    status = "COMPARISON_SMOKE_PASS" if ok else "COMPARISON_SMOKE_FAIL"
    write_json(
        out / "result.json",
        {
            "status": status,
            "set": a.set,
            "items": len(items),
            "preflight_result_sha256": pre_sha,
            "identity": pre["identity"],
            "arms": arms,
            "smoke_transcripts_sha256": sha256_file(out / "smoke_transcripts.jsonl"),
            "finished_utc": utc(),
        },
    )
    print(status, len(arms), "arms", flush=True)


def require_smoke(smoke_dir: str, arms: list[str], identity: dict[str, Any]) -> str:
    """A passing smoke test of every requested arm, run with the same code, data and weights."""
    path = Path(smoke_dir) / "result.json"
    s = read_json(path)
    require(s["status"] == "COMPARISON_SMOKE_PASS", "The smoke test did not pass; see its result.json")
    require(s["identity"] == identity, "Code, data or weights changed since the smoke test")
    missing = [arm for arm in arms if arm not in s["arms"] or not s["arms"][arm]["health"]["ok"]]
    require(not missing, "No passing smoke test for: " + ", ".join(missing))
    return sha256_file(path)


def generate(a: argparse.Namespace) -> None:
    items, pre, pre_sha, fz = checked_environment(a)
    smoke_sha = require_smoke(a.smoke_dir, a.arms, pre["identity"])
    root = Path(a.output)
    root.mkdir(parents=True, exist_ok=True)
    for arm in a.arms:
        out = new_dir(root / arm)
        runner = make_runner(fz, arm)
        t0 = time.monotonic()
        try:
            rows = generate_arm(arm, items, runner, out / "transcripts.jsonl")
        finally:
            runner.close()
        if SPEC["arms"][arm]["pipeline"] == "grounded":
            fz.ctx.verify_adapter()  # S3's adapter unchanged after the run (as the integration package does)
        health = arm_health(arm, rows)
        write_json(
            out / "result.json",
            {
                "status": "ARM_GENERATED_NOT_SCORED",
                "arm": arm,
                "set": a.set,
                "preflight_result_sha256": pre_sha,
                "smoke_result_sha256": smoke_sha,
                "questions_sha256": pre["questions_sha256"],
                "items": len(rows),
                "turns": sum(len(r["turns"]) for r in rows),
                "health": health,
                "probes": runner.probes,
                "versions": runner.versions,
                "eos_token_id": runner.eos,
                "minutes": round((time.monotonic() - t0) / 60, 1),
                "transcripts_sha256": sha256_file(out / "transcripts.jsonl"),
                "finished_utc": utc(),
            },
        )
        print(health_line(arm, health), flush=True)
        print(arm, "ARM_GENERATED_NOT_SCORED", flush=True)


def generate_arm(arm: str, items: list[dict], runner: Any, path: Path) -> list[dict]:
    """All items for one arm, each finished item appended to `path` at once (a crash keeps what is done)."""
    with path.open("xb") as f:

        def sink(row: dict[str, Any]) -> None:  # progress by count only: logs never name an item
            f.write(canonical(row) + b"\n")
            f.flush()
            print(arm, f"{row_count(path)}/{len(items)} items", flush=True)

        return run_items(arm, items, runner.start, runner.step, sink)


def row_count(path: Path) -> int:
    return path.read_bytes().count(b"\n")


def previous_rows(folder: str, set_name: str) -> dict[str, list[dict]]:
    """v1.0's runs of the arms whose definition did not change (dev set cross-check)."""
    out = {}
    for arm in UNCHANGED_SINCE_V1_0:
        r = read_json(Path(folder) / arm / "result.json")
        require(r["status"] == "ARM_GENERATED_NOT_SCORED" and r["arm"] == arm and r["set"] == set_name, f"{arm}: v1.0")
        path = Path(folder) / arm / "transcripts.jsonl"
        require(sha256_file(path) == r["transcripts_sha256"], f"{arm}: v1.0 transcript hash")
        out[arm] = read_jsonl(path)
    return out


def package(a: argparse.Namespace) -> None:
    items = load_questions(a.questions, a.set)
    pre_sha = sha256_file(Path(a.preflight_dir) / "result.json")
    root = Path(a.generation_dir)
    rows_by_arm, arm_results = {}, {}
    for arm in ARMS:
        r = read_json(root / arm / "result.json")
        require(r["status"] == "ARM_GENERATED_NOT_SCORED" and r["arm"] == arm and r["set"] == a.set, f"{arm}: run")
        require(r["preflight_result_sha256"] == pre_sha, f"{arm}: generated under a different preflight")
        require(sha256_file(root / arm / "transcripts.jsonl") == r["transcripts_sha256"], f"{arm}: transcript hash")
        rows_by_arm[arm] = read_jsonl(root / arm / "transcripts.jsonl")
        arm_results[arm] = r
    versions_seen = {
        (r["versions"]["torch"], r["versions"]["transformers"], r["versions"]["gpu"]) for r in arm_results.values()
    }
    require(len(versions_seen) == 1, "Arms ran with different software or GPU types")
    health = {arm: arm_health(arm, rows) for arm, rows in rows_by_arm.items()}
    for arm, h in health.items():
        print(health_line(arm, h), flush=True)
    failed = [arm for arm, h in health.items() if not h["ok"]]
    require(
        not failed or a.allow_unhealthy,
        "Health gate failed for " + ", ".join(failed) + ": these answers are not worth scoring; nothing was written",
    )
    public, mapping = blind(rows_by_arm, items, SPEC["blinding"]["seed"])
    out = new_dir(a.output)
    write_jsonl(out / "blinded_review.jsonl", public)
    batches = review_batches(public, SPEC["blinding"]["review_batches"])
    (out / "review_batches").mkdir()
    for k, batch in enumerate(batches, 1):
        write_jsonl(out / "review_batches" / f"batch_{k}.jsonl", batch)
    instructions = {"dev": "DEV_REVIEWER_INSTRUCTIONS_v1_2.md", "private": "PRIVATE_EVALUATOR_REQUEST_v1_2.md"}[a.set]
    shutil.copyfile(PACKAGE / "review" / instructions, out / instructions)
    write_jsonl(out / "PRIVATE_arm_mapping.jsonl", mapping)
    summary: dict[str, Any] = {"arms": mechanical_summary(rows_by_arm), "health_gate_failed": failed}
    if a.set == "dev" and a.s2_dev_run:
        summary["reproduction_of_frozen_s2_dev_run"] = reproduction_check(
            rows_by_arm, read_jsonl(Path(a.s2_dev_run) / "raw_transcripts.jsonl")
        )
    if a.previous_generation:
        summary["identical_to_v1_0"] = previous_run_check(rows_by_arm, previous_rows(a.previous_generation, a.set))
    write_json(out / "mechanical_summary.json", summary)
    public_files = ["blinded_review.jsonl", instructions] + [
        f"review_batches/batch_{k}.jsonl" for k in range(1, len(batches) + 1)
    ]
    write_json(
        out / "result.json",
        {
            "status": "COMPARISON_GENERATED_NOT_SCORED",
            "set": a.set,
            "questions_sha256": sha256_file(a.questions),
            "preflight_result_sha256": pre_sha,
            "arm_results_sha256": {arm: sha256_file(root / arm / "result.json") for arm in ARMS},
            "health_gate_failed": failed,
            "conversations": len(public),
            "assistant_turns": sum(len(r["turns"]) for r in public),
            "batches": [len(b) for b in batches],
            "files": {
                n: sha256_file(out / n) for n in [*public_files, "PRIVATE_arm_mapping.jsonl", "mechanical_summary.json"]
            },
            "send_to_reviewer": public_files,
            "never_send": ["PRIVATE_arm_mapping.jsonl", "mechanical_summary.json", "the arm folders"],
            "finished_utc": utc(),
        },
    )
    print("COMPARISON_GENERATED_NOT_SCORED", a.set, len(public), "conversations", flush=True)


# -------------------------------------------------------------------- CLI
COMMANDS = ("preflight", "smoke", "generate", "package")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=COMMANDS)
    p.add_argument("--set", choices=["dev", "private"], required=True)
    p.add_argument("--questions", required=True, help="Question file of the set (checked by SHA-256)")
    p.add_argument("--output", required=True, help="New folder (generate: folder holding one subfolder per arm)")
    p.add_argument("--repo-root", help="VideoAvatar on Sol (legacy S1 code, index)")
    p.add_argument("--s2-runtime-dir", help="Frozen S2 runtime (common.py … and frozen/)")
    p.add_argument("--s2-train-dir", help="S2 training run with epoch-01/ and epoch-02/")
    p.add_argument("--integration-dir", help="Frozen S1/S3 integration runtime files")
    p.add_argument("--integration-v11-dir", help="S1/S3 grounded policy v1.1 runtime (integration_v1_1.py)")
    p.add_argument("--s4-dir", help="S4 package folder (runtime/)")
    p.add_argument("--s4-runs-dir", help="S4 package runs/ folder with both training runs")
    p.add_argument("--instruct-cache-dir", help="HF cache with Qwen3-4B-Instruct-2507")
    p.add_argument("--base-cache-dir", help="HF cache with Qwen3-4B-Base")
    p.add_argument("--dapt-dir", help="DAPT pilot best_model folder")
    p.add_argument("--private-manifest", help="Optional: private_freeze_manifest_v1.json (commitment cross-check)")
    p.add_argument("--preflight-dir", help="Passing preflight of the same set (smoke, generate, package)")
    p.add_argument("--smoke-dir", help="generate: passing smoke test (development set) of the same code and weights")
    p.add_argument("--arms", nargs="+", choices=ARMS, default=list(ARMS), help="smoke, generate: arms, in order")
    p.add_argument("--generation-dir", help="package: the generate output folder")
    p.add_argument("--s2-dev-run", help="package, dev set: frozen S2 development run (reproduction check)")
    p.add_argument("--previous-generation", help="package: v1.0 generate folder of the same set (S0-S3 cross-check)")
    p.add_argument(
        "--allow-unhealthy", action="store_true", help="package: blind even if the health gate fails (not for scoring)"
    )
    a = p.parse_args(argv)
    frozen = (
        "repo_root",
        "s2_runtime_dir",
        "s2_train_dir",
        "integration_dir",
        "integration_v11_dir",
        "s4_dir",
        "s4_runs_dir",
        "instruct_cache_dir",
        "base_cache_dir",
        "dapt_dir",
    )
    needs = {
        "preflight": frozen,
        "smoke": (*frozen, "preflight_dir"),
        "generate": (*frozen, "preflight_dir", "smoke_dir"),
        "package": ("preflight_dir", "generation_dir"),
    }
    missing = [n for n in needs[a.command] if getattr(a, n) is None]
    if missing:
        p.error(f"{a.command} needs " + ", ".join("--" + n.replace("_", "-") for n in missing))
    require(len(set(a.arms)) == len(a.arms), "Each arm at most once")
    return a


def main(argv: list[str] | None = None) -> int:
    a = parse_args(argv)
    {"preflight": preflight, "smoke": smoke, "generate": generate, "package": package}[a.command](a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
