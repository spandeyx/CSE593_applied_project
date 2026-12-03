#!/usr/bin/env python3
"""Read-only S1 development retrieval comparison; no pipeline modifications.

Runs existing s1_cli_v0_2.py search 10 times with identical query strings, comparing:
 A: original BM25 v0.1, B: expanded BM25 pool, C: BM25+MiniLM.
Metrics use frozen human-approved pooled qrels (not corpus-exhaustive ground truth).
Unknown passage IDs are NEVER silently graded irrelevant.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import math
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

EXPECTED_QRELS_SHA256 = "74fece7a625015a6c152bc929391c3fe3c0f3631273626e4e6c6494ff30efdab"
EXPECTED_CANONICAL_SHA256 = "1b59db1714c050cd121023e80cda6dca2a2d5d83978c84a79484f2dc67430021"
VARIANTS = ("A_original_BM25", "B_BM25_expanded", "C_BM25_MiniLM")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_qrels(path: Path):
    actual_hash = digest(path)
    if actual_hash != EXPECTED_QRELS_SHA256:
        raise ValueError(f"qrels SHA-256 mismatch: {actual_hash}, expected {EXPECTED_QRELS_SHA256}")
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig", newline="")))
    if len(rows) != 181:
        raise ValueError(f"Expected 181 rows, found {len(rows)}")
    expected_columns = {"query_id", "query", "passage_id", "relevance_0_1_2", "full_canonical_passage", "text_sha256"}
    if not rows or expected_columns - rows[0].keys():
        raise ValueError(f"Missing required qrels columns: {expected_columns - (rows[0].keys() if rows else set())}")
    queries = collections.OrderedDict()
    labels = collections.defaultdict(dict)
    for row in rows:
        qid, q, pid = row["query_id"], row["query"], row["passage_id"]
        if queries.setdefault(qid, q) != q:
            raise ValueError(f"Inconsistent query text within {qid}")
        if pid in labels[qid]:
            raise ValueError(f"Duplicate qrels entry: {qid} {pid}")
        if hashlib.sha256(row["full_canonical_passage"].encode("utf-8")).hexdigest() != row["text_sha256"]:
            raise ValueError(f"Passage SHA-256 mismatch for {qid}: {pid}")
        grade = int(row["relevance_0_1_2"])
        if grade not in (0, 1, 2):
            raise ValueError(f"Unrecognized grade: {grade}")
        labels[qid][pid] = grade
    if len(queries) != 10:
        raise ValueError(f"Expected 10 queries, found {len(queries)}")
    return queries, labels


def json_object_from_output(output: str, query: str):
    decoder = json.JSONDecoder()
    # Progress lines may precede a JSON object. Do not confuse an internal
    # object nested within a log message with the actual result.
    for i, c in enumerate(output):
        if c != "{":
            continue
        try:
            obj, _ = decoder.raw_decode(output[i:])
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and obj.get("query") == query:
            return obj
    raise RuntimeError(f"Cannot locate search JSON for query {query!r}; stdout tail: {output[-1500:]!r}")


def run_cli(script: Path, repo: Path, query: str, timeout: int, extra: list[str] | None = None):
    command = [sys.executable, str(script), "search", "--repo-root", str(repo), "--query", query]
    if extra:
        command.extend(extra)
    start = time.perf_counter()
    proc = subprocess.run(command, cwd=repo, capture_output=True, text=True, timeout=timeout)
    wall = time.perf_counter() - start
    if proc.returncode != 0:
        raise RuntimeError(f"Search failed, exit {proc.returncode}. STDERR tail: {proc.stderr[-1800:]} STDOUT tail: {proc.stdout[-1000:]}")
    return json_object_from_output(proc.stdout, query), wall


def ids_from(data, key):
    values = data.get(key)
    if not isinstance(values, list):
        return []
    ids = [v.get("passage_id") if isinstance(v, dict) else v for v in values]
    return [pid for pid in ids if isinstance(pid, str) and pid]


def score_ranked(ranks, qrels):
    top4 = list(ranks[:4]); top10 = list(ranks[:10])
    missing4 = [pid for pid in top4 if pid not in qrels]
    missing10 = [pid for pid in top10 if pid not in qrels]
    positive_count = sum(g >= 1 for g in qrels.values())
    if not positive_count:
        raise ValueError("Cannot compute recall without any relevant judged candidates")

    recall4 = None if len(top4) < 4 or missing4 else sum(qrels[p] >= 1 for p in top4) / positive_count
    gain = lambda g: 2 ** g - 1
    ideal = sum(gain(g) / math.log2(i + 2) for i, g in enumerate(sorted(qrels.values(), reverse=True)[:4]))
    ndcg4 = None if len(top4) < 4 or missing4 else (
        sum(gain(qrels[pid]) / math.log2(i + 2) for i, pid in enumerate(top4)) / ideal if ideal else None
    )

    # If we have judged the first positive, its RR is exact even if fewer than
    # 10 entries were returned. Otherwise, an unjudged preceding passage or
    # missing ranks 5-10 makes MRR@10 indeterminate, not zero.
    reciprocal_rank = None
    first_hit = next((i for i, pid in enumerate(top10) if qrels.get(pid, 0) >= 1), None)
    if first_hit is not None and not any(pid not in qrels for pid in top10[:first_hit]):
        reciprocal_rank = 1 / (first_hit + 1)
    elif first_hit is None and len(top10) >= 10 and not missing10:
        reciprocal_rank = 0.0

    return {
        "recall_at_4": recall4,
        "reciprocal_rank_at_10": reciprocal_rank,
        "ndcg_at_4": ndcg4,
        "ranked_ids_top10": top10,
        "unjudged_top4": missing4,
        "unjudged_top10": missing10,
        "ranks_observed": len(ranks),
        "judged_relevant_in_candidate_pool": positive_count,
        "judged_grade2_in_candidate_pool": sum(g == 2 for g in qrels.values()),
    }


def aggregate(by_query):
    outcome = {}
    for name in VARIANTS:
        entries = [q["variants"][name] for q in by_query]
        result = {"queries": len(entries)}
        for key in ("recall_at_4", "reciprocal_rank_at_10", "ndcg_at_4"):
            valid = [x[key] for x in entries if x[key] is not None]
            result[key] = round(statistics.mean(valid), 6) if len(valid) == len(entries) else None
            result[key + "_queries_scored"] = len(valid)
            if len(valid) != len(entries):
                result[key + "_partial_mean_DIAGNOSTIC_ONLY"] = round(statistics.mean(valid), 6) if valid else None
        result["queries_with_unjudged_top4"] = sum(bool(x["unjudged_top4"]) for x in entries)
        result["queries_with_unjudged_top10"] = sum(bool(x["unjudged_top10"]) for x in entries)
        internal = [q["latency_seconds_internal"].get(name) for q in by_query]
        internal = [x for x in internal if isinstance(x, (int, float))]
        result["mean_internal_latency_seconds"] = round(statistics.mean(internal), 6) if len(internal) == len(entries) else None
        result["median_internal_latency_seconds"] = round(statistics.median(internal), 6) if len(internal) == len(entries) else None
        outcome[name] = result
    return outcome


def supports_v01_topk(script: Path, repo: Path):
    if not script.is_file():
        return False
    try:
        proc = subprocess.run([sys.executable, str(script), "search", "--help"],
                              cwd=repo, capture_output=True, text=True, timeout=30)
        return proc.returncode == 0 and "--top-k" in (proc.stdout + proc.stderr)
    except (subprocess.TimeoutExpired, OSError):
        return False


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", type=Path, default=Path("."))
    ap.add_argument("--qrels", type=Path, default=Path("data/evaluation/s1/s1_blind_qrels_approved_v0_1.csv"))
    ap.add_argument("--v02", type=Path, default=Path("src/inference/s1_cli_v0_2.py"))
    ap.add_argument("--v01", type=Path, default=Path("src/inference/s1_cli_v0_1.py"))
    ap.add_argument("--out-dir", type=Path, default=Path("results/s1/v0_2/controlled_dev_eval_approved_v0_1"))
    ap.add_argument("--timeout-per-query", type=int, default=240)
    ap.add_argument("--preflight-only", action="store_true")
    args = ap.parse_args()
    repo = args.repo_root.resolve()
    resolve = lambda p: p.resolve() if p.is_absolute() else (repo / p).resolve()
    qrels_path = resolve(args.qrels)
    queries, labels = read_qrels(qrels_path)
    print(f"APPROVED QRELS INTEGRITY: PASS; {len(queries)} queries, 181 judgments; SHA-256 {EXPECTED_QRELS_SHA256}", flush=True)
    if args.preflight_only:
        print("PREFLIGHT ONLY: no retrieval or model execution", flush=True)
        return
    s1 = resolve(args.v02); s0 = resolve(args.v01); outdir = resolve(args.out_dir)
    if not s1.is_file():
        raise FileNotFoundError(f"S1 v0.2 retriever script is missing: {s1}")
    outdir.mkdir(parents=True, exist_ok=True)
    has_v01_top10 = supports_v01_topk(s0, repo)
    print(f"Original BM25 CLI provides --top-k: {has_v01_top10}", flush=True)
    per_query = []
    for number, (qid, query) in enumerate(queries.items(), 1):
        print(f"[{number}/{len(queries)}] {qid} {query}", flush=True)
        res, wall = run_cli(s1, repo, query, args.timeout_per_query)
        source_hash = res.get("canonical_source_sha256")
        if source_hash != EXPECTED_CANONICAL_SHA256:
            raise ValueError(f"Canonical source mismatch: {source_hash} for {qid}")
        v01_4 = ids_from(res, "v01")
        pool4 = ids_from(res, "pool_only")
        rank4 = ids_from(res, "reranked")
        candidate20 = ids_from(res, "candidate_pool_passage_ids")
        reranked10 = ids_from(res, "reranked_top10_passage_ids")
        if not all((len(v01_4) >= 4, len(pool4) >= 4, len(rank4) >= 4,
                    len(candidate20) >= 4, len(reranked10) >= 4)):
            raise ValueError(f"Rankings missing in S1 v0.2 search response for {qid}: {list(res)}")
        if pool4[:4] != candidate20[:4]:
            raise ValueError(f"Expanded BM25 top4/pool mismatch: {qid}")
        if rank4[:4] != reranked10[:4]:
            raise ValueError(f"Reranked top4/top10 mismatch: {qid}")

        v01rank = v01_4[:4]
        v01_note = "Only top-4 is available from S1 v0.2 embedded original BM25 results"
        if has_v01_top10:
            original, _ = run_cli(s0, repo, query, args.timeout_per_query, ["--top-k", "10"])
            original10 = ids_from(original, "hits")
            if original10[:4] != v01_4[:4]:
                raise ValueError(f"Original BM25 differs between S1 v0.1 and S1 v0.2 embedded baseline for {qid}; cannot compare until resolved")
            if len(original10) >= 10:
                v01rank = original10[:10]
                v01_note = "Original S1 v0.1 CLI independently returned top-10 with identical top-4"

        all_ranks = {
            "A_original_BM25": v01rank,
            "B_BM25_expanded": candidate20[:10],
            "C_BM25_MiniLM": reranked10[:10],
        }
        lat = res.get("latency_seconds", {})
        if not isinstance(lat, dict): lat = {}
        internal = {
            "A_original_BM25": lat.get("bm25_v01"),
            "B_BM25_expanded": lat.get("pool_bm25"),
            "C_BM25_MiniLM": lat.get("pool_plus_reranker"),
        }
        detail = {
            "query_id": qid, "query": query,
            "latency_seconds_internal": internal,
            "s1_v02_search_wall_seconds": round(wall, 6),
            "v01_rank_depth_note": v01_note,
            "variants": {name: score_ranked(ranked, labels[qid]) for name, ranked in all_ranks.items()},
            "crossencoder_latency_seconds": lat.get("crossencoder"),
            "candidate_pool_size": len(candidate20),
        }
        per_query.append(detail)
        (outdir / f"{qid}_raw_s1_v02_search.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        # Partial checkpoint to preserve completed queries if interrupted.
        (outdir / "per_query_partial.json").write_text(json.dumps(per_query, indent=2) + "\n", encoding="utf-8")

    report = {
        "status": "COMPLETED_WITH_UNJUDGED_LIMITATIONS",
        "scope": "Development-set comparison of S1 retrieval, NOT independent held-out test",
        "qrels_sha256": EXPECTED_QRELS_SHA256,
        "canonical_source_sha256": EXPECTED_CANONICAL_SHA256,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "python_executable": sys.executable,
        "s1_v02_code_sha256": digest(s1),
        "s1_v01_code_sha256": digest(s0) if s0.is_file() else None,
        "definitions": {
            "binary_relevant": "grade >= 1 (Grade 1 or Grade 2)",
            "recall_at_4": "Relevant judged passages in top4 / ALL relevant passages in the pooled judged set for that question",
            "mrr_at_10": "Reciprocal rank of first Grade >=1 passage in top10; exact only if all preceding ranks are judged",
            "ndcg_at_4": "DCG with gain=2^grade-1 divided by IDCG among ALL judged candidates",
            "latency_seconds": "S1 CLI internally timed BM25 and cross-encoder sections; one CPU/GPU environment; not whole-process wall time",
        },
        "limitations": [
            "Judged pools were generated during development and are not exhaustive corpus-level judgments.",
            "Missing or unjudged rank entries make affected metrics null; no implicit grade-0 assignments.",
            "S1 v0.1 MRR@10 may be unknown unless original CLI can return top10.",
            "Grade 2 is absent in dev_r06, dev_r07, and dev_r10; report graded nDCG with this limitation.",
            "No claim-level semantic fidelity, generation quality, or generalization accuracy is measured.",
            "A retriever freeze needs decision on effect sizes, latency and missing judgments; no automatic freezing.",
        ],
        "metrics": aggregate(per_query),
        "per_query": per_query,
    }
    report["status"] = ("COMPLETED_ALL_METRICS" if all(
        report["metrics"][name][key] is not None for name in VARIANTS
        for key in ("recall_at_4", "reciprocal_rank_at_10", "ndcg_at_4"))
        else "COMPLETED_PARTIAL_METRICS_REVIEW_REQUIRED")
    output = outdir / "s1_controlled_comparison_approved_v0_1.json"
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with (outdir / "s1_controlled_comparison_per_query_v0_1.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["query_id", "variant", "recall_at_4", "reciprocal_rank_at_10", "ndcg_at_4",
                    "latency_seconds_internal", "unjudged_top4_count", "unjudged_top10_count", "rank_depth"])
        for q in per_query:
            for name in VARIANTS:
                d = q["variants"][name]
                w.writerow([q["query_id"], name, d["recall_at_4"], d["reciprocal_rank_at_10"],
                            d["ndcg_at_4"], q["latency_seconds_internal"][name],
                            len(d["unjudged_top4"]), len(d["unjudged_top10"]), d["ranks_observed"]])
    print("\nCONTROLLED DEVELOPMENT COMPARISON:", report["status"])
    for name, metrics in report["metrics"].items():
        print(name, json.dumps(metrics, sort_keys=True))
    print("REPORT:", output)
    print("NOTE: This is NOT held-out, corpus-exhaustive evaluation, nor proof of answer accuracy.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"BENCHMARK BLOCKED: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(2)
