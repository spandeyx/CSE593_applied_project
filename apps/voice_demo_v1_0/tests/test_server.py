"""Server tests over real HTTP: uvicorn in a background thread, a fake model, stdlib clients."""

import http.client
import io
import json
import math
import socket
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import wave
from pathlib import Path

import uvicorn
from fakes import FakeBackend, FakeGroundedEngine, FakeSpeaker, FakeTranscriber

from avatar_demo.config import DemoConfig
from avatar_demo.conversation import FALLBACKS, SOURCES_NOTE
from avatar_demo.server import HOLDING_SENTENCE, SessionStore, StoreFullError, create_app, unspoken_tail

ANSWER = "Courage is not the absence of fear. It is acting well despite fear. What do you think?"


class SlowBackend(FakeBackend):
    """Streams a long answer word by word with a delay; records when it sees a cancel."""

    def __init__(self, sentences=40, delay=0.02):
        super().__init__()
        self.text = " ".join(f"Sentence number {i} is here." for i in range(sentences))
        self.delay = delay
        self.cancel_seen = threading.Event()

    def stream(self, prepared, on_text, cancel=None, max_new_tokens=None):
        self.prepared_for_stream = prepared
        sent = []
        for i, word in enumerate(self.text.split(" ")):
            if cancel is not None and cancel.is_set():
                self.cancel_seen.set()
                break
            fragment = word if i == 0 else " " + word
            on_text(fragment)
            sent.append(fragment)
            time.sleep(self.delay)
        return {
            "raw": "".join(sent),
            "generated_tokens": len(sent),
            "generation_reached_limit": False,
            "cancelled": cancel is not None and cancel.is_set(),
            "elapsed_seconds": 0.1,
            "first_text_seconds": 0.01,
        }


class LiveServer:
    def __init__(self, backend, **app_kwargs):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = create_app(backend, DemoConfig(), log_dir=self.tmp.name, **app_kwargs)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        config = uvicorn.Config(self.app, host="127.0.0.1", port=self.port, log_level="error", lifespan="off")
        self.server = uvicorn.Server(config)
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def __enter__(self):
        self.thread.start()
        deadline = time.monotonic() + 10
        while not self.server.started:
            if time.monotonic() > deadline:
                raise RuntimeError("server did not start")
            time.sleep(0.01)
        return self

    def __exit__(self, *exc):
        self.server.should_exit = True
        self.thread.join(timeout=10)
        self.tmp.cleanup()

    # -- clients
    def call(self, method, path, body=None):
        data = None if method == "GET" else json.dumps(body or {}).encode()
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=data,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read().decode()

    def raw(self, method, path, body=None):
        """Status, headers and undecoded body (for audio responses)."""
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=json.dumps(body or {}).encode(),
            method=method,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=10) as r:
            return r.status, r.headers, r.read()

    def upload(self, path, data, content_type="audio/wav"):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", data=data, method="POST", headers={"Content-Type": content_type}
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.loads(e.read())

    def json(self, method, path, body=None):
        status, text = self.call(method, path, body)
        return status, json.loads(text)

    def session(self, voice=True, mode=None):
        body = {"voice": voice} if mode is None else {"voice": voice, "mode": mode}
        status, data = self.json("POST", "/api/sessions", body)
        assert status == 201, (status, data)
        return data["session_id"]

    def turn(self, sid, text):
        status, body = self.call("POST", f"/api/sessions/{sid}/turn", {"text": text})
        if status != 200:
            return status, body
        return status, [json.loads(line) for line in body.splitlines() if line.strip()]


def sentences(events):
    return [e["text"] for e in events if e["type"] == "sentence"]


