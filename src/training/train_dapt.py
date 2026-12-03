#!/usr/bin/env python3
"""
train_dapt.py

Full-parameter DAPT pilot for Qwen/Qwen3-4B-Base.

The script:
1. loads the frozen, prepared train/validation JSONL;
2. loads the pinned base checkpoint;
3. verifies that essentially all model parameters are trainable (no accidental LoRA/freeze);
4. records untouched-base validation loss before the first optimizer step;
5. runs full-parameter causal-LM continued pretraining;
6. evaluates once per epoch and early-stops after two non-improving evaluations;
7. restores the best validation-loss checkpoint;
8. records metrics and environment metadata.

Use --smoke-test first on the target GPU. Smoke-test outputs are engineering checks,
not experimental results.
"""

from __future__ import annotations
import argparse, json, math, os, platform, random
from pathlib import Path
from datetime import datetime, timezone

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--config", type=Path, default=Path("configs/dapt/dapt_pilot_qwen3_4b_v0.1.json"))
    p.add_argument("--smoke-test", action="store_true")
    p.add_argument("--resume-from-checkpoint", default=None)
    return p.parse_args()

class JsonlCausalDataset:
    def __init__(self, path: Path):
        import torch
        from torch.utils.data import Dataset

        class _Dataset(Dataset):
            def __init__(self, records):
                self.records = records
            def __len__(self):
                return len(self.records)
            def __getitem__(self, idx):
                return {"input_ids": self.records[idx]["input_ids"]}

        records = []
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    records.append(json.loads(line))
        if not records:
            raise RuntimeError(f"No records found in {path}")
        self.dataset = _Dataset(records)

    def unwrap(self):
        return self.dataset

class CausalPadCollator:
    """Pads variable final chunks while preserving genuine EOS labels."""
    def __init__(self, pad_token_id: int):
        self.pad_token_id = int(pad_token_id)

    def __call__(self, features):
        import torch
        max_len = max(len(x["input_ids"]) for x in features)
        input_ids, attention_mask, labels = [], [], []
        for item in features:
            ids = list(item["input_ids"])
            pad_n = max_len - len(ids)
            input_ids.append(ids + [self.pad_token_id] * pad_n)
            attention_mask.append([1] * len(ids) + [0] * pad_n)
            labels.append(ids + [-100] * pad_n)
        return {
            "input_ids": torch.tensor(input_ids, dtype=torch.long),
            "attention_mask": torch.tensor(attention_mask, dtype=torch.long),
            "labels": torch.tensor(labels, dtype=torch.long),
        }

def safe_perplexity(loss):
    try:
        if loss is None or not math.isfinite(float(loss)):
            return None
        return math.exp(float(loss)) if float(loss) < 50 else float("inf")
    except Exception:
        return None

