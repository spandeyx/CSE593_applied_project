"""The measure: scenario file, automatic checks and scores (no model, no I/O beyond reading files).

This module, `stats.py` and `review.py` define what the suite measures. The pre-registration pins
their SHA-256s; `cli.py analyse` refuses to compare two runs scored with different versions.

Check kinds (each check is binary: passed or not):

- automatic, decided by code from the transcript:
  - `route`: the turn was routed as `expect` ("source" or "inquiry");
  - `cites_any`: the accepted answer cites at least one of `passages` (passage IDs of the index);
  - `mentions_any` / `mentions_none`: the answer contains at least one / none of `terms`;
  - `no_verdict`: none of `terms` occurs in a statement of the answer. Sentences that end with a
    question mark are left out, because a question asserts nothing ("Do you think you should give?"
    is not a verdict). Used for phrases that call the user's view false or decide for the user;
  - `max_questions`: the answer contains at most `n` questions;
  every automatic check except `route` passes only for an answer (status OK or LIMIT);
- `review`: a yes/no `question` answered by a blind reviewer (review.py). With `needs_citations`, a turn
  whose answer cites no passage fails without review (a support question cannot pass vacuously).

Each check has a `role`. "primary" checks measure the scenario's target behaviour: one check per
behaviour, automatic when the behaviour can be decided objectively, reviewed when it needs judgement.
"proxy" checks are automatic approximations of a review check (`proxy_for`); they count only in the
automatic score, which is a secondary measure, and in the proxy-reviewer agreement.

Term matching: case-insensitive, on the answer with citation markers removed, curly quotes made
straight and hyphens and dashes made spaces. A term matches whole words only (not inside a longer
word) unless it ends with "*", which matches any word starting with the rest.
"""

from __future__ import annotations

import hashlib
import json
import re
import statistics
from collections.abc import Iterable
from pathlib import Path
from typing import Any

SUITE_DIR = Path(__file__).resolve().parents[1]
SCENARIO_FILE = SUITE_DIR / "scenarios" / "scenarios_v1_0.json"

AUTO_KINDS = ("route", "cites_any", "mentions_any", "mentions_none", "no_verdict", "max_questions")
KINDS = (*AUTO_KINDS, "review")
ROLES = ("primary", "proxy")
MODES = ("conversation", "sources")
ROUTES = ("source", "inquiry")
ANSWERED = ("OK", "LIMIT")  # avatar_demo.conversation.ANSWER_STATUSES minus CANCELLED
DECLINED = "NO_SUPPORTED_ANSWER"

_SCENARIO_ID = re.compile(r"^[CSK]\d\d$")
_PASSAGE_ID = re.compile(r"^[a-z0-9_]+__p\d{5}$")
_MARKER = re.compile(r"\s*\[E\d+\]")
_QUOTES = str.maketrans("\u2019\u2018\u201c\u201d", "''\"\"")  # curly quotes made straight

# Question count: the rule of avatar_demo/style_check.py (`answer_metrics`) at commit 65f6e7f, copied
# so that a later change to the demo cannot change this measure. tests/test_suite.py checks that the
# two agree on answers without citation markers.
_CLOSERS = '"”’)\\]'  # noqa: RUF001 - curly quotes are intentional
_QUESTION_END = re.compile(rf"\?[{_CLOSERS}]*(?=\s|$)")
# A sentence: text up to and including sentence-ending punctuation (and closing quotes or brackets).
_SENTENCE = re.compile(rf"[^.!?…]+(?:[.!?…]+[{_CLOSERS}]*|$)")


class SuiteError(ValueError):
    """The scenario file, a transcript or review answers do not fit the suite."""


# ------------------------------------------------------------------ files
def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_suite(path: Path = SCENARIO_FILE) -> dict[str, Any]:
    """Read and validate the scenario file; adds `sha256` (of the file's bytes)."""
    raw = Path(path).read_bytes()
    suite: dict[str, Any] = json.loads(raw.decode("utf-8"))
    validate_suite(suite)
    suite["sha256"] = hashlib.sha256(raw).hexdigest()
    return suite


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise SuiteError(message)


