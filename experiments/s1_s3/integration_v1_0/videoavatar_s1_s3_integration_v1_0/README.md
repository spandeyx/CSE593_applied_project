# VideoAvatar S1/S3 integration v1.0

## Purpose and scope

One shared implementation of the six approved changes. The existing S1 v0.3.2 files, source-aware BM25 scorer, 3,566-passage corpus/index, original S2 and DAPT checkpoints, all old scores and private final benchmark remain untouched. This package requires the existing SOL project; it does not duplicate the corpus, model or adapter weights. No training, embedding download, reranking experiment or new retrieval index is needed.

S1 uses the pinned Qwen3-4B-Instruct-2507 snapshot in BF16 without an adapter. S3 uses the identical snapshot and the trained ability-recovery LoRA adapter at its original full strength. The adapter failed standalone S2 qualification; S3 is an experimental arm, NOT a deployment certification. Both use identical shared prompts, retrieval and response policy. The original S1/S3 comparison is controlled for the adapter; comparing either grounded pipeline with older S0/S2 results reflects retrieval plus the associated prompt and validation changes, not retrieval alone.

## Six changes implemented

1. Normalize individual markers, comma/semicolon lists and unambiguous inclusive E-marker ranges such as `[E2–E3]`; require every referenced ID in range. Preserve original answer and exact edits; reject malformed/out-of-range references. Do not edit text inside quotation marks. No invented source IDs.
2. Shared natural paraphrase policy. Direct quotations are discouraged in generated prose; recognized quotation spans must match a cited canonical excerpt exactly. Separate source excerpts, generated answer and speech text. Do not confuse source identity with claim entailment.
3. Retain 384-token output ceiling. Log response length and treat the former `EXCESSIVE_RESPONSE_LENGTH` flag as diagnostic only. Generation-limit hits are still treated as potential truncation, not accepted merely because long. Keep other applicable conservative risk flags.
4. Preserve old speaker/question-to-assertion risk checks; add a local explicit-speaker mismatch heuristic. Prompt explicitly distinguishes question, answer, objection, agreement, proposal and interpretation. Unverified speaker metadata must remain unverified. These are heuristics, not a semantic judge.
5. Reuse the old retriever's existing neighbor list. Preserve 20-candidate / 4-primary ranking exactly. Prioritize verified immediate replies to a question, then explicit neighboring turns. Promote up to four adjacent excerpts, with total supplemental text no greater than 1,000 characters. Verify complete indexed passage hashes, excerpt offsets, exact text, speaker metadata, same source and adjacency before making them citable; E5 etc are turn-local. If input would overflow, remove low-priority supplemental excerpts before generation. Use the same evidence on both attempts. No change to index.
6. At most one corrective retry (two generations total). Retain a mechanically valid partial answer with an explicit limited-evidence caveat when a full comparison cannot be supported. If no acceptable attempt exists, show a deterministic evidence-only fallback, separate from citations for a generated answer. If a requested source is missing and a valid partial response exists, skip pointless retry. Direct self-contained inquiry may answer without citations when it makes no apparent source-based claim. For ambiguous source references ask for clarification rather than guess.

## Output contracts

- `GROUNDED_CANDIDATE`: passes mechanical citation and risk checks, still requires semantic review.
- `INQUIRY_CANDIDATE`: self-contained answer without source claims detected; still requires review.
- `PARTIAL_GROUNDED`: qualified partial answer, **not** a fully grounded answer.
- `EVIDENCE_ONLY_FALLBACK`: no accepted generated answer; verified retrieved excerpts may be displayed independently, but are not claim citations.

Each turn logs exact user input, selected primary evidence, supplementary candidates, actual supplied evidence, citations with provenance, raw attempts, normalization edits, status, input/output tokens, latency, prompt hashes and history truncation. `speech_text` removes turn-local citation markers while preserving limitations. Original citations are in `answer_text` and the separate `citations` list. Previous answer text is retained in history without stale evidence numbers. No private benchmark or previous private reference content is used.

## 1. Mac: extract and verify

Download the ZIP to Downloads, then:

