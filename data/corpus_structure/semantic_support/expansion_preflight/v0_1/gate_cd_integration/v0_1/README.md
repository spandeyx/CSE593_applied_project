# P1A Gate C/D controlled integration — v0.1

## Purpose

A small, **non-destructive integration bridge** reusing the *actual* historical v0.5.2 runner and validator's packet functions and loading the eight v0.3 strict **candidate** JSONs. It neither changes old code nor freezes new contracts. The bridge's decisions are **scripted fixture inputs**, not LLM labels.

### Install safely on Mac (from project root)

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/p1a_gate_c_d_bridge_v0_1_repo_install.zip"
BASE=data/corpus_structure/semantic_support/expansion_preflight/v0_1
BRIDGE="$BASE/gate_cd_integration/v0_1/gate_cd_bridge_v0_1.py"
test -f "$ZIP" && test -d data/corpus_structure/semantic_support/contracts/v0_3/policy || exit 1
unzip -l "$ZIP"   # all entries must begin with data/corpus_structure/semantic_support/expansion_preflight/v0_1/gate_cd_integration/v0_1/
unzip -n "$ZIP" -d "$(pwd -P)"
python3 "$BRIDGE" --repo-root .
python3 "$BRIDGE" --repo-root . --real-corpus-smoke
```

The first command checks eight installed v0.3 candidate hashes, frozen policy SHA-256, Courage F1, both **unchanged** v0.5.2 source hashes, and the deterministic fixture path through the actual legacy code.

The second uses the actual repository's `theme_mapping_batches_v0.1.jsonl` corpus passage records, confirms source text and context packet equality with the independent validator, but uses a **fixture tokenizer**. It **does not** verify pinned Qwen token counts.

### Optional exact tokenizer test on SOL (only if pinned tokenizer is locally cached)

Transfer only this bridge script to SOL after Mac tests pass; do not transfer an archive and do not overwrite frozen artifacts. On SOL from `/scratch/spande96/VideoAvatar`, run:

```bash
BRIDGE=data/corpus_structure/semantic_support/expansion_preflight/v0_1/gate_cd_integration/v0_1/gate_cd_bridge_v0_1.py
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
"$PYTHON" "$BRIDGE" --repo-root . --real-corpus-smoke --require-pinned-tokenizer
```

This loads only the **pinned Qwen tokenizer** from the locally cached revision (no inference, no model weights). If it is not cached, the command correctly reports an unmet prerequisite; do not call the token-cap gate PASS.

### Where this leaves the work

- Seven two-facet candidate structures + one-facet Courage are exercised through a generic contract bridge rather than old schema-specific logic.
- C0/C1/C2 progression and evidence-span rejection are tested with **controlled decisions**.
- **Still needed:** real v0.5.3 facet-decision inference producing exact source-span annotations, integration with canonical sentence span IDs if required, and independent Mac/SOL checks of that pipeline. These are distinct from later accuracy evaluation.

Read `GATE_C_D_FINDINGS_v0_1.md` for exact inspected source behavior, code limitations and remaining dependencies.
