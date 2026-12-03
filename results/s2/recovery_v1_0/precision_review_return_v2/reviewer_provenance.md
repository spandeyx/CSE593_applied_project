# Reviewer provenance — S2 v1.0 precision recovery development evaluation

**Review date:** 2026-11-29  
**Reviewer:** ChatGPT, GPT-6.2 (AI-assisted semantic reviewer; exact internal build identifier unavailable)  
**Scope:** Blinded development evaluation only.

## Method

Extracted `precision_review.zip` and read `REVIEWER_INSTRUCTIONS.md`, all 25 records of `development_keys.jsonl`, and all 100 records of `blinded_review.jsonl`. The supplied development keys were the frozen reference. No prior evaluation scores, model/arm mappings, private final benchmark, or external evidence were consulted. No configuration or checkpoint was selected.

Reviewed each conversation and its actual assistant responses against the corresponding turn-specific required characteristics, constraints, material-error criteria and designated primary behavior. Reviewed in scenario-sized batches, assigning separate conversation-level ordinal scores (0/1/2) for primary behavior, task relevance, instruction compliance and, when applicable, conversation consistency. No hypothetical reference response was substituted for generated history. Equivalent reasoning was accepted unless exact output was required. Each record contains individually written turn notes, dimension rationales and any serious-error flags. Minor omissions, ambiguous wording and format failures were distinguished from serious material errors; brevity or length alone did not determine scores.

All 21 responses marked as reaching the generation limit were assessed exactly as supplied. Complete reasoning preceding a cutoff was credited; repetitive or unfinished reasoning was not assumed to contain an ungenerated conclusion. No empty responses were present. A final review pass checked score/rationale alignment, error severity and coverage. The ordinal scores are semantic judgments, not automatically calculated from turn notes or token length.

## Coverage and structural verification

| Check | Result |
|---|---:|
| Development scenarios | 25/25 |
| Blinded conversations | 100/100 |
| Assistant turns with individual notes | 232/232 |
| Unique blind identifiers | 100 |
| Conversations per scenario | 4 each |
| Single-turn conversations (consistency null) | 32 |
| Multi-turn conversations (consistency scored) | 68 |
| Generation-limit responses reviewed | 21/21 |
| Empty responses | 0 |
| Exact blind-ID and item-ID matches | 100/100 |
| Canonical transcript SHA-256 matches | 100/100 |
| Prescribed row, score, rationale and flag field validation | 100/100 |
| Missing or duplicate conversations | 0 |

The output preserves input transcript order. For every original transcript record, SHA-256 was calculated from UTF-8 JSON serialized with `sort_keys=True`, `ensure_ascii=False`, `separators=(',', ':')`, `allow_nan=False`, and no trailing newline. The completed JSONL was parsed again, and IDs, hashes, score types/ranges, null applicability, turn-note counts, turn numbering and error-flag categories/turn indices were checked against the source records. The supplied keys and transcripts were not modified.

## Limitations

This is a single AI-assisted review, not a human or expert adjudication. No independent second rater, human validation, inter-rater agreement measurement or external source verification was performed. Borderline decisions about consequential omissions, partial instruction retention, materiality of an erroneous intermediate inference, and the adequacy of a completed argument followed by repetition involve reviewer judgment. Structural validation establishes coverage and schema integrity, not independent confirmation that every semantic score is correct. The results should be treated as a blinded development-review artifact, not a final benchmark result or configuration-selection decision.
