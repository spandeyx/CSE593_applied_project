# Data-Layer Specification v0.1

**Project:** AI Avatar — Source-Grounded Socratic Dialogue System  
**Status:** Frozen working specification  
**Purpose:** Define how source texts and derived data are acquired, transformed, assigned experimental roles, separated, versioned, and protected from leakage.

## Governing principle

Every dataset must have a declared experimental purpose, provenance, and relationship to every other dataset. No item should enter training, retrieval, or evaluation merely because it is available.

The project distinguishes five implementation layers:

- **L0 — Canonical Source Corpus:** verified source texts and metadata from which later artifacts derive.
- **L1 — DAPT Corpus:** unlabeled domain text used for continued causal-language-model pretraining.
- **L2 — RAG Evidence Corpus:** passage-level evidence and metadata retrieved at inference time.
- **L3 — Persona-SFT Corpus:** supervised conversational examples intended to teach the frozen persona-policy behaviours.
- **L4 — Evaluation Layer:** protected data used to measure retrieval, faithfulness, persona behaviour, anachronism handling, source conflicts, multi-turn consistency, and system-level performance.

---

## L0 — Canonical Source Corpus

The canonical source corpus is the source of truth. It contains the exact philosophical texts legally acquired and verified before task-specific transformation.

### DS1 — Preserve immutable raw source files
Original acquired files are stored unchanged under `data/sources/raw/`. Cleaning or correction must create a derived normalized version rather than overwrite the acquired file.

### DS2 — Assign permanent source identifiers
Every canonical source receives a stable `source_id`. Derived records reference this identifier rather than relying only on filenames.

Example identifiers:
- `plato_meno_jowett_gutenberg_1643`
- `plato_apology_jowett_gutenberg_1656`
- `xenophon_memorabilia_dakyns_gutenberg_1177`

### DS3 — Record provenance and licensing
Every canonical source should record, where applicable:

- `source_id`
- `author`
- `work`
- `tradition`
- `translator`
- `edition`
- `publication_year`
- `repository`
- `source_url`
- `license_status`
- `canonical_citation_scheme`
- `acquisition_date`
- `file_hash`
- `processing_version`

A source whose provenance or permitted use cannot be reasonably established does not enter the experimental corpus.

---

## L1 — DAPT Corpus

The DAPT corpus exists to support domain-adaptive continued pretraining. Its role is domain learning rather than explicit persona supervision.

### DS4 — Keep DAPT as domain-text training
DAPT contains cleaned philosophical/domain text. It must not contain persona-style user/assistant supervision or final evaluation prompts/targets.

### DS5 — Assign DAPT train/validation partitions before chunking
Train/validation assignment should occur at the work level, before tokenization or chunk creation, unless a later documented corpus audit demonstrates that another grouping level is methodologically preferable.

This reduces leakage caused by highly similar neighbouring passages entering both training and validation.

---

## L2 — RAG Evidence Corpus

The RAG corpus supplies external source evidence at inference time.

### DS6 — RAG records represent evidence, not ideal answers
RAG records contain passage text and provenance metadata, such as:

- `passage_id`
- `source_id`
- `author`
- `work`
- `speaker` (when reliably recoverable)
- `canonical_citation`
- `translator`
- `text`

They do not contain persona scores, expected assistant answers, or gold response labels.

### DS7 — Separate retrieval evaluation from the evidence index
Retrieval evaluation queries, relevance judgments, and gold passage identifiers are stored separately from the evidence index so retrieval quality can be evaluated independently.

---

## L3 — Persona-SFT Corpus

The persona-SFT corpus provides explicit supervised examples of desirable conversational behaviour. Its behavioural targets are defined by `persona_policy_v0.2.md`:

- B1 — Definitional inquiry
- B2 — Clarificatory inquiry
- B3 — Premise elicitation and examination
- B4 — Inconsistency exposure
- B5 — Epistemic non-overclaiming and revisability

### DS8 — Give every SFT example an explicit behavioural purpose
At minimum, each example should retain:

- `example_id`
- `behaviour_labels`
- `source_basis`
- `construction_method`
- `review_status`
- `split`

