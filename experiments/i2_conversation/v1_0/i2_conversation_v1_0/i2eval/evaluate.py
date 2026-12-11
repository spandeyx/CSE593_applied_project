"""Scoring the commitment record against the planted dialogues (PROTOCOL_v1_0.md sections 4 and 5).

Matching. A recorded item and a planted item match when they come from the same user turn, the
recorded quote covers at least `OVERLAP` of the words of one of the planted quotes, and, when the
recorded item carries the partner's words (`asked`) and the planted item has `asked`, those cover at
least `OVERLAP` of the planted `asked` words. Words are lower-case letter and digit runs (with
apostrophes) after typographic quotes are made straight. Within a turn, pairs are matched one to one,
best overlap first (ties: planted order, then recorded order).

Measures (all pooled over the dialogues; Wilson 95% intervals):

- precision: matched recorded items / recorded items; items matched to an optional planted item
  leave both counts;
- recall: matched required planted items / required planted items;
- kind: of the matched required items, the share whose recorded kind is one of the planted kinds;
  hedges kept (planted hedges recorded as hypothetical) and false hedges (other items recorded as
  hypothetical);
- attribution errors: recorded items whose `asked` covers at least `OVERLAP` of a decoy's words of
  the same turn (the partner's words the user did not accept, recorded as agreed);
- grounding rate: items that passed the record's checks / items the model proposed, with the reasons
  for every drop;
- withdrawals: planted withdrawals found (the matched item withdrawn in the planted turn) and false
  withdrawals (any other);
- tensions, under four rules: the run-time rule (NLI score >= the run-time threshold), the NLI at
  0.5, the extraction model's list alone, and both (the model's list and the run-time threshold):
  planted tensions found, and false tensions (pairs that map to no planted tension and to no
  arguable pair; a pair with an unmatched item is false);
- by turn position: planted, recorded and matched items of each turn number (recall and precision
  per position), to see drift;
- extraction: parse failures, token-limit hits, seconds and generated tokens.

Every unmatched recorded item is listed for reading.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Sequence
from typing import Any

OVERLAP = 0.5
_TYPOGRAPHIC = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"'})
_WORD = re.compile(r"[a-z0-9']+")
# PROTOCOL_v1_0.md section 6: the record feeds the reply prompt only if all three hold.
MIN_PRECISION = 0.80
MAX_ATTRIBUTION_ERRORS = 1
MAX_FALSE_TENSIONS = 1


def words(text: str) -> set[str]:
    return {w.strip("'") for w in _WORD.findall(text.translate(_TYPOGRAPHIC).lower())} - {""}


def cover(recorded: str, planted: str) -> float:
    """Share of the planted text's words that the recorded text contains."""
    p = words(planted)
    return len(p & words(recorded)) / len(p) if p else 0.0


def wilson(successes: int, n: int, z: float = 1.959963984540054) -> list[float] | None:
    if n == 0:
        return None
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return [round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)]


def rate(k: int, n: int) -> dict[str, Any]:
    return {"k": k, "n": n, "rate": round(k / n, 4) if n else None, "wilson95": wilson(k, n)}


def item_score(rec: dict[str, Any], planted: dict[str, Any]) -> float:
    """Best quote cover, or 0 when the item does not match (see the module docstring)."""
    best = max(cover(rec["quote"], q) for q in planted["quotes"])
    if best < OVERLAP:
        return 0.0
    if rec.get("asked") and planted.get("asked") and cover(rec["asked"], planted["asked"]) < OVERLAP:
        return 0.0
    return best


def match_turn(recorded: Sequence[dict[str, Any]], planted: Sequence[dict[str, Any]]) -> dict[str, str]:
    """recorded id -> planted id, one to one, best overlap first."""
    pairs = [
        (item_score(r, p), -pi, -ri, r["id"], p["id"]) for ri, r in enumerate(recorded) for pi, p in enumerate(planted)
    ]
    out: dict[str, str] = {}
    used: set[str] = set()
    for score, _, _, rid, pid in sorted(pairs, reverse=True):
        if score > 0 and rid not in out and pid not in used:
            out[rid] = pid
            used.add(pid)
    return out


