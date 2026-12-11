"""The I-1 retrieval gold set: loading, validation and the separation from the I-3 test material.

The gold set (`gold/retrieval_gold_v1_0.json`) holds 40 questions about the nine indexed dialogues:
15 about famous passages, 15 paraphrases that avoid Jowett's wording, and 10 follow-ups whose
meaning depends on the previous question (`context`). Each question lists its gold passages: the
turns of the frozen S1 index (Jowett's translation) that state the answer.

Separation rules (checked here and by the tests):

- No gold passage lies within `I3_BUFFER` turns of a passage that an I-3 test scenario names, so
  that retrieval work on this set cannot tune the system to the I-3 test scripts.
- No question repeats a user turn of the I-3 suite (test or development) or of the demo's
  development material (`tests/fixtures/*.json`, `avatar_demo/check_comparison.py`).
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

PACKAGE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = PACKAGE_DIR.parents[3]
GOLD_FILE = PACKAGE_DIR / "gold" / "retrieval_gold_v1_0.json"
SUITE_FILE = (
    REPO_ROOT / "experiments" / "scenario_suite" / "v1_0" / "scenario_suite_v1_0" / "scenarios" / "scenarios_v1_0.json"
)
SUITE_DEV_FILE = SUITE_FILE.with_name("dev_smoke_v1_0.json")
APP_DIR = REPO_ROOT / "apps" / "voice_demo_v1_0"

VERSION = "I1_RETRIEVAL_GOLD_V1_0"
KINDS = ("famous", "paraphrase", "follow_up")
I3_BUFFER = 2  # turns: a gold passage must be more than this far from any I-3 test passage
_PASSAGE_ID = re.compile(r"^(?P<source>plato_[a-z]+_jowett_gutenberg_\d+)__p(?P<n>\d{5})$")


class GoldError(ValueError):
    """The gold set is malformed or breaks a separation rule."""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def position(passage_id: str) -> tuple[str, int]:
    m = _PASSAGE_ID.match(passage_id)
    if not m:
        raise GoldError(f"Not a passage ID of the index: {passage_id!r}")
    return m["source"], int(m["n"])


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise GoldError(message)


def load_gold(path: Path = GOLD_FILE) -> dict[str, Any]:
    gold: dict[str, Any] = json.loads(Path(path).read_text(encoding="utf-8"))
    validate_structure(gold)
    return gold


def validate_structure(gold: dict[str, Any]) -> None:
    """Structure only (no index needed): fields, kinds, IDs, follow-up context."""
    _require(gold.get("version") == VERSION, f"Unexpected version {gold.get('version')!r}")
    items = gold.get("items")
    _require(isinstance(items, list) and len(items) == 40, "The gold set must hold 40 items")
    assert isinstance(items, list)
    ids = [x.get("id") for x in items]
    _require(ids == [f"R{i:02d}" for i in range(1, 41)], "Item IDs must be R01..R40 in order")
    queries = [x.get("query") for x in items]
    _require(len(set(queries)) == len(queries), "Duplicate query")
    for x in items:
        iid = x["id"]
        _require(x.get("kind") in KINDS, f"{iid}: unknown kind {x.get('kind')!r}")
        query = x.get("query")
        _require(isinstance(query, str) and bool(query) and query.strip() == query, f"{iid}: query")
        context = x.get("context")
        _require(isinstance(context, list) and all(isinstance(c, str) and c for c in context), f"{iid}: context")
        _require(bool(context) == (x["kind"] == "follow_up"), f"{iid}: only follow-ups have a context")
        gold_ids = x.get("gold")
        _require(isinstance(gold_ids, list) and bool(gold_ids), f"{iid}: no gold passages")
        assert isinstance(gold_ids, list)
        _require(len(gold_ids) == len(set(gold_ids)), f"{iid}: duplicate gold passage")
        sources = {position(g)[0] for g in gold_ids}
        _require(len(sources) == 1, f"{iid}: gold passages from more than one work")
        _require(isinstance(x.get("work"), str) and isinstance(x.get("note"), str), f"{iid}: work and note")
    counts = {k: sum(x["kind"] == k for x in items) for k in KINDS}
    _require(counts == {"famous": 15, "paraphrase": 15, "follow_up": 10}, f"Kind counts {counts}")


def validate_against_index(gold: dict[str, Any], by_id: dict[str, dict]) -> None:
    """Every gold passage exists in the frozen index, in the named work."""
    _require(len(by_id) == gold["corpus"]["passages"], "Index size differs from the gold set's corpus")
    for x in gold["items"]:
        for g in x["gold"]:
            doc = by_id.get(g)
            _require(doc is not None, f"{x['id']}: {g} is not in the index")
            assert doc is not None
            _require(doc["work"] == x["work"], f"{x['id']}: {g} is in {doc['work']}, not {x['work']}")


# ------------------------------------------------------------------ separation
def _normal(text: str) -> str:
    """Lower case, runs of whitespace as one space (as the suite compares turns)."""
    return " ".join(text.lower().split())


def _suite_turns(path: Path) -> list[str]:
    suite = json.loads(path.read_text(encoding="utf-8"))
    return [t["user"] for s in suite["scenarios"] for t in s["turns"]]


def i3_test_passages(path: Path = SUITE_FILE) -> set[str]:
    """Every passage named by a check of the I-3 suite (test scenarios and controls)."""
    suite = json.loads(path.read_text(encoding="utf-8"))
    return {p for s in suite["scenarios"] for t in s["turns"] for c in t["checks"] for p in c.get("passages", [])}


def development_turns() -> set[str]:
    """User turns of the demo's development material."""
    turns: set[str] = set()
    for name in ("ten_turns.json", "voice_style_turns.json"):
        turns |= set(json.loads((APP_DIR / "tests" / "fixtures" / name).read_text(encoding="utf-8")))
    if str(APP_DIR) not in sys.path:
        sys.path.insert(0, str(APP_DIR))
    from avatar_demo.check_comparison import QUESTIONS

    turns |= {q for q, _ in QUESTIONS}
    return turns


def separation_report(gold: dict[str, Any]) -> dict[str, Any]:
    """Distances to the I-3 test passages and repeated turns; `ok` is False if a rule is broken."""
    test = [position(p) for p in i3_test_passages()]
    nearest: dict[str, int | None] = {}
    too_close = []
    for x in gold["items"]:
        best = None
        for g in x["gold"]:
            src, n = position(g)
            for tsrc, tn in test:
                if tsrc == src:
                    d = abs(tn - n)
                    best = d if best is None else min(best, d)
                    if d <= I3_BUFFER:
                        too_close.append({"item": x["id"], "gold": g, "distance": d})
        nearest[x["id"]] = best
    texts = {_normal(q) for x in gold["items"] for q in [x["query"], *x["context"]]}
    known = set(_suite_turns(SUITE_FILE)) | set(_suite_turns(SUITE_DEV_FILE)) | development_turns()
    repeated = sorted(texts & {_normal(t) for t in known})
    return {
        "i3_buffer": I3_BUFFER,
        "i3_test_passages": len(test),
        "nearest_i3_distance": nearest,
        "too_close": too_close,
        "repeated_turns": repeated,
        "ok": not too_close and not repeated,
    }
