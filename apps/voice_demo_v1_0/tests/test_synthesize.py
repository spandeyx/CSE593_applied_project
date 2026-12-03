"""Voice output helpers that need no model: WAV encoding and the set-up checks."""

import io
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

from avatar_demo.synthesize import (
    KOKORO_ID,
    KOKORO_REVISION,
    OUTPUT_RATE,
    KokoroSpeaker,
    SpeakerUnavailable,
    encode_wav,
)


class EncodeWavTests(unittest.TestCase):
    def test_round_trip_mono_16_bit(self):
        samples = np.array([0.0, 0.5, -0.5, 1.0, -1.0], dtype=np.float32)
        with wave.open(io.BytesIO(encode_wav(samples)), "rb") as w:
            self.assertEqual((w.getnchannels(), w.getsampwidth(), w.getframerate()), (1, 2, OUTPUT_RATE))
            decoded = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
        np.testing.assert_array_equal(decoded, [0, 16383, -16383, 32767, -32767])

    def test_out_of_range_samples_are_clipped(self):
        with wave.open(io.BytesIO(encode_wav(np.array([3.0, -3.0], dtype=np.float32))), "rb") as w:
            decoded = np.frombuffer(w.readframes(2), dtype="<i2")
        np.testing.assert_array_equal(decoded, [32767, -32767])

    def test_empty_audio_is_a_valid_file(self):
        with wave.open(io.BytesIO(encode_wav(np.zeros(0, dtype=np.float32))), "rb") as w:
            self.assertEqual(w.getnframes(), 0)


class SetupCheckTests(unittest.TestCase):
    def test_bad_voice_name_is_rejected(self):
        for name in ("george", "bm_George", "xm_test", "../bm_george", "bm_george.pt"):
            with self.assertRaisesRegex(SpeakerUnavailable, "Unknown voice name"):
                KokoroSpeaker(Path("/nonexistent"), name)

    def test_missing_snapshot_names_the_download(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(SpeakerUnavailable) as ctx:
            KokoroSpeaker(Path(tmp))
        self.assertIn(f"hf download {KOKORO_ID} --revision {KOKORO_REVISION}", str(ctx.exception))

    def test_missing_voice_file_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            snap = Path(tmp) / ("models--" + KOKORO_ID.replace("/", "--")) / "snapshots" / KOKORO_REVISION
            (snap / "voices").mkdir(parents=True)
            (snap / "config.json").write_text("{}")
            (snap / "kokoro-v1_0.pth").write_bytes(b"x")
            with self.assertRaisesRegex(SpeakerUnavailable, "bm_lewis.pt"):
                KokoroSpeaker(Path(tmp), "bm_lewis")


if __name__ == "__main__":
    unittest.main()
