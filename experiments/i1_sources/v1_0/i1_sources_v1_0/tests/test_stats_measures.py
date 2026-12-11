"""The I-1 statistics and retrieval measures, against values computed by hand or by brute force."""

from __future__ import annotations

import math
import unittest
from itertools import product

from i1eval import retrieval_eval as rv
from i1eval import stats


def brute_force_p(diffs):
    """Two-sided sign-flip p-value by full enumeration over all (including zero) differences."""
    observed = abs(sum(diffs))
    n = len(diffs)
    hits = sum(abs(sum(s * d for s, d in zip(signs, diffs, strict=True))) >= observed - 1e-12
               for signs in product((1, -1), repeat=n))  # fmt: skip
    return hits / 2**n


class RandomisationTests(unittest.TestCase):
    def test_no_differences(self):
        self.assertEqual(stats.randomisation_test([0, 0, 0])["p"], 1.0)

    def test_binary_outcomes_are_the_exact_sign_test(self):
        self.assertAlmostEqual(stats.randomisation_test([1] * 5)["p"], 2 / 32)
        # 8 wins, 2 losses: P(W <= 2) + P(W >= 8) for W ~ Bin(10, 1/2)
        self.assertAlmostEqual(stats.randomisation_test([1] * 8 + [-1] * 2 + [0] * 30)["p"], 112 / 1024)
        self.assertEqual(stats.randomisation_test([1] * 3 + [-1] * 3)["p"], 1.0)
        # 30 non-zero equal-size differences still take the exact (binomial) path
        r = stats.randomisation_test([1] * 20 + [-1] * 10)
        self.assertIn("exact", r["method"])
        self.assertAlmostEqual(r["p"], sum(math.comb(30, w) for w in range(31) if abs(2 * w - 30) >= 10) / 2**30)

    def test_zero_differences_do_not_change_p(self):
        for diffs in ([1, 1, -1, 1], [0.5, -0.25, 1.0, 0.75], [0.2, 0.2, 0.1]):
            with self.subTest(diffs=diffs):
                self.assertAlmostEqual(stats.randomisation_test([*diffs, 0, 0])["p"], brute_force_p(diffs))

    def test_unequal_differences_exact(self):
        diffs = [0.5, -0.25, 1.0, 0.75, -0.1, 0.3]
        r = stats.randomisation_test(diffs)
        self.assertEqual(r["method"], "exact")
        self.assertAlmostEqual(r["p"], brute_force_p(diffs))

    def test_monte_carlo_is_seeded_and_never_zero(self):
        diffs = [0.1 * (i % 7 + 1) for i in range(25)]
        a, b = stats.randomisation_test(diffs), stats.randomisation_test(diffs)
        self.assertEqual(a, b)
        self.assertTrue(a["method"].startswith("Monte Carlo"))
        self.assertAlmostEqual(a["p"], 1 / (stats.DRAWS + 1))  # all positive: only the observed pattern

    def test_paired(self):
        r = stats.paired([0, 1, 0, 1], [1, 1, 0, 0])
        self.assertEqual((r["wins"], r["ties"], r["losses"]), (1, 2, 1))
        self.assertEqual((r["before_mean"], r["after_mean"], r["mean_difference"]), (0.5, 0.5, 0.0))
        self.assertEqual(r["test"]["p"], 1.0)
        with self.assertRaises(ValueError):
            stats.paired([1], [1, 0])


class WilsonAndAccuracyTests(unittest.TestCase):
    def test_wilson(self):
        lo, hi = stats.wilson(0, 10)
        self.assertEqual(lo, 0.0)
        self.assertAlmostEqual(hi, 0.27753, places=5)
        lo, hi = stats.wilson(5, 10)
        self.assertAlmostEqual(lo, 0.23659, places=5)
        self.assertAlmostEqual(hi, 0.76341, places=5)
        self.assertIsNone(stats.wilson(0, 0))

    def test_balanced_accuracy(self):
        gold = [True, True, True, False, False]
        pred = [True, True, False, False, True]
        r = stats.balanced_accuracy(gold, pred)
        self.assertEqual(
            r["confusion"],
            {"unsupported_flagged": 1, "unsupported_passed": 1, "supported_passed": 2, "supported_flagged": 1},
        )
        self.assertAlmostEqual(r["balanced_accuracy"], (1 / 2 + 2 / 3) / 2)
        self.assertAlmostEqual(r["unsupported_precision"], 1 / 2)
        self.assertIsNone(stats.balanced_accuracy([True], [True])["balanced_accuracy"])


