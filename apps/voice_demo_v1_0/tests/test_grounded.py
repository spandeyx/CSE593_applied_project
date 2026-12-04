"""Plato's texts (grounded mode): the frozen S1 system behind the demo's model.

Most tests use the frozen code and the real retrieval index from the repository with a scripted
model. Tests that need the pinned model snapshot (its config and tokenizer files, not the weights)
are skipped when it is not in the Hugging Face cache.
"""

import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from fakes import FakeBackend

from avatar_demo import grounded
from avatar_demo.backend import InputBudgetError, build_prompt
from avatar_demo.config import DemoConfig
from avatar_demo.grounded import (
    FROZEN_AMBIGUOUS,
    FROZEN_NO_EVIDENCE,
    FROZEN_WITH_PASSAGES,
    FrozenProtocolBackend,
    GroundedCancelled,
    GroundedEngine,
    GroundedUnavailable,
    decline_messages,
    group_passages,
    load_frozen_modules,
    not_indexed_message,
    passage_view,
    present,
)

CFG = DemoConfig()
core, runtime, v11 = load_frozen_modules(CFG.repo_root)
SNAPSHOT = CFG.hf_cache / core.SPEC["snapshot_rel"]
HAS_SNAPSHOT = (SNAPSHOT / "config.json").is_file() and (SNAPSHOT / "tokenizer_config.json").is_file()
APOLOGY = "In the Apology, why does Socrates say he is wiser than others?"
PLAIN = "Is courage the same as having no fear?"
WORKS = ("Apology", "Crito", "Meno")


def hit(n, speaker=None):
    status = "EXPLICIT_PASSAGE_LABEL" if speaker else "UNVERIFIED_OR_MULTIPLE"
    return {
        "work": "Apology",
        "passage_id": f"plato_apology__p{n:05d}",
        "excerpt": f"Excerpt {n}.",
        "speaker": {"status": status, "label": speaker},
        "source_id": "plato_apology",
    }


def record(status, answer, mode="source", citations=(), found=()):
    return {
        "status": status,
        "mode": mode,
        "answer_text": answer,
        "citations": list(citations),
        "retrieved_evidence_not_claim_certified": list(found),
    }


