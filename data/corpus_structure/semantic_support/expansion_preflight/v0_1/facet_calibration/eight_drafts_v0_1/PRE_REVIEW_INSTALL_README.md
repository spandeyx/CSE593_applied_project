# Installation — Eight-theme facet owner pre-review v0.1

This ZIP replaces **only the editable owner-decision worksheet** and adds one review-guidelines Markdown. No facet draft JSON, immutable source worksheet, contract, or global policy is included. Do **not** install over an already personally completed owner decision without comparing changes first.

From your Mac, **project root only**:

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
BASE=data/corpus_structure/semantic_support/expansion_preflight/v0_1/facet_calibration/eight_drafts_v0_1
ZIP="$HOME/Downloads/p1a_eight_facet_owner_decisions_pre_reviewed_v0_1_repo_install.zip"
test -d "$BASE" && test -f "$ZIP" || { echo "Missing project folder or ZIP"; exit 1; }
unzip -l "$ZIP"  # verify exactly two entries under $BASE
# Optional: inspect the ZIP's owner worksheet before replacing your currently unsigned editable version.
unzip -p "$ZIP" "${BASE}/eight_theme_facet_owner_decisions_v0_1.md" | less
# This intentionally replaces ONLY the editable owner-decision worksheet.
unzip -o "$ZIP" -d "$(pwd -P)"
python3 "$BASE/validate_eight_draft_calibration_v0_1.py" --repo-root .
```

Expected: `EIGHT-THEME FACET DRAFT PREFLIGHT: PASS — owner calibration still required` because all eight selections are **analyst prechecks** but owner signoff fields remain `PENDING`.

Read `eight_theme_facet_review_rules_and_independent_audit_v0_1.md` and all eight original `facet_calibration_*.md` worksheets; finally review the prechecked choices and reasons in `eight_theme_facet_owner_decisions_v0_1.md`. If personally accepting every draft, enter **your actual** date, full name and `APPROVE_ALL_EIGHT_FACET_DRAFTS_FOR_CONTRACT_PREPARATION` in the 3 signoff fields. Then run:

```bash
python3 "$BASE/validate_eight_draft_calibration_v0_1.py" --repo-root . --require-owner-signoff
```

This approval authorizes strict candidate *preparation only*. The unresolved one-facet Courage structure requires a strict schema compatibility test before being made into a final contract. Do not transfer to SOL or freeze at this draft stage.
