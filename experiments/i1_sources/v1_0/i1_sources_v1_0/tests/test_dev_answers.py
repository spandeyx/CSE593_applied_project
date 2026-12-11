"""The development-answer reader: the fixed selection and the reading file."""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from i1eval import dev_answers as da


class DevAnswersTests(unittest.TestCase):
    def test_selection_matches_the_recorded_reading(self):
        from avatar_demo.check_comparison import QUESTIONS

        idx = [i for i, _ in da.SELECTION]
        self.assertEqual(len(idx), 11)
        self.assertEqual(len(set(idx)), 11)
        self.assertEqual(sum(r.startswith("misreading") for _, r in da.SELECTION), 6)
        self.assertEqual(QUESTIONS[18][1], 8)  # the follow-up comes after the question it follows
        self.assertLess(idx.index(8), idx.index(18))
        self.assertIn("Euthyphro", QUESTIONS[6][0])
        self.assertIn("injustice", QUESTIONS[13][0])

    def test_turn_view_and_markdown(self):
        hit = {"passage_id": "x__p00001", "work": "Crito", "excerpt": "CRITO: Yes.", "marker": "[E1]"}
        record = {
            "citations": [hit],
            "attempts": [{"attempt": 1, "raw": "Raw [E1].", "validation": {
                "status": "GROUNDED_CANDIDATE", "risks": [], "support_check": {
                    "action": "pass", "sentences": [{"claim": "Raw.", "refs": [1], "support": 0.9, "supported": True,
                                                     "sentence": "Raw [E1]."}]}}}],
        }  # fmt: skip
        g = SimpleNamespace(status="GROUNDED_CANDIDATE", answer="Raw [E1].", record=record)
        row = da.turn_view(5, "Q?", "sound", g, 12.34)
        self.assertEqual(row["elapsed_seconds"], 12.3)
        self.assertEqual(row["attempts"][0]["support_sentences"][0]["support"], 0.9)
        text = da.markdown([row], {}, {"checker": {"model_id": "m"}, "retrieval": "r"})
        self.assertIn("## Q5: Q?", text)
        self.assertIn("- ok 0.900 [1]: Raw.", text)
        self.assertIn("> Crito.", text)


if __name__ == "__main__":
    unittest.main()
