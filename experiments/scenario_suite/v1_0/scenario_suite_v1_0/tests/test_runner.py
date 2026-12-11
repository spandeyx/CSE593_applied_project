"""The runner end to end with the demo's own Conversation on fake models: run, determinism, review, analysis."""

from __future__ import annotations

import contextlib
import csv
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

from runtime import cli, review, systems
from runtime.fingerprint import REPO_ROOT
from runtime.suite import SUITE_DIR

APP_DIR = REPO_ROOT / "apps" / "voice_demo_v1_0"
sys.path.insert(0, str(APP_DIR))
sys.path.insert(0, str(APP_DIR / "tests"))

from fakes import FakeBackend, FakeGroundedEngine  # noqa: E402

from avatar_demo.conversation import Conversation  # noqa: E402

DEV_FILE = SUITE_DIR / "scenarios" / "dev_smoke_v1_0.json"
CITED = {
    "answer": "Crito says people will think he cared more for money than for his friend [E1].",
    "sources": [
        {
            "passage_id": "plato_crito_jowett_gutenberg_1657__p00027",
            "marker": "E1",
            "work": "Crito",
            "speaker": "CRITO",
            "excerpt": "people who do not know you and me will believe that I might have saved you",
        }
    ],
}


class FakeSystem:
    """The demo's Conversation with scripted fake models: fully deterministic."""

    name = "fake"

    def __init__(self, device: str | None = None, hash_weights: bool = True):
        self.hash_weights = hash_weights

    def identity(self) -> dict[str, Any]:
        return {"name": self.name, "weights": None}

    def new_session(self, mode: str, log_dir: Path, label: str) -> Conversation:
        backend = FakeBackend(outputs=[{"raw": "Is that so? What do you mean by fear?"}, {"raw": "Let us look again."}])
        engine = FakeGroundedEngine(script=[CITED])
        conv = Conversation(
            backend,
            "System.",
            log_path=Path(log_dir) / f"{label}.jsonl",
            voice_style="Speak briefly.",
            voice_reminder="Short.",
            grounded_engine=engine,
        )
        conv.set_voice_mode(True)
        conv.set_answers(mode)
        return conv


def call(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(["--scenario-file", str(DEV_FILE), *argv])
    return code, out.getvalue(), err.getvalue()


class RunnerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        systems.SYSTEMS["fake"] = FakeSystem
        cls.tmp = Path(tempfile.mkdtemp())
        cls.runs = []
        for label in ("a", "b"):
            code, _, err = call("run", "--system", "fake", "--out-root", str(cls.tmp), "--label", label)
            assert code == 0, err
            cls.runs.append(next(cls.tmp.glob(f"fake__*__{label}")))

    @classmethod
    def tearDownClass(cls) -> None:
        systems.SYSTEMS.pop("fake", None)

    def rows(self, run: Path) -> list[dict[str, Any]]:
        return cli.read_jsonl(run / cli.TRANSCRIPT)

    def test_transcript_follows_the_scripts_and_records_the_turns(self) -> None:
        rows = self.rows(self.runs[0])
        self.assertEqual([(r["scenario_id"], r["turn"]) for r in rows], [
            ("C91", 1), ("C91", 2), ("C91", 3), ("S91", 1), ("S91", 2), ("K91", 1)])  # fmt: skip
        c91 = rows[0]
        self.assertEqual(
            (c91["mode"], c91["status"], c91["voice_mode"], c91["answers"]),
            ("conversation", "OK", True, "conversation"),
        )
        s91 = rows[3]
        self.assertEqual((s91["route"], s91["grounded"], s91["answers"]), ("source", True, "sources"))
        self.assertEqual(s91["sources"][0]["passage_id"], "plato_crito_jowett_gutenberg_1657__p00027")
        identity = json.loads((self.runs[0] / cli.IDENTITY).read_text(encoding="utf-8"))
        self.assertTrue(identity["run"]["completed"])
        self.assertEqual(identity["transcript_sha256"], cli.transcript_sha256(rows))
        self.assertTrue((self.runs[0] / "sessions" / "C91.jsonl").is_file())
        report = (self.runs[0] / "run_report.md").read_text(encoding="utf-8")
        self.assertIn("C91.t1.q (max_questions, primary): FAIL", report)  # two questions in the fake answer
        self.assertIn("S91.t1.c (cites_any, primary): pass", report)

    def test_identical_runs_are_the_same(self) -> None:
        code, out, _ = call("same", str(self.runs[0]), str(self.runs[1]))
        self.assertEqual(code, 0, out)
        self.assertTrue(json.loads(out)["same_transcript"])

    def test_tampered_transcript_is_refused(self) -> None:
        copy = self.tmp / "tampered"
        copy.mkdir()
        (copy / cli.IDENTITY).write_text((self.runs[1] / cli.IDENTITY).read_text(encoding="utf-8"), encoding="utf-8")
        text = (self.runs[1] / cli.TRANSCRIPT).read_text(encoding="utf-8").replace("Let us look again.", "Changed.")
        (copy / cli.TRANSCRIPT).write_text(text, encoding="utf-8")
        code, _, err = call("same", str(self.runs[0]), str(copy))
        self.assertEqual(code, 2)
        self.assertIn("transcript differs", err)

    def test_different_turns_are_listed(self) -> None:
        a = cli.load_run(self.runs[0])
        rows = [dict(r) for r in a[1]]
        rows[2]["answer"] = "Different."
        b = ({**a[0], "transcript_sha256": cli.transcript_sha256(rows)}, rows)
        result = cli.compare_runs(a, b)
        self.assertFalse(result["same_transcript"])
        self.assertEqual(result["differing_turns"], [{"scenario_id": "C91", "turn": 3, "fields": ["answer"]}])

    def test_official_analysis_refuses_development_runs(self) -> None:
        code, _, err = call("analyse", "--before", str(self.runs[0]), "--after", str(self.runs[1]),
                            "--before-repeat", str(self.runs[1]), "--out", str(self.tmp / "official"))  # fmt: skip
        self.assertEqual(code, 2)
        self.assertIn("model weights were not hashed", err)
        self.assertFalse((self.tmp / "official").exists())

    def test_review_and_development_analysis(self) -> None:
        rdir = self.tmp / "review"
        code, _, err = call("review-export", "--runs", str(self.runs[0]), str(self.runs[1]), "--out", str(rdir))
        self.assertEqual(code, 0, err)
        with (rdir / review.ANSWERS).open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        for row in rows:
            row["answer"] = "yes"
        with (rdir / review.ANSWERS).open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=review.FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        self.assertEqual(call("review-freeze", str(rdir))[0], 0)
        out_dir = self.tmp / "analysis"
        code, _, err = call("analyse", "--before", str(self.runs[0]), "--after", str(self.runs[1]),
                              "--before-repeat", str(self.runs[1]), "--review", str(rdir), "--development",
                              "--out", str(out_dir))  # fmt: skip
        self.assertEqual(code, 0, err)
        result = json.loads((out_dir / "analysis.json").read_text(encoding="utf-8"))
        self.assertFalse(result["official"])
        self.assertEqual(result["primary"]["n"], 2)  # C91 and S91 (K91 is a control)
        self.assertEqual(result["primary"]["mean_difference"], 0.0)
        self.assertTrue(result["determinism"]["same_transcript"])
        self.assertIn("Development analysis", (out_dir / "analysis.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
