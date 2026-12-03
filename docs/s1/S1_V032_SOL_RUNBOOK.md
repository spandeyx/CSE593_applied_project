# S1 v0.3.2 — Install, test, live verify, and preserve evidence

This archive is a *new versioned retry adapter*, not a retriever or dataset change. Do not overwrite or remove earlier S1 code, indices, experiments, trace files or reviews.

## A. Install on Mac from Downloads

Run in the **local Mac** terminal:

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/videoavatar_s1_evidence_indexed_final_gate_v0_3_2.zip"
test -s "$ZIP" || exit 1
unzip -t "$ZIP" || exit 1
unzip -n "$ZIP" -d "$PWD" || exit 1

rsync -avR \
  ./src/inference/s1_quality_retry_v0_3_2.py \
  ./src/inference/s1_source_aware_chat_v0_3_2.py \
  ./src/evaluation/s1_final_gate_audit_v0_3_2.py \
  ./tests/test_s1_evidence_indexed_final_gate_v0_3_2.py \
  ./docs/s1/S1_V032_FAILURE_FINDINGS.md \
  ./docs/s1/S1_V032_SOL_RUNBOOK.md \
  ./docs/s1/S1_V032_MANIFEST.json \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

`rsync -avR` retains the repository-relative layout. If an SSH/Duo prompt appears, complete authentication.

## B. CPU tests and preflight on SOL login node

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
unset HF_HUB_CACHE

"$PYTHON" -m unittest discover -s tests \
  -p 'test_s1_evidence_indexed_final_gate_v0_3_2.py' -v || exit 1
"$PYTHON" src/inference/s1_source_aware_chat_v0_3_2.py \
  preflight --repo-root . || exit 1
```

Expected: 10 passing regression tests; source-aware preflight PASS with 3,566 passages, 20 candidates, four evidence excerpts, no cross-encoder, pinned S0/S1 hashes. A SHA mismatch is a stop condition; do not edit old scripts to make it pass.

## C. One controlled live run on an allocated A100

On the login node, if *no allocation is already active*:

```bash
salloc -p htc -q public -N 1 -n 1 -c 4 --mem=32G -G a100:1 -t 00:45:00
```

If allocation leaves you on the login node, run one `srun --cpu-bind=none --pty bash`. If your prompt already shows a compute host with an A100 accessible from `nvidia-smi`, do not nest another `srun`. Use `hostname`, `echo "$SLURM_JOB_ID"`, and `nvidia-smi` to confirm.

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
unset HF_HUB_CACHE
"$PYTHON" -u src/inference/s1_source_aware_chat_v0_3_2.py \
  chat --repo-root . --max-turns 2
```

Enter the **same two questions exactly**:

Turn 1:

`In Plato's Apology, what does Socrates say about whether he possesses wisdom? Explain his position using the dialogue's evidence.`

Turn 2:

`Compare the discussion of wisdom in Apology with Socrates' discussion in Crito about whose opinions deserve consideration. Explain the connection and distinguish the claims made by the different dramatic speakers.`

Do not erase an unsuccessful run. Every generation attempt and its risk flags remain evidence.

## D. Audit the new trace (no GPU required)

Return to the SOL repo root, preferably on the login node:

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
unset HF_HUB_CACHE
BASE=results/s1/source_aware_phase1_v0_3_2
TRACE=$(ls -t "$BASE"/sessions/s1_source_aware_session_*.jsonl 2>/dev/null | head -n 1)
test -s "$TRACE" || { echo 'No new v0.3.2 trace found'; exit 1; }
"$PYTHON" src/evaluation/s1_final_gate_audit_v0_3_2.py \
  audit-trace --repo-root . --trace-file "$TRACE" --require-turns 2 \
  --out-file "$BASE/s1_final_gate_live_audit_v0_3_2.json"
```

`PASS_MECHANICAL_HUMAN_REVIEW_PENDING` with `accepted_cited_turns=2` and no problems is a **mechanical** pass only. Philosophical support, exact speaker stance, and response completeness must be independently reviewed before freeze. The auditor refuses to overwrite existing output reports; choose a new output name for a subsequent run.

## E. Package actual live evidence for review, even if BLOCKED

```bash
python3 - "$TRACE" "$BASE/s1_final_gate_live_audit_v0_3_2.json" \
  "$BASE/s1_final_gate_live_audit_v0_3_2_human_review.csv" <<'PY'
import sys, zipfile
from pathlib import Path
files=[Path(x) for x in sys.argv[1:]]
files.extend([
 Path('src/inference/s1_quality_retry_v0_3_2.py'),
 Path('src/inference/s1_source_aware_chat_v0_3_2.py'),
 Path('src/evaluation/s1_final_gate_audit_v0_3_2.py'),
])
out=Path('results/s1/source_aware_phase1_v0_3_2/s1_v032_live_evidence.zip')
for p in files:
 if not p.is_file(): raise FileNotFoundError(p)
if out.exists(): raise FileExistsError(out)
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
 for p in files: z.write(p,arcname=p.as_posix())
with zipfile.ZipFile(out) as z: assert z.testzip() is None
print('PASS_PACKAGE_INTEGRITY',out.resolve())
PY
```

On **Mac local terminal**:

```bash
scp spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/results/s1/source_aware_phase1_v0_3_2/s1_v032_live_evidence.zip "$HOME/Downloads/"
```

Upload that ZIP. The historical v0.3.1 failure record is not overwritten or modified.
