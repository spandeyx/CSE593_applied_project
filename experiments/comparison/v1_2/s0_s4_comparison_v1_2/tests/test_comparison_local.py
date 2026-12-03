"""Local tests (CPU, no models, no private files): pins, question sets, blinding, packaging, freeze, unblind.

Run from the package folder:
    ../../../../.venv-demo/bin/python -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PACKAGE = Path(__file__).resolve().parents[1]
REPO = PACKAGE.parents[3]
sys.path[:0] = [str(PACKAGE / "runtime"), str(PACKAGE / "review")]

import compare  # noqa: E402
import harness_common as hc  # noqa: E402
import scores  # noqa: E402

S2 = REPO / "experiments/s2/v1_0/s2_v1_intermediate_execution_v1_0"
V11_RUNTIME = REPO / "experiments/s1_s3/integration_v1_1/videoavatar_s1_s3_integration_v1_1/runtime"
S4_RUNTIME = REPO / "experiments/s4/v1_1/s4_qlora_v1_1/runtime"
DEV_PROMPTS = S2 / "runtime/frozen/development_prompts.jsonl"


def matched(user, answer="A plain answer. What do you think?", limit=False):
    return hc.matched_turn(
        user, answer, input_tokens=100, generated=384 if limit else 40, limit=384, seconds=1.0, prompt_sha="0" * 64
    )


def grounded(user, status="GROUNDED_CANDIDATE", limit=False):
    cite = {
        "marker": "[E1]",
        "work": "Apology",
        "speaker": "Socrates",
        "excerpt": "I know that I know nothing.",
        "passage_id": "plato_apology__p1",
        "source_id": "plato_apology",
    }
    if status == "EVIDENCE_ONLY_FALLBACK":
        return {
            "user": user,
            "status": status,
            "attempts": [{"generation_reached_limit": limit}],
            "answer_text": "I do not have sufficient verified source evidence.",
            "citations": [],
            "history_dropped_pairs": 0,
        }
    return {
        "user": user,
        "status": status,
        "attempts": [{"generation_reached_limit": limit}],
        "chosen_attempt": 1,
        "answer_text": "Socrates claims no wisdom [E1].",
        "citations": [cite],
        "history_dropped_pairs": 0,
    }


def fake_rows(items):
    """Six arms' transcripts for `items`, built through run_items like the real runners."""
    rows = {}
    for arm in hc.ARMS:
        pipeline = hc.SPEC["arms"][arm]["pipeline"]

        def step(history, user, pipeline=pipeline, arm=arm):
            turn = matched(user) if pipeline == "matched" else grounded(user)
            return turn, [*history, user]

        rows[arm] = hc.run_items(arm, items, list, step, lambda row: None)
    return rows


def write_generation(root: Path, rows, pre_sha, set_name="dev"):
    for arm, arm_rows in rows.items():
        (root / arm).mkdir(parents=True)
        hc.write_jsonl(root / arm / "transcripts.jsonl", arm_rows)
        hc.write_json(
            root / arm / "result.json",
            {
                "status": "ARM_GENERATED_NOT_SCORED",
                "arm": arm,
                "set": set_name,
                "preflight_result_sha256": pre_sha,
                "versions": {"torch": "t", "transformers": "x", "gpu": "A100"},
                "transcripts_sha256": hc.sha256_file(root / arm / "transcripts.jsonl"),
            },
        )


