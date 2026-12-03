"""Local tests for the S4 v1.1 package (no GPU).

Fast tests use only the standard library and the frozen S2 package in this repository.
Tests marked "real tokenizers" need transformers and the two pinned tokenizers in the
local Hugging Face cache; the full local preflight also writes an 8 GB sparse file and
runs only with S4_LOCAL_PREFLIGHT=1.

    python -m unittest discover -s tests            (from the package folder)
"""

from __future__ import annotations

import io
import json
import math
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]
REPO = PACKAGE.parents[3]
S2_RUNTIME = REPO / "experiments/s2/v1_0/s2_v1_intermediate_execution_v1_0/runtime"
HUB = Path(os.environ.get("HF_HUB_CACHE", Path.home() / ".cache/huggingface/hub"))
INSTRUCT_REV = "abcc171021d4f320b2e7f47c6f0deca67ded870c"
BASE_REV = "906bfd4b4dc7f14ee4320094d8b41684abff8539"
INSTRUCT_SNAP = HUB / "models--Qwen--Qwen3-4B-Instruct-2507/snapshots" / INSTRUCT_REV
BASE_SNAP = HUB / "models--Qwen--Qwen3-4B-Base/snapshots" / BASE_REV

sys.path.insert(0, str(PACKAGE / "runtime"))
import s4_train  # noqa: E402

try:
    import transformers

    HAVE_TOKENIZERS = INSTRUCT_SNAP.is_dir() and (BASE_SNAP / "tokenizer.json").is_file()
except ImportError:
    HAVE_TOKENIZERS = False


def s2_inline_lr(step, total_steps, warm, base):
    """S2 train_qlora.py line 88, verbatim."""
    return base * (
        min(1.0, (step + 1) / warm)
        if step < warm
        else max(0.1, 0.5 * (1 + math.cos(math.pi * (step - warm) / max(1, total_steps - warm))))
    )


class ConfigTests(unittest.TestCase):
    def test_config_and_template_pins(self):
        cfg, template = s4_train.load_config()
        self.assertEqual(s4_train.sha256_text(template), cfg["chat_template"]["sha256"])
        self.assertNotIn("<think>", template)  # S2's non-thinking template
        self.assertEqual(cfg["generation_stop_token_ids"], [151645, 151643])

    @unittest.skipUnless(INSTRUCT_SNAP.is_dir(), "Instruct snapshot not cached")
    def test_template_equals_s2_tokenizer_template(self):
        _, template = s4_train.load_config()
        shipped = json.loads((INSTRUCT_SNAP / "tokenizer_config.json").read_text())["chat_template"]
        self.assertEqual(template, shipped)

    def test_s2_data_is_verified_by_s2_itself(self):
        cfg, _ = s4_train.load_config()
        s2 = s4_train.import_s2(str(S2_RUNTIME))
        train, dev, recipe = s4_train.load_s2_data(s2, cfg)
        self.assertEqual((len(train), len(dev)), (153, 25))
        self.assertEqual((recipe["epochs"], recipe["learning_rate"], recipe["lora_r"]), (2, 3e-05, 16))

    def test_learning_rate_matches_s2_exactly(self):
        for total in (2, 78):
            warm = max(1, int(total * 0.1))
            for step in range(total):
                self.assertEqual(s4_train.learning_rate(step, total, warm, 3e-5), s2_inline_lr(step, total, warm, 3e-5))

    def test_code_hashes_cover_all_package_files(self):
        self.assertEqual(set(s4_train.code_hashes()), set(s4_train.OWN_FILES))


class ArgumentTests(unittest.TestCase):
    BASE = ("--s2-runtime-dir", "s2", "--base-cache-dir", "c", "--dapt-dir", "d", "--output", "o")

    def rejects(self, extra):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            s4_train.parse_args([*self.BASE, *extra])

    def test_mode_requirements(self):
        self.rejects(["--mode", "check", "--arm", "s4", "--preflight-dir", "p"])  # v1.1: needs a training run
        self.rejects(["--mode", "preflight"])  # needs the reference tokenizer cache
        self.rejects(["--mode", "smoke", "--arm", "s4"])  # needs a preflight
        self.rejects(["--mode", "train", "--arm", "s4", "--preflight-dir", "p"])  # needs a smoke
        self.rejects(["--mode", "train", "--arm", "s3", "--preflight-dir", "p", "--smoke-dir", "s"])
        a = s4_train.parse_args([*self.BASE, "--mode", "smoke", "--arm", "s4_control", "--preflight-dir", "p"])
        self.assertEqual((a.mode, a.arm), ("smoke", "s4_control"))

    def test_existing_output_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(s4_train.S4Error):
            s4_train.new_output_dir(d)


