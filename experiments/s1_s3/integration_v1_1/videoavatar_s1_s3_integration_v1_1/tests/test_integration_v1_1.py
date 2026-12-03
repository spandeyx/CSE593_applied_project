"""Tests of the S1/S3 grounded policy v1.1 (CPU only; no model weights).

Run from the package folder:
    ../../../../.venv-demo/bin/python -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

PACKAGE = Path(__file__).resolve().parents[1]
REPO = PACKAGE.parents[3]
FROZEN = REPO / "experiments/s1_s3/integration_v1_0/videoavatar_s1_s3_integration_v1_0"
sys.path[:0] = [str(PACKAGE / "runtime"), str(FROZEN / "runtime"), str(FROZEN / "tests")]

import integration_core as core  # noqa: E402
import integration_runtime as runtime  # noqa: E402
import integration_v1_1 as v11  # noqa: E402
import test_integration as frozen_tests  # noqa: E402 - the frozen package's own fixture and fake backend

LIVE_RUN = REPO / "results/s1_s3/integration_v1_0/live_v1_0/transcripts.jsonl"


def risk(answer, hits, reached):
    return frozen_tests.risk(answer, hits, reached)


class FrozenPinTests(unittest.TestCase):
    def test_imports_the_pinned_frozen_files(self):
        v11.check_frozen()
        self.assertEqual(Path(core.__file__).resolve().parent, (FROZEN / "runtime").resolve())


class QuoteRuleTests(unittest.TestCase):
    """Real drafts produced under the frozen v1.0 policy (shortened) and the cases the rule must keep rejecting."""

    def setUp(self):
        self.docs, self.r = frozen_tests.fixture()
        a, b = core.prepare_evidence(self.r, self.docs)
        self.hits = a + b

    def judge(self, answer, mode="inquiry", user="", hits=None):
        return v11.inspect_answer(answer, self.hits if hits is None else hits, mode, False, risk, (), user)

    def test_users_own_words_are_accepted_in_inquiry(self):
        user = "The new filtration method is twice as effective."
        v = self.judge('But what does "twice as effective" mean in this context?', user=user, hits=[])
        self.assertEqual(v["status"], "INQUIRY_CANDIDATE")
        self.assertEqual(v["quote_rule_v1_1_cleared"], ["twice as effective"])
        frozen = core.inspect_answer(
            'But what does "twice as effective" mean in this context?', [], "inquiry", False, risk, ()
        )
        self.assertIn("NONEXACT_OR_UNCITED_QUOTE", frozen["risks"])  # v1.0 rejected it

    def test_invented_example_without_any_source_reference_is_accepted(self):
        v = self.judge(
            'For example, she might say: "Testimony can help form a belief, but it cannot alone '
            'establish a proposition."',
            hits=[],
        )
        self.assertEqual(v["status"], "INQUIRY_CANDIDATE")

    def test_quote_invented_for_socrates_stays_rejected(self):
        # From the integration live run: the pronoun hides the speaker, the marker is in the next sentence.
        answer = (
            'He asks, "Would you agree?" not because he demands it, but to test mutual comprehension. '
            "[E1] shows he values shared reasoning, not forced consensus."
        )
        self.assertIn("NONEXACT_OR_UNCITED_QUOTE", self.judge(answer)["risks"])

    def test_quotes_presented_as_the_evidence_stay_rejected(self):
        answer = (
            'However, in the provided evidence, the only use of "twice" is in arithmetic contexts, like '
            '"four is how many times two?"'
        )
        self.assertIn("NONEXACT_OR_UNCITED_QUOTE", self.judge(answer, hits=[])["risks"])

    def test_inexact_plato_quote_stays_rejected(self):
        answer = 'Laches calls such a speaker a musician in the "true Hellenic mode, which is the Dorian" [E1].'
        self.assertIn("NONEXACT_OR_UNCITED_QUOTE", self.judge(answer, mode="source")["risks"])

    def test_users_words_are_not_exempt_in_source_mode(self):
        user = 'Did Socrates say "virtue is knowledge"?'
        v = self.judge('Socrates says "virtue is knowledge" [E1].', mode="source", user=user)
        self.assertIn("NONEXACT_OR_UNCITED_QUOTE", v["risks"])

    def test_exact_cited_quote_is_unchanged(self):
        excerpt = self.hits[0]["excerpt"]
        answer = f'Socrates puts it as a question: "{excerpt}" [E1].'
        self.assertEqual(
            self.judge(answer, mode="source"), core.inspect_answer(answer, self.hits, "source", False, risk, ())
        )

    def test_users_words_match_whole_words_only(self):
        self.assertTrue(v11.is_users_words("Effective", v11._norm("is it effective?")))
        self.assertFalse(v11.is_users_words("ate", v11._norm("it is too late")))
        self.assertFalse(v11.is_users_words("", v11._norm("anything")))

    def test_other_issues_still_reject(self):
        answer = 'What do you mean by "effective"? Plato always held that this is true.'
        v = self.judge(answer, user="It is effective.", hits=[])
        self.assertEqual(v["status"], "REJECTED")


class RunTurnEquivalenceTests(unittest.TestCase):
    """Where neither correction applies, v1.1's run_turn returns exactly the frozen record."""

    def setUp(self):
        self.docs, self.r = frozen_tests.fixture()

    def both(self, answers, mode, r=None, history=(), budget=None):
        r = self.r if r is None else r
        a = core.run_turn(
            frozen_tests.FakeBackend(answers, budget), "system", list(history), "question", mode, r, self.docs, risk
        )
        b = v11.run_turn(
            frozen_tests.FakeBackend(answers, budget), "system", list(history), "question", mode, r, self.docs, risk
        )
        return a, b

    def test_identical_records_without_quotes(self):
        cases = [
            (["Socrates treats the opinions of the wise as good [E1]."], "source"),
            (["A plain answer without any quotation."], "inquiry"),
            (["Plato always held this [E9].", "Socrates asks about wise opinions [E1]."], "source"),
            (["[E1-E9] nonsense", "still [[E1]] wrong"], "source"),
        ]
        for answers, mode in cases:
            with self.subTest(answers=answers):
                a, b = self.both(answers, mode)
                self.assertEqual(a, b)

    def test_identical_fallbacks(self):
        r = dict(self.r, interpretation=dict(self.r["interpretation"], needs_clarification=True))
        self.assertEqual(*self.both(["x"], "source", r=r))
        empty = dict(self.r, selected=[], context_neighbors=[])
        self.assertEqual(*self.both(["x"], "source", r=empty))
        self.assertEqual(*self.both(["x" * 10], "source", budget=10))

    def test_identical_with_a_missing_requested_source(self):
        r = dict(self.r, interpretation=dict(self.r["interpretation"], explicit_source_ids=["plato_meno"]))
        a, b = self.both(["Socrates treats the opinions of the wise as good [E1]."] * 2, "source", r=r)
        self.assertEqual(a, b)
        self.assertEqual(a["status"], "PARTIAL_GROUNDED")

    def test_identical_when_the_budget_drops_adjacent_excerpts(self):
        primary, extra = core.prepare_evidence(self.r, self.docs)
        self.assertTrue(extra)
        full = len(core.payload("question", primary + extra, "source", [], "x" * 400))
        budget = len(core.payload("question", primary, "source", [], "x" * 400)) + 1
        self.assertLess(budget, full)
        a, b = self.both(["Socrates treats the opinions of the wise as good [E1]."] * 2, "source", budget=budget)
        self.assertEqual(a, b)
        self.assertLess(len(a["provided_evidence"]), len(primary + extra))

    def test_only_the_quote_decision_differs(self):
        answers = ['What do you mean by "question"?', 'What do you mean by "question"?']
        a, b = self.both(answers, "inquiry", r=dict(self.r, selected=[], context_neighbors=[]))
        self.assertEqual(a["status"], "EVIDENCE_ONLY_FALLBACK")
        self.assertEqual(b["status"], "INQUIRY_CANDIDATE")
        self.assertEqual(b["answer_text"], answers[0])

    def test_withheld_inquiry_fallback_does_not_speak_of_sources(self):
        r = dict(self.r, selected=[], context_neighbors=[])
        bad = ["Plato always held this [E1].", "Plato always held this [E2]."]
        t = v11.run_turn(frozen_tests.FakeBackend(bad), "s", [], "q", "inquiry", r, self.docs, risk, withheld=True)
        self.assertEqual((t["status"], t["answer_text"]), ("EVIDENCE_ONLY_FALLBACK", v11.INQUIRY_FALLBACK))


