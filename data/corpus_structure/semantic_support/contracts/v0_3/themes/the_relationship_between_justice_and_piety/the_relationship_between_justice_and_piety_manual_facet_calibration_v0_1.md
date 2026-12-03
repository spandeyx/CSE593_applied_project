# P1A Evidence v0.5.3 — Relationship Between Justice and Piety: Manual Facet Calibration (DRAFT v0.1)

**Theme ID:** `the_relationship_between_justice_and_piety`  
**Source candidate ID:** `plato_euthyphro_jowett_gutenberg_1642__theme_batch_001__theme_cand_v04_02`  
**Work:** *Euthyphro*  
**Calibration status:** `HUMAN_ACCEPTED — FREEZE_CANDIDATE_PREPARATION — NOT_FROZEN`  
**Frozen global policy:** v0.3 · SHA-256 `d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d`  
**Review method:** Assess the **exact candidate definition alone**. Do not open Euthyphro target passages, previous support labels, model rationales, or outside interpretations to adjust this draft.

## Independent pre-review and provenance (not owner authorization)

**Assistant's technical pre-review date:** `2026-11-21`  
**Scope:** Definition-only pre-review using the exact original v0.4 and v0.5 JSONL records, draft v0.3-schema contract, and frozen global v0.3 policy bytes. The owner subsequently reviewed and explicitly accepted this calibration in conversation on `2026-11-21`. This records **theme-facet calibration acceptance only**; no passage evaluation, full Mac/SOL Step 3 validation, or contract freeze is asserted.

**Source integrity verified:**
- v0.4 file SHA-256: `45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1`
- v0.5 refined file SHA-256: `c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a`
- Frozen global policy v0.3 SHA-256: `d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d`
- The original candidate ID, label, source work, and definition agree exactly in v0.4/v0.5. Both keep `review_status = UNREVIEWED` and `structural_validation = STRUCTURALLY_VALID`.
- Draft precheck reproduced: `37/37` structural/reference checks, `27` synthetic inquiry/context scenarios, and `7` workflow scenarios passed. These are **not** philosophical or passage-level performance tests.

**Human-accepted semantic decision:** Accept F1 and F2 as two independently assessable `REQUIRED` inquiry facets, accept `F1 AND F2`, retain no `ONE_OF` group, and make no policy modifications. Recorded from the owner's explicit confirmation in conversation, `2026-11-21`; see Section H.

## A. Confirm exact original definition

> The question of whether piety is a subset of justice or a distinct moral domain, and whether actions that are just may or may not be pious.

This matches the v0.4 candidate and v0.5 refined record exactly. Both retain the source candidate's historical `UNREVIEWED` designation. The v0.4 candidate is `STRUCTURALLY_VALID`. The v0.5 **evidence refinement** reports two rationale-length issues; these are **not** approval or a change to the definition. This contract is `DEVELOPMENT_SET_INFORMED`, not held-out.

**Definition exact:** `[x] YES / [ ] NO`  
**Reason if NO:** `Not applicable. The definition agrees exactly with the original v0.4 and v0.5 candidate records.`

## B. Review F1 and F2 independently — ACCEPT / REVISE / REJECT

### F1 — Domain relationship between piety and justice (`REQUIRED`)

**Proposed wording:** The inquiry asks whether piety is a subset of justice or constitutes a distinct moral domain.

**Operational boundary:** Evidence must materially examine piety's domain-level relation to justice, including whether piety falls within justice or is distinguishable from it. The passage need not endorse exactly one answer or treat subset and distinctness as disjoint possibilities. A bare joint mention of piety and justice is insufficient.

Reviewer questions:
1. Does F1 faithfully capture the inquiry into piety as a **subset of justice versus a distinct moral domain**, without demanding either answer?
2. Does it allow a meaningful discussion of the relation without assuming the two possibilities are necessarily disjoint or mutually exclusive?
3. Is F1 separately assessable from how particular just actions are classified as pious or not?
4. Does it exclude a passage that merely mentions the two concepts without discussing their relationship?

**Decision:** `ACCEPT` *(accepted by owner after assistant pre-review)*  
**Reason / exact replacement if revised:** F1 reproduces the first question in the source definition: the domain-level relation of piety to justice. It requires substantive examination of that relation without demanding the subset answer, the distinct-domain answer, or strict mutual exclusivity. The operational boundary correctly rejects a bare joint mention. F1 is independently assessable from the classification of just actions in F2; no replacement wording is needed.

### F2 — Are just actions necessarily pious? (`REQUIRED`)

**Proposed wording:** The inquiry asks whether being a just action necessarily makes an action pious, or whether just actions may differ as to piety.

**Operational boundary:** Evidence must materially address the action-level implication from a just action to its piety, or the possibility of just actions being pious or not. The passage need not produce separate examples of both types or settle the question. A bare claim that an act is just or pious without examining the relation is insufficient.

