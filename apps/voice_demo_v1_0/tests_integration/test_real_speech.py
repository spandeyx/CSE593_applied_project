"""Real speech-to-text tests: Whisper on the local GPU with spoken questions made by macOS `say`.

Run from apps/voice_demo_v1_0:
    VOICE_DEMO_REAL_MODEL=1 ../../.venv-demo/bin/python -m unittest tests_integration.test_real_speech -v
Skipped unless VOICE_DEMO_REAL_MODEL=1 and `say` exists (macOS).
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

import numpy as np

from avatar_demo.config import DemoConfig
from avatar_demo.transcribe import SAMPLE_RATE, read_wav

ENABLED = os.environ.get("VOICE_DEMO_REAL_MODEL") == "1" and shutil.which("say") is not None
QUESTIONS = [
    "What is courage?",
    "Is it ever right to break the law?",
    "Can virtue be taught, Socrates?",
    "I think justice means helping your friends and harming your enemies.",
]


def words(text):
    return re.sub(r"[^a-z' ]", " ", text.lower()).split()


def spoken_wav(text: str, folder: Path) -> bytes:
    """The question spoken by macOS text-to-speech, as the page would upload it (mono 16-bit 16 kHz WAV)."""
    path = folder / "q.wav"
    subprocess.run(
        ["say", "-o", str(path), "--file-format=WAVE", f"--data-format=LEI16@{SAMPLE_RATE}", text], check=True
    )
    return path.read_bytes()


@unittest.skipUnless(ENABLED, "set VOICE_DEMO_REAL_MODEL=1 on macOS to run real speech tests")
class RealSpeechTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import torch

        from avatar_demo.transcribe import WhisperTranscriber

        device = "mps" if torch.backends.mps.is_available() else "cpu"
        cls.gpu_lock = threading.Lock()
        cls.stt = WhisperTranscriber(DemoConfig().hf_cache, device, gpu_lock=cls.gpu_lock)
        cls.stt.warm_up()
        cls.tmp = tempfile.TemporaryDirectory()
        cls.folder = Path(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_spoken_questions_are_transcribed(self):
        for question in QUESTIONS:
            audio = read_wav(spoken_wav(question, self.folder))
            t0 = time.monotonic()
            text = self.stt.transcribe(audio)
            elapsed = time.monotonic() - t0
            print(f"\n  {elapsed:.2f} s for {audio.size / SAMPLE_RATE:.1f} s: {text!r}", file=sys.stderr)
            self.assertEqual(words(text), words(question))
            self.assertLess(elapsed, 3.0)

    def test_silence_and_noise_give_no_text(self):
        rng = np.random.default_rng(1)
        self.assertEqual(self.stt.transcribe(np.zeros(2 * SAMPLE_RATE, dtype=np.float32)), "")
        self.assertEqual(self.stt.transcribe(rng.normal(0, 0.002, 2 * SAMPLE_RATE).astype(np.float32)), "")

    def test_waits_for_the_shared_gpu_lock(self):
        audio = read_wav(spoken_wav("Hello.", self.folder))
        done = threading.Event()
        with self.gpu_lock:  # the language model is "generating"
            worker = threading.Thread(target=lambda: (self.stt.transcribe(audio), done.set()))
            worker.start()
            time.sleep(0.5)
            self.assertFalse(done.is_set())
        worker.join(timeout=10)
        self.assertTrue(done.is_set())

    def test_upload_over_http(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
        from fakes import FakeBackend
        from test_server import LiveServer

        with LiveServer(FakeBackend(), transcriber=self.stt) as srv:
            status, data = srv.upload("/api/transcribe", spoken_wav("Is it ever right to break the law?", self.folder))
        self.assertEqual(status, 200)
        self.assertEqual(words(data["text"]), words("Is it ever right to break the law?"))


if __name__ == "__main__":
    unittest.main()
