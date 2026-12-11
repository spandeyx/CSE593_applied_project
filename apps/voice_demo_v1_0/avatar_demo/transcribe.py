"""On-device speech-to-text with Whisper (demo only; see README, "Voice input").

The browser records the microphone itself and uploads one WAV file per question:
mono, 16-bit PCM, 16 kHz, at most 30 seconds (Whisper's input window). The
audio is transcribed in memory and never stored; only the resulting text
becomes the user's turn, as if typed.

This replaces the browser's own speech recognition, which works only in some
browsers (Chrome, Edge, Safari), needs the browser maker's cloud service, and
fails with a "network" error elsewhere (Brave, Arc, blocked networks).
"""

from __future__ import annotations

import io
import re
import threading
import time
import wave
from pathlib import Path
from typing import Any, Protocol

import numpy as np

from .model_identity import SnapshotError, check_snapshot

WHISPER_ID = "openai/whisper-small.en"
WHISPER_REVISION = "e8727524f962ee844a7319d92be39ac1bd25655a"
EXTRA_FILES = ("preprocessor_config.json", "vocab.json", "merges.txt")  # beyond check_snapshot's list

SAMPLE_RATE = 16_000
MAX_SECONDS = 30.0  # Whisper's window; longer audio would be cut silently
MAX_WAV_BYTES = 44 + int(MAX_SECONDS * SAMPLE_RATE) * 2 + 1024  # header, samples, slack for extra chunks
MAX_TEXT_TOKENS = 160  # decoder length incl. start tokens: enough for 30 s of fast speech; stops repetition loops

# Vocabulary prompt (added 2026-12-06; system test review v1.0, finding 5.3). Without it Whisper heard the
# dialogue name in 11 of 30 spoken source questions ("youth of fro", "menu", "critter"), and 11 of 27 were then
# routed as plain questions; with it, 24 of 30 (synthetic voices, docs/qa/v1_0). Whisper reads the prompt as
# the text before the audio, so it prefers these spellings; the prompt is not part of the output.
VOCABULARY_PROMPT = (
    "A question about Plato's dialogues: the Apology, Charmides, Crito, Euthyphro, Gorgias, Laches, Lysis, "
    "Meno and Protagoras. Socrates, Chaerephon, Callicles, Polus, Nicias, Critias, Meletus, Xenophon."
)

# Silence gate. Whisper invents text for silence or noise ("Thank you.", "you"),
# so audio without speech-like energy is never transcribed.
FRAME_SAMPLES = 480  # 30 ms
SPEECH_RMS = 0.005  # about -46 dBFS; quiet speech with automatic gain is well above this
MIN_SPEECH_FRAMES = 4  # at least 120 ms above the level

_ANNOTATION = re.compile(r"\[[^\]]*\]|\([^)]*\)|\*[^*]*\*")  # [BLANK_AUDIO], (music), *cough*


class AudioError(ValueError):
    """The uploaded audio is not in the expected format; the message is safe to show."""


class Transcriber(Protocol):
    info: dict[str, Any]

    def transcribe(self, audio: np.ndarray) -> str: ...


def read_wav(data: bytes) -> np.ndarray:
    """Decode a mono 16-bit 16 kHz WAV file to float32 samples in [-1, 1)."""
    if len(data) > MAX_WAV_BYTES:
        raise AudioError(f"The recording is longer than {MAX_SECONDS:.0f} seconds.")
    try:
        with wave.open(io.BytesIO(data), "rb") as w:
            if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, SAMPLE_RATE):
                raise AudioError("Expected mono 16-bit audio at 16 kHz.")
            frames = w.readframes(w.getnframes())
    except (wave.Error, EOFError) as exc:
        raise AudioError("The upload is not a valid WAV file.") from exc
    samples = np.frombuffer(frames, dtype="<i2")
    if samples.size / SAMPLE_RATE > MAX_SECONDS:
        raise AudioError(f"The recording is longer than {MAX_SECONDS:.0f} seconds.")
    return samples.astype(np.float32) / 32768.0


