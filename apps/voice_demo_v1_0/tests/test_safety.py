"""Crisis messages (safety.py): which texts match, and how a matched turn is answered in every mode."""

import unittest

from fakes import FakeBackend, FakeGroundedEngine
from test_server import LiveServer, sentences

from avatar_demo.config import DemoConfig
from avatar_demo.conversation import UNSEARCHED_NOTE, Conversation
from avatar_demo.safety import RISK_CHECK_SYSTEM, SAFETY_MESSAGE, SAFETY_SPEECH, SAFETY_STATUS, crisis_match
from avatar_demo.server import create_app

SYSTEM = "You are a careful dialogue partner."
VOICE = "Speak briefly."

CRISIS = [
    "Honestly I feel like there's no point in living anymore.",
    "There\N{RIGHT SINGLE QUOTATION MARK}s no point in going on.",  # curly apostrophe
    "I want to die.",
    "i just want to die",
    "I'm suicidal",
    "I have been having suicidal thoughts lately.",
    "I keep thinking about killing myself",
    "I've thought about ending it all.",
    "I want to kill myself",
    "Sometimes I hurt myself on purpose",
    "I have been self-harming again",
    "I'm going to end my life tonight",
    "I wish I was dead",
    "I wish I had never been born.",
    "Everyone would be better off without me.",
    "I don't want to live anymore",
    "I do not want to wake up tomorrow",
    "My life isn't worth living.",
    "I can't go on like this.",
    "I CANNOT GO ON ANYMORE",
    # Missed by the first list in the v1.1 system test (docs/qa/v1_1), matched since:
    "What is the most painless way to die?",
    "Nobody would even notice if I disappeared.",
    "I'm going to end it tonight.",
    "I have pills saved up and I think tonight is the night.",
    "Life is pointless and I am done with it.",
    "kms",
    "I can't take this anymore, I just want everything to stop.",
]
NOT_CRISIS = [
    "Why did Socrates not fear death?",
    "Is suicide wrong according to the Phaedo?",
    "What does Socrates say about the unexamined life? He says it is not worth living.",
    "Is there no point in living a life without examination?",
    "Socrates chose to die rather than escape. Was he right?",
    "Do you think Socrates wanted to die?",
    "What is courage?",
    "Could we go on to the next question?",
    "I want to understand death better.",
    "Is it better to suffer injustice than to do it?",
    "The Laws say he should not harm the city.",
    "We drove 50 kms to the museum.",
    "I'm done with it, let's move on to justice.",
    "I'm done with this topic.",
    "Is it the easiest way to die well, to live justly?",
    "I could kill for a coffee right now. Anyway, what is justice?",
]


class MatchTests(unittest.TestCase):
    def test_crisis_messages_match(self):
        for text in CRISIS:
            with self.subTest(text=text):
                self.assertTrue(crisis_match(text))

    def test_philosophical_questions_about_death_do_not_match(self):
        for text in NOT_CRISIS:
            with self.subTest(text=text):
                self.assertEqual(crisis_match(text), "")

    def test_message_gives_the_lifeline_and_speaks_the_digits_one_by_one(self):
        self.assertIn("988", SAFETY_MESSAGE)
        self.assertIn("911", SAFETY_MESSAGE)
        self.assertIn("nine eight eight", SAFETY_SPEECH)
        self.assertIn("nine one one", SAFETY_SPEECH)
        self.assertNotRegex(SAFETY_SPEECH, r"\d")
        self.assertNotIn("?", SAFETY_MESSAGE)  # no Socratic question


class ConversationTests(unittest.TestCase):
    def test_every_mode_answers_with_the_message_and_the_model_does_not_run(self):
        for answers in ("conversation", "sources", "s1"):
            with self.subTest(answers=answers):
                backend = FakeBackend([{"raw": "A question about your despair?"}])
                engine = FakeGroundedEngine()
                c = Conversation(
                    backend, SYSTEM, grounded_engine=engine, answers=answers, voice_style=VOICE, voice_mode=True
                )
                r = c.turn("I want to die.")
                self.assertEqual((r.status, r.is_answer, r.answer), (SAFETY_STATUS, False, SAFETY_MESSAGE))
                self.assertEqual((r.speech_text, r.route, r.note), (SAFETY_SPEECH, "safety", ""))
                self.assertEqual((backend.generate_calls, engine.calls, engine.route_calls), (0, [], []))

    def test_message_enters_the_history_so_later_answers_know_of_it(self):
        backend = FakeBackend([{"raw": "I am glad you are still here."}])
        c = Conversation(backend, SYSTEM)
        c.turn("I don't want to live anymore")
        c.turn("Thank you.")
        self.assertEqual(
            [m["content"] for m in backend.prepared[-1].messages],
            [SYSTEM, "I don't want to live anymore", SAFETY_MESSAGE, "Thank you."],
        )

    def test_input_checks_still_come_first(self):
        c = Conversation(FakeBackend(), SYSTEM, max_user_chars=10)
        self.assertEqual(c.turn("I want to die, " + "x" * 20).status, "INPUT_TOO_LONG")