```bash
PROJECT="$HOME/PycharmProjects/VideoAvatar"
PARENT="$PROJECT/experiments/s1_s3/integration_v1_0"
INT="$PARENT/videoavatar_s1_s3_integration_v1_0"
mkdir -p "$PARENT"
test ! -e "$INT" && unzip -n "$HOME/Downloads/videoavatar_s1_s3_integration_v1_0.zip" -d "$PARENT/"
cd "$INT" && shasum -a 256 -c SHA256SUMS.txt
python3 tests/test_integration.py
```

21 tests passed in the build environment with `LEGACY_REPO` pointing to archived S1 source files. Two tests that import the original retriever/risk screen are optional and may skip on Mac if that source tree is unavailable. To exercise those tests when the existing repository includes the legacy files:

```bash
LEGACY_REPO="$PROJECT" python3 tests/test_integration.py
```

The local tests exercise fixture source data and mock generations; they do not establish actual model behavior.

## 2. Mac: transfer only runtime files

```bash
REMOTE=spande96@sol.asu.edu
DEST=/scratch/spande96/VideoAvatar/videoavatar_s1_s3_integration_v1_0
ssh "$REMOTE" "mkdir '$DEST'" && \
scp "$INT"/runtime/*.py "$INT"/runtime/*.json "$REMOTE:$DEST/" && \
ssh "$REMOTE" "cd '$DEST' && sha256sum -c -" < "$INT/runtime/SHA256SUMS.txt"
```

Five runtime files only. If Duo interrupts the transfer, resume the remaining copy/checksum commands; don't delete or overwrite an existing run. If the destination already exists, inspect and verify it instead of blindly repeating the initial mkdir. Do not transfer the private benchmark or copies of model weights. Original files are read from their existing repository paths.

## 3. SOL: CPU preflight (no GPU required)

```bash
cd /scratch/spande96/VideoAvatar || exit 1
REPO="$PWD"
INT="$REPO/videoavatar_s1_s3_integration_v1_0"
PYTHON=/scratch/spande96/s2-qlora-v01/bin/python
CACHE=/scratch/spande96/p1a_qwen_hf_cache/hub
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
"$PYTHON" "$INT/integration_runtime.py" preflight --repo-root "$REPO" --cache-dir "$CACHE"
```

Expected `S1_S3_CPU_PREFLIGHT_PASS`. This checks the archived legacy code hashes, original checked-context pins, expansion corpus/index/source registry, pinned cache snapshot, original continuation result, adapter configuration and every file listed in the exact ability-recovery adapter manifest. It also verifies package availability in the chosen existing PEFT environment. If a pin fails, preserve the output and diagnose the difference; do not replace original files or weaken a pin to pass.

## 4. SOL: one bounded live comparison

Reuse an active A100 allocation if it has enough remaining time. Otherwise, on the login node:

```bash
salloc -p htc -q public -N 1 -n 1 -c 4 --mem=32G -G a100:1 -t 01:00:00
srun --cpu-bind=none --pty bash
```

Reinitialize paths inside the compute shell if necessary:

```bash
cd /scratch/spande96/VideoAvatar || exit 1
REPO="$PWD"
INT="$REPO/videoavatar_s1_s3_integration_v1_0"
PYTHON=/scratch/spande96/s2-qlora-v01/bin/python
CACHE=/scratch/spande96/p1a_qwen_hf_cache/hub
OUT="$REPO/results/s1_s3/integration_v1_0/live_v1_0"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
nvidia-smi
"$PYTHON" -u "$INT/integration_runtime.py" compare \
  --repo-root "$REPO" --cache-dir "$CACHE" --output "$OUT"
cat "$OUT/result.json"
cat "$OUT/mechanical_audit.json"
```

This runs exactly six scenarios per arm, eight user/assistant turns per arm (two multi-turn scenarios), total 16 turns, at most 32 model generations. Scenarios include the two earlier Apology/Crito questions, paraphrase, commitment revision, insufficient evidence and modern dilemma. The first question is deliberately reused as the opening turn of the comparison regression. These are integration probes, not independent benchmark evidence. The two arms use their own actual returned history; primary and supplied evidence must match for each paired turn. The runner reloads the model independently for S1/S3, checks BF16, verifies all 252 LoRA layers and scaling, probes adapter disabled/enabled logits, and rechecks unchanged adapter/index. The output directory must be new; interrupted partial transcripts are preserved. Do not run another comparison merely because one answer is weak.

