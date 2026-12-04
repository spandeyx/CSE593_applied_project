"""The demo's corrected source checks: each correction, and nothing else lifted."""

from __future__ import annotations

import unittest

from avatar_demo.config import DemoConfig
from avatar_demo.demo_checks import BRACKET_RISK, NO_CITATION_RISK, QUOTE_RISK, DemoChecks, corrected_handle
from avatar_demo.grounded import GroundedUnavailable, load_frozen_modules

try:
    CORE, _RUNTIME, V11 = load_frozen_modules(DemoConfig().repo_root)
except GroundedUnavailable:  # pragma: no cover - the frozen runtime is part of the repository
    CORE = V11 = None

EXCERPT = "I am wiser than he is,--for neither of us appears to know anything really\nbeautiful and good."
LINE_BREAK_QUOTE = "for neither of us appears to know anything really beautiful and good"


def hit(excerpt=EXCERPT, work="Apology"):
    return {
        "excerpt": excerpt,
        "work": work,
        "source_id": work.lower(),
        "passage_id": f"{work.lower()}-1",
        "speaker": {"status": "UNVERIFIED_OR_MULTIPLE", "label": None},
    }


def no_risks(answer, hits, reached_limit):
    return []


@unittest.skipIf(V11 is None, "frozen grounded runtime not in the repository")
class DemoChecksTests(unittest.TestCase):
    def setUp(self):
        self.checks = DemoChecks(CORE, V11)

    def both(self, raw, mode="source", hits=None, reached=False, user_text=""):
        hits = [hit()] if hits is None else hits
        frozen = V11.inspect_answer(raw, hits, mode, reached, no_risks, (), user_text)
        ours = self.checks.inspect_answer(raw, hits, mode, reached, no_risks, (), user_text)
        return frozen, ours

    # -- correction 1: quotation across a line break
    def test_quote_across_a_line_break_is_accepted(self):
        frozen, ours = self.both(f'The passage reads "{LINE_BREAK_QUOTE}" [E1].')
        self.assertEqual(frozen["status"], "REJECTED")
        self.assertIn(QUOTE_RISK, frozen["risks"])
        self.assertEqual(ours["status"], "GROUNDED_CANDIDATE")
        self.assertEqual(ours["risks"], [])
        self.assertEqual(ours["demo_corrections"], [QUOTE_RISK])

    def test_quotation_formatting_is_accepted(self):
        apostrophe = hit("CRITO: I do not know, Socrates; it's not clear to me what you mean.", work="Crito")
        for raw, hits in (
            ('It reads "for neither of us appears to know anything really beautiful," [E1].', None),
            ('It reads "For neither of us appears to know anything really beautiful" [E1].', None),
            ('It reads "I am wiser than he is." [E1].', None),
            ("He says \u201cit\u2019s not clear to me what you mean\u201d [E1].", [apostrophe]),
        ):
            with self.subTest(raw=raw):
                frozen, ours = self.both(raw, hits=hits)
                self.assertIn(QUOTE_RISK, frozen["risks"])
                self.assertEqual((ours["status"], ours["demo_corrections"]), ("GROUNDED_CANDIDATE", [QUOTE_RISK]))

    def test_other_differences_in_a_quotation_are_still_rejected(self):
        for quote in (
            "I am wiser than he is... beautiful and good",  # omission
            "I am wiser than he is?",  # a question mark changes the meaning
            "i am wiser than He is",  # case inside the quotation
            "neither of us appears to know anything really beautiful,,",  # only one mark is dropped
        ):
            with self.subTest(quote=quote):
                _, ours = self.both(f'It reads "{quote}" [E1].')
                self.assertEqual(ours["status"], "REJECTED")
                self.assertIn(QUOTE_RISK, ours["risks"])

    def test_invented_or_altered_quote_is_still_rejected(self):
        for quote in ("I know that I know nothing", "for neither of us appears to know anything truly beautiful"):
            with self.subTest(quote=quote):
                _, ours = self.both(f'The passage reads "{quote}" [E1].')
                self.assertEqual(ours["status"], "REJECTED")
                self.assertIn(QUOTE_RISK, ours["risks"])
                self.assertEqual(ours["demo_corrections"], [])

    def test_quote_of_an_uncited_passage_is_still_rejected(self):
        other = hit("Nothing relevant here.", work="Crito")
        _, ours = self.both(f'The passage reads "{LINE_BREAK_QUOTE}" [E1].', hits=[other, hit()])
        self.assertEqual(ours["status"], "REJECTED")

    def test_one_bad_quote_keeps_the_whole_finding(self):
        _, ours = self.both(f'It reads "{LINE_BREAK_QUOTE}" and "I know nothing" [E1].')
        self.assertEqual(ours["status"], "REJECTED")
        self.assertIn(QUOTE_RISK, ours["risks"])

    def test_other_findings_still_reject(self):
        _, ours = self.both(f'The passage reads "{LINE_BREAK_QUOTE}" [E1].', reached=True)
        self.assertEqual(ours["status"], "REJECTED")
        self.assertIn("GENERATION_LIMIT_REACHED", ours["risks"])
        self.assertNotIn(QUOTE_RISK, ours["risks"])

    def test_limited_evidence_order_is_kept(self):
        _, ours = self.both(f'LIMITED EVIDENCE: the passage reads "{LINE_BREAK_QUOTE}" [E1].')
        self.assertEqual(ours["status"], "PARTIAL_GROUNDED")

    # -- correction 2: a lower-case title is an ordinary word
    def test_lower_case_apology_is_an_ordinary_word(self):
        frozen, ours = self.both("A sincere apology names the harm and promises to repair it.", mode="inquiry", hits=[])
        self.assertEqual(frozen["status"], "REJECTED")
        self.assertIn(NO_CITATION_RISK, frozen["risks"])
        self.assertEqual(ours["status"], "INQUIRY_CANDIDATE")
        self.assertEqual(ours["demo_corrections"], [NO_CITATION_RISK])

    def test_titles_and_names_still_need_a_citation(self):
        for text in (
            "In the Apology he defends his way of life.",
            "Socrates would call that an apology.",
            "A good apology, as in the Republic, is rare.",
        ):
            with self.subTest(text=text):
                _, ours = self.both(text, mode="inquiry", hits=[])
                self.assertEqual(ours["status"], "REJECTED")
                self.assertIn(NO_CITATION_RISK, ours["risks"])

    def test_source_mode_still_needs_a_citation(self):
        _, ours = self.both("A sincere apology names the harm.", mode="source")
        self.assertEqual(ours["status"], "REJECTED")
        self.assertIn(NO_CITATION_RISK, ours["risks"])

    def test_ordinary_word_does_not_make_a_quote_a_source_quote(self):
        frozen, ours = self.both('Saying "I was wrong" is the heart of an apology.', mode="inquiry", hits=[])
        self.assertEqual(frozen["status"], "REJECTED")
        self.assertEqual(ours["status"], "INQUIRY_CANDIDATE")
        self.assertEqual(sorted(ours["demo_corrections"]), sorted([QUOTE_RISK, NO_CITATION_RISK]))

    # -- correction 3: interval notation
    def test_intervals_are_not_citation_syntax(self):
        for text in ("Book the room for [10:00, 10:40).", "Pick any number in [0, 1].", "Use (2.5, 7] here."):
            with self.subTest(text=text):
                frozen, ours = self.both(text, mode="inquiry", hits=[])
                self.assertEqual(ours["status"], "INQUIRY_CANDIDATE")
                if "[" in text or "]" in text:
                    self.assertIn(BRACKET_RISK, frozen["risks"])
                    self.assertEqual(ours["demo_corrections"], [BRACKET_RISK])

    def test_other_brackets_are_still_rejected(self):
        for text in ("[NICIAS] Courage is knowledge [E1].", "See [Apology 21d] for this [E1].", "A list [a, b] [E1]."):
            with self.subTest(text=text):
                _, ours = self.both(text)
                self.assertEqual(ours["status"], "REJECTED")
                self.assertIn(BRACKET_RISK, ours["risks"])

    # -- unchanged elsewhere
    def test_no_correction_gives_the_frozen_record(self):
        for raw, mode in (
            ("Courage is a kind of knowledge [E1].", "source"),
            ("Courage is acting well despite fear.", "inquiry"),
            ('He says "I know nothing" [E1].', "source"),
            ("", "source"),
        ):
            with self.subTest(raw=raw):
                frozen, ours = self.both(raw, mode=mode)
                self.assertEqual(ours, dict(frozen, demo_corrections=[]))

    def test_corrected_handle_runs_the_frozen_code_with_the_corrected_check(self):
        handle = corrected_handle(V11, self.checks)
        self.assertIs(handle.__code__, V11.handle.__code__)
        run_turn = handle.__globals__["run_turn"]
        self.assertIs(run_turn.__code__, V11.run_turn.__code__)
        self.assertEqual(run_turn.__globals__["inspect_answer"], self.checks.inspect_answer)
        self.assertEqual(run_turn.__defaults__, V11.run_turn.__defaults__)
        # The frozen module itself is untouched.
        self.assertIs(V11.__dict__["run_turn"].__globals__["inspect_answer"], V11.inspect_answer)
        self.assertIs(V11.handle.__globals__["run_turn"], V11.run_turn)


if __name__ == "__main__":
    unittest.main()
