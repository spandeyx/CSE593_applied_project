#!/bin/bash
#SBATCH --job-name=socratic-p1a-v04-smoke
#SBATCH --partition=htc
#SBATCH --qos=public
#SBATCH --account=grp_hdavulcu
#SBATCH -G a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:30:00
#SBATCH --output=logs/p1a_v04_smoke_%j.out
#SBATCH --error=logs/p1a_v04_smoke_%j.err

set -euo pipefail
cd /scratch/$USER/VideoAvatar
mkdir -p logs data/corpus_structure/themes/candidates results/corpus_structure

PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
export HF_HOME=/scratch/$USER/hf_cache
export TOKENIZERS_PARALLELISM=false

echo "=== P1A v0.4 two-pass thematic mapping smoke test ==="
echo "Job ID: ${SLURM_JOB_ID}"
echo "Node: $(hostname)"
date -Is

$PYTHON src/corpus_structure/run_theme_mapping_p1a_v0.4.py \
  --batch-id plato_apology_jowett_gutenberg_1656__theme_batch_001 \
  --batch-id plato_euthyphro_jowett_gutenberg_1642__theme_batch_001 \
  --batch-id plato_laches_jowett_gutenberg_1584__theme_batch_001 \
  --batch-id plato_gorgias_jowett_gutenberg_1672__theme_batch_001

echo "=== P1A v0.4 smoke test finished ==="
date -Is
