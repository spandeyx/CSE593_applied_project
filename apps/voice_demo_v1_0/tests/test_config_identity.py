import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from avatar_demo.config import (
    APP_DIR,
    REPO_ROOT,
    SYSTEM_PROMPT_REL,
    VOICE_REMINDER_REL,
    VOICE_STYLE_REL,
    DemoConfig,
    load_system_prompt,
    load_voice_reminder,
    load_voice_style,
)
from avatar_demo.model_identity import (
    SnapshotError,
    blob_name_mismatches,
    check_snapshot,
    compute_manifest,
    snapshot_dir,
)

MODEL = "Org/Model-1"
REV = "a" * 40


def fake_cache(
    root: Path,
    model_type: str = "qwen3",
    with_shards=("model-00001-of-00002.safetensors", "model-00002-of-00002.safetensors"),
) -> Path:
    """Build a HF-cache-like layout: snapshot files are symlinks to blobs named by SHA-256."""
    base = root / "models--Org--Model-1"
    snap = base / "snapshots" / REV
    blobs = base / "blobs"
    snap.mkdir(parents=True)
    blobs.mkdir()

    def put(name: str, data: bytes):
        digest = hashlib.sha256(data).hexdigest()
        (blobs / digest).write_bytes(data)
        (snap / name).symlink_to(blobs / digest)

    put("config.json", json.dumps({"model_type": model_type}).encode())
    for name in ("tokenizer_config.json", "tokenizer.json", "generation_config.json"):
        put(name, b"{}")
    put(
        "model.safetensors.index.json",
        json.dumps(
            {"weight_map": {"a": "model-00001-of-00002.safetensors", "b": "model-00002-of-00002.safetensors"}}
        ).encode(),
    )
    for i, s in enumerate(with_shards):
        put(s, f"weights-{i}".encode())
    return snap


class SystemPromptTests(unittest.TestCase):
    def test_real_prompt_matches_pin(self):
        text = load_system_prompt(REPO_ROOT)
        self.assertGreater(len(text), 100)
        self.assertEqual(text, text.strip())

    def test_changed_prompt_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / SYSTEM_PROMPT_REL
            target.parent.mkdir(parents=True)
            shutil.copy(REPO_ROOT / SYSTEM_PROMPT_REL, target)
            with target.open("a", encoding="utf-8") as f:
                f.write("\nExtra line.")
            with self.assertRaises(ValueError):
                load_system_prompt(Path(d))


class VoiceStyleTests(unittest.TestCase):
    def test_real_style_matches_pin(self):
        text = load_voice_style(APP_DIR)
        self.assertIn("at most one question", text)
        self.assertEqual(text, text.strip())

    def test_changed_style_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / VOICE_STYLE_REL
            target.parent.mkdir(parents=True)
            shutil.copy(APP_DIR / VOICE_STYLE_REL, target)
            with target.open("a", encoding="utf-8") as f:
                f.write("\nAlways answer at length.")
            with self.assertRaisesRegex(ValueError, "Voice style hash mismatch"):
                load_voice_style(Path(d))

    def test_style_does_not_live_in_research_configs(self):
        for rel in (VOICE_STYLE_REL, VOICE_REMINDER_REL):
            self.assertFalse(rel.startswith("configs/"))
            self.assertTrue((APP_DIR / rel).is_file())

    def test_real_reminder_matches_pin(self):
        text = load_voice_reminder(APP_DIR)
        self.assertTrue(text.startswith("(Spoken reply:") and text.endswith(")"))
        self.assertNotIn("\n", text)

    def test_changed_reminder_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / VOICE_REMINDER_REL
            target.parent.mkdir(parents=True)
            target.write_text("(Spoken reply: be long.)\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Voice reminder hash mismatch"):
                load_voice_reminder(Path(d))


