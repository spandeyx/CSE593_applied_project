#!/bin/bash
#SBATCH --job-name=s4-v11
#SBATCH --partition=htc
#SBATCH --qos=public
#SBATCH --account=grp_hdavulcu
#SBATCH -G a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=04:00:00
#SBATCH --output=logs/%x_%j.out
#SBATCH --error=logs/%x_%j.err
#
# One arm, three gated steps in order: smoke (2 updates) -> train (78 updates) -> check (end-of-turn gate).
# Each step refuses to run unless the previous one passed. Submit from the package folder:
#   sbatch --job-name=s4v11-control jobs/s4_job.sbatch s4_control
#   sbatch --job-name=s4v11-dapt    jobs/s4_job.sbatch s4
# Outputs: runs/<arm>_{smoke,train,check}_v1_1 (an existing folder is never overwritten).

set -euo pipefail
ARM="${1:?arm: s4 or s4_control}"
case "$ARM" in s4 | s4_control) ;; *) echo "arm must be s4 or s4_control" >&2; exit 2 ;; esac

source jobs/s4_paths.sh
nvidia-smi --query-gpu=name,memory.total --format=csv
PRE=(--preflight-dir runs/preflight_v1_1)

"$PYTHON" -u runtime/s4_train.py --mode smoke --arm "$ARM" "${COMMON_ARGS[@]}" "${PRE[@]}" \
  --output "runs/${ARM}_smoke_v1_1"
"$PYTHON" -u runtime/s4_train.py --mode train --arm "$ARM" "${COMMON_ARGS[@]}" "${PRE[@]}" \
  --smoke-dir "runs/${ARM}_smoke_v1_1" --output "runs/${ARM}_train_v1_1"
"$PYTHON" -u runtime/s4_train.py --mode check --arm "$ARM" "${COMMON_ARGS[@]}" "${PRE[@]}" \
  --train-dir "runs/${ARM}_train_v1_1" --output "runs/${ARM}_check_v1_1"
echo "S4_V1_1_ARM_DONE $ARM"
