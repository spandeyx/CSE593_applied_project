# P1A Gates C/D — Source review and controlled integration v0.1

## Source files inspected

- `src/corpus_structure/run_p1a_semantic_support_v0_5_2.py`, SHA-256 `bd6d15525bf7f81e4c9831650646c643ee806532b061255e4718469f6ff74dd6`, **1,028 lines**, from owner-uploaded ZIP.
- `src/corpus_structure/validate_p1a_semantic_support_v0_5_2.py`, SHA-256 `a952ac541cfa057e05177324bd92f5698e8687c4e8345230926eb88a21709f0d`, **693 lines**, from same ZIP.

This report is based on the actual uploaded source, not on a filename search or a guessed pipeline. The two historical scripts are v0.5.2 passage-level adjudication tools, not generic v0.5.3 facet-contract consumers.

## Reusable existing implementation — do not rewrite

- Runner lines ~259–296: canonical passage index and source order, duplicate-ID detection.
- Runner lines ~314–400: candidate / passage manifest construction with source-ID checks. **This uses historical v0.5 definitions, not the three owner-approved separately-versioned v0.5.3 replacements.** Do not reuse this step unchanged to label the eight new contracts.
- Runner lines ~417–488: deterministic C0/C1/C2 neighbor selection under a 1,600 source-token cap, canonical text packets, target identification.
- Runner lines ~634–833: M and D stage progression and context escalation.
- Validator lines ~144–218: source index and independent context packet recomputation.
- Validator lines ~305–515: provenance, exact source-text equality, context packet provenance, event and workflow checks. The validator can optionally skip actual model-token recomputation: this option should not be used when certifying the true token cap.

## Missing for the frozen v0.3 theme-facet policy

1. **No native contract loading.** Neither uploaded script reads `contracts/v0_3` or `facets` / `decisive_obligations` / `alternative_groups` from a contract JSON. The runner passes `candidate_definition` and a source passage to the model and asks it to emit one label directly.
2. **No facet-level evidence citation.** Output formats of runner lines ~109–137 are compact labels/reason codes, with *no source span IDs, offsets or exact target quote*. The validator verifies packet text, **not** whether an LLM's claimed philosophical support is evidenced at a cited exact span.
3. **INQUIRY challenge semantics are too generic.** Runner lines ~81–93 allow `CHALLENGES` for material opposition to a theme generally. They do not enforce frozen v0.3's explicit challenge to the *necessary inquiry framing*, with an evidence span and target.
4. **Deterministic label aggregation is not performed on facet evidence.** A model chooses the six labels directly; it is not the frozen contract's REQUIRED/ONE_OF aggregation.
5. **Historical protocol identity is distinct.** Legacy v0.5.2 pins protocol SHA-256 `653ebfd6f48fdf13637b7dd5ac7038aee599d7c83bc9c5ecae1e5b534e2dc300`; the new facet contracts reference v0.5.3 global policy v0.3 SHA-256 `d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d`. These cannot be treated as the same freeze or protocol.

## What this package does

Adds a separate **v0.1 bridge**, leaving both historical scripts unchanged:

- Loads the eight existing owner-approved strict v0.3 **candidate** JSONs, verifies each candidate against its installed manifest SHA, verifies frozen global-policy bytes and the exact INQUIRY/facet-role invariants supplied by the owner.
- Exercises the **actual unmodified legacy packet builder** at C0/C1/C2 with controlled fixture judgments. It does not copy or reimplement that source-selection function.
- Checks target-only exact quotation, source-passage ID, Unicode character offsets, and a reproducible offset-based span ID. A contextual neighbor cannot become independent facet support.
- Rejects invalid reason codes, missing quotation, forged offsets or span IDs, unsupported source hashes, facet-level CHALLENGED under INQUIRY, invented Courage F2, incomplete context sequences, and theme-level challenges lacking target/span.
- Tests seven two-facet contracts and Courage's F1-only contract through **one** generic consumer with no per-theme branches.
- Optionally checks actual local corpus source packets and independently recomputes expected packet IDs/size using the historical validator. `--require-pinned-tokenizer` (only with real corpus smoke) loads the exact pinned Qwen tokenizer from local cache; otherwise the smoke uses a word-token fixture and cannot certify the real 1,600-model-token cap.

## Scope and remaining dependencies

- The 44 fixture assertions below test **software behavior with scripted decisions**; they are not model results, passage-level semantic evaluation, or held-out evidence.
- Offset span IDs are **new bridge-specific** IDs (`passage_id::chars:start-end`), **not** existing sentence-level source span IDs. If the production pipeline needs sentence IDs, integration with the canonical sentence table is still required.
- `theme_level_challenge.target` and a literal quote can be checked structurally; determining whether the quote truly undermines necessary inquiry framing is a semantic problem requiring later human/model evaluation.
- The v0.5.2 runner must not be modified to silently adopt the v0.5.3 policy. A future inference adapter should emit facet relations and exact target spans, then call the deterministic bridge; do not relabel old v0.5.2 predictions as v0.5.3 outcomes.
- The frozen policy and the first four contracts are never written by this integration code. The eight candidates remain **unfrozen**.

## Gate interpretation

- **Gate C implementation evidence:** new bridge can ingest eight v0.3 INQUIRY candidates, including one-facet Courage. Not proof other undiscovered consumers work.
- **Gate D controlled-fixture evidence:** old, real packet-construction code + exact-span decision checking + C0/C1/C2 lifecycle exercised with deterministic scripted decisions. Not yet a complete model-and-corpus end-to-end labeler.
- **Next:** run the bridge in the actual Mac repository; run real canonical batch smoke, ideally with the pinned tokenizer on SOL if absent on Mac. Then integrate actual v0.5.3 facet-decision inference/output with exact span evidence before freeze claims.
