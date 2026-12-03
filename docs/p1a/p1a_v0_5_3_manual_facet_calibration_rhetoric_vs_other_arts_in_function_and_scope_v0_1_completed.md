# P1A Evidence v0.5.3 — Manual Theme-Facet Calibration Worksheet

**Theme:** `rhetoric_vs_other_arts_in_function_and_scope`  
**Contract version:** Draft v0.1  
**Calibration status:** REVIEWED — ACCEPT_WITH_REVISIONS; NOT FROZEN  
**Critical rule:** **Do not inspect any target passages while completing this worksheet.**

---

## 1. Purpose

This worksheet tests whether the proposed facet contract faithfully represents the **frozen theme definition itself** before the contract is exposed to evidence passages.

The goal is **not** to decide whether any passage supports the theme. The goal is to decide whether the proposed semantic obligations are:

- faithful to the frozen definition;
- atomic enough to verify independently;
- neither too broad nor too narrow;
- sufficient to distinguish full support from partial support;
- free from concepts introduced only because of prior knowledge of *Gorgias*.

No inference code should be written from this contract until this review is completed.

---

## 2. Frozen Theme

### Theme ID

`rhetoric_vs_other_arts_in_function_and_scope`

### Theme type

`INQUIRY`

### Frozen definition

> The philosophical question of how rhetoric differs from other arts in terms of function, method, and the nature of the things it addresses or produces.

### Review rule

Treat the sentence above as the **only semantic authority** for this calibration.

Do not use:
- target passages;
- previous model rationales;
- previous semantic labels;
- outside Platonic scholarship;
- remembered details from *Gorgias*.

---

## 3. Proposed Facet Contract

| ID | Proposed role | Proposed semantic obligation |
|---|---|---|
| F1 | REQUIRED | The theme requires a material comparison or contrast between rhetoric and another art or class of arts. |
| F2 | REQUIRED | The theme requires characterization of rhetoric's function—what rhetoric does or is for. |
| F3 | REQUIRED | The theme requires characterization of rhetoric's method or medium—how rhetoric operates or produces its effects. |
| F4a | ONE_OF — G1 | The theme requires characterization of the kind of thing, subject matter, or object that rhetoric addresses. |
| F4b | ONE_OF — G1 | The theme requires characterization of the kind of thing or product that rhetoric produces. |

### Proposed alternative group

`G1_OBJECT_OR_PRODUCT = {F4a, F4b}`

Proposed rule:

> G1 is satisfied when at least one of F4a or F4b is supported.

---

## 4. Manual Review — Facet by Facet

For each facet, answer **ACCEPT**, **REVISE**, or **REJECT**.

### F1 — Comparative frame

**Proposed obligation:**  
The theme requires a material comparison or contrast between rhetoric and another art or class of arts.

**Questions**
1. Is comparison/contrast genuinely required by the words “how rhetoric differs from other arts”?
2. Is this facet independently verifiable from textual evidence?
3. Does it introduce any meaning absent from the frozen definition?
4. Could this be inferred from other facets instead, making F1 redundant?

**Decision:** `ACCEPT`

**If REVISE, replacement wording:**  
`N/A — retain proposed F1 wording and REQUIRED role.`

**Reason:**  
The frozen definition expressly asks **“how rhetoric differs from other arts.”** A substantive comparison with another art (or class of arts) is therefore necessary to represent the theme, is distinguishable from characterizing function/method/object, and can be evidenced by a specific span. The passage need not contain a contrast word such as “unlike,” provided the contrast is actually established by the text rather than inferred from outside knowledge. A description of rhetoric alone does not satisfy F1.

**Five-question test:**
1. **Textual necessity — PASS:** “differs from other arts” directly licenses comparison.
2. **Semantic faithfulness — PASS:** “material comparison or contrast” captures a meaningful difference, not extra doctrine.
3. **Independence — PASS:** A comparison can be checked separately from the dimensions being described.
4. **Decisiveness — PASS:** Without a rhetorical/other-art contrast, full support of the definition is absent.
5. **Passage-verifiability — PASS:** The specific comparison can be pointed to in a later passage; no external comparator may be supplied by the reviewer.

