"""On-device text-to-speech with Kokoro (demo only; see README, "Voice output").

The page asks for one spoken sentence at a time (the sentences of the turn
stream) and plays the returned WAV files in order. Synthesis runs on the CPU,
so it overlaps with the language model writing the next sentence on the GPU.

This replaces the browser's built-in voices, which differ between computers
and on a Mac without extra voices installed are old, flat-sounding voices.
"""

from __future__ import annotations

import importlib.util
import io
import re
import threading
import time
import warnings
import wave
from pathlib import Path
from typing import Any, Protocol

import numpy as np

from .model_identity import sha256_file, snapshot_dir
from .visemes import Timing, add_word

KOKORO_ID = "hexgrad/Kokoro-82M"
KOKORO_REVISION = "f3ff3571791e39611d31c381e3a41a3af07b4987"
KOKORO_WEIGHTS = "kokoro-v1_0.pth"
KOKORO_WEIGHTS_SHA256 = "496dba118d1a58f5f3db2efc88dbdc216e0483fc89fe6e47ee1f2c53f18ad1e4"  # = Hugging Face's
DEFAULT_VOICE = "am_michael"  # American English, male (chosen by the user on 2026-12-01)
SPACY_MODEL = "en_core_web_sm"  # used by Kokoro's English pronunciation; must be installed in advance

OUTPUT_RATE = 24_000
MAX_SPEECH_CHARS = 1000  # one sentence; the sentence chunker never sends more than a few hundred

_VOICE_NAME = re.compile(r"^[ab][fm]_[a-z]+$")  # a/b: American/British English; f/m: female/male


class SpeakerUnavailable(RuntimeError):
    """The voice cannot be loaded; the message says how to install it."""


class Speaker(Protocol):
    info: dict[str, Any]

    def synthesize(self, text: str) -> np.ndarray: ...


def encode_wav(samples: np.ndarray, rate: int = OUTPUT_RATE) -> bytes:
    """Mono 16-bit PCM WAV from float samples in [-1, 1]."""
    pcm = (np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2")
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())
    return out.getvalue()


def install_hint(voice: str = DEFAULT_VOICE) -> str:
    return (
        f"hf download {KOKORO_ID} --revision {KOKORO_REVISION} config.json {KOKORO_WEIGHTS} voices/{voice}.pt; "
        "packages: see README, 'Voice output'"
    )


class KokoroSpeaker:
    """Loads the pinned Kokoro snapshot from the local cache and speaks English text.

    One synthesis at a time (a lock); the model runs on the CPU by default so it
    never waits for, or slows, the language model on the GPU.
    """

    def __init__(self, hf_cache: Path, voice: str = DEFAULT_VOICE, *, device: str = "cpu"):
        if not _VOICE_NAME.match(voice):
            raise SpeakerUnavailable(f"Unknown voice name {voice!r}; expected a name such as {DEFAULT_VOICE!r}.")
        snap = snapshot_dir(hf_cache, KOKORO_ID, KOKORO_REVISION)
        config, weights, voice_file = snap / "config.json", snap / KOKORO_WEIGHTS, snap / "voices" / f"{voice}.pt"
        for path in (config, weights, voice_file):
            if not path.is_file() or path.stat().st_size == 0:
                raise SpeakerUnavailable(f"Missing voice file {path.name}. Download: {install_hint(voice)}")
        if importlib.util.find_spec("kokoro") is None or importlib.util.find_spec("misaki") is None:
            raise SpeakerUnavailable("The kokoro and misaki packages are not installed (README, 'Voice output').")
        if importlib.util.find_spec(SPACY_MODEL) is None:  # misaki would otherwise download it at run time
            raise SpeakerUnavailable(f"The spaCy model {SPACY_MODEL} is not installed (README, 'Voice output').")
        t0 = time.monotonic()
        if sha256_file(weights.resolve()) != KOKORO_WEIGHTS_SHA256:
            raise SpeakerUnavailable(f"{KOKORO_WEIGHTS} does not match the pinned SHA-256; download it again.")

        import torch
        from kokoro import KModel, KPipeline  # type: ignore[import-untyped]

        with warnings.catch_warnings():  # two harmless notices from the model's own layer definitions
            warnings.filterwarnings("ignore", message="dropout option adds dropout", category=UserWarning)
            warnings.filterwarnings("ignore", message=".*weight_norm.* is deprecated", category=FutureWarning)
            model = KModel(repo_id=KOKORO_ID, config=str(config), model=str(weights)).to(device).eval()
        self.torch = torch
        self.pipeline = KPipeline(lang_code=voice[0], repo_id=KOKORO_ID, model=model)
        self.voice_file = str(voice_file)
        self.pipeline.load_voice(self.voice_file)  # loaded once, cached by the pipeline
        self._lock = threading.Lock()
        self.info = {
            "model_id": KOKORO_ID,
            "model_revision": KOKORO_REVISION,
            "voice": voice,
            "voice_sha256": sha256_file(voice_file.resolve()),
            "device": device,
            "load_seconds": round(time.monotonic() - t0, 2),
        }

    def synthesize(self, text: str) -> np.ndarray:
        """Speech for `text` as float32 samples at 24 kHz (empty when there is nothing to say)."""
        return self.synthesize_timed(text)[0]

    def synthesize_timed(self, text: str) -> tuple[np.ndarray, Timing]:
        """Speech for `text` and, for the talking head, when each word and mouth shape is heard.

        Kokoro splits long text into chunks; each chunk's token times start at zero, so they are
        shifted by the length of the audio before them.
        """
        parts: list[np.ndarray] = []
        timing = Timing()
        offset = 0.0
        with self._lock, self.torch.inference_mode():
            for r in self.pipeline(text, voice=self.voice_file):
                if r.audio is None:
                    continue
                audio = r.audio.numpy()
                for t in r.tokens or []:
                    if t.start_ts is not None and t.end_ts is not None:
                        add_word(timing, t.text, t.phonemes or "", offset + t.start_ts, offset + t.end_ts)
                parts.append(audio)
                offset += len(audio) / OUTPUT_RATE
        samples = np.concatenate(parts).astype(np.float32) if parts else np.zeros(0, dtype=np.float32)
        return samples, timing

    def warm_up(self) -> None:
        """One short sentence, so the first answer does not pay start-up costs."""
        self.synthesize("Hello.")
