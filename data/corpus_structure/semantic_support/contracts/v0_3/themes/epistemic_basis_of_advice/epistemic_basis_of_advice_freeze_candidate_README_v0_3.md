# P1A v0.5.3 — Epistemic Basis of Advice v0.3 Freeze Candidate

**Status:** HUMAN-REVIEWED FREEZE CANDIDATE — NOT FROZEN / NOT SIGNED OFF.

## Scope

This package creates **three new files only**, all under `data/corpus_structure/semantic_support/contracts/v0_3/themes/epistemic_basis_of_advice/`. It deliberately does **not** replace the human worksheet, original draft, existing validator results, frozen global policy, rhetoric contract, or wisdom contract.

- `p1a_v0_5_3_theme_facet_contract_epistemic_basis_of_advice_v0_3.json`: versioned JSON freeze candidate.
- `p1a_v0_5_3_theme_facet_contract_epistemic_basis_of_advice_v0_3.sha256`: SHA-256 of the exact JSON bytes.
- `epistemic_basis_of_advice_freeze_candidate_README_v0_3.md`: this note.

The local `epistemic_basis_of_advice_manual_facet_calibration_v0_1.md` is an **existing, separately edited worksheet**. The reviewed file supplied to the assistant recorded `ACCEPT_DRAFT_AS_WRITTEN`, 20-11-2026, and the three accepted facets. The user subsequently confirmed changing its top draft-status line locally. **The bytes of that final local edit have not been re-inspected or hashed in this package**; Step 3 must inspect the actual local worksheet.

## Source provenance

- v0.4 candidate: `plato_laches_jowett_gutenberg_1584__theme_batch_001__theme_cand_v04_02`
- Exact definition: The requirement that sound judgment in matters of education and character must be grounded in personal knowledge, not mere opinion or majority consensus.
- v0.4 candidate JSONL SHA-256: `45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1`
- v0.5 refined JSONL SHA-256: `c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a`
- Referenced frozen policy SHA-256: `d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d`
- Original candidate review status remains `UNREVIEWED` (historical source fact); independent contract review accepted the draft.

## Approved design (unchanged from the draft)

- Theme type: `PROPOSITION`.
- F1: personal knowledge grounds sound judgment in matters of education and character (`REQUIRED`).
- F2: mere opinion without adequate knowledge is insufficient (`REQUIRED`).
- F3: majority consensus without adequate knowledge is insufficient (`REQUIRED`).
- Full support: `F1 AND F2 AND F3`; alternative groups: none.
- Contradictions are evaluated under the immutable v0.3 global PROPOSITION rules.
- Exposure: `DEVELOPMENT_SET_INFORMED`, not held-out.

## Install / quick audit

From your Mac `VideoAvatar` repository root:

```bash
unzip -o "$HOME/Downloads/p1a_v0_5_3_epistemic_basis_of_advice_v0_3_freeze_candidate_repo_install.zip" -d .
BASE=data/corpus_structure/semantic_support/contracts/v0_3/themes/epistemic_basis_of_advice
(cd "$BASE" && shasum -a 256 -c p1a_v0_5_3_theme_facet_contract_epistemic_basis_of_advice_v0_3.sha256)
```

On SOL (Linux), use `sha256sum -c p1a_v0_5_3_theme_facet_contract_epistemic_basis_of_advice_v0_3.sha256` instead of `shasum -a 256 -c`.

This SHA check confirms only file integrity, **not** full deterministic semantic validation.

## Next gate

Step 3: independently verify the actual local human worksheet and frozen policy/source candidate bytes; run full structural, mutation/negative, deterministic aggregation, evidence/context, and workflow compatibility tests on Mac and SOL, and compare their reports. Then separately obtain human freeze signoff. Do not mark this candidate read-only or frozen yet.

Contract JSON SHA-256: `3282202cc4f7dd6761b1cbad43095a95bd06784871acf7bc08d94613497ec286`.
