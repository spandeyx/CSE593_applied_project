# P1A Evidence v0.5.3 — Eight-Theme Source and Boundary Preflight

**Scope:** definition-side source fidelity and provisional cross-theme boundaries only; no facet JSONs, passage labels, semantic accuracy claims, or owner approvals.  
**Status:** ANALYST PRE-REVIEW — HUMAN DEFINITION SUITABILITY PENDING.  
**Global policy:** v0.3 remains frozen and unchanged.

## 1. Source integrity

- v0.4 source file SHA-256: `45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1`.
- v0.5 source file SHA-256: `c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a`.
- Records: **12** in each, unique candidate IDs, identical label/definition/source-work metadata; **8** remaining after identifying the four frozen contract candidates.
- All eight v0.4 source records have `STRUCTURALLY_VALID` and historical `UNREVIEWED`; neither is a human approval.
- The three v0.5 evidence-refinement problem records among the eight are **metadata issues**, not permission to rewrite definitions.

## 2. Exact eight original definitions and metadata

### 1. the relationship between knowledge and belief — *Apology*

**Candidate ID:** `plato_apology_jowett_gutenberg_1656__theme_batch_001__theme_cand_v04_02`  
**Exact v0.4 definition (v0.5 identical):**

> A tension over whether belief in divine or abstract entities implies belief in gods, and whether such belief constitutes genuine knowledge or mere superstition

**v0.5 evidence-refinement status:** `STRUCTURAL_ISSUES`, 4 reported issue(s):

- row 3: missing fields: ['support_reason']

- row 3: invalid support_strength: Explicitly links belief in spiritual agencies to belief in gods, exposing a logical contradiction in the accusation that Socrates denies divine belief.

- row 4: missing fields: ['support_reason']

- row 4: invalid support_strength: Demonstrates the inconsistency in the charge that Socrates believes in spirits but not in gods, highlighting the tension between belief and knowledge of divine entities.

**Human suitability decision:** `PENDING_HUMAN_REVIEW` (no approval inferred).

**Provisional in-scope question:** Divine or abstract entities; whether such belief implies belief in gods; whether such belief is knowledge or superstition.

**Boundary from adjacent themes:** Generic knowledge-versus-belief discussions in rhetoric or the basis of educational advice are not equivalent to the divine-belief question.

**Question for definition review:** Does “abstract entities” introduce ambiguity that requires an operational boundary? The scope cannot silently expand to all religious or epistemic questions.

**Closest comparators:** `the nature of human wisdom` (existing frozen contract), `knowledge_vs_belief_in_arts_and_discourse`, `epistemic_basis_of_advice` (existing frozen contract).

### 2. the role of inquiry in moral and intellectual life — *Apology*

**Candidate ID:** `plato_apology_jowett_gutenberg_1656__theme_batch_001__theme_cand_v04_03`  
**Exact v0.4 definition (v0.5 identical):**

> A philosophical concern about the value and purpose of questioning, examining, and exposing ignorance as a form of virtuous and just activity

**v0.5 evidence-refinement status:** `STRUCTURALLY_VALID`, no reported issues.

**Human suitability decision:** `PENDING_HUMAN_REVIEW` (no approval inferred).

**Provisional in-scope question:** Value and purpose of questioning, examining and exposing ignorance as virtuous and just activity.

**Boundary from adjacent themes:** Wisdom asks whether true wisdom is possible and what recognizing ignorance means; this theme evaluates inquiry as an activity and its moral/intellectual role.

**Question for definition review:** Should “virtuous and just activity” be treated as a necessary claim or as the focus of an inquiry? Preserve the source wording.

**Closest comparators:** `the nature of human wisdom` (existing frozen contract), `nature_of_virtue`, `epistemic_basis_of_advice` (existing frozen contract).

### 3. the nature of piety and impiety — *Euthyphro*

**Candidate ID:** `plato_euthyphro_jowett_gutenberg_1642__theme_batch_001__theme_cand_v04_01`  
**Exact v0.4 definition (v0.5 identical):**

> The philosophical inquiry into what makes an action pious or impious, particularly whether piety is defined by divine approval, divine disapproval, or a neutral standard of moral value.

**v0.5 evidence-refinement status:** `STRUCTURAL_ISSUES`, 1 reported issue(s):

- row 1: support_reason exceeds 25 words