Expected status: `S1_S3_GENERATED_AND_MECHANICALLY_AUDITED`, `semantic_status: PENDING`. Check `minimum_functional_candidates_present` (at least one complete grounded source candidate and one nonfallback inquiry candidate per arm). This is a minimal operational screen, NOT a philosophical quality pass. A failure of that screen should be investigated as a material functional defect; a successful screen does not clear the models for deployment.

Outputs: `result.json`, `run_metadata.json`, `transcripts.jsonl`, `mechanical_audit.json`, `semantic_review.csv` (review fields deliberately blank). The mechanical audit recomputes validation, checks source provenance and all pair coverage, and records separate full, partial, inquiry and fallback counts. Actual semantic entailment, speaker stance, reasoning, instruction compliance and limitations must be reviewed before experimental configuration freeze. Do not count a fallback or partial result as a complete grounded answer.

Optional CPU re-audit on SOL (only if needed, no generation):

```bash
"$PYTHON" "$INT/integration_runtime.py" audit \
  --repo-root "$REPO" --cache-dir "$CACHE" --run "$OUT" \
  --output "$REPO/results/s1_s3/integration_v1_0/live_audit_reproduced.json"
```

## 5. Mac: download the completed run

After the compare finishes, release the GPU if no interactive demo is needed. Run on Mac:

```bash
PROJECT="$HOME/PycharmProjects/VideoAvatar"
RESULTS="$PROJECT/results/s1_s3/integration_v1_0"
mkdir -p "$RESULTS"
test ! -e "$RESULTS/live_v1_0" && \
scp -r spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/results/s1_s3/integration_v1_0/live_v1_0 "$RESULTS/"
cd "$RESULTS"
test ! -e s1_s3_live_diagnostics_v1_0.zip && zip -r s1_s3_live_diagnostics_v1_0.zip live_v1_0
unzip -t s1_s3_live_diagnostics_v1_0.zip
```

Return the diagnostic ZIP for the single integration review. Keep prior failed S1 traces. We will record strengths, failures and remaining limitations for each arm rather than optimize repeatedly against these six cases. Freeze experimental configurations after actual review and correction of material engineering defects only; then proceed to S4 and the original final comparison. The final benchmark remains isolated.

## 6. Optional interactive S3 demo

This uses the same validated code, not an additional search or tuning experiment. Only run if an allocated GPU is available; use a fresh output directory.

```bash
"$PYTHON" -u "$INT/integration_runtime.py" chat \
  --repo-root "$REPO" --cache-dir "$CACHE" --arm S3 --mode auto \
  --max-turns 8 --output "$REPO/results/s1_s3/integration_v1_0/s3_demo_v1_0"
```

`/reset` clears conversation history and `/exit` exits. Switch `--arm S1` for the unadapted comparator. Explicit `--mode source` or `--mode inquiry` is available; named-source scope always takes precedence over an inquiry request. The inference core accepts a replaceable backend protocol, but only the current pinned model backend is implemented and authorized. This is groundwork for later avatar speech, not a completed speech/visual interface.

## Limitations / decisions

- Build environment lacks the SOL corpus/index bytes, actual model cache and adapter tensors. We verified archived code hashes and the original training-result hash and tested the shared policy/retriever on fixtures; actual full CPU lineage preflight and GPU execution are pending. No simulated test is described as actual model inference.
- Neighbor expansion is a shared change in evidence presentation, not a new ranking algorithm. Supplemental citations are available only if exact canonical provenance passes. Context may still be insufficient, or irrelevant retrieval may pass a mechanical check.
- Citation normalization is syntax-only, not claim verification. Speech-act and speaker checks are heuristic and can miss errors or flag valid interpretations. Quotation detection covers conventional quote delimiters, not all possible indirect quotations. Source-vs-inquiry routing and explicit work detection are conservative heuristic policies. Actual reviewer must check claims, speaker, negation, context, logical reasoning and user instructions.
- Both original and normalized model text are logged. Neither length nor verbosity counts as a quality success. The two-attempt ceiling is mandatory. A partial candidate may still be wrong semantically. Evidence-only fallback cannot receive credit for a full grounded response.
- No Qwen switching, further S2 training, retrieval optimization, benchmark tuning or new source annotation. No prior version overwritten. Future S4 must use its independently trained adapter with the appropriate DAPT initialization; it cannot simply reuse the current S3 adapter. Experimental S3 does not imply S2 deployment qualification.