### DS9 — Keep construction methods distinguishable
Source-derived, human-authored, and LLM-assisted synthetic examples remain explicitly labelled rather than being merged into an undocumented pool.

Where model assistance is used, record where practical:
- generator model
- generation prompt/version
- generation date/version
- review status

### DS10 — Synthetic generation does not confer validity
LLM-assisted examples enter the SFT corpus only after satisfying the persona policy and the project's review criteria. Bulk generation is not treated as validated training data by default.

---

## L4 — Evaluation Layer

The evaluation layer is protected from training and is used to compare S0–S4 under fixed conditions.

### DS11 — Final evaluation items and targets do not enter training
Exact final-evaluation prompts, expected responses, rubric-specific answer targets, and equivalent derived supervision must not enter DAPT supervision, persona-SFT training, prompt-development examples, or synthetic SFT generation inputs.

### DS12 — Protect against near-duplicate leakage
Contamination checks should address not only exact duplicates but also paraphrases, templated variants, substantially equivalent scenarios, derived targets, and related multi-turn examples.

### DS13 — Record legitimate source overlap explicitly
The same primary source may legitimately serve different experimental functions (for example, as DAPT text and RAG evidence). Such overlap is not automatically leakage, but it must be recorded in a usage manifest so experimental interpretation remains transparent.

### DS14 — Separate development validation from final system evaluation
DAPT validation and other development sets may influence training/configuration choices. Final system evaluation should not repeatedly influence model development.

### DS15 — Label DAPT-seen and DAPT-held-out source conditions where practical
Where corpus size permits, final evaluation should indicate whether relevant source material was present or absent from DAPT training. This enables more careful interpretation of domain adaptation versus retrieval/generalization effects.

### DS16 — Split related SFT examples by family/group
Examples derived from the same source passage, generation seed, scenario template, paraphrase family, or multi-turn conversation should normally remain in the same split rather than being independently randomized by row.

### DS17 — Version frozen evaluation sets
Once an evaluation set is frozen, defects or replacements produce a new version (for example, `evaluation_v1.1`) with a documented changelog rather than silent edits.

### DS18 — Maintain reproducible lineage
Every derived artifact should have reconstructable lineage from canonical source through transformation steps and versions.

Example:

`raw source -> normalization script/config -> normalized text -> chunker config -> RAG passages`

or

`source passage + persona policy + SFT generation specification -> candidate example -> review -> persona-SFT release`

---

## Data roles and overlap policy

Data-layer separation concerns **experimental role**, not necessarily total disjointness of underlying books. A dialogue may legitimately appear in DAPT and RAG because the two layers serve different functions. Evaluation leakage instead concerns evaluation prompts, targets, derived supervision, near-duplicate scenarios, and other information that can compromise held-out measurement.

Any cross-layer use of a source must be visible in the source/usage manifest.

---

## Repository structure

```text
AI_Avatar/
├── docs/
│   ├── persona/
│   │   └── persona_policy_v0.2.md
│   └── data/
│       └── data_layer_spec_v0.1.md
│
└── data/
    ├── sources/
    │   ├── raw/
    │   ├── normalized/
    │   └── manifests/
    ├── dapt/
    │   ├── train/
    │   └── validation/
    ├── persona_sft/
    │   ├── train/
    │   └── development/
    ├── rag/
    │   ├── passages/
    │   ├── index/
    │   └── retrieval_eval/
    └── evaluation/
        ├── persona/
        ├── faithfulness/
        ├── anachronism/
        ├── source_conflict/
        └── multiturn/
```

## References informing this specification

- Project proposal: *AI Avatar: A Source-Grounded Socratic Dialogue System* (Fall 2026).
- Gururangan, S. et al. (2020). *Don't Stop Pretraining: Adapt Language Models to Domains and Tasks*. ACL.
- Lewis, P. et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. NeurIPS.
- The project's frozen `persona_policy_v0.2.md`.

## Change-control rule

This document is frozen as the working v0.1 data specification. Methodological changes discovered later should be issued as a new version with a dated rationale rather than silently modifying the rules after experimental results are observed.