---

### F2 — Function

**Proposed obligation:**  
The theme requires characterization of rhetoric's function—what rhetoric does or is for.

**Questions**
1. Is “function” explicitly part of the frozen definition?
2. Is “what rhetoric does or is for” a faithful operationalization of function?
3. Is this distinct enough from F4a/F4b to remain a separate required facet?

**Decision:** `ACCEPT`

**If REVISE, replacement wording:**  
`N/A — retain proposed F2 wording and REQUIRED role.`

**Reason:**  
“Function” is one of the three expressly enumerated dimensions. “What rhetoric does or is for” is a workable, descriptive unpacking of function; **“is for” does not license an extra ethical, proper-purpose, or normative requirement**. Function identifies the activity or role of rhetoric; F4a/F4b separately concerns the *kind of thing* addressed or produced. One sentence may sometimes bear on both, but the evaluator must find evidence for each distinct proposition.

**Five-question test:**
1. **Textual necessity — PASS:** “function” occurs verbatim.
2. **Semantic faithfulness — PASS:** Descriptive role/activity/purpose remains within “function.”
3. **Independence — PASS:** What an art does is not the same question as what object or product it has.
4. **Decisiveness — PASS:** Without function, the explicitly conjoined function dimension is missing.
5. **Passage-verifiability — PASS:** A span can state or characterize rhetoric’s activity, role, or function without asking whether that function is good or true.

---

### F3 — Method or medium

**Proposed obligation:**  
The theme requires characterization of rhetoric's method or medium—how rhetoric operates or produces its effects.

**Questions**
1. Is “method” explicitly part of the frozen definition?
2. Is “medium” a legitimate clarification of method, or does it improperly broaden the concept?
3. Is the phrase “produces its effects” too close to the function/product facets?

**Decision:** `REVISE`

**If REVISE, replacement wording:**  
`The theme requires characterization of rhetoric's method—how rhetoric is carried out or operates. Its medium counts as evidence of method only where the text uses that medium to characterize how rhetoric operates.`

**Role after revision:** `REQUIRED` (unchanged).

**Reason:**  
The word **“method”** is explicitly necessary, so the concept must not be rejected. But the proposed “method or medium” could make an incidental reference to a medium sufficient even when no method is characterized; “produces its effects” suggests a causal account of outcomes and overlaps with function/product. The revision preserves the method dimension without requiring proof of success, causal effects, a particular medium, or any philosophical theory about rhetoric.

**Five-question test:**
1. **Textual necessity — PASS:** “method” occurs verbatim.
2. **Semantic faithfulness — NEEDS REVISION:** Treat medium as one possible way of identifying a method, not a mandatory or automatically sufficient substitute; remove “produces its effects.”
3. **Independence — PASS AFTER REVISION:** How rhetoric operates differs from what it does (F2) and what it addresses/produces (G1).
4. **Decisiveness — PASS:** Without any account of method, one required conjunct is missing.
5. **Passage-verifiability — PASS AFTER REVISION:** A reviewer can cite a textual description of the manner or procedure of operation; causal mechanism and effectiveness need not be inferred.

---

### F4a / F4b — Object addressed or product produced

The frozen definition contains:

> “the nature of the things it addresses or produces”

The proposed contract represents this as an alternative group.

#### F4a
The kind of thing, subject matter, or object that rhetoric addresses.

#### F4b
The kind of thing or product that rhetoric produces.

**Questions**
1. Does “or” in the frozen definition genuinely permit either alternative to satisfy this dimension?
2. Should these instead be one broader facet?
3. Would treating them as two REQUIRED facets make the contract stricter than the definition?
4. Is “subject matter” a faithful interpretation of “things it addresses”?
5. Is “product” a faithful interpretation of “things it produces”?

**Group decision:** `ACCEPT`

**F4a decision:** `ACCEPT` — `ONE_OF — G1`  
**F4b decision:** `ACCEPT` — `ONE_OF — G1`  
**G1 structure decision:** `ACCEPT` — at least one alternative; **not exclusive OR**.

