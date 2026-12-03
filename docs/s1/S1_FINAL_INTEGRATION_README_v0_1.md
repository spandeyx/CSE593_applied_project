# VideoAvatar S1 — final integration checks v0.1

**Scope:** Two checks only: (1) canonical source coverage for *Crito* and *Apology*; (2) a single live **expanded-BM25-only** Qwen conversation, followed by mechanical evidence and manual speaker-claim review. Do not rebuild canonical batches/index, rerun the development benchmark, retrain, change frozen prompts/contracts, or add a new retrieval architecture.

**Status as delivered:** Scripts and synthetic regression tests pass. Real SOL index coverage and new live conversation **have not yet been executed**. These outputs must be reviewed before declaring S1 frozen.

## A. Install exactly into the Mac repository

Download `videoavatar_s1_final_integration_v0_1_repo_install.zip` into `~/Downloads/`.

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/videoavatar_s1_final_integration_v0_1_repo_install.zip"
test -s "$ZIP" || exit 1
unzip -l "$ZIP"
unzip -n "$ZIP" -d "$(pwd -P)"
python3 -m unittest discover -s tests -p 'test_s1_final_integration_audit_v0_1.py' -v
```

Files installed (repo-relative):

- `src/evaluation/s1_final_integration_audit_v0_1.py`
- `tests/test_s1_final_integration_audit_v0_1.py`
- `docs/s1/S1_FINAL_INTEGRATION_README_v0_1.md`
- `docs/s1/S1_FINAL_S1_FREEZE_SIGNOFF_TEMPLATE_v0_1.md`
- `docs/s1/S1_FINAL_INTEGRATION_MANIFEST_v0_1.json`

## B. Transfer to SOL from Mac

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
rsync -avR \
  ./src/evaluation/s1_final_integration_audit_v0_1.py \
  ./tests/test_s1_final_integration_audit_v0_1.py \
  ./docs/s1/S1_FINAL_INTEGRATION_README_v0_1.md \
  ./docs/s1/S1_FINAL_S1_FREEZE_SIGNOFF_TEMPLATE_v0_1.md \
  ./docs/s1/S1_FINAL_INTEGRATION_MANIFEST_v0_1.json \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

## C. Check 1: Crito / Apology index and candidate coverage (SOL login node, CPU only)

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
"$PYTHON" -m unittest discover -s tests -p 'test_s1_final_integration_audit_v0_1.py' -v
"$PYTHON" src/evaluation/s1_final_integration_audit_v0_1.py coverage \
  --repo-root . \
  --out-file results/s1/final_integration_v0_1/coverage_v0_1.json
```

