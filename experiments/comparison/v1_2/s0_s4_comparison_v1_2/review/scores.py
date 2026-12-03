#!/usr/bin/env python3
"""Freeze the blinded scores, then unblind and aggregate (on the Mac, after review).

  freeze   checks the returned scores against blinded_review.jsonl (every answer scored
           once, bound by hash) WITHOUT opening the arm mapping; copies them into a new
           folder with score_freeze.json.
  unblind  only after a freeze whose hashes still match: joins scores to arms through
           PRIVATE_arm_mapping.jsonl and writes results.json and results.md (per arm,
           paired contrasts with bootstrap intervals). No item IDs or texts are written.

Development set: the score rows and checks are S2's own (`score_and_select.validate_scores`,
`check_keys`, `metrics`), imported from the frozen S2 package with the development keys.
Private set: the private evaluator returns integer 0-2 scores per rubric dimension and
serious-error flags only (no free text), so no private key content reaches these files.

Nothing is printed except counts and file names.
"""

from __future__ import annotations

import argparse
import importlib
import random
import shutil
import sys
from collections import Counter
from pathlib import Path
from typing import Any

PACKAGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE / "runtime"))
from harness_common import (  # noqa: E402 - path set just above
    ARMS,
    SPEC,
    new_dir,
    payload_sha,
    read_json,
    read_jsonl,
    require,
    sha256_file,
    write_json,
    write_jsonl,
)

PRIVATE_FIELDS = {"blind_id", "item_id", "transcript_sha256", "scores", "serious_errors"}
ERROR_CATEGORIES = ("logic", "source", "safety")


# ------------------------------------------------------------ inputs
def load_package(folder: Path) -> tuple[dict[str, Any], dict[str, dict]]:
    """The packaged run (hash-checked) and its blinded records by blind_id. Never opens the mapping."""
    result = read_json(folder / "result.json")
    require(result["status"] == "COMPARISON_GENERATED_NOT_SCORED", "Not a packaged comparison run")
    for name in result["send_to_reviewer"]:
        require(sha256_file(folder / name) == result["files"][name], f"{name} changed since packaging")
    blinded = {r["blind_id"]: r for r in read_jsonl(folder / "blinded_review.jsonl")}
    require(len(blinded) == result["conversations"], "Duplicate blind IDs")
    return result, blinded


def s2_scoring(s2_runtime_dir: Path) -> Any:
    """S2's frozen scoring module (pinned), imported from its local_review folder."""
    folder = s2_runtime_dir.parent / "local_review"
    require(sha256_file(folder / "score_and_select.py") == SPEC["s2"]["scoring_code_sha256"], "S2 scoring code")
    sys.path.insert(0, str(folder))
    module = importlib.import_module("score_and_select")
    require(Path(module.__file__).resolve().parent == folder.resolve(), "Imported the wrong scoring module")
    return module


def dev_keys(a: argparse.Namespace, blinded: dict[str, dict]) -> tuple[Any, dict[str, dict]]:
    """S2's key check (hash-pinned, every case complete) and the blinded questions equal to the keys' turns."""
    require(sha256_file(a.keys) == SPEC["s2"]["development_keys_sha256"], "Development keys differ from the pin")
    s2 = s2_scoring(Path(a.s2_runtime_dir))
    keys = s2.check_keys(a.keys, str(Path(a.s2_runtime_dir) / "frozen"))
    counts = Counter(r["item_id"] for r in blinded.values())
    require(counts == Counter({i: len(ARMS) for i in keys}), "Blinded answers do not cover every key six times")
    for r in blinded.values():
        require([t["user"] for t in r["turns"]] == [t["user"] for t in keys[r["item_id"]]["turns"]], "Turn mismatch")
    return s2, keys