class SnapshotTests(unittest.TestCase):
    def test_complete_snapshot_passes(self):
        with tempfile.TemporaryDirectory() as d:
            snap = fake_cache(Path(d))
            self.assertEqual(check_snapshot(Path(d), MODEL, REV), snap)
            self.assertEqual(blob_name_mismatches(snap), [])
            m = compute_manifest(snap)
            self.assertIn("model-00001-of-00002.safetensors", m["files"])

    def test_missing_snapshot_explains_download(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaisesRegex(SnapshotError, "hf download"):
            check_snapshot(Path(d), MODEL, REV)

    def test_missing_shard_fails(self):
        with tempfile.TemporaryDirectory() as d:
            fake_cache(Path(d), with_shards=("model-00001-of-00002.safetensors",))
            with self.assertRaisesRegex(SnapshotError, "shard"):
                check_snapshot(Path(d), MODEL, REV)

    def test_wrong_architecture_fails(self):
        with tempfile.TemporaryDirectory() as d:
            fake_cache(Path(d), model_type="llama")
            with self.assertRaisesRegex(SnapshotError, "model_type"):
                check_snapshot(Path(d), MODEL, REV)

    def test_corrupted_blob_is_detected(self):
        with tempfile.TemporaryDirectory() as d:
            snap = fake_cache(Path(d))
            (snap / "model-00002-of-00002.safetensors").resolve().write_bytes(b"corrupted")
            self.assertEqual(blob_name_mismatches(snap), ["model-00002-of-00002.safetensors"])

    def test_two_hop_cache_layout_uses_first_link(self):
        """huggingface_hub >= 1.x: model blob (named by SHA-256) links on to a shared store."""
        with tempfile.TemporaryDirectory() as d:
            snap = fake_cache(Path(d))
            store = Path(d) / "blobs" / "zz"
            store.mkdir(parents=True)
            for shard in ("model-00001-of-00002.safetensors", "model-00002-of-00002.safetensors"):
                model_blob = (snap / shard).resolve()
                moved = store / ("f" * 64)  # store name is NOT the content SHA-256
                moved = moved.with_name(moved.name[:-1] + shard[10])
                model_blob.rename(moved)
                model_blob.symlink_to(moved)
            self.assertEqual(blob_name_mismatches(snap), [])
            manifest = compute_manifest(snap)
            self.assertEqual(blob_name_mismatches(snap, manifest), [])
            manifest["files"]["model-00001-of-00002.safetensors"]["sha256"] = "0" * 64
            self.assertEqual(blob_name_mismatches(snap, manifest), ["model-00001-of-00002.safetensors"])

    def test_snapshot_dir_layout(self):
        self.assertEqual(
            snapshot_dir(Path("/c"), "Qwen/Qwen3-4B-Instruct-2507", REV),
            Path("/c/models--Qwen--Qwen3-4B-Instruct-2507/snapshots") / REV,
        )


class ConfigTests(unittest.TestCase):
    def test_defaults_match_research_parity(self):
        c = DemoConfig()
        self.assertEqual(
            (c.model_revision, c.max_new_tokens, c.max_input_tokens, c.seed),
            ("abcc171021d4f320b2e7f47c6f0deca67ded870c", 384, 4096, 20261123),
        )

    def test_invalid_values_rejected(self):
        for bad in (
            {"device": "tpu"},
            {"dtype": "int8"},
            {"max_new_tokens": 0},
            {"model_revision": "main"},
            {"voice_max_new_tokens": 0},
        ):
            with self.assertRaises(ValueError):
                DemoConfig(**bad)

    def test_voice_mode_is_off_by_default(self):
        c = DemoConfig()
        self.assertEqual((c.voice_mode, c.voice_max_new_tokens), (False, 192))

    def test_overrides_ignore_none(self):
        c = DemoConfig().with_overrides(device=None, max_new_tokens=200)
        self.assertEqual((c.device, c.max_new_tokens), ("auto", 200))


if __name__ == "__main__":
    unittest.main()
