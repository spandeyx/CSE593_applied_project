"""Development answers of Sources v2 for reading by hand (PROTOCOL_v1_0.md section 8).

The questions are fixed here, before the run, by a stated rule: from the demo's 20 development
questions (`check_comparison.QUESTIONS`), whose Sources v1 answers were read by hand on 2026-12-03
(apps/voice_demo_v1_0/README.md, "Every answer was read"):

- the 6 answers that misread their sources (Euthyphro, Meno geometry, Gorgias, Protagoras on
  teaching virtue, Prometheus and Epimetheus, Lysis);
- the 2 retrieval misses (Chaerephon and the oracle; Meno on the effect Socrates has on him);
- the follow-up to the Meno question (it follows question 8, so it is asked after it);
- 2 answers that were sound, as regression checks (what Crito says people will think; Nicias on
  courage).

Sources v2 runs with its defaults (hybrid retrieval with the rewrite, FactCG). The Sources v1
answers are not run again: decoding is greedy and v1 is unchanged, so the 2026-12-03 reading stands.
The output is `answers.jsonl` (each turn's full record) and `answers.md` (for reading: the answer,
each cited passage with the turns before it, and every draft with its findings and the checker's
scores). Reading is descriptive; nothing is tested.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import gold as goldmod

RESULTS_ROOT = goldmod.REPO_ROOT / "results" / "i1_sources_v1_0" / "dev_answers"
# indices into check_comparison.QUESTIONS, with the 2026-12-03 reading of the v1 answer
SELECTION: tuple[tuple[int, str], ...] = (
    (0, "small slip: retrieval did not find Chaerephon's question; the answer inferred the oracle's words"),
    (5, "sound"),
    (6, "misreading: gives the gods' disagreement as the reason the first definition fails"),
    (8, "misreading: gets the geometry wrong"),
    (9, "retrieval miss reported as absence: the torpedo fish passage was not retrieved"),
    (10, "sound"),
    (13, "misreading: says Socrates challenges the view that doing injustice is worse"),
    (14, "misreading: muddled"),
    (15, "misreading: says the excerpts hold no such story"),
    (17, "misreading: garbles the conclusion"),
    (18, "follow-up to question 8 (v1 reading not separately recorded)"),
)


def _premise(hit: dict, by_id: dict) -> str:
    from avatar_demo.sources_v2 import support

    try:
        return support.premise([hit], by_id)
    except (KeyError, TypeError):
        return f"{hit.get('work', '')}.\n{hit.get('excerpt', '')}"


def turn_view(index: int, question: str, before: str, g: Any, elapsed: float) -> dict[str, Any]:
    attempts = []
    for a in g.record.get("attempts", []):
        v = a["validation"]
        sc = v.get("support_check") or {}
        attempts.append({
            "attempt": a.get("attempt"),
            "raw": a.get("raw"),
            "status": v.get("status"),
            "risks": v.get("risks"),
            "support_action": sc.get("action"),
            "support_sentences": [{k: s[k] for k in ("claim", "refs", "support", "supported")}
                                  for s in sc.get("sentences", [])],
        })  # fmt: skip
    return {
        "index": index,
        "question": question,
        "v1_reading_2026_12_03": before,
        "status": g.status,
        "answer": g.answer,
        "elapsed_seconds": round(elapsed, 1),
        "citations": g.record.get("citations", []),
        "attempts": attempts,
        "rewrite": (g.record.get("retrieval_diagnostics") or {}).get("rewrite"),
    }


def markdown(rows: list[dict], by_id: dict, info: dict) -> str:
    checker = info.get("checker", {}).get("model_id")
    lines = ["# Sources v2 development answers, for reading", "",
             f"Checker: {checker}; retrieval: {info.get('retrieval')}.", ""]  # fmt: skip
    for r in rows:
        lines += [f"## Q{r['index']}: {r['question']}", "", f"v1 (read 2026-12-03): {r['v1_reading_2026_12_03']}", "",
                  f"**v2 status:** {r['status']} ({r['elapsed_seconds']} s)", ""]  # fmt: skip
        if r["rewrite"]:
            lines += [f"Rewrite: {json.dumps(r['rewrite'], ensure_ascii=False)}", ""]
        lines += ["**Answer:**", "", r["answer"], ""]
        for n, hit in enumerate(r["citations"], 1):
            body = _premise(hit, by_id).replace("\n", "\n> ")
            lines += [f"Cited {hit.get('marker') or f'#{n}'} `{hit.get('passage_id')}`:", "", "> " + body, ""]
        for a in r["attempts"]:
            head = f"Draft {a['attempt']}: {a['status']}; findings {a['risks']}"
            lines += [f"{head}; support check {a['support_action']}", ""]
            for s in a["support_sentences"]:
                mark = "ok" if s["supported"] else "FLAGGED"
                lines.append(f"- {mark} {s['support']:.3f} {s['refs']}: {s['claim']}")
            lines += ["", "<details><summary>raw draft</summary>", "", a["raw"] or "", "", "</details>", ""]
    return "\n".join(lines) + "\n"


def run(out_root: Path = RESULTS_ROOT, log: Callable[[str], None] = print) -> Path:
    from avatar_demo.check_comparison import QUESTIONS
    from avatar_demo.config import DemoConfig
    from avatar_demo.runtime import load_backend
    from avatar_demo.sources_v2.engine import SourcesV2Engine

    from .retrieval_eval import git_state

    cfg = DemoConfig()
    engine = SourcesV2Engine(load_backend(cfg), cfg)
    histories: dict[int, list[dict]] = {}
    rows = []
    for index, before in SELECTION:
        question, follows = QUESTIONS[index]
        history = histories.get(follows, []) if follows is not None else []
        t0 = time.monotonic()
        g = engine.turn(list(history), question, mode="source")
        histories[index] = g.history
        rows.append(turn_view(index, question, before, g, time.monotonic() - t0))
        log(f"[{index:2d}] {g.status} {rows[-1]['elapsed_seconds']}s  {question}")
    out = Path(out_root) / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True, exist_ok=False)
    with (out / "answers.jsonl").open("x", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
    (out / "answers.md").write_text(markdown(rows, engine.ctx.by_id, engine.info), encoding="utf-8")
    identity = {"git": git_state(), "engine": engine.info, "selection": SELECTION}
    text = json.dumps(identity, indent=1, ensure_ascii=False, default=str).replace(str(Path.home()), "~")
    (out / "identity.json").write_text(text + "\n", encoding="utf-8")
    log(f"-> {out}")
    return out
