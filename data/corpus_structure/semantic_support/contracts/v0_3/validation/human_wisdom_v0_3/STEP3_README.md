# P1A Evidence v0.5.3 — Human Wisdom Step 3 Validation

**Status:** Runnable validation package, not a frozen contract or a signed approval.

This additive package contains:
- `validation/validate_human_wisdom_v0_3.py` — standalone Python 3 standard-library validator
- `validation/human_wisdom_v0_3/source_basis/*.jsonl` — exact-byte copies of the uploaded original v0.4 and refined v0.5 theme candidates, checked by fixed SHA-256 hashes

**Only the frozen v0.3 policy and rhetoric files already installed in your repository are accepted.** Do not substitute loose, outdated copies having the same name. The validator fails on any wrong bytes. It does not edit those files, the wisdom contract, your worksheet, or the original rhetoric validation outputs.

## Install

From the Mac's `VideoAvatar` repository root:

```bash
unzip -o "$HOME/Downloads/p1a_wisdom_step3_validation_v0_3_repo_install.zip" -d .
```

Keep the Step 2 wisdom contract installed under `data/corpus_structure/semantic_support/contracts/v0_3/themes/the_nature_of_human_wisdom/`.

## Local validation (Mac)

From the repo root:

```bash
python3 data/corpus_structure/semantic_support/contracts/v0_3/validation/validate_human_wisdom_v0_3.py --tag local
```

This creates `validation/human_wisdom_v0_3/results_local.json` and `report_local.md`. A nonzero exit code means FAIL.

## SOL transfer (run on Mac from repo root)

```bash
rsync -avR \
  ./data/corpus_structure/semantic_support/contracts/v0_3/validation/validate_human_wisdom_v0_3.py \
  ./data/corpus_structure/semantic_support/contracts/v0_3/validation/human_wisdom_v0_3/source_basis/p1a_theme_candidates_v0.4_smoke.jsonl \
  ./data/corpus_structure/semantic_support/contracts/v0_3/validation/human_wisdom_v0_3/source_basis/p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl \
  ./data/corpus_structure/semantic_support/contracts/v0_3/themes/the_nature_of_human_wisdom/p1a_v0_5_3_theme_facet_contract_the_nature_of_human_wisdom_v0_3.json \
  ./data/corpus_structure/semantic_support/contracts/v0_3/themes/the_nature_of_human_wisdom/p1a_v0_5_3_theme_facet_contract_the_nature_of_human_wisdom_v0_3.sha256 \
  ./data/corpus_structure/semantic_support/contracts/v0_3/themes/the_nature_of_human_wisdom/the_nature_of_human_wisdom_manual_facet_calibration_v0_1_reviewed.md \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

Do **not** transfer the old policy or rhetoric contracts again; those are already frozen locally and on SOL.

On SOL:

```bash
cd /scratch/spande96/VideoAvatar
/home/spande96/.conda/envs/avatar-dapt-v01/bin/python \
  data/corpus_structure/semantic_support/contracts/v0_3/validation/validate_human_wisdom_v0_3.py \
  --tag sol
```

## Retrieve the SOL report (Mac)

```bash
rsync -av \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/data/corpus_structure/semantic_support/contracts/v0_3/validation/human_wisdom_v0_3/results_sol.json \
  data/corpus_structure/semantic_support/contracts/v0_3/validation/human_wisdom_v0_3/
```

## Compare Mac and SOL

```bash
python3 data/corpus_structure/semantic_support/contracts/v0_3/validation/validate_human_wisdom_v0_3.py \
  --tag local \
  --compare data/corpus_structure/semantic_support/contracts/v0_3/validation/human_wisdom_v0_3/results_sol.json
```

The comparison requires BOTH reports to PASS, matching artifact hashes, matching test counts and matching failures. Host, OS, Python version are intentionally excluded from equality.

## Boundaries

- All synthetic examples are invented unit-test strings, **not quotations from Plato**.
- This is a deterministic structural/policy regression, not an LLM/passage-level fidelity or inter-annotator test.
- Human freeze signoff comes only after both machines agree and the contract owner approves the exact contract hash.
- No existing v0.3 policy or rhetoric contract is modified or bundled here.
