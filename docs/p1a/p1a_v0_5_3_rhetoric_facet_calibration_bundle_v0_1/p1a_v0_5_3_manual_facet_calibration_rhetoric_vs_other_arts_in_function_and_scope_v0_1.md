# P1A Evidence v0.5.3 — Manual Theme-Facet Calibration Worksheet

**Theme:** `rhetoric_vs_other_arts_in_function_and_scope`  
**Contract version:** Draft v0.1  
**Calibration status:** UNREVIEWED  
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

**Decision:** `__________`

**If REVISE, replacement wording:**  
`________________________________________________________________`

**Reason:**  
`________________________________________________________________`

---

### F2 — Function

**Proposed obligation:**  
The theme requires characterization of rhetoric's function—what rhetoric does or is for.

**Questions**
1. Is “function” explicitly part of the frozen definition?
2. Is “what rhetoric does or is for” a faithful operationalization of function?
3. Is this distinct enough from F4a/F4b to remain a separate required facet?

**Decision:** `__________`

**If REVISE, replacement wording:**  
`________________________________________________________________`

**Reason:**  
`________________________________________________________________`

---

### F3 — Method or medium

**Proposed obligation:**  
The theme requires characterization of rhetoric's method or medium—how rhetoric operates or produces its effects.

**Questions**
1. Is “method” explicitly part of the frozen definition?
2. Is “medium” a legitimate clarification of method, or does it improperly broaden the concept?
3. Is the phrase “produces its effects” too close to the function/product facets?

**Decision:** `__________`

**If REVISE, replacement wording:**  
`________________________________________________________________`

**Reason:**  
`________________________________________________________________`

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

**Group decision:** `ACCEPT / REVISE / REJECT`

**If REVISE, proposed structure:**  
`________________________________________________________________`

**Reason:**  
`________________________________________________________________`

---

## 5. Structural Tests

Mark each item **PASS** or **FAIL**.

| Test | Decision |
|---|---|
| Every decisive facet can be checked independently against a passage | `_____` |
| No decisive facet merely duplicates another | `_____` |
| Every REQUIRED facet corresponds to necessary meaning in the frozen definition | `_____` |
| The ONE_OF grouping reflects a genuine alternative in the frozen definition | `_____` |
| No proposed facet introduces concepts absent from the frozen definition | `_____` |
| The contract contains enough structure to distinguish full from partial support | `_____` |
| The contract does not require unnecessary philosophical interpretation | `_____` |
| No target passage was consulted during contract design/review | `_____` |

---

## 6. Critical Calibration Questions

These are the decisions most likely to affect later `DIRECT_SUPPORT` vs `QUALIFIED_SUPPORT` behavior.

### A. Must comparison with another art be explicit?

Proposed answer: **Yes — F1 REQUIRED**

Reviewer decision: `________________________________`

Reason:  
`________________________________________________________________`

### B. Are function and method separate required obligations?

Proposed answer: **Yes**

Reviewer decision: `________________________________`

Reason:  
`________________________________________________________________`

### C. Should “addresses or produces” be modeled as ONE_OF?

Proposed answer: **Yes**

Reviewer decision: `________________________________`

Reason:  
`________________________________________________________________`

### D. Does DIRECT_SUPPORT require every decisive obligation?

Proposed answer: **Yes**

Reviewer decision: `________________________________`

Reason:  
`________________________________________________________________`

---

## 7. Proposed Deterministic Aggregation

Do not evaluate passages here. Review only whether the logic is coherent.

1. `CONTEXT_REQUIRED` if the passage cannot responsibly be evaluated at the current context level.
2. `CHALLENGES` if any decisive obligation is explicitly challenged.
3. `DIRECT_SUPPORT` only if **all decisive obligations are supported**.
4. `QUALIFIED_SUPPORT` if at least one but not all decisive obligations are supported and none is challenged.
5. `RELATED_ONLY` if no decisive obligation is supported/challenged but the passage is substantively related.
6. `NO_SUPPORT` if no decisive obligation is supported/challenged and the passage is unrelated.

**Aggregation-rule decision:** `ACCEPT / REVISE / REJECT`

**Reason:**  
`________________________________________________________________`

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

**Scope decision:** `ACCEPT / REVISE / REJECT`

**Reason:**  
`________________________________________________________________`

---

## 9. Final Calibration Decision

Choose exactly one:

- `ACCEPT_CONTRACT_AS_WRITTEN`
- `ACCEPT_WITH_REVISIONS`
- `REJECT_AND_REDESIGN`

**Final decision:** `________________________________`

### Required revisions, if any

`________________________________________________________________`

`________________________________________________________________`

### Reviewer

`________________________________`

### Review date

`________________________________`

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
