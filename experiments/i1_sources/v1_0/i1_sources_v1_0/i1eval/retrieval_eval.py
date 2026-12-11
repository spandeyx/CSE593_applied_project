"""Retrieval evaluation on the gold set: configurations R0-R4, measures and tests (PROTOCOL_v1_0.md 4-6).

For each of the 40 questions and each configuration the evaluator records the ranking (top 20),
the 4 primary passages, the passages given to the model (primary and context, before any trimming
for the input budget) and their characters, and the rewrite of a follow-up (R4). The measures are
computed per question; the tests compare R4 with R0.

A follow-up's history holds its earlier question and a placeholder answer: the frozen retriever
and the rewriter read only the user's questions, so the answer text does not change retrieval.
"""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from typing import Any

from . import gold as goldmod
from .stats import holm, paired

APP_DIR = goldmod.APP_DIR
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

CONFIGS = ("frozen", "window_bm25", "hybrid_lexical", "hybrid", "hybrid_rewrite")
LABELS = {"frozen": "R0", "window_bm25": "R1", "hybrid_lexical": "R2", "hybrid": "R3", "hybrid_rewrite": "R4"}
MEASURES = ("hit4", "hit_given", "mrr10", "recall20", "ndcg10")
PRIMARY = "hit4"
SECONDARY = ("hit_given", "mrr10", "recall20", "ndcg10")
PLACEHOLDER_ANSWER = "(answer omitted: retrieval reads only the user's questions)"
RESULTS_ROOT = goldmod.REPO_ROOT / "results" / "i1_sources_v1_0" / "retrieval"


def history_for(item: dict) -> list[dict]:
    h: list[dict] = []
    for c in item["context"]:
        h += [{"role": "user", "content": c}, {"role": "assistant", "content": PLACEHOLDER_ANSWER}]
    return h


def measures(gold_ids: Sequence[str], ranking: Sequence[str], primary: Sequence[str], given: Sequence[str]) -> dict:
    g = set(gold_ids)
    first = next((r for r, p in enumerate(ranking[:10], 1) if p in g), None)
    dcg = sum(1 / math.log2(r + 1) for r, p in enumerate(ranking[:10], 1) if p in g)
    idcg = sum(1 / math.log2(r + 1) for r in range(1, min(len(g), 10) + 1))
    return {
        "hit4": float(any(p in g for p in primary)),
        "hit_given": float(any(p in g for p in given)),
        "mrr10": 1 / first if first else 0.0,
        "recall20": len(g & set(ranking[:20])) / len(g),
        "ndcg10": dcg / idcg,
    }


# ------------------------------------------------------------------ systems
def load_frozen(cfg: Any) -> tuple[Any, Any]:
    """(core module, frozen Context) through the demo's pinned loader."""
    from avatar_demo.grounded import load_frozen_modules

    core, runtime, _ = load_frozen_modules(cfg.repo_root)

    class Ctx(runtime.Context):  # type: ignore[name-defined]
        def verify_adapter(self) -> None:
            """S1 uses no adapter."""

    return core, Ctx(str(cfg.repo_root), str(cfg.hf_cache))


def frozen_runner(core: Any, ctx: Any) -> Callable[[dict], dict]:
    def run(item: dict) -> dict:
        r = ctx.retrieve(item["query"], history_for(item))
        primary, extra = core.prepare_evidence(r, ctx.by_id, core.SPEC)
        return {
            "ranking": [h["passage_id"] for h in r["candidate_pool"]],
            "primary": [h["passage_id"] for h in primary],
            "given": [h["passage_id"] for h in primary + extra],
            "chars_given": sum(len(h["excerpt"]) for h in primary + extra),
            "rewrite": None,
        }

    return run


def v2_runner(retriever: Any, evidence: Any, core: Any, by_id: dict) -> Callable[[dict], dict]:
    def run(item: dict) -> dict:
        r = retriever.retrieve(item["query"], history_for(item))
        primary, extra = evidence.prepare_evidence(r, by_id, core.SPEC)
        return {
            "ranking": list(r["diagnostics"]["fused_top20"]),
            "primary": [h["passage_id"] for h in primary],
            "given": [h["passage_id"] for h in primary + extra],
            "chars_given": sum(len(h["excerpt"]) for h in primary + extra),
            "rewrite": r["diagnostics"].get("rewrite"),
        }

    return run


