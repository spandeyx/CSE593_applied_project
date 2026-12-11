# ruff: noqa: RUF001  - IPA phoneme symbols on purpose
"""The talking head's server side: mouth-shape timings (visemes.py) and the timed speech endpoint."""

import base64
import io
import tempfile
import unittest
import wave
from pathlib import Path

from fakes import FakeBackend, FakeSpeaker
from test_server import LiveServer

from avatar_demo.visemes import MAX_SHAPE_MS, Timing, add_word, phonemes_to_visemes

OCULUS = {"sil", "PP", "FF", "TH", "DD", "kk", "CH", "SS", "nn", "RR", "aa", "E", "I", "O", "U"}


class VisemeTests(unittest.TestCase):
    def test_words_from_kokoro_map_to_oculus_shapes(self):
        # Phonemes as Kokoro (misaki) printed them for "Socrates asked Chaerephon about the oracle".
        cases = {
            "sˈɑkɹətˌiz": ["SS", "aa", "kk", "RR", "E", "DD", "I", "SS"],
            "ˈæskt": ["aa", "SS", "kk", "DD"],
            "kˈɛɹɛfən": ["kk", "E", "RR", "E", "FF", "E", "nn"],
            "əbˈWt": ["E", "PP", "aa", "U", "DD"],  # W = "aʊ": open, then rounded
            "ði": ["TH", "I"],
            "ˈɔɹəkᵊl": ["O", "RR", "E", "kk", "E", "nn"],
            "spˈɑɹTə": ["SS", "PP", "aa", "RR", "DD", "E"],  # misaki's flap T (missing before v1.1, N8)
            "dɪˈɑTɪmə": ["DD", "I", "aa", "DD", "I", "PP", "E"],
        }
        for phonemes, shapes in cases.items():
            with self.subTest(phonemes=phonemes):
                got = [v for v, _ in phonemes_to_visemes(phonemes)]
                self.assertEqual(got, shapes)
                self.assertTrue(set(got) <= OCULUS)

    def test_punctuation_and_stress_marks_give_no_shape(self):
        self.assertEqual(phonemes_to_visemes("."), [])
        self.assertEqual(phonemes_to_visemes("ˈˌ"), [])

    def test_a_word_shares_its_span_among_its_shapes_in_order(self):
        timing = Timing()
        add_word(timing, "the", "ði", 2.263, 2.413)
        self.assertEqual(timing.words, ["the"])
        self.assertAlmostEqual(timing.wtimes[0], 2263.0)
        self.assertAlmostEqual(timing.wdurations[0], 150.0)
        self.assertEqual(timing.visemes, ["TH", "I"])
        self.assertAlmostEqual(timing.vtimes[0], 2263.0)
        self.assertAlmostEqual(timing.vtimes[1], 2313.0)  # consonant 1 part, vowel 2 parts of 150 ms
        self.assertAlmostEqual(sum(timing.vdurations), 150.0)

    def test_long_held_vowels_are_capped_and_punctuation_is_skipped(self):
        timing = Timing()
        add_word(timing, "Oh", "O", 0.0, 2.0)
        add_word(timing, ".", ".", 2.0, 2.2)
        self.assertEqual(timing.words, ["Oh"])
        self.assertTrue(all(d <= MAX_SHAPE_MS for d in timing.vdurations))


class TimedSpeaker(FakeSpeaker):
    def synthesize_timed(self, text):
        timing = Timing()
        add_word(timing, "Hello", "həlˈO", 0.05, 0.4)
        return self.synthesize(text), timing


class EndpointTests(unittest.TestCase):
    def test_timed_speech_returns_the_same_audio_with_timings(self):
        speaker = TimedSpeaker(seconds=0.5)
        with LiveServer(FakeBackend(), speaker=speaker) as srv:
            sid = srv.session()
            status, _headers, plain = srv.raw("POST", f"/api/sessions/{sid}/speech", {"text": "Hello."})
            status2, body = srv.json("POST", f"/api/sessions/{sid}/speech/timed", {"text": "Hello."})
        self.assertEqual((status, status2), (200, 200))
        wav = base64.b64decode(body["wav_base64"])
        self.assertEqual(wav, plain)
        with wave.open(io.BytesIO(wav)) as w:
            self.assertEqual((w.getframerate(), w.getnchannels()), (24000, 1))
        self.assertEqual(body["seconds"], 0.5)
        self.assertEqual(body["words"], ["Hello"])
        self.assertEqual(body["visemes"], ["E", "nn", "O", "U"])  # h keeps the previous shape; O = "oʊ"
        self.assertEqual(len(body["visemes"]), len(body["vtimes"]))
        self.assertEqual(len(body["visemes"]), len(body["vdurations"]))

    def test_a_voice_without_timings_still_answers_with_empty_tracks(self):
        with LiveServer(FakeBackend(), speaker=FakeSpeaker()) as srv:
            sid = srv.session()
            status, body = srv.json("POST", f"/api/sessions/{sid}/speech/timed", {"text": "Hello."})
        self.assertEqual(status, 200)
        self.assertEqual((body["words"], body["visemes"]), ([], []))
        self.assertTrue(body["wav_base64"])

    def test_timed_speech_has_the_same_checks_as_speech(self):
        with LiveServer(FakeBackend(), speaker=TimedSpeaker()) as srv:
            sid = srv.session()
            self.assertEqual(srv.call("POST", "/api/sessions/nope/speech/timed", {"text": "Hi."})[0], 404)
            self.assertEqual(srv.call("POST", f"/api/sessions/{sid}/speech/timed", {"text": ""})[0], 422)
            self.assertEqual(srv.call("POST", f"/api/sessions/{sid}/speech/timed", {"text": "a" * 1001})[0], 422)
        with LiveServer(FakeBackend()) as srv:
            sid = srv.session()
            self.assertEqual(srv.call("POST", f"/api/sessions/{sid}/speech/timed", {"text": "Hi."})[0], 503)
        with LiveServer(FakeBackend(), speaker=TimedSpeaker(error=RuntimeError("secret detail"))) as srv:
            sid = srv.session()
            status, body = srv.json("POST", f"/api/sessions/{sid}/speech/timed", {"text": "Hi."})
        self.assertEqual(status, 500)
        self.assertNotIn("secret", str(body))


class HealthTests(unittest.TestCase):
    def test_face_is_offered_only_with_the_model_file_and_the_local_voice(self):
        with tempfile.TemporaryDirectory() as tmp:
            web = Path(tmp)
            (web / "avatars").mkdir()
            with LiveServer(FakeBackend(), speaker=FakeSpeaker(), web_dir=web, face="avatars/socrates.glb") as srv:
                self.assertIsNone(srv.json("GET", "/api/health")[1]["face"])  # file missing
            (web / "avatars" / "socrates.glb").write_bytes(b"glTF")
            with LiveServer(FakeBackend(), speaker=FakeSpeaker(), web_dir=web, face="avatars/socrates.glb") as srv:
                self.assertEqual(srv.json("GET", "/api/health")[1]["face"], "avatars/socrates.glb")
            with LiveServer(FakeBackend(), web_dir=web, face="avatars/socrates.glb") as srv:
                self.assertIsNone(srv.json("GET", "/api/health")[1]["face"])  # no local voice, no lip sync
            with LiveServer(FakeBackend(), speaker=FakeSpeaker(), web_dir=web) as srv:
                self.assertIsNone(srv.json("GET", "/api/health")[1]["face"])  # --face off


if __name__ == "__main__":
    unittest.main()
