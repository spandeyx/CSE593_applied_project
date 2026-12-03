# P1A v0.5.3 — Definition replacements + 8-theme facet calibration (v0.1)

**Package scope:** Three separately versioned replacement-definition candidate JSONs, eight review-only draft facet decomposition JSONs, eight pre-reviewed Markdown worksheets, one consolidated index, one manifest, and a read-only validator. No existing policy, original source, frozen contract, or earlier review file is included or overwritten.

Original v0.4 and v0.5 source files remain unchanged. The new replacement candidates use distinct IDs suffixed `__definition_replacement_v0_1` and point back to their exact original candidate IDs. They are **unfrozen proposal records**, not final theme contracts or new passage labels. The eight draft facet JSONs are explicitly non-final and use a review-only schema; they MUST NOT be passed to the production semantic classifier as if they were schema-v0.3 contracts.

**Human review:** Each Markdown worksheet contains an outside-reviewer recommendation, but its draft status remains `PENDING`. These proposal worksheets are **hash-pinned** and should be left unchanged. Record all eight decisions in the separate, deliberately editable `eight_theme_facet_owner_decisions_v0_1.md` file; the verifier checks this separately. Recommended facet types/formulas are subject to revision; structural plausibility is not semantic accuracy.

## Install on Mac from the actual repository root

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
BASE=data/corpus_structure/semantic_support/expansion_preflight/v0_1
ZIP="$HOME/Downloads/p1a_replacement_definitions_and_eight_facet_calibration_v0_1_repo_install.zip"
test -f "$ZIP" && test -f "$BASE/eight_theme_definition_review_decisions_v0_3.md" || { echo 'Missing ZIP or v0.3 review'; exit 1; }
# Verify archive entries all begin with $BASE/definition_candidates or $BASE/facet_calibration
unzip -l "$ZIP"
unzip -n "$ZIP" -d "$(pwd -P)"
python3 "$BASE/facet_calibration/eight_drafts_v0_1/validate_eight_draft_calibration_v0_1.py" --repo-root .
```

Use `unzip -n` to avoid overwriting files. This package adds files **only** to the new `definition_candidates/replacements_v0_1` and `facet_calibration/eight_drafts_v0_1` folders. There is no need to transfer any files to SOL at this drafting stage, because Mac–SOL deterministic testing is a later gate after owner calibration. If you transfer a validated snapshot, send only the new files using `rsync -avR`, never re-unzip on SOL.

## Read/approve next

1. Inspect `facet_calibration/eight_drafts_v0_1/eight_theme_facet_calibration_index_v0_1.md`.
2. Read all eight `facet_calibration_*.md` documents **without editing them**. The three proposed replacements already have approved definition *wording*, not approved facets.
3. Open **only** `eight_theme_facet_owner_decisions_v0_1.md` to record independent `ACCEPT_DRAFT_AS_WRITTEN`, `ACCEPT_WITH_REVISIONS`, or `REJECT_AND_REDESIGN` decisions. If all eight are accepted, also acknowledge the one-facet Courage schema question, enter the three owner signoff fields, and run:

```bash
python3 "$BASE/facet_calibration/eight_drafts_v0_1/validate_eight_draft_calibration_v0_1.py" --repo-root . --require-owner-signoff
```

If any revision or rejection is needed, leave overall approval pending and request a separately versioned corrected proposal. Do not freeze anything from this ZIP.

## Limitations

- Package verification checks source integrity, source approval identity, file-byte consistency and draft structure, but not philosophical entailment or actual corpus passages.
- Some themes have only one independently verifiable decisive component as currently proposed. Do not invent an extra facet to satisfy formatting without owner/policy review.
- `INQUIRY` is a proposed human-review decision for the eight new drafts, not an already approved theme type.
- All source excerpts and hypothetical tests are development-set informed; no held-out empirical performance claims are made.
