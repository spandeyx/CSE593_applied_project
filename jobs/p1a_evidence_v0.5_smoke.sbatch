#!/bin/bash
#SBATCH --job-name=socratic-p1a-evidence-v05
#SBATCH --partition=htc
#SBATCH --qos=public
#SBATCH --account=grp_hdavulcu
#SBATCH -G a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:35:00
#SBATCH --output=logs/p1a_evidence_v05_smoke_%j.out
#SBATCH --error=logs/p1a_evidence_v05_smoke_%j.err

set -euo pipefail

cd /scratch/$USER/VideoAvatar
mkdir -p logs data/corpus_structure/themes/candidates results/corpus_structure

PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
export HF_HOME=/scratch/$USER/hf_cache
export TOKENIZERS_PARALLELISM=false

echo "=== P1A v0.5 evidence-only refinement smoke ==="
echo "Job ID: ${SLURM_JOB_ID}"
echo "Node: $(hostname)"
date -Is

$PYTHON src/corpus_structure/refine_p1a_evidence_v0.5.py

echo "=== P1A v0.5 evidence-only refinement finished ==="
date -Is
