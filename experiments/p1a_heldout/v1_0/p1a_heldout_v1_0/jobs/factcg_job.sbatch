#!/bin/bash
# FactCG judge for the P1A held-out evaluation. Run twice, as two separate jobs:
#   sbatch --export=ALL,MODE=calibrate jobs/factcg_job.sbatch   (41 development items -> frozen threshold)
#   sbatch --export=ALL,MODE=apply     jobs/factcg_job.sbatch   (only after the threshold file is copied back and frozen)
# The model and the nltk data are downloaded once on the login node first (see README, FactCG section);
# the job itself runs offline.
#SBATCH --job-name=p1a-factcg
#SBATCH --partition=htc
#SBATCH --qos=public
#SBATCH --account=grp_hdavulcu
#SBATCH -G a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:30:00
#SBATCH --output=/scratch/%u/VideoAvatar/logs/p1a_factcg_%j.out
#SBATCH --error=/scratch/%u/VideoAvatar/logs/p1a_factcg_%j.err

set -euo pipefail

PKG=/scratch/$USER/VideoAvatar/experiments/p1a_heldout/v1_0/p1a_heldout_v1_0
DATA=/scratch/$USER/VideoAvatar/results/p1a_heldout_v1_0/factcg
PYTHON=/home/$USER/.conda/envs/avatar-dapt-v01/bin/python
export HF_HOME=/scratch/$USER/hf_cache
export NLTK_DATA=/scratch/$USER/nltk_data
export HF_HUB_OFFLINE=1
export TOKENIZERS_PARALLELISM=false

cd "$PKG"
mkdir -p logs
echo "=== P1A held-out FactCG, MODE=${MODE:?set MODE=calibrate or MODE=apply} ==="
echo "Job ID: ${SLURM_JOB_ID}  Node: $(hostname)"
date -Is

sha256sum -c SHA256SUMS_factcg.txt
$PYTHON -m unittest tests.test_factcg

if [ "$MODE" = calibrate ]; then
  $PYTHON factcg_heldout.py calibrate --dev "$DATA/inputs/factcg_dev_inputs_v1_0.jsonl" --out "$DATA/calibrate"
elif [ "$MODE" = apply ]; then
  $PYTHON factcg_heldout.py apply --dev "$DATA/inputs/factcg_dev_inputs_v1_0.jsonl" \
    --heldout "$DATA/inputs/factcg_heldout_inputs_v1_0.jsonl" \
    --threshold "$DATA/calibrate/factcg_threshold_v1_0.json" --out "$DATA/apply"
else
  echo "MODE must be calibrate or apply"; exit 2
fi
date -Is
