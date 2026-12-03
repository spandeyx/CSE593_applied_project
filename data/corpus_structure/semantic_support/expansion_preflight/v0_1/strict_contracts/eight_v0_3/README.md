# P1A Evidence v0.5.3 — Eight theme-facet contract candidates, v0.3 assembly stage

**Status: ASSEMBLED DRAFT JSONS / SCHEMA CERTIFICATION PENDING.** This package preserves the eight reviewed facet definitions, their signed-definition-review provenance, exact source identifiers, formulae, and the v0.3 frozen policy SHA-256. It **does not** claim that the eight JSON previews are already validated against the exact frozen strict schema, that the owner signed the facet worksheet, that full deterministic semantic aggregation passed, or that Mac–SOL reproducibility has run.

The precise frozen policy and exemplar contract bytes are **not bundled** here; they must be inspected on the real repository. The two Python scripts intentionally refuse to certify missing source/policy files. This prevents inventing strict-schema details.

## Files

- `candidate_json/*.CANDIDATE.json` — Eight **unfrozen v0.3 target-schema candidates**, built from the approved draft facets. Their field layout must be reconciled with the exact strict exemplar; **do not install them under `contracts/v0_3/themes/` yet**.
- `specs/*.json` — Eight hash-pinned, schema-independent assembly specifications preserving the original v0.4 definitions and the three approved replacements.
- `assembly_manifest_v0_1.json` — Source, facet-draft, candidate and frozen artifact SHA-256 references.
- `validation/validate_eight_strict_specs_v0_1.py` — Read-only integrity/coverage preflight; `--host-check` also verifies original source hashes, five frozen pins and **actual signed** facet decisions by delegating to the existing owner-signoff validator.
- `validation/probe_frozen_v0_3_schema_v0_1.py` — Read-only comparison of proposed JSONs with actual frozen Wisdom exemplar and policy. It prints missing/extra root and facet fields and identifies Courage as unresolved until a one-facet strict test is demonstrated.

## Critical architecture checkpoint: single-facet Courage

The source-approved replacement wording requires an inquiry into courage across varied situations *without reducing it to one kind of action*. F1 captures that entire requirement; making F2 simply restate the non-restriction would be spurious. Its `DIRECT_SUPPORT` Boolean obligation is **F1**. This is semantically coherent as a proposed formulation, but the strict v0.3 schema has not been shown to allow one decisive facet. **If it explicitly forbids one, do not silently invent F2 or modify the frozen policy.** Instead record the incompatibility and issue an amended, separately approved candidate/architecture decision.

## Install and inspect on Mac — only from the correct VideoAvatar root

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
BASE=data/corpus_structure/semantic_support/expansion_preflight/v0_1
ZIP="$HOME/Downloads/p1a_eight_strict_v0_3_contract_candidate_preflight_v0_1_repo_install.zip"
test -d "$BASE/facet_calibration/eight_drafts_v0_1" && test -f "$ZIP" || { echo 'Wrong root or ZIP missing'; exit 1; }
echo "Root: $(pwd -P)"
unzip -l "$ZIP"
unzip -n "$ZIP" -d "$(pwd -P)"
```

Run the local preflight (does not require signed owner decision; useful first):

```bash
STAGE="$BASE/strict_contracts/eight_v0_3"
python3 "$STAGE/validation/validate_eight_strict_specs_v0_1.py" --repo-root .
```

Expected: 8 specs, 8 preview JSONs, 30/30 Boolean required-facet combinations, and `SPEC PREFLIGHT: PASS — full strict-v0.3 schema compatibility not yet certified`.

### Require actual owner signoff and frozen SHA-256 integrity

```bash
python3 "$STAGE/validation/validate_eight_strict_specs_v0_1.py" --repo-root . --host-check
```

**If your earlier eight-facet owner form is unsigned, this must FAIL.** Review and personally complete the three owner fields in `eight_theme_facet_owner_decisions_v0_1.md`, then run the original `validate_eight_draft_calibration_v0_1.py --require-owner-signoff` before retrying. Do not copy or prefill a fabricated owner approval.

### Inspect exact frozen schema and Courage rule

```bash
python3 "$STAGE/validation/probe_frozen_v0_3_schema_v0_1.py" --repo-root .
```

Share the resulting **root-key, facet-key and policy-key** lines. This step is intentionally a report, **not** a schema PASS. It shows whether the eight previews lack fields required by the frozen v0.3 exemplar and whether a separate one-facet test is needed. No frozen JSON files are modified.

## Strict validation, SOL reproducibility and freezing (not yet done)

1. Reconcile candidate structures with the **actual** v0.3 frozen schema. Prohibit new/changed policy fields or unreviewed semantics; regenerate versioned candidate JSONs with fresh hashes if shape changes.
2. Run full schema, exact-source, context-gate, evidence-span, challenge-precedence, malformed-record, deterministic-aggregation, `ONE_OF` regression and workflow tests against **all eight**, plus an explicit one-facet Courage test (or a documented blocked outcome).
3. Execute the **same** completed validator on the Mac and SOL with identical inputs and compare full SHA-256 maps, validator hash, named checks, test counts, failures, and definitions. A report named `sol` by itself does not prove physical SOL execution.
4. Only after both actual runs PASS and reports match, prepare **eight separate** human freeze signoffs and scoped evidence snapshots, then freeze without touching the existing four contracts.

**Do not yet transfer this stage to SOL.** These previews are not schema-certified. Keeping them on Mac avoids clutter in `/scratch/spande96/VideoAvatar`.

## Scope

- All original v0.4/v0.5 records, three approved replacement candidates, eight existing calibration JSON/Markdown files, frozen global policy and four frozen contracts remain untouched.
- No original source passages were newly judged; synthetic coverage tests do **not** demonstrate philosophical entailment or held-out generalization.
- No files in this ZIP write to `contracts/v0_3/`.
