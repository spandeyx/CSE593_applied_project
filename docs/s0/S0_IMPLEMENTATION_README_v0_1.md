# S0 v0.1 — Versioned prompt-only Socratic baseline

**Scope:** A minimal interactive CLI using the previously tested pinned Qwen3-4B-Instruct-2507 model and a versioned Socratic persona prompt. No RAG, no P1A facet classification, no DAPT, no LoRA/SFT. This implements the **S0 configuration** described in section 3.2 of the approved project proposal.

## Architecture choice

**Recommended:** Maintain a Git repository on Mac (same tracked files on SOL); run GPU inference only on SOL. Running the model on Mac is not required. The repository contains code, configurations, documentation, and small evaluation assets; model weights, large training artifacts, caches, private conversations and secrets remain external.

**Existing source inspected:** `gate_cd_integration/v0_3/source_model_bridge_v0_3.py`: pinned Qwen ID/revision; `AutoTokenizer.from_pretrained(..., local_files_only=True)`; `AutoModelForCausalLM.from_pretrained(..., dtype=torch.bfloat16, device_map='auto', local_files_only=True)`; Qwen chat template with `enable_thinking=False` and greedy `.generate`.

**Persona-policy caveat:** the exact existing `docs/persona/persona_policy_v0.2.md` wasn't supplied to the package author. The included provisional prompt is based on the approved proposal, NOT a substitute for reviewing the actual persona policy. See `S0_PERSONA_POLICY_REVIEW_v0_1.md`.

## Install — Mac

From your existing VideoAvatar repository root, inspect the ZIP with `unzip -l`, then install using `unzip -n ... -d "$(pwd -P)"`. The ZIP only creates `src/inference`, `configs/s0`, `docs/s0`, and `tests`; it does not overwrite existing files.

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
python3 src/inference/s0_cli_v0_1.py preflight --repo-root .
python3 -m unittest discover -s tests -p 'test_s0_cli_v0_1.py' -v
```

Read the complete existing `docs/persona/persona_policy_v0.2.md` and inspect the provisional `configs/s0/s0_system_prompt_v0_1.txt` before approving it. Programmatic preflight prints policy headings and hashes; it is not a semantic review.

## Transfer only version-controlled S0 code to SOL (if Git remote not yet configured)

Run **from Mac repo root** (use `rsync -R` to preserve relative paths):

```bash
rsync -avR ./src/inference/s0_cli_v0_1.py \
  ./configs/s0/s0_config_v0_1.json \
  ./configs/s0/s0_system_prompt_v0_1.txt \
  ./docs/s0/S0_PERSONA_POLICY_REVIEW_v0_1.md \
  ./docs/s0/S0_IMPLEMENTATION_README_v0_1.md \
  ./tests/test_s0_cli_v0_1.py \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

Once Git is configured, use `git commit`, `git push` on Mac, and `git pull --ff-only` on SOL. Inspect `git status` first and **never force push or overwrite already tracked files**.

## SOL GPU run

On SOL login node, request a GPU allocation using your established SLURM request. Only run model inference on allocated GPU compute nodes, never on login nodes.

```bash
cd /scratch/spande96/VideoAvatar || exit 1
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python

"$PYTHON" src/inference/s0_cli_v0_1.py preflight --repo-root .
"$PYTHON" -m unittest discover -s tests -p 'test_s0_cli_v0_1.py' -v
nvidia-smi
"$PYTHON" src/inference/s0_cli_v0_1.py chat --repo-root . --max-turns 5
```

Smoke-test a conversation: courage definition; an example/counterexample; a contradiction; how Socrates knows; ask for an exact source citation and check the model refuses to invent an unverified one. `--max-turns 5` counts meaningful user+assistant exchanges, not /commands. No pretrained weights are committed to the repository.

The script uses the **exact pinned Qwen model snapshot**. If the HF cache isn't accessible, stop and diagnose; do not silently download or switch models. The existing SOL cache can be reused.

## Logging and scope

Session traces: `results/s0/sessions/s0_session_<UTC>_<id>.jsonl` — exclusive creation, contains the user's full input, model replies, generation token counts, hashes, elapsed seconds, truncation warnings, and environment versions. Treat as potentially private; **do not commit session transcripts to Git**.

Context memory is bounded by the **4096-token prompt limit**, dropping oldest complete dialogue pairs, preserving the system message and newest user question. Greedy decoding ensures the same inference policy but does not promise perfect hardware-deterministic reproduction.

Run `git status --short` before committing. Add only the small S0 implementation/config/docs/tests. Append the appropriate lines from `docs/s0/GITIGNORE_ADDITIONS_v0_1.txt` to an existing `.gitignore` after inspecting it. Avoid committing `*.safetensors`, checkpoints, HF caches, personally identifying conversation content, secrets or SLURM logs containing sensitive data. If any large binary files have **already been tracked**, `.gitignore` does not untrack them; inspect `git ls-files` and decide explicitly how to deal with them.

## S0 completion gate

- CUDA inference completes with pinned Qwen Instruct model on SOL.
- Five short turns including at least one follow-up, without retrieval.
- Persona prompt reviewed against existing policy, version and SHA recorded.
- Trace saved with config/model/prompt hashes and truncation metadata.
- No RAG, DAPT or SFT enabled.
- Cite this as functional baseline only; held-out persona evaluations remain separate.
