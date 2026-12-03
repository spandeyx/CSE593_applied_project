# P1A Evidence v0.5.3 — Epistemic Basis of Advice, Step 3 v0.3

**Result:** PASS
**Scope:** Structural, exact-byte source integrity, frozen policy regression, synthetic PROPOSITION tests; no passage inference or freeze.

## SHA-256 fingerprints

- canonical_v04: `45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1`
- canonical_v05: `c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a`
- epistemic: `3282202cc4f7dd6761b1cbad43095a95bd06784871acf7bc08d94613497ec286`
- policy: `d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d`
- rhetoric: `16e4901cf72ccf225f8d5f252c638828af9a69847a7c450e2d1669b888b3c674`
- v04: `45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1`
- v05: `c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a`
- wisdom: `8b1611fe7a567c036de29055959a6d9d4838ec974141b4fd70e6a75d37f248e8`
- worksheet: `9fcb44f09cfb3b1e9ab27704a621ea5ef012b50b819612457b0392adc7cd17f0`

**Validator SHA-256:** `9d559c2a1cd672a1368cd22f438bde418f469186eea35da450fcad66b29fef0c`

## Structural checks

- PASS — required input file policy
- PASS — pinned exact SHA256 policy (d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d)
- PASS — required input file rhetoric
- PASS — pinned exact SHA256 rhetoric (16e4901cf72ccf225f8d5f252c638828af9a69847a7c450e2d1669b888b3c674)
- PASS — required input file wisdom
- PASS — pinned exact SHA256 wisdom (8b1611fe7a567c036de29055959a6d9d4838ec974141b4fd70e6a75d37f248e8)
- PASS — required input file epistemic
- PASS — pinned exact SHA256 epistemic (3282202cc4f7dd6761b1cbad43095a95bd06784871acf7bc08d94613497ec286)
- PASS — required input file v04
- PASS — pinned exact SHA256 v04 (45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1)
- PASS — required input file v05
- PASS — pinned exact SHA256 v05 (c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a)
- PASS — required input file worksheet
- PASS — required input file canonical_v04
- PASS — canonical source exact SHA256 canonical_v04 (45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1)
- PASS — required input file canonical_v05
- PASS — canonical source exact SHA256 canonical_v05 (c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a)
- PASS — checksum manifest policy
- PASS — checksum manifest rhetoric
- PASS — checksum manifest wisdom
- PASS — checksum manifest epistemic
- PASS — canonical v0.4 matches embedded source snapshot
- PASS — canonical v0.5 matches embedded source snapshot
- PASS — global v0.3 policy identity
- PASS — frozen label vocabulary
- PASS — PROPOSITION facet statuses exactly
- PASS — INQUIRY facet statuses remain restricted
- PASS — facet-level PROPOSITION challenges enabled
- PASS — frozen context levels/reason codes
- PASS — frozen context gate invariants
- PASS — exact evidence spans for support and challenge
- PASS — frozen precedence
- PASS — frozen PROPOSITION challenge condition
- PASS — deterministic labels only
- PASS — frozen workflow states
- PASS — freeze state external to JSON
- PASS — frozen rhetoric and wisdom refer to frozen policy
- PASS — candidate refers to correct pinned policy
- PASS — contract identity/version/type
- PASS — definition exactly preserved
- PASS — candidate provenance IDs/status
- PASS — candidate source references exact hashes/filenames
- PASS — unique original candidate in v04
- PASS — candidate identity and definition in v04
- PASS — candidate source remains unreviewed/structurally valid v04
- PASS — unique original candidate in v05
- PASS — candidate identity and definition in v05
- PASS — candidate source remains unreviewed/structurally valid v05
- PASS — exactly three required facets F1-F3 in stable order
- PASS — accepted facet wording and boundary F1
- PASS — accepted facet wording and boundary F2
- PASS — accepted facet wording and boundary F3
- PASS — no ONE_OF or nondecisive obligations
- PASS — exact three decisive obligations
- PASS — strict F1 AND F2 AND F3 formula
- PASS — development-informed provenance truthful
- PASS — review basis metadata
- PASS — manual worksheet exact definition and source ID
- PASS — manual worksheet reviewed outcome/date
- PASS — manual worksheet no longer marked pending
- PASS — manual worksheet original definition verified
- PASS — manual worksheet completed eleven policy checks
- PASS — manual worksheet facet and logic acceptance
- PASS — manual worksheet explicitly not a freeze
- PASS — global frozen aggregation regression (198 states; fails=0)
- PASS — ONE_OF policy regression; candidate uses none (6 cases)
- PASS — workflow transitions regression (7 cases)
- PASS — complete three-facet PROPOSITION aggregation (55 states; failures=0)
- PASS — context gate at C0/C1/C2 for six frozen reason codes (18 cases)
- PASS — valid synthetic output records accepted (73 cases; failures=0)
- PASS — invalid synthetic output records rejected (43 cases; missed=[])

## Deterministic and synthetic test counts

- global_aggregation: 198
- global_one_of: 6
- workflow: 7
- epistemic_aggregation: 55
- epistemic_context: 18
- record_positive: 73
- record_rejections: 43

## Interpretation

A PASS allows progression to separate human freeze signoff, **not automatic freezing**.
A literal substring match does NOT establish that an LLM inferred support/challenge correctly; passage-level validation remains future work.
