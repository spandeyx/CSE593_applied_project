# P1A Gate C/D v0.2 — Canonical evidence and model-output integration

**Status:** development-only, NOT a freeze, NOT a semantic accuracy evaluation. Immutable prior inputs: frozen v0.3 policy and four contracts, eight approved unfrozen v0.3 candidate JSONs, the v0.1 bridge, and the v0.5.2 runner/validator. This package adds **only one Python script** and this README under the new v0.2 directory.

## What this implements (without repeating earlier tests)

1. Loads the eight signed candidate JSONs through the existing v0.1 bridge and verifies the actual global-policy SHA-256, candidate manifest hashes, and unchanged historical legacy runner/validator source hashes.
2. Indexes real `theme_mapping_batches_v0.1.jsonl` data using the unchanged historical `build_source_index`. Requires source IDs and exact canonical target text. Never edits a batch.
3. Runs the actual legacy `fit_context_packet` at C0/C1/C2 and compares selected passage IDs **and token counts** with the historical validator's *independent* `exact_expected_packet_ids`. With `--require-pinned-tokenizer` it loads the actual Qwen tokenizer at the **pinned revision**, from the local cache. Failure to load tokenizer is a FAIL, not a fallback.
4. Derives verified evidence identifiers from existing **canonical passage IDs plus exact Unicode character offsets**, quoting directly from the original target text. Verifies the target text SHA-256. These are **new deterministic derived span IDs**, not pre-existing sentence-level span identifiers; the latter have not been supplied by the batch JSONL.
5. Defines a strict, complete JSON format for model-produced **context sufficiency, independent facet relations, exact evidence quotes and inquiry-framing challenge**. Parse is fail-closed: no markdown stripping, duplicate JSON keys, invalid statuses, ungrounded quotes, nonexistent occurrences, C0/C1/C2 errors, or fabricated facet IDs. `CHALLENGES` is allowed only with an explicit theme-level framing target and grounded quote; merely disputing one possible answer is not grounds for it. **The semantic truth of a model's asserted relationship is not mechanically proven by the quote being present.**
6. Deterministically turns validated model responses into the previously tested v0.1 bridge classifier. The model does **not** choose or inject the final six-way semantic label.
7. Optional actual Qwen text generation on an **allocated SOL CUDA GPU**, loading `Qwen/Qwen3-4B-Instruct-2507` at revision `abcc171021d4f320b2e7f47c6f0deca67ded870c` from local caches. Generates one target and automatically escalates C0→C1→C2 only when justified, stores verbatim raw model outputs, verification results, and rejection reasons in an explicit output file. No downloads without changing the script.

## Installation (Mac only; never unzip on SOL)

From the Mac VideoAvatar root, after downloading the ZIP to Downloads:

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/p1a_gate_c_d_source_model_bridge_v0_2_repo_install.zip"
test -f "$ZIP" || exit 1
unzip -l "$ZIP"           # ensure both paths are under expansion_preflight/v0_1/gate_cd_integration/v0_2/
unzip -n "$ZIP" -d "$(pwd -P)"
STAGE=data/corpus_structure/semantic_support/expansion_preflight/v0_1/gate_cd_integration/v0_2
python3 "$STAGE/source_model_bridge_v0_2.py" selftest
```

`selftest` has 32 explicit strict-output negative and positive cases and does **not** require the SOL corpus or a GPU. Your previous 44 integration fixtures and 243 frozen-contract synthetic checks are not repeated or replaced.

## Transfer only the new script to SOL

On Mac (the v0.1 bridge, all eight candidates and the actual corpus are already on SOL per the earlier successful smoke and cross-machine results):

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
STAGE=data/corpus_structure/semantic_support/expansion_preflight/v0_1/gate_cd_integration/v0_2
rsync -avR "./$STAGE/source_model_bridge_v0_2.py" \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

On SOL:

```bash
cd /scratch/spande96/VideoAvatar || exit 1
STAGE=data/corpus_structure/semantic_support/expansion_preflight/v0_1/gate_cd_integration/v0_2
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
"$PYTHON" "$STAGE/source_model_bridge_v0_2.py" selftest

# Actual canonical passage ID / exact-span / independent packet checks with pinned Qwen tokenizer:
"$PYTHON" "$STAGE/source_model_bridge_v0_2.py" source-smoke \
  --repo-root . --theme courage_as_multifaceted_quality --require-pinned-tokenizer
