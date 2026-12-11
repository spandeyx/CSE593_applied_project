"""Real voice output tests: Kokoro on the CPU; Whisper transcribes what it said to check that it is clear.

Run from apps/voice_demo_v1_0:
    export HF_HUB_OFFLINE=1 VOICE_DEMO_REAL_MODEL=1
    ../../.venv-demo/bin/python -m unittest tests_integration.test_real_voice -v
Skipped unless VOICE_DEMO_REAL_MODEL=1. HF_HUB_OFFLINE=1 proves that nothing is downloaded.
"""

import io
import os
import re
import sys
import time
import unittest
import wave
from pathlib import Path

import numpy as np

from avatar_demo.config import DemoConfig
from avatar_demo.synthesize import DEFAULT_VOICE, OUTPUT_RATE
from avatar_demo.transcribe import SAMPLE_RATE

ENABLED = os.environ.get("VOICE_DEMO_REAL_MODEL") == "1"
SENTENCES = [
    "Courage, you say, is standing firm in battle.",
    "But tell me: is the soldier who retreats in order to fight again a coward?",
    "Then let us examine what we mean by justice, my friend.",
]


def words(text):
    return re.sub(r"[^a-z' ]", " ", text.lower()).split()


def to_16k(audio: np.ndarray) -> np.ndarray:
    """24 kHz -> 16 kHz by linear interpolation (enough for a transcription check)."""
    n = int(audio.size * SAMPLE_RATE / OUTPUT_RATE)
    return np.interp(np.arange(n) * OUTPUT_RATE / SAMPLE_RATE, np.arange(audio.size), audio).astype(np.float32)


@unittest.skipUnless(ENABLED, "set VOICE_DEMO_REAL_MODEL=1 to run real voice tests")
class RealVoiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import torch

        from avatar_demo.synthesize import KokoroSpeaker
        from avatar_demo.transcribe import WhisperTranscriber

        cfg = DemoConfig()
        cls.speaker = KokoroSpeaker(cfg.hf_cache)
        cls.speaker.warm_up()
        cls.stt = WhisperTranscriber(cfg.hf_cache, "mps" if torch.backends.mps.is_available() else "cpu")

    def test_sentences_are_spoken_clearly_and_fast(self):
        for sentence in SENTENCES:
            t0 = time.monotonic()
            audio = self.speaker.synthesize(sentence)
            elapsed = time.monotonic() - t0
            seconds = audio.size / OUTPUT_RATE
            heard = self.stt.transcribe(to_16k(audio))
            print(f"\n  {elapsed:.2f} s for {seconds:.1f} s of speech: {heard!r}", file=sys.stderr)
            self.assertEqual(audio.dtype, np.float32)
            self.assertLessEqual(float(np.abs(audio).max()), 1.0)
            self.assertEqual(words(heard), words(sentence))
            self.assertLess(elapsed, seconds / 3)  # well ahead of playback

    def test_word_and_mouth_shape_timings_follow_the_audio(self):
        """The talking head's lip timings (added 2026-12-06): every word, in order, inside the audio."""
        long_text = " ".join(SENTENCES * 3)  # long enough for Kokoro to split it into chunks
        for text in [*SENTENCES, long_text]:
            audio, timing = self.speaker.synthesize_timed(text)
            ms = 1000 * audio.size / OUTPUT_RATE
            with self.subTest(text=text[:40]):
                self.assertEqual(audio.size, self.speaker.synthesize(text).size)  # same speech as before
                self.assertEqual([w.lower() for w in timing.words], words(text.replace("'", "")) or timing.words)
                self.assertEqual(timing.wtimes, sorted(timing.wtimes))
                self.assertEqual(timing.vtimes, sorted(timing.vtimes))
                self.assertGreater(len(timing.visemes), len(timing.words))
                self.assertLessEqual(timing.wtimes[-1] + timing.wdurations[-1], ms + 1)
                self.assertGreater(timing.wtimes[-1] + timing.wdurations[-1], ms - 1500)  # ends near the audio

    def test_pinned_voice_and_blank_text(self):
        self.assertEqual(self.speaker.info["voice"], DEFAULT_VOICE)
        self.assertEqual(len(self.speaker.info["voice_sha256"]), 64)
        self.assertEqual(self.speaker.synthesize("   ").size, 0)

    def test_speech_over_http(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
        from fakes import FakeBackend
        from test_server import LiveServer

        with LiveServer(FakeBackend(), speaker=self.speaker) as srv:
            sid = srv.session()
            status, headers, body = srv.raw("POST", f"/api/sessions/{sid}/speech", {"text": SENTENCES[0]})
        self.assertEqual((status, headers["Content-Type"]), (200, "audio/wav"))
        with wave.open(io.BytesIO(body), "rb") as w:
            self.assertEqual(w.getframerate(), OUTPUT_RATE)
            audio = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
        self.assertEqual(words(self.stt.transcribe(to_16k(audio))), words(SENTENCES[0]))


if __name__ == "__main__":
    unittest.main()
