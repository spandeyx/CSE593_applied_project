# Final eight-contract freeze-readiness audit v0.2

## Purpose and decision rule

This is **one consolidated, read-only** freeze-readiness audit for the existing eight strict v0.3 candidate contracts. It never modifies the global semantic policy, four frozen theme contracts, eight candidates, earlier facet/definition reviews, or any historical reports. It does not rerun the 243 synthetic tests, repeat Mac–SOL inference, or claim semantic accuracy. It only checks the **existing** evidence bytes and their cryptographic references.

- `READY_TO_FREEZE`: all seven technical/evidence gates PASS; this **permits requesting** one consolidated owner authorization listing the **eight exact candidate SHA-256 values**. It is not owner approval and does not freeze files.
- `BLOCKED`: one or more gates cannot be verified. The generated JSON and Markdown explain exactly which file, hash, or record needs attention. Fix only those evidence gaps/defects; do not redo any previously approved review.

Historical four-contract freeze records are preserved. Their pinned JSON bytes and frozen policy are checked without retroactive alteration. The new live positive support example is **development-only** and does not establish held-out passage-level accuracy.

## Install on Mac, from the correct repository root

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/p1a_eight_contract_final_freeze_readiness_v0_2_repo_install.zip"
BASE=data/corpus_structure/semantic_support/expansion_preflight/v0_1
AUDIT="$BASE/pre_freeze_technical_audit/eight_v0_3_v0_2/audit_eight_freeze_readiness_v0_2.py"

test -f "$ZIP" || exit 1
test -f "$BASE/strict_contracts/eight_v0_3_corrected_v0_2/candidate_manifest_v0_2.json" || exit 1
unzip -l "$ZIP"
unzip -n "$ZIP" -d "$(pwd -P)"
```

### Ensure the *existing* SOL evidence is present on Mac (no rerun)

If you already copied these two files, skip this section. Otherwise on Mac:

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
BASE=data/corpus_structure/semantic_support/expansion_preflight/v0_1
V03="$BASE/gate_cd_integration/v0_3"
mkdir -p "$V03/reports" "$V03/development_runs"
rsync -av \
  "spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/$V03/reports/gate_cd_evidence_v03_001.json" \
  "$V03/reports/"
rsync -av \
  "spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/$V03/development_runs/courage_p00082_qwen_v03_001.json" \
  "$V03/development_runs/"
```

The other expected evidence is already in the Mac repository if the earlier accepted installation and Mac–SOL comparison steps were followed:

- `strict_contracts/eight_v0_3_corrected_v0_2/reference_manifest_v0_2.json`
- `strict_contracts/eight_v0_3_corrected_v0_2/candidate_manifest_v0_2.json`
- `strict_contracts/eight_v0_3_corrected_v0_2/candidate_json/*.json`
- `strict_contracts/eight_v0_3_corrected_v0_2/reports/results_local.json`
- `strict_contracts/eight_v0_3_corrected_v0_2/reports/results_sol.json`
- `facet_calibration/eight_drafts_v0_1/eight_theme_facet_owner_decisions_v0_1.md`
- `eight_theme_definition_review_decisions_v0_3.md` and unchanged frozen policy/four prior contracts.

### Execute the **read-only** audit (no synthetic rerun)

```bash
python3 "$AUDIT" --repo-root . --tag mac_01
```

The command writes only the following **new** files:

```text
data/corpus_structure/semantic_support/expansion_preflight/v0_1/pre_freeze_technical_audit/eight_v0_3_v0_2/reports/freeze_readiness_mac_01.json
data/corpus_structure/semantic_support/expansion_preflight/v0_1/pre_freeze_technical_audit/eight_v0_3_v0_2/reports/freeze_readiness_mac_01.md
```

It returns exit code `0` for `READY_TO_FREEZE` and `2` for `BLOCKED`. A second run must use a new tag (`mac_02`); it refuses overwriting an earlier report. **Do not rerun the 243 candidate checks or GPU inference.**

## Evidence gate coverage

1. `MANIFEST_IDENTITIES` — existing schema-aligned stage and candidate manifest, eight immutable names.
2. `FROZEN_AND_SOURCE_BYTES` — SHA-256 of frozen global policy, four historical frozen contract JSON files, and original v0.4/v0.5 snapshots.
3. `APPROVAL_AND_PROVENANCE` — exact already-signed eight-facet worksheet bytes and approved reconciled definition worksheet bytes, not a new human review.
4. `EIGHT_CANDIDATE_BYTES` — eight contract hashes, F1-only Courage, seven two-facet formulas, exact obligation structure, development-set provenance.
5. `STORED_MAC_SOL_RESULTS` — compare pre-existing local and SOL JSON reports (243 PASS, zero failures, names/identity/hashes); **does not execute 243 tests**.
6. `GATE_CD_POSITIVE_INTEGRATION_EVIDENCE` — existing v0.3 consolidated SOL evidence and fresh original Qwen trace hash, rejection/manual provenance, verified positive span, contract and policy identity.
7. `GATE_CD_CODE_PROVENANCE` — exact v0.3 bridge and consolidator SHA-256 from earlier versioned package.

## After `READY_TO_FREEZE`

The eight JSON files are still **UNFROZEN**. Prepare **one** short owner authorization with exactly eight manifest slugs/SHA-256 values, the readiness report hash, policy SHA-256, limitations, and a genuine signature/date. Only after owner approval create eight guarded, individually traceable freeze attestations. Do not change any prior policy/contract, or infer semantic accuracy from development runs.

## If `BLOCKED`

Open the generated `.md` and fix **only** listed blockers (for example, missing SOL-exported JSON trace). An absent evidence file is not evidence that an earlier test failed. Do not manufacture a `PASS` from terminal screenshots.
