"""Systems under test: each runs scripted turns exactly as its app would, and reports its identity.

A system gives `identity()` (everything that determines its answers: code, prompts, weights,
settings) and `new_session(mode, log_dir, label)`, a session whose `turn(text, on_text=...)` returns
the demo's `TurnResult`. Later versions (I-1 Sources mode, I-2 Conversation mode) are added here as
new, separately named systems (`after_v1_0`); existing entries are never changed, because a
system's name stands for a fixed configuration.

demo_v1_0 is the voice demo as committed on 2026-12-03 (app 1.1.0), configured as its server
configures a page session: answers "modes" (Conversation and Sources), voice mode on, Sources mode
with the corrected S1 checks, the warm-up generation at start, and streamed Conversation answers.
"""

from __future__ import annotations

import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from .fingerprint import REPO_ROOT, sha256_text
from .suite import sha256_file

APP_DIR = REPO_ROOT / "apps" / "voice_demo_v1_0"


class Session(Protocol):
    def turn(self, user_text: Any, on_text: Callable[[str], None] | None = None) -> Any: ...


class System(Protocol):
    name: str

    def identity(self) -> dict[str, Any]: ...

    def new_session(self, mode: str, log_dir: Path, label: str) -> Session: ...


def _app_import_path() -> None:
    if str(APP_DIR) not in sys.path:
        sys.path.insert(0, str(APP_DIR))


def app_file_hashes(app_dir: Path = APP_DIR) -> dict[str, str]:
    """SHA-256 of the demo's code, prompts and model manifest (paths relative to the app folder)."""
    files = sorted(
        [*(app_dir / "avatar_demo").glob("*.py"), *(app_dir / "prompts").glob("*.txt"), app_dir / "model_manifest.json"]
    )
    return {str(p.relative_to(app_dir)): sha256_file(p) for p in files}


def weight_identity(snapshot: Path, manifest_path: Path) -> dict[str, Any]:
    """Hash every snapshot file (about 8 GB) and require a match with the app's model manifest."""
    import json

    _app_import_path()
    from avatar_demo.model_identity import compute_manifest

    computed = compute_manifest(snapshot)["files"]
    expected = json.loads(manifest_path.read_text(encoding="utf-8"))["files"]
    if computed != expected:
        differing = sorted(k for k in set(computed) | set(expected) if computed.get(k) != expected.get(k))
        raise RuntimeError(f"Model snapshot differs from {manifest_path.name}: {differing}")
    return {"files": {name: v["sha256"] for name, v in computed.items()}, "matches_manifest": True}


class DemoV10:
    """The voice demo 1.1.0 as a page session uses it (see the module docstring)."""

    name = "demo_v1_0"

    def __init__(self, device: str | None = None, hash_weights: bool = True):
        _app_import_path()
        from avatar_demo import __version__
        from avatar_demo.config import (
            SYSTEM_PROMPT_SHA256,
            VOICE_REMINDER_SHA256,
            VOICE_STYLE_SHA256,
            DemoConfig,
        )
        from avatar_demo.grounded import GroundedEngine
        from avatar_demo.runtime import load_backend
        from avatar_demo.server import warm_up

        self.cfg = DemoConfig().with_overrides(device=device)
        self.app_files = app_file_hashes()  # before loading, so the hashes describe the code that runs
        t0 = time.monotonic()
        self.backend = load_backend(self.cfg)
        warm_up(self.backend)
        self.engine = GroundedEngine(self.backend, self.cfg, policy="corrected")
        self.load_seconds = round(time.monotonic() - t0, 1)
        snapshot = Path(self.backend.info["snapshot"])
        weights = weight_identity(snapshot, APP_DIR / "model_manifest.json") if hash_weights else None
        info = {k: v for k, v in self.backend.info.items() if k not in ("load_seconds", "snapshot")}
        template = self.backend.tokenizer.chat_template
        self._identity = {
            "name": self.name,
            "app_version": __version__,
            "app_files": self.app_files,
            "settings": {
                "answers": "modes",
                "voice_mode": True,
                "grounded_policy": "corrected",
                "warm_up": True,
                "conversation_answers_streamed": True,
                "device_requested": self.cfg.device,
                "dtype": self.cfg.dtype,
                "seed": self.cfg.seed,
                "max_new_tokens": self.cfg.max_new_tokens,
                "voice_max_new_tokens": self.cfg.voice_max_new_tokens,
                "max_input_tokens": self.cfg.max_input_tokens,
                "max_user_chars": self.cfg.max_user_chars,
                "max_history_pairs": self.cfg.max_history_pairs,
            },
            "prompts": {
                "system_prompt_sha256": SYSTEM_PROMPT_SHA256,
                "voice_style_sha256": VOICE_STYLE_SHA256,
                "voice_reminder_sha256": VOICE_REMINDER_SHA256,
            },
            "backend": info,
            "chat_template_sha256": sha256_text(template) if isinstance(template, str) else None,
            "weights": weights,
            "grounded": {**self.engine.info, "canonical_index_sha256": self.engine.core.SPEC["canonical_index_sha256"]},
        }

    def identity(self) -> dict[str, Any]:
        return self._identity

    def new_session(self, mode: str, log_dir: Path, label: str) -> Session:
        from avatar_demo.runtime import new_session

        # As the server: a session starts in Conversation mode, then the page's mode is set.
        conv = new_session(self.backend, self.cfg, log_dir, label=label, grounded_engine=self.engine)
        conv.set_voice_mode(True)
        conv.set_answers(mode)
        return conv


