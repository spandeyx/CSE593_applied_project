# P1A Evidence v0.5.3 — Epistemic Basis of Advice: Manual Facet Calibration (DRAFT v0.1)

**Theme ID:** `epistemic_basis_of_advice`  
**Source candidate ID:** `plato_laches_jowett_gutenberg_1584__theme_batch_001__theme_cand_v04_02`  
**Work:** *Laches*  
**Draft status:** **HUMAN REVIEW COMPLETED — DRAFT ACCEPTED / NOT FROZEN**  
**Frozen global policy:** v0.3, SHA-256 `d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d`  
**Review method:** Use the exact candidate definition alone. **Do not consult target Laches passages, previous passage labels, model-generated support rationales, or external philosophical commentary to adjust the facets at this stage.**

## A. Verify the exact original definition

> The requirement that sound judgment in matters of education and character must be grounded in personal knowledge, not mere opinion or majority consensus.

This is copied byte-for-byte from the v0.4 candidate record and preserved in the v0.5 evidence-refined record. `structural_validation = STRUCTURALLY_VALID`; `review_status = UNREVIEWED`. The latter is historical candidate provenance, **not** approval or rejection of this proposed contract. This theme is `DEVELOPMENT_SET_INFORMED` because of earlier project exposure. The assistant preparing this draft also examined v0.5 model-generated evidence-refinement metadata; therefore this is **not** claimed to be a blind contract-construction exercise. The human reviewer should still assess the definition alone.

**Definition verified:** `[x] YES / [ ] NO`  
**Notes if NO:** `______________________________________`

## B. Review each proposed facet — choose ACCEPT / REVISE / REJECT

### F1 — Personal knowledge grounds sound judgment (`REQUIRED`)

**Proposed wording:** Sound judgment in matters of education and character must be grounded in the judging or advising person's own relevant knowledge.

**Operational boundary:** The requirement is about a basis for sound judgment, not a merely descriptive claim that someone possesses knowledge. Personal knowledge denotes knowledge actually possessed by the person judging or advising; it does not automatically require firsthand sensory experience, a formal qualification, or knowledge of every topic. A bare mention of education, character, skill, or knowledge is insufficient.

Reviewer questions:
1. Is it correct to keep the *education and character* domain inside the knowledge-requirement facet, rather than treating a bare topic mention as a decisive obligation?
2. Does *own relevant knowledge* faithfully represent *personal knowledge* without silently requiring firsthand experience or credentials?
3. Does "must be grounded" impose the right level of necessity, rather than mere usefulness of knowledge?
4. Would evidence explicitly claiming that knowledge is **not required** challenge this proposition under the frozen policy?

**Decision:** `ACCEPT`  
**Reason / proposed replacement:** The definition expressly makes personal knowledge necessary for sound judgment in education and character. "Own relevant knowledge" preserves this necessity and domain without requiring firsthand experience, credentials, or omniscience; an explicit denial of the need for such knowledge would challenge F1.

### F2 — Mere opinion is insufficient (`REQUIRED`)

**Proposed wording:** Mere opinion, without adequate relevant knowledge, is insufficient as the basis for sound judgment in matters of education and character.

**Operational boundary:** An explicit epistemic contrast or equivalent inference grounded in authorized text is necessary. The presence of opinion in discussion is not itself a violation, and the facet does not require that every opinion be false or useless. To mark CHALLENGED, the passage must affirmatively make mere opinion sufficient for sound judgment in the specified domain.

Reviewer questions:
1. Does the definition separately disqualify **mere opinion** as an adequate substitute for personal knowledge?
2. Does "insufficient" preserve the definition without claiming that all opinions are worthless or wrong?
3. Is F2 separately verifiable from the majority-consensus requirement in F3?
4. If a passage explicitly says mere opinion alone is a sound basis for educational or character judgment, should F2 be `CHALLENGED`?

**Decision:** `ACCEPT`  
**Reason / proposed replacement:** The definition rejects mere opinion as a substitute for personal knowledge, not all opinions. The knowledge qualification and domain restriction are faithful; a supported claim that unsupported opinion alone suffices would challenge F2. This exclusion is assessable separately from majority agreement.

### F3 — Majority consensus is insufficient (`REQUIRED`)

**Proposed wording:** Majority consensus or numerical agreement, without adequate relevant knowledge, is insufficient as the basis for sound judgment in matters of education and character.

**Operational boundary:** The facet distinguishes agreement by numbers from knowledge-grounded judgment. A passage reporting that many people agree is not by itself support or contradiction. Explicitly endorsing the majority's agreement as a sufficient substitute for relevant knowledge can challenge this facet; acknowledging that knowledgeable people may agree does not.