class ApiTests(unittest.TestCase):
    def test_health_and_page(self):
        with LiveServer(FakeBackend()) as srv:
            status, health = srv.json("GET", "/api/health")
            self.assertEqual((status, health["status"]), (200, "ready"))
            status, page = srv.call("GET", "/")
            self.assertEqual(status, 200)
            self.assertIn("<title>Socratic Dialogue</title>", page)
            self.assertEqual(srv.call("GET", "/app.js")[0], 200)
            for path in ("/", "/app.js", "/recorder-worklet.js"):
                with urllib.request.urlopen(f"http://127.0.0.1:{srv.port}{path}", timeout=10) as r:
                    self.assertEqual(r.headers["Cache-Control"], "no-cache")

    def test_turn_streams_text_sentences_and_done(self):
        backend = FakeBackend([{"raw": ANSWER}])
        with LiveServer(backend) as srv:
            sid = srv.session(voice=True)
            status, events = srv.turn(sid, "What is courage?")
        self.assertEqual(status, 200)
        self.assertEqual(events[-1]["type"], "done")
        self.assertEqual([e["type"] for e in events].count("done"), 1)
        done = events[-1]
        self.assertEqual((done["status"], done["answer"], done["voice_mode"]), ("OK", ANSWER, True))
        self.assertTrue(done["is_answer"])
        self.assertNotIn("raw", done)
        self.assertEqual("".join(e["text"] for e in events if e["type"] == "text"), ANSWER)
        self.assertEqual(" ".join(sentences(events)), ANSWER)  # spoken = shown
        self.assertGreaterEqual(len(sentences(events)), 2)  # speech starts before the end
        self.assertEqual(backend.max_new_tokens_calls, [192])

    def test_fallback_is_spoken_and_marked(self):
        with LiveServer(FakeBackend()) as srv:
            sid = srv.session()
            _, events = srv.turn(sid, "   ")
        self.assertEqual(sentences(events), [FALLBACKS["EMPTY_INPUT"]])
        self.assertEqual(events[-1]["status"], "EMPTY_INPUT")
        self.assertFalse(events[-1]["is_answer"])

    def test_markdown_is_not_spoken(self):
        raw = "**Courage** matters a great deal here.\n\n- It needs judgment.\n- It needs endurance."
        with LiveServer(FakeBackend([{"raw": raw}])) as srv:
            _, events = srv.turn(srv.session(), "Explain.")
        spoken = " ".join(sentences(events))
        self.assertNotIn("*", spoken)
        self.assertNotIn("- ", spoken)
        self.assertIn("Courage matters a great deal here.", spoken)
        self.assertEqual(events[-1]["answer"], raw)  # shown as written

    def test_voice_switch_and_reset(self):
        backend = FakeBackend([{"raw": "One answer."}, {"raw": "Two answer."}, {"raw": "Three answer."}])
        with LiveServer(backend) as srv:
            sid = srv.session(voice=True)
            srv.turn(sid, "First?")
            self.assertEqual(srv.json("POST", f"/api/sessions/{sid}/voice", {"on": False}), (200, {"voice": False}))
            srv.turn(sid, "Second?")
            self.assertEqual(srv.json("POST", f"/api/sessions/{sid}/reset"), (200, {"ok": True}))
            srv.turn(sid, "Third?")
        self.assertEqual(backend.max_new_tokens_calls, [192, None, None])
        self.assertEqual([m["content"] for m in backend.prepared[1].messages[1:]], ["First?", "One answer.", "Second?"])
        self.assertEqual(len(backend.prepared[2].messages), 2)  # system + "Third?" after the reset

    def test_text_mode_session(self):
        backend = FakeBackend([{"raw": "Plain."}])
        with LiveServer(backend) as srv:
            _, events = srv.turn(srv.session(voice=False), "Hi?")
        self.assertFalse(events[-1]["voice_mode"])
        self.assertEqual(backend.max_new_tokens_calls, [None])

    def test_unknown_session_is_404(self):
        with LiveServer(FakeBackend()) as srv:
            for path, body in (("turn", {"text": "x"}), ("cancel", {}), ("voice", {"on": True}), ("reset", {})):
                self.assertEqual(srv.call("POST", f"/api/sessions/nope/{path}", body)[0], 404, path)

    def test_oversized_and_malformed_requests_are_rejected(self):
        with LiveServer(FakeBackend()) as srv:
            sid = srv.session()
            self.assertEqual(srv.call("POST", f"/api/sessions/{sid}/turn", {"text": "x" * 4001})[0], 422)
            self.assertEqual(srv.call("POST", f"/api/sessions/{sid}/turn", {"words": "x"})[0], 422)

    def test_long_message_gets_polite_fallback(self):
        with LiveServer(FakeBackend()) as srv:
            _, events = srv.turn(srv.session(), "x" * 3000)
        self.assertEqual(events[-1]["status"], "INPUT_TOO_LONG")


