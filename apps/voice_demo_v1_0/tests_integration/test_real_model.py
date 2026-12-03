"""Real-model integration tests (loads Qwen3-4B on the local GPU; about 1 minute).

Run from apps/voice_demo_v1_0:
    VOICE_DEMO_REAL_MODEL=1 ../../.venv-demo/bin/python -m unittest discover -s tests_integration
Skipped unless VOICE_DEMO_REAL_MODEL=1.
"""

import os
import tempfile
import threading
import unittest
from pathlib import Path

from avatar_demo.config import DemoConfig, load_system_prompt

ENABLED = os.environ.get("VOICE_DEMO_REAL_MODEL") == "1"


@unittest.skipUnless(ENABLED, "set VOICE_DEMO_REAL_MODEL=1 to run real-model tests")
class RealModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from avatar_demo.backend import LocalHFBackend

        cls.cfg = DemoConfig()
        cls.backend = LocalHFBackend(cls.cfg)
        cls.system = load_system_prompt(cls.cfg.repo_root)

    def prepare(self, user, history=()):
        return self.backend.prepare(self.system, list(history), user)

    def test_prompt_structure_matches_research_template_call(self):
        history = [{"role": "user", "content": "Hi."}, {"role": "assistant", "content": "Hello."}]
        p = self.prepare("What is courage?", history)
        self.assertTrue(p.prompt.startswith("<|im_start|>system\n" + self.system + "<|im_end|>\n"))
        self.assertTrue(p.prompt.endswith("<|im_start|>user\nWhat is courage?<|im_end|>\n<|im_start|>assistant\n"))
        self.assertIn("<|im_start|>assistant\nHello.<|im_end|>\n", p.prompt)
        self.assertNotIn("<think>", p.prompt)
        tok = self.backend.tokenizer
        self.assertEqual(p.input_ids, tok(p.prompt, add_special_tokens=False)["input_ids"])
        self.assertEqual(p.input_ids[-3:], tok("<|im_start|>assistant\n", add_special_tokens=False)["input_ids"])

    def test_short_answer_ends_with_eos_not_limit(self):
        r = self.backend.generate(self.prepare("Reply with exactly one word: yes."), max_new_tokens=16)
        self.assertTrue(r["raw"])
        self.assertLess(r["generated_tokens"], 16)
        self.assertFalse(r["generation_reached_limit"])

    def test_limit_flag_when_budget_exhausted(self):
        r = self.backend.generate(self.prepare("Explain courage in detail."), max_new_tokens=8)
        self.assertEqual(r["generated_tokens"], 8)
        self.assertTrue(r["generation_reached_limit"])

    def test_stream_equals_generate(self):
        p = self.prepare("In two sentences, what is courage?")
        plain = self.backend.generate(p, max_new_tokens=80)
        fragments = []
        streamed = self.backend.stream(p, fragments.append, max_new_tokens=80)
        self.assertEqual(streamed["raw"], plain["raw"])
        self.assertEqual("".join(fragments).strip(), streamed["raw"])
        self.assertEqual(streamed["generated_tokens"], plain["generated_tokens"])
        self.assertFalse(streamed["cancelled"])
        self.assertIsNotNone(streamed["first_text_seconds"])
        self.assertLess(streamed["first_text_seconds"], streamed["elapsed_seconds"])

    def test_cancel_stops_generation_early(self):
        cancel = threading.Event()
        seen = []

        def on_text(fragment):
            seen.append(fragment)
            if len(seen) == 3:
                cancel.set()

        r = self.backend.stream(
            self.prepare("Explain courage in detail, with many examples."), on_text, cancel=cancel, max_new_tokens=300
        )
        self.assertTrue(r["cancelled"])
        self.assertFalse(r["generation_reached_limit"])
        self.assertLess(r["generated_tokens"], 20)

    def test_consumer_error_propagates_and_backend_recovers(self):
        def broken(_fragment):
            raise ConnectionError("client gone")

        with self.assertRaises(ConnectionError):
            self.backend.stream(self.prepare("Explain courage in detail."), broken, max_new_tokens=200)
        r = self.backend.generate(self.prepare("Reply with exactly one word: yes."), max_new_tokens=16)
        self.assertTrue(r["raw"])

    def test_voice_mode_turn(self):
        from avatar_demo.config import load_voice_reminder, load_voice_style
        from avatar_demo.conversation import compose_system
        from avatar_demo.runtime import new_session

        question = "I think justice just means following the law. Is that right?"
        with tempfile.TemporaryDirectory() as d:
            conv = new_session(self.backend, self.cfg, Path(d), label="it_voice")
            conv.set_voice_mode(True)
            r = conv.turn(question)
        expected = self.backend.prepare(
            compose_system(self.system, load_voice_style()), [], question + "\n\n" + load_voice_reminder()
        )
        self.assertEqual(r.status, "OK")
        self.assertEqual(r.prompt_sha256, expected.prompt_sha256)
        self.assertTrue(expected.prompt.startswith("<|im_start|>system\n" + self.system + "\n\n"))
        self.assertLessEqual(len(r.answer.split()), 100)
        self.assertNotIn("Spoken reply", r.answer)
        self.assertEqual(conv.history[0], {"role": "user", "content": question})

    def test_server_turn_over_http(self):
        import json
        import socket
        import time
        import urllib.request

        import uvicorn

        from avatar_demo.server import create_app
        from avatar_demo.speech import clean_for_speech

        with tempfile.TemporaryDirectory() as d:
            app = create_app(self.backend, self.cfg, log_dir=Path(d))
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error", lifespan="off"))
            thread = threading.Thread(target=server.run, daemon=True)
            thread.start()
            while not server.started:
                time.sleep(0.01)
            try:

                def post(path, body):
                    request = urllib.request.Request(
                        f"http://127.0.0.1:{port}{path}",
                        data=json.dumps(body).encode(),
                        method="POST",
                        headers={"Content-Type": "application/json"},
                    )
                    with urllib.request.urlopen(request, timeout=120) as r:
                        return r.read().decode()

                sid = json.loads(post("/api/sessions", {"voice": True}))["session_id"]
                lines = post(f"/api/sessions/{sid}/turn", {"text": "Is courage the same as having no fear?"})
            finally:
                server.should_exit = True
                thread.join(timeout=10)
        events = [json.loads(line) for line in lines.splitlines() if line.strip()]
        done = events[-1]
        self.assertEqual((done["type"], done["status"], done["voice_mode"]), ("done", "OK", True))
        spoken = " ".join(e["text"] for e in events if e["type"] == "sentence")
        self.assertEqual(spoken, clean_for_speech(done["answer"]))
        self.assertEqual("".join(e["text"] for e in events if e["type"] == "text").strip(), done["answer"])


if __name__ == "__main__":
    unittest.main()