# ------------------------------------------------------------------ identity
def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git_state() -> dict[str, Any]:
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=goldmod.REPO_ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()

    watched = ["apps/voice_demo_v1_0/avatar_demo", "experiments/i1_sources"]
    changed = git("status", "--porcelain", "--", *watched).splitlines()
    return {"commit": git("rev-parse", "HEAD"), "changed_or_untracked": changed, "clean": not changed}


def identity(configs: Sequence[str], extra: dict[str, Any]) -> dict[str, Any]:
    pkg = goldmod.PACKAGE_DIR
    v2 = APP_DIR / "avatar_demo" / "sources_v2"
    return {
        "protocol_sha256": sha256(pkg / "PROTOCOL_v1_0.md"),
        "gold_sha256": sha256(goldmod.GOLD_FILE),
        "evaluator_sha256": {p.name: sha256(p) for p in sorted((pkg / "i1eval").glob("*.py"))},
        "sources_v2_sha256": {p.name: sha256(p) for p in sorted(v2.glob("*.py"))}
        | {"models_v1_0.json": sha256(v2 / "models_v1_0.json")},
        "git": git_state(),
        "configs": list(configs),
        **extra,
    }


# ------------------------------------------------------------------ evaluation
def evaluate(gold: dict, runners: dict[str, Callable[[dict], dict]], log: Callable[[str], None] = print) -> dict:
    rows = []
    for item in gold["items"]:
        for name, run in runners.items():
            out = run(item)
            m = measures(item["gold"], out["ranking"], out["primary"], out["given"])
            rows.append({"item": item["id"], "kind": item["kind"], "config": name, **out, **m})
        line = " ".join(f"{LABELS[n]}={int(r['hit4'])}" for n, r in ((r["config"], r) for r in rows[-len(runners) :]))
        log(f"{item['id']} {item['kind']:10s} hit@4 {line}")
    return {"rows": rows, "summary": summarise(gold, rows, list(runners))}


def _by(rows: list[dict], config: str, measure: str, ids: Sequence[str]) -> list[float]:
    table = {r["item"]: r[measure] for r in rows if r["config"] == config}
    return [table[i] for i in ids]


def summarise(gold: dict, rows: list[dict], configs: Sequence[str]) -> dict[str, Any]:
    ids = [x["id"] for x in gold["items"]]
    kinds = {x["id"]: x["kind"] for x in gold["items"]}
    means = {c: {m: sum(_by(rows, c, m, ids)) / len(ids) for m in (*MEASURES, "chars_given")} for c in configs}
    by_kind = {
        c: {
            k: {m: sum(_by(rows, c, m, [i for i in ids if kinds[i] == k])) / sum(kinds[i] == k for i in ids)
                for m in MEASURES}
            for k in goldmod.KINDS
        }
        for c in configs
    }  # fmt: skip
    out: dict[str, Any] = {"n": len(ids), "means": means, "by_kind": by_kind}
    if "frozen" in configs and "hybrid_rewrite" in configs:
        primary = paired(_by(rows, "frozen", PRIMARY, ids), _by(rows, "hybrid_rewrite", PRIMARY, ids))
        secondary = {m: paired(_by(rows, "frozen", m, ids), _by(rows, "hybrid_rewrite", m, ids)) for m in SECONDARY}
        adjusted = holm({m: s["test"]["p"] for m, s in secondary.items()})
        for m in secondary:
            secondary[m]["p_holm"] = adjusted[m]
        out["primary_test"] = {"measure": PRIMARY, "comparison": "R4 vs R0", **primary}
        out["secondary_tests"] = secondary
    ladder = {}
    for a, b in pairwise(configs):
        ladder[f"{LABELS[b]} vs {LABELS[a]}"] = {
            m: paired(_by(rows, a, m, ids), _by(rows, b, m, ids)) for m in MEASURES
        }
    out["ladder_descriptive"] = ladder
    follow = [i for i in ids if kinds[i] == "follow_up"]
    if "hybrid" in configs and "hybrid_rewrite" in configs:
        out["rewrite_descriptive"] = {
            m: paired(_by(rows, "hybrid", m, follow), _by(rows, "hybrid_rewrite", m, follow)) for m in MEASURES
        }
    return out


