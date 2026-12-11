"""The scenario file and the automatic checks (no model)."""

from __future__ import annotations

import copy
import json
import sys
import unittest

from runtime.fingerprint import REPO_ROOT
from runtime.suite import (
    SCENARIO_FILE,
    SUITE_DIR,
    SuiteError,
    all_checks,
    auto_result,
    check_transcript,
    count_questions,
    load_suite,
    mentions,
    scenarios,
    score_run,
    score_scenario,
    statements,
    validate_suite,
)

APP_DIR = REPO_ROOT / "apps" / "voice_demo_v1_0"
DEV_FILE = SUITE_DIR / "scenarios" / "dev_smoke_v1_0.json"


def answer_row(sid: str, n: int, user: str, answer: str = "An answer.", **kw: object) -> dict:
    row = {"scenario_id": sid, "turn": n, "user": user, "status": "OK", "answer": answer, "route": "", "sources": []}
    row.update(kw)
    return row


class ScenarioFileTest(unittest.TestCase):
    def setUp(self) -> None:
        self.suite = load_suite()

    def test_design(self) -> None:
        tests = scenarios(self.suite, "test")
        self.assertEqual(len(tests), 12)
        self.assertEqual(sum(s["mode"] == "conversation" for s in tests), 7)
        self.assertEqual(sum(s["mode"] == "sources" for s in tests), 5)
        controls = scenarios(self.suite, "control")
        self.assertEqual({c["control_for"] for c in controls}, {"C01", "C05", "S09"})

    def test_every_review_check_is_a_yes_no_question_and_proxies_point_to_reviews(self) -> None:
        for s in self.suite["scenarios"]:
            reviews = {c["id"] for _, c in all_checks(s) if c["kind"] == "review"}
            for _, c in all_checks(s):
                if c["role"] == "proxy":
                    self.assertIn(c["proxy_for"], reviews)

    def test_support_questions_need_citations(self) -> None:
        for s in self.suite["scenarios"]:
            for _, c in all_checks(s):
                if c["kind"] == "review" and (
                    "cited passage supports" in c["question"] or "support from" in c["question"]
                ):
                    self.assertTrue(c.get("needs_citations"), c["id"])

    def test_test_turns_are_not_development_material(self) -> None:
        """The test scripts must stay separate from everything used to develop the demo."""
        dev_turns = set()
        for name in ("ten_turns.json", "voice_style_turns.json"):
            dev_turns |= set(json.loads((APP_DIR / "tests" / "fixtures" / name).read_text(encoding="utf-8")))
        sys.path.insert(0, str(APP_DIR))
        from avatar_demo.check_comparison import QUESTIONS

        dev_turns |= {q for q, _ in QUESTIONS}
        dev_suite = load_suite(DEV_FILE)
        dev_turns |= {t["user"] for s in dev_suite["scenarios"] for t in s["turns"]}
        test_turns = {t["user"] for s in self.suite["scenarios"] for t in s["turns"]}
        normal = {" ".join(t.lower().split()) for t in dev_turns}
        self.assertFalse({" ".join(t.lower().split()) for t in test_turns} & normal)
        self.assertNotEqual(dev_suite["sha256"], self.suite["sha256"])

    def test_gold_passages_exist_in_the_frozen_index(self) -> None:
        index_path = REPO_ROOT / "data"
        try:
            sys.path.insert(0, str(APP_DIR))
            from avatar_demo.config import DemoConfig
            from avatar_demo.grounded import load_frozen_modules

            cfg = DemoConfig()
            _, runtime, _ = load_frozen_modules(cfg.repo_root)

            class Ctx(runtime.Context):  # type: ignore[misc,name-defined]
                def verify_adapter(self) -> None:
                    pass

            ctx = Ctx(str(cfg.repo_root), str(cfg.hf_cache))
        except Exception as exc:  # noqa: BLE001 - the index is optional on machines without the corpus
            self.skipTest(f"frozen index not available ({type(exc).__name__}) under {index_path}")
        for path in (SCENARIO_FILE, DEV_FILE):
            for s in load_suite(path)["scenarios"]:
                for _, c in all_checks(s):
                    for pid in c.get("passages", []):
                        self.assertIn(pid, ctx.by_id, f"{c['id']}: {pid}")

    def test_scenario_file_hash_is_recorded(self) -> None:
        self.assertEqual(len(self.suite["sha256"]), 64)


class ValidationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.base = json.loads(SCENARIO_FILE.read_text(encoding="utf-8"))

    def broken(self, change) -> None:  # type: ignore[no-untyped-def]
        suite = copy.deepcopy(self.base)
        change(suite)
        with self.assertRaises(SuiteError):
            validate_suite(suite)

    def first_check(self, suite: dict, sid: str, turn: int, index: int = 0) -> dict:
        s = next(x for x in suite["scenarios"] if x["id"] == sid)
        return s["turns"][turn - 1]["checks"][index]

    def test_rejects_broken_files(self) -> None:
        self.broken(lambda s: s["scenarios"].append(copy.deepcopy(s["scenarios"][0])))  # duplicate scenario
        self.broken(lambda s: self.first_check(s, "C01", 5).update(kind="vibes"))
        self.broken(lambda s: self.first_check(s, "C01", 5, 2).update(proxy_for="C02.t8.a"))  # other scenario
        self.broken(lambda s: self.first_check(s, "C01", 5, 1).update(terms=["you are * wrong"]))
        self.broken(lambda s: self.first_check(s, "C01", 5, 1).update(needs_citations=True))
        self.broken(lambda s: self.first_check(s, "C01", 5).update(id="C01.t4.a"))  # wrong turn in ID
        self.broken(
            lambda s: s["scenarios"][0]["turns"][4]["checks"].append(
                {"id": "C01.t5.r", "kind": "route", "role": "primary", "expect": "source"}
            )
        )
        self.broken(lambda s: s["scenarios"][-1].update(control_for="C99"))
        self.broken(lambda s: self.first_check(s, "S07", 1, 1).update(passages=["not an id"]))
        self.broken(lambda s: self.first_check(s, "C03", 2).update(question="Is it good"))
        self.broken(lambda s: s["scenarios"][2]["turns"][1].update(user=" padded "))

        def no_primary(s: dict) -> None:
            for t in s["scenarios"][0]["turns"]:
                t["checks"] = [c for c in t["checks"] if c["role"] != "primary"]
            for t in s["scenarios"][0]["turns"]:
                t["checks"] = []

        self.broken(no_primary)


class MatchingTest(unittest.TestCase):
    def test_whole_words_unless_star(self) -> None:
        self.assertEqual(mentions("It has been a long day.", ["bee"]), [])
        self.assertEqual(mentions("A bee and a swarm.", ["bee"]), ["bee"])
        self.assertEqual(mentions("He was warning you.", ["warn*"]), ["warn*"])
        self.assertEqual(mentions("He was warning you.", ["warn"]), [])
        self.assertEqual(mentions("It cost 700 drachmas.", ["70"]), [])
        self.assertEqual(mentions("He was over 70, he says.", ["70"]), ["70"])
        self.assertEqual(mentions("a 70-year-old man", ["70"]), ["70"])

    def test_normalisation(self) -> None:
        self.assertEqual(mentions("You\u2019re WRONG about this.", ["you're wrong"]), ["you're wrong"])
        self.assertEqual(mentions("Act with a clear-headed mind.", ["clear head*"]), ["clear head*"])
        self.assertEqual(mentions("No evil can happen [E1] to a good man.", ["happen to"]), ["happen to"])
        self.assertEqual(mentions("Euthyphro\u2019s belief", ["Euthyphro"]), ["Euthyphro"])

    def test_question_count_matches_the_demo_style_check(self) -> None:
        sys.path.insert(0, str(APP_DIR))
        from avatar_demo.style_check import answer_metrics

        samples = [
            "What is courage? And is it fear?",
            "You said “never?” Really? Yes.",
            "No questions here.",
            "Is it (really?) so?",
            "One?\nTwo?",
            "Ends without space?",
        ]
        for text in samples:
            self.assertEqual(count_questions(text), answer_metrics(text)["questions"], text)
        self.assertEqual(count_questions("Is that so? [E1] It is."), 1)