**If REVISE, proposed structure:**  
`N/A — retain G1_OBJECT_OR_PRODUCT = {F4a, F4b}; satisfy G1 with F4a OR F4b (or both).`

**Reason:**  
The definition says **“the nature of the things it addresses or produces,”** so the *dimension* is required, but its two means of satisfaction are explicitly alternatives. Requiring both would overconstrain the text. “Subject matter/object” is a reasonable way of describing what an art *addresses*; “thing/product” is a reasonable way of describing what it *produces*. These are text-checkable, distinct from function and method, and distinct from each other, although a passage may support both. A bare mention of an object/product without characterizing its nature or kind is insufficient.

**Five-question test — F4a:**
1. **Textual necessity — PASS:** “things it addresses” is explicit, as one alternative.
2. **Semantic faithfulness — PASS:** “kind of thing, subject matter, or object” stays within “nature of the things ... addresses.”
3. **Independence — PASS:** The object addressed is distinct from the resulting product and the activity/method.
4. **Decisiveness — PASS AT GROUP LEVEL:** F4a alone is *not* mandatory if F4b is supported; at least one is necessary.
5. **Passage-verifiability — PASS:** Reviewers can locate an actual description of the type of object or subject addressed.

**Five-question test — F4b:**
1. **Textual necessity — PASS:** “things it ... produces” is explicit, as one alternative.
2. **Semantic faithfulness — PASS:** “kind of thing or product” preserves the output dimension without prescribing what it must be.
3. **Independence — PASS:** The resulting kind of thing can be distinguished from what is addressed and from rhetoric’s function.
4. **Decisiveness — PASS AT GROUP LEVEL:** F4b alone is *not* mandatory if F4a is supported; at least one is necessary.
5. **Passage-verifiability — PASS:** Reviewers can cite an explicit description of the type of thing produced.

**Group-level counterfactual:** A passage supporting all other REQUIRED facets and **neither** F4a **nor** F4b does not fully cover the frozen definition. A passage supporting F4a **or** F4b need not support both.

---

## 5. Structural Tests

Mark each item **PASS** or **FAIL**.

| Test | Decision |
|---|---|
| Every decisive facet can be checked independently against a passage | `PASS` — once F3 wording is clarified; one span can support multiple *distinct* facets. |
| No decisive facet merely duplicates another | `PASS` — F1 is comparative framing, F2 is function, F3 is method, G1 is addressed/produced kind. |
| Every REQUIRED facet corresponds to necessary meaning in the frozen definition | `PASS` — “differs,” “function,” and “method” are explicit. |
| The ONE_OF grouping reflects a genuine alternative in the frozen definition | `PASS` — the source uses “or,” not “and,” within the required final dimension. |
| No proposed facet introduces concepts absent from the frozen definition | `FAIL AS WRITTEN` — F3’s “produces its effects” invites extra causal/effect content; `PASS AFTER F3 REVISION`. |
| The contract contains enough structure to distinguish full from partial support | `PASS` — full = F1 + F2 + F3 + G1; subset = partial, subject to aggregation guardrails. |
| The contract does not require unnecessary philosophical interpretation | `FAIL AS WRITTEN` — the F3 effects wording and the proposed CHALLENGES rule risk extrapolating beyond an INQUIRY definition; `PASS AFTER REVISIONS`. |
| No target passage was consulted during contract design/review | `PASS` — reviewed solely against the frozen definition and this worksheet. |

**Structural test interpretation:** Results assess **the proposal as written**, while identifying which failures a proposed revision is intended to cure. Do not silently convert the two failures into passes or approve/freeze a revised JSON before the revisions are entered and independently checked.

---

## 6. Critical Calibration Questions

These are the decisions most likely to affect later `DIRECT_SUPPORT` vs `QUALIFIED_SUPPORT` behavior.

### A. Must comparison with another art be explicit?

Proposed answer: **Yes — F1 REQUIRED**

Reviewer decision: `YES — F1 REQUIRED; comparison must be textually established, but contrast vocabulary is not mandatory.`

