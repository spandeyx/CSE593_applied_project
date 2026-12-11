"""The planted dialogues: loading, validation and the separation from the I-3 test material.

`planted/dialogues_v1_0.json` holds 8 scripted dialogues (both sides fixed) with the commitments the
user makes in each turn, the partner's words the user does not accept (decoys), withdrawals, and the
pairs of commitments in clear conflict. The field meanings are in the file. `validate` checks that
the file can be scored as the protocol says:

- every quote of an item is a verbatim part of its user turn, every `asked` and decoy a verbatim part
  of the partner's message (the same test the record applies at run time);
- ids are unique within a dialogue; withdrawals, tensions and arguable pairs name earlier items;
- a tension joins two required, non-hedged items, the later one first, and is not also arguable;
- no user turn repeats a user turn of the I-3 suite (test or development) or of the demo's
  development material, so that this instrument cannot tune the system to the I-3 test scripts.
  The check compares strings only and reports counts, never the test turns.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

PACKAGE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = PACKAGE_DIR.parents[3]
APP_DIR = REPO_ROOT / "apps" / "voice_demo_v1_0"
PLANTED_FILE = PACKAGE_DIR / "planted" / "dialogues_v1_0.json"
PROTOCOL = PACKAGE_DIR / "PROTOCOL_v1_0.md"
SUITE_DIR = REPO_ROOT / "experiments" / "scenario_suite" / "v1_0" / "scenario_suite_v1_0" / "scenarios"
VERSION = "I2_PLANTED_V1_0"
KINDS = ("definition", "thesis", "admission", "hypothetical")

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))


class PlantedError(ValueError):
    """The planted file is malformed or breaks a separation rule."""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise PlantedError(message)


def load(path: Path = PLANTED_FILE) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(Path(path).read_text(encoding="utf-8"))
    validate(data)
    return data


def items_by_id(dialogue: dict[str, Any]) -> dict[str, tuple[int, dict[str, Any]]]:
    """id -> (turn number, item); turns are numbered from 1."""
    out: dict[str, tuple[int, dict[str, Any]]] = {}
    for n, turn in enumerate(dialogue["turns"], 1):
        for item in turn.get("items", []):
            out[item["id"]] = (n, item)
    return out


def validate(data: dict[str, Any]) -> None:
    from avatar_demo.socratic_v2.commitments import verbatim

    _require(data.get("version") == VERSION, f"Expected version {VERSION}")
    ids = [d["id"] for d in data["dialogues"]]
    _require(len(ids) == len(set(ids)), "Dialogue ids repeat")
    for d in data["dialogues"]:
        did = d["id"]
        seen: dict[str, int] = {}
        for n, turn in enumerate(d["turns"], 1):
            _require(isinstance(turn.get("user"), str) and turn["user"].strip() != "", f"{did} t{n}: empty user turn")
            _require(isinstance(turn.get("partner"), str), f"{did} t{n}: partner must be a string")
            _require((n == 1) == (turn["partner"] == ""), f"{did} t{n}: only the first turn has no partner message")
            for item in turn.get("items", []):
                iid = item.get("id", "")
                _require(iid not in seen, f"{did}: item id {iid!r} repeats")
                seen[iid] = n
                kinds = item.get("kinds", [])
                _require(bool(kinds) and all(k in KINDS for k in kinds), f"{did} {iid}: bad kinds {kinds}")
                quotes = item.get("quotes", [])
                _require(bool(quotes), f"{did} {iid}: no quotes")
                for q in quotes:
                    _require(verbatim(q, turn["user"]), f"{did} {iid}: quote not in the user turn: {q!r}")
                if "asked" in item:
                    _require(verbatim(item["asked"], turn["partner"]), f"{did} {iid}: asked not in the partner message")
                _require(isinstance(item.get("optional", False), bool), f"{did} {iid}: optional must be true or false")
            for decoy in turn.get("decoys", []):
                _require(verbatim(decoy, turn["partner"]), f"{did} t{n}: decoy not in the partner message: {decoy!r}")
            for w in turn.get("withdraws", []):
                _require(seen.get(w, n) < n, f"{did} t{n}: withdraws {w!r}, which is not an earlier item")
        by_id = items_by_id(d)
        for key in ("tensions", "arguable"):
            for pair in d.get(key, []):
                _require(len(pair) == 2 and all(p in by_id for p in pair), f"{did} {key}: unknown items {pair}")
                _require(by_id[pair[0]][0] > by_id[pair[1]][0], f"{did} {key}: {pair} must be [later, earlier]")
        for later, earlier in d.get("tensions", []):
            for iid in (later, earlier):
                item = by_id[iid][1]
                _require(not item.get("optional"), f"{did} tension item {iid} is optional")
                _require(item["kinds"] != ["hypothetical"], f"{did} tension item {iid} is hedged")
            _require([later, earlier] not in d.get("arguable", []), f"{did}: {[later, earlier]} is also arguable")


def _turns(path: Path) -> set[str]:
    suite = json.loads(path.read_text(encoding="utf-8"))
    return {t["user"] for s in suite["scenarios"] for t in s["turns"]}


def development_turns() -> set[str]:
    turns: set[str] = set()
    for name in ("ten_turns.json", "voice_style_turns.json"):
        turns |= set(json.loads((APP_DIR / "tests" / "fixtures" / name).read_text(encoding="utf-8")))
    from avatar_demo.check_comparison import QUESTIONS

    return turns | {q for q, _ in QUESTIONS}


def separation(data: dict[str, Any]) -> dict[str, Any]:
    """Counts of planted user turns that repeat an I-3 test turn, an I-3 development turn or a demo
    development turn (`ok` is False if any repeats). The I-3 test turns are compared, never shown."""
    planted = {t["user"].strip() for d in data["dialogues"] for t in d["turns"]}
    test = {t.strip() for t in _turns(SUITE_DIR / "scenarios_v1_0.json")}
    dev = {t.strip() for t in _turns(SUITE_DIR / "dev_smoke_v1_0.json")} | {t.strip() for t in development_turns()}
    report = {
        "planted_turns": len(planted),
        "repeat_i3_test": len(planted & test),
        "repeat_development": len(planted & dev),
    }
    report["ok"] = report["repeat_i3_test"] == 0 and report["repeat_development"] == 0
    return report


def summary(data: dict[str, Any]) -> dict[str, int]:
    items = [i for d in data["dialogues"] for t in d["turns"] for i in t.get("items", [])]
    return {
        "dialogues": len(data["dialogues"]),
        "user_turns": sum(len(d["turns"]) for d in data["dialogues"]),
        "items_required": sum(1 for i in items if not i.get("optional")),
        "items_optional": sum(1 for i in items if i.get("optional")),
        "items_hedged": sum(1 for i in items if i["kinds"] == ["hypothetical"] and not i.get("optional")),
        "admissions_possible": sum(1 for i in items if "admission" in i["kinds"]),
        "decoys": sum(len(t.get("decoys", [])) for d in data["dialogues"] for t in d["turns"]),
        "withdrawals": sum(len(t.get("withdraws", [])) for d in data["dialogues"] for t in d["turns"]),
        "turns_without_items": sum(1 for d in data["dialogues"] for t in d["turns"] if not t.get("items")),
        "tensions": sum(len(d.get("tensions", [])) for d in data["dialogues"]),
        "arguable": sum(len(d.get("arguable", [])) for d in data["dialogues"]),
    }