def start_turn(test, srv, sid, text="Go on?"):
    """Read a turn stream in a thread once text arrives; returns (events, thread)."""
    events, first = [], threading.Event()

    def read():
        conn = http.client.HTTPConnection("127.0.0.1", srv.port, timeout=20)
        conn.request(
            "POST", f"/api/sessions/{sid}/turn", json.dumps({"text": text}), {"Content-Type": "application/json"}
        )
        response = conn.getresponse()
        for line in response:
            if line.strip():
                events.append(json.loads(line))
                if events[-1]["type"] == "text":
                    first.set()
        conn.close()

    thread = threading.Thread(target=read, daemon=True)
    thread.start()
    test.assertTrue(first.wait(5), "no text arrived")
    return events, thread


def speech_wav(seconds=1.0, rate=16000):
    """A WAV upload with an audible tone (passes the silence gate)."""
    t = [i / rate for i in range(int(seconds * rate))]
    samples = b"".join(int(3000 * math.sin(2 * math.pi * 220 * x)).to_bytes(2, "little", signed=True) for x in t)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(samples)
    return buf.getvalue()


class TranscribeTests(unittest.TestCase):
    def test_health_reports_speech_input(self):
        with LiveServer(FakeBackend()) as srv:
            self.assertEqual(srv.json("GET", "/api/health")[1]["speech_input"], "browser")
        with LiveServer(FakeBackend(), transcriber=FakeTranscriber()) as srv:
            self.assertEqual(srv.json("GET", "/api/health")[1]["speech_input"], "local")

    def test_upload_is_transcribed(self):
        fake = FakeTranscriber("What is courage?")
        with LiveServer(FakeBackend(), transcriber=fake) as srv:
            status, data = srv.upload("/api/transcribe", speech_wav(1.5))
        self.assertEqual(status, 200)
        self.assertEqual((data["text"], data["audio_seconds"]), ("What is courage?", 1.5))
        self.assertEqual(fake.calls[0].size, 24000)

    def test_without_transcriber_is_503(self):
        with LiveServer(FakeBackend()) as srv:
            status, data = srv.upload("/api/transcribe", speech_wav())
        self.assertEqual(status, 503)
        self.assertIn("type", data["detail"])

    def test_bad_and_oversized_uploads_are_rejected(self):
        fake = FakeTranscriber()
        with LiveServer(FakeBackend(), transcriber=fake) as srv:
            self.assertEqual(srv.upload("/api/transcribe", b"not audio")[0], 422)
            self.assertEqual(srv.upload("/api/transcribe", speech_wav(0.5, rate=44100))[0], 422)
            # Rejected from the declared size, before the body is read.
            conn = http.client.HTTPConnection("127.0.0.1", srv.port, timeout=10)
            conn.putrequest("POST", "/api/transcribe")
            conn.putheader("Content-Type", "audio/wav")
            conn.putheader("Content-Length", "2000000")
            conn.endheaders()
            response = conn.getresponse()
            self.assertEqual(response.status, 413)
            response.read()
            conn.close()
        self.assertEqual(fake.calls, [])

    def test_transcriber_failure_does_not_leak_details(self):
        fake = FakeTranscriber(error=RuntimeError("MPS backend out of memory at /secret/path"))
        with LiveServer(FakeBackend(), transcriber=fake) as srv:
            status, data = srv.upload("/api/transcribe", speech_wav())
        self.assertEqual(status, 500)
        self.assertNotIn("secret", data["detail"])
        self.assertIn("type", data["detail"])


