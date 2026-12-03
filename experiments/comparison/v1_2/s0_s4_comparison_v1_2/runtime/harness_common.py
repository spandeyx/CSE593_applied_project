"""Shared, model-free parts of the S0-S4 comparison: integrity, question sets, transcripts, blinding.

Used on Sol (compare.py) and on the Mac (review/scores.py). No torch, no
network, Python 3.9+. Hashing and canonical JSON follow the frozen S2 package
(`common.canonical`, `common.payload_sha`), so reviewers hash records the same way.
"""

from __future__ import annotations

import hashlib
import json
import random
from collections import Counter
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
SPEC_FILE = HERE / "comparison_spec_v1_2.json"
OWN_FILES = ("harness_common.py", "compare.py", "comparison_spec_v1_2.json")
SPEC: dict[str, Any] = json.loads(SPEC_FILE.read_text(encoding="utf-8"))
ARMS: tuple[str, ...] = tuple(SPEC["arm_order"])
SETS = ("dev", "private")
PUBLIC_TURN_FIELDS = ("user", "assistant", "sources", "generation_reached_limit", "empty_response")
SOURCE_FIELDS = ("marker", "work", "speaker", "excerpt")  # what the page would show next to an answer


class ComparisonError(RuntimeError):
    """A check failed; nothing after it is trusted."""


def require(ok: Any, message: str) -> None:
    if not ok:
        raise ComparisonError(message)


# ------------------------------------------------------------------ files
def sha256_file(path: Path | str, chunk: int = 1 << 24) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()


def canonical(x: Any) -> bytes:
    return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def payload_sha(x: Any) -> str:
    return hashlib.sha256(canonical(x)).hexdigest()


