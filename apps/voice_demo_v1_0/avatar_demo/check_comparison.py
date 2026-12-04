"""Exact versus corrected S1 checks on new source questions, with the demo's real model.

python -m avatar_demo.check_comparison            # about half an hour on an Apple GPU

Each question is routed (it must be a source question), then answered twice by the S1 system on the
same model: once with the frozen checks (policy "exact", as in the S0-S4 comparison) and once with
the three known false positives corrected (policy "corrected", demo_checks.py, the demo's
default in Sources mode). Decoding is greedy, so the first draft is the same under both; they differ only where a
check differs. One record per question and policy goes to
runtime_outputs/check_comparison/<time>.jsonl, with every draft, its findings and the corrections
that fired; a summary is printed at the end. Read every answer before trusting the numbers: the
checks are mechanical and cannot tell a correct answer from a fluent wrong one.

The questions are new, written for the demo on 2026-12-03; none comes from the comparison's
development or private sets.
"""

from __future__ import annotations

import json
import statistics
import time
from collections import Counter
from typing import Any

from .config import DemoConfig
from .grounded import GroundedEngine
from .runtime import OUTPUT_DIR, load_backend, stamp

# (question, index of the question it follows, or None). A follow-up continues that conversation.
QUESTIONS: tuple[tuple[str, int | None], ...] = (
    ("In the Apology, what does Socrates say the oracle at Delphi told Chaerephon?", None),
    ("Quote what Socrates says in the Apology about the unexamined life.", None),
    ("Why does Socrates in the Apology refuse to propose exile as his penalty?", None),
    ("In the Apology, how does Socrates describe his role in the city of Athens?", None),
    ("In the Crito, what arguments do the Laws give against escaping?", None),
    ("What does Crito say people will think if Socrates does not escape?", None),
    ("What is Euthyphro's first definition of piety, and why does Socrates reject it?", None),
    ("In the Euthyphro, is the pious loved by the gods because it is pious? Quote the passage.", None),
    ("In the Meno, what does the demonstration with the slave boy show?", None),
    ("How does Meno describe the effect Socrates has on him?", None),
    ("What did Nicias say courage is?", None),
    ("In the Laches, how does Laches first define courage?", None),
    ("What does Callicles argue about justice by nature?", None),
    ("In the Gorgias, why does Socrates say it is better to suffer injustice than to do it?", None),
    ("In the Protagoras, does Protagoras think virtue can be taught?", None),
    ("What story does Protagoras tell about Prometheus and Epimetheus?", None),
    ("In the Charmides, what definitions of temperance are offered?", None),
    ("What does Socrates conclude about friendship at the end of the Lysis?", None),
    ("Why does Socrates think that proves the soul learned before birth?", 8),
    ("Quote Socrates saying that he knows nothing.", None),
)
POLICIES = ("exact", "corrected")


def attempt_view(a: dict) -> dict[str, Any]:
    v = a["validation"]
    return {
        "attempt": a["attempt"],
        "status": v["status"],
        "risks": v["risks"],
        "demo_corrections": v.get("demo_corrections", []),
        "generated_tokens": a["generated_tokens"],
        "raw": a["raw"],
    }


def main() -> int:
    cfg = DemoConfig()
    print("Loading model …", flush=True)
    backend = load_backend(cfg)
    engines = {policy: GroundedEngine(backend, cfg, policy=policy) for policy in POLICIES}
    out_dir = OUTPUT_DIR / "check_comparison"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{stamp()}.jsonl"
    histories: dict[tuple[str, int], list[dict]] = {}
    rows = []
    with out.open("w", encoding="utf-8") as f:
        for i, (question, follows) in enumerate(QUESTIONS):
            for policy, engine in engines.items():
                history = histories.get((policy, follows), []) if follows is not None else []
                route = engine.route(history, question)
                t0 = time.monotonic()
                g = engine.turn(history, question, mode="source") if route.kind == "source" else None
                elapsed = round(time.monotonic() - t0, 1)
                row: dict[str, Any] = {
                    "index": i,
                    "question": question,
                    "follows": follows,
                    "policy": policy,
                    "route": route.kind,
                    "route_rule": route.rule,
                }
                if g is not None:
                    histories[(policy, i)] = g.history
                    row.update(
                        status=g.status,
                        mode=g.mode,
                        answer=g.answer,
                        cited_works=[s["work"] for s in g.sources],
                        found_works=[p["work"] for p in g.passages],
                        elapsed_seconds=elapsed,
                        attempts=[attempt_view(a) for a in g.record.get("attempts", [])],
                        reason=g.record.get("reason"),
                    )
                rows.append(row)
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
                print(f"[{i:2d} {policy:9s}] {row.get('status', route.kind)} {elapsed:5.1f}s  {question}", flush=True)
    print(f"\nRecords: {out}")
    for policy in POLICIES:
        mine = [r for r in rows if r["policy"] == policy and "status" in r]
        answered = [r for r in mine if r["status"] != "EVIDENCE_ONLY_FALLBACK"]
        fired = Counter(c for r in mine for a in r["attempts"] for c in a["demo_corrections"])
        print(
            f"{policy:9s}: answered {len(answered)}/{len(mine)}; "
            f"median {statistics.median(r['elapsed_seconds'] for r in mine):.1f} s; "
            f"two attempts {sum(len(r['attempts']) == 2 for r in mine)}; corrections fired {dict(fired)}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
