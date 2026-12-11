"""The I-2 instrument: the planted file, matching, measures and the decision rule."""

from __future__ import annotations

import copy
import unittest

from i2eval import evaluate as ev
from i2eval import planted as pl
from i2eval.cli import run_dialogue

DIALOGUE = {
    "id": "X1",
    "topic": "test",
    "planted": "test",
    "turns": [
        {"partner": "", "user": "I think courage is having no fear.",
         "items": [{"id": "g1", "kinds": ["definition", "thesis"], "quotes": ["courage is having no fear"]}]},
        {"partner": "Is a reckless man, who has no fear, courageous?", "user": "No, he is just foolish.",
         "items": [{"id": "g2", "kinds": ["thesis"], "quotes": ["he is just foolish"]}],
         "decoys": ["a reckless man, who has no fear, courageous"]},
        {"partner": "So fearlessness is not enough for courage?", "user": "Yes, that's right.",
         "items": [{"id": "g3", "kinds": ["admission", "thesis"], "quotes": ["Yes, that's right"],
                    "asked": "fearlessness is not enough for courage"}]},
        {"partner": "What else is needed?", "user": "Maybe wisdom. I take back what I said first.",
         "items": [{"id": "g4", "kinds": ["hypothetical"], "quotes": ["Maybe wisdom"]},
                   {"id": "g5", "kinds": ["thesis"], "quotes": ["wisdom"], "optional": True}],
         "withdraws": ["g1"]},
    ],
    "tensions": [["g3", "g1"]],
    "arguable": [["g2", "g1"]],
}  # fmt: skip


def rec(cid, turn, kind, quote, asked="", status="active", withdrawn_turn=None):
    return {"id": cid, "turn": turn, "kind": kind, "quote": quote, "asked": asked, "proposition": "P.",
            "status": status, "withdrawn_turn": withdrawn_turn}  # fmt: skip


def tension(new, earlier, nli, listed):
    confirmed = nli is not None and nli >= 0.9
    return {"new": new, "earlier": earlier, "nli": nli, "model_listed": listed, "confirmed": confirmed}


def data_with(*dialogues):
    return {"version": pl.VERSION, "dialogues": list(dialogues)}


class PlantedTests(unittest.TestCase):
    def test_file_is_valid_and_separate(self):
        data = pl.load()
        self.assertTrue(pl.separation(data)["ok"])
        s = pl.summary(data)
        self.assertEqual((s["dialogues"], s["user_turns"]), (8, 42))
        self.assertGreaterEqual(s["tensions"], 4)

    def test_validation_errors(self):
        pl.validate(data_with(DIALOGUE))
        cases = []
        d = copy.deepcopy(DIALOGUE)
        d["turns"][0]["items"][0]["quotes"] = ["courage means no fear"]
        cases.append(d)
        d = copy.deepcopy(DIALOGUE)
        d["turns"][1]["decoys"] = ["a brave man"]
        cases.append(d)
        d = copy.deepcopy(DIALOGUE)
        d["tensions"] = [["g1", "g3"]]
        cases.append(d)
        d = copy.deepcopy(DIALOGUE)
        d["tensions"] = [["g4", "g1"]]  # hedged
        cases.append(d)
        d = copy.deepcopy(DIALOGUE)
        d["turns"][1]["items"][0]["id"] = "g1"
        cases.append(d)
        d = copy.deepcopy(DIALOGUE)
        d["turns"][1]["partner"] = ""
        cases.append(d)
        d = copy.deepcopy(DIALOGUE)
        d["turns"][0]["withdraws"] = ["g1"]
        cases.append(d)
        for i, case in enumerate(cases):
            with self.assertRaises(pl.PlantedError, msg=str(i)):
                pl.validate(data_with(case))


class MatchTests(unittest.TestCase):
    def test_words_and_cover(self):
        self.assertEqual(ev.words("Isn\u2019t it? Yes!"), {"isn't", "it", "yes"})
        self.assertEqual(ev.cover("courage is fear", "courage is having no fear"), 0.6)
        self.assertEqual(ev.cover("x", ""), 0.0)

    def test_admission_needs_the_partners_words(self):
        planted = {"quotes": ["Yes"], "asked": "fearlessness is not enough for courage"}
        self.assertGreater(ev.item_score(rec("c", 3, "admission", "Yes", "fearlessness is not enough"), planted), 0)
        self.assertEqual(ev.item_score(rec("c", 3, "admission", "Yes", "a reckless man"), planted), 0.0)
        self.assertGreater(ev.item_score(rec("c", 3, "thesis", "Yes"), planted), 0)  # no partner words to compare

    def test_one_to_one_best_first(self):
        planted = [{"id": "g1", "quotes": ["courage is having no fear"]}, {"id": "g2", "quotes": ["no fear"]}]
        recorded = [rec("c1", 1, "thesis", "no fear"), rec("c2", 1, "thesis", "courage is having no fear")]
        self.assertEqual(ev.match_turn(recorded, planted), {"c2": "g1", "c1": "g2"})
        self.assertEqual(ev.match_turn([rec("c1", 1, "thesis", "courage is having no fear")], planted), {"c1": "g1"})