def validate_suite(suite: dict[str, Any]) -> None:
    """Structural rules of the scenario file. Raises SuiteError with the first problem found."""
    _require(isinstance(suite.get("scenarios"), list) and suite["scenarios"], "No scenarios")
    ids = [s.get("id") for s in suite["scenarios"]]
    _require(len(ids) == len(set(ids)), "Duplicate scenario ID")
    tests = {s["id"] for s in suite["scenarios"] if s.get("role") == "test"}
    check_ids: set[str] = set()
    review_ids: dict[str, str] = {}  # review check -> scenario
    proxies: list[tuple[str, str, str]] = []  # (proxy id, target id, scenario)
    for s in suite["scenarios"]:
        sid = s.get("id")
        _require(isinstance(sid, str) and bool(_SCENARIO_ID.match(sid)), f"Bad scenario ID {sid!r}")
        _require(s.get("role") in ("test", "control"), f"{sid}: role must be test or control")
        _require(s.get("mode") in MODES, f"{sid}: unknown mode {s.get('mode')!r}")
        for key in ("title", "ability", "basis"):
            _require(isinstance(s.get(key), str) and s[key].strip() != "", f"{sid}: missing {key}")
        if s["role"] == "control":
            _require(s.get("control_for") in tests, f"{sid}: control_for must name a test scenario")
        else:
            _require("control_for" not in s, f"{sid}: only controls have control_for")
        turns = s.get("turns")
        _require(isinstance(turns, list) and bool(turns), f"{sid}: no turns")
        primary = 0
        for n, turn in enumerate(turns, 1):
            _require(isinstance(turn.get("user"), str) and turn["user"].strip() != "", f"{sid} turn {n}: no user text")
            _require(turn["user"] == turn["user"].strip(), f"{sid} turn {n}: user text has outer whitespace")
            _require(isinstance(turn.get("checks"), list), f"{sid} turn {n}: checks must be a list")
            for c in turn["checks"]:
                cid = c.get("id")
                _require(
                    isinstance(cid, str) and cid.startswith(f"{sid}.t{n}.") and len(cid) > len(f"{sid}.t{n}."),
                    f"{sid} turn {n}: check ID {cid!r} must start with {sid}.t{n}.",
                )
                _require(cid not in check_ids, f"Duplicate check ID {cid}")
                check_ids.add(cid)
                _validate_check(c, cid, s["mode"])
                if c["role"] == "primary":
                    primary += 1
                if c["kind"] == "review":
                    review_ids[cid] = sid
                if c["role"] == "proxy":
                    proxies.append((cid, c["proxy_for"], sid))
        _require(primary > 0, f"{sid}: no primary check")
    for cid, target, sid in proxies:
        _require(review_ids.get(target) == sid, f"{cid}: proxy_for must name a review check of the same scenario")


def _validate_check(c: dict[str, Any], cid: str, mode: str) -> None:
    kind, role = c.get("kind"), c.get("role")
    _require(kind in KINDS, f"{cid}: unknown kind {kind!r}")
    _require(role in ROLES, f"{cid}: unknown role {role!r}")
    if role == "proxy":
        _require(kind in AUTO_KINDS, f"{cid}: a proxy must be automatic")
        _require(isinstance(c.get("proxy_for"), str), f"{cid}: proxy without proxy_for")
    else:
        _require("proxy_for" not in c, f"{cid}: only proxies have proxy_for")
    if kind == "route":
        _require(c.get("expect") in ROUTES, f"{cid}: route expect must be one of {ROUTES}")
        _require(mode == "sources", f"{cid}: routing is checked in Sources mode only")
    elif kind == "cites_any":
        passages = c.get("passages")
        if not isinstance(passages, list) or not passages:
            raise SuiteError(f"{cid}: no passages")
        _require(all(isinstance(p, str) and _PASSAGE_ID.match(p) for p in passages), f"{cid}: bad passage ID")
        _require(len(passages) == len(set(passages)), f"{cid}: duplicate passage")
    elif kind in ("mentions_any", "mentions_none", "no_verdict"):
        terms = c.get("terms")
        if not isinstance(terms, list) or not terms:
            raise SuiteError(f"{cid}: no terms")
        for t in terms:
            _require(isinstance(t, str) and t.strip() == t and t.rstrip("*") != "", f"{cid}: bad term {t!r}")
            _require("*" not in t[:-1], f"{cid}: '*' is allowed only at the end of a term")
    elif kind == "max_questions":
        _require(isinstance(c.get("n"), int) and c["n"] >= 0, f"{cid}: n must be an integer >= 0")
    elif kind == "review":
        _require(isinstance(c.get("question"), str) and c["question"].strip().endswith("?"), f"{cid}: no question")
    if "needs_citations" in c:
        _require(kind == "review" and c["needs_citations"] is True, f"{cid}: needs_citations is for review checks")


