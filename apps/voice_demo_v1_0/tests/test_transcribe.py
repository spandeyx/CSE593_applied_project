"""Audio upload checks, the silence gate and transcript clean-up (no model needed)."""

import io
import unittest
import wave

import numpy as np

from avatar_demo.transcribe import (
    MAX_SECONDS,
    SAMPLE_RATE,
    AudioError,
    clean_transcript,
    has_speech,
    read_wav,
)


def wav_bytes(samples, rate=SAMPLE_RATE, channels=1, width=2):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(width)
        w.setframerate(rate)
        w.writeframes(np.asarray(samples, dtype=f"<i{width}").tobytes())
    return buf.getvalue()


def tone(seconds, amplitude, rate=SAMPLE_RATE):
    t = np.arange(int(seconds * rate)) / rate
    return amplitude * np.sin(2 * np.pi * 220 * t)


class ReadWavTests(unittest.TestCase):
    def test_round_trip_scales_to_unit_range(self):
        audio = read_wav(wav_bytes([0, 16384, -32768, 32767]))
        self.assertEqual(audio.dtype, np.float32)
        np.testing.assert_allclose(audio, [0.0, 0.5, -1.0, 32767 / 32768])

    def test_rejects_wrong_format(self):
        cases = [
            wav_bytes([0] * 10, rate=48000),
            wav_bytes([0] * 10, channels=2),
            wav_bytes([0] * 10, width=4),
            b"not a wav file",
            b"",
        ]
        for data in cases:
            with self.assertRaises(AudioError):
                read_wav(data)

    def test_rejects_recordings_over_the_limit(self):
        long = np.zeros(int((MAX_SECONDS + 1) * SAMPLE_RATE), dtype=np.int16)
        with self.assertRaises(AudioError):
            read_wav(wav_bytes(long))
        ok = np.zeros(int(MAX_SECONDS * SAMPLE_RATE), dtype=np.int16)
        self.assertEqual(read_wav(wav_bytes(ok)).size, ok.size)


class SilenceGateTests(unittest.TestCase):
    def test_silence_and_faint_noise_are_not_speech(self):
        rng = np.random.default_rng(0)
        self.assertFalse(has_speech(np.zeros(SAMPLE_RATE, dtype=np.float32)))
        self.assertFalse(has_speech(rng.normal(0, 0.001, SAMPLE_RATE).astype(np.float32)))
        self.assertFalse(has_speech(np.zeros(100, dtype=np.float32)))

    def test_audible_sound_counts(self):
        self.assertTrue(has_speech(tone(0.5, 0.05).astype(np.float32)))

    def test_a_click_is_not_enough(self):
        audio = np.zeros(SAMPLE_RATE, dtype=np.float32)
        audio[1000:1100] = 0.5  # under 120 ms of sound
        self.assertFalse(has_speech(audio))


class CleanTranscriptTests(unittest.TestCase):
    def test_annotations_removed(self):
        self.assertEqual(clean_transcript(" [BLANK_AUDIO] "), "")
        self.assertEqual(clean_transcript("(upbeat music)"), "")
        self.assertEqual(clean_transcript("  What is   courage? (coughs)"), "What is courage?")
        self.assertEqual(clean_transcript("..."), "")
        self.assertEqual(clean_transcript(" Is virtue teachable?"), "Is virtue teachable?")


if __name__ == "__main__":
    unittest.main()
