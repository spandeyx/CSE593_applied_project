# P1A Gate D v0.3 — Exact canonical quote copy aids

## Scope

Narrow **inference-prompt** change to the tested v0.2 bridge.  No global policy,
contract candidate, source JSONL, v0.1 bridge, v0.2 bridge, model, tokenizer,
or frozen artifact is modified. Strict target-only quote validation, source hashes,
span offsets, context escalation, INQUIRY-only facet aggregation, and failure-on-
invalid-evidence remain unchanged. The 13 core functions providing these checks
are AST-identical to v0.2. This package does **not** waive exact quotation rules.

The only inference changes are:

- An explicit instruction to preserve canonical line breaks as JSON `\\n` escapes;
- Up to 18 optional exact **TARGET-only** source substrings shown as literal copy
  examples, selected deterministically by line-window position **without semantic
  ranking**. They are not accepted/endorsed support claims. The model may also
  use any other verbatim contiguous TARGET excerpt and must independently judge
  its relevance. Quote evidence from CONTEXT passages remains prohibited.
- v0.3 trace metadata for distinguishing the new inference from v0.2.

The model's output JSON **schema is unchanged**. A flattened whitespace quote is
still rejected. No automatic output repair or normalizing of the model's evidence
is introduced.

## 1. Safe Mac installation

Run these on **Mac**, from the local VideoAvatar project root:

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/p1a_gate_d_exact_quote_bridge_v0_3_repo_install.zip"
BASE=data/corpus_structure/semantic_support/expansion_preflight/v0_1/gate_cd_integration

test -f "$ZIP" || exit 1
test -f "$BASE/v0_2/source_model_bridge_v0_2.py" || exit 1
test -d data/corpus_structure/semantic_support/contracts/v0_3/policy || exit 1
unzip -l "$ZIP"
unzip -n "$ZIP" -d "$(pwd -P)"
python3 "$BASE/v0_3/source_model_bridge_v0_3.py" prompt-selftest
```

Expected: `V0.3 PROMPT PREFLIGHT: PASS`. The existing 32 v0.2 selftests,
44 fixture tests and 243 contract tests do **not** need to be repeated now.

## 2. Transfer exactly two new scripts from Mac to SOL

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
BASE=data/corpus_structure/semantic_support/expansion_preflight/v0_1/gate_cd_integration
rsync -avR \
  "./$BASE/v0_3/source_model_bridge_v0_3.py" \
  "./$BASE/v0_3/consolidate_gate_cd_evidence_v0_3.py" \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

The original v0.2 script and development traces remain in their existing paths.
No model weights, corpus, or contract JSONs need transferring again.

## 3. On SOL login node — prompt-only preflight

```bash
cd /scratch/spande96/VideoAvatar || exit 1
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
BASE=data/corpus_structure/semantic_support/expansion_preflight/v0_1/gate_cd_integration
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
"$PYTHON" "$BASE/v0_3/source_model_bridge_v0_3.py" prompt-selftest
```

Optionally render the new prompt **without GPU inference** (this creates only a
new prompt-preview file):

```bash
"$PYTHON" "$BASE/v0_3/source_model_bridge_v0_3.py" prompt-preview \
  --repo-root . \
  --theme courage_as_multifaceted_quality \
  --passage-id plato_laches_jowett_gutenberg_1584__p00082 \
  --require-pinned-tokenizer \
  --out "$BASE/v0_3/courage_p00082_prompt_preview_v03_001.json"
```

Inspect the `source_exact_quote_options` in the prompt preview, not their
philosophical correctness. Do not approve any of these excerpts in advance.

## 4. On SOL **allocated GPU node** — one new actual Qwen inference

Use an existing granted GPU allocation or request one via your normal Sol Slurm
procedure. Confirm `nvidia-smi` reports an allocated GPU before model loading.

```bash
cd /scratch/spande96/VideoAvatar || exit 1
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
BASE=data/corpus_structure/semantic_support/expansion_preflight/v0_1/gate_cd_integration
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
mkdir -p "$BASE/v0_3/development_runs"

"$PYTHON" "$BASE/v0_3/source_model_bridge_v0_3.py" model-run \
  --repo-root . \
  --theme courage_as_multifaceted_quality \
  --passage-id plato_laches_jowett_gutenberg_1584__p00082 \
  --max-new-tokens 1024 \
  --out "$BASE/v0_3/development_runs/courage_p00082_qwen_v03_001.json"
```

The output path is exclusive: repeated invocations will refuse to overwrite the
first trace. A fresh, distinct filename is required for any additional run.

**Success is not guaranteed.** A successful raw model response must independently
provide a pertinent, exact TARGET substring and pass deterministic validation.
An exact quotation alone is not enough if it does not materially support F1.

If the model prints `REJECTED_MODEL_OUTPUT`, read the stored rejection; do not
alter the output or relax the strict validator.

## 5. Consolidate selected Gate C/D evidence (no GPU)

Only after the fresh run creates its trace, run on **SOL**:

```bash
cd /scratch/spande96/VideoAvatar || exit 1
BASE=data/corpus_structure/semantic_support/expansion_preflight/v0_1/gate_cd_integration
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
mkdir -p "$BASE/v0_3/reports"
"$PYTHON" "$BASE/v0_3/consolidate_gate_cd_evidence_v0_3.py" \
  --repo-root . \
  --out "$BASE/v0_3/reports/gate_cd_evidence_v03_001.json"
```

The audit rechecks model, policy and contract IDs, prompt SHA, corpus context,
exact source matches, and deterministic classifications for the new trace. It
also checks the two earlier live baselines, the v0.2 **rejected** Qwen quotation,
and the explicitly **manual** repair fixture as separate evidence categories.

A positive result is `PASS_LIVE_POSITIVE_EVIDENCE_INTEGRATION`. If the raw model
continues to fail, expect `INCOMPLETE_LIVE_POSITIVE_EVIDENCE_INTEGRATION`, not
an automatic repair. The report still says `NOT_AUTHORIZED_OR_CERTIFIED` for
contract freezing.

## 6. Next freeze-readiness checks

Even with a positive run, do not freeze yet. Preserve v0.3 run/report hashes,
verify updated technical evidence independently on Mac and SOL, inspect the
source-grounded quotation's material relevance, then collect ONE owner
freeze-authorization covering eight **exact JSON hashes**. Eight separately
traceable machine-generated attestations may then be created. No repeat of
already signed facet/definition review.

**Limitations:** Development-only, one targeted passage; not held-out semantic
accuracy evaluation; derived Unicode character spans are not native corpus
sentence/span IDs. The prompt's unranked source excerpts are a model-generation
aid, not a demonstration of philosophical correctness.
