# VideoAvatar: Crito Jowett MIT source preparation v0.1

This archive contains a source-level processing package, not a canonical S1 index update. It never edits the pre-existing 3,466-passages corpus, original BM25 index, DAPT artifacts, or P1A policy.

**Source:** User-provided `crito.1b.txt`, a Google-cache HTML wrapper of the MIT Internet Classics Archive's text of Plato's *Crito*, Jowett translation. Raw source preserved in `cr..._raw_source_original.txt`.

## Outputs
- `processed/crito_jowett_mit_SOURCE_FIDELITY_v0_1.txt`: speaker labels made explicit and hard-wrapped lines reflowed; all original words and punctuation preserved.
- `processed/crito_jowett_mit_EDITED_REVIEW_v0_1.txt`: readable version with exactly 4 logged edits (3 verified typos, 1 editorial punctuation).
- `processed/crito_jowett_mit_PRECANONICAL_TURNS_v0_1.jsonl`: 95 individually anchored source turns; includes raw text and character offsets, source and corrected text, speaker fields, and a quoted-Laws warning. **Not** canonical passages, IDs or Stephanus references.
- `processed/crito_jowett_mit_CORRECTIONS_v0_1.json`: exact substitutions, turn IDs and evidence links.
- `processed/crito_jowett_mit_SOURCE_MANIFEST_v0_1.json`: provenance and SHA-256 checksums.
- `processed/crito_jowett_mit_QA_REPORT_v0_1.md`: evidence-based quality report.
- `process_crito_source_v0_1.py` and `test_crito_processor_v0_1.py`: reproducible processing script and offline tests.

## Reproduce locally
```bash
python3 process_crito_source_v0_1.py \
  --input cr..._raw_source_original.txt \
  --out-dir recreated

python3 -m unittest -v test_crito_processor_v0_1.py
```

## Corrections and semantics

Three obvious transcription errors are supported by the Jowett text hosted by UC Davis: `affcting`→`affecting`, `shan not`→`shall not`, `law would sar`→`law would say`.

The `moreover. I have`→`moreover, I have` repair is **editorial**, with syntactic support and a corrected phrasing seen in another Jowett presentation, but it is not represented as a verified matching-edition reading. Revert this one edit in the review file if maximum transcription fidelity is preferred.

Socrates' imagined speech by the Laws of Athens is nested quoted speech. Turns `crito_t087`, `crito_t089`, `crito_t091`, and `crito_t093` retain `SOCRATES` as dramatic speaker and require a careful downstream voice/stance interpretation.

## Before canonical ingestion

This archive does not contain the frozen canonical passage-building code/schema, so it deliberately **does not invent** matching passage IDs or assert plug-and-play S1 compatibility. Inspect the real ingestion script and choose the reviewed source text, then construct a *new*, versioned corpus/index while retaining the original hashes and evaluation. Also keep edition/version-aware citation policy: no invented Stephanus numbers, no `gutenberg_1657` source ID for this MIT-derived file.
