# S2 v1.0 adapter-strength recovery — blinded reviewer provenance

## Review identity and scope

- Reviewer: ChatGPT (OpenAI GPT-6.2), AI semantic reviewer; exact serving snapshot not exposed.
- Review date: 2026-11-29.
- Scope: development comparison only; 25 scenarios, five blinded conversations per scenario.
- Inputs: `REVIEWER_INSTRUCTIONS.md`, `development_keys.jsonl`, and `blinded_review.jsonl` from the submitted recovery review ZIP.
- Package SHA-256: `2ab9d447d76dff34785e8010bcc9ea1239306a83862a48197c28e5ab682a086c`.
- The repeated upload `sweep_review(1).zip` was verified byte-for-byte identical to `sweep_review.zip`. The completed review of this same package was retained and validated rather than counted as a second independent review.

## Method

The frozen reviewer instructions and scenario-specific development keys governed the semantic assessment. Conversations were reviewed in internal batches, with each transcript judged against the required behavior, the actual user requests, the permitted equivalent answers, and its own generated dialogue history. The designated B1–B5 or NONE behavior was scored separately from task relevance, instruction compliance and multi-turn consistency on the prescribed 0–2 integer scale. Single-turn consistency was recorded as JSON null. Concise sufficient reasoning was accepted; length, philosophical style and questioning alone did not earn credit. Material logic, source or safety errors were considered separately from nonfatal omissions and formatting lapses. Turn-specific notes and dimension-specific rationales accompany the scores. All four generation-limit turns were assessed as emitted, including incomplete arguments and repetitive or contradictory reasoning; no missing continuation was supplied.

No earlier evaluation-stage scores, arm mapping, inferred model identities, or private final benchmark were used. No checkpoint or configuration was selected. Source transcripts and frozen keys were not modified. The requested `sweep_` filename prefix is the only output naming change relative to the generic filenames in the instructions; the JSONL record schema is unchanged.

## Coverage and mechanical validation

| Check | Result |
|---|---:|
| Frozen development scenarios | 25 |
| Conversations reviewed and exported | 125 / 125 |
| Assistant turns covered by notes | 290 / 290 |
| Unique blind IDs | 125 |
| Conversations per scenario | 5 |
| Single-turn conversations | 40 |
| Multi-turn conversations | 85 |
| Generation-limit assistant turns | 4 / 4 |
| Empty assistant turns | 0 |
| Canonical transcript SHA-256 matches | 125 / 125 |
| Item ID and frozen key matches | 125 / 125 |
| User-turn text mismatches against frozen keys | 0 |
| Duplicate or missing score records | 0 |
| Invalid score values, consistency nulls, or record fields | 0 |

The exported JSONL was parsed and checked against the input records. Canonical transcript hashes were recomputed using UTF-8 JSON with `sort_keys=True`, `ensure_ascii=False`, `separators=(',', ':')`, `allow_nan=False`, and no appended newline. Each row has exactly the required top-level fields and four score/rationale dimensions; each transcript has one indexed note per user/assistant turn. Serious-error records were checked for valid categories, turn indices and nonempty reasons. There are 35 serious logic flags across 25 conversations; no source or safety flags were assigned. These are reviewer judgments, not automatically proven error classifications.

Score file SHA-256: `a1cb0ef8870cb228bc24961b337892ee65ceb8de587ca58b058f3e1c43f5cdb5`.

## Limitations

This is a single AI-assisted semantic review, not a human or expert adjudication and not an independently replicated rating. Borderline distinctions, particularly between partial and material failures, remain judgment-dependent. Mechanical validation confirms coverage, identity preservation and schema conformity, not semantic correctness or inter-rater reliability. The score file is supplied for the owner's validation and freezing procedure; no unblinding or training authorization is implied.