The coverage audit reads the **existing** 3,466-document BM25 index, the immutable canonical batch JSONL, and any two existing raw query-results `dev_r06_raw_s1_v02_search.json` and `dev_r07_raw_s1_v02_search.json`. It compares canonical and indexed passage IDs/texts, reports indexed *Crito*/*Apology* counts, and distinguishes (i) missing canonical sources, (ii) index omissions, (iii) works indexed but absent from BM25 candidate top 20, and (iv) candidates in top 20 but absent from top four. It does **not** rebuild any data.

The report defaults to `results/s1/final_integration_v0_1/coverage_v0_1.json`; if you rerun, specify a **new** `--out-file` name to preserve prior evidence. If index auto-location fails, supply the actual index path with `--index-file ...` after verifying the path with `find results/s1 -name '*.json'`.

**Interpretation:** If the work is in the canonical batches and index, but missing from top-20 BM25 candidate retrieval, that is a retrieval-coverage failure, **not** a defect in the corpus or indexing. Do not rebuild the index for that finding. If the canonical source contains the work but index genuinely omits or corrupts it, stop and investigate that specific defect.

## D. Check 2 preflight: verify which CLI actually supports expanded BM25 chat

On SOL **login node** (not a GPU node):

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
"$PYTHON" src/inference/s1_cli_v0_2.py chat --help
"$PYTHON" src/inference/s1_cli_v0_1.py chat --help
```

**Do not assume** that S1 v0.1 `chat` implements expanded BM25: original S1 v0.1 uses capped BM25. **Do not assume** S1 v0.2 `chat` implements expanded BM25: the v0.2 development candidate uses MiniLM reranking. We need an existing explicit `expanded-BM25-only` option **or** a narrowly versioned, source-reviewed integration change that logs the true retrieval mode before running the live conversation. A runtime switch must be visible in session config/provenance; hidden monkeypatching does not meet this requirement.

If `chat --help` has no explicit expanded-only mode, collect **only three source files** (no model weights, no index):

```bash
cd /scratch/spande96/VideoAvatar || exit 1
zip -j "$HOME/s1_expanded_chat_mode_source_review_v0_1.zip" \
  src/inference/s1_cli_v0_2.py \
  src/retrieval/s1_bm25_reranker_v0_2.py \
  configs/s1/s1_config_v0_2.json
```

Then in **Mac terminal**:

```bash
scp spande96@sol.asu.edu:~/s1_expanded_chat_mode_source_review_v0_1.zip "$HOME/Downloads/"
```

Share `chat --help` and, only if no mode exists, this small ZIP. The correction, if needed, is narrowly scoped to selecting and logging the *already implemented* `pool_only` top four, **not** a new retriever or bridge. No claims about live results until the corrected CLI is actually run.

## E. Run exactly one live two-turn conversation (after the real expanded-only mode is confirmed)

Allocate one GPU node (example matching earlier project allocations):

```bash
cd /scratch/spande96/VideoAvatar || exit 1
salloc -p htc -q public -N 1 -n 1 -c 4 --mem=32G -G a100:1 -t 00:45:00
srun --pty bash
```

Inside GPU node:

```bash
cd /scratch/spande96/VideoAvatar || exit 1
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
nvidia-smi
```

Run the **verified CLI command for expanded-only mode** (do not substitute S1 v0.2 default reranking). Keep S0 v0.2 model, prompt and generation settings. Two fixed questions:

1. `Does Nicias distinguish fearlessness from courage? Ground your response in an exact passage from Laches and identify who speaks.`
2. `Is that Nicias's position or Socrates' own view? What remains disputed in the dialogue? Cite the passage that justifies your answer.`

Save the original JSONL transcript intact. Do **not** treat terminal output alone as sufficient evidence. Confirm the session header's `configuration.retriever` names an expanded-BM25-only mode and the trace's retrieved passages are exactly the BM25 pool top four (not reranked). If the CLI does not provide such an option, follow Section D before proceeding.

## F. Audit saved JSONL transcript (SOL login node, CPU only)

Use the exact new session path printed by the verified chat implementation; replace the example below only with that actual path:

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
"$PYTHON" src/evaluation/s1_final_integration_audit_v0_1.py audit-trace \
  --repo-root . \
  --trace-file 'results/s1/EXACT_GENERATED_SESSION_PATH.jsonl' \
  --out-file results/s1/final_integration_v0_1/trace_audit_v0_1.json
```

The audit verifies: canonical SHA and passage identities; each cited passage's `start_char:end_char` and exact excerpt; speaker **metadata** matches the stored canonical record; `[E#]` citations resolve to a retrieved passage; and the trace identifies a verifiable expanded-only runtime mode. It refuses false `PASS` for MiniLM or original capped BM25. It creates `trace_audit_v0_1_claim_attribution_review.csv` containing the surrounding answer text for every cited claim. A **human reviewer** must verify the claim's speaker attribution and support before final S1 freeze. Exact metadata matching alone cannot prove that generated prose attributes an argument correctly.

Some acceptable quotations may be paraphrased in the model's answer; this mechanical audit verifies retrieved **source quotes** and source fingerprints, not every generated claim or free-form paraphrase. No Stephanus citations should be made without verified alignment.

## G. Required evidence before S1 freeze

- Coverage JSON confirms whether *Crito* and *Apology* are present in the index and explains any top-20 miss.
- One genuine, versioned **expanded-only** two-turn Qwen JSONL transcript and its exact SHA.
- Mechanical trace-audit report without integrity failures.
- Human acceptance of generated claim-to-speaker and quotation fidelity using claim-attribution review CSV.
- Versioned final S1 freeze record, preserving baseline model/config, corpus/index hashes, the development comparison and limits of its claims.

The retrieval decision to use expanded BM25 is already made on development evidence; **this package does not reopen that research choice**. Only a demonstrated source/runtime-integrity defect justifies further implementation work.
