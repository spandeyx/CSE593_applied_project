# P1A v0.5.3 — Human Wisdom v0.3 Freeze Candidate

**Status: PENDING VALIDATION AND SEPARATE HUMAN FREEZE SIGNOFF.** This is not a frozen/approved contract.

This package installs new files ONLY in `data/corpus_structure/semantic_support/contracts/v0_3/themes/the_nature_of_human_wisdom/`; it does not replace the frozen global policy, frozen rhetoric contract, or previous draft.

## Provenance

- Original candidate: `plato_apology_jowett_gutenberg_1656__theme_batch_001__theme_cand_v04_01`
- Original v0.4 candidate JSONL SHA-256: `45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1`
- Original source `review_status`: `UNREVIEWED`, and structural state: `STRUCTURALLY_VALID`. Human approval of the *contract decomposition* does not retroactively change the candidate's field.
- Definition: `A philosophical inquiry into whether human beings can possess true wisdom, and what it means to know that one knows nothing`
- Human review decision: `ACCEPT_DRAFT_AS_WRITTEN`
- Worksheet review date **as recorded:** `19-10-2026` (unchanged as instructed).
- Development provenance: `DEVELOPMENT_SET_INFORMED` (not unseen held-out).

## Frozen-policy reference

- Policy file: `p1a_v0_5_3_global_semantic_verification_policy_v0_3.json`
- Referenced policy SHA-256: `d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d`
- Frozen rhetoric contract and policy are not included or modified.

## Candidate

- Contract: `p1a_v0_5_3_theme_facet_contract_the_nature_of_human_wisdom_v0_3.json`
- SHA-256: `8b1611fe7a567c036de29055959a6d9d4838ec974141b4fd70e6a75d37f248e8`
- Independent required facets: `F1`, `F2`.
- Direct support formula: `F1 AND F2`.
- ONE_OF / alternative groups: none.
- Contract JSON does not record mutable approval or freeze state; those must live in a separate later signoff artifact keyed to this exact SHA-256.

## Next validation and freeze steps

1. Install at the repo root: `unzip -o ~/Downloads/p1a_v0_5_3_wisdom_freeze_candidate_v0_3_repo_install.zip -d .`
2. Verify the existing policy's exact bytes and the candidate's bytes on the local machine and SOL; inspect deterministic aggregation, context rules, and compatibility with the frozen policy. The existing rhetoric-only validator must not be represented as having validated this new theme automatically.
3. After validation and explicit signoff, create a separate human freeze signoff referencing the exact JSON SHA-256. Do not edit the hashed JSON bytes after approval; use a new version and hash if substantive changes are needed.
