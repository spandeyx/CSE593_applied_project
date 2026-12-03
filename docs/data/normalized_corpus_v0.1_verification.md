# Normalized Corpus v0.1 — Verification Record

**Project:** AI Avatar — Source-Grounded Socratic Dialogue System  
**Corpus status:** `VERIFIED_v0.1`  
**Verification date (UTC):** `2026-09-20T05:52:54.999469+00:00`

## Scope

This record closes the post-normalization validation gate for the initial
13-source English Socratic/Platonic corpus.

## Automated validation result

The automated validator reported:

- Expected sources: **13**
- PASS / WARN / FAIL: **11 / 2 / 0**
- Global manifest/inventory failures: **0**
- Validated normalized words: **209,301**
- Editorial note blocks separated: **1,035**
- Extracted note blocks flagged for semantic review: **44**

The two WARN results were Xenophon's *Memorabilia* and *Symposium* because
their separated editorial-note blocks required semantic review; no hash,
boundary, reconstruction, or word-order failure was reported.

## Manual boundary review

All **26 boundary checks** were reviewed and approved:

- 13 start boundaries
- 13 end boundaries

The reviewed normalized openings begin at the substantive translated works,
rather than at Gutenberg wrappers or translator/editorial introductions.
The reviewed endings retain the substantive conclusions of the works.

Notable cases include:

- Plato's *Apology* begins with the defence ("How you, O Athenians...").
- Plato's *Charmides* begins with Socrates' return from Potidaea.
- Plato's *Lysis* begins with Socrates going from the Academy toward the Lyceum.
- Plato's *Gorgias* begins with Callicles' opening line.
- Xenophon's *Apology* ends before the explicit trailing `Footnotes:` apparatus.

## Manual editorial-note review

The v0.1 protocol requires deterministic sampling plus review of every
automatically suspicious extracted block, rather than manual inspection of all
1,035 blocks.

### Xenophon — Memorabilia

- Total separated note blocks: **671**
- Automatically flagged blocks reviewed: **23**
- Deterministic beginning/middle/end sample reviewed: **yes**
- Decision: **APPROVED**

The reviewed items are translator/editorial apparatus: lexical alternatives,
textual criticism, cross-references, historical identifications, and modern
scholarly/bibliographic commentary. No reviewed block was primary Xenophontic
narrative/dialogue.

### Xenophon — Symposium

- Total separated note blocks: **364**
- Automatically flagged blocks reviewed: **21**
- Deterministic beginning/middle/end sample reviewed: **yes**
- Decision: **APPROVED**

The reviewed items are translator/editorial apparatus. The single long
184-word flagged block is a comparative scholarly note quoting Plato/Jowett,
not primary Xenophontic text.

## Decision

The corpus satisfies the v0.1 verification protocol and may now be designated:

`normalized_corpus_v0.1_verified`

It is approved as the canonical normalized English source corpus for the next
project stages, subject to the limitations below.

## Remaining limitations / deferred work

1. **Canonical citation alignment remains pending.** The normalized Gutenberg
   texts should not be treated as already carrying reliable Stephanus/section
   citation metadata. Plato alignment is planned against Perseus/Scaife.
2. **Exact tokenizer counts remain pending model selection.** Current token
   figures are only approximations until the chosen model tokenizer is run.
3. **Note validation is sample-based by design.** All 44 automatically flagged
   blocks were reviewed, together with deterministic beginning/middle/end
   samples, but all 1,035 editorial-note blocks were not individually read.
4. **The verified normalized corpus is archival/model-source material.** DAPT,
   RAG, SFT, and evaluation derivatives must still follow the frozen
   data-layer specification and maintain lineage back to these source files.

## Change control

Any change to:
- source boundaries,
- note-extraction rules,
- normalized text,
- source edition/translation, or
- normalization code

requires a new corpus version and rerun of normalization and post-normalization
validation. The verified v0.1 files should not be silently edited.
