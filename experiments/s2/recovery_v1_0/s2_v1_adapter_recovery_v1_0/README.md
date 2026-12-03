# VideoAvatar — S2 v1.0 adapter recovery

This is a new, bounded **inference-only development experiment**, not a new training release. Preserve the original negative results, frozen dataset, final benchmark, and original S0–S4 proposal. It uses the exact existing Epoch 2 adapter and original 25 development scenarios (58 turns). No new model downloads, training data, or optimizer updates. The original experiment's final serious-error audit should be approved separately using its existing package; this recovery package does not approve it.

## Plan and selection rules

Read `runtime/recovery_spec.json` before launching. The plan is fixed in that file, and the code records its digest. Owner launching the commands after review authorizes this diagnostic plan; it does not authorize deployment or final benchmark access.

1. GPU preflight: verify original runtime and frozen data hashes using the unchanged original trainer verifier, exact historical result/metadata/metric/checkpoint lineage, actual PEFT layers and tensor names, standard LoRA scaling, finite probes, zero-strength wrapper versus plain base (maximum absolute logit difference <= 0.02), nonzero full-adapter delta, and exact reproduction of the first two original BF16 cases at both endpoints (text, token counts, prompt digests, limit flags). Preflight must pass. No weights are changed on disk.
2. Precision: regenerate four arms BF16_000, BF16_100, NF4_000, NF4_100 (100 conversations, 232 turns). Identical prompt, greedy decoding, 384 new token cap, free-running history. NF4 uses 4-bit NF4 double quantization with BF16 compute, but is not identical to training mode (e.g. k-bit training preparation may cast some nonquantized parameters). This compares inference configurations, not a pure quantization mechanism experiment. Recheck representative BF16 reproduction. Fresh blinded scoring for all four arms. NF4 selected only if baseline preserves BF16 (primary and guardrails within 0.25), full NF4 strictly improves over both baselines and BF16 full on primary, meets guardrails relative to both baselines, and comparative audit clears material regressions for NF4. Otherwise BF16. This conservative rule could miss a beneficial scaled NF4 adapter if full NF4 fails; no second sweep.
3. Strength sweep: selected precision at 0, 0.25, 0.50, 0.75, 1.00. Reuse exact previously generated zero/full endpoint transcripts, generate only intermediate strengths (75 new conversations, 174 turns), and re-randomize/re-score all five arms. If NF4 chosen, also reuse BF16 zero as global reference (six arms). Review totals 125/290 or 150/348. The reviewer must not consult earlier scores. Endpoints are reused outputs, not independent generation replicates. All original scores remain frozen.
4. Qualification: family-weighted primary strictly better than matched zero and BF16 zero (if different), every B1–B5, NONE, instruction compliance and consistency no more than 0.25 below each baseline; no audited material logic/source/safety regression. Highest primary wins, exact tie lower nonzero strength. NLL is not used since no new scaled NLL is measured. If none qualifies retain BF16 S0. Any candidate is provisional development selection only: fresh separately screened development confirmation before locking it for final comparison. No repeated sweep or final-test tuning.

The original source code already includes NONE in its guardrail list; earlier audit suggested otherwise. This new selector explicitly retains it and tests it. No old code edited. The score validator and family aggregation are imported from the original verified scoring implementation. The recovery scope does not include new SFT, S3/S4 implementation or new benchmark construction.

## 1. Mac — extract directly into project

```bash
PROJECT="$HOME/PycharmProjects/VideoAvatar"
ORIG="$PROJECT/experiments/s2/v1_0/s2_v1_intermediate_execution_v1_0"
REC="$PROJECT/experiments/s2/recovery_v1_0/s2_v1_adapter_recovery_v1_0"
mkdir -p "$PROJECT/experiments/s2/recovery_v1_0"
test ! -e "$REC" && unzip -n "$HOME/Downloads/s2_v1_adapter_recovery_v1_0.zip" -d "$PROJECT/experiments/s2/recovery_v1_0/"
cd "$REC" && shasum -a 256 -c SHA256SUMS.txt
ORIGINAL_EXP="$ORIG" python3 test_local.py
```

