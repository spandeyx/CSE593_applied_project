# VideoAvatar S1 v0.2 — Controlled BM25 → MiniLM reranking and speaker-aware interpretation

**Status:** IMPLEMENTED LOCALLY / OFFLINE TESTED. Real 3,466-passage corpus and GPU chat **NOT YET RUN**. No retrieval or claim-level improvements claimed. **Do not freeze** before a human-labeled development comparison.

## 1. Experimental design, preserved invariants

* Source: existing **unchanged** 24-batch, 3,466-passage canonical BM25 v0.1 index and passage IDs. No regenerating batches or index; hash validation in existing loader remains mandatory.
* Generator: exactly the S0 v0.2 Qwen3-4B-Instruct-2507 pinned revision `abcc171021d4f320b2e7f47c6f0deca67ded870c`; same greedy decoding, 384 output tokens, 4,096 input tokens, seed. No SFT, DAPT, or P1A model-classifier calls.
* Original S0, S1 v0.1, frozen persona and 12 contracts: **no edits**. v0.2 configuration guards their hashes before running.
* Candidate retrieval: original BM25 formula, **20** candidates with *no per-source cap*. This differs from S1 v0.1, which has a cap of 3 from each source, even for candidate retrieval. The benchmark includes a **pool-only BM25** control to identify effects of removing the cap.
* Reranking: **`cross-encoder/ms-marco-MiniLM-L6-v2`**, Apache 2.0, 22.7M params, pinned commit `233902d25c440f23af6f7d6e94d2946bac0bee0a`. No new training. Batch score 20 (query, canonical excerpt) pairs on CPU; top **4** go to Qwen. Reranker scores are not calibrated as entailment probabilities.
* Historical claim instructions: preserve the *speaker*, speech act (question, proposal, challenge, or inference), and distinction between interpretation and historical attribution; require [E#] markers and avoid unjustified closure. This is a **versioned prompt change** from S1 v0.1, not an alteration of the frozen persona policy.
* **Mechanical citation validator remains exactly v0.1.** Valid passage IDs and exact quoted text do NOT imply philosophical claim support. A human claim audit is required.

### Distinguish two separate experiments

A. **Retrieval ranking** (no generator): S1 v0.1 BM25 vs pool-only BM25 vs 20-candidate MiniLM reranking, exact same queries/index.

B. **Claim-level fidelity** (generator): matched S1 v0.1 vs S1 v0.2 on identical development conversations, human annotation of substantive claims and speaker attribution. B changes both retrieved passages and evidence-use instructions, so **cannot isolate the prompt effect**. To isolate prompt and reranker effects, add a 2x2 ablation later only if a substantive research need arises. Avoid claiming sole causation for a combined win.

## 2. Install on Mac and run offline preflight/tests

Extract the repo-install ZIP from the **top of the VideoAvatar repository**. New files use version suffix `v0_2`; no originals overwritten. This package does not include model binary or the old BM25 index.

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
unzip -l "$HOME/Downloads/videoavatar_s1_reranking_v0_2_repo_install.zip"
unzip -n "$HOME/Downloads/videoavatar_s1_reranking_v0_2_repo_install.zip" -d "$(pwd -P)"
python3 src/inference/s1_cli_v0_2.py preflight --repo-root .
python3 -m unittest discover -s tests -p 'test_s1_rerank_v0_2.py' -v
```

Expected: `S1 v0.2 PREFLIGHT: PASS`; 9 local offline tests PASS. The preflight verifies S0/S1 hashes, not the reranker model cache.

## 3. Get pinned MiniLM weights ONE TIME

The SOL GPU compute nodes run with `HF_HUB_OFFLINE=1`; no downloads in production inference. Easiest is to download the smaller (~90 MB) safetensors checkpoint on the Mac and copy *actual files* (not broken symlinks) to SOL.

Mac terminal, from VideoAvatar root:

```bash
# Use your working Python environment, e.g. the repo's .venv
python3 -m pip install -U huggingface_hub
export HF_HOME="$HOME/Downloads/s1_rerank_hf_cache"
python3 src/retrieval/s1_fetch_reranker_v0_2.py

REV=233902d25c440f23af6f7d6e94d2946bac0bee0a
SNAP="$HF_HOME/hub/models--cross-encoder--ms-marco-MiniLM-L6-v2/snapshots/$REV"
test -s "$SNAP/model.safetensors" || exit 1
ssh spande96@sol.asu.edu "mkdir -p /scratch/spande96/p1a_qwen_hf_cache/hub/models--cross-encoder--ms-marco-MiniLM-L6-v2/snapshots/$REV"
rsync -avL --partial --progress "$SNAP/" \
  "spande96@sol.asu.edu:/scratch/spande96/p1a_qwen_hf_cache/hub/models--cross-encoder--ms-marco-MiniLM-L6-v2/snapshots/$REV/"
```

The script records model file SHA-256 hashes in terminal output; archive them with the experiment record. Pinning by git commit and transferring with `rsync -L` prevents accidental model drift or symlink-only transfers. All model files reside **outside Git**.

If Mac package management or network download is unavailable, the same fetch command can run on a SOL **login node only if internet access is permitted**. Do not perform remote downloads from compute jobs.

## 4. Sync S1 code to SOL

**From Mac** repo root:

```bash
rsync -avR \
  ./src/retrieval/s1_bm25_reranker_v0_2.py \
  ./src/retrieval/s1_fetch_reranker_v0_2.py \
  ./src/inference/s1_cli_v0_2.py \
  ./src/evaluation/s1_retrieval_dev_eval_v0_2.py \
  ./configs/s1/s1_config_v0_2.json \
  ./data/evaluation/s1/s1_dev_retrieval_queries_v0_2.jsonl \
  ./data/evaluation/s1/s1_development_claim_audit_template_v0_2.csv \
  ./tests/test_s1_rerank_v0_2.py \
  ./docs/s1/S1_V02_RETRIEVAL_RERANKING_RUNBOOK.md \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

## 5. SOL CPU-only retrieval smoke test

On SOL login node, no GPU allocation required:

```bash
cd /scratch/spande96/VideoAvatar || exit 1
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python

"$PYTHON" src/inference/s1_cli_v0_2.py preflight --repo-root .
"$PYTHON" -m unittest discover -s tests -p 'test_s1_rerank_v0_2.py' -v
"$PYTHON" src/inference/s1_cli_v0_2.py search --repo-root . \
  --query 'Does Nicias distinguish fearlessness from courage?'
```

Output contains **three top-four result lists**, exact passage IDs, speaker labels, scores, hashes, and per-query search/rerank runtime. It will fail (not fall back silently to BM25) if the pinned reranker cache is missing or incompatible. `model.safetensors` must be readable from SOL `HF_HOME`.

## 6. Development evaluation with BLIND human relevance judgments

The **10 predeclared** queries in `data/evaluation/s1/s1_dev_retrieval_queries_v0_2.jsonl` are DEVELOPMENT ONLY. These are **not** held-out measurements. Do not change their wording after viewing scores; `prepare-pool` pins the exact file SHA.

```bash
"$PYTHON" src/evaluation/s1_retrieval_dev_eval_v0_2.py prepare-pool --repo-root .
```

Creates under `results/s1/v0_2/retrieval_dev/`:
* `runs.json` — candidate lists, rankings, latencies, source, config and query hash pins.
* `blind_qrels_TO_FILL.csv` — human review sheet listing up to 10 candidates per arm per query (union), **without method identity or retrieval ranks**.

Have a reviewer assess each `(query, passage)` using the supplied **full canonical text**. Suggested relevance grades: `2` directly answers the question / decisive argument passage; `1` relevant context or partial answer; `0` not relevant to answering this exact question. Mark a passage `2` only if it supports the actual argumentative need, not merely matching a word. The reviewer must be aware that dialogue can quote/challenge claims and must not equate a character's question with endorsement. Keep reviewer identity and date in a separate signoff note. Complete **every** `relevance_0_1_2` cell with 0, 1, or 2; do not change any source text, IDs, or SHA. Another reviewer/adjudication is desirable for disputed cases. These query/label pairs must not be used as held-out SFT final test examples.

```bash
"$PYTHON" src/evaluation/s1_retrieval_dev_eval_v0_2.py evaluate --repo-root . \
  --judgments-file results/s1/v0_2/retrieval_dev/blind_qrels_TO_FILL.csv
```

The evaluator **refuses unfilled labels**, stale source/index, altered queries/config, duplicate labels, and tampered source text. It reports pool-relative `Recall@4`, `MRR@10`, `nDCG@4`, and per-query retrieval latency in seconds for (1) S1 v0.1 BM25, (2) BM25 20-candidate pool-only, and (3) reranked. Because the label pool is incomplete relative to the entire corpus, **Recall@4 is explicitly pooled recall**, not true corpus-wide recall. Zero-positive queries are excluded from applicable means, not given fabricated scores. `MRR@10` genuinely considers ten ranks. CPU model load and network download are not included in per-query runtimes.

Do **not** decide whether MiniLM helps merely from model scores or an unlabeled search screenshot. Only actual relevance judgments permit a ranking-quality claim.

## 7. Matched claim-level fidelity development audit

Use the **same two development questions** as the existing S1 v0.1 courage conversation if comparing with the previously saved original trace; do not reuse either as a held-out result. On GPU compute node:

```bash
salloc -p htc -q public -N 1 -n 1 -c 4 --mem=32G -G a100:1 -t 00:45:00
srun --pty bash
# Inside allocated node:
cd /scratch/spande96/VideoAvatar || exit 1
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache HF_HUB_OFFLINE=1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
"$PYTHON" src/inference/s1_cli_v0_2.py chat --repo-root . --max-turns 2
```

Prompts (type them as two consecutive turns):

1. `Is courage simply the absence of fear? Can you ground your response in a passage from Plato?`
2. `Does that passage support your conclusion, or should we remain uncertain?`

Preserve the S1 v0.1 two-turn trace `s1_v01_session_20261124T004641Z_2420b45c.jsonl`, the new v0.2 trace, and both prompt/model hashes. Conduct **blind manual claim-level audit** (template: `data/evaluation/s1/s1_development_claim_audit_template_v0_2.csv`). Annotate each substantive claim, citing specific passage IDs, a dialogue speech act (`QUESTION`,`PROPOSAL`,`CHALLENGE`,`ENDORSEMENT`,`UNRESOLVED`), correctness of speaker attribution, and support category (`DIRECT`,`QUALIFIED`,`UNSUPPORTED`,`CONTRADICTED`). These are descriptive HUMAN review labels, separate from the frozen P1A ontology and six-label task. Reviewer should not see model version when possible. Mechanically valid citation alone is not evidence of a correct claim.

**Interpretation:** A combined v0.2 improvement cannot by itself prove whether *reranking* or *prompt improvement* caused the increase; use retrieval-only three-arm benchmark to isolate ranking, and report generation improvements as an association. Do not claim independent causal effects for the combined change.

## 8. Stopping rule and promotion criterion

Max scope **one** new reranker, **one** new prompt addendum, one bounded dev evaluation. Keep S1 v0.1 and S0 intact. Prefer v0.2 only if the graded pooled comparison shows better top-four relevance / ranking with acceptable latency and the matched human claim audit reveals no new serious attribution or factual regressions. Do not repeatedly alter prompts/queries after viewing outputs; move to S2 if improvement is absent or inconclusive.

**Not included:** semantic NLI certification, automated philosophical claim entailment, dense vector index, speech integration, full held-out evaluation, model weights. The final S0–S4 comparison must use the exact SAME chosen frozen retriever for S1/S3/S4, with reranker comparison as a separate retrieval ablation.

## References (method choice, not empirical claims about this corpus)

* MiniLM model card: https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2 (Apache 2.0; 22.7M params)
* Sentence Transformers reranking: https://www.sbert.net/docs/cross_encoder/usage/usage.html
* Original BEIR BM25+cross-encoder evaluation example: https://github.com/beir-cellar/beir/blob/main/examples/retrieval/evaluation/reranking/evaluate_bm25_ce_reranking.py
