# P1A v0.5.3 — Eight-Theme Definition Suitability Reconciliation v0.3

**Status:** Complete **derived** worksheet from two previously owner-approved four-theme review sources. The ZIP does **not** authorize new facets, change historical source candidates, change frozen contracts, or grant any new owner signature.

## What this package installs

1. `data/corpus_structure/semantic_support/expansion_preflight/v0_1/eight_theme_definition_review_decisions_v0_3.md` — complete eight-candidate worksheet, exact original definitions preserved, **five accepted unchanged with strict boundaries**, **three approved separately-versioned replacement proposals**, zero pending.
2. `data/corpus_structure/semantic_support/expansion_preflight/v0_1/definition_reviews/reconciled_eight_v0_3/reconciliation_manifest_v0_3.json` — exact source IDs, SHA-256 pins, the added four source-grounded boundaries, and the derived decision totals.
3. `data/corpus_structure/semantic_support/expansion_preflight/v0_1/definition_reviews/reconciled_eight_v0_3/validate_reconciled_eight_review_v0_3.py` — read-only chain-of-custody and approval validator.
4. This README.

This ZIP never writes into `contracts/v0_3`, the v0.4/v0.5 source records, or any earlier worksheet. It preserves the complete 4+4 human decision sequence and keeps each original candidate's historical `UNREVIEWED` flag unchanged.

## Safe Mac installation

Run **from the Mac terminal**. Confirm that `pwd` points to the real `VideoAvatar` root, not to a theme subfolder, to avoid nested directories.

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/p1a_eight_theme_definition_review_reconciliation_v0_3_repo_install.zip"
BASE=data/corpus_structure/semantic_support/expansion_preflight/v0_1

test -f "$ZIP" || { echo "ZIP missing"; exit 1; }
test -f "$BASE/eight_theme_definition_review_decisions_v0_2.md" || { echo "Wrong repository root or missing v0.2"; exit 1; }
test -f "$BASE/definition_reviews/remaining_four_v0_1/remaining_four_theme_definition_review_preverified_v0_1.md" || { echo "Missing signed review"; exit 1; }

echo "Installing into: $(pwd -P)"
unzip -l "$ZIP"
unzip -n "$ZIP" -d "$(pwd -P)"

python3 "$BASE/definition_reviews/reconciled_eight_v0_3/validate_reconciled_eight_review_v0_3.py" --repo-root .
```

The validator executes both *existing original* source-review validators against the **actual owner-signed** files in the repository, not the unsigned archive versions. It checks original v0.4/v0.5 hashes, v0.2 hash, exact v0.3 hash, prior contract/policy pins and every source decision. No source files or approvals are synthesized. If any input is missing/altered or an approval incomplete, the tool fails without modifying anything.

Expected successful conclusion:

```text
PASS: Both separate owner-approved source reviews confirmed; no new v0.3 owner signature implied
PASS: Original v0.4/v0.5 sources and frozen policy/four contract hashes matched
PASS: All 8 exact original definitions/IDs and v0.5 warnings retained; previous 4 decision sections byte-identical
PASS: Remaining 4 approved decisions and operational boundaries match independently signed source
PASS: 5 ACCEPT_UNCHANGED, 3 REVISE_AS_SEPARATE_VERSION, zero pending
EIGHT-THEME RECONCILIATION: PASS — definition decisions complete; no facets/freeze authorized
```

## Next development gates

1. Generate **three separately versioned replacement-definition candidates**, exactly as already approved, retaining their historical candidate IDs as parent references; do not overwrite originals.
2. Build and review facet drafts for the full eight-theme set using **five unchanged originals plus three new versioned definitions**, all under frozen global policy v0.3.
3. Validate, cross-check independently on Mac/SOL, obtain human signoffs and freeze contracts, then run the 12-contract integration assessment.
4. Reserve passage-level semantic labeling and held-out evaluation for the subsequent evaluation phase.

**Note:** Completion of definition decisions is a milestone, *not* completion of the eight new theme contracts or of the overall AI Avatar project.
