#!/bin/bash
# PLAN section 6, judges M and D: the frozen v0.5.2 runner on the 120 same-work held-out items (AMENDMENT_v1_1.md).
# Unchanged runner, prompts, model and decoding; only --items-manifest and the run tag are given.
#SBATCH --job-name=p1a-heldout-judges
#SBATCH --partition=htc
#SBATCH --qos=public
#SBATCH --account=grp_hdavulcu
#SBATCH -G a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=03:00:00
#SBATCH --output=/scratch/%u/VideoAvatar/logs/p1a_heldout_judges_%j.out
#SBATCH --error=/scratch/%u/VideoAvatar/logs/p1a_heldout_judges_%j.err

set -euo pipefail

cd /scratch/$USER/VideoAvatar
mkdir -p logs data/corpus_structure/semantic_support results/corpus_structure

PYTHON=/home/$USER/.conda/envs/avatar-dapt-v01/bin/python
export HF_HOME=/scratch/$USER/hf_cache
export TOKENIZERS_PARALLELISM=false
ITEMS=results/p1a_heldout_v1_0/judges/heldout_items_samework_v1_1.jsonl

echo "=== P1A held-out v1.0: frozen v0.5.2 judges M and D ==="
echo "Job ID: ${SLURM_JOB_ID}  Node: $(hostname)"
date -Is
echo "bd6d15525bf7f81e4c9831650646c643ee806532b061255e4718469f6ff74dd6  src/corpus_structure/run_p1a_semantic_support_v0_5_2.py" | sha256sum -c
echo "653ebfd6f48fdf13637b7dd5ac7038aee599d7c83bc9c5ecae1e5b534e2dc300  docs/methods/p1a_evidence_v0_5_2_semantic_support_protocol_v0_1.md" | sha256sum -c
sha256sum "$ITEMS"

$PYTHON src/corpus_structure/run_p1a_semantic_support_v0_5_2.py \
  --items-manifest "$ITEMS" \
  --condition BOTH \
  --run-tag heldout_v1_1_samework

$PYTHON src/corpus_structure/validate_p1a_semantic_support_v0_5_2.py \
  --require-conditions BOTH \
  --run-tag heldout_v1_1_samework

echo "=== finished ==="
date -Is
