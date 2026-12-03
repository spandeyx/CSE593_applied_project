# Structural precheck — Nature of Human Wisdom draft v0.1

**Result:** PASS for a narrow **schema/policy compatibility precheck**; **NOT** a semantic-validation pass, human approval, freeze, passage-level inference, or full regression test.

## Inputs inspected

- Original v0.4 candidate JSONL: source SHA-256 `45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1`
- Original theme ID: `plato_apology_jowett_gutenberg_1656__theme_batch_001__theme_cand_v04_01`
- Original `candidate_definition`: exact string preserved, including no final full stop
- Refined v0.5 record: candidate ID/label/definition/source/work identical
- Frozen global-policy v0.3 from prior authoritative repo-install ZIP: SHA-256 `d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d`

## Automated draft checks

1. Original v0.4 and v0.5 source record fields agree: **PASS**.
2. Global policy SHA-256 matches approved v0.3 hash: **PASS**.
3. Theme type `INQUIRY` exists and allows `SUPPORTED/NOT_ESTABLISHED`: **PASS**.
4. F1/F2 use policy-supported role `REQUIRED`; no unsupported alternative group: **PASS**.
5. Two obligations reference exactly F1/F2: **PASS**.
6. Formula `F1 AND F2` matches the declared obligations: **PASS**.
7. INQUIRY challenge remains theme-level only: **PASS**.
8. Deterministic code, not LLM override, is the policy label source: **PASS**.
9. Immutable global policy is referenced by exact hash and not edited: **PASS**.
10. Mutable `human_signoff_status`, `freeze_status`, and `approval_and_freeze` are absent from draft JSON: **PASS**.
11. **8 synthetic aggregation precedence/case checks**, **0 failures**: **PASS**.

## Open *semantic* questions

- Whether both clauses should be separate REQUIRED obligations, rather than one combined facet, requires human calibration.
- How much explicit interpretive work suffices for F2 must be reviewed before passage judgments.
- Confirm that F1 does not force a conclusion and that F2 does not presuppose that the speaker literally knows nothing.
- Confirm no extra logical bridge is needed for DIRECT_SUPPORT.

## Decision gate

**DRAFT ONLY. Do not run target passages, freeze, or copy this to SOL for inference yet.** First complete the human worksheet and make any needed changes in a versioned final contract. The frozen v0.3 global policy stays unchanged.
