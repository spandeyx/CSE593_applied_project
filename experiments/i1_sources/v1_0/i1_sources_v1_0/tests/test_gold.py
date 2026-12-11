"""The retrieval gold set: structure, passages of the frozen index, separation from the I-3 test material."""

from __future__ import annotations

import copy
import json
import unittest

from i1eval import gold


def frozen_index() -> dict[str, dict]:
    """The frozen S1 index (passage ID -> document), loaded through the demo's pinned loader."""
    import sys

    sys.path.insert(0, str(gold.APP_DIR))
    from avatar_demo.config import DemoConfig
    from avatar_demo.grounded import load_frozen_modules

    cfg = DemoConfig()
    _, runtime, _ = load_frozen_modules(cfg.repo_root)

    class Ctx(runtime.Context):  # type: ignore[name-defined,misc]
        def verify_adapter(self) -> None:
            """S1 uses no adapter."""

    return dict(Ctx(str(cfg.repo_root), str(cfg.hf_cache)).by_id)


class GoldTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.gold = gold.load_gold()

    def test_structure(self) -> None:
        kinds = [x["kind"] for x in self.gold["items"]]
        self.assertEqual((kinds.count("famous"), kinds.count("paraphrase"), kinds.count("follow_up")), (15, 15, 10))
        self.assertEqual(len({x["work"] for x in self.gold["items"]}), 9)

    def test_gold_passages_are_in_the_index(self) -> None:
        gold.validate_against_index(self.gold, frozen_index())

    def test_separation_from_i3_and_development(self) -> None:
        report = gold.separation_report(self.gold)
        self.assertTrue(report["ok"], report)
        self.assertGreater(report["i3_test_passages"], 20)
        self.assertTrue(all(d is None or d > gold.I3_BUFFER for d in report["nearest_i3_distance"].values()))

    def test_rules_reject_bad_items(self) -> None:
        bad = copy.deepcopy(self.gold)
        bad["items"][0]["context"] = ["Earlier question?"]  # a famous item may not have a context
        with self.assertRaises(gold.GoldError):
            gold.validate_structure(bad)
        bad = copy.deepcopy(self.gold)
        bad["items"][3]["gold"].append("plato_meno_jowett_gutenberg_1643__p00001")  # two works
        with self.assertRaises(gold.GoldError):
            gold.validate_structure(bad)
        bad = copy.deepcopy(self.gold)
        bad["items"][1]["query"] = bad["items"][0]["query"]
        with self.assertRaises(gold.GoldError):
            gold.validate_structure(bad)

    def test_separation_detects_a_test_passage_and_a_repeated_turn(self) -> None:
        bad = copy.deepcopy(self.gold)
        bad["items"][0]["gold"] = ["plato_apology_jowett_gutenberg_1656__p00072"]  # an I-3 test passage
        suite = json.loads(gold.SUITE_FILE.read_text(encoding="utf-8"))
        bad["items"][1]["query"] = "  " + suite["scenarios"][0]["turns"][0]["user"].upper()
        report = gold.separation_report(bad)
        self.assertFalse(report["ok"])
        self.assertEqual(min(x["distance"] for x in report["too_close"]), 0)
        self.assertEqual(len(report["repeated_turns"]), 1)


if __name__ == "__main__":
    unittest.main()