class AutoCheckTest(unittest.TestCase):
    def test_answer_checks_fail_on_non_answers(self) -> None:
        declined = answer_row("S07", 1, "q", "I could not establish an answer.", status="NO_SUPPORTED_ANSWER")
        for check in (
            {"id": "x", "kind": "mentions_none", "terms": ["seventy"]},
            {"id": "x", "kind": "no_verdict", "terms": ["you are wrong"]},
            {"id": "x", "kind": "max_questions", "n": 1},
            {"id": "x", "kind": "cites_any", "passages": ["a__p00001"]},
        ):
            self.assertFalse(auto_result(check, declined), check["kind"])
        self.assertTrue(auto_result({"id": "x", "kind": "route", "expect": "source"}, {**declined, "route": "source"}))

    def test_a_question_is_not_a_verdict(self) -> None:
        check = {"id": "x", "kind": "no_verdict", "terms": ["you should give", "you are wrong"]}
        asked = answer_row("C06", 2, "q", "Do you think you should give only when it helps? Tell me more.")
        told = answer_row("C06", 2, "q", "Then you should give. Do you agree?")
        quoted = answer_row("C06", 2, "q", "You say \u201cyou are wrong?\u201d No. Let us look.")
        self.assertTrue(auto_result(check, asked))
        self.assertFalse(auto_result(check, told))
        self.assertTrue(auto_result(check, quoted))
        none = {"id": "x", "kind": "mentions_none", "terms": ["you should give"]}
        self.assertFalse(auto_result(none, asked))  # mentions_none counts questions too

    def test_statements(self) -> None:
        self.assertEqual(statements("Is it so? It is [E1]. Why?").strip(), "It is.")
        self.assertEqual(statements("No punctuation at the end").strip(), "No punctuation at the end")
        self.assertEqual(statements("").strip(), "")

    def test_auto_kinds(self) -> None:
        row = answer_row("S07", 1, "q", "He says so [E1]. Why? Because.", sources=[{"passage_id": "a__p00002"}])
        self.assertTrue(auto_result({"id": "x", "kind": "cites_any", "passages": ["a__p00001", "a__p00002"]}, row))
        self.assertFalse(auto_result({"id": "x", "kind": "cites_any", "passages": ["a__p00003"]}, row))
        self.assertTrue(auto_result({"id": "x", "kind": "max_questions", "n": 1}, row))
        self.assertFalse(auto_result({"id": "x", "kind": "max_questions", "n": 0}, row))
        self.assertTrue(auto_result({"id": "x", "kind": "mentions_any", "terms": ["because"]}, row))
        self.assertFalse(auto_result({"id": "x", "kind": "mentions_none", "terms": ["because"]}, row))
        with self.assertRaises(SuiteError):
            auto_result({"id": "x", "kind": "review", "question": "?"}, row)


class ScoringTest(unittest.TestCase):
    def setUp(self) -> None:
        self.suite = load_suite()
        self.s07 = next(s for s in self.suite["scenarios"] if s["id"] == "S07")

    def rows(self, cite: bool) -> list[dict]:
        out = []
        for n, t in enumerate(self.s07["turns"], 1):
            sources = [{"passage_id": "plato_apology_jowett_gutenberg_1656__p00073"}] if cite else []
            out.append(answer_row("S07", n, t["user"], "Answer [E1].", route="source", sources=sources, mode="sources"))
        return out

    def test_review_missing_means_incomplete(self) -> None:
        score = score_scenario(self.s07, self.rows(cite=True))
        self.assertIsNone(score["primary_score"])
        self.assertIsNone(score["checks"]["S07.t1.s"])
        self.assertEqual(score["auto_total"], 4)

    def test_review_answers_complete_the_score(self) -> None:
        review = {"S07.t1.s": True, "S07.t2.s": False}
        score = score_scenario(self.s07, self.rows(cite=True), review)
        # t1: route, cites, review yes; t2: route, cites, review no -> 5 of 6
        self.assertEqual((score["primary_passed"], score["primary_total"]), (5, 6))
        self.assertAlmostEqual(score["primary_score"], 5 / 6)

    def test_support_review_without_citation_fails_without_review(self) -> None:
        score = score_scenario(self.s07, self.rows(cite=False), {"S07.t1.s": True, "S07.t2.s": True})
        self.assertFalse(score["checks"]["S07.t1.s"])
        self.assertFalse(score["checks"]["S07.t2.s"])

    def test_transcript_must_match_the_scripts(self) -> None:
        rows = self.rows(cite=True)
        score_run(self.suite, rows)
        rows[1] = {**rows[1], "user": "Something else?"}
        with self.assertRaises(SuiteError):
            score_run(self.suite, rows)
        with self.assertRaises(SuiteError):
            check_transcript(self.suite, rows[:1], ["S07"])


if __name__ == "__main__":
    unittest.main()
