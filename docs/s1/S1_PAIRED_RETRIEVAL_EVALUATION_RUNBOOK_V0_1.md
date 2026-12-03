# S1 — Original expanded-BM25 vs source-aware expanded-BM25: paired evaluation v0.1

**Status:** Paired development-set evaluation complete, S1 live citation/claim-support audit pending. This package contains the *evaluated results* and a read-only script to verify/recompute them. No retrieval/model/index code is modified or run.

## Which inputs were compared?

- A: `results/s1/source_aware_phase1_v0_1/comparison_original_bm25_v0_1/review_v0_2/original_expanded_bm25_top4_INDEPENDENT_SECOND_PASS_v0_2.csv` — already transferred by the user to SOL. The user expressly approved the v0.2 judgments in chat on November 24, 2026. Their AI-assisted annotation origin remains documented.
- B: `data/evaluation/s1/paired_eval_v0_1/source_aware_40_top4_calibrated_v0_1.csv` — an unchanged copy of the previously calibrated Phase 1 review. Most rows retain calibration rather than individually recorded human adjudication status.
- Probe: `data/evaluation/s1/paired_eval_v0_1/probe_40_scope_v0_1.json` — original 40-query source-scope and legacy-rank evidence, unchanged.

Both A and B were retrieved previously against exactly the **3,566-passage expanded canonical index**. This evaluation does not load that index, because the already-hydrated original A file and original probe records suffice.

## Install on the local Mac (not SOL)

The ZIP from ChatGPT is saved in Downloads:

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/videoavatar_s1_paired_retrieval_evaluation_v0_1.zip"
test -s "$ZIP" || { echo "Missing paired evaluation ZIP"; exit 1; }
unzip -t "$ZIP"
unzip -n "$ZIP" -d "$PWD"
```

The package uses additive, versioned paths: `src/evaluation/`, `data/evaluation/s1/paired_eval_v0_1/`, `results/s1/source_aware_phase1_v0_1/paired_evaluation_v0_1/`, and `docs/s1/`. It does not replace prior review CSVs, original S1 indexes, DAPT, P1A, persona or any retriever.

## Transfer only this new release to SOL

Still on the local Mac:

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
rsync -avR \
  ./src/evaluation/s1_paired_retrieval_comparison_v0_1.py \
  ./data/evaluation/s1/paired_eval_v0_1/ \
  ./results/s1/source_aware_phase1_v0_1/paired_evaluation_v0_1/ \
  ./docs/s1/S1_PAIRED_RETRIEVAL_EVALUATION_RUNBOOK_V0_1.md \
  ./docs/s1/S1_PAIRED_RETRIEVAL_EVAL_MANIFEST_V0_1.json \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

## Integrity verification on SOL (CPU/login node, no inference)

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
"$PYTHON" src/evaluation/s1_paired_retrieval_comparison_v0_1.py \
  --repo-root . --verify-only
```

Expected:

```text
STATUS: PASS_PAIRED_RETRIEVAL_AUDIT_DEVELOPMENT_SET
Inputs: 40 queries, 32 scored, 8 context excluded
Pairwise transferred labels: 81 conflicts: 0
VERIFY-ONLY: No outputs written
```

The script validates pinned SHA-256 of **all three input files**, every recorded rank and ID against the immutable probe, the 81 shared judgment pairs, full original canonical text hashes, 75 new pairs, grade vocabulary and context-dependent exclusions. It does not access the network or initialize Qwen or MiniLM.

The packaged `results/.../paired_evaluation_v0_1/` folder already contains the output report, JSON metrics, 40-question CSV and provenance manifest. **Do not rerun in write mode with that exact output path**: the script deliberately refuses to overwrite it. To independently regenerate and compare without overwriting, use a new `--out-dir`, e.g.:

```bash
"$PYTHON" src/evaluation/s1_paired_retrieval_comparison_v0_1.py \
  --repo-root . \
  --out-dir results/s1/source_aware_phase1_v0_1/paired_evaluation_replay_v0_1
```

This is a **recalculation of metrics from saved rankings**, not another retrieval or model inference experiment. It is optional.

## Metrics and denominator conventions

- **Primary paired set**: 32 assessable questions with grades 0, 1 or 2 on the union of the displayed results. Eight underspecified, context-dependent questions are not assigned artificial zeros.
- **Grade≥1 Precision@4**: proportion of four returned passages graded 1 or 2; **Grade 2 Precision@4**: grade 2 proportion.
- **Hit@4**: whether at least one grade 2 passage appears in the top four; **RR@4 of first direct evidence** is the reciprocal of its rank, zero on none.
- **Pooled nDCG@4**: per-question judged A/B top-four union defines the ideal; the ideal includes only observed, judged passages. Three questions have no positive judgments in either top-four pool and are excluded from mean nDCG (N=29).
- **Source compliance**: 10 explicitly single-work queries require all four retrieved passages from their named work. 10 comparison queries require coverage of both named works; **direct evidence coverage** additionally requires grade 2 in each work.
- **Latency**: only the saved per-query internal BM25 times; not a controlled whole-application benchmark.
- **No Recall@4/20 or MRR@10**: absent an exhaustive or substantially pooled set of relevant documents or top-ten rankings, these are not estimable. The report never substitutes source compliance for recall.

## Gate after this evaluation

A scoped retrieval improvement is supported on the development set, but the source-aware mode **does not solve unscoped conceptual retrieval failures** and is not a demonstration of complete philosophical claim-support accuracy. Preserve the Phase 1 implementation and proceed with the outstanding **two-turn live Qwen source-aware S1 conversation** and the mechanical-plus-human citation/claim-support audit. Do not freeze S1 until that audit passes; do not automatically begin semantic Phase 2 development.
