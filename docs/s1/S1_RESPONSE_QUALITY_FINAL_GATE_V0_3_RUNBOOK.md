# VideoAvatar S1 response-quality final gate v0.3 — bounded correction

**Status:** CPU-tested development candidate, **not** yet live Qwen-validated or authorized for S1 freeze.

## Scope and unchanged assets

The previous live v0.2 two-turn test passed exact mechanical citation checks but exposed three issues: claims stronger than the cited source (notably an absolute human-wisdom conclusion), a Socratic question in *Crito* presented as a speaker-endorsed assertion, and an answer cut short at the frozen 384-token limit.

This package adds a **separate, versioned response-quality risk screen and one quality-oriented retry**. It retains the first attempt's frozen system prompt, model, sampling (`do_sample=false`), seed, 384-token cap, quote-validator, source-aware 20-to-4 BM25 selection, 3,566 passages, citation ID/offset integrity, S0, DAPT, SFT, and existing results. The existing **v0.2 quotation retry remains unchanged**. Old scripts are not overwritten.

The run **can** make up to three total generations *per turn*: original, an optional non-exact-quotation retry, and an optional response-risk retry (only after a mechanically cited attempt). Each attempted answer, reason, prompt hash, acceptance state and risk flag is retained in a new JSONL trace. If the last attempt is invalid, it is **refused**, never silently repaired or displayed as an accepted citation. The generation token limit stays unchanged; the final retry instructs brevity instead of increasing it.

## Detection scope (read before interpreting metrics)

The new rules conservatively flag generated answers that: (1) reach the frozen maximum token count, (2) have unfinished endings, (3) use suspiciously strong universal language not explicitly mirrored in supplied evidence, (4) present a question from an explicitly labeled dramatic speaker as that speaker's endorsed statement, or (5) exceed a 160-word response budget. This is **not** a semantic entailment model: it may miss errors or flag legitimate language. It must never be used as a claim-level accuracy certificate. Source metadata that is unverified stays unverified; a dramatic speech label does not establish philosophical assent. Independent claim-to-source review is compulsory after any PASS.

### Mac: unzip new versioned files in repository root

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/videoavatar_s1_response_quality_final_gate_v0_3.zip"
test -s "$ZIP" || exit 1
unzip -t "$ZIP" || exit 1
unzip -n "$ZIP" -d "$PWD" || exit 1
```

Only these seven versioned paths are installed:

- `src/inference/s1_response_quality_v0_3.py`
- `src/inference/s1_source_aware_chat_v0_3.py`
- `src/evaluation/s1_final_gate_audit_v0_3.py`
- `tests/test_s1_response_quality_v0_3.py`
- `tests/test_s1_final_gate_mock_chat_v0_3.py`
- `docs/s1/S1_RESPONSE_QUALITY_FINAL_GATE_V0_3_RUNBOOK.md`
- `docs/s1/S1_RESPONSE_QUALITY_FINAL_GATE_V0_3_MANIFEST.json`

### Mac: transfer to SOL, preserving exact relative paths

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
rsync -avR \
  ./src/inference/s1_response_quality_v0_3.py \
  ./src/inference/s1_source_aware_chat_v0_3.py \
  ./src/evaluation/s1_final_gate_audit_v0_3.py \
  ./tests/test_s1_response_quality_v0_3.py \
  ./tests/test_s1_final_gate_mock_chat_v0_3.py \
  ./docs/s1/S1_RESPONSE_QUALITY_FINAL_GATE_V0_3_RUNBOOK.md \
  ./docs/s1/S1_RESPONSE_QUALITY_FINAL_GATE_V0_3_MANIFEST.json \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

The SSH hostname is **`sol.asu.edu`**, not `sol1.asu.edu`.

### SOL login node: CPU-only tests and pinned preflight

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
unset HF_HUB_CACHE
"$PYTHON" -m unittest discover -s tests -p 'test_s1_*v0_3.py' -v || exit 1
"$PYTHON" src/inference/s1_source_aware_chat_v0_3.py preflight --repo-root . || exit 1
```

Preflight will refuse changed frozen S0/S1 dependencies, changed v0.1/v0.2 source-aware code, missing prior v0.2 quote retry, or changed pinned corpus/index. A PIN failure is a stop signal; do not force the scripts through.

### SOL GPU compute node: one live verification, SAME EXACT questions

```bash
salloc -p htc -q public -N 1 -n 1 -c 4 --mem=32G -G a100:1 -t 00:45:00
srun --pty bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
unset HF_HUB_CACHE
nvidia-smi
"$PYTHON" src/inference/s1_source_aware_chat_v0_3.py chat --repo-root . --max-turns 2
```

**Turn 1** (paste verbatim):

`In Plato's Apology, what does Socrates say about whether he possesses wisdom? Explain his position using the dialogue's evidence.`

**Turn 2** (paste verbatim):

`Compare the discussion of wisdom in Apology with Socrates' discussion in Crito about whose opinions deserve consideration. Explain the connection and distinguish the claims made by the different dramatic speakers.`

Record the printed `Transcript saved:` path. The new trace is under `results/s1/source_aware_phase1_v0_3/sessions/`. Previous traces remain unchanged.

### SOL login node: audit the newly generated trace

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
BASE=results/s1/source_aware_phase1_v0_3
TRACE=$(ls -t "$BASE"/sessions/s1_source_aware_session_*.jsonl 2>/dev/null | head -n 1)
test -s "$TRACE" || { echo 'No v0.3 trace found'; exit 1; }
sha256sum "$TRACE"
"$PYTHON" src/evaluation/s1_final_gate_audit_v0_3.py audit-trace \
  --repo-root . --trace-file "$TRACE" --require-turns 2 \
  --out-file "$BASE/s1_final_gate_live_audit_v0_3.json"
```

A **mechanical + risk-screen** PASS would be `PASS_MECHANICAL_HUMAN_REVIEW_PENDING` with two accepted turns, no problems, and no accepted cutoff. This does **not** authorize S1 freezing. If audit path already exists use a *new* versioned output filename; never overwrite previous evidence.

### Download trace and audit for the independent claim-level check

In Mac terminal (not SOL), use the exact trace filename printed in the new session. E.g.:

```bash
scp 'spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/results/s1/source_aware_phase1_v0_3/sessions/s1_source_aware_session_*.jsonl' "$HOME/Downloads/"
scp 'spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/results/s1/source_aware_phase1_v0_3/s1_final_gate_live_audit_v0_3.json' "$HOME/Downloads/"
scp 'spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/results/s1/source_aware_phase1_v0_3/s1_final_gate_live_audit_v0_3_human_review.csv' "$HOME/Downloads/"
```

Review **every substantive claim**, citation, speaker, negation, philosophical conclusion and answer ending against the *actual supplied passages*. A PASS is `PASS_MECHANICAL_HUMAN_REVIEW_PENDING`, not `S1_READY_TO_FREEZE`.

## Scope of the final decision

Only if the independent review finds each accepted answer adequately supported and complete, the correct source/speaker stance, and no invented references or unqualified overclaims should we authorize freezing the **S1 development baseline** and proceed to S2. Otherwise document the exact blocker; do not reopen BM25, regenerate the earlier 40-query comparison or retrain DAPT.