def read_json(path: Path | str) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path | str, data: Any) -> None:
    Path(path).write_text(
        json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def read_jsonl(path: Path | str) -> list[Any]:
    return [json.loads(s) for s in Path(path).read_text(encoding="utf-8").splitlines() if s.strip()]


def write_jsonl(path: Path | str, rows: list[Any]) -> None:
    Path(path).write_bytes(b"".join(canonical(r) + b"\n" for r in rows))


def new_dir(path: Path | str) -> Path:
    out = Path(path)
    require(not out.exists(), f"Output directory already exists (never overwritten): {out}")
    out.mkdir(parents=True)
    return out


def own_code_hashes() -> dict[str, str]:
    return {name: sha256_file(HERE / name) for name in OWN_FILES}


def check_pinned_files(folder: Path, pins: dict[str, str], label: str) -> None:
    """Each pinned file exists in `folder` and has exactly the pinned SHA-256."""
    for name, expected in pins.items():
        path = folder / name
        require(path.is_file(), f"{label}: missing {path}")
        require(sha256_file(path) == expected, f"{label}: {name} differs from the pinned version")


# ---------------------------------------------------------- question sets
def load_questions(path: Path | str, set_name: str) -> list[dict[str, Any]]:
    """The question set, checked against its pinned SHA-256 and counts; only item_id and user_turns are kept.

    Nothing from the file is printed: the private set must stay unseen.
    """
    require(set_name in SETS, f"Unknown question set {set_name!r}")
    pin = SPEC["question_sets"][set_name]
    require(Path(path).is_file(), f"Question file not found: {path}")
    require(sha256_file(path) == pin["sha256"], f"The {set_name} question file does not match its pinned SHA-256")
    items = []
    for row in read_jsonl(path):
        require(isinstance(row, dict) and isinstance(row.get("item_id"), str), "Question row without item_id")
        turns = row.get("user_turns")
        require(
            isinstance(turns, list) and turns and all(isinstance(t, str) and t.strip() for t in turns),
            "Question row with missing or empty user turns",
        )
        items.append({"item_id": row["item_id"], "user_turns": list(turns)})
    require(len({x["item_id"] for x in items}) == len(items), "Duplicate item_id in question set")
    require(len(items) == pin["items"], f"Expected {pin['items']} items")
    require(sum(len(x["user_turns"]) for x in items) == pin["user_turns"], f"Expected {pin['user_turns']} user turns")
    return items


def private_commitment(manifest_path: Path | str | None) -> dict[str, Any]:
    """Optional cross-check of the private set against the public commitment frozen on 2026-11-28.

    Reports whether the given private manifest has the committed SHA-256 and whether it lists the
    pinned question-file hash anywhere. Informational: the hard check is the question file's own pin.
    """
    if manifest_path is None:
        return {"checked": False}
    pin = SPEC["question_sets"]["private"]
    text = Path(manifest_path).read_text(encoding="utf-8")
    return {
        "checked": True,
        "manifest_matches_public_commitment": sha256_file(manifest_path) == pin["private_manifest_sha256_commitment"],
        "question_hash_listed_in_manifest": pin["sha256"] in text,
    }


# ------------------------------------------------------------- generation
Step = Callable[[list, str], "tuple[dict[str, Any], list]"]


def run_items(arm: str, items: list[dict], start_history: Callable[[], list], step: Step, sink: Callable) -> list[dict]:
    """Each item as its own conversation: user turns in order, the arm's own answers as history.

    `step(history, user)` returns (turn record, new history); `sink(row)` stores each finished item.
    """
    rows = []
    for item in items:
        history = start_history()
        turns = []
        for user in item["user_turns"]:
            turn, history = step(history, user)
            require(turn["user"] == user, "Turn record does not match the question")
            turns.append(turn)
        row = {"arm": arm, "item_id": item["item_id"], "turns": turns}
        sink(row)
        rows.append(row)
    return rows


def matched_turn(
    user: str, answer: str, *, input_tokens: int, generated: int, limit: int, seconds: float, prompt_sha: str
) -> dict[str, Any]:
    """Turn record of a matched (S0/S2) arm: the S2 development run's fields, unchanged."""
    return {
        "user": user,
        "assistant": answer,
        "input_tokens": input_tokens,
        "generated_tokens": generated,
        "generation_reached_limit": generated >= limit,
        "empty_response": not bool(answer),
        "elapsed_seconds": round(seconds, 4),
        "prompt_token_sha256": prompt_sha,
    }


def public_turn(pipeline: str, turn: dict[str, Any]) -> dict[str, Any]:
    """What a reviewer sees of one answer: the text shown to the user and the sources shown with it."""
    if pipeline == "matched":
        return {
            "user": turn["user"],
            "assistant": turn["assistant"],
            "sources": [],
            "generation_reached_limit": turn["generation_reached_limit"],
            "empty_response": turn["empty_response"],
        }
    require(pipeline == "grounded", f"Unknown pipeline {pipeline!r}")
    attempts = turn.get("attempts", [])
    chosen = turn.get("chosen_attempt")
    if chosen:
        reached = bool(attempts[chosen - 1]["generation_reached_limit"])
    else:  # evidence-only fallback: report whether a generation hit the limit on the way there
        reached = any(a["generation_reached_limit"] for a in attempts)
    answer = turn["answer_text"]
    return {
        "user": turn["user"],
        "assistant": answer,
        "sources": [{k: c.get(k) for k in SOURCE_FIELDS} for c in turn["citations"]],
        "generation_reached_limit": reached,
        "empty_response": not answer.strip(),
    }


# --------------------------------------------------------------- blinding
def check_complete(rows_by_arm: dict[str, list[dict]], items: list[dict]) -> None:
    """Every arm answered every item, with exactly the questions of the set, in order."""
    require(set(rows_by_arm) == set(ARMS), "All six arms are required")
    expected = {x["item_id"]: x["user_turns"] for x in items}
    for arm, rows in rows_by_arm.items():
        require(len(rows) == len(items) and {r["item_id"] for r in rows} == set(expected), f"{arm}: item coverage")
        for r in rows:
            require(r["arm"] == arm, f"{arm}: row labelled {r['arm']}")
            require([t["user"] for t in r["turns"]] == expected[r["item_id"]], f"{arm}: questions differ")


def blind(rows_by_arm: dict[str, list[dict]], items: list[dict], seed: int) -> tuple[list[dict], list[dict]]:
    """Blinded records (random item order, random answer order per item) and the separate arm mapping."""
    check_complete(rows_by_arm, items)
    rng = random.Random(seed)
    by_item: dict[str, list[tuple[str, dict]]] = {}
    for arm in ARMS:
        for r in rows_by_arm[arm]:
            by_item.setdefault(r["item_id"], []).append((arm, r))
    order = sorted(by_item)
    rng.shuffle(order)
    public, mapping = [], []
    for item_id in order:
        group = by_item[item_id]
        rng.shuffle(group)
        for j, (arm, r) in enumerate(group, 1):
            blind_id = f"{item_id}__response_{j}"
            pipeline = SPEC["arms"][arm]["pipeline"]
            public.append(
                {"blind_id": blind_id, "item_id": item_id, "turns": [public_turn(pipeline, t) for t in r["turns"]]}
            )
            mapping.append({"blind_id": blind_id, "item_id": item_id, "arm": arm})
    return public, mapping


def review_batches(public: list[dict], n: int) -> list[list[dict]]:
    """`n` batches of whole items (all six answers to an item stay together), in blinded order."""
    items = list(dict.fromkeys(r["item_id"] for r in public))
    sizes = [len(items) // n + (k < len(items) % n) for k in range(n)]  # as equal as possible: 9/8/8
    starts = [sum(sizes[:k]) for k in range(n)]
    groups = [set(items[s : s + z]) for s, z in zip(starts, sizes)]
    return [[r for r in public if r["item_id"] in g] for g in groups]


# ------------------------------------------------------------ diagnostics
def limit_flags(pipeline: str, turn: dict[str, Any]) -> list[bool]:
    """One flag per generation call of a turn: did it reach the new-token limit?"""
    if pipeline == "matched":
        return [bool(turn["generation_reached_limit"])]
    require(pipeline == "grounded", f"Unknown pipeline {pipeline!r}")
    return [bool(a["generation_reached_limit"]) for a in turn["attempts"]]


def arm_health(arm: str, rows: list[dict]) -> dict[str, Any]:
    """The mechanical gate (spec "health"): few generation calls at the token limit, no empty answers.

    A model that does not stop (for example one that loops) fails it; answer quality is not judged.
    """
    pipeline, h = SPEC["arms"][arm]["pipeline"], SPEC["health"]
    turns = [t for r in rows for t in r["turns"]]
    flags = [f for t in turns for f in limit_flags(pipeline, t)]
    empty = sum(public_turn(pipeline, t)["empty_response"] for t in turns)
    share = sum(flags) / max(1, len(flags))
    return {
        "generation_calls": len(flags),
        "calls_at_limit": sum(flags),
        "limit_share": round(share, 4),
        "empty_answers": empty,
        "ok": bool(flags) and share <= h["max_limit_share"] and empty <= h["max_empty_answers"],
    }


def health_line(arm: str, h: dict[str, Any]) -> str:
    """One log line with counts only (never text or item IDs)."""
    word = "HEALTH_OK" if h["ok"] else "HEALTH_FAIL"
    return f"{arm} {word} limit {h['calls_at_limit']}/{h['generation_calls']} calls, empty {h['empty_answers']}"


def mechanical_summary(rows_by_arm: dict[str, list[dict]]) -> dict[str, Any]:
    """Per-arm counts that need no judgement (limit hits, empty answers, grounded statuses). Reveals arms."""
    out: dict[str, Any] = {}
    for arm, rows in rows_by_arm.items():
        pipeline = SPEC["arms"][arm]["pipeline"]
        turns = [t for r in rows for t in r["turns"]]
        views = [public_turn(pipeline, t) for t in turns]
        d: dict[str, Any] = {
            "turns": len(turns),
            "empty_answers": sum(v["empty_response"] for v in views),
            "limit_hits_in_shown_answer": sum(v["generation_reached_limit"] for v in views),
            "mean_words": round(sum(len(v["assistant"].split()) for v in views) / max(1, len(views)), 1),
            "turns_with_sources": sum(bool(v["sources"]) for v in views),
            "health": arm_health(arm, rows),
        }
        if pipeline == "grounded":
            d["status_counts"] = dict(sorted(Counter(t["status"] for t in turns).items()))
            d["generations"] = sum(len(t["attempts"]) for t in turns)
            d["history_pairs_dropped"] = sum(t["history_dropped_pairs"] for t in turns)
            # Grounded policy v1.1: turns answered without excerpts, drafts accepted under the narrower quote rule.
            d["turns_without_excerpts"] = sum(t.get("evidence_policy", {}).get("excerpts_sent") is False for t in turns)
            d["drafts_cleared_by_quote_rule_v1_1"] = sum(
                "quote_rule_v1_1_cleared" in a.get("validation", {}) for t in turns for a in t["attempts"]
            )
        out[arm] = d
    return out


def reproduction_check(rows_by_arm: dict[str, list[dict]], frozen_raw: list[dict]) -> dict[str, Any]:
    """Dev set only: S0 and S2 answers compared with the frozen S2 development run (same prompts, greedy)."""
    frozen = {(r["arm"], r["item_id"]): [t["assistant"] for t in r["turns"]] for r in frozen_raw}
    out = {}
    for arm, frozen_arm in (("S0", "S0_matched"), ("S2", "epoch-02")):
        same = total = 0
        for r in rows_by_arm[arm]:
            old = frozen.get((frozen_arm, r["item_id"]))
            require(old is not None and len(old) == len(r["turns"]), f"{arm}: no frozen counterpart")
            for a, b in zip((t["assistant"] for t in r["turns"]), old):
                total += 1
                same += a == b
        out[arm] = {"identical_turns": same, "turns": total, "frozen_arm": frozen_arm}
    return out


def shown_text(pipeline: str, turn: dict[str, Any]) -> str:
    return turn["assistant"] if pipeline == "matched" else turn["answer_text"]


def previous_run_check(rows_by_arm: dict[str, list[dict]], previous: dict[str, list[dict]]) -> dict[str, Any]:
    """Arms whose definition did not change since the previous version: identical shown answers per turn.

    Only arms with the same pipeline in both runs are compared (here S0-S3 against v1.0's dev run).
    """
    out = {}
    for arm, old_rows in previous.items():
        pipeline = SPEC["arms"][arm]["pipeline"]
        old = {r["item_id"]: [shown_text(pipeline, t) for t in r["turns"]] for r in old_rows}
        same = total = 0
        for r in rows_by_arm[arm]:
            before = old.get(r["item_id"])
            require(before is not None and len(before) == len(r["turns"]), f"{arm}: no previous counterpart")
            for t, b in zip(r["turns"], before):
                total += 1
                same += shown_text(pipeline, t) == b
        out[arm] = {"identical_turns": same, "turns": total}
    return out
