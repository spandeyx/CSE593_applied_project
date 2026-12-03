# P1A v0.5.3 — Rules and guidelines for reviewing the eight facet drafts

**Scope:** Only definition-side facet calibration. No passage-level semantic evaluation, strict v0.3 final contract, schema change, Mac/SOL reproducibility claim or freeze is being approved here. These rules were applied to the existing eight draft JSONs and Markdown worksheets. All eight original v0.4/v0.5 records and the previously approved five-unchanged/three-replacement definitions remain intact.

## 1. What you must review, in order

1. Read `eight_theme_facet_calibration_index_v0_1.md` to locate all eight themes and formulas.
2. For each theme, compare the `original_candidate_definition_exact` and `active_definition_exact` from `p1a_facet_calibration_draft_<theme>_v0_1.json` with Sections A and B of its `facet_calibration_<theme>_v0_1.md`. Three use separately versioned, approved definition **wording**; the other five preserve the original. Do not silently substitute wording or retrospectively rewrite the v0.4/v0.5 source records.
3. Inspect the `proposed_theme_type`, each facet's name, precise statement and operational boundary, all four reviewer questions for each facet, the full-support formula, alternative and nondecisive groups, overclaim exclusions, and the hypothetical edge cases.
4. Read the matching independent analyst reasoning in `eight_theme_facet_owner_decisions_v0_1.md`. These checked options are suggestions, **not owner authorization**. Disagreeing with even one theme means changing its checked option to `ACCEPT_WITH_REVISIONS` or `REJECT_AND_REDESIGN`, supplying the exact reason, and keeping the overall owner approval pending.

## 2. Fixed review tests (apply to every proposed facet)

**A — Definition fidelity.** Does the facet follow from the *active* definition without importing another topic, changing implication direction, making a speculative assumption mandatory, or requiring a preferred philosophical conclusion?

**B — Independent verifiability.** Can support for this facet be judged independently from the other proposed facets? Do not split one requirement into synonyms; do not merge two genuinely separate obligations merely to shorten the formula.

**C — Boundary test.** Does the operational boundary reject keyword-only coincidences, isolated examples, incorrect converse implications, and unrelated neighboring themes? It must not exclude passages that genuinely bear on the original question.

**D — Evidence sufficiency in principle.** Could a later exact, authorized text span establish this facet with adequate context? Do not claim any span was checked during this review, and do not demand that the passage announce the “correct answer”.

**E — Theme type.** `INQUIRY` is appropriate when the theme is an investigation/question and does not entail endorsing one conclusion. Do not label a facet `CHALLENGED` within an `INQUIRY`: under the frozen v0.3 policy, `CHALLENGES` is reserved for an explicit, grounded theme-level challenge to necessary framing, not disagreement with a possible answer. A change to `PROPOSITION` needs a substantive separate human review and cannot be assumed by the draft validator.

**F — Coverage formula.** Every `REQUIRED` facet must be `SUPPORTED` for `DIRECT_SUPPORT`; missing one can yield `QUALIFIED_SUPPORT` only when something decisive is supported and context is sufficient. `ONE_OF` denotes *interchangeable evidence obligations* rather than the word “or” inside a question. `NONDECISIVE` facets are used only if justified by the definition. Neither feature should be inserted for cosmetic consistency.

**G — Context and contradiction.** Frozen label precedence, exact-span requirements, C0/C1/C2 context escalation, reason-code rules and workflow states remain unchanged. `CONTEXT_REQUIRED` takes precedence when indispensable context is missing. Do not claim semantic accuracy from deterministic synthetic examples alone.

**H — Counterexamples and overlaps.** Verify that the theme's synthetic boundary case genuinely fails its full-support formula. Check neighboring themes for overlap, but do not require passages to belong to only one theme.

**I — Provenance.** All eight drafts remain `DEVELOPMENT_SET_INFORMED`, `NOT_PERFORMED` for passage evaluation, and `NOT_ELIGIBLE` for freezing; no held-out or LLM accuracy claim is permitted.

## 3. Special Courage rule

The `courage_as_multifaceted_quality` definition has one proposed decisive facet (`F1`): examining courage across multiple types of circumstance without restricting it to a single type of act. This is **philosophically defensible as one independently testable obligation**. Do not invent a redundant F2. However, the strict v0.3 schema and deterministic validator for a **single-facet contract have not yet been established to pass**. A checked `ACCEPT_ONE_FACET_SUBJECT_TO_SCHEMA_VALIDATION` explicitly accepts the design *conditionally* and requires the next phase to check minimum facet count, formula parsing, partial-support reachability and expected inference behavior. Failure at that stage blocks this theme's strict contract until separately resolved.

## 4. Exact owner decision semantics

- `ACCEPT_DRAFT_AS_WRITTEN`: the named theme type, facets, roles, boundaries and formula need no definition-side revisions. This does **not** certify strict schema compliance or evidence performance.
- `ACCEPT_WITH_REVISIONS`: one or more changes are essential. Specify the exact affected facet/formula/boundary and why, and keep combined approval pending. Produce a separately versioned corrected draft before signing.
- `REJECT_AND_REDESIGN`: the proposed structure fails materially; do not treat the draft as approved or generate a strict contract from it.

Only if you personally agree with **all eight** analyst recommendations and acknowledge the conditional single-facet Courage design, set the three owner fields in `eight_theme_facet_owner_decisions_v0_1.md`:

```text
**Owner overall decision:** `APPROVE_ALL_EIGHT_FACET_DRAFTS_FOR_CONTRACT_PREPARATION`
**Owner full-name confirmation:** `Sarthak Pandey`
**Owner signoff date (YYYY-MM-DD):** `ACTUAL_SIGNING_DATE`
```

Use the real date of signing; do not copy an earlier review's date. If any theme needs correction, keep the combined signoff `PENDING`.

## 5. Verification without modifying frozen files

The repository's existing read-only `validate_eight_draft_calibration_v0_1.py` checks the underlying source data, signed definition review, pinned draft and worksheet hashes, and the editable owner sheet's decision states. It **does not prove the philosophical judgments**. Run normal preflight first, and `--require-owner-signoff` only after actually signing. The pre-reviewed sheet is the *only* existing editable file intentionally changed by installing this package; no prior source, draft JSON, individual worksheet, frozen policy, or signed definition review may be overwritten.
