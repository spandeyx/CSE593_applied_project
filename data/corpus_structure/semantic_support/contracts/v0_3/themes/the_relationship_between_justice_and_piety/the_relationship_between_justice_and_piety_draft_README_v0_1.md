# P1A v0.5.3 — Justice and Piety DRAFT v0.1

## Status

**Proposed theme-facet contract for human review only.** Neither approved nor frozen. The original v0.4 candidate record is historically `UNREVIEWED`, with structurally valid candidate fields. The later v0.5 evidence-refinement record preserves the definition but carries two evidence-rationale length issues; this draft does not treat those evidence results as semantic approval.

## Original definition (exact)

> The question of whether piety is a subset of justice or a distinct moral domain, and whether actions that are just may or may not be pious.

- Source: `Euthyphro`; candidate ID `plato_euthyphro_jowett_gutenberg_1642__theme_batch_001__theme_cand_v04_02`.
- Frozen v0.3 policy SHA-256: `d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d`.
- Original v0.4 JSONL SHA-256: `45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1`.
- Refined v0.5 JSONL SHA-256: `c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a`.
- Provenance: `DEVELOPMENT_SET_INFORMED`; not held-out.

## Proposed interpretation — subject to human review

| Facet | Role | Coverage |
|---|---|---|
| F1 | `REQUIRED` | Whether piety is a subset of justice or a distinct moral domain |
| F2 | `REQUIRED` | Whether a just action must be pious or just actions may vary in piety |

Full coverage: `F1 AND F2`. Proposed `ONE_OF`: **none**. In this inquiry, “or” and “may or may not” introduce possible answers, not alternative support obligations; **this is the central human calibration decision**. Disagreement with an answer is not a theme-level `CHALLENGES` decision. The frozen policy remains unchanged.

## Install from VideoAvatar repository root

```bash
unzip -o "$HOME/Downloads/p1a_v0_5_3_justice_piety_draft_v0_1_repo_install.zip" -d .
```

This ZIP contains **only four files**, all within the new `themes/the_relationship_between_justice_and_piety/` folder; no nested duplicate `data/` directory is placed inside a theme folder when unzipped from the repository root. No frozen artifact is overwritten.

## Optional precheck

```bash
python3 data/corpus_structure/semantic_support/contracts/v0_3/themes/the_relationship_between_justice_and_piety/precheck_the_relationship_between_justice_and_piety_draft_v0_1.py
```

The precheck loads the **authoritative** policy from the repository (SHA `d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d`), and both canonical candidate files at `data/corpus_structure/themes/candidates/`. It fails if required inputs are missing or changed. It never writes files and can run from any working directory after the package is installed in the right location.

## Human review next

1. Open `the_relationship_between_justice_and_piety_manual_facet_calibration_v0_1.md` in the same folder.
2. Review Sections A–H using the original definition alone; record `ACCEPT`, `REVISE`, or `REJECT` for each facet and formula, and reasons.
3. Check the crucial edge case: **subset versus distinctness need not be strictly exclusive**, and the `just → pious` direction of the second question must not be reversed.
4. Save the worksheet and share it for an audit before preparing any versioned freeze candidate.

Do **not** run target-passage inference or freeze at this stage. The existing policy, Rhetoric, Wisdom, and Epistemic artifacts remain untouched.