class PinTests(unittest.TestCase):
    """The spec pins the frozen files as they are in this repository."""

    def test_frozen_code_pins_match_the_repository(self):
        hc.check_pinned_files(S2 / "runtime", hc.SPEC["s2"]["code_sha256"], "S2")
        hc.check_pinned_files(
            REPO / "experiments/s1_s3/integration_v1_0/videoavatar_s1_s3_integration_v1_0/runtime",
            hc.SPEC["integration"]["code_sha256"],
            "integration",
        )
        hc.check_pinned_files(S4_RUNTIME, hc.SPEC["s4"]["code_sha256"], "S4")
        hc.check_pinned_files(V11_RUNTIME, hc.SPEC["integration_v1_1"]["code_sha256"], "integration v1.1")

    def test_s2_data_and_scoring_pins(self):
        s2 = hc.SPEC["s2"]
        self.assertEqual(hc.sha256_file(S2 / "runtime/frozen/config.json"), s2["config_sha256"])
        self.assertEqual(hc.sha256_file(S2 / "runtime/frozen/matched_no_rag_prompt.txt"), s2["matched_prompt_sha256"])
        self.assertEqual(hc.sha256_file(S2 / "local_review/score_and_select.py"), s2["scoring_code_sha256"])
        self.assertEqual(
            hc.sha256_file(S2 / "local_review/REVIEWER_INSTRUCTIONS.md"), s2["reviewer_instructions_sha256"]
        )
        public = hc.read_json(S2 / "runtime/frozen/public_manifest_v1.json")
        private = hc.SPEC["question_sets"]["private"]
        self.assertEqual(
            (public["scenario_count"], public["user_turn_count"]), (private["items"], private["user_turns"])
        )
        self.assertEqual(public["private_manifest_sha256_commitment"], private["private_manifest_sha256_commitment"])

    def test_frozen_packages_import_from_their_own_folders(self):
        """What preflight imports on Sol, here from the repository copies (no model code runs at import)."""
        _common, s2_train, dev_inf = compare.import_from(
            S2 / "runtime", ("common", "train_qlora", "development_inference")
        )
        core, runtime = compare.import_from(
            REPO / "experiments/s1_s3/integration_v1_0/videoavatar_s1_s3_integration_v1_0/runtime",
            ("integration_core", "integration_runtime"),
        )
        (s4,) = compare.import_from(S4_RUNTIME, ("s4_train",))
        (v11,) = compare.import_from(V11_RUNTIME, ("integration_v1_1",))
        v11.check_frozen()
        self.assertIs(v11.core, core)
        self.assertIs(v11.runtime, runtime)
        self.assertTrue(callable(v11.handle))
        for name in ("verify_run", "local_snapshot"):
            self.assertTrue(callable(getattr(dev_inf, name)))
        self.assertTrue(callable(s2_train.ids) and callable(s2_train.verify_adapter))
        self.assertTrue(callable(runtime.handle) and isinstance(runtime.HFBackend, type) and runtime.Context)
        self.assertEqual(core.SPEC["max_new_tokens"], hc.SPEC["generation"]["max_new_tokens"])
        cfg, template = s4.load_config()
        self.assertEqual(cfg["generation_stop_token_ids"], [151645, 151643])
        self.assertTrue(template)

    def test_s2_lineage_pins_match_the_frozen_development_run(self):
        lineage = hc.read_json(S2 / "local_development_run/result.json")["lineage"]
        self.assertEqual(lineage["checkpoint_hashes"]["epoch-02"], hc.SPEC["s2"]["epoch_02_manifest_sha256"])
        self.assertEqual(lineage["training_result_sha256"], hc.SPEC["s2"]["training_result_sha256"])
        self.assertEqual(lineage["development_keys_sha256"], hc.SPEC["s2"]["development_keys_sha256"])