def score_dialogue(d: dict[str, Any], record: dict[str, Any]) -> dict[str, Any]:
    """Counts for one dialogue from the controller's final record."""
    planted_by_id = {i["id"]: (n, i) for n, t in enumerate(d["turns"], 1) for i in t.get("items", [])}
    items = record["items"]
    mapping: dict[str, str] = {}
    for n, turn in enumerate(d["turns"], 1):
        mapping |= match_turn([r for r in items if r["turn"] == n], turn.get("items", []))
    rows = []
    for r in items:
        pid = mapping.get(r["id"])
        planted = planted_by_id[pid][1] if pid else None
        decoys = d["turns"][r["turn"] - 1].get("decoys", []) if 0 < r["turn"] <= len(d["turns"]) else []
        rows.append({
            "dialogue": d["id"], "id": r["id"], "turn": r["turn"], "kind": r["kind"], "quote": r["quote"],
            "asked": r.get("asked", ""), "proposition": r["proposition"], "status": r["status"],
            "withdrawn_turn": r.get("withdrawn_turn"), "planted": pid,
            "optional": bool(planted and planted.get("optional")),
            "kind_ok": bool(planted and r["kind"] in planted["kinds"]),
            "attribution_error": bool(r.get("asked")) and any(cover(r["asked"], x) >= OVERLAP for x in decoys),
        })  # fmt: skip
    found = {row["planted"] for row in rows if row["planted"]}
    missed = [
        {"dialogue": d["id"], "id": pid, "turn": n, "kinds": i["kinds"], "quotes": i["quotes"]}
        for pid, (n, i) in planted_by_id.items()
        if not i.get("optional") and pid not in found
    ]
    withdrawn_planted = {w: n for n, t in enumerate(d["turns"], 1) for w in t.get("withdraws", [])}
    by_planted = {row["planted"]: row for row in rows if row["planted"]}
    withdrawals_found = [
        w for w, n in withdrawn_planted.items() if w in by_planted and by_planted[w]["withdrawn_turn"] == n
    ]
    false_withdrawals = [
        row["id"] for row in rows if row["status"] == "withdrawn" and row["planted"] not in withdrawals_found
    ]
    to_planted = {row["id"]: row["planted"] for row in rows}
    gold = {tuple(p) for p in d.get("tensions", [])}
    arguable = {tuple(p) for p in d.get("arguable", [])}
    tension_rows = []
    for t in record["tensions"]:
        pair = (to_planted.get(t["new"]), to_planted.get(t["earlier"]))
        tension_rows.append({
            "dialogue": d["id"], "new": t["new"], "earlier": t["earlier"], "planted_pair": list(pair),
            "nli": t["nli"], "model_listed": t["model_listed"], "confirmed": t["confirmed"],
            "planted": pair in gold, "arguable": pair in arguable,
        })  # fmt: skip
    return {
        "rows": rows,
        "missed": missed,
        "withdrawals": {"planted": len(withdrawn_planted), "found": withdrawals_found, "false": false_withdrawals},
        "tensions": tension_rows,
        "planted_tensions": [list(p) for p in sorted(gold)],
        "required": sum(1 for _, i in planted_by_id.values() if not i.get("optional")),
        "required_by_turn": Counter(n for n, i in planted_by_id.values() if not i.get("optional")),
        "hedged_required": [
            pid for pid, (_, i) in planted_by_id.items() if i["kinds"] == ["hypothetical"] and not i.get("optional")
        ],
    }


def tension_rule(rows: Sequence[dict[str, Any]], rule: str, threshold: float) -> dict[str, Any]:
    def chosen(t: dict[str, Any]) -> bool:
        nli_ok = t["nli"] is not None and t["nli"] >= threshold
        nli_half = t["nli"] is not None and t["nli"] >= 0.5
        listed = bool(t["model_listed"])
        return {"runtime": nli_ok, "nli_0.5": nli_half, "model": listed, "both": listed and nli_ok}[rule]

    picked = [t for t in rows if chosen(t)]
    found = {(t["dialogue"], *t["planted_pair"]) for t in picked if t["planted"]}
    false = [t for t in picked if not t["planted"] and not t["arguable"]]
    return {
        "found": sorted(" ".join(x) for x in found),
        "false": len(false),
        "arguable_raised": sum(t["arguable"] for t in picked),
    }