Reason:  
“Differs from other arts” requires an evidenced contrast with at least one other art/class. A passage can establish this by parallel or comparative descriptions without the literal words “different,” “unlike,” or “whereas”; a reviewer cannot supply the comparison using outside knowledge.

### B. Are function and method separate required obligations?

Proposed answer: **Yes**

Reviewer decision: `YES — F2 and F3 are distinct REQUIRED obligations.`

Reason:  
The frozen definition explicitly enumerates “function, method, and ...”. Describing *what* rhetoric does does not by itself describe *how* it operates. Revised F3 removes unnecessary causal/product language while preserving this separation.

### C. Should “addresses or produces” be modeled as ONE_OF?

Proposed answer: **Yes**

Reviewer decision: `YES — G1 remains ONE_OF, with at least one alternative supported.`

Reason:  
The connective “or” permits “addresses” or “produces”; the surrounding “and” still makes the overall object/product dimension required. The group is inclusive-OR: either or both alternatives count, but neither cannot satisfy G1.

### D. Does DIRECT_SUPPORT require every decisive obligation?

Proposed answer: **Yes**

Reviewer decision: `YES — provided “decisive obligations” means F1, F2, revised F3, and satisfied G1.`

Reason:  
Each dimension is necessary under the definition’s conjunctive structure, while F4a and F4b are alternatives within one required group. DIRECT_SUPPORT describes adequate textual coverage of an inquiry; it does not claim that a philosophical position has been proved true.

---

## 7. Proposed Deterministic Aggregation

Do not evaluate passages here. Review only whether the logic is coherent.

1. `CONTEXT_REQUIRED` if the passage cannot responsibly be evaluated at the current context level.
2. `CHALLENGES` if any decisive obligation is explicitly challenged.
3. `DIRECT_SUPPORT` only if **all decisive obligations are supported**.
4. `QUALIFIED_SUPPORT` if at least one but not all decisive obligations are supported and none is challenged.
5. `RELATED_ONLY` if no decisive obligation is supported/challenged but the passage is substantively related.
6. `NO_SUPPORT` if no decisive obligation is supported/challenged and the passage is unrelated.

**Aggregation-rule decision:** `REVISE`

**Reason:**  
The full/partial coverage rule is directionally coherent, but rule 2 wrongly assumes that an individual *facet obligation* is a proposition that a passage can “challenge.” The frozen theme is typed `INQUIRY`: it asks about differences without requiring one determinate answer. A passage that disputes a particular view about function or method does **not automatically** challenge the inquiry itself. Also, context should be required only when missing **necessary local discourse** prevents a responsible relation judgment, not merely because more context would be useful. Revise these operational criteria without importing any doctrine or looking at passages.

**Recommended replacement aggregation (conceptual policy only; not inference code):**

1. `CONTEXT_REQUIRED` only when indispensable local discourse is missing such that the relation to the frozen inquiry cannot responsibly be adjudicated at the current context level. Record exactly one frozen context-reason code when this status applies.
2. `CHALLENGES` only where the passage **explicitly undermines the theme-level comparative inquiry or its framing** as written, rather than merely disagreeing with one possible answer. An absent facet is **not** a challenge. Do not trigger this label mechanically from a negative characterization of rhetoric.
3. `DIRECT_SUPPORT` when F1, F2, revised F3, and **at least one** of F4a/F4b are each textually supported, with no unresolved indispensable context and no actual theme-level challenge.
4. `QUALIFIED_SUPPORT` when at least one decisive obligation is materially supported but the full conjunction is not established, and neither steps 1 nor 2 apply. Do not award even qualified support for topic words alone.
5. `RELATED_ONLY` when the passage concerns the theme’s subject matter but does not provide substantive evidence for any decisive obligation or a theme-level challenge.
6. `NO_SUPPORT` otherwise.

**Status:** Recommended revision only. The CHALLENGES criterion, in particular, needs an explicit policy acceptance by the contract owner before it is encoded or frozen; no passage-level tests have been run.

---

## 8. Scope and Exclusions

The proposed contract intentionally does **not** include:

- persuasion;
- justice;
- politics;
- truth;
- knowledge;
- belief;
- Socratic doctrine;
- Gorgias' broader theory of rhetoric.