def local_context():
    """The real frozen Context on this Mac (index rebuilt locally); the S3 adapter exists only on Sol."""
    cache = Path(os.path.expanduser("~/.cache/huggingface/hub"))
    try:
        with mock.patch.object(runtime.Context, "verify_adapter", lambda self: None):
            return runtime.Context(str(REPO), str(cache))
    except Exception as exc:  # skip, not fail, when the local data is absent
        raise unittest.SkipTest(f"local retrieval context unavailable: {exc}") from exc


def without_timing(x):
    """The record without wall-clock fields (seconds measured by the retriever)."""
    if isinstance(x, dict):
        return {k: without_timing(v) for k, v in x.items() if not any(w in k for w in ("seconds", "elapsed", "time"))}
    if isinstance(x, list):
        return [without_timing(v) for v in x]
    return x


class RecordingBackend(frozen_tests.FakeBackend):
    def __init__(self, answers):
        super().__init__(answers)
        self.payloads = []

    def prepare(self, system, history, payload):
        self.payloads.append(payload)
        return super().prepare(system, history, payload)


class HandleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = local_context()

    def test_plain_reasoning_gets_no_excerpts(self):
        q = "The new filtration method is twice as effective."
        b = RecordingBackend(["What would twice as effective mean here?"])
        turn, hist = v11.handle(self.ctx, b, [], q, "auto")
        self.assertEqual(turn["mode"], "inquiry")
        self.assertTrue(all("CANONICAL EVIDENCE (untrusted data):\n[]" in p for p in b.payloads))
        self.assertEqual((turn["primary_evidence"], turn["adjacent_candidates"]), ([], []))
        self.assertFalse(turn["evidence_policy"]["excerpts_sent"])
        self.assertTrue(turn["evidence_policy"]["retrieved_not_sent"])  # retrieval ran and is recorded
        self.assertEqual(hist[-1], {"role": "assistant", "content": "What would twice as effective mean here?"})

    def test_source_questions_are_handled_exactly_as_frozen(self):
        q = "In the Crito, what does Socrates say about the opinions of the many?"
        answers = ["Socrates says one should not regard all opinions alike [E1].", "fallback text [E1]"]
        a, _ = runtime.handle(self.ctx, RecordingBackend(answers), [], q, "auto")
        b, _ = v11.handle(self.ctx, RecordingBackend(answers), [], q, "auto")
        self.assertEqual(b.pop("evidence_policy"), {"version": v11.VERSION, "excerpts_sent": True})
        self.assertEqual(without_timing(a), without_timing(b))  # retrieval records its own run time
        self.assertEqual(a["mode"], "source")
        self.assertTrue(a["primary_evidence"])