class PresentationTests(unittest.TestCase):
    declines = decline_messages(WORKS, v11.INQUIRY_FALLBACK)

    def test_answer_keeps_markers_on_screen_and_drops_them_in_speech(self):
        cited = [dict(hit(1, "Socrates"), marker="[E1]"), dict(hit(2), marker="[E2]")]
        g = present(record("GROUNDED_CANDIDATE", "He knows he does not know [E1]. **So** he asks [E2]."), [], core, {})
        self.assertTrue(g.is_answer)
        self.assertEqual(g.answer, "He knows he does not know [E1]. **So** he asks [E2].")
        self.assertEqual(g.speech, "He knows he does not know. So he asks.")
        g = present(record("GROUNDED_CANDIDATE", "A [E1] [E2].", citations=cited), [], core, {})
        self.assertEqual([s["marker"] for s in g.sources], ["[E1]", "[E2]"])
        self.assertEqual([s["speaker"] for s in g.sources], ["Socrates", ""])  # only a labelled speaker is named
        self.assertEqual(g.sources[0]["excerpt"], "Excerpt 1.")
        self.assertEqual(g.sources[0]["passage_id"], "plato_apology__p00001")
        self.assertEqual(g.passages, [])

    def test_cut_excerpts_are_flagged_and_left_exact(self):
        by_id = {"plato_apology__p00001": {"text": "0123456789"}}
        for start, end, cuts in ((0, 10, (False, False)), (2, 10, (True, False)), (0, 7, (False, True))):
            view = passage_view(dict(hit(1), start_char=start, end_char=end, excerpt="x"), by_id)
            self.assertEqual((view["cut_start"], view["cut_end"], view["excerpt"]), (*cuts, "x"))
        self.assertEqual(passage_view(hit(1))["cut_start"], False)  # no index: nothing claimed

    def test_partial_answer_states_the_limit_in_words(self):
        g = present(record("PARTIAL_GROUNDED", "LIMITED EVIDENCE: Only part is supported [E1]."), [], core, {})
        self.assertTrue(g.is_answer)
        self.assertEqual(g.answer, "The available evidence is limited. Only part is supported [E1].")
        self.assertEqual(g.speech, "The available evidence is limited. Only part is supported.")

    def test_declines_use_plainer_words_and_show_found_passages(self):
        found = [hit(3), hit(4)]
        g = present(record("EVIDENCE_ONLY_FALLBACK", FROZEN_WITH_PASSAGES, found=found), [], core, self.declines)
        self.assertFalse(g.is_answer)
        self.assertIn("You can read the passages below.", g.answer)
        self.assertEqual(g.speech, g.answer)
        self.assertEqual([p["passage_id"] for p in g.passages], ["plato_apology__p00003", "plato_apology__p00004"])
        self.assertNotIn("marker", g.passages[0])
        g = present(record("EVIDENCE_ONLY_FALLBACK", FROZEN_NO_EVIDENCE), [], core, self.declines)
        self.assertIn("The dialogues I can search are Apology, Crito and Meno.", g.answer)
        g = present(record("EVIDENCE_ONLY_FALLBACK", v11.INQUIRY_FALLBACK, mode="inquiry"), [], core, self.declines)
        self.assertEqual(g.answer, "I could not give an answer that passed my checks. Could you rephrase the question?")
        g = present(record("EVIDENCE_ONLY_FALLBACK", FROZEN_AMBIGUOUS), [], core, self.declines)
        self.assertEqual(g.answer, FROZEN_AMBIGUOUS)  # already plain

    def test_unknown_decline_text_is_shown_unchanged_and_unknown_status_refused(self):
        g = present(record("EVIDENCE_ONLY_FALLBACK", "Some other message."), [], core, self.declines)
        self.assertEqual(g.answer, "Some other message.")
        with self.assertRaises(ValueError):
            present(record("REJECTED", "x"), [], core, self.declines)

    def test_not_indexed_message(self):
        self.assertEqual(
            not_indexed_message(("Republic",), WORKS),
            "The dialogues I can search are Apology, Crito and Meno. The Republic is not among them, so I cannot "
            "answer from that text. You could ask about one of these dialogues instead.",
        )
        self.assertIn(
            "The Phaedo and Xenophon's writings are not among them, so I cannot answer from those texts.",
            not_indexed_message(("Phaedo", "Xenophon"), WORKS),
        )
        self.assertIn("Xenophon's writings are not among", not_indexed_message(("Xenophon",), WORKS))

    def test_mapped_messages_are_the_frozen_texts(self):
        frozen_core = Path(core.__file__).read_text()  # each message is one string literal there
        for text in (FROZEN_WITH_PASSAGES, FROZEN_NO_EVIDENCE, FROZEN_AMBIGUOUS):
            self.assertIn(f"'{text}'", frozen_core)


def view(n, marker=None, text=None, work="Meno", source="src"):
    v = {
        "work": work,
        "passage_id": f"{source}__p{n:05d}",
        "excerpt": text or f"SOCRATES: Line {n}?",
        "cut_start": False,
        "cut_end": False,
        "speaker": "",
    }
    if marker:
        v["marker"] = marker
    return v


INDEX = {f"src__p{n:05d}": {"passage_id": f"src__p{n:05d}", "text": f"SOCRATES: Line {n}?"} for n in range(1, 60)}


