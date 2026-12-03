# VideoAvatar — S2 v1.0 ability-preservation continuation

Status: implementation and 50 synthetic candidate drafts; **not an approved training release**. This package does not reopen or access Archive A, modify any previous dataset/checkpoint, authorize training, or certify a recovered adapter. The original experiment's results stay frozen. Scope: a single, bounded supervised continuation study on the existing pinned Qwen3-4B-Instruct model, then its required matched behavioral evaluation. No new precision/strength sweep, architecture, DAPT or RAG changes.

## Rationale and predeclared design

The original proposal (sections 2, 3.1–3.3, 4) distinguishes DAPT, persona QLoRA-SFT and retrieval and asks whether DAPT adds value after adaptation and retrieval. We retain those arms and the shared B1–B5/NONE rubric. The earlier full adapter and the bounded BF16 scaling sweep did not qualify. We follow the ability-balancing principle of Liu et al., [SocraticLM, NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/9bae399d1f34b8650351c1bd3692aeae-Abstract-Conference.html), especially the separate problem-solving training ablation in Table 2. The original work used P-Tuning on a different model and much larger math-tutoring datasets; this is a hypothesis-driven QLoRA adaptation of that principle, not a reproduction or a guaranteed recovery. The specific count, rate and budget are proposed engineering choices, not literature-established optima.

Both new arms independently reload the exact full-strength Epoch 2 adapter (manifest SHA-256 `d8e508b9e55c15edbac1c0ff677014953ad8426ad351aed481dce445de6b22ae`). Fresh AdamW optimizer in each arm, same seed 20261130, fixed learning rate 1e-5, original rank 16, alpha 32, dropout .05, all seven projections, NF4 double quantization with BF16 compute, weight decay .01, clip norm 1.0. No original optimizer state was saved or resumed. Both arms train assistant-only including EOT, no packing or truncation. The original 153 persona dialogues remain represented in the shared parent; the persona continuation arm selects a token-matched subset of those already approved training records (not development). Recovery arm uses each dual-PASS preservation dialogue exactly once. Microbatch 1; up to four whole dialogues accumulated per update; match the number of optimizer updates, total supervised tokens within 1% and each update within 5%. Dialogue and context-token counts may differ; record them and the category mix. No repeated control record. Do not artificially lengthen exact-format answers or cut targets just to match budgets. One pass over cleared preservation records: 9–13 optimizer updates per arm; two disposable smoke updates per arm, discarded before actual training. No checkpoint search or NLL-based selection. BF16 full-strength inference as selected in prior experiment.

50 author-draft candidates, 86 assistant targets; 30 reasoning (five each deduction, compatibility, quantification, counterexamples, numerical reasoning, justified revision); 20 instruction tasks (10 direct, 10 multi-turn). Each is self-contained, no source claims or intentionally wrong assistant targets. The same existing persona system prompt is used for both arms; direct task instructions condition the behavior. New examples must receive independent semantic PASS and private PASS. HOLD/BLOCK never enter the runtime release. Minimum coverage: 36 total, at least 24 reasoning, 12 instruction, at least 3 per reasoning category and 5 each direct and retention. No automatic replacement, rewriting or training if a gate fails. Exact original user-turn/family overlap check is included; semantic independence is not proven by it, hence review and private screening remain necessary.

Evaluation: 4 arms (S0_matched, epoch-02, persona_control, ability_recovery), 25 existing development scenarios, 100 conversations / 232 assistant turns. Reuse 50 exact matched BF16 endpoint transcripts from the frozen sweep, generate only the 50 conversations for the two trained arms. Fresh blinded review of all 100; no prior scores, no private final benchmark. Same system prompt, tokenizer, greedy 384 new tokens and free-running generated history. Strict improvement of family-weighted primary over S0 and no >0.25 regression in B1–B5, NONE, instruction compliance or conversation consistency; comparative serious-error audit mandatory. Among eligible trained arms highest primary, exact tie favors persona-only control. Claim recovery-specific benefit only if recovery strictly improves over control and all comparative guardrails/audit pass. Dev selection is not deployment authorization. If either qualifies, freeze it and arrange a fresh separately prepared development-only confirmation before S2/S3/S4 lock. If neither qualifies, retain S0 for product and preserve the experimental arms/results; no further hyperparameter search authorized by this package. The final private benchmark stays reserved for locked system evaluation. A fresh confirmation set is deliberately not generated here; its independent preparation and confirmation execution remain a separate gate. Apply any eventual winning recipe consistently to S4 and matched no-DAPT control if feasible; do not reuse instruction-initialized adapter weights on a different base.