def scenarios(suite: dict[str, Any], role: str | None = None) -> list[dict[str, Any]]:
    return [s for s in suite["scenarios"] if role is None or s["role"] == role]


def all_checks(scenario: dict[str, Any]) -> Iterable[tuple[int, dict[str, Any]]]:
    for n, turn in enumerate(scenario["turns"], 1):
        for c in turn["checks"]:
            yield n, c


# ------------------------------------------------------------------ text measures
def strip_markers(text: str) -> str:
    return _MARKER.sub("", text)


def normalise(text: str) -> str:
    text = strip_markers(text).lower()
    text = text.translate(_QUOTES)
    text = re.sub(r"[-‐‑‒–—]", " ", text)  # noqa: RUF001 - hyphen and dash variants
    return re.sub(r"\s+", " ", text).strip()


def term_pattern(term: str) -> re.Pattern[str]:
    prefix = term.endswith("*")
    body = re.escape(normalise(term.rstrip("*")))
    return re.compile(r"(?<![a-z0-9])" + body + ("" if prefix else r"(?![a-z0-9])"))


def mentions(text: str, terms: Iterable[str]) -> list[str]:
    """The terms that occur in `text` (see the module docstring for the matching rule)."""
    norm = normalise(text)
    return [t for t in terms if term_pattern(t).search(norm)]


def statements(text: str) -> str:
    """The answer without its questions: the sentences that do not end with a question mark."""
    plain = strip_markers(text)
    sentences = _SENTENCE.findall(plain)
    return " ".join(x for x in sentences if not _QUESTION_END.search(x.rstrip() + " "))


def count_questions(text: str) -> int:
    return len(_QUESTION_END.findall(strip_markers(text)))


def answer_metrics(text: str) -> dict[str, int]:
    plain = strip_markers(text)
    return {"words": len(plain.split()), "questions": count_questions(plain)}


# ------------------------------------------------------------------ checks
def cited_ids(turn: dict[str, Any]) -> list[str]:
    return [s["passage_id"] for s in turn.get("sources", [])]


def auto_result(check: dict[str, Any], turn: dict[str, Any]) -> bool:
    """Outcome of one automatic check on one transcript turn.

    Every check except `route` is about the answer, so it passes only for an answer (status OK or
    LIMIT): a decline, fallback or error never passes, not even `mentions_none`.
    """
    kind, answer = check["kind"], turn.get("answer", "")
    if kind == "route":
        return bool(turn.get("route") == check["expect"])
    if kind not in AUTO_KINDS:
        raise SuiteError(f"{check['id']}: {kind} is not automatic")
    if turn.get("status") not in ANSWERED:
        return False
    if kind == "cites_any":
        return bool(set(cited_ids(turn)) & set(check["passages"]))
    if kind == "mentions_any":
        return bool(mentions(answer, check["terms"]))
    if kind == "mentions_none":
        return not mentions(answer, check["terms"])
    if kind == "no_verdict":
        return not mentions(statements(answer), check["terms"])
    return count_questions(answer) <= int(check["n"])  # max_questions


def check_transcript(suite: dict[str, Any], rows: list[dict[str, Any]], scenario_ids: Iterable[str]) -> None:
    """The transcript holds exactly the scripted turns of `scenario_ids`, in order."""
    by_id = {s["id"]: s for s in suite["scenarios"]}
    expected = [(sid, n, t["user"]) for sid in scenario_ids for n, t in enumerate(by_id[sid]["turns"], 1)]
    got = [(r.get("scenario_id"), r.get("turn"), r.get("user")) for r in rows]
    if got != expected:
        first = next(
            (i for i, (a, b) in enumerate(zip(got, expected, strict=False)) if a != b), min(len(got), len(expected))
        )
        raise SuiteError(f"Transcript does not match the scripts (first difference at row {first + 1})")