class KappaTests(unittest.TestCase):
    def test_two_by_two_by_hand(self):
        # 20 yes/yes, 5 yes/no, 10 no/yes, 15 no/no: observed 0.7, chance 0.5*0.6 + 0.5*0.4 = 0.5, kappa 0.4
        a = ["y"] * 25 + ["n"] * 25
        b = ["y"] * 20 + ["n"] * 5 + ["y"] * 10 + ["n"] * 15
        r = stats.cohen_kappa(a, b, ["y", "n"])
        self.assertAlmostEqual(r["observed"], 0.7)
        self.assertAlmostEqual(r["expected"], 0.5)
        self.assertAlmostEqual(r["kappa"], 0.4)
        self.assertEqual(r["table"], {"y": {"y": 20, "n": 5}, "n": {"y": 10, "n": 15}})

    def test_three_categories_against_the_formula(self):
        a = list("aabbbccca")
        b = list("abbbcccaa")
        r = stats.cohen_kappa(a, b, "abc")
        n = len(a)
        po = sum(x == y for x, y in zip(a, b, strict=True)) / n
        pe = sum(a.count(c) * b.count(c) for c in "abc") / n**2
        self.assertAlmostEqual(r["kappa"], (po - pe) / (1 - pe))

    def test_edges(self):
        self.assertEqual(stats.cohen_kappa(["x", "y"], ["x", "y"], ["x", "y"])["kappa"], 1.0)
        self.assertIsNone(stats.cohen_kappa(["x", "x"], ["x", "x"], ["x", "y"])["kappa"])  # chance agreement 1
        self.assertIsNone(stats.cohen_kappa([], [], ["x"])["kappa"])
        with self.assertRaises(ValueError):
            stats.cohen_kappa(["x"], ["z"], ["x", "y"])
        with self.assertRaises(ValueError):
            stats.cohen_kappa(["x"], [], ["x"])


class MeasureTests(unittest.TestCase):
    def test_measures(self):
        ranking = ["x", "g1", "y", "z", "g2"] + [f"r{i}" for i in range(20)]
        m = rv.measures(["g1", "g2"], ranking, primary=["x", "y", "z", "w"], given=["x", "g1"])
        self.assertEqual((m["hit4"], m["hit_given"]), (0.0, 1.0))
        self.assertAlmostEqual(m["mrr10"], 1 / 2)
        self.assertAlmostEqual(m["recall20"], 1.0)
        dcg = 1 / math.log2(3) + 1 / math.log2(6)
        self.assertAlmostEqual(m["ndcg10"], dcg / (1 + 1 / math.log2(3)))

    def test_measures_miss(self):
        m = rv.measures(["g"], [f"r{i}" for i in range(30)], primary=[], given=[])
        self.assertEqual(m, {"hit4": 0.0, "hit_given": 0.0, "mrr10": 0.0, "recall20": 0.0, "ndcg10": 0.0})

    def test_gold_beyond_rank_ten_counts_only_for_recall(self):
        ranking = [f"r{i}" for i in range(12)] + ["g"]
        m = rv.measures(["g"], ranking, primary=["g"], given=["g"])
        self.assertEqual((m["hit4"], m["mrr10"], m["ndcg10"], m["recall20"]), (1.0, 0.0, 0.0, 1.0))

    def test_history_for_a_follow_up(self):
        h = rv.history_for({"context": ["first?", "second?"]})
        self.assertEqual([m["role"] for m in h], ["user", "assistant", "user", "assistant"])
        self.assertEqual([m["content"] for m in h if m["role"] == "user"], ["first?", "second?"])
        self.assertEqual(rv.history_for({"context": []}), [])


class SummaryTests(unittest.TestCase):
    def fake(self):
        gold = {"items": [{"id": f"R{i:02d}", "kind": k, "query": f"q{i}?", "gold": ["g"]}
                          for i, k in enumerate(["famous", "paraphrase", "follow_up"] * 4, 1)]}  # fmt: skip

        def runner(hit: bool):
            def run(item):
                rank = ["g"] if hit or item["kind"] == "famous" else ["a"]
                rewrite = {"attempted": True, "query": "standalone?"} if item["kind"] == "follow_up" else None
                return {"ranking": rank, "primary": rank, "given": rank, "chars_given": 100, "rewrite": rewrite}

            return run

        runners = {c: runner(c == "hybrid_rewrite") for c in rv.CONFIGS}
        return gold, rv.evaluate(gold, runners, log=lambda _: None)

    def test_summary_and_report(self):
        gold, result = self.fake()
        s = result["summary"]
        self.assertEqual(s["n"], 12)
        self.assertAlmostEqual(s["means"]["frozen"]["hit4"], 4 / 12)
        self.assertAlmostEqual(s["means"]["hybrid_rewrite"]["hit4"], 1.0)
        p = s["primary_test"]
        self.assertEqual((p["wins"], p["losses"]), (8, 0))
        self.assertAlmostEqual(p["test"]["p"], 2 / 2**8)
        self.assertEqual(set(s["secondary_tests"]), set(rv.SECONDARY))
        self.assertTrue(all("p_holm" in t for t in s["secondary_tests"].values()))
        self.assertEqual(list(s["ladder_descriptive"]), ["R1 vs R0", "R2 vs R1", "R3 vs R2", "R4 vs R3"])
        self.assertEqual(s["rewrite_descriptive"]["hit4"]["n"], 4)
        result["identity"] = {
            "configs": list(rv.CONFIGS),
            "protocol_sha256": "p" * 64,
            "gold_sha256": "g" * 64,
            "git": {"commit": "c" * 40, "clean": True},
        }
        text = rv.report(result, gold)
        self.assertIn("## Primary test: Hit@4, R4 against R0", text)
        self.assertIn("## Means over the 12 questions", text)
        self.assertIn("(bootstrap 95% [+", text)
        self.assertIn('R03: "q3?" -> "standalone?"', text)

    def test_no_primary_test_without_r4(self):
        gold, result = self.fake()
        rows = [r for r in result["rows"] if r["config"] != "hybrid_rewrite"]
        s = rv.summarise(gold, rows, [c for c in rv.CONFIGS if c != "hybrid_rewrite"])
        self.assertNotIn("primary_test", s)
        self.assertNotIn("rewrite_descriptive", s)


if __name__ == "__main__":
    unittest.main()
