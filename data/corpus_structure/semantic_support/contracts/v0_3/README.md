# P1A Evidence v0.5.3 — v0.3 Rebuilt Freeze-Candidate Package

## Purpose

This is the rebuilt v0.3 package based on:

- the completed manual facet-calibration worksheet; and
- the audited v0.2 rhetoric contract.

It deliberately separates the system into:

1. a reusable **global semantic-verification policy**; and
2. a lightweight **rhetoric theme-facet contract** that references the exact global-policy SHA-256.

The two JSON artifacts are independently hash-addressed and independently signed.

## Validation

**Overall status:** `PASS`

- Global policy SHA-256: `d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d`
- Rhetoric contract SHA-256: `16e4901cf72ccf225f8d5f252c638828af9a69847a7c450e2d1669b888b3c674`
- Aggregation states tested across `INQUIRY` and `PROPOSITION`: **198**
- Aggregation failures: **0**
- ONE_OF group tests: **6**
- ONE_OF failures: **0**
- Workflow transitions tested: **7**
- Workflow failures: **0**

## Corrections carried forward from the v0.2 audit

- Mutable approval/freeze status is not stored inside the hashed JSON artifacts.
- The rhetoric contract is truthfully marked `DEVELOPMENT_SET_INFORMED`.
- The manual v0.1 review is separately recorded as passage-blind at review time.
- `CONTEXT_REQUIRED` has machine-checkable field invariants.
- `CONTEXT_ESCALATION_REQUIRED` exists between context insufficiency and human review.
- `RELATED` / `UNRELATED` are operationally defined.
- `INQUIRY` challenge handling is theme-level rather than facet-level.
- `PROPOSITION` challenge behavior is separately defined and tested.
- F3 uses the approved method-only revision.
- Direct support remains `F1 AND F2 AND F3 AND (F4a OR F4b)`.

## Freeze process

These files are **freeze-ready**, but human approval is not fabricated.

1. Review `policy/global_policy_freeze_signoff_v0_3.md`.
2. If accepted, change `Global-policy decision` to `APPROVE_AND_FREEZE`.
3. Review `themes/rhetoric_vs_other_arts_in_function_and_scope/rhetoric_theme_contract_freeze_signoff_v0_3.md`.
4. If accepted, change `Theme-contract decision` to `APPROVE_AND_FREEZE`.
5. Re-run `validation/validate_p1a_v0_5_3_v0_3.py`.
6. Verify both SHA-256 values are unchanged.
7. Store the completed signoff files beside the artifacts on SOL and make the approved JSON, SHA, validation report, and completed signoff files read-only.
8. Record both hashes in every downstream v0.5.3 run.

## Design-stop rule

After both v0.3 artifacts are approved:

- do not reopen the global policy because of one surprising passage;
- log passage-level failures first;
- reopen the global policy only for a genuine structural contradiction, an unrepresentable required label/state, or a repeated policy-level failure across at least three development items.

## Next phase

Build three additional theme contracts against the frozen global policy:

1. a structurally different `INQUIRY`;
2. a `PROPOSITION`;
3. a theme with alternative or conditional structure.

If those three fit without changing the global policy, declare the contract architecture stable, build the remaining development-theme contracts, implement passage-level inference, and run the existing 41-item development regression set.