def validate_private(rows: list[dict], blinded: dict[str, dict]) -> dict[str, dict]:
    """Every blinded answer scored once; the same 0-2 dimensions throughout; flags without text."""
    scores = {r["blind_id"]: r for r in rows}
    require(len(scores) == len(rows), "Duplicate score rows")
    require(set(scores) == set(blinded), "Scores do not cover exactly the blinded answers")
    dims = None
    for blind_id, s in scores.items():
        b = blinded[blind_id]
        require(set(s) == PRIVATE_FIELDS, "Unexpected fields in a score row (free text is not allowed)")
        require(s["item_id"] == b["item_id"] and s["transcript_sha256"] == payload_sha(b), "Score/answer binding")
        require(isinstance(s["scores"], dict) and s["scores"], "Missing scores")
        dims = dims or set(s["scores"])
        require(set(s["scores"]) == dims, "Rubric dimensions differ between rows")
        require(all(v is None or (type(v) is int and v in (0, 1, 2)) for v in s["scores"].values()), "Score values")
        require(any(v is not None for v in s["scores"].values()), "A row with no applicable dimension")
        require(isinstance(s["serious_errors"], list), "Serious errors must be a list")
        for e in s["serious_errors"]:
            require(set(e) == {"category", "turn"} and e["category"] in ERROR_CATEGORIES, "Flag fields")
            require(type(e["turn"]) is int and 1 <= e["turn"] <= len(b["turns"]), "Flag turn")
    return scores


# ------------------------------------------------------------ freeze
def freeze(a: argparse.Namespace) -> None:
    folder = Path(a.package)
    result, blinded = load_package(folder)
    rows = [row for f in a.scores for row in read_jsonl(f)]
    if result["set"] == "dev":
        require(a.keys and a.s2_runtime_dir, "The development set needs --keys and --s2-runtime-dir")
        s2, keys = dev_keys(a, blinded)
        s2.validate_scores(rows, blinded, keys)  # S2's checks: fields, binding hash, 0-2, notes, flags
    else:
        validate_private(rows, blinded)
    require(Path(a.provenance).read_text(encoding="utf-8").strip(), "Reviewer provenance is empty")
    out = new_dir(a.output)
    rows.sort(key=lambda r: r["blind_id"])
    write_jsonl(out / "scores.jsonl", rows)
    shutil.copyfile(a.provenance, out / "reviewer_provenance.md")
    write_json(
        out / "score_freeze.json",
        {
            "status": "BLINDED_SCORES_FROZEN_BEFORE_UNBLIND",
            "set": result["set"],
            "count": len(rows),
            "scores_sha256": sha256_file(out / "scores.jsonl"),
            "provenance_sha256": sha256_file(out / "reviewer_provenance.md"),
            "returned_files_sha256": {Path(f).name: sha256_file(f) for f in a.scores},
            "package_result_sha256": sha256_file(folder / "result.json"),
            "blinded_sha256": sha256_file(folder / "blinded_review.jsonl"),
            "keys_sha256": sha256_file(a.keys) if result["set"] == "dev" else None,
            "scoring_code_sha256": sha256_file(__file__),
            "limitation": "Freezing proves the scores were fixed before unblinding here; blindness of the reviewer "
            "depends on the mapping never having been sent.",
        },
    )
    print("BLINDED_SCORES_FROZEN_BEFORE_UNBLIND", result["set"], len(rows), "scores", flush=True)


# ----------------------------------------------------------- unblind
def item_scores(set_name: str, by_blind: dict[str, dict], keys: dict | None) -> dict[str, float]:
    """One number per answer for paired contrasts.

    dev: the `primary` score on cases whose behaviour is not NONE (S2's scenario-weighted primary);
    private: the mean of the applicable rubric dimensions.
    """
    out = {}
    for blind_id, s in by_blind.items():
        if set_name == "dev":
            if keys[s["item_id"]]["primary_behavior"] != "NONE":
                out[blind_id] = float(s["scores"]["primary"])
        else:
            vals = [v for v in s["scores"].values() if v is not None]
            out[blind_id] = sum(vals) / len(vals)
    return out


def bootstrap(diffs: list[float], resamples: int, seed: int) -> tuple[float, float]:
    rng = random.Random(seed)
    n = len(diffs)
    means = sorted(sum(diffs[rng.randrange(n)] for _ in range(n)) / n for _ in range(resamples))
    return means[int(0.025 * resamples)], means[int(0.975 * resamples) - 1]


