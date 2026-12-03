# VideoAvatar S2 — pre-registration draft v0.1 (NOT FROZEN)

## Research intervention

**S2:** Frozen S0 instruction-model lineage + persona QLoRA-SFT; **NO RAG**, **NO DAPT**. Baseline is the same S0 v0.2 prompt/model evaluation method. Model revision, tokenizer, prompt, generation parameters, SFT method and inference harness must be pinned in the final authorized contract.

**S3:** S2 adapted model + the separately frozen S1 source-aware retrieval. **S4:** DAPT-derived model + matched persona SFT + same RAG. Compare S3 vs S4 to isolate incremental DAPT, with explicit differences in initialization/checkpoints.

## Persona behaviors (from frozen policy v0.2)

1. Definitional inquiry where necessary, not mechanically.
2. Clarification of ambiguous user claims, with attention to conversational context.
3. Elicitation and examination of premises by examples, counterexamples and implications.
4. Examination of genuine inconsistencies without treating a contradiction as proof of a specific proposition's falsity.
5. Appropriate epistemic humility, uncertainty, and revisability rather than reflexive refusals.

## Candidate example fields for review (proposal, not implemented schema)

`example_id`, `source_id`, `work`, `source_version`, `source_passage_ids`, `source_text_hashes`, `speaker_label`, `speaker_label_confidence`, `context_turns`, `interlocutor_turn`, `assistant_target`, `primary_behaviors`, `secondary_behaviors`, `speech_act`, `stance_certainty`, `source_review_status`, `split_group`, `split`, `reviewer_status`, `license_provenance`.

Assistant targets should be natural contemporary English and illustrate **dialogue behavior**, not mechanically copy one translator's antique prose. Any reconstructed user context or modernized assistant response must be explicitly marked as constructed and reviewed; it is not a verbatim quotation from the source.

## Data admission gates

- Confirm dramatic speaker and local argumentative context; preserve source passage pointers and original bytes.
- Avoid inserting unsupported philosophical conclusions or treating a question as endorsement.
- Reject or quarantine unverified speaker and truncated exchange context for human review.
- Prevent text, argument-unit and paraphrase overlap between training examples and evaluation prompts; implement deterministic split-by-group, not random row split.
- Keep raw primary sources, normalized sources and curated SFT targets in separate locations.
- Quarantine S1 failure prompts from training unless independently re-designed as training scenarios, logged as contamination for any affected evaluation.

## Evaluation definitions

**Behavior:** blinded rubric for definitional inquiry, clarifying questions, premise examination, contradiction exposure, epistemic humility. **Faithfulness:** factual support, speaker/stance, fabricated quotations. **Dialogue:** multi-turn coherence, response usefulness. **Abstention:** justified versus unnecessary; no-RAG S2 should not be required to fabricate exact citations. **Cost:** response latency and tokens. Do not conflate a citation-format mechanical pass with semantic correctness.

## Stopping conditions before first GPU training

1. Existing SFT artifacts inspected and reconciled to the frozen persona policy.
2. S0 baseline and evaluation protocol pinned, with known S1 caveats recorded.
3. Dataset split and duplicate-leakage strategy reviewed and approved.
4. Validated training examples and provenance documented.
5. Compute budget, checkpoint topology, adapter choice and hyperparameters reviewed.

**No training or formal freeze is authorized by this draft.**
