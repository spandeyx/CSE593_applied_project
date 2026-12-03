# VideoAvatar — S1 Final Gate v0.3.1 Installation & Runbook

## Scope

- **Not** a new retriever, index, S0 prompt, decoding configuration, fine-tuning run, or semantic model.
- v0.3 and older scripts must remain unchanged. Install four **new** versioned files plus this runbook and tests.
- Original v0.3 JSONL, audit JSON, and quality-review CSV remain permanent failed-run evidence.

## Mac: install into existing VideoAvatar repo

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/videoavatar_s1_final_gate_v0_3_1_diagnostic_fix.zip"
test -s "$ZIP" || exit 1
unzip -t "$ZIP" || exit 1
unzip -n "$ZIP" -d "$PWD" || exit 1
```

Transfer **only new files** (from local Mac shell, not SOL):

```bash
rsync -avR \
  ./src/inference/s1_quality_retry_v0_3_1.py \
  ./src/inference/s1_source_aware_chat_v0_3_1.py \
  ./src/evaluation/s1_final_gate_audit_v0_3_1.py \
  ./tests/test_s1_final_gate_v0_3_1.py \
  ./docs/s1/S1_V03_FAILURE_FORENSIC_FINDINGS_AND_V031_DECISION.md \
  ./docs/s1/S1_V031_FINAL_GATE_RUNBOOK.md \
  ./docs/s1/S1_V031_FINAL_GATE_MANIFEST.json \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

## SOL login node: CPU-only tests/preflight

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
unset HF_HUB_CACHE
"$PYTHON" -m unittest discover -s tests -p 'test_s1_final_gate_v0_3_1.py' -v || exit 1
"$PYTHON" src/inference/s1_source_aware_chat_v0_3_1.py preflight --repo-root . || exit 1
```

Preflight checks the unchanged 3,566-passage index, model/configuration pins, v0.2 dependencies, and preserved v0.3 runtime SHA-256. Investigate any failure; never bypass hash pins.

## SOL GPU node: one controlled run

From SOL's **login** node only, allocate the previously used A100 if not already allocated:

```bash
salloc -p htc -q public -N 1 -n 1 -c 4 --mem=32G -G a100:1 -t 00:45:00
srun --pty bash
```

Once your prompt is `spande96@sg...`, you are on a compute node: **do not run `srun` again**. If your shell is already on a compute node with an active GPU allocation, skip both allocation steps.

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
unset HF_HUB_CACHE
nvidia-smi
"$PYTHON" -u src/inference/s1_source_aware_chat_v0_3_1.py chat --repo-root . --max-turns 2
```

Enter these **exact questions** in order:

1. `In Plato's Apology, what does Socrates say about whether he possesses wisdom? Explain his position using the dialogue's evidence.`
2. `Compare the discussion of wisdom in Apology with Socrates' discussion in Crito about whose opinions deserve consideration. Explain the connection and distinguish the claims made by the different dramatic speakers.`

The new session is written only to `results/s1/source_aware_phase1_v0_3_1/sessions/`.

## Audit on SOL after chat

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
BASE=results/s1/source_aware_phase1_v0_3_1
TRACE=$(ls -t "$BASE"/sessions/s1_source_aware_session_*.jsonl 2>/dev/null | head -n 1)
test -s "$TRACE" || exit 1
"$PYTHON" src/evaluation/s1_final_gate_audit_v0_3_1.py audit-trace \
  --repo-root . --trace-file "$TRACE" --require-turns 2 \
  --out-file "$BASE/s1_final_gate_live_audit_v0_3_1.json"
sha256sum "$TRACE" "$BASE/s1_final_gate_live_audit_v0_3_1.json"
```

The audit refuses to overwrite an existing output. If rerunning a later separate session, supply a new audit filename. Collect the new trace, audit JSON and generated `_human_review.csv`. Sharing terminal output alone is **not sufficient** for semantic freeze approval.

## Freeze gate

- Code-level preflight and six CPU regression checks are necessary but not sufficient.
- A live mechanical PASS requires two accepted citation-and-quality-screened answers, no provenance errors, no truncated answers, unchanged source and index.
- A separate review of each substantive claim against its cited passage must verify speaker metadata, interrogative versus endorsed positions, qualifications and exact citation support.
- Even a rule-screen PASS does not prove philosophical accuracy. Freeze only after independent claim-review approval.
