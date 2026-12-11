"""The checker evaluation: labels, agreement and reference, baselines, measures by origin and type, the choice."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from i1eval import checker_eval as ce


class Fake:
    """Support 0.9 unless the claim contains 'bad'."""

    def __init__(self, bad="bad"):
        self.bad = bad

    def score(self, pairs):
        return [0.1 if self.bad in c else 0.9 for _, c in pairs]


class FakeNLI(Fake):
    """Contradiction 0.8 if the claim contains 'not'."""

    def contradiction(self, pairs):
        return [0.8 if "not" in c else 0.1 for _, c in pairs]


CHECKERS = {"minicheck": Fake(), "factcg": Fake(bad="zzz"), "nli": FakeNLI()}
ALL_LABELS = {"L001": "SUPPORTED", "L002": "NOT_SUPPORTED", "L003": "CONTRADICTED", "L004": "NOT_A_CLAIM",
              "L005": "NOT_SUPPORTED"}  # fmt: skip
SUBSET = ["L001", "L002", "L003", "L005"]


def labels_file(path, labels):
    path.write_text(json.dumps({"labels": {k: {"label": v, "note": ""} for k, v in labels.items()}}))
    return path


def setup(tmp):
    """Items, key, pairs, constructed and subset files; L001-L004 natural (drafts 0, 1, 1, 2), L005 constructed."""
    items = [
        {"item": "L001", "premise": "A: x y z.", "claim": "x y z"},
        {"item": "L002", "premise": "A: x y z.", "claim": "bad q r"},
        {"item": "L003", "premise": "A: x y z.", "claim": "x not y bad"},
        {"item": "L004", "premise": "A: x y z.", "claim": "What?"},
        {"item": "L005", "premise": "A: x y z.", "claim": "x y bad swap"},
    ]
    key = {f"L00{i}": {"origin": "natural", "source_id": f"N00{i}"} for i in range(1, 5)}
    key["L005"] = {"origin": "constructed", "source_id": "C01"}
    pairs = [{"pair_id": f"N00{i}", "seen": [{"draft": i // 2, "system": "sources_v1"}]} for i in range(1, 5)]
    constructed = [{"item_id": "C01", "from_pair": "N001", "type": "speaker_swap", "claim": "x y bad swap"}]
    tmp = Path(tmp)
    (tmp / "items.jsonl").write_text("\n".join(json.dumps(x) for x in items))
    (tmp / "key.json").write_text(json.dumps(key))
    (tmp / "pairs.jsonl").write_text("\n".join(json.dumps(x) for x in pairs))
    (tmp / "constructed.jsonl").write_text("\n".join(json.dumps(x) for x in constructed))
    (tmp / "subset.json").write_text(json.dumps({"items": SUBSET}))
    return {
        "items_path": tmp / "items.jsonl",
        "key_path": tmp / "key.json",
        "pairs_path": tmp / "pairs.jsonl",
        "constructed_path": tmp / "constructed.jsonl",
    }


class SingleLabellerTests(unittest.TestCase):
    """The v1.0 design: the student labels every item."""

    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = setup(tmp)
            student = labels_file(Path(tmp) / "student.json", ALL_LABELS)
            result = ce.evaluate(**paths, checkers=CHECKERS, words=str.split, student_labels_path=student)
            self.assertEqual(result["reference"]["reference"], "student_all")
            self.assertIsNone(result["agreement"])
            s = result["summaries"]["student_all"]
            self.assertEqual((s["n_natural"], s["n_natural_unsupported"], s["n_constructed"]), (3, 2, 1))
            self.assertEqual(s["natural"]["minicheck"]["balanced_accuracy"], 1.0)
            self.assertEqual(s["natural"]["factcg"]["balanced_accuracy"], 0.5)
            self.assertEqual(s["natural"]["accept_all"]["balanced_accuracy"], 0.5)
            self.assertEqual(s["constructed"]["minicheck"]["speaker_swap"]["flagged"], 1)
            self.assertEqual(s["constructed"]["factcg"]["speaker_swap"]["flagged"], 0)
            self.assertEqual(s["nli_contradiction"]["flagged"], 1)
            self.assertEqual(result["choice"]["runtime_checker"], "minicheck")
            self.assertEqual(set(result["timing"]), {"minicheck", "factcg"})
            self.assertEqual(result["timing"]["minicheck"]["answers"], 3)  # every natural item, labels aside
            self.assertEqual(len(result["rows"]), 5)
            self.assertEqual(result["rows"][0]["systems"], ["sources_v1"])
            out = ce.write(result, Path(tmp))
            self.assertIn("**Runtime checker:** minicheck", (out / "checker_report.md").read_text())

    def test_unlabelled_items_stop_the_evaluation(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = setup(tmp)
            student = labels_file(Path(tmp) / "student.json", {k: v for k, v in ALL_LABELS.items() if k != "L002"})
            with self.assertRaisesRegex(ValueError, "no label"):
                ce.evaluate(**paths, checkers={}, words=str.split, student_labels_path=student, speed=False)

    def test_unknown_label_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = labels_file(Path(tmp) / "x.json", {"L001": "MAYBE"})
            with self.assertRaisesRegex(ValueError, "Unknown labels"):
                ce.read_labels(path)


class TwoLabellerTests(unittest.TestCase):
    """PROTOCOL_v1_1.md section 7: the student's subset, ChatGPT on all items, kappa decides the reference."""

    def run_eval(self, tmp, chatgpt_labels, student_labels=None):
        paths = setup(tmp)
        student = labels_file(Path(tmp) / "student.json", student_labels or {k: ALL_LABELS[k] for k in SUBSET})
        chatgpt = labels_file(Path(tmp) / "chatgpt.json", chatgpt_labels)
        return ce.evaluate(**paths, checkers=CHECKERS, words=str.split, student_labels_path=student,
                           chatgpt_labels_path=chatgpt, subset_path=Path(tmp) / "subset.json")  # fmt: skip

    def test_agreement_above_threshold_uses_chatgpt(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_eval(tmp, ALL_LABELS)
            self.assertEqual(result["agreement"]["three_categories"]["kappa"], 1.0)
            self.assertEqual(result["reference"]["reference"], "chatgpt_all")
            self.assertEqual(set(result["summaries"]), {"chatgpt_all", "student_subset"})
            self.assertEqual(result["summaries"]["chatgpt_all"]["n_natural"], 3)
            self.assertEqual(result["summaries"]["student_subset"]["n_natural"], 3)
            self.assertEqual(result["choice"]["runtime_checker"], "minicheck")
            self.assertIsNone(result["rows"][3]["student_label"])  # L004 is not in the subset
            text = ce.report(result)
            self.assertIn("Reference labels: **chatgpt_all**", text)
            self.assertIn("## Agreement on the student subset", text)
            self.assertLess(text.index("## Labels: chatgpt_all (reference)"), text.index("## Labels: student_subset"))

    def test_low_agreement_keeps_the_student(self):
        with tempfile.TemporaryDirectory() as tmp:
            chatgpt = {**ALL_LABELS, "L002": "SUPPORTED", "L003": "SUPPORTED"}
            result = self.run_eval(tmp, chatgpt)
            # student S U U U, ChatGPT S S S U: observed 0.5, chance 0.375 -> kappa 0.2
            self.assertAlmostEqual(result["agreement"]["three_categories"]["kappa"], 0.2)
            self.assertEqual(result["reference"]["reference"], "student_subset")
            # ChatGPT's labels have no unsupported natural item, so its BAcc is undefined; the choice is the student's
            self.assertIsNone(result["summaries"]["chatgpt_all"]["choice"]["runtime_checker"])
            self.assertEqual(result["choice"]["runtime_checker"], "minicheck")

    def test_missing_labels_stop_the_evaluation(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(ValueError, "no label"):
            self.run_eval(tmp, {k: v for k, v in ALL_LABELS.items() if k != "L004"})
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(ValueError, "no label"):
            self.run_eval(tmp, ALL_LABELS, student_labels={"L001": "SUPPORTED"})

    def test_chatgpt_labels_need_the_subset(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = setup(tmp)
            labels = labels_file(Path(tmp) / "l.json", ALL_LABELS)
            with self.assertRaisesRegex(ValueError, "subset"):
                ce.evaluate(**paths, checkers={}, words=str.split, student_labels_path=labels,
                            chatgpt_labels_path=labels, speed=False)  # fmt: skip

    def test_reference_rule_edges(self):
        def agree(kappa):
            return {"three_categories": {"kappa": kappa}}

        self.assertEqual(ce.reference(agree(0.61))["reference"], "chatgpt_all")
        self.assertEqual(ce.reference(agree(0.60))["reference"], "student_subset")  # "above 0.60"
        self.assertEqual(ce.reference(agree(None))["reference"], "student_subset")


class UnitTests(unittest.TestCase):
    def test_lexical_overlap(self):
        self.assertEqual(ce.lexical_overlap("a b c", "a b d e", str.split), 0.5)
        self.assertEqual(ce.lexical_overlap("a", "", str.split), 1.0)

    def test_collapse(self):
        self.assertEqual([ce.collapse(x) for x in ("SUPPORTED", "NOT_SUPPORTED", "CONTRADICTED", "NOT_A_CLAIM")],
                         ["SUPPORTED", "UNSUPPORTED", "UNSUPPORTED", "NOT_A_CLAIM"])  # fmt: skip

    def test_choice_rule(self):
        nat = {"minicheck": {"balanced_accuracy": 0.70}, "factcg": {"balanced_accuracy": 0.719}}
        self.assertEqual(ce.choose(["minicheck", "factcg"], nat)["runtime_checker"], "minicheck")
        nat["factcg"]["balanced_accuracy"] = 0.721
        self.assertEqual(ce.choose(["minicheck", "factcg"], nat)["runtime_checker"], "factcg")
        nat["factcg"]["balanced_accuracy"] = None
        self.assertIsNone(ce.choose(["minicheck", "factcg"], nat)["runtime_checker"])


if __name__ == "__main__":
    unittest.main()