def summarise(data: dict[str, Any], runs: dict[str, dict[str, Any]], threshold: float) -> dict[str, Any]:
    """Pool the per-dialogue scores; `runs` maps dialogue id -> {"record": ..., "plans": [...]}."""
    per = {d["id"]: score_dialogue(d, runs[d["id"]]["record"]) for d in data["dialogues"]}
    rows = [r for s in per.values() for r in s["rows"]]
    counted = [r for r in rows if not r["optional"]]
    matched = [r for r in counted if r["planted"]]
    required = sum(s["required"] for s in per.values())
    hedged = {(did, pid) for did, s in per.items() for pid in s["hedged_required"]}
    matched_hedged = [r for r in matched if (r["dialogue"], r["planted"]) in hedged]
    matched_other = [r for r in matched if (r["dialogue"], r["planted"]) not in hedged]
    tension_rows = [t for s in per.values() for t in s["tensions"]]
    planted_tensions = sum(len(s["planted_tensions"]) for s in per.values())
    by_turn: dict[int, dict[str, int]] = {}
    for s in per.values():
        for n, k in s["required_by_turn"].items():
            by_turn.setdefault(n, {"required": 0, "recorded": 0, "matched": 0})["required"] += k
        for r in s["rows"]:
            if not r["optional"]:
                b = by_turn.setdefault(r["turn"], {"required": 0, "recorded": 0, "matched": 0})
                b["recorded"] += 1
                b["matched"] += bool(r["planted"])
    extractions = [e for run in runs.values() for e in run["record"]["extractions"]]
    proposed = sum(len(e.get("applied", {}).get("added", [])) for e in extractions) + sum(
        1 for e in extractions for x in e.get("applied", {}).get("dropped", []) if "index" in x
    )
    passed = sum(len(e.get("applied", {}).get("added", [])) for e in extractions)
    reasons = Counter(x["reason"] for e in extractions for x in e.get("applied", {}).get("dropped", []))
    ex = [e["extraction"] for e in extractions]
    rules = {rule: tension_rule(tension_rows, rule, threshold) for rule in ("runtime", "nli_0.5", "model", "both")}
    withdrawals_planted = sum(s["withdrawals"]["planted"] for s in per.values())
    attribution_errors = [r for r in rows if r["attribution_error"]]
    result = {
        "precision": rate(len(matched), len(counted)),
        "recall": rate(len(matched), required),
        "kind": rate(sum(r["kind_ok"] for r in matched), len(matched)),
        "hedges_kept": rate(sum(r["kind"] == "hypothetical" for r in matched_hedged), len(matched_hedged)),
        "false_hedges": rate(sum(r["kind"] == "hypothetical" for r in matched_other), len(matched_other)),
        "attribution_errors": len(attribution_errors),
        "grounding": rate(passed, proposed),
        "drop_reasons": dict(sorted(reasons.items())),
        "withdrawals": {
            "found": rate(sum(len(s["withdrawals"]["found"]) for s in per.values()), withdrawals_planted),
            "false": sum(len(s["withdrawals"]["false"]) for s in per.values()),
        },
        "tensions": {"planted": planted_tensions, "rules": rules, "threshold": threshold},
        "by_turn": {str(n): by_turn[n] for n in sorted(by_turn)},
        "extraction": {
            "calls": len(ex),
            "parse_failures": sum(1 for e in ex if e["error"]),
            "limit_hits": sum(1 for e in ex if e["reached_limit"]),
            "seconds_mean": round(sum(e["seconds"] for e in ex) / len(ex), 2) if ex else None,
            "seconds_max": max((e["seconds"] for e in ex), default=None),
            "tokens_mean": round(sum(e["generated_tokens"] for e in ex) / len(ex), 1) if ex else None,
        },
        "moves": dict(Counter(p["move"] for run in runs.values() for p in run.get("plans", []))),
        "unmatched_recorded": [r for r in counted if not r["planted"]],
        "missed": [m for s in per.values() for m in s["missed"]],
        "tension_rows": tension_rows,
        "rows": rows,
    }
    result["decision"] = decide(result)
    return result


def decide(result: dict[str, Any]) -> dict[str, Any]:
    """PROTOCOL_v1_0.md section 6: does the record feed the reply prompt in the after system?"""
    precision = result["precision"]["rate"]
    checks = {
        "precision": precision is not None and precision >= MIN_PRECISION,
        "attribution_errors": result["attribution_errors"] <= MAX_ATTRIBUTION_ERRORS,
        "false_tensions": result["tensions"]["rules"]["runtime"]["false"] <= MAX_FALSE_TENSIONS,
    }
    return {"checks": checks, "record_on": all(checks.values())}
