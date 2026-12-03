#!/bin/bash
#SBATCH --job-name=socratic-p1a-v052
#SBATCH --partition=htc
#SBATCH --qos=public
#SBATCH --account=grp_hdavulcu
#SBATCH -G a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:45:00
#SBATCH --output=logs/p1a_v052_calibration_%j.out
#SBATCH --error=logs/p1a_v052_calibration_%j.err

set -euo pipefail

cd /scratch/$USER/VideoAvatar
mkdir -p logs data/corpus_structure/semantic_support results/corpus_structure

PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
export HF_HOME=/scratch/$USER/hf_cache
export TOKENIZERS_PARALLELISM=false

echo "=== P1A Evidence v0.5.2 semantic-support calibration ==="
echo "Job ID: ${SLURM_JOB_ID}"
echo "Node: $(hostname)"
date -Is

$PYTHON src/corpus_structure/run_p1a_semantic_support_v0_5_2.py \
  --condition BOTH \
  --run-tag calibration_smoke

$PYTHON src/corpus_structure/validate_p1a_semantic_support_v0_5_2.py \
  --require-conditions BOTH \
  --run-tag calibration_smoke

echo "=== P1A Evidence v0.5.2 calibration finished ==="
date -Is
