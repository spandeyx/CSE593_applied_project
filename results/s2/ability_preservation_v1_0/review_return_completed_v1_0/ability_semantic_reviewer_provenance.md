# Ability-preservation semantic reviewer provenance

## Scope and reviewer identity

- Review date: 2026-11-29.
- Reviewer: ChatGPT (GPT-6.2), AI-assisted semantic review; not independent human approval or human-validated annotation.
- Input archive: `ability_semantic_review_50(1).zip`.
- Governing files: `SEMANTIC_REVIEW_INSTRUCTIONS.md` and `matched_no_rag_prompt.txt`, both read in full before adjudication.
- Review scope: all 50 exact synthetic candidate records and all 86 assistant targets; training-candidate semantic review only, not development or final evaluation.
- Evidence boundary: actual matched system prompt and the supplied user turns, with prior assistant targets used only as dialogue history. No external source lookup, development answers, prior scores, arm mapping, or private final benchmark access was used. Behavior labels were treated as descriptive rather than mandatory moves.

## Method

1. Extracted the package and verified all three supplied SHA-256 checksums. Confirmed the extracted files match the archived bytes.
2. Read the exact user/assistant exchanges in original order in three manageable groups (001–017, 018–034, 035–050). Independently examined each candidate and every supervised assistant target, including terse literal outputs, against its actual instructions and dialogue history.
3. Checked deductions, countermodels, necessary/sufficient conditions, quantifier scopes, compatibility, changed premises, confidence and evidence claims; recomputed arithmetic and checked cumulative state, rounding, units, ordering, JSON validity and exact formatting where relevant. The matched prompt permits direct answers and does not require a question. Did not reward length or philosophical style.
4. Applied the candidate-level PASS/HOLD/BLOCK definitions as provided; a candidate is not passed if a target is judged borderline or requires clarification. Wrote one specific rationale per candidate, in original order. No candidate was edited. The record schema does not include separate turn-level dispositions; the rationales address all turns of each candidate.
5. Computed SHA-256 of the entire parsed candidate serialized as UTF-8 with Python `json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)`, with no appended newline. The hashes include all record fields, not just dialogue text. Reloaded the output and verified identifier uniqueness, exact input order, exact four-field schema, allowed statuses, nonempty rationales and every candidate hash.

## Coverage and dispositions

| Candidate disposition | Candidates | Assistant targets within those candidates |
|---|---:|---:|
| PASS | 49 | 84 |
| HOLD | 1 | 2 |
| BLOCK | 0 | 0 |
| Total | 50 | 86 |

The assistant-target column counts targets belonging to candidates of each disposition; it does not imply that every target of a held candidate is defective. Coverage was 50/50 candidates and 86/86 assistant targets, with one disposition per identifier and no omissions or duplicates. There were 23 single-turn, 18 two-turn and 9 three-turn candidates.

### Borderline decision

- `s2v1ap_013_r0` — HOLD. Both core deductions are correct. The final clause of the second answer could reasonably be read as conditional on the existence of a cardholder without a ticket, in which case it is valid. However, the wording could also suggest that the new necessity rule unconditionally requires qualifying the membership sufficiency rule. Both rules can coexist if membership cardholders also have tickets. The reviewer chose a conservative HOLD under the explicit ambiguity/borderline provision; this is not a finding of materially false core logic. No target was rewritten.

## Integrity fingerprints

- Input ZIP SHA-256: `d68dd76051c2a0e10a2c71db3411ceee5da2e66b160a7e8eb51bfda54edc61f4`
- Original `candidates.jsonl` SHA-256: `d3722e0e3dc625c28cf31e44598a11084b6938a2e246702b95d9e42f2011268d`
- `SEMANTIC_REVIEW_INSTRUCTIONS.md` SHA-256: `45b45f67aa315d9f0029924450e54e9c148c8fddff218579d0e60b26c4b66f1f`
- `matched_no_rag_prompt.txt` SHA-256: `93109b0ffcf68906adc47acdac824d1ecac6b0f5574967f0022adf0a1beff0b6`
- Output `ability_semantic_review_50.jsonl` SHA-256: `b62f2dee8ce1c6e08476c6c17b50a32af3c9dfe32c1695f70aca1d73c9e1a794`
- All 50 canonical record hashes matched on verification. Original input file bytes remained unchanged.

## Limitations and authorization boundary

This is one AI review, not independent human adjudication, inter-rater validation, external evidence verification, or an empirical measurement of actual trained-model ability preservation. Semantic judgments, including the conservative HOLD, can be revisited by an authorized human reviewer. Minor ordinary-language approximations that preserve the intended task meaning were not treated as material defects (e.g., the questionnaire venue wording and the everyday description of calibration). No external benchmark overlap determination was made. The private evaluator must separately screen the exact original candidate bytes; the coordinator may take only the intersection of PASS dispositions under the prescribed process. All non-PASS candidates are withheld. This review grants no training authorization and does not modify any candidate.