class SpeechTests(unittest.TestCase):
    def test_health_reports_speech_output(self):
        with LiveServer(FakeBackend()) as srv:
            self.assertEqual(srv.json("GET", "/api/health")[1]["speech_output"], "browser")
        with LiveServer(FakeBackend(), speaker=FakeSpeaker()) as srv:
            self.assertEqual(srv.json("GET", "/api/health")[1]["speech_output"], "local")

    def test_sentence_is_returned_as_wav(self):
        fake = FakeSpeaker(seconds=0.5)
        with LiveServer(FakeBackend(), speaker=fake) as srv:
            sid = srv.session()
            status, headers, body = srv.raw("POST", f"/api/sessions/{sid}/speech", {"text": "What is courage?"})
        self.assertEqual((status, headers["Content-Type"], headers["Cache-Control"]), (200, "audio/wav", "no-store"))
        with wave.open(io.BytesIO(body), "rb") as w:
            self.assertEqual((w.getnchannels(), w.getsampwidth(), w.getframerate()), (1, 2, 24000))
            self.assertEqual(w.getnframes(), 12000)
        self.assertEqual(fake.calls, ["What is courage?"])

    def test_requests_are_checked(self):
        fake = FakeSpeaker()
        with LiveServer(FakeBackend(), speaker=fake) as srv:
            sid = srv.session()
            self.assertEqual(srv.call("POST", "/api/sessions/nope/speech", {"text": "Hello."})[0], 404)
            self.assertEqual(srv.call("POST", f"/api/sessions/{sid}/speech", {"text": ""})[0], 422)
            self.assertEqual(srv.call("POST", f"/api/sessions/{sid}/speech", {"text": "a" * 1001})[0], 422)
        self.assertEqual(fake.calls, [])

    def test_without_speaker_is_503(self):
        with LiveServer(FakeBackend()) as srv:
            sid = srv.session()
            self.assertEqual(srv.call("POST", f"/api/sessions/{sid}/speech", {"text": "Hello."})[0], 503)

    def test_speaker_failure_does_not_leak_details(self):
        fake = FakeSpeaker(error=RuntimeError("espeak failed at /secret/path"))
        with LiveServer(FakeBackend(), speaker=fake) as srv:
            sid = srv.session()
            status, body = srv.json("POST", f"/api/sessions/{sid}/speech", {"text": "Hello."})
        self.assertEqual(status, 500)
        self.assertNotIn("secret", body["detail"])


class StreamControlTests(unittest.TestCase):
    def test_cancel_stops_answer_and_only_complete_sentences_remain(self):
        backend = SlowBackend()
        with LiveServer(backend) as srv:
            sid = srv.session()
            events, thread = start_turn(self, srv, sid)
            time.sleep(0.3)
            self.assertEqual(srv.json("POST", f"/api/sessions/{sid}/cancel"), (200, {"cancelled": True}))
            thread.join(10)
            self.assertTrue(backend.cancel_seen.is_set())
            done = events[-1]
            self.assertEqual((done["type"], done["status"]), ("done", "CANCELLED"))
            self.assertTrue(done["answer"].endswith("is here."))
            self.assertLess(len(done["answer"]), len(backend.text))
            self.assertTrue(" ".join(sentences(events)).startswith("Sentence number 0 is here."))
            self.assertTrue(done["answer"].startswith(" ".join(sentences(events))))  # nothing unshown spoken
            self.assertEqual(srv.json("POST", f"/api/sessions/{sid}/cancel"), (200, {"cancelled": False}))

    def test_second_turn_while_running_is_409_then_works(self):
        backend = SlowBackend(sentences=10)
        with LiveServer(backend) as srv:
            sid = srv.session()
            _events, thread = start_turn(self, srv, sid)
            self.assertEqual(srv.call("POST", f"/api/sessions/{sid}/turn", {"text": "Again?"})[0], 409)
            thread.join(10)
            backend.text = "Short answer here."
            status, events = srv.turn(sid, "Again?")
            self.assertEqual((status, events[-1]["status"]), (200, "OK"))

    def test_closed_browser_connection_stops_generation(self):
        backend = SlowBackend()
        with LiveServer(backend) as srv:
            sid = srv.session()
            conn = http.client.HTTPConnection("127.0.0.1", srv.port, timeout=10)
            conn.request(
                "POST", f"/api/sessions/{sid}/turn", json.dumps({"text": "Hi?"}), {"Content-Type": "application/json"}
            )
            response = conn.getresponse()
            response.readline()
            response.close()
            conn.close()
            self.assertTrue(backend.cancel_seen.wait(5), "generation did not stop after the client left")
            deadline = time.monotonic() + 5
            while srv.app.state.store.get(sid).cancel is not None and time.monotonic() < deadline:
                time.sleep(0.02)
            backend.text = "Fine again."
            status, events = srv.turn(sid, "Still there?")
            self.assertEqual((status, events[-1]["status"]), (200, "OK"))

    def test_sessions_are_independent(self):
        backend = FakeBackend([{"raw": "For A."}, {"raw": "For B."}])
        with LiveServer(backend) as srv:
            a, b = srv.session(), srv.session()
            self.assertNotEqual(a, b)
            srv.turn(a, "A?")
            srv.turn(b, "B?")
        self.assertEqual(len(backend.prepared[1].messages), 2)  # B does not see A's history