Reviewer questions:
1. Does this express the rejection of agreement **by number alone** as an adequate basis for sound judgment?
2. Is it correct that merely reporting a vote or consensus does not establish or challenge this facet?
3. Is F3 distinct from disqualifying mere opinion in F2?
4. Should an explicit claim that a majority vote **alone suffices** challenge F3, even if F1 and F2 are not established?

**Decision:** `ACCEPT`  
**Reason / proposed replacement:** The definition also rejects numerical agreement alone as a substitute for knowledge. Merely reporting a vote or consensus proves nothing about adequacy; explicitly claiming majority agreement alone suffices for sound education/character judgment would challenge F3, even without findings on F1 or F2.

## C. Review formula and alternative-group design

**Draft formula:** `F1 AND F2 AND F3` — three `REQUIRED` facets.  
**Proposed ONE_OF groups:** `NONE`.

**Why this is a genuine review decision:** The definition states that judgment must rely on knowledge, "not mere opinion or majority consensus." In a negative assertion, neither opinion alone nor majority agreement alone is presented as sufficient. The two rejected bases are **not** being offered as permissible alternative ways to satisfy the knowledge requirement. Our frozen `PROPOSITION`/`ONE_OF` semantics mark an alternative group `CHALLENGED` only when **every** member is challenged; using a ONE_OF group for these two negative requirements could therefore conceal a contradiction of one exclusion.

Review these two competing interpretations:
- **A (proposed):** `F1 AND F2 AND F3`; both negative requirements are explicit obligations. This favors exact definition coverage and allows a challenge to either exclusion to trigger `CHALLENGES`.
- **B (not proposed):** `F1 AND (F2 OR F3)`; rejecting only one non-knowledge basis counts as complete coverage. This is less strict but risks overstating full support and changing contradiction behavior.

**Decision on formula:** `ACCEPT`  
**Decision on no ONE_OF group:** `ACCEPT`  
**Reason, especially if preferring B:** All three obligations are present in the definition. The negative "or" rejects each non-knowledge substitute; it does not permit either exclusion to stand in for the other. `F1 AND F2 AND F3` therefore preserves full coverage, while `ONE_OF: NONE` preserves challenge precedence. A single authorized span may ground multiple facets through a clearly justified semantic entailment; independent facet judgments do not require separate keywords or separate spans, and ungrounded inference is insufficient.

## D. Review explicit contradiction behavior (`PROPOSITION` only)

Under global v0.3, `CHALLENGES` takes precedence over support if **any decisive facet** is `CHALLENGED` or there is an explicit theme-level challenge, provided context is sufficient.

Examples of *conceptual claims only* (not textual evidence from Plato):
- "Relevant knowledge is unnecessary for sound judgment about education" would challenge **F1**.
- "An unsupported opinion is sufficient to decide a person's education" would challenge **F2**.
- "A majority vote by itself makes educational advice sound" would challenge **F3**.
- "Many people voted for the proposal" is only a descriptive report; it does **not** automatically challenge F3.

Consider whether the requirement *must* and the qualifier *without adequate relevant knowledge* are preserved in each judgment. Contradiction requires a textually supported counterclaim, not a negative word or disagreement outside the defined domain.

**Decision on challenge boundaries:** `ACCEPT`  
**Reason:** A `PROPOSITION` can be explicitly contradicted: denial that relevant knowledge is necessary challenges F1; treating unsupported opinion or numerical majority alone as sufficient challenges F2 or F3. Absence of evidence, bare disagreement, and reports of votes do not count as contradictions. Apply `CHALLENGES` precedence only with sufficient context and grounded counterclaims within the specified domain.

## E. Scope and overclaim check

Verify that none of the proposed decisive facets mistakenly adds these requirements:
- Personal knowledge means exclusively firsthand sensory experience or professional credentials.
- Majority opinions are always factually false, always prohibited, or never informative.
- All opinions are worthless, even when knowledge-grounded.
- A named speaker, a particular scene, a definition of virtue, or a Socratic anecdote is mandatory.
- Every passage must contain the literal words *knowledge*, *opinion*, and *majority* rather than establish the concepts through exact evidence spans.
- An incidental mention of education or character by itself supports the theme.

**Decision on exclusions:** `ACCEPT`  
**Reason:** All six exclusions correctly prevent unsupported expansions: neither firsthand credentials nor blanket dismissal of opinions/majorities, named Socratic scenes, compulsory keywords, or incidental topic mentions follow from the definition. Relevant meaning must be supported by exact evidence spans without requiring specific vocabulary.

## F. Check compatibility against immutable global policy v0.3