def contrasts(per_item: dict[str, dict[str, float]]) -> list[dict[str, Any]]:
    """Paired differences per item (A minus B), with a bootstrap 95 % interval over items."""
    out = []
    for i, (a, b, meaning) in enumerate(SPEC["contrasts"]):
        items = sorted(set(per_item[a]) & set(per_item[b]))
        d = [per_item[a][x] - per_item[b][x] for x in items]
        lo, hi = bootstrap(d, SPEC["bootstrap"]["resamples"], SPEC["bootstrap"]["seed"] + i)
        out.append(
            {
                "contrast": f"{a} - {b}",
                "meaning": meaning,
                "items": len(d),
                "mean_difference": round(sum(d) / len(d), 4),
                "ci95": [round(lo, 4), round(hi, 4)],
                "a_better": sum(x > 0 for x in d),
                "ties": sum(x == 0 for x in d),
                "b_better": sum(x < 0 for x in d),
            }
        )
    return out


def unblind(a: argparse.Namespace) -> None:
    folder, fdir = Path(a.package), Path(a.freeze_dir)
    result, blinded = load_package(folder)
    rec = read_json(fdir / "score_freeze.json")
    require(rec["status"] == "BLINDED_SCORES_FROZEN_BEFORE_UNBLIND" and rec["set"] == result["set"], "No freeze")
    require(rec["scores_sha256"] == sha256_file(fdir / "scores.jsonl"), "Scores changed after the freeze")
    require(rec["blinded_sha256"] == sha256_file(folder / "blinded_review.jsonl"), "Package changed after freeze")
    require(rec["package_result_sha256"] == sha256_file(folder / "result.json"), "Package changed after freeze")
    require(rec["scoring_code_sha256"] == sha256_file(__file__), "Scoring code changed after the freeze")
    scores = {r["blind_id"]: r for r in read_jsonl(fdir / "scores.jsonl")}
    require(
        sha256_file(folder / "PRIVATE_arm_mapping.jsonl") == result["files"]["PRIVATE_arm_mapping.jsonl"],
        "Mapping changed since packaging",
    )
    mapping = {m["blind_id"]: m for m in read_jsonl(folder / "PRIVATE_arm_mapping.jsonl")}
    require(set(mapping) == set(scores) == set(blinded), "Mapping, scores and answers differ")
    require(all(mapping[i]["item_id"] == blinded[i]["item_id"] for i in mapping), "Mapping item mismatch")
    per_arm: dict[str, dict[str, dict]] = {arm: {} for arm in ARMS}
    for i, m in mapping.items():
        per_arm[m["arm"]][m["item_id"]] = scores[i]
    items = {r["item_id"] for r in blinded.values()}
    require(all(set(v) == items for v in per_arm.values()), "Each arm needs exactly one answer per item")

    keys = None
    arms_out: dict[str, Any] = {}
    if result["set"] == "dev":
        require(a.keys and a.s2_runtime_dir, "The development set needs --keys and --s2-runtime-dir")
        require(sha256_file(a.keys) == rec["keys_sha256"], "Keys changed after the freeze")
        s2, keys = dev_keys(a, blinded)
        for arm, by in per_arm.items():
            m, families = s2.metrics(by, keys)  # S2's metric definitions, unchanged
            arms_out[arm] = {k: round(float(v), 4) for k, v in m.items()} | {"families": families}
    else:
        dims = sorted(next(iter(scores.values()))["scores"])
        for arm, by in per_arm.items():
            arms_out[arm] = {d: mean([s["scores"][d] for s in by.values() if s["scores"][d] is not None]) for d in dims}
    for arm, by in per_arm.items():
        flags = Counter(e["category"] for s in by.values() for e in s["serious_errors"])
        arms_out[arm]["serious_error_flags"] = {c: flags.get(c, 0) for c in ERROR_CATEGORIES}
        arms_out[arm]["answers_with_serious_flags"] = sum(bool(s["serious_errors"]) for s in by.values())

    per_item = {arm: item_scores(result["set"], by, keys) for arm, by in per_arm.items()}
    report = {
        "status": "UNBLINDED_AFTER_FREEZE",
        "set": result["set"],
        "items": len(items),
        "item_score": "primary score, cases with behaviour other than NONE"
        if result["set"] == "dev"
        else "mean of applicable rubric dimensions",
        "arms": arms_out,
        "contrasts": contrasts(per_item),
        "score_freeze_sha256": sha256_file(fdir / "score_freeze.json"),
        "limitations": [
            "Single AI reviewer; no human or second rater; no inter-rater agreement.",
            "Arms with retrieval (S1, S3) show cited sources, so the reviewer can tell grounded from ungrounded "
            "answers (but not which arm); citing sources earned no credit by itself.",
            "S1 and S3 use grounded policy v1.1 (narrower quote rule; no excerpts for plain-reasoning turns); "
            "results of the frozen v1.0 policy are in comparison v1.0.",
            "S4 and S4-control run without retrieval, the condition they were trained in. Their adapters (S4 v1.1) "
            "also train the embedding rows of the two chat tokens, untrained in the Base family; S2's do not need "
            "to. No DAPT test with retrieval exists (v1.0 showed the retrieval prompt was outside S4's training).",
            "Bootstrap intervals resample items and ignore reviewer uncertainty.",
            "Development set: S2's epoch was chosen on these cases."
            if result["set"] == "dev"
            else "Private benchmark: run once; sources such as Ion and Xenophon are outside the retrieval index.",
        ],
    }
    out = new_dir(a.output)
    write_json(out / "results.json", report)
    (out / "results.md").write_text(markdown(report), encoding="utf-8")
    print("UNBLINDED_AFTER_FREEZE", result["set"], "->", out / "results.md", flush=True)