def fake_dapt_dir(root: Path, size: int, *, sharded: bool = False, tokenizer: bool = True) -> Path:
    folder = root / "best_model"
    folder.mkdir()
    (folder / "config.json").write_text('{"architectures": ["Qwen3ForCausalLM"], "model_type": "qwen3"}')
    if tokenizer:
        (folder / "tokenizer.json").write_text("{}")
        (folder / "tokenizer_config.json").write_text("{}")
    with (folder / "model.safetensors").open("wb") as f:
        f.truncate(size)  # sparse: no disk space used
    if sharded:
        (folder / "model.safetensors.index.json").write_text("{}")
    return folder


class DaptDirTests(unittest.TestCase):
    def setUp(self):
        self.cfg, _ = s4_train.load_config()
        self.size = self.cfg["dapt_checkpoint"]["expected_weight_bytes"]

    def test_valid_directory(self):
        with tempfile.TemporaryDirectory() as d:
            folder = fake_dapt_dir(Path(d), self.size)
            self.assertEqual(s4_train.check_dapt_dir(str(folder), self.cfg), folder.resolve())

    def test_wrong_size_missing_tokenizer_and_shards_fail(self):
        for kwargs in (
            {"size": self.size - 1},
            {"size": self.size, "tokenizer": False},
            {"size": self.size, "sharded": True},
        ):
            with tempfile.TemporaryDirectory() as d, self.assertRaises(s4_train.S4Error):
                s4_train.check_dapt_dir(str(fake_dapt_dir(Path(d), **kwargs)), self.cfg)