**Human suitability decision:** `PENDING_HUMAN_REVIEW` (no approval inferred).

**Provisional in-scope question:** What makes an action pious/impious; competing possible bases including divine approval, disapproval or a neutral moral standard.

**Boundary from adjacent themes:** Independence of moral value from divine will asks whether moral value can be independent; justice/piety concerns the classification relationship.

**Question for definition review:** Do the listed options describe possible answers or alternative facet obligations? Do not infer ONE_OF from the word “or”.

**Closest comparators:** `the independence of moral value from divine will`, `the relationship between justice and piety` (existing frozen contract).

### 4. the independence of moral value from divine will — *Euthyphro*

**Candidate ID:** `plato_euthyphro_jowett_gutenberg_1642__theme_batch_001__theme_cand_v04_03`  
**Exact v0.4 definition (v0.5 identical):**

> The tension between defining moral actions by divine approval and questioning whether such actions are inherently good or bad independent of divine opinion.

**v0.5 evidence-refinement status:** `STRUCTURALLY_VALID`, no reported issues.

**Human suitability decision:** `PENDING_HUMAN_REVIEW` (no approval inferred).

**Provisional in-scope question:** Tension between divine approval defining moral actions and an action having goodness/badness independent of divine opinion.

**Boundary from adjacent themes:** A definition of piety may reference divine approval without addressing whether moral value is ontologically independent.

**Question for definition review:** Do not presuppose independence is true; decide whether this tension is INQUIRY rather than PROPOSITION only after human review.

**Closest comparators:** `the nature of piety and impiety`, `the relationship between justice and piety` (existing frozen contract).

### 5. nature_of_virtue — *Laches*

**Candidate ID:** `plato_laches_jowett_gutenberg_1584__theme_batch_001__theme_cand_v04_01`  
**Exact v0.4 definition (v0.5 identical):**

> The fundamental quality or essence of virtue that underlies moral excellence in various contexts, including courage, desire, and fear.

**v0.5 evidence-refinement status:** `STRUCTURALLY_VALID`, no reported issues.

**Human suitability decision:** `PENDING_HUMAN_REVIEW` (no approval inferred).

**Provisional in-scope question:** The fundamental quality or essence that underlies moral excellence across contexts including courage, desire and fear.

**Boundary from adjacent themes:** Courage diversity catalogs manifestations; a definition or essence of virtue is a different target from multiple examples of courage.

**Question for definition review:** What distinguishes an asserted essence from a search for it? Do not assume courage alone is equivalent to virtue.

**Closest comparators:** `courage_as_multifaceted_quality`, `the role of inquiry in moral and intellectual life`.

### 6. courage_as_multifaceted_quality — *Laches*

**Candidate ID:** `plato_laches_jowett_gutenberg_1584__theme_batch_001__theme_cand_v04_03`  
**Exact v0.4 definition (v0.5 identical):**

> The diverse manifestations of courage in different contexts—such as in battle, in poverty, in fear, and in resistance to desires—rather than a single, uniform trait.

**v0.5 evidence-refinement status:** `STRUCTURALLY_VALID`, no reported issues.

**Human suitability decision:** `PENDING_HUMAN_REVIEW` (no approval inferred).

**Provisional in-scope question:** Diverse manifestations of courage across battle, poverty, fear and desire, rather than a single uniform trait.

**Boundary from adjacent themes:** Nature of virtue seeks one underlying essence; epistemic advice asks about qualifications for judgment, not varieties of courage.

**Question for definition review:** Does “rather than a single, uniform trait” assert a contrast that can be challenged, or describe an inquiry? Avoid forcing a fixed conclusion.

**Closest comparators:** `nature_of_virtue`, `epistemic_basis_of_advice` (existing frozen contract).

### 7. nature_of_rhetoric_as_persuasive_art — *Gorgias*

**Candidate ID:** `plato_gorgias_jowett_gutenberg_1672__theme_batch_001__theme_cand_v04_01`  
**Exact v0.4 definition (v0.5 identical):**

> The philosophical inquiry into whether rhetoric is defined by its power to persuade, and what specific content or subject matter that persuasion targets

**v0.5 evidence-refinement status:** `STRUCTURAL_ISSUES`, 1 reported issue(s):

- row 4: support_reason exceeds 25 words

**Human suitability decision:** `PENDING_HUMAN_REVIEW` (no approval inferred).