Seven local tests use synthetic inference/score fixtures and actual original development keys; they do not exercise CUDA, actual PEFT loading or real NF4 generation. No private final benchmark files included.

## 2. Mac — transfer only runtime files

```bash
REMOTE=spande96@sol.asu.edu
DEST=/scratch/spande96/VideoAvatar/s2_v1_adapter_recovery_v1_0
ssh "$REMOTE" "mkdir '$DEST'" && \
scp "$REC"/runtime/*.py "$REC"/runtime/recovery_spec.json "$REMOTE:$DEST/" && \
ssh "$REMOTE" "cd '$DEST' && sha256sum -c -" < "$REC/runtime/SHA256SUMS.txt"
```

No zip, scoring keys, duplicate datasets or adapter weights transferred. Destination must not exist. If it already exists, inspect/check hashes; do not overwrite. Original runtime must remain at the path below.

## 3. SOL — GPU preflight and precision run

```bash
ssh spande96@sol.asu.edu
salloc -p htc -q public -N 1 -n 1 -c 4 --mem=32G -G a100:1 -t 02:00:00
srun --cpu-bind=none --pty bash
```

In allocated shell:

```bash
cd /scratch/spande96/VideoAvatar/s2_v1_adapter_recovery_v1_0
ORIG=/scratch/spande96/VideoAvatar/s2_v1_intermediate_execution_v1_0
PYTHON=/scratch/spande96/s2-qlora-v01/bin/python
CACHE=/scratch/spande96/p1a_qwen_hf_cache/hub
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
nvidia-smi
"$PYTHON" recovery_inference.py preflight \
 --original-runtime "$ORIG" --train-dir "$ORIG/runs/train_v1_0" \
 --historical-run "$ORIG/runs/development_v1_0" --cache-dir "$CACHE" \
 --output runs/preflight_v1_0
cat runs/preflight_v1_0/result.json
```

Require `RECOVERY_GPU_PREFLIGHT_PASS`. Send result before proceeding if anything differs. Strict reproduction can fail across CUDA/kernel/hardware environments; do not loosen it on the fly. Diagnose and version any necessary changes. Preflight and precision require the original GPU type and Torch/Transformers/PEFT versions. No resume implemented; preserve partial runs and use a new output path only after diagnosing failures.

```bash
"$PYTHON" recovery_inference.py precision \
 --original-runtime "$ORIG" --train-dir "$ORIG/runs/train_v1_0" \
 --historical-run "$ORIG/runs/development_v1_0" --cache-dir "$CACHE" \
 --preflight-dir runs/preflight_v1_0 --output runs/precision_v1_0
cat runs/precision_v1_0/result.json
```

Expected `RECOVERY_GENERATED_NOT_SCORED`, 100 conversations, 232 turns. Release GPU after generation (exit allocated shell then exit allocation). Keep all results. Scoring is CPU-only.

## 4. Mac — collect and blind-score precision

In a new Mac terminal, set PROJECT, ORIG, REC as in Step 1. Results live under the project results tree, not Downloads.

```bash
RESULTS="$PROJECT/results/s2/recovery_v1_0"
mkdir -p "$RESULTS"
test ! -e "$RESULTS/precision_v1_0" && scp -r spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/s2_v1_adapter_recovery_v1_0/runs/precision_v1_0 "$RESULTS/"
RUN="$RESULTS/precision_v1_0"
python3 "$REC/runtime/recovery_score.py" packet --original "$ORIG" --run "$RUN" --out "$RESULTS/precision_review.zip"
```

Upload only `precision_review.zip` to a fresh semantic reviewer chat. Ask it to extract, read REVIEWER_INSTRUCTIONS.md in full, score all 100 conversations/232 turns and return `development_blind_scores.jsonl` and `reviewer_provenance.md`. Never share raw transcripts or mapping with that reviewer. Download returned files into Downloads then copy to uniquely named result locations (adjust actual filenames; avoid overwrite):

