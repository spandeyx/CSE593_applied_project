# P1A Evidence v0.5.3 — Four-Contract Architecture Assessment

**Assessment:** GO for development of the remaining eight theme contracts, with documented limitations.  
**Scope:** Definition-side structural compatibility and deterministic tests; **not** passage-level semantic validation.  
**Policy:** Frozen Global Semantic Verification Policy v0.3, SHA-256 `d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d`.

## 1. Coverage of the tested contract structures

| Contract (source work) | Theme type | Decisive-coverage rule | Architectural behavior exercised |
|---|---|---|---|
| Rhetoric vs. Other Arts (*Gorgias*) | `INQUIRY` | `F1 AND F2 AND F3 AND (F4a OR F4b)` | Three `REQUIRED` facets plus one inclusive `ONE_OF` group, for object *or* product |
| Nature of Human Wisdom (*Apology*) | `INQUIRY` | `F1 AND F2` | Two distinct required inquiry dimensions; no alternative obligation |
| Epistemic Basis of Advice (*Laches*) | `PROPOSITION` | `F1 AND F2 AND F3` | Three independently assessable required claims, each eligible for an evidence-grounded `CHALLENGED` judgment |
| Relationship Between Justice and Piety (*Euthyphro*) | `INQUIRY` | `F1 AND F2` | Alternative possible answers without `ONE_OF`; preserves pious → just vs. just → pious distinction |

All four versioned JSON contracts use schema `v0.3`, reference the same pinned global policy, and have `DEVELOPMENT_SET_INFORMED` provenance. They contain **10 `REQUIRED` facets and 2 `ONE_OF` member facets** in total, with one `ONE_OF` group; none instantiates a `NONDECISIVE` facet. The source candidate inventory contains **12** candidates across four dialogues; this assessment covers **4 of 12**.

## 2. Structural consistency and deterministic verification

- The global policy defines exactly six semantic labels, a context gate with `C0 → C1 → C2`, an exact-span evidence requirement, and a deterministic label precedence: `CONTEXT_REQUIRED` → `CHALLENGES` → `DIRECT_SUPPORT` → `QUALIFIED_SUPPORT` → `RELATED_ONLY` → `NO_SUPPORT`.
- `INQUIRY` facets allow `SUPPORTED` / `NOT_ESTABLISHED` only; `CHALLENGES` requires an **explicit theme-level** challenge to necessary inquiry framing. Rejecting one possible answer is not a challenge.
- `PROPOSITION` facets also allow `CHALLENGED`; an evidence-grounded challenge to any **decisive** obligation can produce `CHALLENGES`, subject to the context gate.
- A `REQUIRED` facet must be supported for full coverage. An inclusive `ONE_OF` group is supported when at least one legitimate member is supported. Under the global policy, a proposition `ONE_OF` group is challenged only if **every** member is challenged; this latter rule is tested as global policy logic but not instantiated by these four theme contracts.

**Validation evidence:** The Rhetoric v0.3 validation report records PASS for 198 aggregation states, 6 `ONE_OF` cases, and 7 workflow tests. User-shared Mac/SOL results for Wisdom, Epistemic, and Justice/Piety record **46/46**, **71/71**, and **83/83** structural checks, respectively, with cross-machine comparison **PASS** for each. No failed structural checks or deterministic cases were reported. These outcomes establish behavior on checked state spaces and test fixtures, **not** the correctness of philosophical evidence interpretation.

**Source-fidelity exception discovered in this assessment:** The Rhetoric v0.3 contract's `frozen_definition` ends with a period (`produces.`), while both the original v0.4 and refined v0.5 candidate records end with `produces` **without the period**. This is a terminal-punctuation byte difference, not a different semantic requirement. Record it as a provenance exception; do **not** silently change a frozen contract or describe its definition as byte-for-byte identical to v0.4/v0.5. If exact-byte correction is later required, create a new approved version and checksum.

## 3. What is established—and what is not

**Established:** Four distinct contract structures are representable without changing global policy v0.3; tested aggregation/context/workflow cases are internally consistent; the available Mac/SOL comparison outputs support reproducible validator execution on the reported artifacts. All contract SHA-256 values were independently recalculated from the archived versioned JSON files.

**Not established:** Real-passage facet accuracy, justification of semantic entailments, inter-annotator agreement, precision/recall, false-positive/false-negative rates, robust handling of ambiguous discourse, held-out generalization, or philosophical truth. All four contracts are `DEVELOPMENT_SET_INFORMED`. The source candidates retain historical `UNREVIEWED` flags; later human approval of contracts does not retroactively change those records. The actual Mac/SOL freeze-attestation files for all four contracts were not independently supplied for this architecture review, so host-specific freeze completion is not separately certified here.

**Additional unexercised configurations:** No tested contract instantiates a `NONDECISIVE` facet, a `PROPOSITION` with a `ONE_OF` group, or multiple alternative groups. Their policy rules should receive dedicated tests if needed by one of the eight remaining themes.

## 4. Decision and controlled next step

**GO: Develop the eight remaining v0.4 development-theme contracts** under the unchanged v0.3 global policy. For each theme: preserve its source definition and provenance; perform definition-only facet calibration; require human review; generate a versioned candidate; validate both semantic types/obligation combinations as appropriate; obtain matching Mac/SOL reports; and use a separate human freeze signoff. Do not tune contracts to achieve desired passage labels.

Before closing the four-theme milestone, **archive or verify all four host-specific freeze attestations** (especially any not yet shown for Epistemic Basis of Advice and the local Justice/Piety freeze). Track the Rhetoric punctuation exception without modifying its frozen bytes. Begin passage-level evaluation only after stable development contracts are available, and reserve genuinely unseen data for a later held-out assessment.

### Evidence ledger

- Frozen policy SHA-256: `d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d`.
- Rhetoric contract SHA-256: `16e4901cf72ccf225f8d5f252c638828af9a69847a7c450e2d1669b888b3c674`.
- Human Wisdom contract SHA-256: `8b1611fe7a567c036de29055959a6d9d4838ec974141b4fd70e6a75d37f248e8`.
- Epistemic Basis of Advice contract SHA-256: `3282202cc4f7dd6761b1cbad43095a95bd06784871acf7bc08d94613497ec286`.
- Justice and Piety contract SHA-256: `4bd147fcc69c8046eed6ab6c3e22f7e65bfb0c1c59b6b95b7381879dbc4aa473`.
- Source records: `data/corpus_structure/themes/candidates/p1a_theme_candidates_v0.4_smoke.jsonl` and `p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl`; original v0.4 contains 12 candidate records (3 each from *Apology*, *Euthyphro*, *Laches*, *Gorgias*).
- Validation records reviewed: archived Rhetoric v0.3 pre-freeze report and the Mac/SOL validation/comparison terminal outputs shared during this project. Host reports are not independently available as source JSON files in this assessment environment.

*Audit artifact only. No contract, policy, signoff, or freeze evidence was modified.*