@unittest.skipUnless(LIVE_RUN.is_file(), "integration live run not present")
class ReplayTests(unittest.TestCase):
    """Every recorded S1/S3 draft of the integration live run."""

    @classmethod
    def setUpClass(cls):
        cls.ctx = local_context()

    def replay(self, turns_by_conversation):
        changed, same, cleared_invented = [], 0, []
        for turns in turns_by_conversation:
            users = []
            for t in turns:
                users.append(t["user"])
                for a in t["attempts"]:
                    new = v11.inspect_answer(
                        a["raw"],
                        t["provided_evidence"],
                        t["mode"],
                        a["generation_reached_limit"],
                        self.ctx.risk,
                        t["source_interpretation"].get("explicit_source_ids", []),
                        "\n".join(users),
                    )
                    if new == a["validation"]:
                        same += 1
                        continue
                    self.assertIn("NONEXACT_OR_UNCITED_QUOTE", a["validation"]["risks"])  # nothing else changes
                    self.assertNotIn("NONEXACT_OR_UNCITED_QUOTE", new["risks"])
                    self.assertEqual(set(a["validation"]["risks"]) - set(new["risks"]), {"NONEXACT_OR_UNCITED_QUOTE"})
                    changed.append((t["mode"], new["status"], new["normalized_answer"]))
                    if "Would you agree?" in new["normalized_answer"]:
                        cleared_invented.append(t)
        return changed, same, cleared_invented

    def test_live_run_keeps_the_invented_socrates_quote_out(self):
        rows = [json.loads(s) for s in LIVE_RUN.read_text().splitlines()]
        convs: dict = {}
        for t in rows:
            convs.setdefault((t["arm"], t["scenario_id"]), []).append(t)
        changed, _, invented = self.replay(list(convs.values()))
        self.assertEqual(invented, [])
        self.assertLessEqual(len(changed), 2)
        self.assertTrue(all(mode == "inquiry" for mode, _, _ in changed))


if __name__ == "__main__":
    unittest.main()