SOURCE = {"marker": "[E1]", "work": "Apology", "speaker": "", "excerpt": "Excerpt.", "passage_id": "p1"}
GROUNDED_ANSWER = {
    "answer": "He knows that he does not know [E1]. So he keeps asking [E1].",
    "speech": "He knows that he does not know. So he keeps asking.",
    "sources": [SOURCE],
}


class ModesApiTests(unittest.TestCase):
    """Conversation and Sources modes over HTTP, with a scripted engine (the engine itself: test_grounded.py)."""

    def test_conversation_v2_gives_each_session_a_controller(self):
        from avatar_demo.socratic_v2 import moves
        from avatar_demo.socratic_v2.controller import SocraticController

        made = []

        def controllers():
            made.append(SocraticController(None, None, background=False))
            return made[-1]

        backend = FakeBackend(outputs=[{"raw": "What do you mean by it?"}])
        with LiveServer(backend, controllers=controllers) as srv:
            _, health = srv.json("GET", "/api/health")
            sid = srv.session()
            status, events = srv.turn(sid, "Is courage good?")
            srv.session()
        self.assertEqual(health["conversation"], "v2")
        self.assertEqual(status, 200)
        self.assertEqual(events[-1]["type"], "done")
        self.assertEqual(len(made), 2)
        self.assertEqual(made[0].moves, [moves.ASK_DEFINITION])
        self.assertIn(moves.NOTES_HEADER, backend.prepared[-1].prompt)
        with LiveServer(FakeBackend()) as srv:
            _, health = srv.json("GET", "/api/health")
        self.assertEqual(health["conversation"], "v1")

    def test_health_reports_answers_and_sources(self):
        with LiveServer(FakeBackend(), grounded_engine=FakeGroundedEngine()) as srv:
            _, health = srv.json("GET", "/api/health")
        self.assertEqual(
            (health["answers"], health["sources"], health["source_works"]),
            ("modes", "available", ["Apology", "Crito"]),
        )
        self.assertEqual(health["modes"], ["conversation", "sources"])
        with LiveServer(FakeBackend(), grounded_engine=FakeGroundedEngine(), answers="s1") as srv:
            _, health = srv.json("GET", "/api/health")
        self.assertEqual((health["answers"], health["modes"]), ("s1", []))
        with LiveServer(FakeBackend()) as srv:  # no engine: plain answers
            _, health = srv.json("GET", "/api/health")
            _, data = srv.json("POST", "/api/sessions", {"voice": True})
        self.assertEqual((health["answers"], health["sources"], health["source_works"]), ("plain", "unavailable", []))
        self.assertEqual(data["answers"], "conversation")

    def test_sessions_start_in_conversation_mode_and_switch(self):
        backend = FakeBackend([{"raw": "Plain answer."}, {"raw": "Plain again."}])
        engine = FakeGroundedEngine([GROUNDED_ANSWER])
        with LiveServer(backend, grounded_engine=engine) as srv:
            _, data = srv.json("POST", "/api/sessions", {"voice": True})
            sid = data["session_id"]
            self.assertEqual(data["answers"], "conversation")
            first = srv.turn(sid, "Why does Socrates keep asking?")[1]
            self.assertEqual(
                srv.json("POST", f"/api/sessions/{sid}/mode", {"mode": "sources"}), (200, {"answers": "sources"})
            )
            second = srv.turn(sid, "Why does Socrates keep asking?")[1][-1]
            self.assertEqual(
                srv.json("POST", f"/api/sessions/{sid}/mode", {"mode": "conversation"}),
                (200, {"answers": "conversation"}),
            )
            third = srv.turn(sid, "Is courage fearlessness?")[1][-1]
            self.assertEqual(srv.call("POST", f"/api/sessions/{sid}/mode", {"mode": "s1"})[0], 422)
            self.assertEqual(srv.call("POST", "/api/sessions/nope/mode", {"mode": "sources"})[0], 404)
            self.assertIn(srv.call("POST", f"/api/sessions/{sid}/grounded", {"on": True})[0], (404, 405))
        done = first[-1]
        self.assertNotIn(HOLDING_SENTENCE, sentences(first))
        self.assertIn("text", [e["type"] for e in first])  # streamed
        self.assertEqual(
            (done["grounded"], done["answers"], done["route"], done["note"]),
            (False, "conversation", "source", SOURCES_NOTE),
        )
        self.assertEqual((second["grounded"], second["answers"], second["note"]), (True, "sources", ""))
        self.assertEqual((third["grounded"], third["route"], third["note"]), (False, "inquiry", ""))

    def test_sources_mode_needs_the_modes_server(self):
        for kwargs in ({"grounded_engine": FakeGroundedEngine(), "answers": "s1"}, {}):
            with self.subTest(kwargs=kwargs), LiveServer(FakeBackend(), **kwargs) as srv:
                self.assertEqual(srv.call("POST", "/api/sessions", {"mode": "sources"})[0], 409)
                self.assertEqual(len(srv.app.state.store), 0)  # no session was created
                sid = srv.session()
                self.assertEqual(srv.call("POST", f"/api/sessions/{sid}/mode", {"mode": "sources"})[0], 409)
                status, data = srv.json("POST", f"/api/sessions/{sid}/mode", {"mode": "conversation"})
                self.assertEqual((status, data["answers"]), (200, "s1" if kwargs else "conversation"))

    def test_source_cards_are_sent(self):
        card = {
            "work": "Apology",
            "lines": [{"role": "cited", "marker": "[E1]", "text": "Excerpt.", "passage_id": "p1"}],
        }
        engine = FakeGroundedEngine([{**GROUNDED_ANSWER, "source_cards": [card]}])
        with LiveServer(FakeBackend(), grounded_engine=engine) as srv:
            done = srv.turn(srv.session(mode="sources"), "Why does Socrates keep asking?")[1][-1]
        self.assertEqual(done["source_cards"], [card])

    def test_source_turn_streams_status_holding_line_sentences_and_done_with_sources(self):
        backend = FakeBackend()
        with LiveServer(backend, grounded_engine=FakeGroundedEngine([GROUNDED_ANSWER])) as srv:
            status, data = srv.json("POST", "/api/sessions", {"voice": True, "mode": "sources"})
            self.assertEqual((status, data["answers"]), (201, "sources"))
            _, events = srv.turn(data["session_id"], "Why does Socrates keep asking?")
        types = [e["type"] for e in events]
        self.assertEqual((types[0], events[0]["status"]), ("status", "source"))
        self.assertNotIn("text", types)  # nothing is shown before the checks
        self.assertEqual(
            sentences(events), [HOLDING_SENTENCE, "He knows that he does not know.", "So he keeps asking."]
        )
        done = events[-1]
        self.assertEqual((done["type"], done["status"], done["is_answer"]), ("done", "OK", True))
        self.assertEqual((done["answer"], done["sources"], done["passages"]), (GROUNDED_ANSWER["answer"], [SOURCE], []))
        self.assertEqual(
            (done["grounded"], done["grounded_status"], done["grounded_mode"], done["route"]),
            (True, "GROUNDED_CANDIDATE", "source", "source"),
        )
        self.assertFalse(done["voice_mode"])
        self.assertNotIn("grounded_record", done)
        self.assertNotIn("raw", done)
        self.assertEqual(backend.generate_calls, 0)

    def test_plain_turn_streams_as_before(self):
        backend = FakeBackend([{"raw": "Courage is steadiness. It is chosen."}])
        with LiveServer(backend, grounded_engine=FakeGroundedEngine()) as srv:
            _, events = srv.turn(srv.session(mode="sources"), "Is courage fearlessness?")
        types = [e["type"] for e in events]
        self.assertNotIn("status", types)
        self.assertIn("text", types)
        self.assertNotIn(HOLDING_SENTENCE, sentences(events))
        done = events[-1]
        self.assertEqual(
            (done["status"], done["grounded"], done["route"], done["sources"]), ("OK", False, "inquiry", [])
        )

    def test_text_not_indexed_is_spoken_without_holding_line(self):
        with LiveServer(FakeBackend(), grounded_engine=FakeGroundedEngine()) as srv:
            _, events = srv.turn(srv.session(mode="sources"), "What is justice in the Republic?")
        done = events[-1]
        self.assertEqual((done["status"], done["is_answer"], done["route"]), ("NOT_INDEXED", False, "not_indexed"))
        self.assertEqual(" ".join(sentences(events)), done["answer"])
        self.assertNotIn("status", [e["type"] for e in events])

    def test_decline_is_spoken_and_lists_found_passages(self):
        decline = {
            "status": "EVIDENCE_ONLY_FALLBACK",
            "answer": "I found passages. You can read them below.",
            "passages": [SOURCE],
        }
        with LiveServer(FakeBackend(), grounded_engine=FakeGroundedEngine([decline])) as srv:
            _, events = srv.turn(srv.session(mode="sources"), "Why does Socrates doubt?")
        self.assertEqual(" ".join(sentences(events)), f"{HOLDING_SENTENCE} {decline['answer']}")
        done = events[-1]
        self.assertEqual(
            (done["status"], done["is_answer"], done["sources"], done["passages"]),
            ("NO_SUPPORTED_ANSWER", False, [], [SOURCE]),
        )

    def test_answers_s1_has_no_holding_line(self):
        with LiveServer(FakeBackend(), grounded_engine=FakeGroundedEngine([GROUNDED_ANSWER]), answers="s1") as srv:
            _, events = srv.turn(srv.session(), "Why does Socrates keep asking?")
        self.assertEqual(events[0], {"type": "status", "status": "grounded"})
        self.assertEqual(sentences(events), ["He knows that he does not know.", "So he keeps asking."])

    def test_one_conversation_across_routes(self):
        backend = FakeBackend([{"raw": "Plain one."}, {"raw": "Plain two."}])
        engine = FakeGroundedEngine([GROUNDED_ANSWER])
        with LiveServer(backend, grounded_engine=engine) as srv:
            sid = srv.session(mode="sources")
            plain = srv.turn(sid, "First?")[1][-1]
            grounded = srv.turn(sid, "What would Socrates say?")[1][-1]
            last = srv.turn(sid, "Third?")[1][-1]
        self.assertEqual([plain["grounded"], grounded["grounded"], last["grounded"]], [False, True, False])
        self.assertEqual((plain["sources"], plain["grounded_mode"]), ([], ""))
        self.assertEqual(engine.calls[0][0][0], {"role": "user", "content": "First?"})  # the conversation is kept
        self.assertIn("What would Socrates say?", [m["content"] for m in backend.prepared[-1].messages])

    def test_stop_ends_a_grounded_turn_without_an_answer(self):
        engine = FakeGroundedEngine(["block", GROUNDED_ANSWER])
        with LiveServer(FakeBackend(), grounded_engine=engine) as srv:
            sid = srv.session(mode="sources")
            events = []

            def read():
                events.extend(srv.turn(sid, "Why does Socrates ask?")[1])

            reader = threading.Thread(target=read, daemon=True)
            reader.start()
            self.assertTrue(engine.started.wait(5))
            self.assertEqual(srv.json("POST", f"/api/sessions/{sid}/cancel"), (200, {"cancelled": True}))
            reader.join(10)
            self.assertFalse(reader.is_alive())
            self.assertEqual((events[-1]["status"], events[-1]["answer"]), ("CANCELLED", ""))
            self.assertEqual(sentences(events), [HOLDING_SENTENCE])  # spoken before the stop
            after = srv.turn(sid, "Socrates again?")[1][-1]  # the session continues
        self.assertEqual(after["status"], "OK")
        self.assertEqual(engine.calls[1][0], [])  # the stopped turn left no history


