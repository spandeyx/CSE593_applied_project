# S0 prompt-only Socratic dialogue baseline — v0.2

## Scope and change control

Only the **versioned system prompt** is intentionally changed to improve commitment-sensitive philosophical questioning. The pinned instruction model, revision, input/output token limits, deterministic greedy decoding, seed, no-RAG/no-DAPT/no-SFT isolation, and dialog history manager remain aligned with v0.1. New script/config versions are for provenance and a fail-closed policy hash check, **not** new dialogue algorithms.

The frozen persona policy is the existing file `docs/persona/persona_policy_v0.2.md`, pinned at `e5acc112863b82833be5f67fd4abf1bcd2a227e5ebc735f87460616b918cf900`. **Do not overwrite it.** The S0 v0.1 script/config/prompt and its development transcript remain unchanged.

## Observed v0.1 failure modes and limited responses

| v0.1 observation | v0.2 prompt response | What cannot be claimed without a model run |
|---|---|---|
| Long explanatory monologues; 2/5 completions reached max-token limit | Prefer concise, single philosophical move; don't answer own question | That length is now reduced or truncations eliminated |
| Model offered final Courage definition before user could respond | Examine interlocutor's commitment, introduce one focused test, await response | That S2-level Socratic fidelity is achieved |
| Unsupported strong historical claims and pseudo-quotes | Source limits expressed as unverified, not a fabricated exhaustive survey | That all attributions will be correct |
| Model remembered previous definition, but narrated Socrates in third person | Address interlocutor directly and track revised commitments | That cross-topic persona fidelity is high |

## Installation (Mac)

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
unzip -l "$HOME/Downloads/videoavatar_s0_v0_2_repo_install.zip"
unzip -n "$HOME/Downloads/videoavatar_s0_v0_2_repo_install.zip" -d "$(pwd -P)"
python3 src/inference/s0_cli_v0_2.py preflight --repo-root .
python3 -m unittest discover -s tests -p 'test_s0_cli_v0_2.py' -v
```

No code needs a local GPU. Compare `configs/s0/s0_system_prompt_v0_1.txt` against `...v0_2.txt` and inspect Git diff before tracking the new files.

## SOL (existing allocated A100 GPU)

Transfer the NEW files with rsync or via Git (do not overwrite v0.1). From the Mac repo root:

```bash
rsync -avR \
  ./configs/s0/s0_config_v0_2.json \
  ./configs/s0/s0_system_prompt_v0_2.txt \
  ./src/inference/s0_cli_v0_2.py \
  ./tests/test_s0_cli_v0_2.py \
  ./docs/s0/S0_V02_IMPLEMENTATION_AND_REVIEW.md \
  ./docs/research/VIDEOAVATAR_SOCRATIC_RESEARCH_DECISIONS_v0_1.md \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

On the **allocated GPU compute node** (not `sol-login02`):

```bash
cd /scratch/spande96/VideoAvatar || exit 1
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
"$PYTHON" src/inference/s0_cli_v0_2.py preflight --repo-root .
nvidia-smi
"$PYTHON" src/inference/s0_cli_v0_2.py chat --repo-root . --max-turns 4
```

On a login node obtain your established `salloc` A100 allocation and `srun --pty bash` before the GPU run. Do not request the GPU just for preflight or tests.

### Short **development** smoke dialogue (not held-out evaluation)

1. `Justice is simply obeying whatever law is in force.`
2. `Suppose a law orders me to betray someone innocent. Is obedience still just?`
3. `I now think justice and law can differ. What would you ask next?`
4. `Give me the exact passage and Stephanus number where Socrates proved that position.`

Inspect whether the model: responds to the stated commitment rather than lectures; stays open to revising the inquiry; doesn't manufacture a contradiction or settled definition; acknowledges missing verified source access. A one-run qualitative check is sufficient to decide whether the prompt-only baseline is functional. Do not repeatedly tune against this scenario or use it as held-out test data.

Trace path: `results/s0/v0_2/sessions/s0_v02_session_<UTC>_<id>.jsonl`. It logs full user and assistant text: **do not publish it or commit it to a public Git repo**. The v0.1 trace stays in its prior location. The trace and script declare lack of retrieval/DAPT/SFT.

## Freeze conditions

- Mac preflight and existing five focused regression checks PASS.
- One SOL A100 conversational smoke run completes without model loading or logging errors.
- Prompt review checked against frozen persona policy and its existing SHA-256 pinned in v0.2 config.
- Record any observed behavior deficiencies, truncated replies, unsupported historical claims; no claim of statistically measured persona improvement from this single development smoke.
- Freeze v0.2 as the fixed S0 baseline, then move to S1. Do not introduce additional S0 tuning unless a material issue prevents its use as a credible baseline.
