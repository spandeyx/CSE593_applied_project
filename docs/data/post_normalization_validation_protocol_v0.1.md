# Post-Normalization Validation Protocol v0.1

## Objective

Validate the normalized 13-source Socratic/Platonic corpus before it is admitted
to DAPT, RAG derivation, persona-SFT construction, or final corpus statistics.

## Validation claims

The post-normalization gate tests four different claims:

1. **Integrity:** the raw files are the same acquired sources and the normalized
   files are the exact outputs recorded by the normalization run.
2. **Boundary correctness:** normalization starts and ends at the approved
   source-specific boundaries.
3. **Text preservation:** the normalized primary text has not been silently
   inserted, reordered, or rewritten.
4. **Editorial separation:** note extraction is reproducible, while a separate
   human semantic review checks whether sampled extracted blocks are genuinely
   editorial rather than primary philosophical text.

Automated reproducibility is not treated as proof of semantic correctness.
Human review remains mandatory for boundaries and extracted-note samples.

## Gate rule

The corpus may be labelled `normalized_corpus_v0.1_verified` only when:

- there are no automated FAIL results;
- all 13 start boundaries are manually approved;
- all 13 end boundaries are manually approved;
- note samples for every note-bearing source are manually approved; and
- any suspicious extracted-note blocks are resolved and documented.

If a normalization rule changes, normalization and validation must be rerun and
versioned rather than silently overwriting the prior verified result.