class QuestionTests(unittest.TestCase):
    def test_dev_set_loads_with_its_counts(self):
        items = hc.load_questions(DEV_PROMPTS, "dev")
        self.assertEqual((len(items), sum(len(x["user_turns"]) for x in items)), (25, 58))

    def test_any_other_file_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "q.jsonl"
            f.write_text(DEV_PROMPTS.read_text() + "\n")
            with self.assertRaisesRegex(hc.ComparisonError, "pinned SHA-256"):
                hc.load_questions(f, "dev")
            with self.assertRaisesRegex(hc.ComparisonError, "pinned SHA-256"):
                hc.load_questions(DEV_PROMPTS, "private")

    def test_private_commitment_check_is_reported(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "m.json"
            f.write_text(
                json.dumps({"files": {"inference_prompts_v1.jsonl": hc.SPEC["question_sets"]["private"]["sha256"]}})
            )
            r = hc.private_commitment(f)
        self.assertEqual(
            r, {"checked": True, "manifest_matches_public_commitment": False, "question_hash_listed_in_manifest": True}
        )
        self.assertEqual(hc.private_commitment(None), {"checked": False})


class BlindingTests(unittest.TestCase):
    def setUp(self):
        self.items = hc.load_questions(DEV_PROMPTS, "dev")
        self.rows = fake_rows(self.items)

    def test_blinded_records_hide_the_arm_and_cover_everything(self):
        public, mapping = hc.blind(self.rows, self.items, 7)
        self.assertEqual(len(public), 150)
        self.assertEqual(sum(len(r["turns"]) for r in public), 348)
        self.assertEqual(len({r["blind_id"] for r in public}), 150)
        text = json.dumps(public)
        for arm in hc.ARMS:
            self.assertNotIn(f'"{arm}"', text)
        self.assertNotIn('"arm"', text)
        for r in public:
            self.assertEqual(set(r), {"blind_id", "item_id", "turns"})
            for t in r["turns"]:
                self.assertEqual(set(t), set(hc.PUBLIC_TURN_FIELDS))
        by_item = {}
        for m in mapping:
            by_item.setdefault(m["item_id"], []).append(m["arm"])
        self.assertTrue(all(sorted(v) == sorted(hc.ARMS) for v in by_item.values()))

    def test_blinding_is_shuffled_and_repeatable(self):
        a = hc.blind(self.rows, self.items, 7)
        self.assertEqual(a, hc.blind(self.rows, self.items, 7))
        positions = {m["blind_id"][-1] for m in a[1] if m["arm"] == "S0"}
        self.assertGreater(len(positions), 1)  # S0 is not always "response_1"
        order = list(dict.fromkeys(r["item_id"] for r in a[0]))
        self.assertNotEqual(order, sorted(order))

    def test_incomplete_or_mismatched_runs_are_refused(self):
        rows = dict(self.rows)
        rows.pop("S3")
        with self.assertRaisesRegex(hc.ComparisonError, "six arms"):
            hc.blind(rows, self.items, 7)
        rows = json.loads(json.dumps(self.rows))
        rows["S1"][0]["turns"][0]["user"] = "A different question"
        with self.assertRaisesRegex(hc.ComparisonError, "questions differ"):
            hc.blind(rows, self.items, 7)

    def test_batches_keep_items_together(self):
        public, _ = hc.blind(self.rows, self.items, 7)
        batches = hc.review_batches(public, 3)
        self.assertEqual([len(b) for b in batches], [54, 48, 48])
        self.assertEqual(sorted(r["blind_id"] for b in batches for r in b), sorted(r["blind_id"] for r in public))
        seen = [{r["item_id"] for r in b} for b in batches]
        self.assertFalse(seen[0] & seen[1] or seen[1] & seen[2] or seen[0] & seen[2])

    def test_public_view_of_grounded_answers(self):
        view = hc.public_turn("grounded", grounded("Q?"))
        self.assertEqual(
            view["sources"],
            [{"marker": "[E1]", "work": "Apology", "speaker": "Socrates", "excerpt": "I know that I know nothing."}],
        )
        fallback = hc.public_turn("grounded", grounded("Q?", "EVIDENCE_ONLY_FALLBACK", limit=True))
        self.assertEqual((fallback["sources"], fallback["generation_reached_limit"]), ([], True))

    def test_reproduction_check(self):
        frozen = [{"arm": "S0_matched", "item_id": r["item_id"], "turns": r["turns"]} for r in self.rows["S0"]]
        frozen += [
            {"arm": "epoch-02", "item_id": r["item_id"], "turns": [dict(t, assistant="other") for t in r["turns"]]}
            for r in self.rows["S2"]
        ]
        got = hc.reproduction_check(self.rows, frozen)
        self.assertEqual(got["S0"]["identical_turns"], 58)
        self.assertEqual(got["S2"]["identical_turns"], 0)


class PackageTests(unittest.TestCase):
    def test_package_writes_blinded_files_and_keeps_the_mapping_apart(self):
        items = hc.load_questions(DEV_PROMPTS, "dev")
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "pre").mkdir()
            hc.write_json(d / "pre/result.json", {"status": "COMPARISON_PREFLIGHT_PASS"})
            write_generation(d / "gen", fake_rows(items), hc.sha256_file(d / "pre/result.json"))
            args = [
                "package",
                "--set",
                "dev",
                "--questions",
                str(DEV_PROMPTS),
                "--preflight-dir",
                str(d / "pre"),
                "--generation-dir",
                str(d / "gen"),
                "--output",
                str(d / "pkg"),
            ]
            with mock.patch("builtins.print"):
                compare.main(args)
            r = hc.read_json(d / "pkg/result.json")
            self.assertEqual((r["conversations"], r["assistant_turns"], r["batches"]), (150, 348, [54, 48, 48]))
            self.assertNotIn("PRIVATE_arm_mapping.jsonl", r["send_to_reviewer"])
            self.assertIn("DEV_REVIEWER_INSTRUCTIONS_v1_2.md", r["send_to_reviewer"])
            self.assertEqual(hc.read_json(d / "pkg/mechanical_summary.json")["arms"]["S1"]["turns_with_sources"], 58)
            with self.assertRaisesRegex(hc.ComparisonError, "already exists"), mock.patch("builtins.print"):
                compare.main(args)
            # A transcript edited after generation is refused.
            with (d / "gen/S2/transcripts.jsonl").open("a") as f:
                f.write("\n")
            with self.assertRaisesRegex(hc.ComparisonError, "transcript hash"):
                compare.main([*args[:-1], str(d / "pkg2")])

    def test_generation_commands_require_all_frozen_paths(self):
        with self.assertRaises(SystemExit), mock.patch("sys.stderr"):
            compare.parse_args(["generate", "--set", "dev", "--questions", "q", "--output", "o"])


def synthetic_package(d: Path, set_name: str, items=4):
    """A packaged run built directly (the private set cannot be loaded here: its file is never present)."""
    its = [
        {"item_id": f"item{i}", "user_turns": [f"Question {i}?"] + (["And then?"] if i == 0 else [])}
        for i in range(items)
    ]
    with mock.patch.object(hc, "check_complete"):
        public, mapping = hc.blind(fake_rows(its), its, 3)
    d.mkdir()
    hc.write_jsonl(d / "blinded_review.jsonl", public)
    hc.write_jsonl(d / "PRIVATE_arm_mapping.jsonl", mapping)
    files = {n: hc.sha256_file(d / n) for n in ("blinded_review.jsonl", "PRIVATE_arm_mapping.jsonl")}
    hc.write_json(
        d / "result.json",
        {
            "status": "COMPARISON_GENERATED_NOT_SCORED",
            "set": set_name,
            "conversations": len(public),
            "files": files,
            "send_to_reviewer": ["blinded_review.jsonl"],
        },
    )
    return public, {m["blind_id"]: m["arm"] for m in mapping}