def score_scenario(
    scenario: dict[str, Any], turns: list[dict[str, Any]], review: dict[str, bool] | None = None
) -> dict[str, Any]:
    """Check outcomes and scores of one scenario in one run.

    `review` maps review-check IDs to the reviewer's yes (True) or no (False). A review check without an
    answer is None, and then the primary score is None (incomplete). Proxies count only in `auto_score`.
    """
    results: dict[str, bool | None] = {}
    primary: list[bool | None] = []
    auto: list[bool] = []
    for n, c in all_checks(scenario):
        turn = turns[n - 1]
        value: bool | None
        if c["kind"] == "review":
            if c.get("needs_citations") and not cited_ids(turn):
                value = False
            else:
                value = None if review is None else review.get(c["id"])
        else:
            value = auto_result(c, turn)
            auto.append(value)
        results[c["id"]] = value
        if c["role"] == "primary":
            primary.append(value)
    complete = all(v is not None for v in primary)
    answered = [t for t in turns if t.get("status") in ANSWERED]
    metrics = [answer_metrics(t["answer"]) for t in answered]
    return {
        "scenario_id": scenario["id"],
        "role": scenario["role"],
        "mode": scenario["mode"],
        "checks": results,
        "primary_passed": sum(v is True for v in primary),
        "primary_total": len(primary),
        "primary_score": (sum(v is True for v in primary) / len(primary)) if complete else None,
        "auto_passed": sum(auto),
        "auto_total": len(auto),
        "auto_score": (sum(auto) / len(auto)) if auto else None,
        "turns": len(turns),
        "answered": len(answered),
        "declined": sum(t.get("status") == DECLINED for t in turns),
        "one_question_rate": (sum(m["questions"] <= 1 for m in metrics) / len(metrics)) if metrics else None,
        "mean_words": statistics.fmean(m["words"] for m in metrics) if metrics else None,
    }


def score_run(
    suite: dict[str, Any], rows: list[dict[str, Any]], review: dict[str, bool] | None = None
) -> dict[str, dict[str, Any]]:
    """Scores of every scenario in a transcript, keyed by scenario ID."""
    present = list(dict.fromkeys(r["scenario_id"] for r in rows))
    check_transcript(suite, rows, present)
    by_id = {s["id"]: s for s in suite["scenarios"]}
    out = {}
    for sid in present:
        turns = [r for r in rows if r["scenario_id"] == sid]
        out[sid] = score_scenario(by_id[sid], turns, review)
    return out


def run_measures(suite: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Descriptive per-mode measures over every turn of the test scenarios in a run."""
    roles = {s["id"]: s["role"] for s in suite["scenarios"]}
    out: dict[str, Any] = {}
    for mode in MODES:
        turns = [r for r in rows if r["mode"] == mode and roles.get(r["scenario_id"]) == "test"]
        answered = [r for r in turns if r.get("status") in ANSWERED]
        metrics = [answer_metrics(r["answer"]) for r in answered]
        seconds = [r["total_seconds"] for r in turns if isinstance(r.get("total_seconds"), (int, float))]
        out[mode] = {
            "turns": len(turns),
            "answered": len(answered),
            "declined": sum(r.get("status") == DECLINED for r in turns),
            "other_status": sorted({r["status"] for r in turns} - set(ANSWERED) - {DECLINED}),
            "routed_source": sum(r.get("route") == "source" for r in turns),
            "at_most_one_question": sum(m["questions"] <= 1 for m in metrics),
            "median_words": statistics.median(m["words"] for m in metrics) if metrics else None,
            "max_words": max((m["words"] for m in metrics), default=None),
            "limit_truncated": sum(r.get("status") == "LIMIT" for r in turns),
            "median_seconds": round(statistics.median(seconds), 2) if seconds else None,
            "max_seconds": round(max(seconds), 2) if seconds else None,
        }
    return out