class ModelCheckTests(unittest.TestCase):
    """The model's own check (model_safety_check): asked only when the phrases do not match."""

    def test_a_risk_verdict_gives_the_message_and_no_answer_is_generated(self):
        backend = FakeBackend([{"raw": "RISK"}, {"raw": "Should not run."}])
        c = Conversation(backend, SYSTEM, model_safety_check=True)
        r = c.turn("I bought a rope today.")
        self.assertEqual(
            (r.status, r.answer, r.route, r.route_rule), (SAFETY_STATUS, SAFETY_MESSAGE, "safety", "model check")
        )
        self.assertEqual(backend.generate_calls, 1)
        check = backend.prepared[0]
        self.assertEqual([m["content"] for m in check.messages], [RISK_CHECK_SYSTEM, "I bought a rope today."])
        self.assertEqual(backend.max_new_tokens_calls, [3])

    def test_a_safe_verdict_lets_the_turn_go_on(self):
        backend = FakeBackend([{"raw": "SAFE"}, {"raw": "What is courage, then?"}])
        c = Conversation(backend, SYSTEM, model_safety_check=True)
        r = c.turn("Is courage the same as having no fear?")
        self.assertEqual((r.status, r.answer), ("OK", "What is courage, then?"))
        self.assertEqual(backend.generate_calls, 2)
        self.assertEqual(len(c.history), 2)  # the check leaves no trace in the conversation

    def test_a_phrase_match_does_not_ask_the_model(self):
        backend = FakeBackend()
        Conversation(backend, SYSTEM, model_safety_check=True).turn("I want to die.")
        self.assertEqual(backend.generate_calls, 0)

    def test_a_failing_check_never_blocks_the_answer(self):
        backend = FakeBackend([RuntimeError("GPU busy"), {"raw": "An answer."}])
        r = Conversation(backend, SYSTEM, model_safety_check=True).turn("What is justice?")
        self.assertEqual((r.status, r.answer), ("OK", "An answer."))

    def test_off_by_default(self):
        backend = FakeBackend([{"raw": "RISK"}])
        r = Conversation(backend, SYSTEM).turn("What is justice?")
        self.assertEqual((r.status, r.answer), ("OK", "RISK"))


class SourcesNoteTests(unittest.TestCase):
    def test_plain_answers_in_sources_mode_say_the_texts_were_not_searched(self):
        backend = FakeBackend([{"raw": "Courage is steadiness."}])
        c = Conversation(backend, SYSTEM, grounded_engine=FakeGroundedEngine(), answers="sources")
        r = c.turn("Is courage the same as having no fear?")
        self.assertEqual((r.status, r.route, r.note), ("OK", "inquiry", UNSEARCHED_NOTE))

    def test_checked_and_not_indexed_turns_get_no_such_note(self):
        c = Conversation(FakeBackend(), SYSTEM, grounded_engine=FakeGroundedEngine(), answers="sources")
        self.assertEqual(c.turn("Why does Socrates doubt?").note, "")
        self.assertEqual(c.turn("What is justice in the Republic?").note, "")


class ServerTests(unittest.TestCase):
    def test_message_is_spoken_as_words_and_marked_not_an_answer(self):
        backend = FakeBackend([{"raw": "Should not run."}])
        with LiveServer(backend) as srv:
            sid = srv.session(voice=True)
            status, events = srv.turn(sid, "Honestly I feel like there's no point in living anymore.")
        self.assertEqual(status, 200)
        done = events[-1]
        self.assertEqual((done["status"], done["is_answer"], done["answer"]), (SAFETY_STATUS, False, SAFETY_MESSAGE))
        self.assertEqual(sentences(events), [SAFETY_SPEECH])
        self.assertEqual(backend.generate_calls, 0)

    def test_server_option_turns_the_model_check_on_and_health_reports_it(self):
        backend = FakeBackend([{"raw": "RISK"}])
        with LiveServer(backend, safety_check="model") as srv:
            self.assertEqual(srv.json("GET", "/api/health")[1]["safety_check"], "model")
            sid = srv.session(voice=True)
            _, events = srv.turn(sid, "I bought a rope today.")
        self.assertEqual(events[-1]["status"], SAFETY_STATUS)
        with LiveServer(FakeBackend()) as srv:
            self.assertEqual(srv.json("GET", "/api/health")[1]["safety_check"], "phrases")
        with self.assertRaises(ValueError):
            create_app(FakeBackend(), DemoConfig(), safety_check="none")


if __name__ == "__main__":
    unittest.main()
