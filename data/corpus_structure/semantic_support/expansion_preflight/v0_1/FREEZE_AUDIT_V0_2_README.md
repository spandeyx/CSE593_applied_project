# Four-Contract Freeze Evidence Audit — v0.2 Schema Compatibility Fix

## Scope

This is a **read-only audit correction**, not a new contract/freeze, and not a replacement for independent owner signoff or host execution evidence. It does not modify the global policy, frozen contracts, worksheets, reports, or attestations.

## Why v0.1 showed two integrity errors

1. **Wisdom:** v0.1 demanded `validator_sha256` and `check_names` from a legacy Step 3 report that actually records `checks` and compares six original report fields. v0.2 verifies the six fields plus every legacy check name/status.
2. **Epistemic:** v0.1 expected `contract_sha256` and `policy_sha256` in its attestation. The real frozen Epistemic finalizer writes `frozen_contract_sha256` and `global_policy_sha256`. v0.2 checks those exact keys.

Newer Epistemic and Justice/Piety reports still require their eight report comparison fields. v0.2 additionally checks frozen report snapshots against the SHA-256 values stored in each contract's attestation when those snapshots are present.

## Install and run from Mac VideoAvatar root

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
BASE=data/corpus_structure/semantic_support/expansion_preflight/v0_1
python3 "$BASE/audit_four_contract_freeze_evidence_v0_2.py" --repo-root .
```

Run independently on SOL from `/scratch/spande96/VideoAvatar` using the same relative path and `--repo-root .`. Transfer the new script via `rsync -avR` from the Mac project root. No ZIP installation is required on SOL.

## Results

- `INTEGRITY ERRORS: 0` resolves the two schema false positives; this alone is **not** proof that every final freeze exists on both machines.
- Review each contract's `attestation`, `reports`, `frozen_snapshots`, `signoff_read_only` and `contract_read_only` entries. `MISSING` or `LEGACY_FORMAT_NOT_REQUIRED` calls for documentation, not fabricated files.
- If any true hash mismatch remains, preserve the evidence and investigate before building new contracts.

## Validation in a controlled test fixture

The original v0.1 tool reproduced both false positives. The v0.2 tool produced zero errors for matching legacy-format records and correctly failed when a Wisdom check identity, an Epistemic attested hash, or a frozen report snapshot was tampered with. This fixture is **not** a substitute for real Mac/SOL verification.
