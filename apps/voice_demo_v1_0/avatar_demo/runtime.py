"""Shared start-up: build the backend once, create sessions with logs."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

from . import __version__
from .config import (
    APP_DIR,
    SYSTEM_PROMPT_SHA256,
    VOICE_REMINDER_SHA256,
    VOICE_STYLE_SHA256,
    DemoConfig,
    load_system_prompt,
    load_voice_reminder,
    load_voice_style,
)
from .conversation import Backend, Conversation

if TYPE_CHECKING:
    from .backend import LocalHFBackend
    from .grounded import Engine
    from .socratic_v2.controller import SocraticController

OUTPUT_DIR = APP_DIR / "runtime_outputs"


def stamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


def load_backend(cfg: DemoConfig) -> LocalHFBackend:
    from .backend import LocalHFBackend  # imports torch lazily

    return LocalHFBackend(cfg)


def new_session(
    backend: Backend,
    cfg: DemoConfig,
    log_dir: Path | None = None,
    label: str = "chat",
    grounded_engine: Engine | None = None,
    answers: str | None = None,
    controller: SocraticController | None = None,
    repeat_guard: bool = False,
    keep_log: bool = True,
) -> Conversation:
    """`keep_log` False writes nothing about the conversation to disk (public link)."""
    system_prompt = load_system_prompt(cfg.repo_root)
    # Loaded and hash-checked even when voice mode starts off.
    voice_style = load_voice_style()
    voice_reminder = load_voice_reminder()
    log_dir = Path(log_dir) if log_dir else OUTPUT_DIR / "sessions"
    log_path = log_dir / f"{label}_{stamp()}.jsonl"
    meta = {
        "app_version": __version__,
        "system_prompt_sha256": SYSTEM_PROMPT_SHA256,
        "voice_style_sha256": VOICE_STYLE_SHA256,
        "voice_reminder_sha256": VOICE_REMINDER_SHA256,
        "voice_max_new_tokens": cfg.voice_max_new_tokens,
        "backend": getattr(backend, "info", {}),
        "grounded": getattr(grounded_engine, "info", None),
        "answers": answers or "conversation",
        "repeat_guard": repeat_guard,
        **({"conversation_controller": controller.info} if controller is not None else {}),
    }
    return Conversation(
        backend,
        system_prompt,
        max_user_chars=cfg.max_user_chars,
        max_history_pairs=cfg.max_history_pairs,
        log_path=log_path if keep_log else None,
        session_meta=meta,
        voice_style=voice_style,
        voice_reminder=voice_reminder,
        voice_max_new_tokens=cfg.voice_max_new_tokens,
        voice_mode=cfg.voice_mode,
        grounded_engine=grounded_engine,
        answers=answers,
        controller=controller,
        repeat_guard=repeat_guard,
    )
