# P1A Evidence v0.5.3 — Eight-contract pre-freeze technical audit (v0.1)

**Scope:** Read-only inspection of the actual eight-contract candidate **builder/validator v0.2** supplied in `p1a_eight_strict_v0_3_corrected_v0_2_repo_install.zip`, its reference manifest and eight schema-aligned reference JSONs, plus the user-reported Mac–SOL comparison output. This is a **technical audit in progress**, not a freeze signoff or a certification of real passage-level semantics.

## A. What can be established now

1. **Earlier human approval exists, but has a limited scope.** The owner calibration field explicitly says `APPROVE_ALL_EIGHT_FACET_DRAFTS_FOR_CONTRACT_PREPARATION`. It approves draft facets and the Courage one-facet design conditionally; it does not identify/approve exact final contract file SHA-256 values for freezing.
2. **Eight contract candidates exist** under `strict_contracts/eight_v0_3_corrected_v0_2/candidate_json/`. The supplied builder checks each file against the candidate manifest and the frozen global policy and original source hashes; it also checks the actual owner worksheet hash.
3. **Reproducibility of the existing test suite was demonstrated** by the user-shared `CROSS-MACHINE RESULT: PASS` message, reporting matching candidate, validator and owner hashes, check names and failures on Mac/SOL.
4. The supplied `build_and_validate_eight_v0_2.py` defines a *local synthetic model*, `classify_inquiry`, and a substring-based `literal_quote` helper in `synthetic_tests()`. This establishes the tested synthetic conditions, not execution by every downstream P1A reader or full exact-span-source-id semantics.
5. The Courage contract uses one required F1, one O1 pointing to F1, and `direct_support_formula: F1`; no fabricated F2 was added. Its acceptance by a generic downstream consumer remains to be demonstrated.

## B. What remains unproved before claiming an end-to-end technical integration PASS

- **Actual consumer acceptance:** Identify each active *generic* P1A contract loader / reader / semantic-label aggregator. Record its code version and demonstrate that all eight candidates (including Courage with only F1) load without special-casing. A **theme-specific old validator** is not a generic consumer and need not accept a different theme ID.
- **Context lifecycle:** Exercise real C0/C1/C2 retrieval/escalation, indispensable context gating, required `context_reason_code`, and deferral to `CONTEXT_REQUIRED` when appropriate. Running the builder's local `context_missing=True` Boolean branch is not a substitute for invoking that production pathway.
- **Exact evidence:** Use a real authorized passage record with stable span IDs and exact string quotations; reject mismatches and unsupported assertions; verify that the output's claim is sourced to a specific approved span. Mere substring membership in illustrative text does not prove end-to-end exact-span implementation.
- **CHALLENGES:** For INQUIRY, show that disagreement with a *possible answer* is not sufficient, while an explicitly span-supported challenge to a necessary inquiry framing, with a target, is recognized; context gate must still take precedence when indispensable context is missing.
- **Semantic label precedence:** Confirm the actual consumer returns the frozen six labels in the frozen precedence order; test direct, partial, related-only, no support, theme-level challenge, and context required.
- **Courage:** Direct support on supported F1, no direct support when F1 is absent, no F2 requirement; reject any facet-level `CHALLENGED` for INQUIRY.

These are **integration fixtures**, not held-out semantic accuracy evaluation. The latter remains a later phase.

## C. Freeze design without redundant human calibration

**Recommendation: one consolidated owner freeze-authorization worksheet** with eight explicit contract IDs, exact byte SHA-256 values, agreed scope, and one dated signature. This is not another eight separate philosophical-calibration review.

After authorization, a **machine-generated attestation for each of eight contracts** should record the contract's SHA-256, global policy SHA-256, owner signoff digest, validator and Mac/SOL report identities, and freeze action. Generate them with a guard that refuses missing approval, hash mismatch, absent integration evidence, or repeat freezing.

Do **not** call a candidate `FROZEN` solely because the facet calibration owner worksheet was signed or its synthetic regression returned PASS. Preserve all existing frozen policy/four contract bytes.

## D. Status decision

- **Candidate hashes, source/provenance, owner-approved draft and Mac/SOL synthetic reproducibility:** reported/verified to the extent supported by the prior tool and screenshots; run attached read-only audit on actual Mac to recheck live bytes.
- **Generic consumers and end-to-end context/quote integration:** **NOT YET VERIFIED**, because the actual Mac repository's active consumer implementations and execution traces are not available in this audit environment.
- **Freeze readiness:** **BLOCKED_PENDING_RUNTIME_INTEGRATION_EVIDENCE**. Do not create owner freeze authorization until that gate is settled.

The read-only audit script explicitly reports this partial result instead of silently treating synthetic validation as full integration.