```bash
mkdir -p "$RESULTS/precision_review_return"
cp -n "$HOME/Downloads/development_blind_scores.jsonl" "$RESULTS/precision_review_return/"
cp -n "$HOME/Downloads/reviewer_provenance.md" "$RESULTS/precision_review_return/"
python3 "$REC/runtime/recovery_score.py" freeze --original "$ORIG" --run "$RUN" \
 --scores "$RESULTS/precision_review_return/development_blind_scores.jsonl" \
 --provenance "$RESULTS/precision_review_return/reviewer_provenance.md" --out "$RESULTS/precision_frozen"
python3 "$REC/runtime/recovery_score.py" select --original "$ORIG" --run "$RUN" \
 --score-dir "$RESULTS/precision_frozen" --out "$RESULTS/precision_pending"
```

Expected `PENDING_SERIOUS_ERROR_AUDIT`. Only now share the result, raw transcripts, mapping, frozen scores/provenance, paired scores, keys, and audit template with the coordinating conversation (not reviewer). It must inspect each flag and compare all candidate/baseline outputs for material regressions, including unflagged errors. Fill the template without changing hashes/status: each flag disposition SUPPORTED/BORDERLINE/NOT_SUPPORTED plus rationale; each comparison material_regression true/false plus rationale. Save `precision_audit_completed.json` in RESULTS. Do not infer approval from AI review. After reading the completed audit, explicitly approve at the terminal:

```bash
python3 "$REC/runtime/recovery_score.py" select --original "$ORIG" --run "$RUN" \
 --score-dir "$RESULTS/precision_frozen" --audit "$RESULTS/precision_audit_completed.json" \
 --out "$RESULTS/precision_final"
```

Type `APPROVE RECOVERY AUDIT` only if you accept the audit. Expected `PRECISION_SELECTED_FOR_SWEEP`. Send selection.json to coordinator before sweep. The approval prompt binds the completed audit to score/result digests; no cryptographic signature or independent human rating is implied.

## 5. SOL — bounded sweep after precision decision

Mac:

```bash
scp "$RESULTS/precision_final/selection.json" spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/s2_v1_adapter_recovery_v1_0/precision_selection.json
```

Use a fresh GPU allocation as in Step 3, then reinitialize the same variables and run:

```bash
"$PYTHON" recovery_inference.py sweep \
 --original-runtime "$ORIG" --train-dir "$ORIG/runs/train_v1_0" \
 --historical-run "$ORIG/runs/development_v1_0" --cache-dir "$CACHE" \
 --preflight-dir runs/preflight_v1_0 --precision-run runs/precision_v1_0 \
 --precision-selection precision_selection.json --output runs/sweep_v1_0
cat runs/sweep_v1_0/result.json
```

Repeat Step 4 using `sweep_v1_0` and `sweep_` directory/file prefixes. The generated packet contains the exact count for that stage (125/290 or 150/348). Same frozen rubric. Fresh audit; never edit earlier grades. Final status either `RECOVERY_CANDIDATE_SELECTED_ON_DEVELOPMENT` (confirmation required) or `NO_QUALIFYING_ADAPTER` (then bounded ability-preservation training is the proposed next step). Do not run the private final benchmark or call this deployment-ready.

## Limitations

This is an exploratory development diagnostic on previously seen cases, not independent evidence of generalization. The same single AI reviewer methodology can be biased. Numeric thresholds are practical guardrails, not equivalence tests. The original model/cache weights are referenced by pinned snapshot path and original lineage; no full base-weight rehash is performed. Original checkpoints are checked before and after each run. Local tests do not validate hardware-dependent scaling or quantization; the SOL preflight is mandatory. Exact reproduction checks may require investigation. No automatic resume. No new training or final benchmark exposure.
