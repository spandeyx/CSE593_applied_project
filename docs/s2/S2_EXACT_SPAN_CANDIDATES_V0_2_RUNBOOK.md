# VideoAvatar S2 — Exact-span evidence candidates v0.2

## Decision

The source preflight reported `PREFLIGHT_COMPLETE_NOT_TRAINING_APPROVAL`, 8 `TRAIN_EVIDENCE` works, 2 SFT-held-out works (*Crito*, *Ion*), 3 cross-tradition references, and zero structural blockers. It did **not** verify the parsed Socrates identities or establish philosophical entailment.

This version **does not run or overwrite** `src/data/build_persona_evidence_bank.py`. It creates a separate evidence **candidate** collection that retains exact decoded-source character offsets and full-source/excerpt SHA-256 values. It does not write supervised messages, assign B1–B5 labels, approve candidates, or assign train/development splits.

### Safeguards

- Requires the **existing** source preflight report and checks its source-plan hash, status, source identities, roles and each normalized training-text SHA.
- Extracts candidates only from the 8 `TRAIN_EVIDENCE` works. Held-out and reference sources generate zero candidates.
- For speaker-labeled works: captures parsed SOCRATES headers and preceding context, but labels speaker identities `UNVERIFIED`.
- For narrative works: captures raw paragraph windows without claiming speaker identity.
- Saves original unmodified source character spans, which can be reverified by slicing the normalized source file.
- Does not use any LLM or GPU. Does not alter S0/S1 files, source plan, legacy builder or normalized texts.
- `UNREVIEWED` throughout. No artificial approvals, zero SFT training examples.
- Refuses to overwrite its three output files. Use a **different out-dir** for a later run.
- Review sampling is a deterministic *positional spread*, not evidence of representative philosophical quality. Reused/overlapping spans must be grouped before a train/dev split.

## Mac — Install the additive files

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/videoavatar_s2_exact_span_candidate_builder_v0_2.zip"
test -s "$ZIP" || exit 1
unzip -t "$ZIP" || exit 1
unzip -n "$ZIP" -d "$PWD" || exit 1

rsync -avR \
  ./src/data/s2_build_evidence_candidates_v0_2.py \
  ./tests/test_s2_build_evidence_candidates_v0_2.py \
  ./docs/s2/S2_EXACT_SPAN_CANDIDATES_V0_2_RUNBOOK.md \
  ./docs/s2/S2_EXACT_SPAN_CANDIDATES_V0_2_MANIFEST.json \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

**Do not** use `rsync` from SOL back to the Mac with those arguments. Complete SSH / Duo authentication as needed.

## SOL login node — CPU-only tests

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python

"$PYTHON" -m unittest discover -s tests \
  -p 'test_s2_build_evidence_candidates_v0_2.py' -v || exit 1

test -s results/s2/readiness_v0_1/s2_legacy_source_preflight_v0_1.json || exit 1
"$PYTHON" src/data/s2_build_evidence_candidates_v0_2.py --repo-root . || exit 1
```

Expected test result: **8 synthetic regression tests passing**. The live SOL result requires the actual source bytes and will report the observed candidate count, **not** a predicted number. No GPU is necessary.

Result location: `results/s2/evidence_candidates_v0_2/`

1. `s2_evidence_candidates_v0_2.jsonl` — all unreviewed, exact-span candidates.
2. `s2_evidence_candidates_manifest_v0_2.json` — source breakdown and provenance, zero approved/training examples.
3. `s2_structural_review_sample_v0_2.csv` — up to eight deterministic structural samples per training work, review fields blank.

## SOL — Integrity spot-check (CPU only)

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
"$PYTHON" -m json.tool \
  results/s2/evidence_candidates_v0_2/s2_evidence_candidates_manifest_v0_2.json
sha256sum results/s2/evidence_candidates_v0_2/*
```

If the builder refuses to overwrite, **do not delete the results**; inspect the prior run or use `--out-dir results/s2/evidence_candidates_v0_2_run2` for a separately named trial. If any SHA check fails, preserve evidence and investigate; do not bypass the check.

## Bring back the results for research review

On Mac:

```bash
scp \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/results/s2/evidence_candidates_v0_2/s2_evidence_candidates_manifest_v0_2.json \
  "$HOME/Downloads/"

scp \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/results/s2/evidence_candidates_v0_2/s2_structural_review_sample_v0_2.csv \
  "$HOME/Downloads/"
```

Upload **both** files for review. The entire JSONL candidate bank can be transferred subsequently if we need to inspect specific candidate source spans in detail. The sample is merely a work-balanced positional preview; it is not a substitute for approving every admitted SFT example.

## Following milestone, only after this output

1. Audit speaker headers, detect falsely merged turn blocks and overly long excerpts, inspect narrative examples.
2. Create and freeze final evaluation exclusion sets before writing SFT targets.
3. Select a high-quality candidate pool and transform it into contemporary-English conversation examples; distinguish *asking* from *endorsing*, actual source interpretation from modern Socratic application, and meaningful qualification from unnecessary refusal.
4. Human-review every accepted training target, group overlapping evidence families, and assign leakage-safe train/dev.
5. Only then start a small QLoRA pilot with the S0-pinned instruction model and compare S0/S2 under the same no-RAG evaluation protocol.

The current preflight result is a structural success, **not** training approval or a guarantee of correct Socratic dramatic-speaker labels.