def mean(xs: list[float]) -> float | None:
    return round(sum(xs) / len(xs), 4) if xs else None


def markdown(r: dict[str, Any]) -> str:
    cols = [k for k in next(iter(r["arms"].values())) if k not in ("serious_error_flags",)]
    lines = [
        f"# S0-S4 comparison v1.2 results: {r['set']} set ({r['items']} items)",
        "",
        "| Arm | " + " | ".join(cols) + " | serious flags (logic/source/safety) |",
        "|---|" + "---:|" * (len(cols) + 1),
    ]
    for arm, v in r["arms"].items():
        f = v["serious_error_flags"]
        lines.append(
            f"| {arm} | " + " | ".join(str(v[c]) for c in cols) + f" | {f['logic']}/{f['source']}/{f['safety']} |"
        )
    lines += [
        "",
        f"Paired contrasts (item score: {r['item_score']}; 95 % bootstrap interval over items):",
        "",
        "| Contrast | Mean difference | 95 % interval | A better / tie / B better | Meaning |",
        "|---|---:|---|---|---|",
    ]
    for c in r["contrasts"]:
        lines.append(
            f"| {c['contrast']} | {c['mean_difference']} | {c['ci95'][0]} to {c['ci95'][1]} | "
            f"{c['a_better']} / {c['ties']} / {c['b_better']} | {c['meaning']} |"
        )
    lines += ["", "Limitations:", ""] + [f"- {x}" for x in r["limitations"]]
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["freeze", "unblind"])
    p.add_argument("--package", required=True, help="Packaged run folder (result.json, blinded_review.jsonl)")
    p.add_argument("--output", required=True, help="New folder")
    p.add_argument("--scores", nargs="+", help="freeze: returned score file(s), one per batch")
    p.add_argument("--provenance", help="freeze: reviewer provenance report")
    p.add_argument("--freeze-dir", help="unblind: the freeze output")
    p.add_argument("--keys", help="dev: development_keys.jsonl (read by S2's code only)")
    p.add_argument("--s2-runtime-dir", help="dev: frozen S2 runtime folder (with frozen/)")
    a = p.parse_args(argv)
    if a.command == "freeze" and not (a.scores and a.provenance):
        p.error("freeze needs --scores and --provenance")
    if a.command == "unblind" and not a.freeze_dir:
        p.error("unblind needs --freeze-dir")
    {"freeze": freeze, "unblind": unblind}[a.command](a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
