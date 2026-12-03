# P1A v0.5.3 — Epistemic Basis of Advice v0.3 — Step 3

**Scope:** full structural, SHA-256, source/provenance, deterministic aggregation, workflow,
output-record and synthetic test validation of the *PROPOSITION* freeze candidate.
**Not in scope:** human philosophical correctness, live passage adjudication, LLM accuracy,
held-out evaluation, and approval/freezing. The existing global policy, Rhetoric and Wisdom
contracts are read-only inputs.

## Prerequisites

Run all commands from the `VideoAvatar` repository root. The existing v0.3 global
policy, the frozen Rhetoric and Wisdom contracts, the Epistemic v0.3 candidate JSON
and `.sha256`, and the **corrected, accepted**
`epistemic_basis_of_advice_manual_facet_calibration_v0_1.md` must already be present.

Both canonical source JSONL files must exist in
`data/corpus_structure/themes/candidates/` on **both machines**. The validator package
also contains exact SHA-256-pinned snapshots under `validation/epistemic_basis_of_advice_v0_3/source_basis/`.
For reproducibility, neither source is optional: missing files cause a clear FAIL
rather than a machine-dependent difference in check counts.

## Local validation (Mac)

```bash
unzip -o "$HOME/Downloads/p1a_v0_5_3_epistemic_step3_validator_v0_3_repo_install.zip" -d .
BASE=data/corpus_structure/semantic_support/contracts/v0_3
python3 "$BASE/validation/validate_epistemic_basis_of_advice_v0_3.py" --tag local
```

Expected with complete matching inputs: `Validation: PASS`, `71/71` structural
checks, 198 global aggregation states, 6 ONE_OF cases, 7 workflows, 55 exhaustive
three-facet PROPOSITION states, 18 context cases, 73 valid synthetic records, and
43 invalid synthetic records correctly rejected.

Output: `validation/epistemic_basis_of_advice_v0_3/results_local.json` and
`report_local.md`.

## If canonical source JSONL files are missing on the Mac

Only if validation identifies either canonical source as missing, from the project root:

```bash
BASE=data/corpus_structure
mkdir -p "$BASE/themes/candidates"
cp -n "$BASE/semantic_support/contracts/v0_3/validation/epistemic_basis_of_advice_v0_3/source_basis/"*.jsonl \
  "$BASE/themes/candidates/"
```

Then rerun. Never overwrite an existing candidate source with a different hash;
investigate any discrepancy instead.

## Transfer only the necessary inputs to SOL

From the **Mac repository root**, after local PASS:

```bash
BASE=data/corpus_structure/semantic_support/contracts/v0_3
rsync -avR \
  "./$BASE/validation/validate_epistemic_basis_of_advice_v0_3.py" \
  "./$BASE/validation/epistemic_basis_of_advice_v0_3/source_basis/p1a_theme_candidates_v0.4_smoke.jsonl" \
  "./$BASE/validation/epistemic_basis_of_advice_v0_3/source_basis/p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl" \
  "./$BASE/themes/epistemic_basis_of_advice/p1a_v0_5_3_theme_facet_contract_epistemic_basis_of_advice_v0_3.json" \
  "./$BASE/themes/epistemic_basis_of_advice/p1a_v0_5_3_theme_facet_contract_epistemic_basis_of_advice_v0_3.sha256" \
  "./$BASE/themes/epistemic_basis_of_advice/epistemic_basis_of_advice_manual_facet_calibration_v0_1.md" \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

No existing global-policy, Rhetoric, or Wisdom files are transferred or modified.
The source JSONL files already exist in SOL's canonical source directory.

## SOL validation

```bash
cd /scratch/spande96/VideoAvatar
BASE=data/corpus_structure/semantic_support/contracts/v0_3
/home/spande96/.conda/envs/avatar-dapt-v01/bin/python \
  "$BASE/validation/validate_epistemic_basis_of_advice_v0_3.py" --tag sol
```

This creates `results_sol.json` and `report_sol.md` under the same validation folder.

## Fetch and compare on Mac

```bash
BASE=data/corpus_structure/semantic_support/contracts/v0_3
rsync -av \
  "spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/$BASE/validation/epistemic_basis_of_advice_v0_3/results_sol.json" \
  "$BASE/validation/epistemic_basis_of_advice_v0_3/"
python3 "$BASE/validation/validate_epistemic_basis_of_advice_v0_3.py" \
  --tag local \
  --compare "$BASE/validation/epistemic_basis_of_advice_v0_3/results_sol.json"
```

`CROSS-MACHINE RESULT: PASS` requires both reports to say PASS, matching exact
input hashes (including worksheet), identical validator-script SHA-256, check lists,
check counts, deterministic test counts and failed-check lists. The comparison does
not assert authentication of machine identity; `--tag` is only the report suffix.

If results differ, inspect the report `sha256`, `validator_sha256`,
`check_counts`, and `failed_checks`. Do not adjust counts or edit JSON reports
by hand. Rerun validations after rectifying the input discrepancy.

## Scientific boundaries

- `CHALLENGED` is permitted on F1/F2/F3 and takes precedence over support, subject
  to sufficient context and authorized exact evidence spans.
- `CONTEXT_REQUIRED` is reserved for indispensable local discourse, with one of
  six reason codes and C0/C1/C2 workflow escalation.
- Literal evidence-span checks verify textual presence **only**: they cannot prove
  a model's philosophical interpretation or correct entailment.
- The contract remains `DEVELOPMENT_SET_INFORMED`.
- Step 3 PASS makes this candidate eligible for **separate human freeze signoff**;
  Step 3 by itself does not freeze any artifact.
