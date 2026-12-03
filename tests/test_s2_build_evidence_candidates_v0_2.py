"""Synthetic-only integrity tests for the S2 v0.2 exact-span candidate builder."""
import csv
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "src/data/s2_build_evidence_candidates_v0_2.py"
spec = importlib.util.spec_from_file_location("s2builder", MOD)
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)


class CandidatesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.normalized = self.root / "normalized"
        self.normalized.mkdir()
        self.plan = self.root / "source_plan.csv"
        self.preflight = self.root / "preflight.json"
        self.rows = []
        for n in range(13):
            sid = f"plato_fixture_{n:02d}" if n < 10 else f"xenophon_fixture_{n:02d}"
            role = "TRAIN_EVIDENCE" if n < 8 else ("SFT_HELDOUT_EVAL_SOURCE" if n < 10 else "CROSS_TRADITION_REFERENCE_ONLY")
            mode = "narrative_manual" if n in (1, 2, 3) else ("speaker_label" if n < 10 else "reference_only")
            row = dict(source_id=sid, author="Plato" if n < 10 else "Xenophon", work=f"Work{n}",
                       tradition="Platonic" if n < 10 else "Xenophontic",
                       persona_sft_role=role, prior_dapt_role="DAPT_TRAIN", extraction_mode=mode)
            self.rows.append(row)
            if role == "TRAIN_EVIDENCE":
                text = ("First paragraph\ntext.\n\nSecond question?\n\nThird part.\n\nFourth part." if mode == "narrative_manual" else
                        "EUTHYPHRO: First.\nSOCRATES: What is X?\nEUTHYPHRO: It is Y.\nSOCRATES: Do you mean Z?\n")
                (self.normalized / f"{sid}.txt").write_text(text, encoding="utf-8")
        with self.plan.open("w", newline="", encoding="utf-8") as h:
            w = csv.DictWriter(h, fieldnames=list(self.rows[0]))
            w.writeheader()
            w.writerows(self.rows)
        sources = []
        for row in self.rows:
            sid = row["source_id"]
            item = {"source_id":sid,"role":row["persona_sft_role"],"mode":row["extraction_mode"],
                    "excluded_from_training_bank": row["persona_sft_role"] != "TRAIN_EVIDENCE"}
            if row["persona_sft_role"] == "TRAIN_EVIDENCE":
                item["normalized_source_sha256"] = b.digest((self.normalized / f"{sid}.txt").read_bytes())
            sources.append(item)
        self.preflight.write_text(json.dumps({"version":"S2_LEGACY_SOURCE_PREFLIGHT_V0_1",
            "status":"PREFLIGHT_COMPLETE_NOT_TRAINING_APPROVAL", "blockers":[],
            "source_plan_sha256":b.digest(self.plan.read_bytes()),"sources":sources}),encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def candidates(self):
        return b.build(self.root, self.plan, self.normalized, self.preflight)

    def test_exact_source_spans_including_whitespace(self):
        records, samples, manifest = self.candidates()
        self.assertGreater(len(records), 8)
        self.assertEqual(manifest["training_examples_created"], 0)
        for rec in records:
            text = (self.normalized / f"{rec['source_id']}.txt").read_text(encoding="utf-8")
            start, end = rec["source_start_char"], rec["source_end_char_exclusive"]
            self.assertEqual(text[start:end], rec["exact_source_excerpt"])
            self.assertEqual(b.hextext(rec["exact_source_excerpt"]), rec["excerpt_sha256"])
            self.assertEqual(rec["review_status"], "UNREVIEWED")
            self.assertFalse(rec["training_target_created"])
            self.assertIsNone(rec["family_id"])
        self.assertTrue(samples)

    def test_no_heldout_or_reference_leakage(self):
        records, _, manifest = self.candidates()
        self.assertEqual({r["source_id"] for r in records}, {r["source_id"] for r in self.rows[:8]})
        self.assertTrue(all(r["persona_sft_role"] == "TRAIN_EVIDENCE" for r in records))
        self.assertEqual([x["candidates"] for x in manifest["source_summary"][8:]], [0]*5)

    def test_detects_modified_normalized_file(self):
        source = self.normalized / f'{self.rows[0]["source_id"]}.txt'
        source.write_text(source.read_text() + ' alteration', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Normalized source changed"):
            self.candidates()

    def test_detects_modified_plan(self):
        with self.plan.open("a", encoding="utf-8") as h:
            h.write("\n")
        with self.assertRaisesRegex(ValueError, "source-plan SHA mismatch"):
            self.candidates()

    def test_rejects_nonpassing_preflight(self):
        obj = json.loads(self.preflight.read_text())
        obj["blockers"] = ["Known missing source"]
        self.preflight.write_text(json.dumps(obj))
        with self.assertRaisesRegex(ValueError, "Preflight not structurally clear"):
            self.candidates()

    def test_publishes_without_overwriting(self):
        records, samples, manifest = self.candidates()
        out = self.root / "results"
        b.publish(records, samples, manifest, out)
        self.assertEqual(len((out / "s2_evidence_candidates_v0_2.jsonl").read_text().splitlines()), len(records))
        with self.assertRaises(FileExistsError):
            b.publish(records, samples, manifest, out)
        self.assertEqual(len((out / "s2_evidence_candidates_v0_2.jsonl").read_text().splitlines()), len(records))

    def test_narrative_overlap_is_unassigned(self):
        records, _, _ = self.candidates()
        narr = [r for r in records if r["candidate_kind"] == "narrative_window"]
        self.assertGreater(len(narr),0)
        self.assertTrue(all(r["split"] == "UNASSIGNED" for r in narr))

    def test_speaker_context_is_exact_but_identity_unverified(self):
        records, _, _ = self.candidates()
        soc = [r for r in records if r["candidate_kind"] == "speaker_turn_context"]
        self.assertGreater(len(soc),0)
        self.assertTrue(all(r["speaker_identity_status"] == "UNVERIFIED" for r in soc))
        for rec in soc:
            self.assertIn("SOCRATES:",rec["exact_source_excerpt"])
            self.assertTrue(rec["source_start_char"] <= rec["socrates_turn_start_char"] < rec["socrates_turn_end_char_exclusive"])


if __name__ == "__main__":
    unittest.main()
