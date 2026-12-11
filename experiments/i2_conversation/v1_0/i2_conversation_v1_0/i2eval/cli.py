"""Commands of the I-2 instrument.

    python -m i2eval.cli validate        # check the planted file and its separation from the I-3 material
    python -m i2eval.cli evaluate        # run the commitment record on the planted dialogues (loads Qwen3-4B)

`evaluate` is meant to run once, at a clean commit (PROTOCOL_v1_0.md section 3). It feeds each
planted dialogue, turn by turn, to a Conversation mode v2 controller exactly as a conversation
would (plan, then record after the turn), with the extraction run at once rather than on a
thread. The result folder holds `result.json` (the measures and the decision), `records.json` (each
dialogue's final record and plans), `report.md` and `identity.json`.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import evaluate as ev
from . import planted as pl

RESULTS = pl.REPO_ROOT / "results" / "i2_conversation_v1_0" / "planted"


def git_state() -> dict[str, Any]:
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=pl.REPO_ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()

    watched = ["apps/voice_demo_v1_0/avatar_demo", "experiments/i2_conversation"]
    changed = git("status", "--porcelain", "--", *watched).splitlines()
    return {"commit": git("rev-parse", "HEAD"), "changed_or_untracked": changed, "clean": not changed}


def identity(extra: dict[str, Any]) -> dict[str, Any]:
    v2 = pl.APP_DIR / "avatar_demo" / "socratic_v2"
    return {
        "protocol_sha256": pl.sha256(pl.PROTOCOL),
        "planted_sha256": pl.sha256(pl.PLANTED_FILE),
        "evaluator_sha256": {p.name: pl.sha256(p) for p in sorted((pl.PACKAGE_DIR / "i2eval").glob("*.py"))},
        "socratic_v2_sha256": {p.name: pl.sha256(p) for p in sorted(v2.glob("*.py"))},
        "git": git_state(),
        **extra,
    }


def run_dialogue(controller: Any, dialogue: dict[str, Any]) -> dict[str, Any]:
    messages: list[dict[str, str]] = []
    plans = []
    for n, turn in enumerate(dialogue["turns"], 1):
        if turn["partner"]:
            messages.append({"role": "assistant", "content": turn["partner"]})
        plans.append(controller.plan(turn["user"], n, None).record() | {"turn": n})
        controller.after_answer(list(messages), turn["user"])
        messages.append({"role": "user", "content": turn["user"]})
    controller.wait()
    return {"record": controller.record(), "plans": plans}


def report(result: dict[str, Any], ident: dict[str, Any]) -> str:
    def r(x: dict[str, Any]) -> str:
        ci = x["wilson95"]
        return f"{x['k']}/{x['n']} = {x['rate']}" + (f" [{ci[0]}, {ci[1]}]" if ci else "")

    t = result["tensions"]
    lines = [
        "# I-2 commitment record on the planted dialogues",
        "",
        f"Commit `{ident['git']['commit'][:12]}`, clean: {ident['git']['clean']}. Planted file "
        f"`{ident['planted_sha256'][:12]}`; protocol `{ident['protocol_sha256'][:12]}`.",
        "",
        "| Measure | Value (Wilson 95%) |",
        "|---|---|",
        f"| Precision | {r(result['precision'])} |",
        f"| Recall | {r(result['recall'])} |",
        f"| Kind correct (matched items) | {r(result['kind'])} |",
        f"| Hedges kept as hypothetical | {r(result['hedges_kept'])} |",
        f"| Other items recorded as hypothetical | {r(result['false_hedges'])} |",
        f"| Attribution errors (decoys recorded as agreed) | {result['attribution_errors']} |",
        f"| Grounding rate (proposed items that passed the checks) | {r(result['grounding'])} |",
        f"| Withdrawals found | {r(result['withdrawals']['found'])}; false {result['withdrawals']['false']} |",
        "",
        f"Drop reasons: {json.dumps(result['drop_reasons'])}",
        "",
        f"Tensions: {t['planted']} planted; NLI threshold {t['threshold']}.",
        "",
        "| Rule | Planted found | False | Arguable raised |",
        "|---|---|---|---|",
    ]
    for rule, x in t["rules"].items():
        lines.append(
            f"| {rule} | {len(x['found'])} ({', '.join(x['found']) or 'none'}) | {x['false']} "
            f"| {x['arguable_raised']} |"
        )
    d = result["decision"]
    lines += [
        "",
        f"**Decision (section 6):** record feeds the reply prompt: **{d['record_on']}** ({json.dumps(d['checks'])}).",
        "",
        "By turn position (planted required / recorded / matched):",
        "",
        "| Turn | Planted | Recorded | Matched |",
        "|---|---|---|---|",
    ]
    lines += [f"| {n} | {b['required']} | {b['recorded']} | {b['matched']} |" for n, b in result["by_turn"].items()]
    x = result["extraction"]
    lines += [
        "",
        f"Extraction: {x['calls']} calls, {x['parse_failures']} parse failures, {x['limit_hits']} token-limit hits, "
        f"mean {x['seconds_mean']} s (max {x['seconds_max']}), mean {x['tokens_mean']} tokens.",
        "",
        f"Moves chosen on the scripted user turns (descriptive): {json.dumps(result['moves'])}",
        "",
        "## Recorded items with no planted match (for reading)",
        "",
    ]
    lines += [
        f'- {u["dialogue"]} t{u["turn"]} {u["kind"]}: "{u["quote"]}"'
        + (f' (agreeing to "{u["asked"]}")' if u["asked"] else "")
        + f" - proposition: {u['proposition']}"
        for u in result["unmatched_recorded"]
    ] or ["(none)"]
    lines += ["", "## Planted items not recorded", ""]
    lines += [
        f"- {m['dialogue']} t{m['turn']} {m['id']} {m['kinds']}: {m['quotes'][0]!r}" for m in result["missed"]
    ] or ["(none)"]
    lines += [
        "",
        "## Tension pairs",
        "",
        "| Dialogue | Recorded pair | Planted pair | NLI | Model listed | Planted | Arguable |",
    ]
    lines += ["|---|---|---|---|---|---|---|"]
    lines += [
        f"| {p['dialogue']} | {p['new']}-{p['earlier']} | {p['planted_pair']} | {p['nli']} | {p['model_listed']} | "
        f"{p['planted']} | {p['arguable']} |"
        for p in result["tension_rows"]
    ]
    return "\n".join(lines) + "\n"


def cmd_validate(_: argparse.Namespace) -> int:
    data = pl.load()
    sep = pl.separation(data)
    print(json.dumps({"summary": pl.summary(data), "separation": sep}, indent=1))
    return 0 if sep["ok"] else 1


def cmd_evaluate(a: argparse.Namespace) -> int:
    data = pl.load()
    sep = pl.separation(data)
    if not sep["ok"]:
        print(f"Separation rule broken: {sep}", file=sys.stderr)
        return 1
    from avatar_demo.config import DemoConfig
    from avatar_demo.runtime import load_backend
    from avatar_demo.socratic_v2 import tensions
    from avatar_demo.socratic_v2.controller import SocraticController
    from avatar_demo.socratic_v2.extract import Extractor
    from avatar_demo.sources_v2 import models
    from avatar_demo.sources_v2.support import NLI

    cfg = DemoConfig().with_overrides(device=a.device)
    backend = load_backend(cfg)
    nli = NLI(cfg.hf_cache, device="cpu")
    runs = {}
    info: dict[str, Any] = {}
    for d in data["dialogues"]:
        ctl = SocraticController(Extractor(backend), nli, background=False)
        info = ctl.info
        runs[d["id"]] = run_dialogue(ctl, d)
        rec = runs[d["id"]]["record"]
        print(f"{d['id']}: {len(rec['items'])} items, {len(rec['tensions'])} pairs", flush=True)
    result = ev.summarise(data, runs, tensions.THRESHOLD)
    backend_info = {k: v for k, v in backend.info.items() if k not in ("snapshot", "load_seconds")}
    ident = identity(
        {"controller": info, "backend": backend_info, "nli": models.identity(models.NLI), "separation": sep}
    )
    out = Path(a.out_root) / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True, exist_ok=False)
    home = str(Path.home())
    for name, obj in (("result.json", result), ("records.json", runs), ("identity.json", ident)):
        text = json.dumps(obj, indent=1, ensure_ascii=False, default=str).replace(home, "~")
        (out / name).write_text(text + "\n", encoding="utf-8")
    (out / "report.md").write_text(report(result, ident), encoding="utf-8")
    print(report(result, ident))
    print(f"-> {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate", help="Check the planted file and its separation").set_defaults(fn=cmd_validate)
    e = sub.add_parser("evaluate", help="Run the commitment record on the planted dialogues")
    e.add_argument("--device", choices=["auto", "mps", "cuda", "cpu"])
    e.add_argument("--out-root", type=Path, default=RESULTS)
    e.set_defaults(fn=cmd_evaluate)
    a = p.parse_args(argv)
    code: int = a.fn(a)
    return code


if __name__ == "__main__":
    sys.exit(main())
