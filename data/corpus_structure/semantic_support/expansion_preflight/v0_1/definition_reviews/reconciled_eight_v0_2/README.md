# Eight-theme definition review reconciliation v0.2

This package records **four owner-approved definition decisions** (one unchanged with a strict operational boundary; three proposals requiring separate candidate versioning) and leaves the **other four pending human approval**. This is a definition-side review reconciliation, not facet calibration, passage-level labeling, or freezing.

## Included files

- `data/corpus_structure/semantic_support/expansion_preflight/v0_1/eight_theme_definition_review_decisions_v0_2.md` — complete successor eight-theme worksheet, exact original definitions and four approved decisions; other four pending.
- `.../definition_reviews/reconciled_eight_v0_2/reconciliation_manifest_v0_2.json` — source pins, owner-decision provenance, approved replacement text, candidate IDs, and file fingerprint.
- `.../definition_reviews/reconciled_eight_v0_2/validate_reconciled_eight_review_v0_2.py` — read-only strict validator.
- `.../definition_reviews/reconciled_eight_v0_2/README.md` — these instructions.

**Not included:** Original v0.1 worksheet; source JSONLs; signed four-flagged worksheet; policy; frozen contracts; facet JSONs. The script requires the existing on-Mac signed and original files to be present and unchanged.

## Safe installation on Mac

Run only from the actual project root, not from inside `expansion_preflight` or `themes`.

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
BASE="data/corpus_structure/semantic_support/expansion_preflight/v0_1"
ZIP="$HOME/Downloads/p1a_eight_theme_definition_review_reconciliation_v0_2_repo_install.zip"
test -f "$ZIP" && test -f "$BASE/eight_theme_definition_review_decisions_v0_1.md" || { echo "Missing ZIP or original worksheet"; exit 1; }
test -f "$BASE/definition_reviews/four_flagged_v0_1/four_flagged_theme_definition_review_preverified_v0_1.md" || { echo "Signed four-theme worksheet missing"; exit 1; }
test -d data/corpus_structure/semantic_support/contracts/v0_3/policy || { echo "Wrong repo root"; exit 1; }
unzip -l "$ZIP"
unzip -n "$ZIP" -d "$(pwd -P)"   # -n never overwrites existing files
python3 "$BASE/definition_reviews/reconciled_eight_v0_2/validate_reconciled_eight_review_v0_2.py" --repo-root .
```

**Expected:** `RECONCILIATION: PASS — four reconciled, four pending; no overall eight-theme approval`. A FAIL must be diagnosed rather than bypassed; particularly, do not edit the signed source file to make the verifier pass.

## What to inspect in the successor worksheet

Confirm that candidates 1, 5, 6, and 8 have exactly the approved decisions and approved replacements/boundary, and that 2, 3, 4, and 7 are still unchecked and pending. The three replacement wordings remain **approved review proposals only**; they are not yet separately versioned candidate files.

## Provenance and next step

The owner signoff was reported on `2026-11-21` in the terminal output. The signed source worksheet's bytes were not supplied here; hence the manifest never invents its SHA-256, and this validator requires the original signed four-theme worksheet on the Mac. Leave eight-theme global review completion `NO`. Next, perform owner suitability review of the four remaining original candidate definitions, and prepare three separately versioned replacement candidates as an independent work item.

### Manual copy/paste alternative

`exact_reconciliation_paste_block_v0_2.md` provides the eight-row summary and the three replacement wordings verbatim. No manual paste is needed if you use the complete installed `eight_theme_definition_review_decisions_v0_2.md`; this separate text is for review and comparison. Do not paste the summary into the historical v0.1 worksheet.
