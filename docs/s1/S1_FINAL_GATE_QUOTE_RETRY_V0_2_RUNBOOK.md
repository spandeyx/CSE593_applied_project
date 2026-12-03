# VideoAvatar — S1 Final Citation Gate v0.2 (Targeted Correction)

**Status:** locally tested correction candidate; NOT live validated, NOT frozen.
**Deployment rule:** do not change, overwrite, rerun, or rebuild frozen S0, S1 v0.1/v0.2, source-aware BM25 v0.1, original 3,466-passage index, the 3,566-passage Crito-expanded index, or any earlier evaluation dataset.

## Diagnosis and rationale

The failed two-turn trace contains two successful source-aware retrievals and substantive raw Qwen answers, but both were rejected by the *unchanged* `s1_cli_v0_1.validate_generated()` exact-quotation rule. The *Apology* quote contains a source newline that Qwen omitted. More seriously, the *Crito* answer presents Socrates' interrogative sentence as an endorsed declaration. Relaxing the exact substring check to whitespace-only matching would therefore mask a real speaker/stance risk.

In addition, `s1_source_aware_phase1_audit_v0_1.py` reports `accepted_cited_turns=len(matched)` even when `accepted_answer=None`. The new v0.2 audit corrects that aggregate without modifying the original auditor.

**Correction boundary:** new runtime adapter, one non-exact-quotation-triggered retry, original strict validator, independent v0.2 audit. First attempt uses the original frozen prompt and generation settings. If it is rejected *specifically* for a non-exact quotation, one new generation receives additional instructions to paraphrase, respect dramatic speech acts, cite only existing `[E#]` markers, and avoid invented scholarly references. Both raw answers, both actual prompt hashes, citation results and retry count remain in an immutable session trace. No generated quotations are automatically normalized or modified. Failures remain failures.

**Not certified by software:** semantic claim support, speaker attribution in an unlabeled passage, and whether a question has been promoted into an asserted proposition. These still require passage-by-passage review after mechanical integrity passes.

## 1. Mac — download, test, unzip to repo root

Save `videoavatar_s1_final_gate_quote_retry_v0_2.zip` to `~/Downloads`. Run from the **Mac terminal**:

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/videoavatar_s1_final_gate_quote_retry_v0_2.zip"
test -s "$ZIP" || exit 1
unzip -t "$ZIP" || exit 1
unzip -n "$ZIP" -d "$PWD" || exit 1
```

The archive contains only five newly versioned files:

- `src/inference/s1_quote_retry_v0_2.py`
- `src/inference/s1_source_aware_chat_v0_2.py`
- `src/evaluation/s1_final_gate_audit_v0_2.py`
- `tests/test_s1_final_gate_quote_retry_v0_2.py`
- `tests/test_s1_final_gate_mock_chat_v0_2.py`

plus this runbook and the versioned release manifest.

## 2. Mac — transfer ONLY these versioned files to SOL

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
rsync -avR \
  ./src/inference/s1_quote_retry_v0_2.py \
  ./src/inference/s1_source_aware_chat_v0_2.py \
  ./src/evaluation/s1_final_gate_audit_v0_2.py \
  ./tests/test_s1_final_gate_quote_retry_v0_2.py \
  ./tests/test_s1_final_gate_mock_chat_v0_2.py \
  ./docs/s1/S1_FINAL_GATE_QUOTE_RETRY_V0_2_RUNBOOK.md \
  ./docs/s1/S1_FINAL_GATE_QUOTE_RETRY_V0_2_MANIFEST.json \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

Note correct host: **`sol.asu.edu`**. All paths are relative to the repo root; `-avR` preserves them. Nothing is copied over the frozen v0.1 code.

## 3. SOL login node — CPU-only tests and preflight

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
unset HF_HUB_CACHE

"$PYTHON" -m unittest discover -s tests -p 'test_s1_final_gate_*.py' -v || exit 1
"$PYTHON" src/inference/s1_source_aware_chat_v0_2.py preflight --repo-root . || exit 1
```

Expected: all six local CPU tests pass; preflight reports 3,566 passages, frozen source/hash/model/configuration, `BM25_POOL20_SOURCE_AWARE_V0_1`, candidate 20 → selected 4, no MiniLM, and the bounded retry policy. No model loaded on login node.

## 4. SOL compute node — ONE controlled two-turn live session

Request GPU resources if not already allocated:

```bash
salloc -p htc -q public -N 1 -n 1 -c 4 --mem=32G -G a100:1 -t 00:45:00
srun --pty bash
```

Then on the allocated GPU compute node:

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
unset HF_HUB_CACHE
nvidia-smi

"$PYTHON" src/inference/s1_source_aware_chat_v0_2.py chat --repo-root . --max-turns 2
```

Paste these **same exact questions** used in the failed v0.1 live test:

**Turn 1:**

`In Plato's Apology, what does Socrates say about whether he possesses wisdom? Explain his position using the dialogue's evidence.`

**Turn 2:**

`Compare the discussion of wisdom in Apology with Socrates' discussion in Crito about whose opinions deserve consideration. Explain the connection and distinguish the claims made by the different dramatic speakers.`

The first attempt uses the original derived prompt; only if it fails with the known exact-quotation reason does the v0.2 adapter retry once. **A retry may still fail; do not claim success based on the CPU simulation.** The raw first and final generated answers are both in the new session JSONL.

## 5. SOL login node — audit the new trace

Exit the GPU shell to return to a SOL login node if needed. Run:

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
BASE=results/s1/source_aware_phase1_v0_2
TRACE=$(ls -t "$BASE"/sessions/s1_source_aware_session_*.jsonl | head -n 1)
test -s "$TRACE" || exit 1
sha256sum "$TRACE"

"$PYTHON" src/evaluation/s1_final_gate_audit_v0_2.py audit-trace \
  --repo-root . --trace-file "$TRACE" --require-turns 2 \
  --out-file "$BASE/s1_final_gate_live_audit_v0_2.json"
```

If this exact output path already exists, use another versioned output filename: the audit is intentionally non-overwriting.

**Mechanical success** means: `status=PASS_MECHANICAL_HUMAN_REVIEW_PENDING`, `accepted_cited_turns=2`, no problems, correct replay of top-four passages and original strict validator for each attempted answer. It does **not** mean philosophical quality or S1 freeze is certified. Failure leaves `BLOCKED` with the recorded reason. The auditor also saves `s1_final_gate_live_audit_v0_2_human_review.csv` containing claim-review columns and exact citable excerpts.

## 6. Download evidence to Mac and share

From the **Mac terminal** (not SOL):

```bash
scp \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/results/s1/source_aware_phase1_v0_2/s1_final_gate_live_audit_v0_2.json \
  "$HOME/Downloads/"
scp \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/results/s1/source_aware_phase1_v0_2/s1_final_gate_live_audit_v0_2_human_review.csv \
  "$HOME/Downloads/"
```

For the session trace, copy the **exact filename printed by the chat**:

```bash
scp 'spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/results/s1/source_aware_phase1_v0_2/sessions/s1_source_aware_session_*.jsonl' "$HOME/Downloads/"
```

**Share the trace JSONL, audit JSON, and human review CSV together.** We will inspect every source-based statement, identify unsupported or overstated positions, check exact citation identity and dramatic speakers, and issue the final `S1_READY_TO_FREEZE` or `S1_FREEZE_BLOCKED` decision. If the mechanical auditor fails, inspect the error first rather than opening another unbounded development cycle.
