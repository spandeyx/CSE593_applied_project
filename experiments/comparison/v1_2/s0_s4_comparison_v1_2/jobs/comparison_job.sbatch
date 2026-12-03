#!/bin/bash
#SBATCH --job-name=s0s4-compare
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
# Answers of the six arms (or the arms given) on one question set; needs a passing smoke test
# (jobs/smoke_job.sbatch). Submit from the package folder:
#   sbatch --job-name=compare-dev     jobs/comparison_job.sbatch dev
#   sbatch --job-name=compare-private jobs/comparison_job.sbatch private
#   sbatch --job-name=compare-dev-s4  jobs/comparison_job.sbatch dev S4 S4_control   # only these arms
# Each arm goes to <OUT>/generation/<arm>/; a finished arm is never overwritten, so after a
# failure resubmit with the arms that are missing.

set -euo pipefail
SET="${1:?set: dev or private}"
shift
source jobs/comparison_paths.sh
select_set "$SET"
ARMS=()
if [ "$#" -gt 0 ]; then ARMS=(--arms "$@"); fi

nvidia-smi --query-gpu=name,memory.total --format=csv
"$PYTHON" -u runtime/compare.py generate "${SET_ARGS[@]}" "${FROZEN_ARGS[@]}" \
  --preflight-dir "$OUT/preflight" --smoke-dir "$SMOKE_DIR" --output "$OUT/generation" ${ARMS[@]+"${ARMS[@]}"}
