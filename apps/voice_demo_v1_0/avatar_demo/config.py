"""Demo configuration with research-parity defaults.

The model identity and persona prompt are the same pins that the research
runtimes use (src/inference/s0_cli_v0_2.py, configs/s1/s1_config_v0_*.json).
Every value that differs from the research configuration must be documented
in the README ("Differences from the research runtimes").
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

MODEL_ID = "Qwen/Qwen3-4B-Instruct-2507"
MODEL_REVISION = "abcc171021d4f320b2e7f47c6f0deca67ded870c"

# S0 v0.2 persona prompt, pinned by configs/s1/s1_config_v0_1.json (s0_prompt_sha256).
SYSTEM_PROMPT_REL = "configs/s0/s0_system_prompt_v0_2.txt"
SYSTEM_PROMPT_SHA256 = "94e6a320e6fa672a1e82ec8191fe7fef7f47b8e2de5025872d5e9be75cf1bb79"

APP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]

# Demo-only voice mode (README, "Voice mode"). Paths relative to APP_DIR.
# - Style rules, added after the unchanged S0 prompt in the system message.
#   (prompts/voice_style_v1_1.txt was measured and brought no improvement; not used.)
# - A one-line reminder, appended to the latest user message in the prompt only;
#   the stored history keeps the user's original words.
VOICE_STYLE_REL = "prompts/voice_style_v1_0.txt"
VOICE_STYLE_SHA256 = "ba5b3a9cbcd7a0577ca01f7522e9158f083c868ec676cd09fb15618d9505556b"
VOICE_REMINDER_REL = "prompts/voice_turn_reminder_v1_0.txt"
VOICE_REMINDER_SHA256 = "5cea2e75968535d0f043dc2eb99c1488553678646599679e429213571e035b06"


def default_hf_cache() -> Path:
    """Hugging Face hub cache directory, following the library's own precedence."""
    if os.environ.get("HF_HUB_CACHE"):
        return Path(os.environ["HF_HUB_CACHE"]).expanduser()
    if os.environ.get("HF_HOME"):
        return Path(os.environ["HF_HOME"]).expanduser() / "hub"
    return Path.home() / ".cache" / "huggingface" / "hub"


@dataclass(frozen=True)
class DemoConfig:
    repo_root: Path = REPO_ROOT
    hf_cache: Path = field(default_factory=default_hf_cache)
    model_id: str = MODEL_ID
    model_revision: str = MODEL_REVISION
    # Research parity (S0 v0.2): greedy decoding, 384 new tokens, 4,096 input tokens.
    max_new_tokens: int = 384
    max_input_tokens: int = 4096
    seed: int = 20261123
    device: str = "auto"  # "auto" | "mps" | "cuda" | "cpu"
    dtype: str = "bfloat16"  # "bfloat16" | "float16" | "float32"
    # Demo safeguards (not in the research runtimes).
    max_user_chars: int = 2000
    max_history_pairs: int = 50
    # Voice mode (demo only): S0 prompt + voice style rules, shorter answer budget.
    # 192 tokens leaves room for the style's ~120-word "explain in detail" case.
    voice_mode: bool = False
    voice_max_new_tokens: int = 192

    def __post_init__(self) -> None:
        if self.max_new_tokens < 1 or self.max_input_tokens < 32:
            raise ValueError("max_new_tokens must be >= 1 and max_input_tokens >= 32")
        if self.voice_max_new_tokens < 1:
            raise ValueError("voice_max_new_tokens must be >= 1")
        if self.device not in ("auto", "mps", "cuda", "cpu"):
            raise ValueError(f"Unsupported device: {self.device}")
        if self.dtype not in ("bfloat16", "float16", "float32"):
            raise ValueError(f"Unsupported dtype: {self.dtype}")
        if len(self.model_revision) != 40:
            raise ValueError("model_revision must be a full 40-character commit hash")

    def with_overrides(self, **changes: Any) -> DemoConfig:
        return replace(self, **{k: v for k, v in changes.items() if v is not None})


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_pinned_text(path: Path, expected_sha256: str, label: str) -> str:
    """Read a hash-pinned text file; fail closed if its bytes changed or it is empty."""
    raw = Path(path).read_bytes()
    actual = sha256_bytes(raw)
    if actual != expected_sha256:
        raise ValueError(f"{label} hash mismatch for {path}: {actual}")
    text = raw.decode("utf-8").strip()
    if not text:
        raise ValueError(f"{label} is empty")
    return text


def load_system_prompt(repo_root: Path = REPO_ROOT) -> str:
    """Read the pinned S0 v0.2 persona prompt and fail closed if its bytes changed."""
    return load_pinned_text(Path(repo_root) / SYSTEM_PROMPT_REL, SYSTEM_PROMPT_SHA256, "System prompt")


def load_voice_style(app_dir: Path = APP_DIR) -> str:
    """Read the pinned demo voice-style rules and fail closed if their bytes changed."""
    return load_pinned_text(Path(app_dir) / VOICE_STYLE_REL, VOICE_STYLE_SHA256, "Voice style")


def load_voice_reminder(app_dir: Path = APP_DIR) -> str:
    """Read the pinned per-turn voice reminder and fail closed if its bytes changed."""
    return load_pinned_text(Path(app_dir) / VOICE_REMINDER_REL, VOICE_REMINDER_SHA256, "Voice reminder")
