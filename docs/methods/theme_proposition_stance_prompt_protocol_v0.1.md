# Theme / Proposition / Stance Prompt Protocol v0.1

This protocol adapts Prof. Hasan Davulcu's supplied Theme -> Claim -> Stance workflow to the
Socratic primary-text corpus.

## P1A — Within-work thematic mapping

Input:
- one Platonic work represented as stable passage records with passage IDs.

Task:
Identify candidate recurring philosophical themes and subthemes within this work.

Rules:
1. A theme is a substantive philosophical topic or problem repeatedly examined, not merely a frequent word.
2. Every theme/subtheme must cite at least two supporting passage IDs when possible.
3. Keep labels brief and descriptive.
4. Preserve distinctions between related but non-equivalent ideas.
5. Do not infer Socrates' final belief merely from a proposition being discussed.
6. Return source-grounded candidates only; do not use outside knowledge.

Output fields:
- candidate_theme_label
- candidate_definition
- candidate_subthemes
- supporting_passage_ids
- brief_evidence_rationale
- recurrence_strength: HIGH / MEDIUM / LOW

## P1B — Cross-work thematic consolidation

Input:
- candidate theme inventories from all eight theme-discovery Platonic works.

Task:
Construct a global theme/subtheme registry.

Rules:
1. Merge candidates only when their meanings are substantively equivalent.
2. Mark each accepted theme as:
   - RECURRING_CROSS_WORK
   - RECURRING_WITHIN_WORK
   - SINGLETON
3. Preserve source-work membership.
4. Give each accepted theme a stable ID: TH_001, TH_002, ...
5. Give subthemes stable IDs under their parent: STH_001_01, ...
6. Do not force every work into every theme.
7. Do not use Crito, Ion, or Xenophon during v0.1 theme consolidation.

## P2 — Source-grounded philosophical proposition extraction

Input:
- accepted theme/subtheme;
- passages assigned to that theme.

Task:
Extract concise philosophical propositions that are stated, proposed, presupposed, tested, challenged,
or materially examined in the passages.

Rules:
1. Do not invent an "opposite" proposition merely for symmetry.
2. Preserve qualifications and conditionals.
3. Identify the proposition's immediate speaker/source role:
   SOCRATES / INTERLOCUTOR / NARRATOR / INFERRED_TEST_PROPOSITION.
4. Every proposition must cite one or more passage IDs.
5. Assign stable IDs: CL_0001, CL_0002, ...
6. Near-duplicate propositions should be flagged for later consolidation.

## P3 — Socratic stance/relation annotation

Input:
- proposition;
- source passage context involving Socrates.

Task:
Classify Socrates' local relation to the proposition as exactly one primary relation:

- SUPPORTS
- OPPOSES
- QUESTIONS
- QUALIFIES
- TESTS
- SUSPENDS_JUDGMENT
- NO_CLEAR_EVIDENCE

Rules:
1. Classify the local source context, not "what Socrates really believed" globally.
2. Provide an evidence-based explanation.
3. If the passage supports multiple readings, prefer SUSPENDS_JUDGMENT or NO_CLEAR_EVIDENCE over false certainty.
4. Record confidence HIGH / MEDIUM / LOW.
5. Do not assign B1-B5 here; those are a separate dialogue-behavior annotation stage.

## P4 — Graph materialization

Convert APPROVED records only into the symbolic graph.

Core edges:
- Work -> Passage: CONTAINS
- Passage -> Theme: EXPRESSES
- Theme -> Subtheme: HAS_SUBTHEME
- Passage -> Proposition: EVIDENCES
- Proposition -> Theme/Subtheme: BELONGS_TO
- Socrates -> Proposition: stance relation

Do not train a GNN at this stage.