def report(result: dict[str, Any], gold: dict) -> str:
    s = result["summary"]
    ident = result["identity"]
    configs = ident["configs"]
    lines = [
        "# I-1 retrieval evaluation",
        "",
        f"Protocol v1.0 (`{ident['protocol_sha256'][:12]}`), gold set `{ident['gold_sha256'][:12]}`, "
        f"commit `{ident['git']['commit'][:10]}`, clean: {ident['git']['clean']}.",
        "",
        f"## Means over the {s['n']} questions",
        "",
        "| Config | " + " | ".join(MEASURES) + " | chars given |",
        "|---|" + "---|" * (len(MEASURES) + 1),
    ]
    for c in configs:
        m = s["means"][c]
        lines.append(
            f"| {LABELS[c]} {c} | " + " | ".join(f"{m[k]:.3f}" for k in MEASURES) + f" | {m['chars_given']:.0f} |"
        )
    if "primary_test" in s:
        p = s["primary_test"]
        lines += [
            "",
            "## Primary test: Hit@4, R4 against R0",
            "",
            f"R0 {p['before_mean']:.3f}, R4 {p['after_mean']:.3f}, difference {p['mean_difference']:+.3f} "
            f"(bootstrap 95% [{p['bootstrap_95'][0]:+.3f}, {p['bootstrap_95'][1]:+.3f}]); "
            f"wins/ties/losses {p['wins']}/{p['ties']}/{p['losses']}; "
            f"p = {p['test']['p']:.4g} ({p['test']['method']}).",
            "",
            "## Secondary tests (Holm-adjusted)",
            "",
            "| Measure | R0 | R4 | Difference | 95% interval | W/T/L | p | p (Holm) |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for m, t in s["secondary_tests"].items():
            ci = t["bootstrap_95"]
            lines.append(
                f"| {m} | {t['before_mean']:.3f} | {t['after_mean']:.3f} | {t['mean_difference']:+.3f} | "
                f"[{ci[0]:+.3f}, {ci[1]:+.3f}] | {t['wins']}/{t['ties']}/{t['losses']} | {t['test']['p']:.4g} | "
                f"{t['p_holm']:.4g} |"
            )
    lines += ["", "## By kind (descriptive)", "", "| Config | Kind | " + " | ".join(MEASURES) + " |",
              "|---|---|" + "---|" * len(MEASURES)]  # fmt: skip
    for c in configs:
        for k in goldmod.KINDS:
            m = s["by_kind"][c][k]
            lines.append(f"| {LABELS[c]} | {k} | " + " | ".join(f"{m[x]:.3f}" for x in MEASURES) + " |")
    lines += ["", "## Per question: Hit@4 and Hit@given", ""]
    lines += ["| Item | Kind | " + " | ".join(LABELS[c] for c in configs) + " |", "|---|---|" + "---|" * len(configs)]
    rows = result["rows"]
    for item in gold["items"]:
        cells = []
        for c in configs:
            r = next(x for x in rows if x["item"] == item["id"] and x["config"] == c)
            cells.append(f"{int(r['hit4'])}/{int(r['hit_given'])}")
        lines.append(f"| {item['id']} | {item['kind']} | " + " | ".join(cells) + " |")
    rewrites = [
        r for r in rows if r["config"] == "hybrid_rewrite" and r.get("rewrite", {}) and r["rewrite"].get("attempted")
    ]
    if rewrites:
        lines += ["", "## Rewrites (R4)", ""]
        for r in rewrites:
            q = next(x for x in gold["items"] if x["id"] == r["item"])
            lines.append(f"- {r['item']}: {json.dumps(q['query'])} -> {json.dumps(r['rewrite'].get('query'))}")
    return "\n".join(lines) + "\n"


def write(result: dict[str, Any], gold: dict, out_root: Path = RESULTS_ROOT) -> Path:
    out = Path(out_root) / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True, exist_ok=False)
    with (out / "retrieval_rows.jsonl").open("x", encoding="utf-8") as f:
        for r in result["rows"]:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    (out / "retrieval_result.json").write_text(
        json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=1, ensure_ascii=False, sort_keys=True)
        + "\n",
        encoding="utf-8",
    )
    (out / "retrieval_report.md").write_text(report(result, gold), encoding="utf-8")
    return out