```

If the source smoke fails because the pinned Qwen tokenizer is not cached, **stop and report**. Do not silently substitute whitespace tokenization as proof of the 1600-token cap. To also test one of the seven two-facet contracts, pass `--theme nature_of_virtue` (same `Laches` source).

### Inspect exact model request (no GPU, never a real model judgment)

On SOL:

```bash
"$PYTHON" "$STAGE/source_model_bridge_v0_2.py" prompt-preview \
  --repo-root . --theme courage_as_multifaceted_quality \
  --require-pinned-tokenizer --out "$STAGE/courage_C0_prompt_preview.json"
```

This is explicitly `PROMPT_PREVIEW_ONLY` and should not be counted as a model-generated result. It prints the actual selected development passage ID on inspection of the output file. Any later run can use `--passage-id <EXACT_ID>`.

### Actual model integration — only on an allocated GPU compute node

The following is **not** appropriate for SOL login nodes. Use an allocation granted by your SOL configuration/department, then from the repository root run:

```bash
cd /scratch/spande96/VideoAvatar || exit 1
STAGE=data/corpus_structure/semantic_support/expansion_preflight/v0_1/gate_cd_integration/v0_2
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
mkdir -p "$STAGE/development_runs"
"$PYTHON" "$STAGE/source_model_bridge_v0_2.py" model-run \
  --repo-root . --theme courage_as_multifaceted_quality \
  --out "$STAGE/development_runs/courage_dev_qwen_run_001.json"
```

The actual model checkpoint and tokenizer must be cached, with a CUDA GPU. If the raw JSON is malformed, quote cannot be found, or evidence is inconsistent, the script **fails closed**, returns nonzero and retains the raw model trace for diagnosis. `PASS_MODEL_OUTPUT_VALIDATED` confirms structural and literal grounding only, **not** semantic correctness.

After that, repeat for a two-facet contract, e.g. `--theme nature_of_virtue --out .../virtue_dev_qwen_run_001.json`. These two cases are useful to confirm both consumer configurations.

Transfer only the resulting run JSONs to Mac if needed for inspection with `rsync -av`; do not resend the whole source corpus or ZIP.

### Strictly validate an externally supplied raw response (no GPU)

Use `replay-response --response-file <file> --level C0 --theme <slug> --passage-id <exact_id> --require-pinned-tokenizer`; it validates quotation/occurrence against the selected actual canonical target and runs deterministic aggregation. **The generator's identity cannot be authenticated from externally supplied text**, so replay is not proof of actual Qwen inference.

## Exact response format

A sufficient supported Courage response is a **shape example only**, not a valid quote for any particular actual passage:

```json
{
  "context_sufficiency": "SUFFICIENT",
  "context_reason_code": null,
  "theme_level_challenge": null,
  "facets": {
    "F1": {"relation": "SUPPORTED", "evidence": {"quote": "EXACT VERBATIM TARGET TEXT", "occurrence": 0}}
  },
  "related_only": false
}
```

For missing context use `"context_sufficiency":"CONTEXT_REQUIRED"`, an authorized reason code, `"facets":null`, `"theme_level_challenge":null` and `"related_only":false`. For a true theme-level challenge use `"theme_level_challenge":{"necessary_inquiry_framing":"...","evidence":{"quote":"...","occurrence":0}}` and `"facets":null`, never a facet-level `CHALLENGED` on `INQUIRY`.

Only the code computes `DIRECT_SUPPORT`, `QUALIFIED_SUPPORT`, `RELATED_ONLY`, `NO_SUPPORT`, `CHALLENGES`, `CONTEXT_REQUIRED` and verified source IDs, offsets, text hash and derived span ID.

## Completion standard / limitations

- **After source-smoke with pinned tokenizer:** real canonical source indexing, packet selection, token limits and derived exact-span references are tested on SOL. This is a source-system integration check, **not a model test**.
- **After actual `model-run` passes:** one or more real Qwen-generated facet outputs have been parsed, source-grounded and deterministically aggregated. Inspect records and verify representative real passages; no performance claims yet.
- **Not yet completed in this ZIP:** Mac–SOL execution of this new v0.2 integration path, held-out semantic evaluation, source-native sentence span IDs if the wider project requires them, or freeze authorization. Earlier 243 tests and cross-machine equivalence remain valid; we do not repeat those just to inflate test counts.
- All existing v0.3 policy and contract bytes, signatures, sources and frozen experiments are read-only inputs. New write operations occur only where `--out` is explicitly supplied.
