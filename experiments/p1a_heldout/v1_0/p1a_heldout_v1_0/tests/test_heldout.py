"""Tests for build_heldout.py and score_heldout.py. Synthetic labels and model outputs only.

    python3 -m unittest discover -s tests
"""
from __future__ import annotations

import csv
import hashlib
import json
import random
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import build_heldout as B  # noqa: E402
import score_heldout as S  # noqa: E402

REPO = HERE.parents[4]


def digest(d: Path) -> dict[str, str]:
    return {str(p.relative_to(d)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(d.rglob("*")) if p.is_file()}


@unittest.skipUnless((REPO / B.CANDIDATES).exists(), "repository data not present")
class Build(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out1, cls.out2 = Path(cls.tmp.name) / "1", Path(cls.tmp.name) / "2"
        B.main(["--repo", str(REPO), "--out", str(cls.out1)])
        B.main(["--repo", str(REPO), "--out", str(cls.out2)])
        cls.key = S.read_key(cls.out1 / "not_for_annotators" / "stratum_key_v1_0.csv")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_deterministic(self):
        a, b = digest(self.out1), digest(self.out2)
        a.pop("not_for_annotators/p1a_v0_5_2_heldout_manifest_v0_1.json")
        b.pop("not_for_annotators/p1a_v0_5_2_heldout_manifest_v0_1.json")
        self.assertEqual(a, b)

    def test_design(self):
        self.assertEqual(len(self.key), 144)
        dev = {r["target_passage_id"] for r in csv.DictReader((REPO / B.DEV_HUMAN).open(encoding="utf-8"))}
        self.assertFalse(dev & {r["target_passage_id"] for r in self.key})
        for r in self.key:
            self.assertTrue(B.MIN_WORDS <= int(r["words"]) <= B.MAX_WORDS)
            if r["stratum"] == "other_work_random":
                self.assertNotEqual(r["theme_work"], r["passage_work"])
            if r["stratum"] == "same_work_random":
                self.assertGreater(int(r["bm25_rank_in_theme_work"]), B.RETRIEVED_EXCLUSION_DEPTH)

    def test_sheets_are_blind(self):
        for name in ("heldout_sheet_annotator_A.html", "heldout_sheet_annotator_B.html", "anchor_practice_sheet.html"):
            t = (self.out1 / "for_annotators" / name).read_text(encoding="utf-8")
            for word in ("retrieved", "same_work_random", "other_work_random", "bm25", "stratum"):
                self.assertNotIn(word, t.lower())
        g = (self.out1 / "for_google_forms" / "create_forms.gs").read_text(encoding="utf-8")
        for word in ("same_work_random", "other_work_random", "stratum", "bm25"):
            self.assertNotIn(word, g.lower())

    def test_runner_manifest_fields(self):
        rows = [json.loads(x) for x in (self.out1 / "not_for_annotators" / "heldout_items_v1_0.jsonl").read_text().splitlines()]
        self.assertEqual(len(rows), 144)
        self.assertEqual(set(rows[0]), {"item_id", "candidate_id", "target_passage_id", "item_source"})


class Scoring(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        rng = random.Random(1)
        self.keys = [f"K{n:06X}" for n in range(60)]
        self.key_rows = [{"key": k, "item_id": f"item{n}", "stratum": ["retrieved", "same_work_random", "other_work_random"][n % 3]}
                         for n, k in enumerate(self.keys)]
        self.gold = {k: rng.choice(S.LABELS) for k in self.keys}

    def tearDown(self):
        self.tmp.cleanup()

    def write_forms_csv(self, path: Path, labels: dict[str, str]):
        head = ["Timestamp", "Your initials (so the two annotators can be told apart)"] + \
               [f"[{k}] {i+1}/60 · Gorgias · Theme: x" for i, k in enumerate(self.keys)]
        val = ["2026/12/08 10:00:00", "XY"] + [("CONTEXT_REQUIRED — ANAPHORA_DEIXIS" if labels[k] == "CONTEXT_REQUIRED" else labels[k]) for k in self.keys]
        with path.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([head, val])

    def test_forms_and_sheet_parsing(self):
        p = self.d / "forms.csv"
        self.write_forms_csv(p, self.gold)
        self.assertEqual(S.read_labels(p), self.gold)
        q = self.d / "sheet.csv"
        with q.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["sheet", "key", "label", "context_reason", "note"])
            for k in self.keys:
                w.writerow(["heldout_A", k, self.gold[k], "ANAPHORA_DEIXIS" if self.gold[k] == "CONTEXT_REQUIRED" else "", ""])
        self.assertEqual(S.read_labels(q), self.gold)

    def test_agreement_identical_raters(self):
        r = S.agreement(self.gold, dict(self.gold), self.keys)
        self.assertEqual(r["six_way"]["agree"], 60)
        self.assertAlmostEqual(r["six_way"]["kappa"], 1.0)
        self.assertEqual(r["disagreements_by_label_pair"], {})

    def test_macro_f1(self):
        self.assertAlmostEqual(S.macro_f1([("a", "a"), ("b", "b")]), 1.0)
        self.assertAlmostEqual(S.macro_f1([("a", "b"), ("b", "a")]), 0.0)

    def write_summary(self, m: dict[str, str], d: dict[str, str]) -> Path:
        p = self.d / "summary.csv"
        with p.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["item_id", "condition", "final_label", "final_context_level", "workflow_status"])
            w.writeheader()
            for n, k in enumerate(self.keys):
                for c, lab in (("M", m), ("D", d)):
                    w.writerow({"item_id": f"item{n}", "condition": c, "final_label": lab[k], "final_context_level": "C0", "workflow_status": "RESOLVED"})
        return p

    def test_perfect_judge(self):
        res = S.score(self.gold, self.key_rows, self.write_summary(self.gold, self.gold), None, 0.5)
        self.assertAlmostEqual(res["protocol_rule_7B"]["macro_f1"]["M"], 1.0)
        self.assertEqual(res["protocol_rule_7B"]["verdict"], "not supported")  # equal, so no improvement
        calls = sum(v in S.SUPPORT for v in self.gold.values())
        self.assertEqual(res["H2_7C"]["calls"], calls)
        self.assertEqual(res["H2_7C"]["correct"], calls)
        self.assertEqual(res["H2_7C"]["verdict"], "supported" if calls >= 15 and S.R.wilson(calls, calls)[0] >= 0.7 else "inconclusive (too few calls)")

    def test_h2_too_few_calls(self):
        never = {k: "NO_SUPPORT" for k in self.keys}
        res = S.score(self.gold, self.key_rows, self.write_summary(never, never), None, None)
        self.assertEqual(res["H2_7C"]["calls"], 0)
        self.assertEqual(res["H2_7C"]["verdict"], "inconclusive (too few calls)")

    def test_h2_low_precision(self):
        always = {k: "DIRECT_SUPPORT" for k in self.keys}
        res = S.score(self.gold, self.key_rows, self.write_summary(always, always), None, None)
        self.assertEqual(res["H2_7C"]["calls"], 60)
        self.assertEqual(res["H2_7C"]["verdict"], "not supported")


if __name__ == "__main__":
    unittest.main()
