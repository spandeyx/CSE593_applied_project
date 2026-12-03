# P1A v0.5.3 — Justice/Piety Step 3 reproducibility validation (v0.3)

**Status:** Validator package tested in a reconstructed repository. It is not an owner signoff or a freeze. Both Mac and SOL must run independently and the comparison must pass.

## Inputs checked

- Justice and Piety v0.3 candidate, its SHA manifest, and the **human-accepted** v0.1 calibration worksheet (exact bytes pinned).
- Frozen v0.3 global policy and previously frozen Rhetoric, Human Wisdom, and Epistemic contracts (exact pinned bytes + manifests).
- Original v0.4 and refined v0.5 candidate files, both the canonical `data/corpus_structure/themes/candidates/` files and the copies in this package's `source_basis/` directory; all must match pinned SHA-256 hashes.
- Exact definition and candidate identity, F1 and F2 `REQUIRED`, `F1 AND F2`, no `ONE_OF` or nondecisive facets, direction of the justice-to-piety question, provenance and worksheet acceptance.
- Frozen semantic-label precedence, context gate at C0/C1/C2 and six reason codes, evidence spans, the INQUIRY challenge restrictions, deterministic output records and workflow transitions.

**Limitations:** Literal-span validity proves substring existence in an authorized synthetic context, **not** that a passage philosophically entails a facet. This is not LLM or held-out evaluation. Context human-review triggers triggered by invalid evidence/semantic disagreement are represented by workflow tests, not an implemented inference pipeline.

## Safe installation on Mac

From a terminal on the Mac, run the following from the **actual project root**. Do not change `$HOME` or extract from within a theme folder.

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
pwd -P
BASE=data/corpus_structure/semantic_support/contracts/v0_3
test -d "$BASE/policy" && test -d "$BASE/themes" || { echo 'Wrong project root'; exit 1; }
ZIP="$HOME/Downloads/p1a_v0_5_3_justice_piety_step3_validator_v0_3_repo_install.zip"
test -f "$ZIP" || { echo "ZIP missing: $ZIP"; exit 1; }
unzip -l "$ZIP"
unzip -o "$ZIP" -d "$(pwd -P)"
python3 "$BASE/validation/validate_the_relationship_between_justice_and_piety_v0_3.py" --tag local
```

The ZIP contains **only** this validator, two `source_basis` JSONL snapshots, and this README. It does NOT include or overwrite frozen contracts, policy, the new candidate JSON, or the accepted worksheet.

If validation reports that canonical original candidate files are missing on the Mac, first inspect and restore them from the existing verified `source_basis` copies, without overwriting any existing files:

```bash
CANONICAL=data/corpus_structure/themes/candidates
SOURCE="$BASE/validation/the_relationship_between_justice_and_piety_v0_3/source_basis"
mkdir -p "$CANONICAL"
cp -n "$SOURCE/p1a_theme_candidates_v0.4_smoke.jsonl" "$SOURCE/p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl" "$CANONICAL/"
python3 "$BASE/validation/validate_the_relationship_between_justice_and_piety_v0_3.py" --tag local
```

Do not alter existing files just to force a PASS. Investigate any recorded failed check.

## Send only the required files to SOL

From the **Mac VideoAvatar root** after local PASS:

```bash
BASE=data/corpus_structure/semantic_support/contracts/v0_3
rsync -avR \
  "./$BASE/validation/validate_the_relationship_between_justice_and_piety_v0_3.py" \
  "./$BASE/validation/the_relationship_between_justice_and_piety_v0_3/source_basis/p1a_theme_candidates_v0.4_smoke.jsonl" \
  "./$BASE/validation/the_relationship_between_justice_and_piety_v0_3/source_basis/p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl" \
  "./$BASE/themes/the_relationship_between_justice_and_piety/p1a_v0_5_3_theme_facet_contract_the_relationship_between_justice_and_piety_v0_3.json" \
  "./$BASE/themes/the_relationship_between_justice_and_piety/p1a_v0_5_3_theme_facet_contract_the_relationship_between_justice_and_piety_v0_3.sha256" \
  "./$BASE/themes/the_relationship_between_justice_and_piety/the_relationship_between_justice_and_piety_manual_facet_calibration_v0_1.md" \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

This leaves the existing frozen global policy, Rhetoric, Wisdom, and Epistemic contracts untouched on SOL.

## Run on SOL

```bash
cd /scratch/spande96/VideoAvatar || exit 1
BASE=data/corpus_structure/semantic_support/contracts/v0_3
/home/spande96/.conda/envs/avatar-dapt-v01/bin/python \
  "$BASE/validation/validate_the_relationship_between_justice_and_piety_v0_3.py" --tag sol
```

## Compare on Mac

```bash
BASE=data/corpus_structure/semantic_support/contracts/v0_3
rsync -av \
  "spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/$BASE/validation/the_relationship_between_justice_and_piety_v0_3/results_sol.json" \
  "$BASE/validation/the_relationship_between_justice_and_piety_v0_3/"
python3 "$BASE/validation/validate_the_relationship_between_justice_and_piety_v0_3.py" \
  --tag local --compare "$BASE/validation/the_relationship_between_justice_and_piety_v0_3/results_sol.json"
```

`CROSS-MACHINE RESULT: PASS` requires both reports PASS with identical source/contract/policy hashes, validator SHA-256, check counts, test counts, check identities, reported failures, and frozen definition. `--tag` names the report only; it does **not** prove a run happened on SOL. Preserve original Mac/SOL terminal logs and reports for later freeze signoff.

## Expected test-package results (not yet Mac/SOL evidence)

- Structural/reference checks: **82/82 PASS**
- Global aggregation: **198**
- ONE_OF regression: **6**
- Workflow: **7**
- Inquiry aggregation: **9**
- Context reasons × levels: **18**
- Valid output records accepted: **27**
- Invalid records rejected: **41**

A PASS permits **separate human freeze signoff**. It does not make the Justice and Piety contract frozen.
