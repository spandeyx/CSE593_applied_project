"""Commands of the I-1 instruments.

    python -m i1eval.cli retrieval            # R0-R4 on the gold set (loads Qwen3-4B for R4's rewrites)
    python -m i1eval.cli retrieval --no-rewrite   # R0-R3 only (no language model)
    python -m i1eval.cli checker-collect      # development answers by Sources v1 and v2 -> natural pairs
    python -m i1eval.cli checker-sheet --pairs <collect folder> [--constructed <jsonl>]
    python -m i1eval.cli checker-import-chatgpt --model <name> --date <YYYY-MM-DD>
    python -m i1eval.cli dev-answers          # Sources v2 on 11 fixed development questions, for reading
    python -m i1eval.cli checker-eval --labels <student labels> [--chatgpt-labels <file>] --pairs <collect folder>
                                      [--constructed <jsonl>]

Each evaluation is meant to run once, at a clean commit (PROTOCOL_v1_0.md section 3); the result
records the commit and whether the watched folders were clean. The checker's labels follow
PROTOCOL_v1_1.md section 7.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import gold as goldmod
from . import retrieval_eval as rv

RESULTS_CHECKER = goldmod.REPO_ROOT / "results" / "i1_sources_v1_0" / "checker"


def cmd_retrieval(a: argparse.Namespace) -> int:
    from avatar_demo.config import DemoConfig
    from avatar_demo.runtime import OUTPUT_DIR
    from avatar_demo.sources_v2 import models
    from avatar_demo.sources_v2.dense import Embedder
    from avatar_demo.sources_v2.evidence import Evidence
    from avatar_demo.sources_v2.retrieval import SourcesRetriever

    cfg = DemoConfig()
    core, ctx = rv.load_frozen(cfg)
    gold = goldmod.load_gold()
    goldmod.validate_against_index(gold, ctx.by_id)
    separation = goldmod.separation_report(gold)
    if not separation["ok"]:
        print("The gold set breaks a separation rule:", separation, file=sys.stderr)
        return 2
    configs = [c for c in rv.CONFIGS if not (a.no_rewrite and c == "hybrid_rewrite")]
    embedder = Embedder(cfg.hf_cache, full_check=True)
    rewriter = None
    extra: dict[str, Any] = {"embedder": models.identity(models.EMBEDDER), "separation_ok": True}
    if "hybrid_rewrite" in configs:
        from avatar_demo.runtime import load_backend
        from avatar_demo.sources_v2.rewrite import QwenRewriter

        print("Loading Qwen3-4B for the rewrites ...", flush=True)
        backend = load_backend(cfg)
        rewriter = QwenRewriter(backend)
        # JSON-safe, with the home folder shown as "~" (the result files may be shared)
        info = json.dumps(getattr(backend, "info", {}), default=str).replace(str(Path.home()), "~")
        extra["rewriter_backend"] = json.loads(info)
    evidence = Evidence(core)
    runners = {"frozen": rv.frozen_runner(core, ctx)}
    for c in configs[1:]:
        retriever = SourcesRetriever(
            ctx,
            c,
            hf_cache=cfg.hf_cache,
            cache_dir=OUTPUT_DIR / "sources_v2",
            embedder=embedder,
            rewriter=rewriter if c == "hybrid_rewrite" else None,
        )
        runners[c] = rv.v2_runner(retriever, evidence, core, ctx.by_id)
    result = rv.evaluate(gold, runners)
    result["identity"] = rv.identity(configs, extra)
    out = rv.write(result, gold, Path(a.out_root))
    print(f"Wrote {out}")
    s = result["summary"]
    if "primary_test" in s:
        p = s["primary_test"]
        print(f"Hit@4: R0 {p['before_mean']:.3f} -> R4 {p['after_mean']:.3f}, p = {p['test']['p']:.4g}")
    return 0


def cmd_checker_collect(a: argparse.Namespace) -> int:
    from . import checker_set

    checker_set.collect(Path(a.out_root))
    return 0


def cmd_dev_answers(a: argparse.Namespace) -> int:
    from . import dev_answers

    dev_answers.run(Path(a.out_root))
    return 0


def cmd_checker_sheet(a: argparse.Namespace) -> int:
    from . import checker_set as cs

    if (cs.LABELLING_DIR / "pairs_key_v1_0.json").exists():
        # written once, before labelling; a new sheet would change the item IDs under saved labels
        print("The sheet is already written (labelling/pairs_key_v1_0.json).", file=sys.stderr)
        return 2
    natural = cs.read_jsonl(Path(a.pairs) / "pairs_natural.jsonl")
    constructed = cs.read_jsonl(Path(a.constructed)) if a.constructed else []
    items, key = cs.build_sheet(natural, constructed)
    subset = cs.choose_subset(items, key, {c["item_id"]: c["type"] for c in constructed})
    paths = cs.write_sheet(items, key, subset)
    batches = cs.chatgpt_batches(items, cs.RULES_FILE.read_text(encoding="utf-8"))
    batch_paths = cs.write_chatgpt(batches)
    n_con = sum(v["origin"] == "constructed" for v in key.values())
    sub_con = sum(key[i]["origin"] == "constructed" for i in subset)
    print(f"{len(items)} items ({len(items) - n_con} natural, {n_con} constructed)")
    print(f"student subset: {len(subset)} items ({len(subset) - sub_con} natural, {sub_con} constructed)")
    print(f"ChatGPT: {len(batches)} batches in {batch_paths[0].parent}")
    for name, path in paths.items():
        print(f"{name}: {path}")
    return 0


def cmd_checker_import_chatgpt(a: argparse.Namespace) -> int:
    from . import checker_set as cs

    batches = json.loads((cs.CHATGPT_DIR / "batches_v1_0.json").read_text(encoding="utf-8"))
    replies_dir = Path(a.replies)
    labels: dict[str, dict] = {}
    hashes, failed = {}, {}
    for name, expected in batches.items():
        reply = replies_dir / (name.replace("batch_", "reply_") + ".md")
        if not reply.is_file():
            failed[name] = [f"no reply file {reply.name}"]
            continue
        got, problems = cs.parse_reply(reply.read_text(encoding="utf-8"), expected)
        hashes[reply.name] = rv.sha256(reply)
        if problems:
            failed[name] = problems
        labels.update(got)
    if failed:
        for name, problems in failed.items():
            print(f"{name}: send this batch again in a new chat. " + "; ".join(problems), file=sys.stderr)
        return 2
    items = [r["item"] for r in cs.read_jsonl(cs.LABELLING_DIR / "support_items_v1_0.jsonl")]
    if sorted(labels) != sorted(items):
        print("The batches do not cover the items file.", file=sys.stderr)
        return 2
    out = Path(a.out)
    body = {
        "version": "I1_SUPPORT_LABELS_V1_0",
        "labeller": "chatgpt",
        "model": a.model,
        "labelled_on": a.date,
        "replies_sha256": hashes,
        "batches_sha256": {p.name: rv.sha256(p) for p in sorted(cs.CHATGPT_DIR.glob("batch_*.md"))},
        "labels": {i: labels[i] for i in items},
    }
    out.write_text(json.dumps(body, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    counts = {lab: sum(v["label"] == lab for v in labels.values()) for lab in cs.LABELS}
    print(f"{len(labels)} labels {counts} -> {out}")
    return 0


def cmd_checker_eval(a: argparse.Namespace) -> int:
    import time

    from avatar_demo.config import DemoConfig
    from avatar_demo.sources_v2 import models, support

    from . import checker_eval as ce
    from . import checker_set as cs

    cfg = DemoConfig()
    _, ctx = rv.load_frozen(cfg)
    words = ctx.legacy.aware.ranker.bm25.words
    checkers, load_seconds = {}, {}
    for name in ("minicheck", "factcg", "nli"):
        t0 = time.perf_counter()
        checkers[name] = support.CHECKERS[name](cfg.hf_cache, device="cpu", full_check=True)
        load_seconds[name] = round(time.perf_counter() - t0, 2)
    items_path = cs.LABELLING_DIR / "support_items_v1_0.jsonl"
    key_path = cs.LABELLING_DIR / "pairs_key_v1_0.json"
    pairs_path = Path(a.pairs) / "pairs_natural.jsonl"
    constructed = Path(a.constructed) if a.constructed else None
    student = Path(a.labels)
    chatgpt = Path(a.chatgpt_labels) if a.chatgpt_labels else None
    subset = cs.LABELLING_DIR / "student_subset_v1_0.json" if chatgpt else None
    result = ce.evaluate(
        items_path,
        key_path,
        pairs_path,
        constructed,
        checkers,
        words,
        student_labels_path=student,
        chatgpt_labels_path=chatgpt,
        subset_path=subset,
        speed=not a.no_speed,
    )
    inputs = {"items": items_path, "key": key_path, "pairs": pairs_path, "constructed": constructed,
              "student_labels": student, "chatgpt_labels": chatgpt, "subset": subset}  # fmt: skip
    result["identity"] = rv.identity(
        [],
        {
            "protocol_v1_1_sha256": rv.sha256(goldmod.PACKAGE_DIR / "PROTOCOL_v1_1.md"),
            "rules_sha256": rv.sha256(cs.RULES_FILE),
            "inputs_sha256": {k: rv.sha256(v) for k, v in inputs.items() if v is not None},
            "checkers": {n: models.identity(c.model_id) for n, c in checkers.items()},
            "load_seconds": load_seconds,
        },
    )
    out = ce.write(result, Path(a.out_root))
    print(ce.report(result))
    print(f"Wrote {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="i1eval", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = p.add_subparsers(dest="command", required=True)
    r = sub.add_parser("retrieval", help="evaluate the retrieval configurations on the gold set")
    r.add_argument("--no-rewrite", action="store_true", help="skip R4 (no language model)")
    r.add_argument("--out-root", default=str(rv.RESULTS_ROOT))
    c = sub.add_parser("checker-collect", help="answer the development questions; write drafts and natural pairs")
    c.add_argument("--out-root", default=str(RESULTS_CHECKER))
    d = sub.add_parser("dev-answers", help="Sources v2 on the fixed development questions, for reading")
    d.add_argument("--out-root", default=str(goldmod.REPO_ROOT / "results" / "i1_sources_v1_0" / "dev_answers"))
    s = sub.add_parser("checker-sheet", help="write the blind labelling sheet and its key")
    s.add_argument("--pairs", required=True, help="folder written by checker-collect")
    s.add_argument("--constructed", help="constructed hard negatives (JSONL)")
    g = sub.add_parser("checker-import-chatgpt", help="check ChatGPT's replies and write its labels file")
    g.add_argument("--model", required=True, help="the model's name as ChatGPT shows it")
    g.add_argument("--date", required=True, help="the date of the chats (YYYY-MM-DD)")
    g.add_argument("--replies", default=str(goldmod.PACKAGE_DIR / "labelling" / "chatgpt" / "replies"))
    g.add_argument("--out", default=str(goldmod.PACKAGE_DIR / "labelling" / "checker_labels_chatgpt_v1_0.json"))
    e = sub.add_parser("checker-eval", help="evaluate the checkers on the labelled set")
    e.add_argument("--labels", required=True, help="the student's labels file saved from the sheet")
    e.add_argument("--chatgpt-labels", help="ChatGPT's labels file (written by checker-import-chatgpt)")
    e.add_argument("--pairs", required=True, help="folder written by checker-collect")
    e.add_argument("--constructed", help="constructed hard negatives (JSONL)")
    e.add_argument("--no-speed", action="store_true")
    e.add_argument("--out-root", default=str(RESULTS_CHECKER))
    a = p.parse_args(argv)
    commands = {
        "retrieval": cmd_retrieval,
        "checker-collect": cmd_checker_collect,
        "checker-sheet": cmd_checker_sheet,
        "dev-answers": cmd_dev_answers,
        "checker-import-chatgpt": cmd_checker_import_chatgpt,
        "checker-eval": cmd_checker_eval,
    }
    return commands[a.command](a)


if __name__ == "__main__":
    raise SystemExit(main())
