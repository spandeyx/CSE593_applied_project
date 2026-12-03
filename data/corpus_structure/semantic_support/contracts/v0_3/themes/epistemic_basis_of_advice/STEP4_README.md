# Step 4 — Epistemic Basis of Advice v0.3 signoff and freeze

## Scope and prerequisite
This package supplies a signoff form and a finalizer. It does **not** include the frozen policy, rhetoric or wisdom files, the Epistemic contract, manual worksheet, or completed Step 3 reports. Do not install it into the theme directory: **run unzip from the VideoAvatar repository root**. `--freeze` is intentionally blocked until the owner approves and both existing `results_local.json` and `results_sol.json` match the exact reviewed inputs and validator.

**Exact candidate SHA-256:** `3282202cc4f7dd6761b1cbad43095a95bd06784871acf7bc08d94613497ec286`  
**Global policy SHA-256:** `d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d`  
**Original worksheet date:** `20-11-2026` (unchanged).

## 1. Install on your Mac from VideoAvatar root

```bash
unzip -o "$HOME/Downloads/p1a_v0_5_3_epistemic_step4_freeze_signoff_v0_3_repo_install.zip" -d .
```

## 2. Human signature
Open `data/corpus_structure/semantic_support/contracts/v0_3/themes/epistemic_basis_of_advice/epistemic_basis_of_advice_theme_contract_freeze_signoff_v0_3.md`.
Review all **14** statements. Mark each `[x]` only if accepted. Set the decision to `APPROVE_AND_FREEZE`, put exactly `Sarthak Pandey` in the confirmation field, and supply **the true signoff date** in `YYYY-MM-DD` format. Do not modify the old worksheet's date, contract JSON, SHA manifest, or any frozen prior artifacts.

## 3. Verify and freeze locally

```bash
BASE=data/corpus_structure/semantic_support/contracts/v0_3
python3 "$BASE/validation/finalize_epistemic_basis_of_advice_freeze_v0_3.py"
# Only after VERIFIED:
python3 "$BASE/validation/finalize_epistemic_basis_of_advice_freeze_v0_3.py" --freeze
```

When successful, `freeze_evidence_v0_3/epistemic_basis_of_advice_freeze_attestation_v0_3.json` is created, the Epistemic contract/manifest/worksheet/signoff and evidence are read-only. Existing policy, rhetoric and wisdom files are not modified.

## 4. Sync ONLY required files from Mac to SOL

From Mac **VideoAvatar repository root**:

```bash
BASE=data/corpus_structure/semantic_support/contracts/v0_3
rsync -avR \
  "./$BASE/validation/finalize_epistemic_basis_of_advice_freeze_v0_3.py" \
  "./$BASE/themes/epistemic_basis_of_advice/epistemic_basis_of_advice_theme_contract_freeze_signoff_v0_3.md" \
  "./$BASE/validation/epistemic_basis_of_advice_v0_3/results_local.json" \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

The Step 3 validator, contract, worksheet and SOL result should already be in SOL from Step 3. If the finalizer indicates a missing input, resolve that particular missing prerequisite before freezing.

## 5. Verify and freeze on SOL

```bash
cd /scratch/spande96/VideoAvatar
BASE=data/corpus_structure/semantic_support/contracts/v0_3
/home/spande96/.conda/envs/avatar-dapt-v01/bin/python "$BASE/validation/finalize_epistemic_basis_of_advice_freeze_v0_3.py"
# Only after VERIFIED:
/home/spande96/.conda/envs/avatar-dapt-v01/bin/python "$BASE/validation/finalize_epistemic_basis_of_advice_freeze_v0_3.py" --freeze
```

## Results and limitations
The finalizer checks pinned policy/rhetoric/wisdom/epistemic hashes, original candidate snapshot hashes, all checksum manifests, exact approved definition and facet roles, worksheet status/date, 14 signed statements and owner identity, and both complete 71/71 Step 3 reports including matching validator hash, exact current worksheet bytes, check names, full per-check records and deterministic counts. It refuses mismatches or existing `freeze_evidence_v0_3` rather than overwriting prior freeze evidence.

Step 3 reports are consistency/integrity artifacts, not a signed independent proof of which computer produced them. Run-validation command history plus logs remain the operational basis for Mac/SOL provenance. Filesystem read-only permissions are not cryptographic immutability. **Neither synthetic validation nor human signoff proves actual LLM passage-level accuracy.**