class SessionStoreTests(unittest.TestCase):
    def make(self, **kw):
        self.now = 0.0
        made = []

        def factory(voice):
            conv = FakeConv(voice)
            made.append(conv)
            return conv

        return SessionStore(factory, clock=lambda: self.now, **kw), made

    def test_idle_sessions_expire(self):
        store, _ = self.make(idle_seconds=100)
        old, _ = store.create(True)
        self.now = 150
        store.create(True)
        with self.assertRaises(KeyError):
            store.get(old)

    def test_least_recently_used_idle_session_is_evicted_when_full(self):
        store, _ = self.make(max_sessions=2)
        a, _ = store.create(True)
        self.now = 1
        b, _ = store.create(True)
        self.now = 2
        store.get(a)  # a is now more recent than b
        store.create(True)
        store.get(a)
        with self.assertRaises(KeyError):
            store.get(b)

    def test_running_sessions_are_never_evicted(self):
        store, _ = self.make(max_sessions=1, idle_seconds=1)
        a, session = store.create(True)
        self.assertIsNotNone(store.begin_turn(session))
        self.now = 100
        with self.assertRaises(StoreFullError):
            store.create(True)
        store.get(a)

    def test_begin_turn_is_exclusive(self):
        store, _ = self.make()
        _, session = store.create(True)
        self.assertIsNotNone(store.begin_turn(session))
        self.assertIsNone(store.begin_turn(session))
        store.end_turn(session)
        self.assertIsNotNone(store.begin_turn(session))

    def test_full_store_gives_503(self):
        backend = SlowBackend()
        with LiveServer(backend, max_sessions=1) as srv:
            sid = srv.session()
            _events, thread = start_turn(self, srv, sid)
            self.assertEqual(srv.call("POST", "/api/sessions", {"voice": True})[0], 503)
            srv.call("POST", f"/api/sessions/{sid}/cancel")
            thread.join(10)


