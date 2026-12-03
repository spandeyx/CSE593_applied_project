# Persona SFT Data Specification v0.2

**Supersedes for forward execution:** Persona SFT Data Specification v0.1  
**Reason:** Adds the theme -> proposition -> Socratic stance layer requested by project guidance.

## Core change

Persona SFT examples are no longer created directly from raw/source evidence candidates.

Required lineage is now:

normalized source
-> passage_id
-> theme/subtheme
-> proposition
-> Socratic stance relation
-> B1-B5 behavior annotation
-> SFT target

## Required metadata additions

Every accepted Persona SFT example must now include:
- `theme_id`
- optional `subtheme_id`
- one or more `proposition_ids`
- `stance_relations`
- passage evidence IDs/hashes
- primary B1-B5 behavior
- secondary B1-B5 behaviors
- family_id
- provenance
- human review status

## Source roles

Unchanged from v0.1:
- Persona/theme training sources: Apology, Euthyphro, Laches, Charmides, Lysis, Protagoras, Gorgias, Meno
- SFT-held-out: Crito, Ion
- Cross-tradition reference: Xenophon Memorabilia, Symposium, Apology

## Deprecated immediate step

Do not run `build_persona_evidence_bank.py` as the next pipeline step.

It remains a historical v0.1 artifact but is superseded by:
1. `build_corpus_structure_passages.py`
2. thematic mapping
3. proposition extraction
4. stance annotation
5. graph materialization

A revised evidence-bank builder will be created after the accepted graph/registries exist.

## Evaluation protection

Crito and Ion remain excluded from:
- theme discovery,
- proposition extraction for training,
- stance supervision,
- B1-B5 Persona SFT supervision.

They may later be analyzed only for frozen SFT-held-out evaluation.

## GNN policy

The graph layer is mandatory as an auditable representation.
A learned GNN is optional and requires a later task definition and baseline.