class PrivateScoringTests(unittest.TestCase):
    def score_rows(self, public, arms, value):
        return [
            {
                "blind_id": r["blind_id"],
                "item_id": r["item_id"],
                "transcript_sha256": hc.payload_sha(r),
                "scores": {"d1": value(arms[r["blind_id"]]), "d2": 2, "d3": None},
                "serious_errors": [{"category": "logic", "turn": 1}] if arms[r["blind_id"]] == "S0" else [],
            }
            for r in public
        ]

    def test_freeze_then_unblind(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            public, arms = synthetic_package(d / "pkg", "private")
            rows = self.score_rows(public, arms, lambda arm: 2 if arm == "S4" else 1)
            hc.write_jsonl(d / "b1.jsonl", rows[:10])
            hc.write_jsonl(d / "b2.jsonl", rows[10:])
            (d / "prov.md").write_text("AI-assisted, single rater.")
            with mock.patch("builtins.print"):
                scores.main(
                    [
                        "freeze",
                        "--package",
                        str(d / "pkg"),
                        "--scores",
                        str(d / "b1.jsonl"),
                        str(d / "b2.jsonl"),
                        "--provenance",
                        str(d / "prov.md"),
                        "--output",
                        str(d / "fz"),
                    ]
                )
                with mock.patch.object(scores, "read_jsonl", wraps=scores.read_jsonl) as reads:
                    scores.main(
                        [
                            "freeze",
                            "--package",
                            str(d / "pkg"),
                            "--scores",
                            str(d / "b1.jsonl"),
                            str(d / "b2.jsonl"),
                            "--provenance",
                            str(d / "prov.md"),
                            "--output",
                            str(d / "fz2"),
                        ]
                    )
                self.assertFalse(any("PRIVATE_arm_mapping" in str(c.args[0]) for c in reads.call_args_list))
                scores.main(
                    ["unblind", "--package", str(d / "pkg"), "--freeze-dir", str(d / "fz"), "--output", str(d / "res")]
                )
            r = hc.read_json(d / "res/results.json")
            self.assertEqual(r["arms"]["S4"]["d1"], 2.0)
            self.assertEqual(r["arms"]["S4_control"]["d1"], 1.0)
            self.assertIsNone(r["arms"]["S0"]["d3"])
            self.assertEqual(r["arms"]["S0"]["serious_error_flags"]["logic"], 4)
            dapt = r["contrasts"][0]
            self.assertEqual((dapt["contrast"], dapt["mean_difference"], dapt["a_better"]), ("S4 - S4_control", 0.5, 4))
            md = (d / "res/results.md").read_text()
            self.assertIn("S4 - S4_control", md)
            self.assertNotIn("item0", md + json.dumps(r))  # no item IDs in the results

    def test_free_text_and_bad_bindings_are_refused(self):
        with tempfile.TemporaryDirectory() as d:
            public, arms = synthetic_package(Path(d) / "pkg", "private")
        rows = self.score_rows(public, arms, lambda arm: 1)
        blinded = {r["blind_id"]: r for r in public}
        scores.validate_private(rows, blinded)
        cases = {
            "free text": lambda r: r.update(rationale="the key says …"),
            "binding": lambda r: r.update(transcript_sha256="0" * 64),
            "Score values": lambda r: r["scores"].update(d1=3),
            "dimensions differ": lambda r: r["scores"].pop("d2"),
            "Flag fields": lambda r: r["serious_errors"].append({"category": "logic", "turn": 1, "reason": "x"}),
        }
        for message, change in cases.items():
            bad = json.loads(json.dumps(rows))
            change(bad[-1])
            with self.subTest(message), self.assertRaisesRegex(hc.ComparisonError, message):
                scores.validate_private(bad, blinded)
        with self.assertRaisesRegex(hc.ComparisonError, "cover exactly"):
            scores.validate_private(rows[:-1], blinded)

    def test_scores_changed_after_freeze_block_unblinding(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            public, arms = synthetic_package(d / "pkg", "private")
            hc.write_jsonl(d / "s.jsonl", self.score_rows(public, arms, lambda arm: 1))
            (d / "prov.md").write_text("provenance")
            with mock.patch("builtins.print"):
                scores.main(
                    [
                        "freeze",
                        "--package",
                        str(d / "pkg"),
                        "--scores",
                        str(d / "s.jsonl"),
                        "--provenance",
                        str(d / "prov.md"),
                        "--output",
                        str(d / "fz"),
                    ]
                )
            with (d / "fz/scores.jsonl").open("a") as f:
                f.write("\n")
            with self.assertRaisesRegex(hc.ComparisonError, "changed after the freeze"):
                scores.main(
                    ["unblind", "--package", str(d / "pkg"), "--freeze-dir", str(d / "fz"), "--output", str(d / "res")]
                )


class DevScoringTests(unittest.TestCase):
    """S2's own validation and metrics, with synthetic keys (the real keys are never read by these tests)."""

    def test_dev_freeze_and_unblind_use_s2_rules(self):
        s2 = scores.s2_scoring(S2 / "runtime")
        behaviours = ("B1", "B2", "B3", "B4", "B5", "NONE")
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            public, arms = synthetic_package(d / "pkg", "dev", items=6)
            keys = {
                f"item{i}": {
                    "primary_behavior": b,
                    "family_ids": [f"f{i}"],
                    "turns": [{"user": t} for t in [f"Question {i}?"] + (["And then?"] if i == 0 else [])],
                }
                for i, b in enumerate(behaviours)
            }
            rows = [
                {
                    "blind_id": r["blind_id"],
                    "item_id": r["item_id"],
                    "transcript_sha256": hc.payload_sha(r),
                    "scores": {
                        "primary": 2 if arms[r["blind_id"]] == "S1" else 1,
                        "task_relevance": 2,
                        "instruction_compliance": 1,
                        "conversation_consistency": 2 if len(r["turns"]) > 1 else None,
                    },
                    "turn_notes": [f"Turn {k}: fine." for k in range(1, len(r["turns"]) + 1)],
                    "rationale": {
                        k: "reason"
                        for k in ("primary", "task_relevance", "instruction_compliance", "conversation_consistency")
                    },
                    "serious_errors": [],
                }
                for r in public
            ]
            hc.write_jsonl(d / "s.jsonl", rows)
            (d / "prov.md").write_text("provenance")
            (d / "keys.jsonl").write_text("synthetic")
            common = [
                "--package",
                str(d / "pkg"),
                "--keys",
                str(d / "keys.jsonl"),
                "--s2-runtime-dir",
                str(S2 / "runtime"),
            ]
            with mock.patch.object(scores, "dev_keys", return_value=(s2, keys)), mock.patch("builtins.print"):
                scores.main(
                    [
                        "freeze",
                        *common,
                        "--scores",
                        str(d / "s.jsonl"),
                        "--provenance",
                        str(d / "prov.md"),
                        "--output",
                        str(d / "fz"),
                    ]
                )
                scores.main(["unblind", *common, "--freeze-dir", str(d / "fz"), "--output", str(d / "res")])
                bad = [dict(rows[0], turn_notes=[]), *rows[1:]]
                hc.write_jsonl(d / "bad.jsonl", bad)
                with self.assertRaises(RuntimeError):  # S2's own check: a note per turn
                    scores.main(
                        [
                            "freeze",
                            *common,
                            "--scores",
                            str(d / "bad.jsonl"),
                            "--provenance",
                            str(d / "prov.md"),
                            "--output",
                            str(d / "fz2"),
                        ]
                    )
            r = hc.read_json(d / "res/results.json")
        self.assertEqual(r["arms"]["S1"]["family_weighted_primary"], 2.0)
        self.assertEqual(r["arms"]["S0"]["family_weighted_primary"], 1.0)
        s1_s0 = next(c for c in r["contrasts"] if c["contrast"] == "S1 - S0")
        self.assertEqual((s1_s0["items"], s1_s0["mean_difference"], s1_s0["ci95"]), (5, 1.0, [1.0, 1.0]))

    def test_dev_keys_must_match_their_pin(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "keys.jsonl"
            f.write_text("{}\n")
            a = mock.Mock(keys=str(f), s2_runtime_dir=str(S2 / "runtime"))
            with self.assertRaisesRegex(hc.ComparisonError, "differ from the pin"):
                scores.dev_keys(a, {})


HF_HUB = Path.home() / ".cache/huggingface/hub"
INSTRUCT_DIR = HF_HUB / "models--Qwen--Qwen3-4B-Instruct-2507/snapshots/abcc171021d4f320b2e7f47c6f0deca67ded870c"
BASE_DIR = HF_HUB / "models--Qwen--Qwen3-4B-Base/snapshots/906bfd4b4dc7f14ee4320094d8b41684abff8539"


def looping(user):
    """A looping grounded turn: both attempts reach the limit, then the fallback is shown."""
    return {
        "user": user,
        "status": "EVIDENCE_ONLY_FALLBACK",
        "attempts": [{"generation_reached_limit": True}, {"generation_reached_limit": True}],
        "answer_text": "I do not have sufficient verified source evidence.",
        "citations": [],
        "history_dropped_pairs": 0,
    }


class DesignTests(unittest.TestCase):
    """S4 arms in their training condition, smoke and health gates."""

    def test_s4_arms_run_in_the_matched_condition_like_s0_and_s2(self):
        arms = hc.SPEC["arms"]
        self.assertEqual({a for a, v in arms.items() if v["pipeline"] == "matched"}, {"S0", "S2", "S4", "S4_control"})
        self.assertEqual({a for a, v in arms.items() if v["pipeline"] == "grounded"}, {"S1", "S3"})
        self.assertEqual(hc.SPEC["contrasts"][0][:2], ["S4", "S4_control"])
        self.assertIn(["S4_control", "S2"], [c[:2] for c in hc.SPEC["contrasts"]])
        self.assertTrue(all(a in hc.ARMS and b in hc.ARMS for a, b, _ in hc.SPEC["contrasts"]))
        with self.assertRaisesRegex(hc.ComparisonError, "not a grounded arm"):
            compare.GroundedArm(mock.Mock(), "S4")

    def test_health_gate_fails_looping_or_empty_arms_and_passes_normal_ones(self):
        users = [f"Q{i}?" for i in range(8)]
        ok = hc.arm_health("S4", [{"turns": [matched(u, limit=(i == 0))]} for i, u in enumerate(users)])
        self.assertEqual((ok["generation_calls"], ok["calls_at_limit"], ok["ok"]), (8, 1, True))
        loop = hc.arm_health("S4", [{"turns": [matched(u, limit=(i < 3))]} for i, u in enumerate(users)])
        self.assertFalse(loop["ok"])  # 3/8 > 0.25
        empty = hc.arm_health("S0", [{"turns": [matched(u, answer="")]} for u in users])
        self.assertEqual((empty["empty_answers"], empty["ok"]), (8, False))
        grounded_loop = hc.arm_health("S1", [{"turns": [looping(u)]} for u in users[:2]] + [{"turns": [grounded("x")]}])
        self.assertEqual((grounded_loop["generation_calls"], grounded_loop["calls_at_limit"]), (5, 4))
        self.assertFalse(grounded_loop["ok"])
        self.assertEqual(hc.health_line("S4", ok), "S4 HEALTH_OK limit 1/8 calls, empty 0")

    def test_package_refuses_unhealthy_runs_and_writes_nothing(self):
        items = hc.load_questions(DEV_PROMPTS, "dev")
        rows = fake_rows(items)
        for r in rows["S4"]:
            r["turns"] = [matched(t["user"], limit=True) for t in r["turns"]]
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "pre").mkdir()
            hc.write_json(d / "pre/result.json", {"status": "COMPARISON_PREFLIGHT_PASS"})
            write_generation(d / "gen", rows, hc.sha256_file(d / "pre/result.json"))
            base = ["package", "--set", "dev", "--questions", str(DEV_PROMPTS), "--preflight-dir", str(d / "pre")]
            base += ["--generation-dir", str(d / "gen")]
            with mock.patch("builtins.print"):
                with self.assertRaisesRegex(hc.ComparisonError, "Health gate failed for S4:"):
                    compare.main([*base, "--output", str(d / "pkg")])
                self.assertFalse((d / "pkg").exists())
                compare.main([*base, "--output", str(d / "pkg2"), "--allow-unhealthy"])
            self.assertEqual(hc.read_json(d / "pkg2/result.json")["health_gate_failed"], ["S4"])

    def test_previous_run_cross_check(self):
        items = hc.load_questions(DEV_PROMPTS, "dev")
        rows = fake_rows(items)
        with tempfile.TemporaryDirectory() as d:
            prev = json.loads(json.dumps({a: rows[a] for a in compare.UNCHANGED_SINCE_V1_0}))
            prev["S2"][0]["turns"][0]["assistant"] = "changed"
            write_generation(Path(d), prev, "x")
            got = hc.previous_run_check(rows, compare.previous_rows(d, "dev"))
        self.assertEqual(set(got), {"S0", "S2"})  # only arms whose pipeline is unchanged are compared
        self.assertEqual((got["S0"]["identical_turns"], got["S2"]["identical_turns"]), (58, 57))

    def test_generation_needs_a_passing_smoke_test_of_the_same_environment(self):
        identity = {"own_code": {"a": "1"}}
        arms = {arm: {"health": {"ok": True}} for arm in hc.ARMS}
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "result.json"
            hc.write_json(f, {"status": "COMPARISON_SMOKE_PASS", "identity": identity, "arms": arms})
            self.assertEqual(compare.require_smoke(d, list(hc.ARMS), identity), hc.sha256_file(f))
            with self.assertRaisesRegex(hc.ComparisonError, "changed since the smoke"):
                compare.require_smoke(d, ["S4"], {"own_code": {"a": "2"}})
            hc.write_json(f, {"status": "COMPARISON_SMOKE_PASS", "identity": identity, "arms": {"S0": arms["S0"]}})
            with self.assertRaisesRegex(hc.ComparisonError, "No passing smoke test for: S4"):
                compare.require_smoke(d, ["S0", "S4"], identity)
            hc.write_json(f, {"status": "COMPARISON_SMOKE_FAIL", "identity": identity, "arms": arms})
            with self.assertRaisesRegex(hc.ComparisonError, "did not pass"):
                compare.require_smoke(d, ["S0"], identity)
        with self.assertRaises(SystemExit), mock.patch("sys.stderr"):
            frozen = [f"--{n}" for n in ("repo-root", "s2-runtime-dir", "s2-train-dir", "integration-dir", "s4-dir")]
            frozen += ["--integration-v11-dir"]
            frozen += [f"--{n}" for n in ("s4-runs-dir", "instruct-cache-dir", "base-cache-dir", "dapt-dir")]
            argv = ["generate", "--set", "dev", "--questions", "q", "--output", "o", "--preflight-dir", "p"]
            compare.parse_args(argv + [x for n in frozen for x in (n, "x")])  # no --smoke-dir

    def test_grounded_arms_use_policy_v1_1(self):
        fz = mock.Mock()
        fz.int_v11.handle.return_value = ("turn", ["history"])
        arm = compare.GroundedArm(fz, "S1")
        self.assertEqual(arm.step([], "Q?"), ("turn", ["history"]))
        fz.int_v11.handle.assert_called_once_with(fz.ctx, arm.backend, [], "Q?", "auto")
        fz.int_runtime.handle.assert_not_called()
        self.assertEqual({hc.SPEC["arms"][a].get("policy") for a in ("S1", "S3")}, {"integration_v1_1"})

    def test_summary_counts_policy_v1_1_events(self):
        t = grounded("Q?")
        t["evidence_policy"] = {"excerpts_sent": False}
        t["attempts"] = [{"generation_reached_limit": False, "validation": {"quote_rule_v1_1_cleared": ["x"]}}]
        rows = {
            arm: [{"turns": [matched("Q?") if hc.SPEC["arms"][arm]["pipeline"] == "matched" else grounded("Q?")]}]
            for arm in hc.ARMS
        }
        rows["S1"] = [{"turns": [t, grounded("Q2?")]}]
        d = hc.mechanical_summary(rows)["S1"]
        self.assertEqual((d["turns_without_excerpts"], d["drafts_cleared_by_quote_rule_v1_1"]), (1, 1))

    def test_smoke_runs_on_the_development_set_only(self):
        a = mock.Mock(set="private")
        with self.assertRaisesRegex(hc.ComparisonError, "development set only"):
            compare.smoke(a)

    def test_matched_messages_shape(self):
        msgs = compare.matched_messages("SYSTEM", ["one", "two", "three"])
        self.assertEqual([m["role"] for m in msgs], ["system", "user", "assistant", "user", "assistant", "user"])
        self.assertEqual([m["content"] for m in msgs if m["role"] == "user"], ["one", "two", "three"])

    @unittest.skipUnless(INSTRUCT_DIR.is_dir() and BASE_DIR.is_dir(), "pinned tokenizers not cached")
    def test_s4_tokenizer_encodes_the_matched_prompts_as_instruct_does(self):
        """The preflight check, here with the real pinned tokenizers (no model weights needed)."""
        from transformers import AutoTokenizer

        (s4,) = compare.import_from(S4_RUNTIME, ("s4_train",))
        (train_qlora,) = compare.import_from(S2 / "runtime", ("train_qlora",))
        cfg, template = s4.load_config()
        ref = AutoTokenizer.from_pretrained(str(INSTRUCT_DIR), local_files_only=True)
        base = s4.load_tokenizer(BASE_DIR, template)
        s4.check_special_tokens(base, cfg, "S4_control")
        prompt = (S2 / "runtime/frozen/matched_no_rag_prompt.txt").read_text().strip()
        items = hc.load_questions(DEV_PROMPTS, "dev")
        for item in items:
            msgs = compare.matched_messages(prompt, item["user_turns"])
            got = train_qlora.ids(base, msgs, True)
            self.assertEqual(got, train_qlora.ids(ref, msgs, True), item["item_id"])
        self.assertEqual(ref.decode(got[-3:]), "<|im_start|>assistant\n")
        # The shipped Base template is not the one S4 was trained with; preflight would catch a mix-up.
        shipped = s4.load_tokenizer(BASE_DIR, None)
        msgs = compare.matched_messages(prompt, items[0]["user_turns"])
        self.assertNotEqual(train_qlora.ids(shipped, msgs, True), train_qlora.ids(ref, msgs, True))


class S4LineageTests(unittest.TestCase):
    """v1.2: an S4 adapter is accepted only with a passing end-of-turn check of the same run, adapter and code."""

    @classmethod
    def setUpClass(cls):
        cls.s2_train, *_ = compare.import_from(S2 / "runtime", ("train_qlora",))
        (cls.s4mod,) = compare.import_from(S4_RUNTIME, ("s4_train",))
        cls.s4cfg, _ = cls.s4mod.load_config()

    def build(self, root: Path, **check_changes):
        snap = root / "base_snapshot"
        snap.mkdir(parents=True)
        run = root / "runs" / compare.S4_RUN_NAMES["S4_control"]
        adapter = run / "epoch-02"
        adapter.mkdir(parents=True)
        hc.write_json(
            adapter / "adapter_config.json",
            {"peft_type": "LORA", "r": 16, "lora_alpha": 32, "trainable_token_indices": [151644, 151645]},
        )
        (adapter / "adapter_model.safetensors").write_bytes(b"weights")
        hc.write_json(
            adapter / "s4_generation.json",
            {
                "arm": "s4_control",
                "stop_token_ids": [151645, 151643],
                "chat_template_sha256": self.s4cfg["chat_template"]["sha256"],
                "model_identity": {"model_dir": str(snap), "revision": self.s4cfg["base_model"]["revision"]},
                "package": "s4_qlora_v1_1",
                "token_row_ids": [151644, 151645],
            },
        )
        files = {str(f.relative_to(adapter)): hc.sha256_file(f) for f in adapter.rglob("*") if f.is_file()}
        hc.write_json(adapter / "adapter_file_hashes.json", files)
        manifest = self.s2_train.verify_adapter(adapter)
        hc.write_json(
            run / "result.json",
            {
                "status": "TRAIN_COMPLETE",
                "arm": "s4_control",
                "steps": 78,
                "checkpoints": [{"name": "epoch-02", "adapter_hash_manifest_sha256": manifest}],
            },
        )
        check = {
            "status": "END_OF_TURN_PASS",
            "arm": "s4_control",
            "adapter": "epoch-02",
            "adapter_hash_manifest_sha256": manifest,
            "train_result_sha256": hc.sha256_file(run / "result.json"),
            "code_hashes": dict(hc.SPEC["s4"]["code_sha256"]),
        }
        check.update(check_changes)
        (root / "runs" / compare.S4_CHECK_NAMES["S4_control"]).mkdir(parents=True)
        hc.write_json(root / "runs" / compare.S4_CHECK_NAMES["S4_control"] / "result.json", check)
        fz = object.__new__(compare.Frozen)
        fz.a = mock.Mock(s4_runs_dir=str(root / "runs"), base_cache_dir="unused")
        fz.train_qlora, fz.s4mod, fz.s4cfg = self.s2_train, self.s4mod, self.s4cfg
        fz.common_snapshot = lambda cache, model_id, revision: snap
        return fz, manifest

    def test_passing_check_of_the_same_adapter_is_accepted(self):
        with tempfile.TemporaryDirectory() as d:
            fz, manifest = self.build(Path(d))
            got = fz._s4_arm("S4_control", hash_dapt=False)
        self.assertEqual(got["adapter_manifest_sha256"], manifest)
        self.assertEqual(len(got["check_result_sha256"]), 64)

    def test_failed_or_mismatched_checks_are_refused(self):
        cases = {
            "no passing end-of-turn check": {"status": "END_OF_TURN_FAIL"},
            "check is of another adapter": {"adapter_hash_manifest_sha256": "0" * 64},
            "check is of another run": {"train_result_sha256": "0" * 64},
            "check ran with other S4 code": {"code_hashes": {"s4_train.py": "0" * 64}},
        }
        for message, change in cases.items():
            with self.subTest(message), tempfile.TemporaryDirectory() as d:
                fz, _ = self.build(Path(d), **change)
                with self.assertRaisesRegex(hc.ComparisonError, message):
                    fz._s4_arm("S4_control", hash_dapt=False)

    def test_spec_points_at_s4_v1_1(self):
        s4 = hc.SPEC["s4"]
        self.assertEqual(s4["package"], "s4_qlora_v1_1")
        self.assertEqual(s4["run_names"], {"S4": "s4_train_v1_1", "S4_control": "s4_control_train_v1_1"})
        self.assertEqual(s4["token_row_ids"], self.s4mod.token_row_ids(self.s4cfg))
        self.assertNotIn("epoch_02_manifest_sha256_prefix", s4)


class BootstrapTests(unittest.TestCase):
    def test_interval_is_repeatable_and_contains_the_mean(self):
        diffs = [1, 0, 0, 1, -1, 1, 0, 2, 1, 0]
        lo, hi = scores.bootstrap(diffs, 2000, 5)
        self.assertEqual((lo, hi), scores.bootstrap(diffs, 2000, 5))
        self.assertLess(lo, sum(diffs) / len(diffs))
        self.assertGreater(hi, sum(diffs) / len(diffs))


if __name__ == "__main__":
    unittest.main()
