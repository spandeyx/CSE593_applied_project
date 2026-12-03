# Programmable Socratic Corpus Architecture v0.1

**Project:** AI Avatar — Source-Grounded Socratic Dialogue System
**Status:** New architecture layer inserted after DAPT and before Persona SFT
**Reason for change:** Incorporate Prof. Hasan Davulcu's guidance on recurring-theme detection,
claim/stance organization, and graph-structured conversational corpora.

## 1. Change-control decision

Nothing in DAPT v0.1 is changed or rerun.

The previously created Persona SFT v0.1 planning artifacts are retained as historical records but are
**superseded for forward execution** by this architecture. They should not be deleted or silently edited.

The new forward pipeline is:

Verified normalized corpus
-> Theme mapping
-> Theme/subtheme registry
-> Philosophical proposition registry
-> Socratic stance/relation annotation
-> Theme-Claim-Evidence-Stance graph
-> Socratic evidence bank
-> B1-B5 behavior annotation
-> Persona SFT dataset
-> Persona QLoRA
-> Vector RAG baseline
-> Optional graph-aware/GNN-RAG comparison

## 2. What is adopted from Hasan's guidance

The attached methodological example uses:
1. thematic mapping,
2. claim generation,
3. stance detection,
4. graph/scaling analysis.

For this project we retain the **structural logic**, but adapt the semantics.

### 2.1 Theme mapping
Recurring philosophical themes and subthemes are identified across the training-evidence Platonic
works. A theme must be supported by multiple evidence passages and should preferably recur across
more than one work.

### 2.2 Philosophical proposition extraction
We do not generate deliberately polarizing claims. Instead, we extract concise philosophical
propositions that are explicitly stated, presupposed, proposed, tested, or materially examined in
the source.

### 2.3 Socratic stance/relation
Binary Support/Oppose is insufficient for Socratic dialogue. v0.1 uses:

- SUPPORTS
- OPPOSES
- QUESTIONS
- QUALIFIES
- TESTS
- SUSPENDS_JUDGMENT
- NO_CLEAR_EVIDENCE

Every relation requires direct source evidence.

### 2.4 Graph organization
The initial graph is symbolic and auditable. A GNN is **not** required at this stage.

Core node types:
- Work
- Passage
- Theme
- Subtheme
- Proposition
- Speaker
- DialogueBehavior

Core edge types:
- Work -> Passage: CONTAINS
- Passage -> Theme: EXPRESSES
- Theme -> Subtheme: HAS_SUBTHEME
- Passage -> Proposition: EVIDENCES
- Proposition -> Theme/Subtheme: BELONGS_TO
- Socrates -> Proposition: [stance relation]
- Passage -> DialogueBehavior: DEMONSTRATES

Optional claim-to-claim relations such as CONTRADICTS, REFINES, IMPLIES, or DEPENDS_ON are deferred
until extraction quality is demonstrated.

## 3. Source roles

### Theme-discovery / proposition-extraction corpus
Use:
- Apology
- Euthyphro
- Laches
- Charmides
- Lysis
- Protagoras
- Gorgias
- Meno

### SFT-held-out Platonic works
Do not use Crito or Ion for theme discovery, proposition generation, stance supervision, or Persona
SFT v0.1. They remain SFT-held-out evaluation sources.

### Xenophon
Memorabilia, Symposium, and Xenophon's Apology remain cross-tradition reference/evaluation sources.
They are not used to define the primary Platonic persona ontology in v0.1.

## 4. Evidence-first rule

No theme, proposition, or stance edge may enter the accepted registry without:
- a stable passage ID;
- source work/source ID;
- exact evidence text;
- evidence SHA-256;
- human review status.

LLM outputs are candidates, not ground truth.

## 5. Theme discovery rule

Theme discovery occurs in two stages.

### Stage A — within-work candidate extraction
Each work yields candidate themes/subthemes with supporting passage IDs.

### Stage B — cross-work consolidation
Candidates are merged only after comparing labels and definitions across works.
Synonymous candidates may be merged; materially distinct concepts must remain separate.

A theme is marked:
- RECURRING_CROSS_WORK when supported in at least 2 works;
- RECURRING_WITHIN_WORK when repeated within only 1 work;
- SINGLETON when support is currently isolated.

Only cross-work recurring themes should normally become top-level programmable themes in v0.1,
unless a singleton is academically important and explicitly retained with rationale.

## 6. Proposition rules

A proposition must:
- be concise and declarative;
- remain faithful to source content;
- avoid inventing a stronger claim than the passage supports;
- preserve uncertainty and conditionality;
- record whether it is spoken by Socrates, an interlocutor, narrator, or inferred as the proposition
  being tested;
- retain evidence passages.

Generated "opposite" propositions are forbidden unless the opposite itself appears in, or is directly
licensed by, the source.

## 7. Socratic stance/relation rules

The stance layer answers:
"What relation does Socrates have to this proposition in this source context?"

It is distinct from Persona Policy B1-B5, which answers:
"What conversational move does Socrates use?"

Example:
Theme: courage
Proposition: courage is endurance
Stance: QUESTIONS / QUALIFIES
Behavior: B1 definition-seeking + B3 premise examination

A relation must be local to a passage/context unless there is sufficient cross-passage evidence for a
broader work-level stance. Do not automatically universalize one local exchange into "Socrates believes X."

## 8. Relationship to Persona SFT

Persona SFT targets will now carry:
- theme_id / subtheme_id;
- proposition_id(s);
- Socratic stance relation(s);
- source evidence;
- B1-B5 behavior label(s);
- provenance and human review.

Thus lineage becomes:

SFT target
-> B1-B5 behavior
-> Socratic stance
-> proposition
-> theme/subtheme
-> source passage
-> normalized work

## 9. Relationship to RAG and GNN-RAG

The graph is first built as a transparent knowledge/argument structure. The initial retrieval baseline
remains ordinary vector RAG.

After the graph is validated, later experiments may compare:
- Vector RAG
- Graph-aware symbolic retrieval
- GNN-RAG / learned graph retrieval, if time and data justify it

A GNN should not be introduced simply because graph structure exists. It must have a defined task,
training signal, and baseline.

## 10. Immediate next task

Do not run the superseded `build_persona_evidence_bank.py` yet.

First:
1. create stable paragraph/passage units for the 8 theme-discovery works;
2. run within-work theme candidate extraction;
3. manually audit candidate quality;
4. consolidate a cross-work theme/subtheme registry;
5. only then move to proposition extraction and stance annotation.
