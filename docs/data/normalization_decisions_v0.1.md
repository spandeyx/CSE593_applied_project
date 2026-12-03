# Corpus Normalization Decisions v0.1

**Status:** Approved working normalization policy  
**Project:** AI Avatar — Source-Grounded Socratic Dialogue System

## Purpose

This document records the normalization decisions applied to the initial 13-source
canonical corpus. The raw Project Gutenberg files remain immutable. Normalization
creates derived copies only.

## Core decisions

1. Remove the Project Gutenberg wrapper from model-facing text.
2. Exclude translator/preparer introductions, contents pages, biographies, catalogue
   material, and other prefatory editorial commentary from the primary-text corpus.
3. Begin each normalized file at the first sentence/utterance of the translated
   philosophical work, using a source-specific verified anchor.
4. Preserve the wording, punctuation, speaker labels, and internal Book/Chapter
   structure of the translated primary text.
5. Do not silently modernize spelling, rewrite punctuation, or paraphrase the source.
6. For Xenophon/Dakyns files, separate clearly identifiable translator/editorial
   footnote paragraphs into sidecar note files instead of treating them as primary text.
   Inline note markers are retained for traceability at this stage.
7. Xenophon's *Apology* contains a trailing `Footnotes:` apparatus after the primary
   work; the primary corpus ends before that section.
8. Canonical citation alignment (e.g. Stephanus references for Plato) is **not**
   fabricated during normalization. It remains a later Perseus/Scaife alignment step.
9. Every normalized output is accompanied by a manifest recording source hash,
   normalized hash, boundary rule, size, and transformation counts.
10. Any source whose approved boundary anchor is absent or ambiguous must fail loudly;
    the pipeline must not guess a boundary.

## Why these decisions

The research target is a source-grounded Socratic/Platonic corpus, not Jowett's or
Dakyns' scholarly commentary. Including introductions and preparer notes in DAPT or
RAG would mix primary philosophical content with modern editorial interpretation.
At the same time, notes are not destroyed: where structurally identifiable, they are
preserved in sidecar files so the transformation remains auditable.

The normalization stage is intentionally conservative. More aggressive transformations
(e.g. removing inline reference markers, reflowing dialogue, or attaching canonical
citations) are deferred until their experimental purpose is explicit.
