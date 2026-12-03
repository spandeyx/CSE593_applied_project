# Four-Contract Freeze-Evidence Baseline — Read-only Preflight v0.1

## Verified against archived artifacts in the current review environment

- The **frozen global-policy JSON** and all **four v0.3 contract JSONs** were independently recovered from their earlier archived packages and SHA-256-verified against their documented pins.
- Policy: `d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d`.
- Rhetoric: `16e4901cf72ccf225f8d5f252c638828af9a69847a7c450e2d1669b888b3c674`.
- Wisdom: `8b1611fe7a567c036de29055959a6d9d4838ec974141b4fd70e6a75d37f248e8`.
- Epistemic Basis: `3282202cc4f7dd6761b1cbad43095a95bd06784871acf7bc08d94613497ec286`.
- Justice/Piety: `4bd147fcc69c8046eed6ab6c3e22f7e65bfb0c1c59b6b95b7381879dbc4aa473`.
- Historical source exception: Rhetoric's frozen definition has a final **period**; the v0.4/v0.5 candidate definition does **not**. Preserve contract bytes; record as a source-fidelity exception, not a new-policy failure.

## Host-specific evidence status (cannot be silently inferred)

| Contract | Validation evidence discussed | Freeze evidence verified from user-shared host output | Open audit need |
|---|---|---|---|
| Rhetoric | Frozen policy/rhetoric validator reported PASS | User previously stated local and SOL frozen/read-only | Confirm both host-specific signoff and byte hashes; older freeze may lack a newer attestation format |
| Human Wisdom | Mac/SOL comparison PASS, 46/46 | SOL console displayed successful `FROZEN` | Verify Mac attestation and matching SOL attestation records |
| Epistemic Basis | Mac/SOL comparison PASS, 71/71 | Final freeze on each host not independently shown here | Confirm both host attestations; do not confuse `VERIFIED` with `FROZEN` |
| Justice/Piety | Mac/SOL comparison PASS, 83/83 | SOL console displayed successful `FROZEN` | Verify Mac attestation and matching SOL attestation records |

Archived **test-repository** reports and attestations are not proof that the user's Mac or SOL ran the freeze. The next step is a read-only host audit using `audit_four_contract_freeze_evidence_v0_1.py`, separately on Mac and SOL. Do not alter any frozen artifacts just to produce a passing status. A missing attestation is a documentation gap; a wrong hash is an integrity failure.

## Gate for expanding contracts

The eight-theme source and boundary preflight may proceed even if old freeze evidence needs collection, because it creates no frozen artifacts. Before making **new** freeze claims or reporting the whole four-theme milestone as fully archived, resolve missing evidence or document why a legacy freeze uses a different proof format. Each of the eight remaining theme definitions still requires independent human suitability review before a facet JSON is drafted.
