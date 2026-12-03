# Epistemic Basis of Advice v0.3 — Presignoff technical audit

## Purpose

This package addresses the outstanding technical notes in the pre-signoff worksheet. It does **not** modify any contract, frozen policy, original Step 3 results, or Step 4 signoff. It does **not** approve or freeze anything.

## Install and run from Mac VideoAvatar repository root

```bash
unzip -o "$HOME/Downloads/p1a_epistemic_presignoff_technical_audit_v0_3_repo_install.zip" -d .
python3 data/corpus_structure/semantic_support/contracts/v0_3/validation/audit_epistemic_presignoff_v0_3.py
```

The audit reads the actual repository's frozen policy, rhetoric and wisdom contracts; the Epistemic candidate/manifest; v0.4/v0.5 source files; corrected accepted worksheet; and both Step 3 JSON reports (`results_local.json`, `results_sol.json`). It verifies SHA-256s, source/definition identity, policy/context/evidence/challenge semantics, F1/F2/F3 and the AND formula, provenance, 71 individual checks per machine, validator SHA, worksheet hash, and complete report comparisons. It **writes no files**.

Expected on the correct repository with matching reports:

```text
TECHNICAL AUDIT: PASS
57/57 technical checks passed
OWNER SIGNOFF: NOT PERFORMED BY THIS SCRIPT
```

If the audit reports a failure, investigate the named missing/mismatching input; don't sign or freeze in the presence of failures. The local validation results and SOL results must be the *actual* machine-generated files, not simulated or freshly fabricated copies.

## After technical PASS

Read the separate `..._audited_precheck.md` which records independent technical findings and remaining owner decisions. Then **personally** review and complete the 14 checkboxes and owner confirmation in the existing `epistemic_basis_of_advice_theme_contract_freeze_signoff_v0_3.md`. Do not rename or substitute the audited precheck for the owner-signoff artifact.

If all is genuinely approved, run the **already installed** finalizer in verification-only mode before `--freeze`, then carry out the established SOL sync/freeze procedure. Preserve the worksheet review date `20-11-2026` exactly. Use the *actual* date when signing the separate freeze form.

## Scope and limits

The audit program was tested in a **reconstructed repository** with two locally generated test reports labeled local and sol, including a deliberate mismatch test. This verifies the audit program's behavior, **not** the user's two machines. Running the checker on the real Mac repository and downloaded SOL report closes the outstanding JSON-level verification gap. Cross-machine report matching establishes consistency, not cryptographically attested machine provenance. This review does not establish passage-level LLM accuracy, philosophical truth or held-out generalization.
