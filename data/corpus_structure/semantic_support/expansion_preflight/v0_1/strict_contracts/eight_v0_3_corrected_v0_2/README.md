# P1A v0.5.3 — Eight strict v0.3 theme-contract candidates (correction v0.2)

## Status and non-negotiable safeguards

This ZIP provides **eight complete schema-aligned JSON candidate references** and one deterministic builder/validator. The reference JSONs are **not frozen or approved as final strict contracts**. The authoritative eight `candidate_json/*.json` files are generated **on the Mac**, only after checking the real owner-signed eight-facet worksheet and pinned upstream source files. Their `review_basis.worksheet_review_date_as_recorded` is taken directly from the signed worksheet (not assumed from a screenshot). The Mac builder will REFUSE to overwrite existing generated candidates.

The global policy v0.3, original v0.4/v0.5 sources, and four frozen theme-contract JSONs are **read-only inputs** and are never changed. This ZIP writes solely under:

`data/corpus_structure/semantic_support/expansion_preflight/v0_1/strict_contracts/eight_v0_3_corrected_v0_2/`

The three separately versioned replacement-definition candidates remain in the earlier `definition_candidates/replacements_v0_1/` directory. The eight approved facet drafts remain unchanged in `facet_calibration/eight_drafts_v0_1/`.

## Correct mapping to the frozen two-facet Human Wisdom exemplar

- Exactly the exemplar's **16 root fields** are used (including `scope_notes`, `exclusion_notes`), with no old `negative_boundaries` root field.
- Facets use exactly `facet_id`, `facet_role`, `decision_scope`, `facet_text`, `review_note`. Original draft `facet_name` is deliberately **not** an extra strict-schema field; the reviewed operational boundary becomes the **exact** `review_note` text.
- `decisive_obligations` uses records such as `{"obligation_id":"O1","type":"FACET","reference":"F1"}`, rather than strings.
- `source_candidate_reference`, `review_basis`, `provenance`, and `global_policy_reference` use exactly the fields/types shown by the frozen exemplar. Original source candidate IDs and their `UNREVIEWED` provenance are preserved. Separately versioned replacement IDs are documented in `review_basis.implemented_revisions` and `definition_crosscheck`; the active definition is the accepted replacement text.
- All eight use `INQUIRY`, `REQUIRED` facets, no `ONE_OF` or `NONDECISIVE` group, `DEVELOPMENT_SET_INFORMED`, and **no held-out claims**.
- **Courage:** one required `F1`, a single `O1` FACET obligation and formula `F1`. No fake second facet. The provided policy excerpt contains no minimum-two-facet requirement, but *downstream compatibility beyond this checker is not certified* until the actual installed validator/integration is run.

## Safe Mac installation (only repo root)

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/p1a_eight_strict_v0_3_corrected_v0_2_repo_install.zip"
STAGE=data/corpus_structure/semantic_support/expansion_preflight/v0_1/strict_contracts/eight_v0_3_corrected_v0_2
PY="$STAGE/validation/build_and_validate_eight_v0_2.py"
test -f "$ZIP" && test -d data/corpus_structure/semantic_support/contracts/v0_3/policy || exit 1
unzip -l "$ZIP"  # confirm all paths begin with data/corpus_structure/semantic_support/expansion_preflight/v0_1/strict_contracts/eight_v0_3_corrected_v0_2/
unzip -n "$ZIP" -d "$(pwd -P)"
python3 "$PY" selftest --repo-root .
python3 "$PY" verify-inputs --repo-root .
python3 "$PY" materialize --repo-root .
python3 "$PY" validate --repo-root . --tag local --write-report
```

`verify-inputs` is read-only and runs the official prior owner-signoff validator, checks the exact frozen hashes and all original source/spec/facet bytes, and compares actual exemplar fields. `materialize` creates exactly eight versioned candidate JSONs and one candidate manifest, only inside the new stage directory. The `validate` step tests the resulting files against the actual frozen exemplar/policy/source and runs 243 synthetic deterministic checks. **If a command fails, do not proceed to SOL or freeze.**

If the builder says the output already exists, do **not** delete/overwrite it blindly. The generated candidates may already be under review. Use `validate` to inspect them or make a new version after reviewing any discrepancy.

## Transfer ONLY what SOL needs (no ZIP or old documentation)

Run on Mac after local PASS:

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
STAGE=data/corpus_structure/semantic_support/expansion_preflight/v0_1/strict_contracts/eight_v0_3_corrected_v0_2
FACETS=data/corpus_structure/semantic_support/expansion_preflight/v0_1/facet_calibration/eight_drafts_v0_1
rsync -avR \
  "./$STAGE/validation/build_and_validate_eight_v0_2.py" \
  "./$STAGE/reference_manifest_v0_2.json" \
  "./$STAGE/candidate_manifest_v0_2.json" \
  "./$STAGE/candidate_json/" \
  "./$FACETS/eight_theme_facet_owner_decisions_v0_1.md" \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

The original v0.4/v0.5 source files and frozen policy/contracts must already exist on SOL with their pinned hashes. `--portable` still verifies all of them, the strict exemplar, all eight generated candidate JSONs, and the actual transferred signed worksheet bytes; it skips only the earlier draft/spec files not needed on SOL.

Run on SOL:

```bash
cd /scratch/spande96/VideoAvatar || exit 1
STAGE=data/corpus_structure/semantic_support/expansion_preflight/v0_1/strict_contracts/eight_v0_3_corrected_v0_2
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
"$PYTHON" "$STAGE/validation/build_and_validate_eight_v0_2.py" validate --repo-root . --portable --tag sol --write-report
```

Return to your Mac terminal and fetch **only** SOL's JSON report:

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
STAGE=data/corpus_structure/semantic_support/expansion_preflight/v0_1/strict_contracts/eight_v0_3_corrected_v0_2
rsync -av \
  "spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/$STAGE/reports/results_sol.json" \
  "$STAGE/reports/"
python3 "$STAGE/validation/build_and_validate_eight_v0_2.py" compare --repo-root . --other-report "$STAGE/reports/results_sol.json"
```

Expected: `CROSS-MACHINE RESULT: PASS`. The script compares exact contract hashes, source hashes, policy/exemplar hashes, validator hash, owner worksheet hash, check counts/names and failure lists.

## What the tests *do* and *do not* establish

**Established when Mac and SOL pass:** correct exemplar-shaped JSON representation; source/owner pin integrity; one-facet Courage representation with no fabricated F2; deterministic required-coverage Boolean truth tables; synthetic six-label precedence checks for `INQUIRY` including exact quote/target/context gating; reproducibility of those tests across machines.

**Not established by this package:** passage-level entailment accuracy, inter-annotator agreement, held-out evaluation, proof of compatibility with every downstream consumer, or full retesting of every frozen policy combination beyond this test set. `C0/C1/C2` real passage retrieval and end-to-end workflow need separate later integration testing. The four frozen contracts and global policy are unchanged. No new freeze signoff is issued here.

**This is an unfrozen candidate package.** Only after independent Mac/SOL verification and downstream integration should separate per-theme freeze signoffs be prepared.
