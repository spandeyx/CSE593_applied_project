# S2 v1.0 intermediate execution package

Owner approved 153 train + 25 development, exact manifest `84178556580b5abacfaa1d64cc4bc8f79cefe3c435fbd198f536d10c22e2c3f4`. The compiled freeze is bound to the selected candidate digests, screening receipt hashes, source hashes, system prompt, approved configuration, development keys, runtime code and reviewer/scoring contract. All eight deliberate-error/mask-dependent records are withheld. No private final benchmark material is included or opened. This is an intermediate experiment, not a final model selection or permission to use the private benchmark for tuning.

## What is complete

- Recompiled 178 selected exact records from approved owner-review ZIP; independently matched 343 screen submissions/results, verified 59 source references against 7 normalized works, verified all public-exclusion metadata, split/family/ancestor constraints and exact dialogue uniqueness. Semantic decisions relied on the recorded AI-assisted ledger, not a new independent review.
- `runtime/frozen`: immutable compiled dialogues plus approved manifests/config, development prompts and public controls. Only system/user/assistant dialogue enters the model; source provenance is not model input. All targets use assistant-only loss. No packing or truncation. Exact original eligible manifest is retained unchanged, including its historical PENDING fields; the separate explicit approval record and freeze manifest supersede those fields, not the payloads.
- `runtime/train_qlora.py`: offline pinned model, NF4 double quantization, BF16 compute, fresh LoRA rank 16 alpha 32 dropout .05, 3e-5 AdamW, 2 epochs, microbatch 1, accumulation 4; 39 updates/epoch, 78 total. Full training requires a successful matching 2-update smoke. Checkpoints both saved, no NLL selection. The logged baseline NLL uses a fresh quantized adapter model and is not the BF16 behavioral baseline.
- `runtime/development_inference.py`: 3 independently loaded BF16 arms (S0 matched and both epoch adapters), same prompt, greedy generation, no retrieval, no reference answers supplied, each arm's own history, no dropping history, per-arm logit-change check, 75 transcripts/174 turns, randomized blinded IDs, separate mapping. It validates both saved epoch hashes and training lineage. Do not send unblinded files to the reviewer.
- `local_review`: pre-training scoring keys for 25 development cases/58 turns, rubric, score freeze and selection CLI. Primary family-weighted B1–B5 (20 scenarios, 19 components); NONE, per-behavior, instruction compliance, conversation consistency guardrails; serious flags require explicit owner-audited adjudication; NLL only breaks exact behavioral ties, then earlier epoch. Fallback S0 if no adapter qualifies. No final benchmark inputs.
- Eight local regression tests plus synthetic CPU causal ignore-index check passed. Tests do not establish actual model behavior or GPU correctness. The exact tokenizer and real CUDA dependencies are absent locally. Preflight, smoke, training and development inference on SOL have not run yet.

## 1. Mac: verify and transfer only runtime files

Extract this ZIP on your Mac (not SOL). From the extracted `s2_v1_intermediate_execution_v1_0` directory:

```bash
shasum -a 256 -c SHA256SUMS.txt
python3 test_local.py  # optional repeat; Python 3.10+; standard library tests
REMOTE=spande96@sol.asu.edu
DEST=/scratch/spande96/VideoAvatar/s2_v1_intermediate_execution_v1_0
ssh "$REMOTE" "mkdir '$DEST'" && \
scp -r runtime/*.py runtime/frozen "$REMOTE:$DEST/" && \
ssh "$REMOTE" "cd '$DEST' && sha256sum -c -" < runtime/SHA256SUMS.txt
```

The `mkdir` intentionally fails if the destination exists. Do not delete or overwrite an existing directory; reconcile it first. No archive, README, local review keys, original candidate corpus, private benchmark, or extra source documents are transferred. The runtime checksum manifest is streamed, not copied. Keep the extracted local package and original source/approval artifacts.

## 2. SOL: actual tokenizer preflight (login node)

```bash
cd /scratch/spande96/VideoAvatar/s2_v1_intermediate_execution_v1_0
PYTHON=/scratch/spande96/s2-qlora-v01/bin/python
CACHE=/scratch/spande96/p1a_qwen_hf_cache/hub
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
"$PYTHON" train_qlora.py --mode preflight --frozen-dir frozen --cache-dir "$CACHE" --output runs/preflight_v1_0
cat runs/preflight_v1_0/result.json
```

Require `TOKENIZER_PREFLIGHT_PASS` and 153/25 rows. It checks every actual chat-template prefix and assistant completion span and max length 2048; it refuses any overflow instead of truncating. If it fails, preserve the error and do not train. No new install or download is intended.

## 3. SOL: GPU smoke test

Request an A100 allocation using the previously successful partition and QoS; walltime is an allocation request, not an estimate of runtime:

```bash
salloc -p htc -q public -N 1 -n 1 -c 4 --mem=32G -G a100:1 -t 02:00:00
srun --cpu-bind=none --pty bash
```

Inside the allocated GPU shell:

```bash
cd /scratch/spande96/VideoAvatar/s2_v1_intermediate_execution_v1_0
PYTHON=/scratch/spande96/s2-qlora-v01/bin/python
CACHE=/scratch/spande96/p1a_qwen_hf_cache/hub
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
nvidia-smi
"$PYTHON" train_qlora.py --mode smoke --frozen-dir frozen --cache-dir "$CACHE" --output runs/smoke_v1_0
cat runs/smoke_v1_0/result.json
```

Require `SMOKE_PASS`, 2 steps, parameter_updated true, finite losses/gradients, nonzero LoRA update and intact saved adapter. Preserve all smoke results. Smoke dev loss is from two cases only and not a behavioral metric. If allocation expires, request a new one before training.

## 4. SOL: full training, only after smoke success

```bash
"$PYTHON" train_qlora.py --mode train --frozen-dir frozen --cache-dir "$CACHE" --smoke-dir runs/smoke_v1_0 --output runs/train_v1_0
cat runs/train_v1_0/result.json
```

The runner checks smoke status, exact freeze/config/code/snapshot hashes and smoke adapter hashes before starting. Full training starts fresh, not from the smoke adapter or old S2 adapter. Require `TRAIN_COMPLETE`, 78 optimizer updates, epoch-01 and epoch-02 checkpoint hashes. Both checkpoints retained. Existing output directory is refused; interrupted runs are preserved and restarted under a new name if necessary, not resumed automatically.

## 5. SOL: comparative development generation (new allocation if required)

```bash
"$PYTHON" development_inference.py --frozen-dir frozen --cache-dir "$CACHE" --train-dir runs/train_v1_0 --output runs/development_v1_0
cat runs/development_v1_0/result.json
```

Require `DEVELOPMENT_GENERATED_NOT_SCORED`, 75 responses/174 turns, positive adapter reload logit deltas. Inference uses no reference history, all arms get identical prompts and own generated assistant history. If input limit is exceeded, abort instead of silently dropping turns. Empty/capped responses are preserved for assessment.

## 6. Mac: review without exposing labels

Download the five generated result files (including mapping and raw transcripts) to a new local result directory, but **send only `blinded_review.jsonl`, `local_review/development_keys.jsonl` and `local_review/REVIEWER_INSTRUCTIONS.md` to the separate semantic scoring conversation**. Do not inspect or send the mapping before the scores are frozen. The mapping and raw files are not the private final benchmark, but they reveal arms. The reviewer returns `development_blind_scores.jsonl` and `reviewer_provenance.md`. Use the local CLI:

```bash
python3 local_review/score_and_select.py freeze \
  --run local_development_run --keys local_review/development_keys.jsonl \
  --frozen-dir runtime/frozen --scores development_blind_scores.jsonl \
  --provenance reviewer_provenance.md --out local_frozen_scores
python3 local_review/score_and_select.py select \
  --run local_development_run --keys local_review/development_keys.jsonl \
  --frozen-dir runtime/frozen --score-dir local_frozen_scores --out local_selection
```

The freeze stage does not open raw transcripts or arm mapping. Selection verifies all hashes, exact mapping and raw/blind equality. If serious errors were flagged, output is `PENDING_SERIOUS_ERROR_AUDIT`, not a selected adapter. After reviewing flagged cases with the project owner, create a separately approved JSON record with the following shape (do not invent owner approval):

```json
{"status":"PROJECT_OWNER_APPROVED_SERIOUS_ERROR_AUDIT","score_freeze_sha256":"<actual SHA256 of local_frozen_scores/score_freeze.json>","result_sha256":"<actual SHA256 of local_development_run/result.json>","epochs":{"epoch-01":{"material_regression":true,"rationale":"<owner-approved finding>"},"epoch-02":{"material_regression":false,"rationale":"<owner-approved finding>"}}}
```

Rerun `select` with `--audit <file>` and a fresh output directory. A qualifying adapter is selected only by approved development criteria. If neither qualifies, retain S0 matched fallback. Final private benchmark remains separately controlled; do not use it for further training or selection.

## Reproducing the compile (optional, local only)

`python3 compile_freeze.py --inputs /path/to/original/artifacts --output new_frozen --keys local_review/development_keys.jsonl` expects the exact approved owner-review ZIP, public Archive B ZIP, v1.0 master ledger, all six private-screen candidate packages and corresponding ID/status results, source verification tar.gz and reviewed mask plan in the inputs directory. It never opens Archive A. This package already contains the compiled output; recompile not needed for execution. Compare manifest SHA-256 before use. All source/identifier checks are preliminary safeguards; recorded private decisions and AI-assisted semantic judgments do not establish guaranteed independence.