def package_hashes(folder: Path, app_dir: Path = APP_DIR) -> dict[str, str]:
    """SHA-256 of every file of an app subpackage (code and data), relative to the app folder."""
    files = sorted(p for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    return {str(p.relative_to(app_dir)): sha256_file(p) for p in files}


class AfterV10:
    """The demo with improvements I-1 and I-2: the "after" system of the pre-registration.

    It is configured as `demo_v1_0` (answers "modes", voice mode on, the warm-up generation,
    streamed Conversation answers), with two changes:

    - Sources mode v2 (I-1, `avatar_demo/sources_v2/`) in place of Sources mode v1, with its defaults
      (hybrid retrieval with the rewrite, the FactCG support check chosen by PROTOCOL_v1_1 section 7);
    - Conversation mode v2 (I-2, `avatar_demo/socratic_v2/`): one controller per session, its
      extraction on a thread as in the server. `RECORD` follows the I-2 protocol's decision rule
      (PROTOCOL_v1_0.md section 6 in experiments/i2_conversation).
    """

    name = "after_v1_0"
    # I-2 planted result (results/i2_conversation_v1_0/planted/20261205T223005Z): 2 false tensions,
    # limit 1, so by the pre-registered rule the record does not feed the reply prompt.
    RECORD = False

    def __init__(self, device: str | None = None, hash_weights: bool = True):
        _app_import_path()
        from avatar_demo import __version__
        from avatar_demo.config import (
            SYSTEM_PROMPT_SHA256,
            VOICE_REMINDER_SHA256,
            VOICE_STYLE_SHA256,
            DemoConfig,
        )
        from avatar_demo.runtime import load_backend
        from avatar_demo.server import warm_up
        from avatar_demo.socratic_v2.controller import ControllerFactory
        from avatar_demo.sources_v2.engine import SourcesV2Engine

        self.cfg = DemoConfig().with_overrides(device=device)
        self.app_files = (
            app_file_hashes()
            | package_hashes(APP_DIR / "avatar_demo" / "sources_v2")
            | package_hashes(APP_DIR / "avatar_demo" / "socratic_v2")
        )
        t0 = time.monotonic()
        self.backend = load_backend(self.cfg)
        warm_up(self.backend)
        self.engine = SourcesV2Engine(self.backend, self.cfg)
        self.controllers = ControllerFactory(self.backend, self.cfg.hf_cache, record=self.RECORD)
        self.load_seconds = round(time.monotonic() - t0, 1)
        snapshot = Path(self.backend.info["snapshot"])
        weights = weight_identity(snapshot, APP_DIR / "model_manifest.json") if hash_weights else None
        info = {k: v for k, v in self.backend.info.items() if k not in ("load_seconds", "snapshot")}
        template = self.backend.tokenizer.chat_template
        self._identity = {
            "name": self.name,
            "app_version": __version__,
            "app_files": self.app_files,
            "settings": {
                "answers": "modes",
                "voice_mode": True,
                "sources": "v2",
                "conversation": "v2",
                "conversation_record": self.RECORD,
                "warm_up": True,
                "conversation_answers_streamed": True,
                "device_requested": self.cfg.device,
                "dtype": self.cfg.dtype,
                "seed": self.cfg.seed,
                "max_new_tokens": self.cfg.max_new_tokens,
                "voice_max_new_tokens": self.cfg.voice_max_new_tokens,
                "max_input_tokens": self.cfg.max_input_tokens,
                "max_user_chars": self.cfg.max_user_chars,
                "max_history_pairs": self.cfg.max_history_pairs,
            },
            "prompts": {
                "system_prompt_sha256": SYSTEM_PROMPT_SHA256,
                "voice_style_sha256": VOICE_STYLE_SHA256,
                "voice_reminder_sha256": VOICE_REMINDER_SHA256,
            },
            "backend": info,
            "chat_template_sha256": sha256_text(template) if isinstance(template, str) else None,
            "weights": weights,
            "grounded": {**self.engine.info, "canonical_index_sha256": self.engine.core.SPEC["canonical_index_sha256"]},
            "conversation_controller": self.controllers().info,
        }

    def identity(self) -> dict[str, Any]:
        return self._identity

    def new_session(self, mode: str, log_dir: Path, label: str) -> Session:
        from avatar_demo.runtime import new_session

        conv = new_session(
            self.backend, self.cfg, log_dir, label=label, grounded_engine=self.engine, controller=self.controllers()
        )
        conv.set_voice_mode(True)
        conv.set_answers(mode)
        return conv


SYSTEMS: dict[str, type] = {"demo_v1_0": DemoV10, "after_v1_0": AfterV10}


def build_system(name: str, device: str | None = None, hash_weights: bool = True) -> System:
    if name not in SYSTEMS:
        raise ValueError(f"Unknown system {name!r}; expected one of {sorted(SYSTEMS)}")
    system: System = SYSTEMS[name](device=device, hash_weights=hash_weights)
    return system
