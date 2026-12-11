"""Blind review: the sheet hides the runs, answers are validated and frozen, unblinding maps them back."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from runtime import review
from runtime.suite import SuiteError, load_suite, score_run


def transcript(suite: dict, sids: list[str], answer: str, cite: bool) -> list[dict]:
    by_id = {s["id"]: s for s in suite["scenarios"]}
    rows = []
    for sid in sids:
        for n, t in enumerate(by_id[sid]["turns"], 1):
            sources = (
                [{"passage_id": "plato_apology_jowett_gutenberg_1656__p00073", "marker": "E1", "work": "Apology",
                  "speaker": "", "excerpt": "no evil can happen to a good man"}]
                if cite and by_id[sid]["mode"] == "sources"
                else []
            )  # fmt: skip
            rows.append(
                {"scenario_id": sid, "turn": n, "user": t["user"], "status": "OK", "answer": f"{answer} {sid} {n}",
                 "route": "source", "sources": sources, "mode": by_id[sid]["mode"]}
            )  # fmt: skip
    return rows


class ReviewTest(unittest.TestCase):
    def setUp(self) -> None:
        self.suite = load_suite()
        self.tmp = Path(tempfile.mkdtemp())
        self.dir = self.tmp / "review"
        self.runs = {
            "demo_v1_0__20261203T000000Z": transcript(self.suite, ["C01", "S07"], "Before.", cite=True),
            "demo_v1_1__20261206T000000Z": transcript(self.suite, ["C01", "S07"], "After.", cite=False),
        }
        meta = {k: {"fingerprint": "f" * 64} for k in self.runs}
        self.result = review.export(self.suite, self.runs, meta, self.dir, seed=7)

    def fill(self, value: str = "yes", skip: int | None = None) -> None:
        path = self.dir / review.ANSWERS
        with path.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        for i, row in enumerate(rows):
            row["answer"] = "" if i == skip else value
        with path.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=review.FIELDS)
            w.writeheader()
            w.writerows(rows)

    def test_sheet_hides_the_runs(self) -> None:
        sheet = (self.dir / review.SHEET).read_text(encoding="utf-8")
        for run_id in self.runs:
            self.assertNotIn(run_id, sheet)
        self.assertNotIn("demo_v1", sheet)
        self.assertNotIn("demo_v1", (self.dir / review.ANSWERS).read_text(encoding="utf-8"))
        self.assertIn("Passages this answer cites", sheet)

    def test_passage_line(self) -> None:
        line = review.passage_line(
            {"marker": "[E1]", "work": "Crito", "speaker": "CRITO", "excerpt": "CRITO:  Yes;\nthe meaning is clear."}
        )
        self.assertEqual(line, "[E1] Crito: \u201cCRITO: Yes; the meaning is clear.\u201d")
        line = review.passage_line({"marker": "E2", "work": "Apology", "speaker": "", "excerpt": "Wherefore, O judges"})
        self.assertEqual(line, "[E2] Apology: \u201cWherefore, O judges\u201d")
        line = review.passage_line({"marker": "", "work": "Meno", "speaker": "MENO", "excerpt": "Very true."})
        self.assertEqual(line, "Meno, MENO: \u201cVery true.\u201d")

    def test_items_and_uncited_support_questions(self) -> None:
        # C01 has one review question in each run; S07 has two support questions, asked only where cited.
        self.assertEqual(self.result["items"], 3)  # C01 x2, S07 (before) only
        self.assertEqual(self.result["questions"], 1 + 1 + 2)

    def test_freeze_validates(self) -> None:
        with self.assertRaises(SuiteError):
            review.freeze(self.dir)  # blank answers
        self.fill("maybe")
        with self.assertRaises(SuiteError):
            review.freeze(self.dir)
        self.fill("yes", skip=0)
        with self.assertRaises(SuiteError):
            review.freeze(self.dir)

    def test_dropped_row_is_rejected(self) -> None:
        self.fill("no")
        path = self.dir / review.ANSWERS
        lines = path.read_text(encoding="utf-8").splitlines()
        path.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
        with self.assertRaises(SuiteError):
            review.freeze(self.dir)

    def test_freeze_unblind_and_score(self) -> None:
        self.fill("YES")
        review.freeze(self.dir)
        with self.assertRaises(SuiteError):
            review.freeze(self.dir)  # once only
        result = review.unblind(self.dir)
        before = result["answers"]["demo_v1_0__20261203T000000Z"]
        after = result["answers"]["demo_v1_1__20261206T000000Z"]
        self.assertEqual(before, {"C01.t5.a": True, "S07.t1.s": True, "S07.t2.s": True})
        self.assertEqual(after, {"C01.t5.a": True})
        scores = score_run(self.suite, self.runs["demo_v1_1__20261206T000000Z"], after)
        self.assertFalse(scores["S07"]["checks"]["S07.t1.s"])  # no citation: no without review
        self.assertIsNotNone(scores["S07"]["primary_score"])
        self.assertEqual(set(result["off_script"]["demo_v1_0__20261203T000000Z"]), {"C01", "S07"})

    def test_tampering_after_freeze_is_detected(self) -> None:
        self.fill("no")
        review.freeze(self.dir)
        path = self.dir / review.ANSWERS
        path.write_text(path.read_text(encoding="utf-8").replace(",no", ",yes", 1), encoding="utf-8")
        with self.assertRaises(SuiteError):
            review.unblind(self.dir)

    def test_export_once_and_key_contents(self) -> None:
        with self.assertRaises(SuiteError):
            review.export(self.suite, self.runs, {}, self.dir)
        key = json.loads((self.dir / review.KEY).read_text(encoding="utf-8"))
        self.assertEqual(key["seed"], 7)
        self.assertEqual(sorted({v["run_id"] for v in key["items"].values()}), sorted(self.runs))

    def test_shuffle_depends_on_the_seed(self) -> None:
        orders = set()
        for seed in range(6):
            d = self.tmp / f"r{seed}"
            review.export(self.suite, self.runs, {}, d, seed=seed)
            key = json.loads((d / review.KEY).read_text(encoding="utf-8"))
            orders.add(tuple(v["run_id"][:9] + v["scenario_id"] for v in key["items"].values()))
        self.assertGreater(len(orders), 1)


if __name__ == "__main__":
    unittest.main()
