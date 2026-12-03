# VideoAvatar — S2 legacy-source preflight runbook v0.1

This package **only reads** source-plan and normalized primary-text files; with `--out-file` it writes one new JSON report. It never builds an evidence bank or a training set. Do not overwrite old S0/S1 files or legacy SFT v0.1 files.

## 1. Mac: install new scripts into existing repo

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/videoavatar_s2_legacy_review_and_preflight_v0_1.zip"
test -s "$ZIP" || exit 1
unzip -t "$ZIP" || exit 1
unzip -n "$ZIP" -d "$PWD" || exit 1

rsync -avR \
  ./src/evaluation/s2_legacy_source_preflight_v0_1.py \
  ./tests/test_s2_legacy_source_preflight_v0_1.py \
  ./docs/s2/S2_LEGACY_MATERIALS_REVIEW_V0_1.md \
  ./docs/s2/S2_LEGACY_SOURCE_PREFLIGHT_RUNBOOK_V0_1.md \
  ./docs/s2/S2_LEGACY_REVIEW_PACKAGE_MANIFEST.json \
  ./docs/archive/persona_sft_v0.1/persona_sft_source_plan_v0.1.csv \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

The source plan is transferred only to its existing archived path. Do not run `build_persona_evidence_bank.py` at this stage. If the source-plan transfer is redundant, `rsync` will leave unchanged bytes unchanged.

## 2. SOL: CPU-only test + first read-only source preflight

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python

"$PYTHON" -m unittest discover -s tests \
  -p 'test_s2_legacy_source_preflight_v0_1.py' -v || exit 1

"$PYTHON" src/evaluation/s2_legacy_source_preflight_v0_1.py \
  --repo-root . \
  --out-file results/s2/readiness_v0_1/s2_legacy_source_preflight_v0_1.json
```

Script prints `PREFLIGHT_COMPLETE_NOT_TRAINING_APPROVAL` if structurally unobstructed, otherwise `BLOCKED_STRUCTURAL_PREFLIGHT` plus specific problems. Parsed speaker labels are *not* human-approved attribution. The report is created with exclusive `x` mode: a rerun requires a fresh filename and will not replace the first report.

## 3. Mac: download inspection report

```bash
scp spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/results/s2/readiness_v0_1/s2_legacy_source_preflight_v0_1.json "$HOME/Downloads/"
```

Share the JSON for review. From it, decide which source-parsing modes need revision and prepare a new, non-overwriting evidence candidate builder; **do not automatically treat extracted candidates as approved SFT training rows**.
