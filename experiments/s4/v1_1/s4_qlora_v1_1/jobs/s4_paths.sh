# Paths on ASU Sol for the S4 v1.1 package. Sourced by the README commands and by s4_job.sbatch.
# Preflight verifies all of them before anything trains.

PYTHON=/scratch/spande96/s2-qlora-v01/bin/python                                   # S2 training environment
S2_RUNTIME=/scratch/spande96/VideoAvatar/s2_v1_intermediate_execution_v1_0          # frozen S2 runtime + frozen/
INSTRUCT_CACHE=/scratch/spande96/p1a_qwen_hf_cache/hub                               # Qwen3-4B-Instruct-2507 (reference tokenizer)
BASE_CACHE=/scratch/spande96/hf_cache/hub                                            # Qwen3-4B-Base @ 906bfd4b (as the comparison uses)
DAPT_DIR=/scratch/spande96/VideoAvatar/results/dapt/qwen3_4b_dapt_pilot_v0.1/pilot/best_model

export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
COMMON_ARGS=(--s2-runtime-dir "$S2_RUNTIME" --base-cache-dir "$BASE_CACHE" --dapt-dir "$DAPT_DIR")