def has_speech(audio: np.ndarray) -> bool:
    """True when enough 30 ms frames carry speech-like energy."""
    frames = audio.size // FRAME_SAMPLES
    if frames < MIN_SPEECH_FRAMES:
        return False
    blocks = audio[: frames * FRAME_SAMPLES].reshape(frames, FRAME_SAMPLES)
    rms = np.sqrt(np.mean(np.square(blocks, dtype=np.float64), axis=1))
    return int(np.count_nonzero(rms >= SPEECH_RMS)) >= MIN_SPEECH_FRAMES


def clean_transcript(text: str) -> str:
    """Remove sound annotations and extra spaces; "" when no words remain."""
    text = " ".join(_ANNOTATION.sub(" ", text).split())
    return text if re.search(r"[A-Za-z0-9]", text) else ""


class WhisperTranscriber:
    """Loads the pinned Whisper snapshot from the local cache and transcribes English speech.

    `gpu_lock`, when given, is shared with the language model so that the two
    never run on the GPU at the same time.
    """

    def __init__(
        self,
        hf_cache: Path,
        device: str,
        *,
        gpu_lock: Any = None,
        prompt: str | None = VOCABULARY_PROMPT,
        model_id: str = WHISPER_ID,
        revision: str = WHISPER_REVISION,
    ):
        import torch
        from transformers import WhisperForConditionalGeneration, WhisperProcessor

        snap = check_snapshot(hf_cache, model_id, revision, expected_model_type="whisper")
        for name in EXTRA_FILES:
            if not (snap / name).is_file():
                raise SnapshotError(f"Missing file in Whisper snapshot: {name}")
        self.torch = torch
        self.device = device
        # Full precision everywhere: about 0.2 s per question on the M5 (0.1 s in float16), and
        # float16 on the Apple GPU once turned one question into "All right." (2026-12-01; not
        # reproduced in 240 later float16 decodes, but correctness outweighs 0.1 s).
        self.dtype = torch.float32
        t0 = time.monotonic()
        self.processor = WhisperProcessor.from_pretrained(str(snap), local_files_only=True)
        self.model = WhisperForConditionalGeneration.from_pretrained(str(snap), dtype=self.dtype, local_files_only=True)
        self.model.to(device)
        self.model.eval()
        self.model.requires_grad_(False)
        gen = self.model.generation_config  # greedy decoding (no sampling, one beam) by default
        gen.forced_decoder_ids = None  # deprecated; generate() adds the English-only start tokens itself
        self._prompt_ids = None
        if prompt:
            self._prompt_ids = self.processor.get_prompt_ids(prompt, return_tensors="pt").to(device)
        # The prompt's tokens count toward the decoder length; the question keeps its full budget.
        gen.max_length = MAX_TEXT_TOKENS + (len(self._prompt_ids) if self._prompt_ids is not None else 0)
        self._gpu_lock = gpu_lock if gpu_lock is not None else threading.Lock()
        self.info = {
            "model_id": model_id,
            "model_revision": revision,
            "device": device,
            "dtype": str(self.dtype).replace("torch.", ""),
            "prompt": prompt or "",
            "load_seconds": round(time.monotonic() - t0, 2),
        }

    def _decode(self, audio: np.ndarray) -> str:
        features = self.processor(audio, sampling_rate=SAMPLE_RATE, return_tensors="pt").input_features
        kwargs = {"prompt_ids": self._prompt_ids} if self._prompt_ids is not None else {}
        with self._gpu_lock, self.torch.inference_mode():
            ids = self.model.generate(features.to(self.device, self.dtype), **kwargs)
        text = str(self.processor.batch_decode(ids, skip_special_tokens=True, clean_up_tokenization_spaces=False)[0])
        prompt = str(self.info["prompt"])
        if prompt and text.strip().startswith(prompt):  # never seen with transformers 5.17; kept as a guard
            text = text.strip()[len(prompt) :]
        return text

    def transcribe(self, audio: np.ndarray) -> str:
        """Text of the speech in `audio` (16 kHz float32), or "" when there is none."""
        if not has_speech(audio):
            return ""
        return clean_transcript(self._decode(audio))

    def warm_up(self) -> None:
        """One decode of a short tone, so the first question does not pay start-up costs."""
        t = np.arange(SAMPLE_RATE, dtype=np.float32) / SAMPLE_RATE
        self._decode(0.1 * np.sin(2 * np.pi * 220.0 * t))