## 1. Mac: extract and verify

```bash
PROJECT="$HOME/PycharmProjects/VideoAvatar"
ORIG="$PROJECT/experiments/s2/v1_0/s2_v1_intermediate_execution_v1_0"
REC="$PROJECT/experiments/s2/recovery_v1_0/s2_v1_adapter_recovery_v1_0"
PRIOR="$PROJECT/results/s2/recovery_v1_0"
AP="$PROJECT/experiments/s2/ability_preservation_v1_0/s2_v1_ability_preservation_v1_0"
RESULTS="$PROJECT/results/s2/ability_preservation_v1_0"
mkdir -p "$PROJECT/experiments/s2/ability_preservation_v1_0" "$RESULTS"
test ! -e "$AP" && unzip -n "$HOME/Downloads/s2_v1_ability_preservation_v1_0.zip" -d "$PROJECT/experiments/s2/ability_preservation_v1_0/"
(cd "$AP" && shasum -a 256 -c SHA256SUMS.txt)
(cd "$AP" && ORIGINAL_EXP="$ORIG" python3 test_local.py)
```

If the sweep is not already closed, review and approve its previously supplied audit (this command prompts for the owner's explicit decision; do not run it a second time over a completed directory):

```bash
python3 "$REC/runtime/recovery_score.py" select \
  --original "$ORIG" --run "$PRIOR/sweep_v1_0" \
  --score-dir "$PRIOR/sweep_frozen" \
  --audit "$PRIOR/s2_v1_sweep_audit_v1_0/sweep_audit_completed.json" \
  --out "$PRIOR/sweep_final"
```

Expected: `NO_QUALIFYING_ADAPTER`, `BF16_000`. The release gate requires the exact finalized sweep result, matching audit hash and approval record. The earlier intermediate experiment's audit is a separate historical closure if still pending; do not overwrite it.

## 2. Two isolated review packets (can be reviewed in parallel)

**Semantic**: start a fresh Temporary Chat and upload only `$AP/review/ability_semantic_review_50.zip`. Prompt:

> Extract the attached S2 ability-preservation semantic review package. Read SEMANTIC_REVIEW_INSTRUCTIONS.md and matched_no_rag_prompt.txt in full. Independently examine all 50 exact records (86 assistant targets) for valid deduction, complete reasoning, correct calculations, precise instruction following, and actual multi-turn consistency. Return ability_semantic_review_50.jsonl and ability_semantic_reviewer_provenance.md using the exact required schema and hashes. Do not rewrite any candidate, consult evaluations or grant training authorization.

**Private**: use the existing private evaluator conversation with frozen Archive A and its frozen screening procedure. Upload only `$AP/review/ability_private_screen_50.zip`. Prompt:

> Extract the attached S2 v1.0 ability-preservation private screening package. Read SCREENING_INSTRUCTIONS.md in full. Apply our frozen private screening procedure to all 50 exact complete records. Return ability_private_screen_50_results.jsonl with only exact candidate_id and status PASS, HOLD or BLOCK; verify complete coverage and report aggregate counts separately. Do not reveal private questions, answers, match reasons or identifiers, modify any candidate or grant training authorization.

Do not upload either packet to the wrong role. Private screening package contains no private benchmark itself. Use only the disposition-only return on the coordinator side. The private file is ID/status only; owner must verify that it refers to these exact submitted candidate bytes. The release code validates the full semantic hash-bound return and exact intersection, not the substance of private decisions. Do not use fabricated test fixtures as results.

## 3. Mac: collect returned reviews and approve exact release

Save the three returned files into `$RESULTS/review_return/` with the following exact filenames. Downloads may add a suffix; check Finder/`ls` first. Copy rather than overwrite.

```bash
REVIEW="$RESULTS/review_return"
mkdir -p "$REVIEW"
cp -n "$HOME/Downloads/ability_semantic_review_50.jsonl" "$REVIEW/"
cp -n "$HOME/Downloads/ability_semantic_reviewer_provenance.md" "$REVIEW/"
cp -n "$HOME/Downloads/ability_private_screen_50_results.jsonl" "$REVIEW/"
wc -l "$REVIEW/ability_semantic_review_50.jsonl" "$REVIEW/ability_private_screen_50_results.jsonl"
```

Both JSONL counts must be 50. Verify the reviewer and private-screen provenance before approving; inspect any HOLD/BLOCK. Run:

```bash
python3 "$AP/prepare_release.py" \
  --original "$ORIG" \
  --semantic "$REVIEW/ability_semantic_review_50.jsonl" \
  --provenance "$REVIEW/ability_semantic_reviewer_provenance.md" \
  --private "$REVIEW/ability_private_screen_50_results.jsonl" \
  --sweep-final "$PRIOR/sweep_final" \
  --out "$RESULTS/release_v1_0"
```

The script displays exact input/selected hashes, disposition/category counts, and the proposed training config. If acceptable and the private results are from the exact packet, type `APPROVE ABILITY RELEASE`. Expected `OWNER_APPROVED_ABILITY_RELEASE`. No auto-approval. It refuses incomplete clearance/coverage or tampering. If coverage fails, send the returned reviews and stop; do not replace candidates or lower gates. Any revision is a new version requiring new screening.

## 4. Mac: transfer only runtime and approved release

```bash
REMOTE=spande96@sol.asu.edu
DEST=/scratch/spande96/VideoAvatar/s2_v1_ability_preservation_v1_0
ssh "$REMOTE" "mkdir '$DEST'" && \
scp "$AP"/runtime/*.py "$AP/runtime/ability_spec.json" "$REMOTE:$DEST/" && \
scp -r "$RESULTS/release_v1_0" "$REMOTE:$DEST/" && \
ssh "$REMOTE" "cd '$DEST' && sha256sum -c -" < "$AP/runtime/SHA256SUMS.txt" && \
(cd "$RESULTS/release_v1_0" && shasum -a 256 manifest.json selected_candidates.jsonl decision_ledger.jsonl) | \
ssh "$REMOTE" "cd '$DEST/release_v1_0' && sha256sum -c -"
```

No ZIPs, raw review files, private benchmark, new model download, or duplicate original dataset/adapter transferred. `decision_ledger.jsonl` contains only IDs, hashes and dispositions (no held/blocked candidate text or private reasons). Do not overwrite an existing SOL run; choose a separate version if the destination exists.

## 5. SOL: actual tokenizer preflight (no GPU required)

```bash
cd /scratch/spande96/VideoAvatar/s2_v1_ability_preservation_v1_0
ORIG=/scratch/spande96/VideoAvatar/s2_v1_intermediate_execution_v1_0
PYTHON=/scratch/spande96/s2-qlora-v01/bin/python
CACHE=/scratch/spande96/p1a_qwen_hf_cache/hub
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
"$PYTHON" ability_train.py preflight \
  --original-runtime "$ORIG" --train-dir "$ORIG/runs/train_v1_0" \
  --cache-dir "$CACHE" --release release_v1_0 --output runs/preflight_v1_0
cat runs/preflight_v1_0/result.json
cat runs/preflight_v1_0/training_plan.json
```

Expected `ABILITY_TOKENIZER_PREFLIGHT_PASS`, real token counts and 9–13 updates per arm. The entire plan is hash-bound and reproduced before every later stage. Check supervised-token budgets and composition. If matching or tokenizer validation fails, stop and inspect; do not silently change data/thresholds. Send the preflight output before proceeding if anything differs.

## 6. SOL: GPU smoke then bounded continuation

```bash
salloc -p htc -q public -N 1 -n 1 -c 4 --mem=32G -G a100:1 -t 02:00:00
srun --cpu-bind=none --pty bash
```

Inside the compute shell set the same environment and variables as Step 5 (shell variables are not necessarily inherited). Verify `nvidia-smi`. Then:

```bash
cd /scratch/spande96/VideoAvatar/s2_v1_ability_preservation_v1_0
ORIG=/scratch/spande96/VideoAvatar/s2_v1_intermediate_execution_v1_0
PYTHON=/scratch/spande96/s2-qlora-v01/bin/python
CACHE=/scratch/spande96/p1a_qwen_hf_cache/hub
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
"$PYTHON" ability_train.py smoke \
  --original-runtime "$ORIG" --train-dir "$ORIG/runs/train_v1_0" \
  --cache-dir "$CACHE" --release release_v1_0 \
  --preflight-dir runs/preflight_v1_0 --output runs/smoke_v1_0
cat runs/smoke_v1_0/result.json
```

Expected `ABILITY_SMOKE_PASS`, 2 steps per arm, 33,030,144 trainable adapter parameters per arm, finite losses, exact parent tensor reload and actual updates. Smoke adapters are disposable. Only if smoke passes:

```bash
"$PYTHON" ability_train.py train \
  --original-runtime "$ORIG" --train-dir "$ORIG/runs/train_v1_0" \
  --cache-dir "$CACHE" --release release_v1_0 \
  --preflight-dir runs/preflight_v1_0 --smoke-dir runs/smoke_v1_0 \
  --output runs/train_v1_0
cat runs/train_v1_0/result.json
```

Expected `ABILITY_TRAIN_COMPLETE`. Both arms independently reload the original parent, never the smoke adapters or each other. Both final adapters stored under `runs/train_v1_0/{persona_control,ability_recovery}`. Final NLL is diagnostic only. On failure preserve partial logs and use a new output path only after diagnosing; no resume from an unverified partial update.

## 7. SOL: required post-training development comparison (not a new sweep)

```bash
"$PYTHON" ability_eval.py \
  --original-runtime "$ORIG" --train-dir "$ORIG/runs/train_v1_0" \
  --cache-dir "$CACHE" --release release_v1_0 \
  --preflight-dir runs/preflight_v1_0 --continuation-dir runs/train_v1_0 \
  --sweep-run /scratch/spande96/VideoAvatar/s2_v1_adapter_recovery_v1_0/runs/sweep_v1_0 \
  --output runs/development_v1_0
cat runs/development_v1_0/result.json
```

Expected `ABILITY_GENERATED_NOT_SCORED`, 100 conversations / 232 turns. The script verifies exact original sweep lineage and files, GPU model/software versions, BF16 parent probe and fresh adapter activation. It reuses the two original endpoint transcript arms exactly, not earlier grades. New generations only for two continuation arms. No private final benchmark. Release GPU allocation after completion.

## 8. Mac: download evaluation and training diagnostics

```bash
REMOTE=spande96@sol.asu.edu
DEST=/scratch/spande96/VideoAvatar/s2_v1_ability_preservation_v1_0
test ! -e "$RESULTS/development_v1_0" && scp -r "$REMOTE:$DEST/runs/development_v1_0" "$RESULTS/"
mkdir -p "$RESULTS/training_diagnostics"
scp "$REMOTE:$DEST/runs/train_v1_0/result.json" "$RESULTS/training_diagnostics/train_result.json"
scp "$REMOTE:$DEST/runs/train_v1_0/metrics.jsonl" "$RESULTS/training_diagnostics/train_metrics.jsonl"
scp "$REMOTE:$DEST/runs/train_v1_0/run_metadata.json" "$RESULTS/training_diagnostics/train_metadata.json"
scp "$REMOTE:$DEST/runs/preflight_v1_0/training_plan.json" "$RESULTS/training_diagnostics/training_plan.json"
RUN="$RESULTS/development_v1_0"
python3 "$AP/runtime/ability_score.py" packet --original "$ORIG" --run "$RUN" --out "$RESULTS/ability_development_review.zip"
unzip -l "$RESULTS/ability_development_review.zip"
```

Keep raw transcripts and arm mapping unopened by the reviewer. Upload only `ability_development_review.zip` to fresh Temporary Chat. Prompt:

> Read REVIEWER_INSTRUCTIONS.md in full. Conduct the blinded behavioral assessment of all 100 conversations (25 scenarios, 232 assistant responses) against frozen development_keys.jsonl. Evaluate actual generated history, exact instruction constraints, logical validity and meaningful Socratic behavior. Evaluate all capped responses as observed. Use the prescribed schema, exact IDs and canonical transcript hashes. Return ability_development_blind_scores.jsonl and ability_reviewer_provenance.md. Do not consult earlier scores, infer identities, select an arm or access the private benchmark.

## 9. Freeze then unblind and audit

```bash
REVIEW="$RESULTS/development_review_return"
mkdir -p "$REVIEW"
cp -n "$HOME/Downloads/ability_development_blind_scores.jsonl" "$REVIEW/"
cp -n "$HOME/Downloads/ability_reviewer_provenance.md" "$REVIEW/"
python3 "$AP/runtime/ability_score.py" freeze --original "$ORIG" --run "$RUN" \
  --scores "$REVIEW/ability_development_blind_scores.jsonl" \
  --provenance "$REVIEW/ability_reviewer_provenance.md" --out "$RESULTS/development_frozen" && \
python3 "$AP/runtime/ability_score.py" select --original "$ORIG" --run "$RUN" \
  --score-dir "$RESULTS/development_frozen" --out "$RESULTS/development_pending"
```

Expected `ABILITY_BLINDED_SCORES_FROZEN`, then `PENDING_SERIOUS_ERROR_AUDIT`. If freeze fails, do not unblind; preserve existing dirs and fix inputs. Prepare diagnostic archive after successful freeze:

```bash
cd "$RESULTS"
test ! -e ability_development_diagnostics.zip && zip -r ability_development_diagnostics.zip \
  development_v1_0 development_frozen development_pending training_diagnostics
unzip -t ability_development_diagnostics.zip
```

Upload that archive to the coordinating chat for error adjudication. Audit template covers every frozen flag and five paired comparisons. Audit must be completed and separately approved. Then (after reviewing actual completed audit, never use placeholder):

```bash
python3 "$AP/runtime/ability_score.py" select --original "$ORIG" --run "$RUN" \
  --score-dir "$RESULTS/development_frozen" \
  --audit "$RESULTS/ability_audit_completed.json" --out "$RESULTS/development_final"
```

The script prompts `APPROVE ABILITY AUDIT`. Expected `ABILITY_CANDIDATE_SELECTED_ON_DEVELOPMENT` or `NO_QUALIFYING_ADAPTER`. The package does not fabricate an audit or claim successful recovery. If a candidate passes, fresh independently prepared development confirmation is required before model lock. If none passes, respect stopping rule, preserve all negative results, proceed with original proposal's S1–S4 comparison using explicitly identified experimental configurations and best validated grounded product system. Do not tune on private final benchmark.

## Validation scope

Local tests use the actual original frozen code/data integrity controls, synthetic review/closure fixtures (temporary only), mock tokenizer, length-proxy schedule and synthetic generation/score fixtures. An optional CPU PyTorch test verifies weighted gradient accumulation. No actual Qwen tokenizer, PEFT/BitsAndBytes or GPU training was available locally. The exact token schedule and model-loading/trainability behavior must pass on SOL; no actual training results are claimed. Single AI semantic review is not independent human adjudication. The new sample is small; shared parent, one seed and differing dialogue/context token counts limit causal claims. The current development set is reused and model selection is not final evaluation. Original owner review and private benchmark remain separate.