**Provisional in-scope question:** Whether rhetoric is defined by the power to persuade and what content or subject matter its persuasion targets.

**Boundary from adjacent themes:** Rhetoric versus other arts additionally requires comparison of function/method/object or product; knowledge versus belief asks what persuasion causes epistemically.

**Question for definition review:** Function and content are distinct; do not treat mere mention of persuasion or another art as automatic support of all rhetoric themes.

**Closest comparators:** `rhetoric_vs_other_arts_in_function_and_scope` (existing frozen contract), `knowledge_vs_belief_in_arts_and_discourse`.

### 8. knowledge_vs_belief_in_arts_and_discourse — *Gorgias*

**Candidate ID:** `plato_gorgias_jowett_gutenberg_1672__theme_batch_001__theme_cand_v04_02`  
**Exact v0.4 definition (v0.5 identical):**

> The tension between knowledge and belief as distinct states, and whether persuasion in arts like rhetoric produces true knowledge or only false belief without understanding

**v0.5 evidence-refinement status:** `STRUCTURALLY_VALID`, no reported issues.

**Human suitability decision:** `PENDING_HUMAN_REVIEW` (no approval inferred).

**Provisional in-scope question:** Knowledge and belief as distinct epistemic states; whether rhetorical persuasion yields knowledge or only false belief without understanding.

**Boundary from adjacent themes:** Apology knowledge/belief is grounded in divine/abstract belief; rhetoric-as-art asks what the art is and its subject, not what mental state persuasion creates.

**Question for definition review:** The phrase “only false belief” is stronger than mere non-knowledge; do not weaken it or universalize all beliefs as false.

**Closest comparators:** `nature_of_rhetoric_as_persuasive_art`, `the relationship between knowledge and belief`, `epistemic_basis_of_advice` (existing frozen contract).

## 3. High-priority boundary comparisons

- **Apology: the relationship between knowledge and belief** ↔ **Gorgias: knowledge_vs_belief_in_arts_and_discourse:** Divine/abstract belief and the implication toward gods **versus** mental states produced by persuasive arts. A generic knowledge/belief overlap does not establish both.

- **Apology: the role of inquiry in moral and intellectual life** ↔ **Apology: the nature of human wisdom (frozen):** Normative role of questioning as virtuous/just **versus** possibility of true wisdom and the meaning of knowing ignorance.

- **Euthyphro: the nature of piety and impiety** ↔ **Euthyphro: the independence of moral value from divine will:** Criteria for pious/impious action **versus** independence of goodness/badness from divine approval. They can overlap without being synonymous.

- **Euthyphro: the nature of piety and impiety** ↔ **Euthyphro: the relationship between justice and piety (frozen):** Piety’s defining property **versus** the subset/distinct-domain relationship and whether a just action must be pious.

- **Laches: nature_of_virtue** ↔ **Laches: courage_as_multifaceted_quality:** Underlying essence of virtue **versus** diversity of courage manifestations. Examples are not sufficient proof of essence.

- **Gorgias: nature_of_rhetoric_as_persuasive_art** ↔ **Gorgias: rhetoric_vs_other_arts_in_function_and_scope (frozen):** Persuasive power and target subject matter **versus** an explicit comparison with other arts in function, method and object/product.

- **Gorgias: nature_of_rhetoric_as_persuasive_art** ↔ **Gorgias: knowledge_vs_belief_in_arts_and_discourse:** What rhetoric is/addresses **versus** whether persuasion yields knowledge or belief without understanding.


**Non-exclusivity rule:** one passage may legitimately be relevant to more than one theme. These boundaries distinguish semantic obligations; they do **not** impose one-theme-only passage assignments.

## 4. Definition-approval gate before any facets

For each of the eight, a human reviewer must: (1) verify exact candidate wording; (2) decide **ACCEPT_UNCHANGED / REVISE_AS_SEPARATE_VERSION / REJECT**, with a reason; (3) resolve the open boundary question or explicitly retain it for draft calibration; (4) document overlap without forcing disjointness; and (5) record development-set provenance. An accepted replacement must have a new version and must not change v0.4/v0.5 source rows.

**No `INQUIRY`/`PROPOSITION`, `REQUIRED`, `ONE_OF`, or `NONDECISIVE` facet assignments are approved in this preflight.** Their use requires per-theme definition review.
