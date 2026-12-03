# Paths on ASU Sol for the S0-S4 comparison. Sourced by the README commands and by comparison_job.sbatch.
# Every path is checked by `preflight` (code and data by SHA-256) before any GPU job runs.

PYTHON=/scratch/spande96/s2-qlora-v01/bin/python                     # S2/S4 environment (torch, transformers, peft)
REPO=/scratch/spande96/VideoAvatar                                     # legacy S1 code, index, S3 adapter
S2_RUNTIME=$REPO/s2_v1_intermediate_execution_v1_0                     # frozen S2 runtime + frozen/
S2_TRAIN=$S2_RUNTIME/runs/train_v1_0                                   # S2 epoch-01/ and epoch-02/
S2_DEV_RUN=$S2_RUNTIME/runs/development_v1_0                           # frozen S2 dev answers (reproduction check)
INTEGRATION=$REPO/videoavatar_s1_s3_integration_v1_0                   # frozen S1/S3 runtime files
INTEGRATION_V11=$REPO/videoavatar_s1_s3_integration_v1_1/runtime       # S1/S3 grounded policy v1.1
S4_DIR=$REPO/s4_qlora_v1_1                                             # S4 package (runtime/, runs/)
INSTRUCT_CACHE=/scratch/spande96/p1a_qwen_hf_cache/hub                 # Qwen3-4B-Instruct-2507 (S0-S3)
BASE_CACHE=/scratch/spande96/hf_cache/hub                              # Qwen3-4B-Base (S4-control; found here on 1 Dec)
DAPT_DIR=$REPO/results/dapt/qwen3_4b_dapt_pilot_v0.1/pilot/best_model  # DAPT pilot weights (S4)

PRIVATE_ROOT=/scratch/spande96/VideoAvatar_private                     # private benchmark and its outputs only

export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
FROZEN_ARGS=(--repo-root "$REPO" --s2-runtime-dir "$S2_RUNTIME" --s2-train-dir "$S2_TRAIN"
  --integration-dir "$INTEGRATION" --integration-v11-dir "$INTEGRATION_V11" --s4-dir "$S4_DIR" --s4-runs-dir "$S4_DIR/runs"
  --instruct-cache-dir "$INSTRUCT_CACHE" --base-cache-dir "$BASE_CACHE" --dapt-dir "$DAPT_DIR")

# The smoke test (GPU gate before generation) always runs on the development set; both sets use its result.
SMOKE_DIR=runs/dev/smoke

# select_set dev|private: sets QUESTIONS, OUT and SET_ARGS for that question set.
select_set() {
  case "$1" in
    dev)
      QUESTIONS=$S2_RUNTIME/frozen/development_prompts.jsonl
      OUT=runs/dev
      SET_ARGS=(--set dev --questions "$QUESTIONS") ;;
    private)
      QUESTIONS=$PRIVATE_ROOT/inference_prompts_v1.jsonl
      OUT=$PRIVATE_ROOT/comparison_v1_2
      SET_ARGS=(--set private --questions "$QUESTIONS") ;;
    *) echo "set must be dev or private" >&2; return 2 ;;
  esac
}
