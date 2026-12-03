# Draft structural and policy precheck — Epistemic Basis of Advice v0.1

**Status: PASS — narrow draft precheck only.** This is **not** human approval, philosophical validation, target passage classification, complete v0.3 regression validation, Mac/SOL cross-machine validation, or a freeze.

## Tested inputs

- Original v0.4 JSONL SHA-256: `45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1`
- Refined v0.5 JSONL SHA-256: `c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a`
- Frozen policy v0.3 exact JSON SHA-256: `d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d`
- Source candidate: `plato_laches_jowett_gutenberg_1584__theme_batch_001__theme_cand_v04_02`
- Definition: exact byte-for-byte equality across v0.4, v0.5, and draft JSON.
- Source records: original `STRUCTURALLY_VALID`, `UNREVIEWED`; refined `STRUCTURALLY_VALID` with no evidence-refinement issues.

## Result in artifact-construction environment

```text
SUMMARY: PASS; 25/25 structural checks; 61 synthetic cases
SCOPE: Draft schema/reference/policy compatibility only; semantic judgments pending human review. No files modified.
```

The precheck verifies source and policy file hashes, stable IDs and definition, distinct required facets, three corresponding obligations, the absence of a ONE_OF group, `PROPOSITION`-compatible `CHALLENGED` relations, challenge precedence, context reason-code declaration, exact-span requirements, development exposure, and approval status external to the JSON.

Its **61 synthetic states** exercise expected label precedence over three conceptual facet statuses. They do **not** validate actual passage evidence, semantic correctness, or the complete final record schema. The existing frozen policy is read but never modified.

## Open semantic review decisions

1. Does the full definition justify *three* required facets, or would the proposed F2/F3 decomposition overconstrain direct support?
2. Does "personal knowledge" mean the judge/adviser's own relevant knowledge, without imposing firsthand experience or credentials?
3. Is treating **both** "mere opinion" and "majority consensus" as separately required negative claims the most faithful interpretation?
4. Are the three explicit `CHALLENGED` conditions truly proposition-level contradictions, not simply a dissenting voice or a descriptive mention?
5. Is the scope restriction to judgment about **education and character** adequately enforced within all three facets?

## Review gate

Do **not** freeze, generate a final `.sha256` manifest, deploy to SOL for inference, or run this draft against Laches passages until the human calibration worksheet is complete. If accepted or revised, prepare a new versioned freeze candidate and run full local/SOL validation, followed by separate human freeze approval.

For repeatable draft precheck from the `VideoAvatar` root:

```bash
python3 data/corpus_structure/semantic_support/contracts/v0_3/themes/epistemic_basis_of_advice/precheck_epistemic_basis_of_advice_draft_v0_1.py
```
