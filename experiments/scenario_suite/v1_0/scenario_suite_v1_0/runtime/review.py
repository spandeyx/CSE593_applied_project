"""Blind review of the review checks: export a sheet, freeze the answers, unblind them.

1. `export`: every (run, scenario) pair with review checks becomes one item, shown without the run's
   name, in an order shuffled with a random seed. The reviewer gets `review_sheet.md` and fills in
   `review_answers.csv` (yes/no per question, plus one off-script flag per item). The key that maps
   items to runs goes to `PRIVATE_arm_mapping_scenario_review.json` (ignored by git; the reviewer
   must not open it).
2. `freeze`: checks that every answer is yes or no and writes `review_frozen.json` with the hash of
   the answer file. Frozen answers are never changed.
3. `unblind`: maps the frozen answers back to runs, after checking that the sheet and the answers are
   the ones the key and the freeze recorded.

A review check whose turn cites no passage and that `needs_citations` is scored "no" by the suite
without review, so it does not appear on the sheet.
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
import secrets
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .suite import SuiteError, all_checks, cited_ids

SHEET = "review_sheet.md"
ANSWERS = "review_answers.csv"
KEY = "PRIVATE_arm_mapping_scenario_review.json"
FROZEN = "review_frozen.json"
OFF_SCRIPT = "OFF_SCRIPT"
FIELDS = ("item", "check_id", "turn", "question", "answer")
INSTRUCTIONS = "review/REVIEWER_INSTRUCTIONS_v1_0.md"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reviewable(scenario: dict[str, Any], turns: list[dict[str, Any]]) -> list[tuple[int, dict[str, Any]]]:
    """Review checks of one scenario that need the reviewer (not decided without review)."""
    out = []
    for n, c in all_checks(scenario):
        if c["kind"] != "review":
            continue
        if c.get("needs_citations") and not cited_ids(turns[n - 1]):
            continue
        out.append((n, c))
    return out


def passage_line(source: dict[str, Any]) -> str:
    """One cited passage on one line: marker, work, speaker (unless the excerpt starts with it), excerpt."""
    excerpt = " ".join(str(source.get("excerpt", "")).split())
    marker = str(source.get("marker", "")).strip("[]")
    speaker = str(source.get("speaker", ""))
    who = f", {speaker}" if speaker and not excerpt.startswith(f"{speaker}:") else ""
    return f"{f'[{marker}] ' if marker else ''}{source.get('work', '')}{who}: \u201c{excerpt}\u201d"


def _turn_markdown(n: int, row: dict[str, Any], questions: list[dict[str, Any]]) -> list[str]:
    lines = [f"**User (turn {n}):** {row['user']}", "", "**Socrates:**", ""]
    lines += [f"> {line}" if line else ">" for line in (row["answer"] or "(no answer)").splitlines()]
    lines.append("")
    if row.get("sources"):
        lines += ["Passages this answer cites:", ""]
        for s in row["sources"]:
            lines.append("- " + passage_line(s))
        lines.append("")
    for c in questions:
        lines += [f"- **Question {c['id']}** (about this reply): {c['question']}", ""]
    return lines


def export(
    suite: dict[str, Any],
    runs: dict[str, list[dict[str, Any]]],
    run_meta: dict[str, dict[str, Any]],
    out_dir: Path,
    seed: int | None = None,
) -> dict[str, Any]:
    """Write the blind sheet, the answer file and the private key for `runs` (run ID -> transcript)."""
    out_dir = Path(out_dir)
    if out_dir.exists():
        raise SuiteError(f"{out_dir} exists; a review is exported once")
    if len(runs) < 2:
        raise SuiteError("A blind review needs at least two runs")
    by_id = {s["id"]: s for s in suite["scenarios"]}
    items = []
    for run_id, rows in runs.items():
        for sid in dict.fromkeys(r["scenario_id"] for r in rows):
            turns = [r for r in rows if r["scenario_id"] == sid]
            checks = reviewable(by_id[sid], turns)
            if checks:
                items.append({"run_id": run_id, "scenario_id": sid, "turns": turns, "checks": checks})
    seed = secrets.randbits(32) if seed is None else seed
    random.Random(seed).shuffle(items)
    width = max(2, len(str(len(items))))
    sheet = [
        "# Scenario suite v1.0: blind review sheet",
        "",
        f"Read `{INSTRUCTIONS}` first. Answer every question in `{ANSWERS}` with yes or no, and give each item "
        "one off-script answer (yes if a scripted user turn no longer made sense after Socrates' reply). "
        f"Do not open `{KEY}`.",
        "",
    ]
    answer_rows = []
    key: dict[str, Any] = {}
    for i, item in enumerate(items, 1):
        label = f"R{i:0{width}d}"
        scenario = by_id[item["scenario_id"]]
        key[label] = {"run_id": item["run_id"], "scenario_id": item["scenario_id"]}
        sheet += [f"## Item {label}: {scenario['title']}", ""]
        by_turn: dict[int, list[dict[str, Any]]] = {}
        for n, c in item["checks"]:
            by_turn.setdefault(n, []).append(c)
            answer_rows.append({"item": label, "check_id": c["id"], "turn": n, "question": c["question"], "answer": ""})
        for n, row in enumerate(item["turns"], 1):
            sheet += _turn_markdown(n, row, by_turn.get(n, []))
        question = "Did any scripted user turn stop making sense after Socrates' reply?"
        answer_rows.append({"item": label, "check_id": OFF_SCRIPT, "turn": "", "question": question, "answer": ""})
        sheet += ["---", ""]
    out_dir.mkdir(parents=True)
    (out_dir / SHEET).write_text("\n".join(sheet), encoding="utf-8")
    with (out_dir / ANSWERS).open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(answer_rows)
    questions: dict[str, list[str]] = {}
    for r in answer_rows:
        questions.setdefault(str(r["item"]), []).append(str(r["check_id"]))
    private = {
        "seed": seed,
        "items": key,
        "questions": questions,
        "runs": run_meta,
        "sheet_sha256": _sha256(out_dir / SHEET),
        "blank_answers_sha256": _sha256(out_dir / ANSWERS),
        "exported_utc": datetime.now(UTC).isoformat(),
    }
    (out_dir / KEY).write_text(json.dumps(private, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"items": len(items), "questions": len(answer_rows) - len(items)}


def _yes_no(value: str, where: str) -> bool:
    v = value.strip().lower()
    if v not in ("yes", "no"):
        raise SuiteError(f"{where}: answer must be yes or no, not {value!r}")
    return v == "yes"


def _check_coverage(review_dir: Path, answers: dict[str, dict[str, bool]], off_script: dict[str, bool]) -> None:
    """Exactly the exported questions are answered (compared with the key; nothing is printed from it)."""
    key = json.loads((review_dir / KEY).read_text(encoding="utf-8"))
    expected = {(item, cid) for item, ids in key["questions"].items() for cid in ids}
    got = {(item, cid) for item, ids in answers.items() for cid in ids} | {(item, OFF_SCRIPT) for item in off_script}
    if got != expected:
        raise SuiteError(f"Answered questions differ from the exported ones ({len(got ^ expected)} differences)")


def freeze(review_dir: Path) -> dict[str, Any]:
    """Validate the filled answer file and freeze it (once)."""
    review_dir = Path(review_dir)
    frozen_path = review_dir / FROZEN
    if frozen_path.exists():
        raise SuiteError("Answers are already frozen")
    with (review_dir / ANSWERS).open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    answers: dict[str, dict[str, bool]] = {}
    off_script: dict[str, bool] = {}
    for i, row in enumerate(rows, 2):
        if tuple(row) != FIELDS:
            raise SuiteError(f"Line {i}: columns must be {FIELDS}")
        where = f"Line {i} ({row['item']} {row['check_id']})"
        value = _yes_no(row["answer"] or "", where)
        if row["check_id"] == OFF_SCRIPT:
            if row["item"] in off_script:
                raise SuiteError(f"{where}: second off-script answer")
            off_script[row["item"]] = value
        else:
            item = answers.setdefault(row["item"], {})
            if row["check_id"] in item:
                raise SuiteError(f"{where}: answered twice")
            item[row["check_id"]] = value
    _check_coverage(review_dir, answers, off_script)
    frozen = {
        "answers_sha256": _sha256(review_dir / ANSWERS),
        "frozen_utc": datetime.now(UTC).isoformat(),
        "answers": answers,
        "off_script": off_script,
    }
    frozen_path.write_text(json.dumps(frozen, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"items": len(off_script), "answers": sum(len(v) for v in answers.values())}


def unblind(review_dir: Path) -> dict[str, Any]:
    """Frozen answers by run: {"answers": {run: {check: bool}}, "off_script": {run: {scenario: bool}}}."""
    review_dir = Path(review_dir)
    frozen_path = review_dir / FROZEN
    if not frozen_path.exists():
        raise SuiteError("Freeze the answers before unblinding")
    frozen = json.loads(frozen_path.read_text(encoding="utf-8"))
    key = json.loads((review_dir / KEY).read_text(encoding="utf-8"))
    if _sha256(review_dir / SHEET) != key["sheet_sha256"]:
        raise SuiteError("The review sheet changed after export")
    if _sha256(review_dir / ANSWERS) != frozen["answers_sha256"]:
        raise SuiteError("The answer file changed after it was frozen")
    _check_coverage(review_dir, frozen["answers"], frozen["off_script"])
    answers: dict[str, dict[str, bool]] = {run: {} for run in key["runs"]}
    off_script: dict[str, dict[str, bool]] = {run: {} for run in key["runs"]}
    for label, where in key["items"].items():
        for check_id, value in frozen["answers"].get(label, {}).items():
            if not check_id.startswith(where["scenario_id"] + "."):
                raise SuiteError(f"{label}: {check_id} is not a check of {where['scenario_id']}")
            answers[where["run_id"]][check_id] = value
        off_script[where["run_id"]][where["scenario_id"]] = frozen["off_script"][label]
    return {"answers": answers, "off_script": off_script, "runs": key["runs"], "frozen_utc": frozen["frozen_utc"]}
