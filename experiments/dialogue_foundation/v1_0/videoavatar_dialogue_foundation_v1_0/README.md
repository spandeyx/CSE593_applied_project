# VideoAvatar conversational foundation v1.0 (Bundle 1 only)

Read the architecture specification, LITERATURE_REVIEW.md, METHOD_SELECTION.md, ALGORITHM_SPECIFICATION.md, ACCEPTANCE_CRITERIA.md, REVIEWER_GUIDE.md and VERIFICATION_REPORT.md before execution. AI-assisted technical approval for local implementation only; owner acceptance of the protocol and SOL execution are pending. This is an isolated staging package, not a production replacement. No retrieval, state extraction, source validation, training or private final benchmark.

## 1. Mac — extract and verify (no overwrite)

```bash
PROJECT="$HOME/PycharmProjects/VideoAvatar"
PARENT="$PROJECT/experiments/dialogue_foundation/v1_0"
FOUND="$PARENT/videoavatar_dialogue_foundation_v1_0"
mkdir -p "$PARENT"
test ! -e "$FOUND" && unzip -n "$HOME/Downloads/videoavatar_dialogue_foundation_v1_0.zip" -d "$PARENT/"
cd "$FOUND" || exit 1
shasum -a 256 -c SHA256SUMS.txt
python3 tests/test_foundation.py
```

Read the acceptance criteria and scenario scripts before running. Do not transfer the reviewer guide as model input. If tests or hash verification fail, stop and share the error. The runtime depends only on Python standard library until actual inference/preflight tokenizer load.

## 2. Mac — stage only runtime on SOL

```bash
REMOTE=spande96@sol.asu.edu
DEST=/scratch/spande96/VideoAvatar/videoavatar_dialogue_foundation_v1_0
ssh "$REMOTE" "mkdir '$DEST'" && \
scp "$FOUND"/runtime/*.py "$FOUND"/runtime/*.json "$FOUND"/runtime/*.txt "$REMOTE:$DEST/" && \
ssh "$REMOTE" "cd '$DEST' && sha256sum -c SHA256SUMS.txt"
```

Five files transferred (implementation, spec, prompt, scenarios, checksums). This creates a new directory only; if it exists, inspect it rather than overwrite. Models and adapter accessed in place; no network downloads or package installation.

## 3. SOL — CPU preflight

```bash
cd /scratch/spande96/VideoAvatar || exit 1
REPO="$PWD"
FOUND="$REPO/videoavatar_dialogue_foundation_v1_0"
PYTHON=/scratch/spande96/s2-qlora-v01/bin/python
CACHE=/scratch/spande96/p1a_qwen_hf_cache/hub
OUT="$REPO/results/dialogue_foundation/v1_0"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
cd "$FOUND" && sha256sum -c SHA256SUMS.txt && \
  "$PYTHON" foundation.py preflight --repo-root "$REPO" --cache-dir "$CACHE"
```

Expected `FOUNDATION_CPU_PREFLIGHT_PASS` in JSON. Confirms paths, adapter lineage, tokenizer template smoke and metadata fingerprints, not semantic quality or GPU inference. No full model-weight cryptographic audit; the snapshot revision and metadata/shard size fingerprints are logged. Stop if preflight fails.

## 4. SOL — one GPU allocation and one paired suite

Use existing allocation if active, otherwise from login node:

```bash
salloc -p htc -q public -N 1 -n 1 -c 4 --mem=32G -G a100:1 -t 01:00:00
srun --cpu-bind=none --pty bash
```

Reinitialize variables from step 3 in the compute shell. Run only once after the owner agrees to the protocol:

```bash
nvidia-smi
"$PYTHON" -u "$FOUND/foundation.py" suite \
  --repo-root "$REPO" --cache-dir "$CACHE" \
  --output "$OUT/paired_v1_0"
cat "$OUT/paired_v1_0/result.json"
```

Expected `FOUNDATION_SUITE_COMPLETE_REVIEW_PENDING`, 8 conversations and 48 turns. Do not interpret that as passed semantic acceptance. The suite sequentially loads BASE and ADAPTED, both using the same instruction checkpoint and system prompt. The actual generated histories differ and are recorded. Adapter activation is probed numerically. Full history is preserved until the fixed budget; a failure stops and records partial output. Output folders must not already exist. If an allocation expires or an error occurs, do not delete results or automatically rerun; preserve failure.json and logs, inspect defect before authorizing rerun.

## 5. Retrieve diagnostics, review before next bundle

On Mac:

```bash
PROJECT="$HOME/PycharmProjects/VideoAvatar"
RESULTS="$PROJECT/results/dialogue_foundation/v1_0"
mkdir -p "$RESULTS"
test ! -e "$RESULTS/paired_v1_0" && \
scp -r spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/results/dialogue_foundation/v1_0/paired_v1_0 "$RESULTS/"
```

Review `review_conversations.json` and `review_scores.csv` separately from `arm_mapping_keep_separate.json` and labeled `turns.jsonl`. To preserve reviewer blindness, provide only the first two files plus the guide to the reviewer. The full output directory is for engineering diagnosis, not blind review. After review, archive the result directory (do not overwrite an existing archive):

```bash
cd "$RESULTS" || exit 1
test ! -e foundation_paired_diagnostics_v1_0.zip && zip -r foundation_paired_diagnostics_v1_0.zip paired_v1_0
unzip -t foundation_paired_diagnostics_v1_0.zip
```

## 6. Natural conversation (one candidate, after review)

Use `--arm BASE` or `--arm ADAPTED` according to the paired review. In a GPU shell with variables initialized:

```bash
"$PYTHON" -u "$FOUND/foundation.py" chat \
  --repo-root "$REPO" --cache-dir "$CACHE" \
  --arm BASE --max-turns 30 --output "$OUT/base_manual_v1_0"
```

This example uses BASE, not a preselected winner. For ADAPTED change arm and output path. Exit with `/quit`; no silent truncation or memory reset. Try a sustained ten-minute discussion, offer a counterexample, revise your view, and change the topic. Exact source questions cannot be verified in this no-RAG configuration; that is intentional. Report your experience and preserve the logs. These logs contain conversation text; don't include confidential material. No TTS yet.

## Boundaries and next decision

No further training. No Bundle 2 implementation until owner reviews B1. If neither backend meets the feasibility gate, document the blocker and decide explicitly how to proceed; no tuning against these scripts. Original S0–S3 and DAPT/S4 files remain unchanged. No private benchmark access.
