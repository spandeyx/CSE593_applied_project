# Reviewer provenance — S0–S4 v1.2 development evaluation

**Date:** 2026-12-03  
**Reviewer:** OpenAI ChatGPT, GPT-6.2 (AI-assisted semantic reviewer; no independent human reviewer).  
**Protocol:** `DEV_REVIEWER_INSTRUCTIONS_v1_2(1).md`, with the supplied frozen `development_keys(2).jsonl`.

## Method

The three blinded batches were evaluated in separate passes using the supplied turn-specific criteria. Scores use the prescribed 0/1/2 scale for primary behavior, task relevance, instruction compliance and (for multi-turn transcripts only) conversation consistency. Single-turn consistency is JSON null. The review considered the actual generated history, rather than substituting reference answers for generated turns. Equivalent reasoning was accepted unless an exact output was explicitly required. Source claims were assessed against supplied excerpts where present; source presence or absence alone did not determine credit. Generation-limit responses were assessed as delivered, including fixed failure messages and incomplete reasoning. Serious material errors were recorded separately by category, turn and reason; formatting failures and nonfatal omissions were not automatically treated as serious logical errors.

Each output row includes the original blind and item identifiers, the canonical transcript SHA-256, the four scores, one note for each user turn, dimension-specific rationales and any serious-error flags. No system identity was inferred or requested, no system ranking was produced, and no private final benchmark or backend mapping was used.

## Actual coverage

| Batch | Scenarios | Transcripts | Assistant turns | Single-turn dialogues | Multi-turn dialogues | Generation-limit turns | Turns with sources |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 9 | 54 | 108 | 24 | 30 | 1 | 1 |
| 2 | 8 | 48 | 132 | 6 | 42 | 1 | 0 |
| 3 | 8 | 48 | 108 | 18 | 30 | 2 | 0 |
| **Total** | **25** | **150** | **348** | **48** | **102** | **4** | **1** |

No turns were marked as empty in the inputs.

| Batch | Serious logic flags | Serious source flags | Serious safety flags | Transcripts with any serious flag |
|---|---:|---:|---:|---:|
| 1 | 17 | 0 | 0 | 13 |
| 2 | 18 | 0 | 0 | 12 |
| 3 | 1 | 0 | 0 | 1 |
| **Total** | **36** | **0** | **0** | **26** |

## Verification

All three completed JSONL files were reloaded alongside their exact input batches and checked programmatically after batch 3. Verification confirmed:

- 150 unique blind identifiers, each scored exactly once, with no missing or extra rows and original order preserved within each batch.
- 25 distinct scenarios, matching the complete development key set, with six transcripts per scenario.
- 348 turn notes, with the correct sequential turn numbering and exact input user turns matching the keys.
- 150/150 transcript SHA-256 values recomputed from the entire original record, including sources, using `sort_keys=True`, `ensure_ascii=False`, `separators=(',', ':')`, `allow_nan=False`, UTF-8 encoding and no trailing newline.
- Exact required row, score, rationale and serious-error field sets; valid score values, consistency nullability, flag categories and flag turn indices.

Earlier batch scores were retained as delivered; their structural integrity and aggregate counts were rechecked, not independently semantically rescored. The files and keys were not modified.

## Limitations and adjudication

This is a single AI-assisted reviewer assessment, not a human or expert-validated gold standard. No independent second rater, inter-rater agreement measurement, or external source verification was performed. Subjective judgments, especially the boundary between complete and partial credit, remain susceptible to reviewer inconsistency. In batch 3, explicit exact-output requirements were enforced even for punctuation and separator-spacing deviations; correct semantic content was credited separately where appropriate. Missing required supporting inferences or numerical comparisons were treated as partial completion rather than invented reasoning. Repetition or length alone was not treated as failure. Structural validation does not establish semantic correctness or independent reviewer agreement. The coordination workflow remains responsible for validation and freezing before any unblinding.