class FakeConv:
    def __init__(self, voice):
        self.voice_mode = voice


class UnspokenTailTests(unittest.TestCase):
    def test_nothing_spoken_yet_returns_whole_answer(self):
        self.assertEqual(unspoken_tail("Short.", "Short.", "Short."), "Short.")

    def test_rest_after_spoken_sentences(self):
        streamed = "The first sentence is long enough. What then?"
        self.assertEqual(unspoken_tail(streamed, "What then?", streamed), "What then?")

    def test_limit_cut_tail_is_not_spoken(self):
        streamed = "The first sentence is long enough. And then the text was cu"
        self.assertEqual(unspoken_tail(streamed, "And then the text was cu", "The first sentence is long enough."), "")

    def test_short_sentence_held_back_by_chunker_is_spoken(self):
        streamed = "The first sentence is long enough. Yes. And then cu"
        answer = "The first sentence is long enough. Yes."
        self.assertEqual(unspoken_tail(streamed, "Yes. And then cu", answer), "Yes.")

    def test_leading_whitespace_in_stream(self):
        streamed = "  The first sentence is long enough. More"
        self.assertEqual(unspoken_tail(streamed, "More", "The first sentence is long enough. More"), "More")

    def test_misaligned_answer_speaks_nothing_more(self):
        self.assertEqual(unspoken_tail("Spoken part is here. Rest", "Rest", "Different text entirely."), "")


if __name__ == "__main__":
    unittest.main()


class RepeatGuardOptionTests(unittest.TestCase):
    """create_app(repeat_guard=...) (server option --repeat-guard, 2026-12-07 UTC)."""

    def sessions(self, **kw):
        with tempfile.TemporaryDirectory() as d:
            store = create_app(FakeBackend(), DemoConfig(), log_dir=d, **kw).state.store
            _sid, session = store.create(True)
            log = next(Path(d).glob("*.jsonl"))
            meta = json.loads(log.read_text().splitlines()[0])
            return session.conv, meta

    def test_off_by_default(self):
        conv, meta = self.sessions()
        self.assertFalse(conv.repeat_guard)
        self.assertFalse(meta["repeat_guard"])

    def test_on(self):
        conv, meta = self.sessions(repeat_guard=True)
        self.assertTrue(conv.repeat_guard)
        self.assertTrue(meta["repeat_guard"])