- [x] Theme type is `PROPOSITION` (not `INQUIRY`).
- [x] Facet relations are `SUPPORTED`, `CHALLENGED`, `NOT_ESTABLISHED`.
- [x] Every facet is independently judged and backed by exact literal spans when supported/challenged.
- [x] `CHALLENGES` takes precedence over support when a decisive obligation is explicitly challenged.
- [x] Merely seeing opposing opinions or majority agreement is not a contradiction.
- [x] There is no proposed `ONE_OF` group, and all three decisive obligations are internally consistent.
- [x] `CONTEXT_REQUIRED` requires indispensable missing discourse and exactly one of the frozen reason codes.
- [x] C0 → C1 → C2 escalation and `HUMAN_REVIEW` behavior remain frozen.
- [x] Final six-way labels come from deterministic code, not LLM override.
- [x] Provenance is accurately recorded as `DEVELOPMENT_SET_INFORMED`, not unseen held-out.
- [x] Human signoff and freeze status are separate from the JSON's immutable bytes.

**Policy modification needed?** `NO`  
**If YES, identify a genuine incompatibility rather than a theme-wording preference:** `______________________________________`

## G. Hypothetical aggregation checks (not Plato passages)

Assume `context_sufficiency = SUFFICIENT` and no independent theme-level challenge. The statuses below are facet statuses, not statements that the actual text passed a source-evidence check.

| F1 | F2 | F3 | Theme relevance when needed | Expected label |
|---|---|---|---|---|
| SUPPORTED | SUPPORTED | SUPPORTED | — | `DIRECT_SUPPORT` |
| SUPPORTED | SUPPORTED | NOT_ESTABLISHED | — | `QUALIFIED_SUPPORT` |
| SUPPORTED | NOT_ESTABLISHED | SUPPORTED | — | `QUALIFIED_SUPPORT` |
| NOT_ESTABLISHED | SUPPORTED | SUPPORTED | — | `QUALIFIED_SUPPORT` |
| SUPPORTED | NOT_ESTABLISHED | NOT_ESTABLISHED | — | `QUALIFIED_SUPPORT` |
| NOT_ESTABLISHED | NOT_ESTABLISHED | NOT_ESTABLISHED | RELATED | `RELATED_ONLY` |
| NOT_ESTABLISHED | NOT_ESTABLISHED | NOT_ESTABLISHED | UNRELATED | `NO_SUPPORT` |
| SUPPORTED | CHALLENGED | NOT_ESTABLISHED | — | `CHALLENGES` |
| SUPPORTED | NOT_ESTABLISHED | CHALLENGED | — | `CHALLENGES` |
| CHALLENGED | SUPPORTED | SUPPORTED | — | `CHALLENGES` |

`CONTEXT_REQUIRED` takes precedence where indispensable context is missing; exact context reason code and empty judgments are required by the frozen policy. Contradictory evidence or unclear speaker attribution should not be silently resolved by guessing.

**Hypothetical table checked:** `[x] YES / [ ] NEEDS CORRECTION`  
**Notes:** All ten rows match the proposed aggregation for sufficient context and no independent theme-level challenge. `DIRECT_SUPPORT` requires all three facets; partial support is `QUALIFIED_SUPPORT`; zero support depends on thematic relevance; any expressly challenged decisive facet yields `CHALLENGES`. The separate `CONTEXT_REQUIRED` precedence is retained.

## H. Human review outcome (do not freeze from this worksheet)

- [x] `ACCEPT_DRAFT_AS_WRITTEN`
- [ ] `ACCEPT_WITH_REVISIONS`
- [ ] `REJECT_AND_REDESIGN`

**Current decision:** `ACCEPT_DRAFT_AS_WRITTEN`  
**Reviewer:** `Sarthak Pandey`  
**Review date (record as actually reviewed):** `20-11-2026`  
**Comments:** The exact definition and three `REQUIRED` facets support the proposed `PROPOSITION` contract. The strict conjunctive formula, absence of `ONE_OF` groups, and explicit contradiction boundaries are conceptually appropriate. Supported/challenged judgments must be grounded in exact authorized spans; defensible entailment can support multiple facets without keyword matching or separate quotations. All 11 stated policy checks and 10 hypothetical rows are internally consistent, with no policy change proposed. Compatibility was assessed against the v0.3 requirements reproduced in this worksheet; the independently frozen policy artifact and original v0.4 candidate record were not supplied for byte-level verification. This decision reviews the draft only and does not freeze any JSON.

Acceptance authorizes the next step—preparing a versioned freeze-candidate JSON—**not** freezing this draft. The contract must undergo subsequent full local/SOL validation and a separate human freeze signoff, as in the Wisdom workflow. Existing frozen global-policy, Rhetoric, and Wisdom artifacts must remain unchanged.
