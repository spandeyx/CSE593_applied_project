"""Tests for rescore.py. Synthetic model outputs only; no real model output is read.

    python3 -m unittest discover -s tests
"""
from __future__ import annotations

import csv
import json
import math
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import rescore as R  # noqa: E402

REPO = HERE.parents[4]
HUMAN = REPO / "p1a_v0_5_2_human_judgments_calibration_smoke_reviewer1.csv"

# Predicted label counts and correct counts per label, inferred from the study's
# per-class F1 (research_notes/Theme support calibration review/local_experiment_audit.md).
# Kappa depends only on the marginals and the diagonal, so any arrangement with
# these counts reproduces the study's agreement and kappa.
SYNTH = {
    "M": {"DIRECT_SUPPORT": (10, 7), "QUALIFIED_SUPPORT": (8, 4), "CONTEXT_REQUIRED": (8, 3),
          "RELATED_ONLY": (9, 2), "CHALLENGES": (6, 0)},
    "D": {"DIRECT_SUPPORT": (15, 9), "QUALIFIED_SUPPORT": (8, 2), "CONTEXT_REQUIRED": (4, 3),
          "RELATED_ONLY": (9, 4), "CHALLENGES": (5, 0)},
}


def synth_labels(human: dict[str, str], spec: dict[str, tuple[int, int]]) -> dict[str, str]:
    """Assign model labels with the given predicted and correct counts (backtracking)."""
    items = sorted(human)
    out: dict[str, str] = {}
    need_right = {l: r for l, (_, r) in spec.items()}
    for i in items:  # correct ones first
        h = human[i]
        if need_right.get(h, 0) > 0:
            out[i] = h
            need_right[h] -= 1
    assert not any(need_right.values())
    left = {l: p - r for l, (p, r) in spec.items()}
    rest = [i for i in items if i not in out]

    def place(k: int) -> bool:
        if k == len(rest):
            return True
        i = rest[k]
        for l in sorted(left, key=lambda x: -left[x]):
            if left[l] > 0 and l != human[i]:
                left[l] -= 1
                out[i] = l
                if place(k + 1):
                    return True
                left[l] += 1
                del out[i]
        return False

    assert place(0)
    return out


def write_summary(path: Path, labels: dict[str, dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["item_id", "condition", "final_label", "final_context_level", "workflow_status"])
        w.writeheader()
        for c, d in labels.items():
            for i, l in d.items():
                level = "C1" if l == "CONTEXT_REQUIRED" else "C0"  # escalated items
                w.writerow({"item_id": i, "condition": c, "final_label": "" if l == "CONTEXT_REQUIRED" else l,
                            "final_context_level": level, "workflow_status": "RESOLVED"})


class Stats(unittest.TestCase):
    def test_mcnemar_matches_study(self):
        self.assertAlmostEqual(R.mcnemar_exact(5, 7), 0.7744, places=4)
        self.assertEqual(R.mcnemar_exact(0, 0), 1.0)

    def test_wilson(self):
        lo, hi = R.wilson(16, 41)
        self.assertAlmostEqual(lo, 0.2566, places=3)
        self.assertAlmostEqual(hi, 0.5427, places=3)

    def test_kappa_and_ac1(self):
        pairs = [("a", "a")] * 20 + [("a", "b")] * 5 + [("b", "a")] * 10 + [("b", "b")] * 15
        self.assertAlmostEqual(R.kappa(pairs), 0.4, places=6)
        # AC1 by hand: pe = 2 * (0.55 * 0.45) / 1 = 0.495; (0.7 - 0.495) / 0.505
        self.assertAlmostEqual(R.ac1(pairs, ["a", "b"]), (0.7 - 0.495) / 0.505, places=6)
        self.assertIsNone(R.kappa([("a", "a")] * 3))

    def test_c0_rule(self):
        self.assertEqual(R.c0_label({"final_context_level": "C2", "final_label": "DIRECT_SUPPORT"}), "CONTEXT_REQUIRED")
        self.assertEqual(R.c0_label({"final_context_level": "C0", "final_label": "RELATED_ONLY"}), "RELATED_ONLY")
        self.assertEqual(R.c0_label({"final_context_level": "C0", "final_label": ""}), R.INVALID)


@unittest.skipUnless(HUMAN.exists(), "human labels not present")
class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.human = R.read_human(HUMAN)
        self.labels = {c: synth_labels(self.human, SYNTH[c]) for c in R.CONDITIONS}
        self.tmp = tempfile.TemporaryDirectory()
        self.model = Path(self.tmp.name) / "summary.csv"
        write_summary(self.model, self.labels)

    def tearDown(self):
        self.tmp.cleanup()

    def test_gate_passes_on_study_counts(self):
        res = R.run(HUMAN, self.model)
        self.assertTrue(all(g["pass"] for g in res["reproduction_gate"].values()), res["reproduction_gate"])
        self.assertNotIn("stopped", res)
        m = res["conditions"]["M"]
        self.assertEqual(m["six_labels"]["agree"], 16)
        self.assertEqual(m["level1_three_way"]["n"], 41)
        self.assertEqual(m["level2_support"]["n"], 33)
        self.assertEqual(m["model_challenges_labels"], 6)
        self.assertEqual(res["conditions"]["D"]["model_challenges_labels"], 5)
        # Level-1 agreement is never below six-label agreement.
        for c in R.CONDITIONS:
            r = res["conditions"][c]
            self.assertGreaterEqual(r["level1_three_way"]["agree"], r["six_labels"]["agree"])
        lo, hi = m["level1_three_way"]["kappa_bootstrap95"]
        self.assertLessEqual(lo, m["level1_three_way"]["kappa"])
        self.assertGreaterEqual(hi, m["level1_three_way"]["kappa"])

    def test_gate_stops_on_other_counts(self):
        first = sorted(self.labels["M"])[0]
        self.labels["M"][first] = "NO_SUPPORT" if self.human[first] != "NO_SUPPORT" else "CHALLENGES"
        write_summary(self.model, self.labels)
        res = R.run(HUMAN, self.model)
        if res["reproduction_gate"]["M"]["agree"] != 16 or round(res["reproduction_gate"]["M"]["kappa"], 3) != 0.226:
            self.assertIn("stopped", res)
            self.assertNotIn("conditions", res)

    def test_jsonl_input_matches_csv(self):
        j = Path(self.tmp.name) / "judgments.jsonl"
        with self.model.open(encoding="utf-8") as f, j.open("w", encoding="utf-8") as g:
            for row in csv.DictReader(f):
                g.write(json.dumps(row) + "\n")
        a, b = R.run(HUMAN, self.model), R.run(HUMAN, j)
        self.assertEqual(a["conditions"], b["conditions"])


if __name__ == "__main__":
    unittest.main()