Reviewer questions:
1. Does F2 reflect the **direction of implication from just action to piety**, rather than quietly reversing it?
2. Can material inquiry into *whether* a just action is pious support this facet without proving a final positive or negative answer?
3. Would requiring examples of both just-and-pious and just-but-not-pious acts add an unsupported condition?
4. Does F2 remain independently testable from the abstract subset/domain relationship in F1, even if the same span can substantively address both?

**Decision:** `ACCEPT` *(accepted by owner after assistant pre-review)*  
**Reason / exact replacement if revised:** F2 reproduces the second question, asking whether being just suffices for an action to be pious or whether just actions can differ in piety. It preserves the crucial direction **just action → pious?**, not the converse **pious → just**. The inquiry need not settle an answer or provide examples of both action types. A merely descriptive mention of a just or pious action is insufficient; no replacement wording is needed.

## C. Review full-support formula and possible alternatives

**Proposed formula:** `F1 AND F2` — two `REQUIRED` facets.  
**Proposed ONE_OF groups:** `NONE`.

Questions to decide:
- The definition joins **two distinct questions with “and.”** Is both-question coverage required for `DIRECT_SUPPORT`?
- In “subset of justice **or** distinct moral domain,” are the alternatives **possible answers** to F1, not two substitutable proof obligations?
- In “may **or may not** be pious,” are the alternatives **possible outcomes** for just actions, not a policy-level `ONE_OF` group?
- Would using F1a/F1b as answer-alternative `ONE_OF` members risk failing to recognize an inquiry that discusses the options without adopting either answer?
- Do F1 and F2 need genuinely independent evidence *meaning*, even when they may share an authorized literal span?

**Formula decision:** `ACCEPT` *(accepted by owner after assistant pre-review)*  
**No-ONE_OF decision:** `ACCEPT` *(accepted by owner after assistant pre-review)*  
**Reason / alternative logical formula if revised:** The definition joins two distinct questions with **and**; therefore full definition coverage requires substantive, grounded support for both F1 and F2. The two phrases containing **or** are possible answers to their respective inquiries, not optional ways to meet distinct evidentiary obligations. `F1 AND F2` and `ONE_OF: NONE` preserve this distinction. The same exact source span may support both facets only if it independently establishes each one. A discussion of either answer without concluding can support the relevant inquiry facet.

## D. Review INQUIRY support vs. challenges

Under frozen global policy v0.3, for an `INQUIRY`, facet relations are `SUPPORTED` and `NOT_ESTABLISHED` only. `CHALLENGED` is not an available facet status. `CHALLENGES` arises only from an explicit **theme-level challenge to a necessary framing/presupposition** supported by exact authorized text.

Hypothetical probes (not Plato passages):
- “Piety belongs within justice” substantively bears on F1; it is **not** a `CHALLENGES` label just because another answer differs.
- “Piety is distinct from justice” can substantively bear on F1; again, answer disagreement is **not** a theme-level challenge.
- “A just action need not always be pious” substantively bears on F2; it is **not** itself `CHALLENGES`.
- “Justice and piety” as isolated words establishes neither facet.
- “The inquiry into any relation between justice and piety is meaningless because the categories cannot even be compared” *might* challenge the required framing, but `CHALLENGES` still needs explicit, context-grounded evidence and careful human audit.

**Decision on challenge and support boundaries:** `ACCEPT` *(accepted by owner after assistant pre-review)*  
**Reason / replacement if needed:** Under the frozen policy, this is an `INQUIRY`, so neither F1 nor F2 can be facet-level `CHALLENGED`. Discussing or rejecting one possible answer may still support its inquiry facet. `CHALLENGES` needs an explicit, exact-span-grounded **theme-level** attack on a framing or presupposition necessary for the inquiry, not a negative phrase or missing support. The last hypothetical probe is only a candidate for such a challenge and requires the specific challenged target and context to be established; it is not automatically a challenge.

## E. Guard against overclaiming

Confirm the draft does **not** require:

- [x] A fixed answer on whether piety is part of justice.
- [x] A fixed answer on whether all just actions are pious.
- [x] Strict logical exclusivity between “subset” and “distinct domain.”
- [x] A claim that piety and justice are wholly unrelated or mutually disjoint.
- [x] Separate examples of both possible just-action classifications.
- [x] The converse implication from piety to justice as an extra independent requirement.
- [x] A divine-command theory, particular gods, a specific speaker, or a specific episode.
- [x] Keyword matches without substantive textual engagement.

**Exclusion decision:** `ACCEPT` *(accepted by owner after assistant pre-review)*  
**Reason / any overclaim found:** All eight exclusions correctly prohibit conclusions or requirements not contained in the definition. In particular, the draft does not presume **pious → just** to be identical to **just → pious**, does not demand either possible answer or particular examples, and does not import a divine-command framework. No overclaim found in these draft facets or scope notes.

## F. Frozen-policy compatibility review

Check each only if it is true of this draft and the **actual frozen v0.3 policy**:

- [x] Theme type is `INQUIRY`, not `PROPOSITION`.
- [x] F1/F2 use only `SUPPORTED` and `NOT_ESTABLISHED`.
- [x] `CHALLENGES` remains **theme-level** and targets framing/presupposition, not an alternative answer.
- [x] Both required facets need authorized exact evidence spans when `SUPPORTED`.
- [x] One span may ground both facets only if both are independently established by its content.
- [x] `CONTEXT_REQUIRED` requires indispensable missing discourse, exactly one frozen reason code, and empty facet judgments.
- [x] C0 → C1 → C2 escalation and `HUMAN_REVIEW` behavior remain unchanged.
- [x] The deterministic six-label precedence is unchanged; LLM cannot override it.
- [x] `ONE_OF` is not added solely because the definition contains “or.”
- [x] Provenance is `DEVELOPMENT_SET_INFORMED`, not unseen held-out.
- [x] Human approval and freeze state remain external to the hashed contract JSON.

**Global-policy change needed?** `NO` *(accepted by owner after assistant pre-review)*  
**If YES, explain a genuine structural incompatibility:** `Not applicable. Each of the eleven statements was cross-checked against the exact frozen global-policy v0.3 artifact and the draft contract; no structural conflict was identified.`

## G. Hypothetical coverage (no Plato passages)

Assume `context_sufficiency = SUFFICIENT` and no theme-level challenge unless stated:

| Context sufficiency | F1 | F2 | Theme-level challenge | Relevance (when needed) | Expected final label |
|---|---|---|---|---|---|
| SUFFICIENT | SUPPORTED | SUPPORTED | ABSENT | — | `DIRECT_SUPPORT` |
| SUFFICIENT | SUPPORTED | NOT_ESTABLISHED | ABSENT | — | `QUALIFIED_SUPPORT` |
| SUFFICIENT | NOT_ESTABLISHED | SUPPORTED | ABSENT | — | `QUALIFIED_SUPPORT` |
| SUFFICIENT | NOT_ESTABLISHED | NOT_ESTABLISHED | ABSENT | RELATED | `RELATED_ONLY` |
| SUFFICIENT | NOT_ESTABLISHED | NOT_ESTABLISHED | ABSENT | UNRELATED | `NO_SUPPORT` |
| SUFFICIENT | SUPPORTED | SUPPORTED | PRESENT | — | `CHALLENGES` |
| SUFFICIENT | NOT_ESTABLISHED | SUPPORTED | PRESENT | — | `CHALLENGES` |
| CONTEXT_REQUIRED | *(no judgments)* | *(no judgments)* | null | null | `CONTEXT_REQUIRED` |

For the final row, `facet_judgments` must be an **empty list**, not two facet judgments marked as `CONTEXT_REQUIRED`. A negative answer to F1 or F2 does not, by itself, constitute `CHALLENGES`.

**Hypothetical-table decision:** `[x] YES / [ ] NEEDS CORRECTION` *(accepted by owner after assistant pre-review)*  
**Notes / exact row if correction needed:** All eight abstract rows follow frozen precedence when interpreted with the stated assumptions. Both facets supported gives `DIRECT_SUPPORT`; one gives `QUALIFIED_SUPPORT`; neither depends on relevance; an explicit valid theme-level challenge overrides support; and indispensable missing context takes priority, with **empty** facet judgments and exactly one allowed reason code. These are synthetic states, not empirical passages.

## H. Final human calibration decision — not freeze authorization

- [x] `ACCEPT_DRAFT_AS_WRITTEN`
- [ ] `ACCEPT_WITH_REVISIONS`
- [ ] `REJECT_AND_REDESIGN`

**Assistant pre-review recommendation:** `ACCEPT_DRAFT_AS_WRITTEN` — confirmed by owner review on `2026-11-21`; no revision proposed.  
**Human-owner decision:** `ACCEPT_DRAFT_AS_WRITTEN`  
**Reviewer:** `Sarthak Pandey`  
**Review date (owner confirmation):** `2026-11-21`  
**Comments (assistant-prepared rationale, accepted by owner in conversation):** Both inquiry facets faithfully track the two clauses of the exact source definition. The direct-support formula `F1 AND F2` and absence of `ONE_OF` reflect separate inquiry requirements, not an imposed philosophical answer. All eight scope exclusions, eleven frozen-policy checks, and eight hypothetical aggregation rows are consistent. No change to frozen policy or previous contracts is needed. Original candidate status remains `UNREVIEWED`, and this work is `DEVELOPMENT_SET_INFORMED`. **The owner accepted this definition-side calibration in conversation on 2026-11-21; this is not permission to freeze.**

**Human acceptance record:** The owner stated “I approve the Justice and Piety calibration as written” in conversation on `2026-11-21`. Sections A–G were accepted without semantic revisions. The original source candidate remains `UNREVIEWED` as historical provenance. Separate Mac/SOL validation and a subsequent explicit freeze-signoff are still required.

Acceptance at this stage authorizes preparing the separately versioned freeze-candidate JSON without substantive revisions. It **does not freeze the contract**. Mac/SOL validation and a separate human freeze signoff follow later. The frozen global policy, Rhetoric, and Wisdom artifacts, along with the existing Epistemic contract and any freeze evidence, remain unchanged.
