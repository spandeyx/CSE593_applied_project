"""Paired statistics against hand-computed values."""

from __future__ import annotations

import math
import unittest
from itertools import product

from runtime.stats import (
    bootstrap_ci,
    cohen_kappa,
    d_z,
    holm,
    min_wins_for_sign_test,
    paired_summary,
    sign_flip_test,
    sign_test,
)


class SignTestTest(unittest.TestCase):
    def test_known_values(self) -> None:
        self.assertAlmostEqual(sign_test(10, 2), 2 * (1 + 12 + 66) / 4096)  # 0.0386
        self.assertAlmostEqual(sign_test(9, 3), 2 * (1 + 12 + 66 + 220) / 4096)  # 0.146
        self.assertAlmostEqual(sign_test(9, 1), 2 * (1 + 10) / 1024)  # 0.0215
        self.assertAlmostEqual(sign_test(6, 0), 2 / 64)  # 0.03125
        self.assertAlmostEqual(sign_test(5, 0), 2 / 32)  # 0.0625
        self.assertEqual(sign_test(0, 0), 1.0)
        self.assertEqual(sign_test(3, 3), 1.0)

    def test_minimum_wins(self) -> None:
        self.assertEqual(min_wins_for_sign_test(12), 10)
        self.assertEqual(min_wins_for_sign_test(10), 9)
        self.assertEqual(min_wins_for_sign_test(6), 6)
        self.assertIsNone(min_wins_for_sign_test(5))


class SignFlipTest(unittest.TestCase):
    def test_equal_magnitudes_reduce_to_the_sign_test(self) -> None:
        for wins in range(13):
            diffs = [1.0] * wins + [-1.0] * (12 - wins)
            self.assertAlmostEqual(sign_flip_test(diffs), sign_test(wins, 12 - wins))

    def test_hand_computed(self) -> None:
        self.assertAlmostEqual(sign_flip_test([1, 2, 3]), 2 / 8)  # only all-plus and all-minus reach |6|
        self.assertAlmostEqual(sign_flip_test([1.0] * 12), 2 / 4096)
        self.assertEqual(sign_flip_test([0.0, 0.0]), 1.0)
        self.assertEqual(sign_flip_test([]), 1.0)

    def test_against_brute_force_on_shares(self) -> None:
        diffs = [1 / 3, -1 / 6, 0.5, 0.0, 1 / 3, 2 / 3, -1 / 3, 1 / 6]
        observed = abs(sum(diffs))
        hits = sum(abs(sum(s * d for s, d in zip(signs, diffs, strict=True))) >= observed - 1e-9
                   for signs in product((1, -1), repeat=len(diffs)))  # fmt: skip
        self.assertAlmostEqual(sign_flip_test(diffs), hits / 2 ** len(diffs))


class EffectSizeTest(unittest.TestCase):
    def test_bootstrap(self) -> None:
        diffs = [0.1, 0.2, 0.0, 0.3, -0.1, 0.2]
        a, b = bootstrap_ci(diffs)  # type: ignore[misc]
        self.assertEqual(bootstrap_ci(diffs), (a, b))  # fixed seed: repeatable
        self.assertLess(a, sum(diffs) / len(diffs))
        self.assertGreater(b, sum(diffs) / len(diffs))
        self.assertEqual(bootstrap_ci([0.25] * 5), (0.25, 0.25))
        self.assertIsNone(bootstrap_ci([]))

    def test_d_z(self) -> None:
        self.assertIsNone(d_z([0.2, 0.2, 0.2]))
        self.assertIsNone(d_z([0.2]))
        self.assertAlmostEqual(d_z([1.0, 2.0, 3.0]), 2.0)  # mean 2, sd 1

    def test_holm(self) -> None:
        adjusted = holm({"a": 0.01, "b": 0.04, "c": 0.03})
        self.assertAlmostEqual(adjusted["a"], 0.03)
        self.assertAlmostEqual(adjusted["c"], 0.06)
        self.assertAlmostEqual(adjusted["b"], 0.06)  # monotone: not below c
        self.assertEqual(holm({"x": 0.6, "y": 0.7})["x"], 1.0)

    def test_kappa(self) -> None:
        self.assertAlmostEqual(cohen_kappa([(True, True), (False, False)]), 1.0)  # type: ignore[arg-type]
        self.assertIsNone(cohen_kappa([(True, True), (True, True)]))
        self.assertIsNone(cohen_kappa([]))
        # 3 agree-yes, 1 agree-no, 1 disagree: po 0.8, pe 0.8*0.6+0.2*0.4 = 0.56 -> (0.8-0.56)/0.44
        pairs = [(True, True)] * 3 + [(False, False), (True, False)]
        self.assertAlmostEqual(cohen_kappa(pairs), (0.8 - 0.56) / 0.44)  # type: ignore[arg-type]


class PairedSummaryTest(unittest.TestCase):
    def test_counts_and_keys(self) -> None:
        before = {"A": 0.5, "B": 0.5, "C": 1.0}
        after = {"A": 1.0, "B": 0.5, "C": 0.5}
        s = paired_summary(before, after)
        self.assertEqual((s["wins"], s["ties"], s["losses"]), (1, 1, 1))
        self.assertEqual(s["scenarios"], ["A", "B", "C"])
        self.assertTrue(math.isclose(s["mean_difference"], 0.0, abs_tol=1e-12))
        self.assertEqual(s["p_sign_flip"], 1.0)
        with self.assertRaises(ValueError):
            paired_summary({"A": 1.0}, {"B": 1.0})


if __name__ == "__main__":
    unittest.main()