class GroupingTests(unittest.TestCase):
    """Cited passages shown in their exchange (presentation only)."""

    def roles(self, card):
        return [(ln["passage_id"][-2:], ln["role"], ln.get("marker", "")) for ln in card["lines"]]

    def test_nearby_passages_share_a_card_in_dialogue_order_with_context(self):
        cards = group_passages([view(9, "[E2]"), view(6, "[E1]"), view(30, "[E3]")], INDEX, "cited")
        self.assertEqual(len(cards), 2)
        self.assertEqual(
            self.roles(cards[0]),
            [
                ("05", "context", ""),
                ("06", "cited", "[E1]"),
                ("07", "context", ""),
                ("08", "context", ""),
                ("09", "cited", "[E2]"),
            ],
        )
        self.assertEqual(self.roles(cards[1]), [("29", "context", ""), ("30", "cited", "[E3]")])
        self.assertEqual(cards[0]["lines"][1]["text"], "SOCRATES: Line 6?")  # the excerpt itself, unchanged

    def test_far_apart_passages_and_long_first_passages(self):
        long = "SOCRATES: " + "word " * 40
        cards = group_passages([view(10, "[E1]", long), view(15, "[E2]", long)], INDEX, "cited")
        self.assertEqual([self.roles(c) for c in cards], [[("10", "cited", "[E1]")], [("15", "cited", "[E2]")]])

    def test_cards_stay_short(self):
        cards = group_passages([view(n, f"[E{i}]") for i, n in enumerate(range(10, 40, 3), 1)], INDEX, "cited")
        self.assertGreater(len(cards), 1)
        for card in cards:  # at most GROUP_MAX_LINES passages, plus one before a short first passage
            self.assertLessEqual(len(card["lines"]), grounded.GROUP_MAX_LINES + 1)
        self.assertEqual(sum(ln["role"] == "cited" for c in cards for ln in c["lines"]), 10)

    def test_no_line_is_shown_twice(self):
        # p10..p23 fill a card; p24 starts the next one, whose context line p23 is already shown above.
        cards = group_passages([view(n, f"[E{i}]") for i, n in enumerate((10, 13, 17, 21, 23, 24), 1)], INDEX, "cited")
        self.assertEqual(len(cards), 2)
        self.assertEqual(self.roles(cards[1]), [("24", "cited", "[E6]")])
        ids = [ln["passage_id"] for c in cards for ln in c["lines"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_found_passages_and_unknown_ids(self):
        cards = group_passages([view(20), {**view(3), "passage_id": "no-number"}], INDEX, "found")
        self.assertEqual(self.roles(cards[0]), [("19", "context", ""), ("20", "found", "")])
        self.assertEqual(
            cards[1]["lines"],
            [
                {
                    "role": "found",
                    "passage_id": "no-number",
                    "text": "SOCRATES: Line 3?",
                    "cut_start": False,
                    "cut_end": False,
                }
            ],
        )
        self.assertEqual(group_passages([view(20)], None, "found")[0]["lines"][0]["role"], "found")

    def test_long_context_is_shortened(self):
        index = dict(INDEX)
        index["src__p00004"] = {
            "passage_id": "src__p00004",
            "text": "SOCRATES: " + " ".join(f"w{i}" for i in range(300)),
        }
        line = group_passages([view(5, "[E1]")], index, "cited")[0]["lines"][0]
        self.assertEqual((line["role"], line["cut_start"], line["cut_end"]), ("context", True, False))
        self.assertTrue(line["text"].endswith("w299"))
        self.assertLessEqual(len(line["text"]), grounded.CONTEXT_CHARS)

    def test_present_builds_cards_for_answers_and_declines(self):
        declines = decline_messages(WORKS, v11.INQUIRY_FALLBACK)
        g = present(
            record("GROUNDED_CANDIDATE", "Yes [E1].", citations=[{**hit(1), "marker": "[E1]"}]), [], core, declines
        )
        self.assertEqual([ln["role"] for c in g.source_cards for ln in c["lines"]], ["cited"])
        g = present(record("EVIDENCE_ONLY_FALLBACK", FROZEN_WITH_PASSAGES, found=[hit(3)]), [], core, declines)
        self.assertEqual([ln["role"] for c in g.source_cards for ln in c["lines"]], ["found"])


class FrozenProtocolBackendTests(unittest.TestCase):
    def test_prepare_returns_the_research_record_and_maps_budget_errors(self):
        backend = FakeBackend()
        adapter = FrozenProtocolBackend(backend, core, 384)
        prepared = adapter.prepare("System.", [], "Payload words here.")
        p = backend.prepared[-1]
        self.assertEqual(
            {k: prepared[k] for k in ("prompt", "input_tokens", "dropped_oldest_pairs", "prompt_sha256")},
            {
                "prompt": p.prompt,
                "input_tokens": p.input_tokens,
                "dropped_oldest_pairs": 0,
                "prompt_sha256": p.prompt_sha256,
            },
        )
        small = FrozenProtocolBackend(FakeBackend(max_input_tokens=3), core, 384)
        with self.assertRaises(core.InputBudgetError):
            small.prepare("System.", [], "Payload words here.")

    def test_generate_uses_the_frozen_budget_and_limit_flag(self):
        for words, limited in ((383, False), (384, True)):
            backend = FakeBackend([{"raw": " ".join(["word"] * words)}])
            adapter = FrozenProtocolBackend(backend, core, 384)
            out = adapter.generate(adapter.prepare("System.", [], "Q."))
            self.assertEqual(set(out), {"raw", "generated_tokens", "generation_reached_limit", "elapsed_seconds"})
            self.assertEqual((out["generated_tokens"], out["generation_reached_limit"]), (words, limited))
            self.assertEqual(backend.max_new_tokens_calls, [384])

    def test_cancel_stops_before_and_during_generation(self):
        cancel = threading.Event()
        adapter = FrozenProtocolBackend(FakeBackend([{"raw": "a b c d", "cancel_after_words": 2}]), core, 384, cancel)
        prepared = adapter.prepare("System.", [], "Q.")
        with self.assertRaises(GroundedCancelled):
            adapter.generate(prepared)
        with self.assertRaises(GroundedCancelled):
            adapter.prepare("System.", [], "Q.")


class LoadingTests(unittest.TestCase):
    def test_changed_policy_file_is_refused(self):
        with mock.patch.object(grounded, "POLICY_V1_1_SHA256", "0" * 64), self.assertRaises(GroundedUnavailable):
            load_frozen_modules(CFG.repo_root)

    def test_missing_runtime_is_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(GroundedUnavailable):
            load_frozen_modules(Path(tmp))

    def test_settings_must_match_s1(self):
        for change in ({"max_input_tokens": 2048}, {"model_revision": "a" * 40}):
            with self.subTest(change=change), self.assertRaises(GroundedUnavailable):
                GroundedEngine(FakeBackend(), CFG.with_overrides(**change))


@unittest.skipUnless(HAS_SNAPSHOT, "pinned model snapshot not in the Hugging Face cache")
class RealContextTests(unittest.TestCase):
    """The frozen S1 code and real retrieval index, with a scripted model."""

    @classmethod
    def setUpClass(cls):
        cls.engine = GroundedEngine(FakeBackend(), CFG, policy="exact")
        cls.corrected = GroundedEngine(FakeBackend(), CFG)  # Sources mode's default

    def run_engine(self, outputs, question, history=(), engine=None, mode="auto"):
        engine = engine or self.engine
        engine.backend = FakeBackend([{"raw": o} for o in outputs])
        return engine.turn(list(history), question, mode=mode), engine.backend

    def test_policy_is_checked_and_recorded(self):
        with self.assertRaises(ValueError):
            GroundedEngine(FakeBackend(), CFG, policy="lenient")
        self.assertEqual(self.engine.info["checks"], "frozen")
        self.assertIn("corrected", self.corrected.info["checks"])

    def test_corrected_policy_equals_the_frozen_one_when_nothing_is_corrected(self):
        draft = "Socrates says he is wiser only because he knows that he does not know [E1]."
        records = []
        for engine in (self.engine, self.corrected):
            g, _ = self.run_engine([draft], APOLOGY, engine=engine)
            r = {**g.record, "retrieval_diagnostics": {**g.record["retrieval_diagnostics"], "elapsed_seconds": 0}}
            for a in r["attempts"]:
                a["validation"] = {k: v for k, v in a["validation"].items() if k != "demo_corrections"}
            records.append((r, g.history))
        self.assertEqual(records[0], records[1])

    def test_corrected_policy_accepts_a_quote_across_a_line_break(self):
        retrieved = self.engine.ctx.retrieve(APOLOGY, [])
        first = core.prepare_evidence(retrieved, self.engine.ctx.by_id, core.SPEC)[0][0]["excerpt"]
        at = first.index("\n", 60)
        words = first[:at].split()[-5:] + first[at:].split()[:5]
        quote = " ".join(words).strip('"\u201c\u201d\u2018\u2019')
        self.assertNotIn(quote, first)  # differs from the excerpt only by the line break
        draft = f'The passage reads "{quote}" [E1].'
        exact, _ = self.run_engine([draft, draft], APOLOGY)
        fixed, _ = self.run_engine([draft], APOLOGY, engine=self.corrected)
        self.assertEqual(exact.status, "EVIDENCE_ONLY_FALLBACK")
        self.assertIn("NONEXACT_OR_UNCITED_QUOTE", exact.record["attempts"][0]["validation"]["risks"])
        self.assertEqual((fixed.status, fixed.answer), ("GROUNDED_CANDIDATE", draft))
        self.assertEqual(fixed.record["attempts"][0]["validation"]["demo_corrections"], ["NONEXACT_OR_UNCITED_QUOTE"])

    def test_route(self):
        apology = [{"role": "user", "content": APOLOGY}, {"role": "assistant", "content": "He knows."}]
        nicias = [{"role": "user", "content": "What did Nicias say courage is?"}, {"role": "assistant", "content": "x"}]
        cases = [
            (PLAIN, [], "inquiry"),
            ("How should I apologize to a friend?", [], "inquiry"),
            (APOLOGY, [], "source"),
            ("Why did he say that?", apology, "source"),  # S1's carry-over
            ("What did Nicias say courage is?", [], "source"),
            ("Why did Callicles disagree?", [], "source"),
            ("And what did he mean?", nicias, "source"),
            ("What is justice in the Republic?", [], "not_indexed"),
            ("What happens in the Ion?", [], "not_indexed"),
            ("What does Xenophon say about the trial?", [], "not_indexed"),
            ("Compare Xenophon's Apology with Plato's.", [], "not_indexed"),
            ("Compare the Meno and the Republic on virtue.", [], "source"),  # an indexed work is named
            ("Is a republic the best government?", [], "source"),  # S1's rule matches the word; not a title
        ]
        for question, history, kind in cases:
            with self.subTest(question=question):
                self.assertEqual(self.corrected.route(history, question).kind, kind)
        self.assertEqual(self.corrected.route([], "Tell me about the Phaedo.").not_indexed, ("Phaedo",))

    def test_meno_exchange_is_one_card(self):
        meno = "plato_meno_jowett_gutenberg_1643__p{:05d}"
        views = [
            grounded.passage_view(
                {
                    **self.engine.ctx.by_id[meno.format(n)],
                    "excerpt": self.engine.ctx.by_id[meno.format(n)]["text"],
                    "speaker": {},
                    "marker": m,
                },
                self.engine.ctx.by_id,
            )
            for n, m in ((208, "[E2]"), (212, "[E3]"), (216, "[E4]"), (209, "[E7]"))
        ]
        cards = group_passages(views, self.engine.ctx.by_id, "cited")
        self.assertEqual(len(cards), 1)
        lines = cards[0]["lines"]
        self.assertEqual(lines[0]["text"], "SOCRATES: Tell me, boy, do you know that a figure like this is a square?")
        self.assertEqual([ln.get("marker") for ln in lines if ln["role"] == "cited"], ["[E2]", "[E7]", "[E3]", "[E4]"])
        self.assertEqual(len(lines), 10)

    def test_speaker_question_runs_as_a_source_question(self):
        g, _ = self.run_engine(
            ["Nicias says courage is a kind of wisdom [E1]."],
            "What did Nicias say?",
            engine=self.corrected,
            mode="source",
        )
        self.assertEqual(g.mode, "source")
        self.assertIn("Laches", {p["work"] for p in g.record["primary_evidence"]})

    def test_engine_lists_the_indexed_works(self):
        self.assertEqual(
            self.engine.works,
            ("Apology", "Charmides", "Crito", "Euthyphro", "Gorgias", "Laches", "Lysis", "Meno", "Protagoras"),
        )
        self.assertEqual(self.engine.info["passages"], 3566)

    def test_turn_record_is_exactly_the_frozen_handle(self):
        draft = "Socrates says he is wiser only because he knows that he does not know [E1]."
        g, _ = self.run_engine([draft], APOLOGY)
        direct = FrozenProtocolBackend(FakeBackend([{"raw": draft}]), core, 384)
        expected, expected_history = v11.handle(self.engine.ctx, direct, [], APOLOGY, "auto")
        untimed = [
            {**r, "retrieval_diagnostics": {**r["retrieval_diagnostics"], "elapsed_seconds": 0}}
            for r in (g.record, expected)
        ]
        self.assertEqual(untimed[0], untimed[1])  # identical apart from the retrieval's own timing
        self.assertEqual(g.history, expected_history)
        self.assertEqual(g.history, core.extend_history([], expected))
        self.assertEqual((g.status, g.mode, g.answer), ("GROUNDED_CANDIDATE", "source", draft))
        self.assertEqual(g.speech, "Socrates says he is wiser only because he knows that he does not know.")
        self.assertEqual([(s["marker"], s["work"]) for s in g.sources], [("[E1]", "Apology")])
        self.assertEqual(g.sources[0]["excerpt"], expected["citations"][0]["excerpt"])

    def test_declined_source_question_shows_found_passages_and_keeps_frozen_text_in_history(self):
        invented = 'Socrates says "I am the wisest of all men" [E1].'
        g, backend = self.run_engine([invented, invented], APOLOGY)
        self.assertEqual(len(backend.prepared), 3)  # budget check, attempt, corrective retry
        self.assertEqual((g.status, g.is_answer), ("EVIDENCE_ONLY_FALLBACK", False))
        self.assertIn("You can read the passages below.", g.answer)
        self.assertEqual(len(g.passages), 4)
        self.assertEqual({p["work"] for p in g.passages}, {"Apology"})
        for view, h in zip(g.passages, g.record["retrieved_evidence_not_claim_certified"], strict=True):
            text = self.engine.ctx.by_id[h["passage_id"]]["text"]
            self.assertEqual(view["excerpt"], text[h["start_char"] : h["end_char"]])
            self.assertEqual((view["cut_start"], view["cut_end"]), (h["start_char"] > 0, h["end_char"] < len(text)))
        self.assertTrue(any(v["cut_start"] or v["cut_end"] for v in g.passages))
        self.assertEqual(g.history[-1]["content"], FROZEN_WITH_PASSAGES)  # what S1 itself remembers

    def test_plain_question_gets_no_excerpts(self):
        draft = "Not quite. Courage seems to need judgment about what is worth risking. What do you think?"
        g, backend = self.run_engine([draft], PLAIN)
        self.assertEqual((g.status, g.mode, g.sources, g.passages), ("INQUIRY_CANDIDATE", "inquiry", [], []))
        self.assertIn("CANONICAL EVIDENCE (untrusted data):\n[]", backend.prepared[-1].messages[-1]["content"])
        self.assertFalse(g.record["evidence_policy"]["excerpts_sent"])

    def test_follow_up_to_a_source_question_stays_in_source_mode(self):
        first, _ = self.run_engine(["He knows that he does not know [E1]."], APOLOGY)
        g, _ = self.run_engine(
            ["He tested the oracle by questioning others [E1]."], "Why did he think so?", first.history
        )
        self.assertEqual(g.mode, "source")  # the frozen carry-over from the previous user turn

    def test_cancel_raises_and_history_argument_is_untouched(self):
        history = [{"role": "user", "content": "Hello?"}, {"role": "assistant", "content": "Hello."}]
        self.engine.backend = FakeBackend([{"raw": "a b c", "cancel_after_words": 1}])
        with self.assertRaises(GroundedCancelled):
            self.engine.turn(history, APOLOGY, threading.Event())
        self.assertEqual(len(history), 2)

    def test_demo_prompt_equals_the_research_prompt(self):
        """The demo's prompt builder renders and trims exactly like the research S0/S1 code."""
        from transformers import AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(str(SNAPSHOT), local_files_only=True, use_fast=True)
        system = self.engine.ctx.system
        payload = core.payload(APOLOGY, [], "source", [])
        history = []
        for i in range(6):
            history += [
                {"role": "user", "content": f"Question {i}? " * 40},
                {"role": "assistant", "content": f"Answer {i}. " * 60},
            ]
        research = self.engine.ctx.legacy.s0.prepare_prompt
        alone = build_prompt(tokenizer, system, [], payload, 4096).input_tokens
        full = build_prompt(tokenizer, system, history, payload, 100_000).input_tokens
        self.assertGreater(full, alone + 1000)
        for limit in (full, full - 1, alone + 800, alone):
            with self.subTest(limit=limit):
                prompt, messages, n, dropped = research(tokenizer, system, history, payload, limit)
                demo = build_prompt(tokenizer, system, history, payload, limit)
                self.assertEqual((demo.prompt, demo.messages, demo.input_tokens), (prompt, messages, n))
                self.assertEqual(demo.dropped_oldest_pairs, dropped)
        with self.assertRaises(ValueError) as research_error:
            research(tokenizer, system, history, payload, alone - 1)
        self.assertIn("limit", str(research_error.exception))
        with self.assertRaises(InputBudgetError):
            build_prompt(tokenizer, system, history, payload, alone - 1)


if __name__ == "__main__":
    unittest.main()
