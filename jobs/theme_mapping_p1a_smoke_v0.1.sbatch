#!/bin/bash
#SBATCH --job-name=socratic-p1a-smoke-v01
#SBATCH --partition=htc
#SBATCH --qos=public
#SBATCH --account=grp_hdavulcu
#SBATCH -G a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:20:00
#SBATCH --output=logs/p1a_smoke_v01_%j.out
#SBATCH --error=logs/p1a_smoke_v01_%j.err

set -euo pipefail
cd /scratch/$USER/VideoAvatar
mkdir -p logs data/corpus_structure/themes/candidates results/corpus_structure
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
export HF_HOME=/scratch/$USER/hf_cache
export TOKENIZERS_PARALLELISM=false

echo "=== P1A thematic mapping smoke test ==="
echo "Job ID: ${SLURM_JOB_ID}"
echo "Node: $(hostname)"
date -Is

$PYTHON - <<'PY'
import sys, torch, transformers
print("Python:",sys.executable)
print("PyTorch:",torch.__version__)
print("Transformers:",transformers.__version__)
print("CUDA available:",torch.cuda.is_available())
if not torch.cuda.is_available(): raise RuntimeError("CUDA GPU unavailable")
print("GPU:",torch.cuda.get_device_name(0))
print("BF16:",torch.cuda.is_bf16_supported())
PY

$PYTHON src/corpus_structure/run_theme_mapping_p1a.py --limit 2

echo "=== P1A smoke test finished ==="
date -Is
