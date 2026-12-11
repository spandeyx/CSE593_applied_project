"""Scenario suite v1.0: run scripted conversations, check determinism, review blind, analyse.

Run from the suite folder with the demo's interpreter (see README.md):

  python -m runtime.cli run --system demo_v1_0                 # all scenarios, about 15 minutes
  python -m runtime.cli same RUN_A RUN_B                       # determinism: identical transcripts?
  python -m runtime.cli review-export --runs RUN_A RUN_B --out DIR
  python -m runtime.cli review-freeze DIR
  python -m runtime.cli analyse --before RUN --after RUN --before-repeat RUN --review DIR
  python -m runtime.cli report RUN                             # every answer, readable (see below)

A run folder holds `identity.json` (what produced the run, with its fingerprint), `transcript.jsonl`
(one row per scripted turn) and the demo's own session logs. Runs are never overwritten.

`run_report.md` shows every answer with its automatic check outcomes. A run of a development scenario
file writes it at once. A run of the test scenarios does not: the pre-registration keeps their answers
unread until the after run is complete, and `report` writes it then.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import review as review_mod
from .fingerprint import (
    REPO_ROOT,
    canonical,
    environment,
    fingerprint,
    git_state,
    measure_sha256,
    sha256_text,
    suite_identity,
)
from .stats import holm, paired_summary
from .suite import (
    SCENARIO_FILE,
    SuiteError,
    all_checks,
    answer_metrics,
    auto_result,
    check_transcript,
    load_suite,
    run_measures,
    scenarios,
    score_run,
)

RESULTS_DIR = REPO_ROOT / "results" / "scenario_suite_v1_0"
IDENTITY = "identity.json"
REPORT = "run_report.md"
TRANSCRIPT = "transcript.jsonl"
# Everything a turn produced except timings: two runs are identical when these agree on every turn.
DETERMINISTIC_KEYS = (
    "scenario_id",
    "turn",
    "user",
    "status",
    "answer",
    "note",
    "route",
    "route_rule",
    "grounded",
    "grounded_status",
    "sources",
    "found_passages",
    "prompt_sha256",
    "input_tokens",
    "generated_tokens",
    "dropped_oldest_pairs",
    "generation_reached_limit",
    "voice_mode",
    "answers",
    "error",
)
SECONDARY = ("auto_score", "one_question_rate", "mean_words")


def stamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


# ------------------------------------------------------------------ run
def turn_row(scenario: dict[str, Any], n: int, user: str, r: Any, total_seconds: float) -> dict[str, Any]:
    """One transcript row from the demo's TurnResult."""
    return {
        "scenario_id": scenario["id"],
        "role": scenario["role"],
        "mode": scenario["mode"],
        "turn": n,
        "user": user,
        "status": r.status,
        "answer": r.answer,
        "note": r.note,
        "route": r.route,
        "route_rule": r.route_rule,
        "grounded": r.grounded,
        "grounded_status": r.grounded_status,
        "sources": [
            {k: s.get(k, "") for k in ("passage_id", "marker", "work", "speaker", "excerpt")} for s in r.sources
        ],
        "found_passages": [p["passage_id"] for p in r.passages],
        "prompt_sha256": r.prompt_sha256,
        "input_tokens": r.input_tokens,
        "generated_tokens": r.generated_tokens,
        "dropped_oldest_pairs": r.dropped_oldest_pairs,
        "generation_reached_limit": r.generation_reached_limit,
        "voice_mode": r.voice_mode,
        "answers": r.answers,
        "error": r.error,
        "first_text_seconds": r.first_text_seconds,
        "elapsed_seconds": r.elapsed_seconds,
        "total_seconds": round(total_seconds, 3),
    }


def transcript_sha256(rows: list[dict[str, Any]]) -> str:
    return sha256_text(canonical([{k: row.get(k) for k in DETERMINISTIC_KEYS} for row in rows]))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def select(suite: dict[str, Any], ids: list[str] | None) -> list[str]:
    known = [s["id"] for s in scenarios(suite, "test")] + [s["id"] for s in scenarios(suite, "control")]
    if not ids:
        return known
    unknown = sorted(set(ids) - set(known))
    if unknown:
        raise SuiteError(f"Unknown scenarios: {unknown}")
    return [sid for sid in known if sid in set(ids)]  # file order, each once


