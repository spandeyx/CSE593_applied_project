"""Tests for amend_v1_1.py: the 120-item files go through the frozen scorer unchanged. Synthetic judge outputs only.

    python3 -m unittest discover -s tests
"""
from __future__ import annotations

import csv
import json
import random
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import amend_v1_1 as A  # noqa: E402
import score_heldout as S  # noqa: E402

REPO = HERE.parents[4]
BASE = REPO / A.BASE


@unittest.skipUnless((BASE / "labels/gold_adjudicated.csv").exists(), "frozen labels not present")
class Amendment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = Path(cls.tmp.name)
        cls.rec = A.subset(BASE, cls.d / "sw")
        cls.sw = cls.d / "sw"
        cls.key = S.read_key(cls.sw / "stratum_key_samework_v1_1.csv")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_subset_is_deterministic(self):
        self.assertEqual(A.subset(BASE, self.d / "sw2")["outputs"], self.rec["outputs"])

    def test_120_same_work_items_and_nothing_else(self):
        self.assertEqual(len(self.key), 120)
        self.assertTrue(all(r["theme_work"] == r["passage_work"] for r in self.key))
        self.assertEqual(sorted({r["stratum"] for r in self.key}), ["retrieved", "same_work_random"])
        items = [json.loads(x) for x in (self.sw / "heldout_items_samework_v1_1.jsonl").read_text().splitlines()]
        self.assertEqual({i["item_id"] for i in items}, {r["item_id"] for r in self.key})

    def test_labels_are_the_frozen_ones(self):
        gold = A.read_gold(BASE / "labels/gold_adjudicated.csv")
        sub = A.read_gold(self.sw / "gold_adjudicated_samework_v1_1.csv")
        self.assertEqual(sub, {k: gold[k] for k in sub})
        for who in "AB":
            full = S.read_labels(BASE / f"labels/annotator_{who}.csv")
            part = S.read_labels(self.sw / f"annotator_{who}_samework_v1_1.csv")
            self.assertEqual(part, {k: full[k] for k in part})

    def test_refuses_changed_inputs(self):
        pins = dict(A.PINS)
        pins["labels/gold_adjudicated.csv"] = "0" * 64
        with self.assertRaises(SystemExit):
            A.subset(BASE, self.d / "sw3", pins)

    def test_frozen_scorer_runs_on_the_120_items(self):
        out = self.d / "run"
        self.assertEqual(S.main(["agreement", "--a", str(self.sw / "annotator_A_samework_v1_1.csv"),
                                 "--b", str(self.sw / "annotator_B_samework_v1_1.csv"),
                                 "--key", str(self.sw / "stratum_key_samework_v1_1.csv"), "--out", str(out / "agr")]), 0)
        agr = next((out / "agr").glob("agreement_*.json"))
        self.assertEqual(json.loads(agr.read_text())["six_way"]["n"], 120)
        # synthetic M and D outputs for the 120 items
        rng = random.Random(1)
        summary = out / "summary.csv"
        with summary.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["item_id", "condition", "final_label", "final_context_level", "workflow_status"])
            for r in self.key:
                for c in ("M", "D"):
                    w.writerow([r["item_id"], c, rng.choice(list(S.LABELS)), "C0", "complete"])
        # synthetic FactCG decisions for all 144, then the 120-item file
        full_key = BASE / "not_for_annotators/stratum_key_v1_0.csv"
        dec = out / "dec144.csv"
        with dec.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["key", "supported", "p", "chunks"])
            for r in S.read_key(full_key):
                w.writerow([r["key"], rng.choice([0, 1]), 0.5, 1])
        fc = A.factcg(BASE / "labels/gold_adjudicated.csv", full_key, dec, out / "fc")
        self.assertEqual((fc["all"]["n"], fc["same_work_120"]["n"], fc["other_work_random"]["n"]), (144, 120, 24))
        self.assertEqual(S.main(["score", "--gold", str(self.sw / "gold_adjudicated_samework_v1_1.csv"),
                                 "--key", str(self.sw / "stratum_key_samework_v1_1.csv"), "--summary", str(summary),
                                 "--agreement", str(agr), "--factcg", str(out / "fc" / "factcg_decisions_samework_v1_1.csv"),
                                 "--out", str(out / "score")]), 0)
        res = json.loads(next((out / "score").glob("*.json")).read_text())
        self.assertEqual(res["n_items"], 120)
        self.assertIn("FactCG", res["secondary_7D"]["all"]["precision_coverage"])


if __name__ == "__main__":
    unittest.main()
