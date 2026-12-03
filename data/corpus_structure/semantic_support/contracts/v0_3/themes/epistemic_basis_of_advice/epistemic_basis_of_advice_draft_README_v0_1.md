# Install and review — Epistemic Basis of Advice draft v0.1

This archive installs **only** five new files in:

`data/corpus_structure/semantic_support/contracts/v0_3/themes/epistemic_basis_of_advice/`

Run from local `VideoAvatar` repository root:

```bash
unzip -o "$HOME/Downloads/p1a_v0_5_3_epistemic_basis_of_advice_draft_v0_1_repo_install.zip" -d .
python3 data/corpus_structure/semantic_support/contracts/v0_3/themes/epistemic_basis_of_advice/precheck_epistemic_basis_of_advice_draft_v0_1.py
```

**Read and edit only** `epistemic_basis_of_advice_manual_facet_calibration_v0_1.md` for human decisions (sections A–H). The JSON is a proposal; the precheck report is informational. The standalone Python script only reads inputs and prints results.

The draft requires the two original JSONL candidate files at `data/corpus_structure/themes/candidates/`, and frozen policy JSON already present in this repo from previous steps. If any is missing or has changed bytes, the precheck fails rather than silently skipping checks.

Do not modify existing Wisdom, Rhetoric, or frozen global-policy assets. Do not use this draft for passage scoring or freeze it. Review three facets and the crucial **negative-OR / no-ONE_OF** decision from the definition alone before converting this to a freeze candidate.