def main():
    args = parse_args()
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    model_cfg, data_cfg, tr_cfg = cfg["model"], cfg["data"], cfg["training"]

    import torch
    import transformers
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        Trainer,
        TrainingArguments,
        EarlyStoppingCallback,
        TrainerCallback,
    )

    class NonFiniteLossCallback(TrainerCallback):
        def on_log(self, args, state, control, logs=None, **kwargs):
            logs = logs or {}
            for key in ("loss", "eval_loss"):
                val = logs.get(key)
                if val is not None and not math.isfinite(float(val)):
                    print(f"ERROR: non-finite {key}={val}; stopping.")
                    control.should_training_stop = True
            return control

    random.seed(int(tr_cfg["seed"]))
    torch.manual_seed(int(tr_cfg["seed"]))
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(int(tr_cfg["seed"]))

    prepared_dir = Path(data_cfg["prepared_dir"])
    train_path = prepared_dir / "train.jsonl"
    val_path = prepared_dir / "validation.jsonl"
    prep_meta_path = prepared_dir / "preparation_metadata_v0.1.json"
    for p in (train_path, val_path, prep_meta_path):
        if not p.exists():
            raise FileNotFoundError(
                f"{p} missing. Run prepare_dapt_dataset.py before training."
            )

    tokenizer = AutoTokenizer.from_pretrained(
        model_cfg["name_or_path"],
        revision=model_cfg["revision"],
        use_fast=True,
        trust_remote_code=False,
    )
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    model = AutoModelForCausalLM.from_pretrained(
        model_cfg["name_or_path"],
        revision=model_cfg["revision"],
        torch_dtype=torch.bfloat16,
        attn_implementation=model_cfg.get("attention_implementation", "sdpa"),
        trust_remote_code=False,
    )
    model.config.use_cache = False

    total_params = sum(p.numel() for p in model.parameters())
    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    trainable_ratio = trainable_params / total_params
    if not tr_cfg.get("full_parameter_training", False) or trainable_ratio < 0.999:
        raise RuntimeError(
            f"Full-parameter training safeguard failed: trainable_ratio={trainable_ratio:.6f}"
        )

    train_ds = JsonlCausalDataset(train_path).unwrap()
    val_ds = JsonlCausalDataset(val_path).unwrap()
    collator = CausalPadCollator(tokenizer.pad_token_id)

    run_suffix = "smoke" if args.smoke_test else "pilot"
    output_dir = Path("results/dapt") / cfg["experiment_id"] / run_suffix
    output_dir.mkdir(parents=True, exist_ok=True)

    kwargs = dict(
        output_dir=str(output_dir),
        seed=int(tr_cfg["seed"]),
        data_seed=int(tr_cfg["seed"]),
        per_device_train_batch_size=int(tr_cfg["per_device_train_batch_size"]),
        per_device_eval_batch_size=int(tr_cfg["per_device_eval_batch_size"]),
        gradient_accumulation_steps=int(tr_cfg["gradient_accumulation_steps"]),
        learning_rate=float(tr_cfg["learning_rate"]),
        weight_decay=float(tr_cfg["weight_decay"]),
        lr_scheduler_type=tr_cfg["lr_scheduler_type"],
        warmup_ratio=float(tr_cfg["warmup_ratio"]),
        num_train_epochs=float(tr_cfg["num_train_epochs_max"]),
        bf16=bool(tr_cfg["bf16"]),
        tf32=bool(tr_cfg["tf32"]),
        gradient_checkpointing=bool(tr_cfg["gradient_checkpointing"]),
        max_grad_norm=float(tr_cfg["max_grad_norm"]),
        optim=tr_cfg["optim"],
        logging_strategy="steps",
        logging_steps=int(tr_cfg["logging_steps"]),
        eval_strategy=tr_cfg["eval_strategy"],
        save_strategy=tr_cfg["save_strategy"],
        save_total_limit=int(tr_cfg["save_total_limit"]),
        load_best_model_at_end=bool(tr_cfg["load_best_model_at_end"]),
        metric_for_best_model=tr_cfg["metric_for_best_model"],
        greater_is_better=bool(tr_cfg["greater_is_better"]),
        dataloader_num_workers=int(tr_cfg["dataloader_num_workers"]),
        report_to=tr_cfg["report_to"],
        remove_unused_columns=False,
    )
    if args.smoke_test:
        kwargs["max_steps"] = int(cfg["smoke_test"]["max_steps"])
        # A smoke run should not make a "best checkpoint" claim from a tiny run.
        kwargs["load_best_model_at_end"] = False
        kwargs["save_strategy"] = "no"

    training_args = TrainingArguments(**kwargs)

    callbacks = [NonFiniteLossCallback()]
    if not args.smoke_test:
        callbacks.append(
            EarlyStoppingCallback(
                early_stopping_patience=int(tr_cfg["early_stopping_patience_evals"]),
                early_stopping_threshold=float(tr_cfg["early_stopping_threshold"]),
            )
        )

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_ds,
        eval_dataset=val_ds,
        data_collator=collator,
        callbacks=callbacks,
    )

    # Baseline is always evaluated before any optimizer step.
    baseline = trainer.evaluate(metric_key_prefix="base")
    baseline_loss = baseline.get("base_loss")
    baseline["base_perplexity"] = safe_perplexity(baseline_loss)
    (output_dir / "untouched_base_validation_metrics.json").write_text(
        json.dumps(baseline, indent=2) + "\n", encoding="utf-8"
    )

    env = {
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "experiment_id": cfg["experiment_id"],
        "smoke_test": args.smoke_test,
        "model": model_cfg["name_or_path"],
        "revision": model_cfg["revision"],
        "transformers_version": transformers.__version__,
        "torch_version": torch.__version__,
        "cuda_available": torch.cuda.is_available(),
        "cuda_version": torch.version.cuda,
        "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "platform": platform.platform(),
        "total_parameters": total_params,
        "trainable_parameters": trainable_params,
        "trainable_ratio": trainable_ratio,
        "train_examples": len(train_ds),
        "validation_examples": len(val_ds),
    }
    (output_dir / "run_environment.json").write_text(
        json.dumps(env, indent=2) + "\n", encoding="utf-8"
    )
    (output_dir / "resolved_experiment_config.json").write_text(
        json.dumps(cfg, indent=2) + "\n", encoding="utf-8"
    )

    train_result = trainer.train(resume_from_checkpoint=args.resume_from_checkpoint)
    trainer.save_metrics("train", train_result.metrics)

    final_eval = trainer.evaluate(metric_key_prefix="best" if not args.smoke_test else "post_smoke")
    key = "best_loss" if not args.smoke_test else "post_smoke_loss"
    final_eval[
        "best_perplexity" if not args.smoke_test else "post_smoke_perplexity"
    ] = safe_perplexity(final_eval.get(key))
    trainer.save_metrics("best" if not args.smoke_test else "post_smoke", final_eval)

    if not args.smoke_test:
        best_dir = output_dir / "best_model"
        trainer.save_model(str(best_dir))
        tokenizer.save_pretrained(str(best_dir))

        base_loss = baseline.get("base_loss")
        best_loss = final_eval.get("best_loss")
        comparison = {
            "base_eval_loss": base_loss,
            "best_eval_loss": best_loss,
            "absolute_loss_change": (
                float(best_loss) - float(base_loss)
                if base_loss is not None and best_loss is not None else None
            ),
            "relative_loss_change": (
                (float(best_loss) - float(base_loss)) / float(base_loss)
                if base_loss not in (None, 0) and best_loss is not None else None
            ),
            "heldout_loss_improved": (
                bool(float(best_loss) < float(base_loss))
                if base_loss is not None and best_loss is not None else None
            ),
            "best_checkpoint_from_trainer": trainer.state.best_model_checkpoint,
        }
        (output_dir / "dapt_vs_base_validation_comparison.json").write_text(
            json.dumps(comparison, indent=2) + "\n", encoding="utf-8"
        )

    print("Training procedure complete.")
    print(f"Output directory: {output_dir}")
    print(f"Untouched-base validation loss: {baseline_loss}")
    if not args.smoke_test:
        print(f"Best validation loss: {final_eval.get('best_loss')}")
        print(f"Trainer best checkpoint: {trainer.state.best_model_checkpoint}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
