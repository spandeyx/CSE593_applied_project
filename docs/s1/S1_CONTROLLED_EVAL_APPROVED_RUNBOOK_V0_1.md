# VideoAvatar S1 v0.2 — approved development relevance comparison

## Scope and integrity

This is a **development-set retrieval ranking comparison**, NOT a held-out study, claim-level semantic evaluation, or automatic retriever freeze. It does not modify S0, S1 v0.1, S1 v0.2, the canonical corpus, training artifacts, or philosophical contracts.

- Approval source: project owner explicitly approved `blind_qrels_reviewed(2).csv` on 2026-11-23, America/Phoenix.
- Approved CSV SHA-256: `74fece7a625015a6c152bc929391c3fe3c0f3631273626e4e6c6494ff30efdab`.
- Expected canonical corpus batch SHA-256: `1b59db1714c050cd121023e80cda6dca2a2d5d83978c84a79484f2dc67430021`.
- Dataset: 10 development questions, 181 query–passage judgments (Grade 0: 105; Grade 1: 54; Grade 2: 22).
- Questions dev_r06, dev_r07, dev_r10 have no Grade-2 examples in the judged pool.

## 1. Install on Mac without replacing existing code

Download `s1_development_eval_approved_bundle.zip` into Downloads. From the existing local repository:

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
unzip -n "$HOME/Downloads/s1_development_eval_approved_bundle.zip" -d .
python3 src/evaluation/s1_controlled_eval_v0_1.py --repo-root . --preflight-only
```

The preflight uses only Python standard library; no model is loaded. It verifies 181 rows, query consistency, unique pairs, literal passage-text hashes, and exact approved CSV hash.

Transfer *only* the three new executable/data records to the existing SOL repository:

```bash
rsync -avR \
  ./src/evaluation/s1_controlled_eval_v0_1.py \
  ./data/evaluation/s1/s1_blind_qrels_approved_v0_1.csv \
  ./data/evaluation/s1/s1_blind_qrels_approval_v0_1.json \
  ./docs/s1/S1_CONTROLLED_EVAL_APPROVED_RUNBOOK_V0_1.md \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

## 2. On SOL (CPU compute node is sufficient for MiniLM; no Qwen inference)

Existing S1 v0.2 code and the MiniLM checkpoint are required. Check that your known reranker cache is available in the same environment used for the S1 v0.2 retrieval preflight.

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1

"$PYTHON" src/evaluation/s1_controlled_eval_v0_1.py --repo-root . --preflight-only
```

Request an allocation using the same scheduler conventions you used previously (example CPU request):

```bash
salloc -p htc -q public -N 1 -n 1 -c 4 --mem=8G -t 00:20:00
srun --pty bash
```

On the allocated node, reset the repository and environment exports if necessary:

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
mkdir -p results/s1/v0_2/controlled_dev_eval_approved_v0_1
set -o pipefail
"$PYTHON" src/evaluation/s1_controlled_eval_v0_1.py \
  --repo-root . \
  --out-dir results/s1/v0_2/controlled_dev_eval_approved_v0_1 \
  2>&1 | tee results/s1/v0_2/controlled_dev_eval_approved_v0_1/run_log.txt
```

This calls the existing S1 v0.2 CLI once per approved question. No training or Qwen generation occurs. It compares original BM25 results included by S1 v0.2, expanded BM25, and expanded BM25 plus MiniLM. When the original S1 v0.1 CLI exposes a `--top-k` option, it independently verifies original top-4 agreement and obtains top-10 for exact MRR@10. It refuses conflicting original baselines.

## 3. Outputs and quality gates

The results directory receives:

- `s1_controlled_comparison_approved_v0_1.json` — macro summary plus all per-query metrics/latencies/provenance.
- `s1_controlled_comparison_per_query_v0_1.csv` — 30 per-query–variant records.
- `dev_r01_raw_s1_v02_search.json` ... `dev_r10_raw_s1_v02_search.json` — exact retrieved and reranked results.
- `run_log.txt` — console log.

Metric definitions:

- **Recall@4**: fraction of all Grade≥1 judgments in the approved *pooled* candidate set retrieved in top 4, not true corpus-wide recall.
- **MRR@10**: first Grade≥1 retrieved rank within top 10. If original BM25 supplies only 4 ranks and none is relevant, its exact MRR@10 is **unknown**, not zero. Similarly, any unjudged earlier rank prevents an exact reciprocal rank.
- **nDCG@4**: gains `2^grade-1`, using Grade 0/1/2; ideal ranking over the judged candidate pool.
- **Latency**: instrumentation reported by the S1 CLI; `crossencoder` is additionally recorded. Whole `s1 v0.2` CLI call wall time is also captured per query but is not directly decomposed into per-method process overhead.

When unknown/unjudged entries prevent scoring, the corresponding macro metric is **null**, with a diagnostic partial mean clearly marked. Do not substitute 0 for null. Require additional judgments or the original BM25 top-10 ranking before using an incomplete metric as a full comparison.

## 4. Retrieve only the results you need to review

From Mac:

```bash
mkdir -p "$HOME/Downloads/videoavatar_s1_eval"
rsync -av \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/results/s1/v0_2/controlled_dev_eval_approved_v0_1/ \
  "$HOME/Downloads/videoavatar_s1_eval/"
```

Compare the three methods using aggregate and per-question nDCG@4, Recall@4, MRR@10, and incremental latency. Discuss specific trade-offs before deciding whether to freeze the reranker. Do not revise these approved development labels in response to model outputs or treat this development comparison as a held-out result. Preserve the unmodified S1 v0.1 and v0.2 configurations for the later S0–S4 study.
