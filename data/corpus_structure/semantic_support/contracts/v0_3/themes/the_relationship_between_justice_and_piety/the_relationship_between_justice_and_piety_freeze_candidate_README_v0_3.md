# Relationship Between Justice and Piety — v0.3 Freeze Candidate

## Status

**Definition-side human calibration accepted** in conversation on `2026-11-21` without semantic revisions. The v0.3 JSON is a **freeze candidate only**. It has **not** passed full Step 3 Mac/SOL validation, does not constitute passage-level performance evidence, and is **not frozen**. A separate owner freeze signoff is mandatory.

## Artifacts

- `p1a_v0_5_3_theme_facet_contract_the_relationship_between_justice_and_piety_v0_3.json`: immutable-byte candidate for later cross-machine validation.
- `p1a_v0_5_3_theme_facet_contract_the_relationship_between_justice_and_piety_v0_3.sha256`: SHA-256 checksum of that exact JSON.
- `the_relationship_between_justice_and_piety_manual_facet_calibration_v0_1.md`: owner-accepted definition-side worksheet, with the original assistant pre-review retained for provenance.
- `the_relationship_between_justice_and_piety_freeze_candidate_README_v0_3.md`: this guide.

The exact source candidate is `plato_euthyphro_jowett_gutenberg_1642__theme_batch_001__theme_cand_v04_02` from *Euthyphro*. The historical v0.4 candidate's `UNREVIEWED` field is **not** changed retroactively. Exact definition and facet wordings are preserved. The frozen global-policy SHA-256 is `d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d`.

## Candidate contract checksum

`4bd147fcc69c8046eed6ab6c3e22f7e65bfb0c1c59b6b95b7381879dbc4aa473`

## Safe installation — Mac only

Run from a terminal in the **VideoAvatar project root**. Check both the ZIP and destination before extracting.

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
pwd -P
ZIP="$HOME/Downloads/p1a_v0_5_3_justice_piety_freeze_candidate_v0_3_repo_install.zip"
test -f "$ZIP" || { echo "ZIP not found: $ZIP"; exit 1; }
test -d data/corpus_structure/semantic_support/contracts/v0_3 || { echo "Wrong project directory"; exit 1; }
unzip -l "$ZIP"
unzip -o "$ZIP" -d "$(pwd -P)"
```

The ZIP contains only four files under one theme directory: `data/corpus_structure/semantic_support/contracts/v0_3/themes/the_relationship_between_justice_and_piety/`. It does not overwrite global policy, other theme contracts, or shared validators. It **does replace** the previous preverified worksheet with the accepted version; that is deliberate and the definition-side decisions are unchanged.

### Checksum (macOS or Linux)

```bash
cd "data/corpus_structure/semantic_support/contracts/v0_3/themes/the_relationship_between_justice_and_piety" || exit 1
shasum -a 256 -c "p1a_v0_5_3_theme_facet_contract_the_relationship_between_justice_and_piety_v0_3.sha256"
```

Or use `sha256sum -c` on Linux.

## Next steps

1. Build an independent Step 3 structural/integrity, deterministic aggregation, context, evidence and workflow validator for this exact v0.3 JSON; run it on Mac and SOL and compare full results.
2. Only after Step 3 passes, create a separate human freeze signoff, explicitly approved by the owner, and freeze read-only files plus hash-pinned evidence on both machines.
3. Do not change any frozen policy, Rhetoric, Wisdom, or Epistemic artifacts.