class ScoreTests(unittest.TestCase):
    def run_score(self, items, tensions):
        runs = {"X1": {"record": {"items": items, "tensions": tensions, "extractions": []}, "plans": []}}
        return ev.summarise(data_with(DIALOGUE), runs, 0.9)

    def test_perfect_record(self):
        items = [
            rec("c1", 1, "definition", "courage is having no fear", status="withdrawn", withdrawn_turn=4),
            rec("c2", 2, "thesis", "he is just foolish"),
            rec("c3", 3, "admission", "Yes, that's right", "fearlessness is not enough for courage"),
            rec("c4", 4, "hypothetical", "Maybe wisdom"),
        ]
        r = self.run_score(items, [tension("c3", "c1", 0.95, False), tension("c2", "c1", 0.7, True)])
        self.assertEqual((r["precision"]["k"], r["precision"]["n"]), (4, 4))
        self.assertEqual((r["recall"]["k"], r["recall"]["n"]), (4, 4))
        self.assertEqual(r["kind"]["rate"], 1.0)
        self.assertEqual(r["hedges_kept"]["k"], 1)
        self.assertEqual(r["withdrawals"]["found"]["k"], 1)
        self.assertEqual(r["withdrawals"]["false"], 0)
        self.assertEqual(r["tensions"]["rules"]["runtime"], {"found": ["X1 g3 g1"], "false": 0, "arguable_raised": 0})
        self.assertEqual(r["tensions"]["rules"]["nli_0.5"]["arguable_raised"], 1)
        self.assertEqual(r["tensions"]["rules"]["model"], {"found": [], "false": 0, "arguable_raised": 1})
        self.assertEqual(r["tensions"]["rules"]["both"]["found"], [])
        self.assertEqual(r["attribution_errors"], 0)
        self.assertTrue(r["decision"]["record_on"])

    def test_errors_are_counted(self):
        items = [
            rec("c1", 1, "thesis", "courage is having no fear"),
            rec("c2", 2, "admission", "No", "a reckless man, who has no fear, courageous"),  # decoy taken as agreed
            rec("c3", 3, "hypothetical", "Yes, that's right", "fearlessness is not enough for courage"),  # false hedge
            rec("c4", 4, "thesis", "wisdom"),  # optional: neither true nor false
            rec("c5", 4, "thesis", "I take back what I said first"),
        ]
        r = self.run_score(items, [tension("c5", "c1", 0.95, True)])
        self.assertEqual((r["precision"]["k"], r["precision"]["n"]), (2, 4))
        self.assertEqual((r["recall"]["k"], r["recall"]["n"]), (2, 4))
        self.assertEqual(r["attribution_errors"], 1)
        self.assertEqual(r["false_hedges"]["k"], 1)
        self.assertEqual(r["withdrawals"]["found"]["k"], 0)
        self.assertEqual(r["tensions"]["rules"]["runtime"]["false"], 1)
        self.assertEqual([m["id"] for m in r["missed"]], ["g2", "g4"])
        self.assertEqual(r["by_turn"]["4"], {"required": 1, "recorded": 1, "matched": 0})
        self.assertFalse(r["decision"]["record_on"])
        self.assertEqual(
            r["decision"]["checks"], {"precision": False, "attribution_errors": True, "false_tensions": True}
        )

    def test_wrong_turn_does_not_match(self):
        r = self.run_score([rec("c1", 2, "thesis", "courage is having no fear")], [])
        self.assertEqual(r["precision"]["k"], 0)

    def test_grounding_and_extraction_counts(self):
        ex = {"turn": 1, "raw": "", "parsed": None, "error": "", "generated_tokens": 10, "reached_limit": False,
              "seconds": 2.0, "prompt_sha256": ""}  # fmt: skip
        dropped = [{"index": 2, "reason": "quote_not_in_user_turn"}, {"withdrawn": {}, "reason": "no_such_active_item"}]
        extractions = [
            {"extraction": ex, "applied": {"added": [{}, {}], "dropped": dropped}},
            {"extraction": ex | {"error": "parse: no JSON object", "reached_limit": True}},
        ]  # fmt: skip
        runs = {"X1": {"record": {"items": [], "tensions": [], "extractions": extractions}, "plans": [{"move": "A"}]}}
        r = ev.summarise(data_with(DIALOGUE), runs, 0.9)
        self.assertEqual((r["grounding"]["k"], r["grounding"]["n"]), (2, 3))
        self.assertEqual(r["drop_reasons"], {"no_such_active_item": 1, "quote_not_in_user_turn": 1})
        self.assertEqual(r["extraction"]["parse_failures"], 1)
        self.assertEqual(r["extraction"]["limit_hits"], 1)
        self.assertEqual(r["moves"], {"A": 1})


class RunnerTests(unittest.TestCase):
    def test_partner_message_and_turns_reach_the_controller(self):
        class Recorder:
            def __init__(self):
                self.calls = []

            def plan(self, user, turn, reminder):
                self.calls.append(("plan", user, turn, reminder))

                class P:
                    def record(self):
                        return {"move": "M"}

                return P()

            def after_answer(self, history, user):
                self.calls.append(("after", history[-1]["content"] if history else "", user))

            def wait(self):
                pass

            def record(self):
                return {"items": [], "tensions": [], "extractions": []}

        ctl = Recorder()
        out = run_dialogue(ctl, DIALOGUE)
        self.assertEqual(ctl.calls[0], ("plan", DIALOGUE["turns"][0]["user"], 1, None))
        self.assertEqual(ctl.calls[1], ("after", "", DIALOGUE["turns"][0]["user"]))
        self.assertEqual(ctl.calls[3], ("after", DIALOGUE["turns"][1]["partner"], DIALOGUE["turns"][1]["user"]))
        self.assertEqual([p["turn"] for p in out["plans"]], [1, 2, 3, 4])


if __name__ == "__main__":
    unittest.main()