class LineageTests(unittest.TestCase):
    def preflight_result(self, folder: Path, **changes):
        cfg, _ = s4_train.load_config()
        result = {
            "status": "S4_PREFLIGHT_PASS",
            "code_hashes": s4_train.code_hashes(),
            "chat_template_sha256": cfg["chat_template"]["sha256"],
            "s2_config_sha256": cfg["recipe"]["s2_config_sha256"],
            "arms": {
                "s4": {"model_dir": "/x/dapt", "weights_sha256": "a" * 64},
                "s4_control": {"model_dir": "/x/base"},
            },
        }
        result.update(changes)
        s4_train.write_json(folder / "result.json", result)
        return cfg

    def test_matching_preflight_passes(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = self.preflight_result(Path(d))
            s4_train.verify_preflight(d, "s4", Path("/x/dapt"), cfg)

    def test_changed_code_status_or_model_dir_fails(self):
        for changes, model_dir in (
            ({"status": "FAILED"}, "/x/dapt"),
            ({"code_hashes": {"s4_train.py": "0" * 64}}, "/x/dapt"),
            ({}, "/elsewhere"),
        ):
            with tempfile.TemporaryDirectory() as d:
                cfg = self.preflight_result(Path(d), **changes)
                with self.assertRaises(s4_train.S4Error):
                    s4_train.verify_preflight(d, "s4", Path(model_dir), cfg)


@unittest.skipUnless(HAVE_TOKENIZERS, "real tokenizers not available")
class RealTokenizerTests(unittest.TestCase):
    """The decisive parity check, run on this machine before Sol."""

    @classmethod
    def setUpClass(cls):
        cls.cfg, cls.template = s4_train.load_config()
        cls.s2 = s4_train.import_s2(str(S2_RUNTIME))
        train, dev, cls.recipe = s4_train.load_s2_data(cls.s2, cls.cfg)
        cls.dialogues = train + dev
        cls.reference = s4_train.load_tokenizer(INSTRUCT_SNAP, None)

    def test_base_with_s2_template_is_token_identical_to_s2(self):
        tok = s4_train.load_tokenizer(BASE_SNAP, self.template)
        s4_train.check_special_tokens(tok, self.cfg, "base")
        self.assertEqual(tok.get_vocab(), self.reference.get_vocab())
        parity = s4_train.token_parity(self.s2, self.reference, tok, self.dialogues, self.recipe["max_seq_length"])
        self.assertEqual((parity["identical"], parity["total"]), (178, 178))

    def test_base_shipped_template_would_change_training_data(self):
        shipped = s4_train.load_tokenizer(BASE_SNAP, None)
        parity = s4_train.token_parity(self.s2, self.reference, shipped, self.dialogues, self.recipe["max_seq_length"])
        print(f"\n  Base shipped template: {parity['identical']}/{parity['total']} identical to S2", file=sys.stderr)
        self.assertLess(parity["identical"], parity["total"])

    def test_architecture_reads_base_config(self):
        arch = s4_train.architecture(BASE_SNAP, self.cfg["architecture_fields"])
        self.assertEqual((arch["hidden_size"], arch["num_hidden_layers"], arch["vocab_size"]), (2560, 36, 151936))
        self.assertEqual(arch["architectures"], ["Qwen3ForCausalLM"])
        self.assertEqual(float(arch["rope_theta"]), 1000000.0)


@unittest.skipUnless(HAVE_TOKENIZERS and os.environ.get("S4_LOCAL_PREFLIGHT") == "1", "set S4_LOCAL_PREFLIGHT=1")
class LocalPreflightTests(unittest.TestCase):
    """Full preflight on this machine with stand-ins for the Sol-only weights."""

    def test_full_preflight_passes(self):
        cfg, _ = s4_train.load_config()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            # A hub cache holding the Base snapshot: real tokenizer and config, stand-in weights.
            snap = root / "cache/models--Qwen--Qwen3-4B-Base/snapshots" / BASE_REV
            snap.mkdir(parents=True)
            for name in ("config.json", "tokenizer.json", "tokenizer_config.json", "vocab.json", "merges.txt"):
                shutil.copy(BASE_SNAP / name, snap / name)
            (snap / "model.safetensors").write_bytes(b"stand-in")
            # A DAPT folder: Base tokenizer and config, sparse weights of the exact expected size.
            dapt = root / "best_model"
            shutil.copytree(snap, dapt)
            (dapt / "model.safetensors").unlink()
            with (dapt / "model.safetensors").open("wb") as f:
                f.truncate(cfg["dapt_checkpoint"]["expected_weight_bytes"])
            out = root / "preflight"
            code = s4_train.main(
                [
                    "--mode", "preflight",
                    "--s2-runtime-dir", str(S2_RUNTIME),
                    "--instruct-cache-dir", str(HUB),
                    "--base-cache-dir", str(root / "cache"),
                    "--dapt-dir", str(dapt),
                    "--output", str(out),
                ]
            )  # fmt: skip
            self.assertEqual(code, 0)
            result = json.loads((out / "result.json").read_text())
        self.assertEqual(result["status"], "S4_PREFLIGHT_PASS")
        for arm in ("s4", "s4_control"):
            self.assertEqual(result["arms"][arm]["token_parity"]["identical"], 178)
        self.assertEqual(len(result["arms"]["s4"]["weights_sha256"]), 64)
        rows = result["token_rows"]
        self.assertEqual(rows["token_ids"], [151644, 151645])
        self.assertEqual(rows["special_tokens_in_inputs"], {"<|im_end|>": 864, "<|im_start|>": 864})
        self.assertEqual(rows["special_tokens_in_labels"], {"<|im_end|>": 343})


if __name__ == "__main__":
    unittest.main()


# ------------------------------------------------------------------ v1.1
class TokenRowConfigTests(unittest.TestCase):
    def setUp(self):
        self.cfg, _ = s4_train.load_config()

    def test_rows_are_the_two_chat_tokens(self):
        self.assertEqual(s4_train.token_row_ids(self.cfg), [151644, 151645])
        bad = json.loads(json.dumps(self.cfg))
        bad["token_rows"]["token_ids"] = [151645, 151644]
        with self.assertRaises(s4_train.S4Error):
            s4_train.token_row_ids(bad)

    def test_learning_rate_follows_its_stated_rule(self):
        """5e-4 lets a coordinate move by at most about one median Base row RMS over S2's schedule; 3e-5 cannot."""
        total = 78
        warm = max(1, int(total * 0.1))
        multipliers = sum(s4_train.learning_rate(step, total, warm, 1.0) for step in range(total))
        self.assertAlmostEqual(multipliers, 40.91, places=2)
        derived = 1.162 / math.sqrt(2560) / multipliers
        lr = self.cfg["token_rows"]["learning_rate"]
        self.assertTrue(derived / 2 <= lr <= derived, (lr, derived))
        self.assertLess(3e-5 * multipliers * math.sqrt(2560), 0.1)  # S2's rate: rows could barely move
        self.assertEqual(self.cfg["token_rows"]["weight_decay"], 0.0)

    def test_version_check(self):
        s4_train.check_versions(self.cfg, "0.22.0", "5.17.0")
        for versions in (("0.21.0", "5.17.0"), ("0.22.0", "4.57.0")):
            with self.assertRaises(s4_train.S4Error):
                s4_train.check_versions(self.cfg, *versions)

    def test_lora_settings_are_s2s_plus_rows(self):
        s2 = s4_train.import_s2(str(S2_RUNTIME))
        _train, _dev, c = s4_train.load_s2_data(s2, self.cfg)
        kw = s4_train.lora_config_kwargs(c, self.cfg)
        self.assertEqual((kw["r"], kw["lora_alpha"], kw["lora_dropout"]), (16, 32, 0.05))
        self.assertEqual(kw["target_modules"], c["target_modules"])
        self.assertEqual(kw["trainable_token_indices"], [151644, 151645])


class EndOfTurnTests(unittest.TestCase):
    def test_counts(self):
        end = 151645
        labels = [-100, -100, 5, 6, end, 198, -100, 7, end]
        # pred[t] is the guess for labels[t + 1]
        pred = [0, 5, end, end, 198, 0, 7, 0]
        self.assertEqual(s4_train.end_of_turn_counts(pred, labels, end), (2, 1, 4, 1))
        self.assertEqual(
            s4_train.end_of_turn_summary(2, 1, 4, 1),
            {"end_positions": 2, "end_recall": 0.5, "other_positions": 4, "premature_end_rate": 0.25},
        )

    def test_junk_signature(self):
        for text in ("answer.�建议\n", "x 重置", "комф", "𖠚user"):
            self.assertTrue(s4_train.has_junk(text), text)
        for text in ("Plain answer — with “quotes” and ‘marks’…", "ἀρετή is virtue", "x ± y, 2 × 3 ≤ 7, é ü"):
            self.assertFalse(s4_train.has_junk(text), text)


try:
    import peft
    import torch
    from transformers import Qwen3Config, Qwen3ForCausalLM

    HAVE_TORCH = (peft.__version__, transformers.__version__) == ("0.22.0", "5.17.0")
except ImportError:
    HAVE_TORCH = False


def tiny_base(folder: Path) -> Path:
    """A 2-layer Qwen3 with the real vocabulary, tied embeddings and the real Base tokenizer files."""
    torch.manual_seed(0)
    config = Qwen3Config(
        vocab_size=151936, hidden_size=64, intermediate_size=128, num_hidden_layers=2, num_attention_heads=4,
        num_key_value_heads=2, head_dim=16, tie_word_embeddings=True, max_position_embeddings=4096,
    )  # fmt: skip
    model = Qwen3ForCausalLM(config)
    folder.mkdir(parents=True)
    model.save_pretrained(folder)
    for name in ("tokenizer.json", "tokenizer_config.json", "vocab.json", "merges.txt"):
        shutil.copy(BASE_SNAP / name, folder / name)
    return folder


@unittest.skipUnless(HAVE_TORCH and HAVE_TOKENIZERS, "torch, peft 0.22.0, transformers 5.17.0 and tokenizers needed")
class TinyModelTests(unittest.TestCase):
    """The v1.1 training pieces and the real `check` mode, end to end on a tiny CPU model."""

    @classmethod
    def setUpClass(cls):
        cls.cfg, cls.template = s4_train.load_config()
        cls.s2 = s4_train.import_s2(str(S2_RUNTIME))
        cls.train_rows, cls.dev_rows, cls.c = s4_train.load_s2_data(cls.s2, cls.cfg)
        cls.ids = s4_train.token_row_ids(cls.cfg)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.snap = tiny_base(cls.root / "cache/models--Qwen--Qwen3-4B-Base/snapshots" / BASE_REV)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def adapted(self):
        from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training

        model = Qwen3ForCausalLM.from_pretrained(self.snap)
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
        model = get_peft_model(model, LoraConfig(**s4_train.lora_config_kwargs(self.c, self.cfg)))
        return model

    def train_steps(self, model, steps=3):
        tok = s4_train.load_tokenizer(self.snap, self.template)
        tr, _dv, _ = self.s2.train_qlora.tokenize_all(tok, self.train_rows[:4], self.dev_rows[:1], self.c)
        lora, rows = s4_train.split_trainable(model, self.ids, 64)
        opt = s4_train.make_optimizer(torch, lora, rows, self.c, self.cfg)
        model.train()
        for step in range(steps):
            rates = s4_train.set_learning_rates(opt, s4_train.learning_rate(step, 78, 7, 1.0))
            opt.zero_grad(set_to_none=True)
            x = tr[step % len(tr)]
            ids = torch.tensor([x["input_ids"]])
            model(input_ids=ids, labels=torch.tensor([x["labels"]])).loss.backward()
            torch.nn.utils.clip_grad_norm_(lora, self.c["max_grad_norm"])
            torch.nn.utils.clip_grad_norm_([rows], self.cfg["token_rows"]["max_grad_norm"])
            opt.step()
        return lora, rows, rates

    def test_schedule_gives_lora_exactly_s2s_rate(self):
        model = self.adapted()
        lora, rows = s4_train.split_trainable(model, self.ids, 64)
        opt = s4_train.make_optimizer(torch, lora, rows, self.c, self.cfg)
        self.assertEqual([g["name"] for g in opt.param_groups], ["lora", "token_rows"])
        self.assertEqual([g["weight_decay"] for g in opt.param_groups], [0.01, 0.0])
        for step in range(78):
            rates = s4_train.set_learning_rates(opt, s4_train.learning_rate(step, 78, 7, 1.0))
            self.assertEqual(rates["lora"], s4_train.learning_rate(step, 78, 7, 3e-5))  # S2's LoRA rate, bit for bit
            self.assertAlmostEqual(rates["token_rows"], s4_train.learning_rate(step, 78, 7, 5e-4), places=15)

    def test_only_the_two_rows_and_lora_train_and_stay_tied(self):
        model = self.adapted()
        layers = s4_train.token_row_layers(model, self.ids)
        before = layers["embedding"].token_adapter.get_merged_weights(["default"]).detach().clone()
        lora, _rows = s4_train.split_trainable(model, self.ids, 64)
        lora_before = [p.detach().clone() for p in lora]
        self.train_steps(model)
        after_in = layers["embedding"].token_adapter.get_merged_weights(["default"]).detach()
        after_out = layers["output"].token_adapter.get_merged_weights(["default"]).detach()
        self.assertFalse(torch.equal(after_in[self.ids], before[self.ids]))  # the two rows moved
        self.assertTrue(torch.equal(after_in[: self.ids[0]], before[: self.ids[0]]))  # every other row did not
        self.assertTrue(torch.equal(after_in[self.ids[-1] + 1 :], before[self.ids[-1] + 1 :]))
        self.assertTrue(torch.equal(after_in, after_out))  # output layer uses the same rows
        self.assertTrue(any(not torch.equal(a, b) for a, b in zip(lora, lora_before)))

    def test_unexpected_trainable_parameters_are_refused(self):
        model = self.adapted()
        model.base_model.model.model.norm.weight.requires_grad_(True)
        with self.assertRaisesRegex(s4_train.S4Error, "Unexpected trainable parameters"):
            s4_train.split_trainable(model, self.ids, 64)

    def test_check_mode_end_to_end(self):
        """The real `check`: lineage, BF16 load, probe, teacher-forced counts, 25 generations, gate, records."""
        model = self.adapted()
        lora, _rows = self.train_steps(model, steps=2)[:2]
        with torch.no_grad():  # two warm-up steps barely move LoRA; give it a trained-sized effect for the probe
            for p in lora:
                p.add_(0.05 * torch.randn_like(p))
        root = self.root / "check_case"
        pre = root / "preflight"
        pre.mkdir(parents=True)
        preflight_result = {
            "status": "S4_PREFLIGHT_PASS",
            "code_hashes": s4_train.code_hashes(),
            "chat_template_sha256": self.cfg["chat_template"]["sha256"],
            "s2_config_sha256": self.cfg["recipe"]["s2_config_sha256"],
            "arms": {"s4_control": {"model_dir": str(self.snap.absolute())}, "s4": {"model_dir": "/x"}},
        }
        s4_train.write_json(pre / "result.json", preflight_result)
        identity = s4_train.model_identity("s4_control", self.snap.absolute(), self.cfg, preflight_result)
        run = root / "train"
        adapter = run / "epoch-02"
        model.save_pretrained(adapter, safe_serialization=True)
        hashes = {str(p.relative_to(adapter)): s4_train.sha256_file(p) for p in adapter.rglob("*") if p.is_file()}
        s4_train.write_json(adapter / "adapter_file_hashes.json", hashes)
        manifest = self.s2.train_qlora.verify_adapter(adapter)
        s4_train.write_json(
            run / "result.json",
            {"status": "TRAIN_COMPLETE", "arm": "s4_control", "steps": 78,
             "checkpoints": [{"name": "epoch-02", "adapter_hash_manifest_sha256": manifest}]},
        )  # fmt: skip
        s4_train.write_json(
            run / "run_metadata.json",
            {"mode": "train", "code_hashes": s4_train.code_hashes(), "model_identity": identity,
             "preflight_result_sha256": s4_train.sha256_file(pre / "result.json")},
        )  # fmt: skip
        out = root / "check"
        argv = [
            "--mode", "check", "--arm", "s4_control", "--s2-runtime-dir", str(S2_RUNTIME),
            "--base-cache-dir", str(self.root / "cache"), "--dapt-dir", "/unused", "--preflight-dir", str(pre),
            "--train-dir", str(run), "--output", str(out),
        ]  # fmt: skip
        os.environ["S4_CHECK_DEVICE"] = "cpu"
        try:
            s4_train.CHECK_DEVICE = "cpu"
            with redirect_stderr(io.StringIO()) as err:
                code = s4_train.main(argv)
        finally:
            s4_train.CHECK_DEVICE = "cuda"
            os.environ.pop("S4_CHECK_DEVICE", None)
        self.assertTrue((out / "result.json").is_file(), err.getvalue())
        result = json.loads((out / "result.json").read_text())
        answers = [json.loads(line) for line in (out / "answers.jsonl").read_text().splitlines()]
        # An untrained tiny model cannot end its turns: the gate must fail it, with complete records.
        self.assertEqual(code, 2, err.getvalue())
        self.assertIn("End-of-turn gate failed", err.getvalue())
        self.assertEqual(result["status"], "END_OF_TURN_FAIL")
        self.assertEqual(len(answers), 25)
        self.assertEqual(result["generation"]["answers"], 25)
        self.assertGreater(result["generation"]["calls_at_limit"], 6)
        self.assertEqual(result["teacher_forced"]["end_positions"], 58)  # all 58 development turns
        self.assertEqual(result["probe"]["disabled_max_abs_delta"], 0.0)
        self.assertGreater(result["probe"]["enabled_max_abs_delta"], 0.0)
        self.assertEqual(result["token_rows"]["token_ids"], [151644, 151645])
        self.assertTrue(all(v > 0 for v in result["token_rows"]["moved_by"]))
        self.assertEqual(result["answers_sha256"], s4_train.sha256_file(out / "answers.jsonl"))
