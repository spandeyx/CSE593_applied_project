"""Tests for factcg_heldout.py with a stand-in scorer (no model is loaded).

    python3 -m unittest discover -s tests
"""
from __future__ import annotations

import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import build_heldout as B  # noqa: E402
import factcg_heldout as F  # noqa: E402

REPO = HERE.parents[4]
HELDOUT = REPO / "results/p1a_heldout_v1_0/not_for_annotators/heldout_items_v1_0.jsonl"


class Rule(unittest.TestCase):
    def test_template_is_the_authors(self):
        # factcg/utils.py at commit 41f18541, character for character
        self.assertEqual(
            F.INSTRUCTION_TEMPLATE,
            "{text_a}\n\nChoose your answer: based on the paragraph above can we conclude that \"{text_b}\"?"
            "\n\nOPTIONS:\n- Yes\n- No\nI think the answer is ")

    def test_balanced_accuracy(self):
        # recall(1) = 2/3, recall(0) = 1/2
        self.assertAlmostEqual(F.balanced_accuracy([1, 1, 1, 0, 0], [1, 1, 0, 0, 1]), (2 / 3 + 1 / 2) / 2)

    def test_first_best_threshold_wins_and_decision_is_strict(self):
        probs, y = [0.9, 0.8, 0.30, 0.10], [1, 1, 0, 0]
        t, b, grid = F.choose_threshold(probs, y)
        self.assertEqual(b, 1.0)
        self.assertEqual(t, 0.30)          # p > 0.30 excludes 0.30 itself; 0.30 is the first perfect threshold
        self.assertEqual(len(grid), 99)

    def test_grid_is_the_authors(self):
        self.assertEqual(F.GRID[0], 0.01)
        self.assertEqual(F.GRID[-1], 0.99)


class FakeScorer:
    """Deterministic stand-in: a probability from the text, so the same input always gives the same number."""

    def __init__(self, shift: float = 0.0):
        self.shift = shift
        self.chunk_counts: list[int] = []

    def __call__(self, contexts, claims):
        self.chunk_counts = [1] * len(contexts)
        return [min(0.999, (sum(map(ord, c + h)) % 997) / 997 + self.shift) for c, h in zip(contexts, claims)]


@unittest.skipUnless((REPO / B.CANDIDATES).exists() and HELDOUT.exists(), "repository data not present")
class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = Path(cls.tmp.name)
        cls.rec = F.prepare(REPO, cls.d / "in")
        cls.dev = F.read_jsonl(cls.d / "in" / F.DEV_FILE)
        cls.held = F.read_jsonl(cls.d / "in" / F.HELDOUT_FILE)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_prepare_is_deterministic(self):
        again = F.prepare(REPO, self.d / "in2")
        self.assertEqual(again["outputs"], self.rec["outputs"])

    def test_heldout_inputs_carry_text_only(self):
        self.assertEqual(len(self.held), 144)
        self.assertEqual({tuple(sorted(h)) for h in self.held}, {("claim", "context", "item_id", "key")})
        with (REPO / "results/p1a_heldout_v1_0/not_for_annotators/stratum_key_v1_0.csv").open(encoding="utf-8") as f:
            keys = {r["key"]: r["item_id"] for r in csv.DictReader(f)}
        self.assertEqual({h["key"]: h["item_id"] for h in self.held}, keys)

    def test_claim_is_label_and_definition(self):
        self.assertEqual(len(self.dev), 41)
        for x in self.dev + self.held:
            self.assertRegex(x["claim"], r"^[^_]+\. \S")
        level2 = [d for d in self.dev if d["dev_label"] != "CONTEXT_REQUIRED"]
        self.assertEqual((len(level2), sum(d["dev_label"] in F.SUPPORT for d in level2)), (33, 26))

    def test_passages_fit_one_chunk(self):
        # Upper bound on nltk word tokens: every word piece and every punctuation mark counted separately.
        import re
        for x in self.dev + self.held:
            self.assertLessEqual(len(re.findall(r"\w+|[^\w\s]", x["context"])), F.MAX_CHUNK)

    def _calibrate(self, name):
        return F.calibrate(self.d / "in" / F.DEV_FILE, self.d / name, FakeScorer(), {"test": True})

    def test_calibrate_then_apply(self):
        th = self._calibrate("cal")
        self.assertEqual(th["level2"], {"n": 33, "supported": 26, "not_supported": 7})
        self.assertIn(th["threshold"], F.GRID)
        rec = F.apply(self.d / "in" / F.DEV_FILE, self.d / "in" / F.HELDOUT_FILE, self.d / "cal" / F.THRESHOLD_FILE,
                      self.d / "app", FakeScorer(), {"test": True})
        with (self.d / "app" / F.DECISIONS_FILE).open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 144)
        self.assertEqual(sum(r["supported"] == "1" for r in rows), rec["supported_calls"])
        self.assertTrue(all((float(r["p"]) > th["threshold"]) == (r["supported"] == "1") for r in rows))
        self.assertEqual(rec["dev_reproduction_max_abs_diff"], 0.0)

    def test_apply_refuses_a_different_model_output(self):
        self._calibrate("cal2")
        with self.assertRaises(SystemExit):
            F.apply(self.d / "in" / F.DEV_FILE, self.d / "in" / F.HELDOUT_FILE, self.d / "cal2" / F.THRESHOLD_FILE,
                    self.d / "app2", FakeScorer(shift=0.01), {"test": True})

    def test_apply_refuses_a_changed_script(self):
        self._calibrate("cal3")
        p = self.d / "cal3" / F.THRESHOLD_FILE
        th = json.loads(p.read_text(encoding="utf-8"))
        th["script_sha256"] = "0" * 64
        p.write_text(json.dumps(th), encoding="utf-8")
        with self.assertRaises(SystemExit):
            F.apply(self.d / "in" / F.DEV_FILE, self.d / "in" / F.HELDOUT_FILE, p, self.d / "app3", FakeScorer(), {"test": True})


try:
    import nltk  # noqa: F401
    nltk.word_tokenize("A test.")
    HAVE_NLTK = True
except Exception:
    HAVE_NLTK = False


@unittest.skipUnless(HAVE_NLTK, "nltk with punkt data not installed")
class Chunking(unittest.TestCase):
    def test_sentences_joined_by_newline_in_one_chunk(self):
        self.assertEqual(F.chunking_src("First one.  Second one?\n\nThird."), ["First one.\nSecond one?\nThird."])

    def test_long_text_is_split(self):
        self.assertGreater(len(F.chunking_src("Word word word. " * 200)), 1)


if __name__ == "__main__":
    unittest.main()