def run(a: argparse.Namespace) -> int:
    from .systems import build_system

    suite = load_suite(a.scenario_file)
    ids = select(suite, a.scenarios)
    run_id = f"{a.system}__{stamp()}" + (f"__{a.label}" if a.label else "")
    out = Path(a.out_root) / run_id
    if out.exists():
        raise SuiteError(f"{out} exists")
    git = git_state()
    print(f"Loading {a.system} …", flush=True)
    system = build_system(a.system, device=a.device, hash_weights=not a.no_weight_hash)
    identity: dict[str, Any] = {
        "run": {"run_id": run_id, "started_utc": datetime.now(UTC).isoformat(), "completed": False},
        "git": git,
        "suite": suite_identity(suite),
        "system": system.identity(),
        "environment": environment(),
        "scenarios_run": ids,
    }
    identity["fingerprint"] = fingerprint(identity)
    out.mkdir(parents=True)
    (out / IDENTITY).write_text(json.dumps(identity, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Run {run_id}; fingerprint {identity['fingerprint'][:12]}; git clean: {git.get('clean')}", flush=True)
    by_id = {s["id"]: s for s in suite["scenarios"]}
    rows: list[dict[str, Any]] = []
    with (out / TRANSCRIPT).open("w", encoding="utf-8") as f:
        for sid in ids:
            scenario = by_id[sid]
            session = system.new_session(scenario["mode"], out / "sessions", sid)
            for n, turn in enumerate(scenario["turns"], 1):
                t0 = time.monotonic()
                r = session.turn(turn["user"], on_text=lambda _fragment: None)
                row = turn_row(scenario, n, turn["user"], r, time.monotonic() - t0)
                rows.append(row)
                f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
                f.flush()
                checks = [c for c in turn["checks"] if c["kind"] != "review"]
                passed = sum(auto_result(c, row) for c in checks)
                print(
                    f"[{sid} {n}/{len(scenario['turns'])}] {row['status']} route={row['route'] or '-'} "
                    f"{answer_metrics(row['answer'])['words']} words, {row['total_seconds']:.1f} s; "
                    f"automatic checks {passed}/{len(checks)}",
                    flush=True,
                )
    identity["run"].update(completed=True, finished_utc=datetime.now(UTC).isoformat())
    identity["transcript_sha256"] = transcript_sha256(rows)
    (out / IDENTITY).write_text(json.dumps(identity, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if suite["sha256"] != load_suite(SCENARIO_FILE)["sha256"]:
        (out / REPORT).write_text(run_report(suite, identity, rows), encoding="utf-8")
    print(f"Done: {out}\nTranscript hash {identity['transcript_sha256']}", flush=True)
    return 0


def report(a: argparse.Namespace) -> int:
    suite = load_suite(a.scenario_file)
    identity, rows = load_run(a.run)
    check_transcript(suite, rows, identity["scenarios_run"])
    path = Path(a.run) / REPORT
    path.write_text(run_report(suite, identity, rows), encoding="utf-8")
    print(f"Wrote {path}")
    return 0


def run_report(suite: dict[str, Any], identity: dict[str, Any], rows: list[dict[str, Any]]) -> str:
    """Every answer with its automatic check outcomes (not blind: for reading, not for review)."""
    scores = score_run(suite, rows)
    by_id = {s["id"]: s for s in suite["scenarios"]}
    lines = [
        f"# Run {identity['run']['run_id']}",
        "",
        f"System `{identity['system']['name']}`; fingerprint `{identity['fingerprint']}`; "
        f"transcript `{identity.get('transcript_sha256')}`; git `{identity['git'].get('commit')}` "
        f"(clean: {identity['git'].get('clean')}).",
        "",
        "Automatic checks only; review checks are scored blind later. Development reading only.",
        "",
        "| Scenario | Mode | Automatic checks passed | Answered | Declined |",
        "|---|---|---|---|---|",
    ]
    for sid, s in scores.items():
        lines.append(
            f"| {sid} | {s['mode']} | {s['auto_passed']}/{s['auto_total']} | {s['answered']} | {s['declined']} |"
        )
    for sid in scores:
        scenario = by_id[sid]
        lines += ["", f"## {sid}: {scenario['title']} ({scenario['mode']})", ""]
        checks_by_turn: dict[int, list[dict[str, Any]]] = {}
        for n, c in all_checks(scenario):
            checks_by_turn.setdefault(n, []).append(c)
        for row in (r for r in rows if r["scenario_id"] == sid):
            lines += [f"**{row['turn']}. User:** {row['user']}", ""]
            lines += [f"> {x}" if x else ">" for x in (row["answer"] or "(no answer)").splitlines()]
            m = answer_metrics(row["answer"])
            lines += [
                "",
                f"`{row['status']}, route {row['route'] or '-'}, {m['words']} words, {m['questions']} questions, "
                f"{row['total_seconds']:.1f} s`" + (f" — note: {row['note']}" if row["note"] else ""),
            ]
            if row["sources"]:
                lines.append(
                    "Cited: " + ", ".join(s["passage_id"].split("__")[-1] + f" ({s['work']})" for s in row["sources"])
                )
            for c in checks_by_turn.get(row["turn"], []):
                outcome = scores[sid]["checks"][c["id"]]
                shown = "review" if outcome is None else ("pass" if outcome else "FAIL")
                lines.append(f"- {c['id']} ({c['kind']}, {c['role']}): {shown}")
            lines.append("")
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ determinism
def load_run(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    path = Path(path)
    identity = json.loads((path / IDENTITY).read_text(encoding="utf-8"))
    if not identity["run"].get("completed"):
        raise SuiteError(f"{path.name} did not complete")
    rows = read_jsonl(path / TRANSCRIPT)
    if transcript_sha256(rows) != identity.get("transcript_sha256"):
        raise SuiteError(f"{path.name}: transcript differs from the hash recorded at the end of the run")
    return identity, rows


def compare_runs(
    a: tuple[dict[str, Any], list[dict[str, Any]]], b: tuple[dict[str, Any], list[dict[str, Any]]]
) -> dict[str, Any]:
    (ia, ra), (ib, rb) = a, b
    diffs = []
    for x, y in zip(ra, rb, strict=False):
        keys = [k for k in DETERMINISTIC_KEYS if x.get(k) != y.get(k)]
        if keys:
            diffs.append({"scenario_id": x["scenario_id"], "turn": x["turn"], "fields": keys})
    return {
        "same_fingerprint": ia["fingerprint"] == ib["fingerprint"],
        "same_transcript": ia["transcript_sha256"] == ib["transcript_sha256"],
        "rows": [len(ra), len(rb)],
        "differing_turns": diffs,
    }


def same(a: argparse.Namespace) -> int:
    result = compare_runs(load_run(a.run_a), load_run(a.run_b))
    print(json.dumps(result, indent=2))
    return 0 if result["same_fingerprint"] and result["same_transcript"] else 1


# ------------------------------------------------------------------ review
def review_export(a: argparse.Namespace) -> int:
    suite = load_suite(a.scenario_file)
    runs, meta = {}, {}
    for path in a.runs:
        identity, rows = load_run(path)
        check_transcript(suite, rows, identity["scenarios_run"])
        run_id = identity["run"]["run_id"]
        runs[run_id] = rows
        meta[run_id] = {"fingerprint": identity["fingerprint"], "transcript_sha256": identity["transcript_sha256"]}
    result = review_mod.export(suite, runs, meta, Path(a.out))
    print(f"Exported {result['items']} items with {result['questions']} questions to {a.out}")
    return 0


def review_freeze(a: argparse.Namespace) -> int:
    result = review_mod.freeze(Path(a.review_dir))
    print(f"Frozen: {result['answers']} answers on {result['items']} items")
    return 0


# ------------------------------------------------------------------ analysis
def _gate(identity: dict[str, Any], suite: dict[str, Any], official: bool) -> list[str]:
    """Problems that make a run unfit for the pre-registered analysis."""
    problems = []
    s = identity["suite"]
    if s["scenario_file_sha256"] != suite["sha256"]:
        problems.append("scenario file differs from the current one")
    if s["measure_sha256"] != measure_sha256():
        problems.append("measure code differs from the current one")
    tests = [x["id"] for x in scenarios(suite, "test")]
    if not set(tests) <= set(identity["scenarios_run"]):
        problems.append("not every test scenario was run")
    if official:
        if not identity["git"].get("clean"):
            problems.append("the working tree was not clean")
        if not identity["system"].get("weights"):
            problems.append("model weights were not hashed")
        prereg = s.get("preregistration_sha256")
        if not prereg or prereg != suite_identity(suite)["preregistration_sha256"]:
            problems.append("no pre-registration, or it differs from the current one")
    return problems


def analyse(a: argparse.Namespace) -> int:
    suite = load_suite(a.scenario_file)
    official = not a.development
    before_id, before_rows = load_run(a.before)
    after_id, after_rows = load_run(a.after)
    problems = {name: _gate(i, suite, official) for name, i in (("before", before_id), ("after", after_id))}
    if before_id["suite"]["measure_sha256"] != after_id["suite"]["measure_sha256"]:
        problems["pair"] = ["before and after were scored with different measure code"]
    determinism = None
    if a.before_repeat:
        determinism = compare_runs(load_run(a.before), load_run(a.before_repeat))
    elif official:
        problems.setdefault("pair", []).append("the repeat of the before run (--before-repeat) is missing")
    if any(problems.values()):
        print("Not fit for the pre-registered analysis:\n" + json.dumps(problems, indent=2), file=sys.stderr)
        if official:
            return 2
    reviewed = review_mod.unblind(Path(a.review)) if a.review else None
    runs = {"before": (before_id, before_rows), "after": (after_id, after_rows)}
    scores = {}
    for name, (identity, rows) in runs.items():
        answers = reviewed["answers"].get(identity["run"]["run_id"]) if reviewed else None
        if reviewed and answers is None:
            raise SuiteError(f"The review does not include the {name} run")
        scores[name] = score_run(suite, rows, answers)
    tests = [s["id"] for s in scenarios(suite, "test")]

    def values(name: str, key: str, ids: list[str]) -> dict[str, float | None]:
        return {sid: scores[name][sid][key] for sid in ids}

    def paired(key: str, ids: list[str]) -> dict[str, Any]:
        b, af = values("before", key, ids), values("after", key, ids)
        kept = [sid for sid in ids if b[sid] is not None and af[sid] is not None]
        summary = paired_summary({k: b[k] for k in kept}, {k: af[k] for k in kept})  # type: ignore[misc]
        summary["left_out"] = sorted(set(ids) - set(kept))
        return summary

    primary = paired("primary_score", tests) if reviewed else None
    if primary is not None and primary["left_out"]:
        primary["note"] = "incomplete: some primary review checks have no answer"
    secondary = {key: paired(key, tests) for key in SECONDARY}
    adjusted = holm({k: v["p_sign_flip"] for k, v in secondary.items()})
    for key, value in secondary.items():
        value["p_holm"] = adjusted[key]
    by_mode = {}
    for mode in ("conversation", "sources"):
        ids = [s["id"] for s in scenarios(suite, "test") if s["mode"] == mode]
        by_mode[mode] = {
            key: {name: _mean(values(name, key, ids).values()) for name in runs}
            for key in ("primary_score", "auto_score")
        }
    controls = {
        s["id"]: {name: scores[name][s["id"]]["primary_score"] for name in runs if s["id"] in scores[name]}
        for s in scenarios(suite, "control")
    }
    result = {
        "time_utc": datetime.now(UTC).isoformat(),
        "official": official,
        "problems": problems,
        "runs": {
            name: {
                "run_id": i["run"]["run_id"],
                "system": i["system"]["name"],
                "fingerprint": i["fingerprint"],
                "transcript_sha256": i["transcript_sha256"],
                "git_commit": i["git"].get("commit"),
            }
            for name, (i, _) in runs.items()
        },
        "determinism": determinism,
        "primary": primary,
        "secondary": secondary,
        "by_mode": by_mode,
        "controls": controls,
        "measures": {name: run_measures(suite, rows) for name, (_, rows) in runs.items()},
        "proxy_agreement": proxy_agreement(suite, scores) if reviewed else None,
        "off_script": {name: reviewed["off_script"].get(i["run"]["run_id"]) for name, (i, _) in runs.items()}
        if reviewed
        else None,
        "scores": scores,
    }
    out = Path(a.out) if a.out else RESULTS_DIR / "analyses" / stamp()
    if out.exists():
        raise SuiteError(f"{out} exists")
    out.mkdir(parents=True)
    (out / "analysis.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "analysis.md").write_text(analysis_markdown(result), encoding="utf-8")
    print(analysis_markdown(result))
    print(f"Wrote {out}")
    return 0


def _mean(xs: Any) -> float | None:
    values = [x for x in xs if x is not None]
    return statistics.fmean(values) if values else None


def proxy_agreement(suite: dict[str, Any], scores: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """How often each automatic proxy agrees with the reviewer's answer to the check it approximates."""
    from .stats import cohen_kappa

    pairs = []
    for s in suite["scenarios"]:
        for _, c in all_checks(s):
            if c["role"] != "proxy":
                continue
            for run_scores in scores.values():
                if s["id"] not in run_scores:
                    continue
                checks = run_scores[s["id"]]["checks"]
                if checks.get(c["proxy_for"]) is not None:
                    pairs.append((bool(checks[c["id"]]), bool(checks[c["proxy_for"]])))
    return {
        "pairs": len(pairs),
        "agree": sum(p == r for p, r in pairs),
        "cohen_kappa": cohen_kappa(pairs),
    }


def _fmt(x: Any, digits: int = 3) -> str:
    if x is None:
        return "-"
    if isinstance(x, float):
        return f"{x:.{digits}f}"
    return str(x)


def analysis_markdown(r: dict[str, Any]) -> str:
    lines = ["# Scenario suite v1.0: before/after analysis", ""]
    if not r["official"]:
        lines += ["**Development analysis** (`--development`): not the pre-registered result.", ""]
    for name, run in r["runs"].items():
        lines.append(f"- {name}: `{run['run_id']}` ({run['system']}), fingerprint `{run['fingerprint'][:16]}`")
    if r["determinism"] is not None:
        d = r["determinism"]
        lines.append(
            f"- Determinism (before run repeated): same fingerprint {d['same_fingerprint']}, identical transcripts "
            f"{d['same_transcript']}, differing turns {len(d['differing_turns'])}"
        )
    lines += ["", "## Primary measure", ""]
    p = r["primary"]
    if p is None:
        lines.append("Not available: the blind review has not been done.")
    else:
        lines += _summary_lines("Share of primary checks passed per conversation", p)
    lines += ["", "## Secondary measures (Holm-adjusted within this family)", ""]
    for key, s in r["secondary"].items():
        lines += [*_summary_lines(key, s), f"- Holm-adjusted p: {_fmt(s['p_holm'], 4)}", ""]
    lines += ["## By mode (descriptive)", "", "| Mode | Measure | Before | After |", "|---|---|---|---|"]
    for mode, measures in r["by_mode"].items():
        for key, v in measures.items():
            lines.append(f"| {mode} | {key} | {_fmt(v['before'])} | {_fmt(v['after'])} |")
    lines += ["", "## Single-turn controls (descriptive)", "", "| Control | Before | After |", "|---|---|---|"]
    for cid, v in r["controls"].items():
        lines.append(f"| {cid} | {_fmt(v.get('before'))} | {_fmt(v.get('after'))} |")
    if r["proxy_agreement"]:
        pa = r["proxy_agreement"]
        lines += [
            "",
            f"Proxy checks agree with the reviewer on {pa['agree']}/{pa['pairs']} (kappa {_fmt(pa['cohen_kappa'])}).",
        ]
    lines += [
        "",
        "## Per scenario",
        "",
        "| Scenario | Before primary | After primary | Before auto | After auto |",
        "|---|---|---|---|---|",
    ]
    for sid in r["scores"]["before"]:
        b, af = r["scores"]["before"][sid], r["scores"]["after"].get(sid, {})
        lines.append(
            f"| {sid} | {_fmt(b['primary_score'])} | {_fmt(af.get('primary_score'))} | "
            f"{b['auto_passed']}/{b['auto_total']} | {af.get('auto_passed')}/{af.get('auto_total')} |"
        )
    return "\n".join(lines) + "\n"


def _summary_lines(title: str, s: dict[str, Any]) -> list[str]:
    ci = s["bootstrap_95ci"] or [None, None]
    return [
        f"**{title}** (n = {s['n']}{'; left out: ' + ', '.join(s['left_out']) if s.get('left_out') else ''})",
        "",
        f"- Mean before {_fmt(s['mean_before'])}, after {_fmt(s['mean_after'])}, "
        f"difference {_fmt(s['mean_difference'])} (95% bootstrap CI {_fmt(ci[0])} to {_fmt(ci[1])}), "
        f"d_z {_fmt(s['d_z'], 2)}",
        f"- Wins/ties/losses {s['wins']}/{s['ties']}/{s['losses']}; sign-flip p = {_fmt(s['p_sign_flip'], 4)}; "
        f"sign test p = {_fmt(s['p_sign_test'], 4)}",
    ]


# ------------------------------------------------------------------ main
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument(
        "--scenario-file",
        type=Path,
        default=SCENARIO_FILE,
        help="Scenario file (default: the pre-registered test file; others are for development only)",
    )
    sub = p.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run", help="Run scenarios on a system")
    r.add_argument("--system", required=True)
    r.add_argument("--scenarios", nargs="+", help="Scenario IDs (default: all, in file order)")
    r.add_argument("--device", choices=["auto", "mps", "cuda", "cpu"])
    r.add_argument("--label", help="Suffix for the run folder name")
    r.add_argument("--no-weight-hash", action="store_true", help="Skip hashing the weights (development only)")
    r.add_argument("--out-root", default=str(RESULTS_DIR / "runs"))
    s = sub.add_parser("same", help="Do two runs have the same fingerprint and identical transcripts?")
    s.add_argument("run_a", type=Path)
    s.add_argument("run_b", type=Path)
    e = sub.add_parser("review-export", help="Write the blind review sheet for two or more runs")
    e.add_argument("--runs", nargs="+", type=Path, required=True)
    e.add_argument("--out", type=Path, required=True)
    f = sub.add_parser("review-freeze", help="Validate and freeze the filled review answers")
    f.add_argument("review_dir", type=Path)
    an = sub.add_parser("analyse", help="Pre-registered before/after analysis")
    an.add_argument("--before", type=Path, required=True)
    an.add_argument("--after", type=Path, required=True)
    an.add_argument("--before-repeat", type=Path, help="A second run of the before system (determinism check)")
    an.add_argument("--review", type=Path, help="Review folder with frozen answers")
    an.add_argument("--development", action="store_true", help="Allow runs that fail the gates (not the result)")
    an.add_argument("--out", type=Path)
    rp = sub.add_parser("report", help="Write run_report.md (every answer, readable) for a run")
    rp.add_argument("run", type=Path)
    a = p.parse_args(argv)
    commands = {
        "report": report,
        "run": run,
        "same": same,
        "review-export": review_export,
        "review-freeze": review_freeze,
        "analyse": analyse,
    }
    try:
        return commands[a.command](a)
    except SuiteError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
