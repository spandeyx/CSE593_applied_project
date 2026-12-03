#!/bin/bash
#SBATCH --job-name=compare-smoke
#SBATCH --partition=htc
#SBATCH --qos=public
#SBATCH --account=grp_hdavulcu
#SBATCH -G a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=01:00:00
#SBATCH --output=logs/%x_%j.out
#SBATCH --error=logs/%x_%j.err
#
# Smoke test before any full run: the first turn of 8 development items for every arm.
# Fails an arm whose generation calls reach the token limit too often or that gives an empty answer.
# Submit from the package folder after the dev preflight:
#   sbatch jobs/smoke_job.sbatch

set -euo pipefail
source jobs/comparison_paths.sh
select_set dev

nvidia-smi --query-gpu=name,memory.total --format=csv
"$PYTHON" -u runtime/compare.py smoke "${SET_ARGS[@]}" "${FROZEN_ARGS[@]}" \
  --preflight-dir "$OUT/preflight" --output "$SMOKE_DIR"