Those concepts may be philosophically relevant elsewhere, but they are not present in the frozen definition and therefore must not silently become requirements.

**Scope decision:** `ACCEPT`

**Reason:**  
None of the excluded concepts appears as an obligation in the frozen definition, so none can become a decisive facet merely because it is associated with rhetoric elsewhere. This does not prohibit a future passage from mentioning such terms; they may count as evidence only if the passage **actually establishes** one of the defined comparison/function/method/object-or-product obligations. The contract does not assert a specific doctrine or verdict.

---

## 9. Final Calibration Decision

Choose exactly one:

- `ACCEPT_CONTRACT_AS_WRITTEN`
- `ACCEPT_WITH_REVISIONS`
- `REJECT_AND_REDESIGN`

**Final decision:** `ACCEPT_WITH_REVISIONS`

### Required revisions, if any

1. **F3 / REQUIRED — wording revision:** Replace “method or medium—how rhetoric operates or produces its effects” with: **“The theme requires characterization of rhetoric's method—how rhetoric is carried out or operates. Its medium counts as evidence of method only where the text uses that medium to characterize how rhetoric operates.”** Keep `REQUIRED`.
2. **Aggregation / policy revision:** Replace the automatic “any decisive obligation explicitly challenged” rule with the narrower, inquiry-aware CHALLENGES criterion in Section 7; restrict CONTEXT_REQUIRED to missing indispensable local discourse; enumerate the full-support test explicitly as `F1 AND F2 AND F3 AND (F4a OR F4b)`.
3. **No change to F1, F2, F4a/F4b, or G1.** Preserve F1/F2/F3 as independent `REQUIRED` facets, and G1 as an inclusive `ONE_OF` group.
4. **Implementation gate:** Transcribe the approved revisions into a *new* JSON contract draft, rerun the structural tests and obtain a human/contract-owner signoff before freeze or hashing. This worksheet alone does not approve an uninspected JSON artifact.

**Reviewed contract structure (proposed, not yet frozen):**

| Unit | Role after review | Decision |
|---|---|---|
| F1 comparative frame | REQUIRED | ACCEPT unchanged |
| F2 function | REQUIRED | ACCEPT unchanged |
| F3 method | REQUIRED | REVISE wording only |
| F4a thing addressed | ONE_OF — G1 | ACCEPT unchanged |
| F4b thing produced | ONE_OF — G1 | ACCEPT unchanged |
| G1 object/product | At least one of F4a or F4b | ACCEPT unchanged |
| Aggregation | Ordered semantic-support policy | REVISE |

### Reviewer

`ChatGPT — AI-assisted reference-side calibration; human/contract-owner approval pending`

### Review date

`2026-11-15`

---

## 10. Freeze Gate

Do **not** hash or freeze the JSON contract until all of the following are true:

- every facet has been explicitly reviewed;
- every structural test passes;
- any revisions have been transferred into a new JSON draft;
- the reviewer confirms that no target passage was used;
- the aggregation rules are accepted;
- the final contract has been re-read against the frozen definition.

Only after that should the contract status change from:

`DRAFT_FOR_MANUAL_CALIBRATION`

to:

`APPROVED_FOR_DEVELOPMENT`

The approved contract can then be hashed and used for passage-level v0.5.3 development.

**Freeze-gate status as of this worksheet:**

- [x] Every facet (F1, F2, F3, F4a, F4b) and G1 explicitly reviewed.
- [ ] Every structural test passes **in the implemented, revised JSON** (two failures identified as written; revisions proposed but not yet applied to JSON).
- [ ] Revisions transferred into a new JSON draft and rechecked.
- [x] Reviewer confirms that **no target passage, previous semantic judgment, or outside philosophical source was consulted** for this contract review.
- [ ] Revised aggregation policy accepted by the contract owner.
- [x] Proposed revised contract re-read against the frozen definition in this worksheet.

**Current state:** `DRAFT_FOR_MANUAL_CALIBRATION` / reviewed with requested changes; **not** `APPROVED_FOR_DEVELOPMENT`. No JSON hash or freeze has been performed.
