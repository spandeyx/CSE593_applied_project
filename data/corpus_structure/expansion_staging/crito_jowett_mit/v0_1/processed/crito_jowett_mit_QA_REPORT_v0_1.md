# Crito — Source processing QA v0.1

**Status:** Precanonical source prepared; **not yet ingested, indexed, or frozen**.

## Input and identification
- Work: Plato, *Crito*; Benjamin Jowett translation.
- Input: `crito.1b.txt` (MIT Internet Classics Archive text inside a Google-cache HTML wrapper).
- Input SHA-256: `bd3101f532f1aa00d495094ef0d4260afe2d1a27099eee07ae333c1a82f0c8e9`.
- Proposed source ID: `plato_crito_jowett_mit_ica` (not a Gutenberg edition identifier).
- First/last dialogue turns: checked against the input.

## Results
- **95 recoverable dramatic turns**: 48 Socrates, 47 Crito.
- No empty turns or unknown dramatic speaker labels.
- Wrapper, source header, and copyright/footer omitted from dialogue text.
- Speaker aliases normalized to `SOCRATES:` and `CRITO:`; intra-turn hard wraps joined without changing word order.
- All turn records anchored to explicit source-file character offsets; the raw speech is included for lossless source audit.
- **Four explicitly logged proposed corrections** (3 independently corroborated word typos; 1 editorial punctuation fix).
- The edited file can be recreated exactly by applying only the logged substitutions to the source-fidelity file.
- Personified **Laws of Athens** inside Socrates' turns (crito_t087, crito_t089, crito_t091, crito_t093) flagged; not declared an independent dramatic speaker.
- No fabricated Stephanus citations or canonical passage IDs.

## Edits requiring a human signoff
| Before | After | Basis |
|---|---|---|
| `moreover. I have` | `moreover, I have` | editorial_punctuation_fix (crito_t006) |
| `affcting` | `affecting` | word_typo_independently_corroborated (crito_t047) |
| `shan not` | `shall not` | word_typo_independently_corroborated (crito_t065) |
| `law would sar` | `law would say` | word_typo_independently_corroborated (crito_t089) |

Three word repairs have corroboration in a Jowett transcription hosted at UC Davis. The punctuation repair is editorial, motivated by syntax and a differently worded Jowett version with the corrected punctuation; it must be approved or rejected explicitly, not represented as certain MIT transcription evidence.

## Release boundary
These are **pre-canonical source preparation outputs**, not drop-in replacements for the 24 existing canonical batches. The existing segmentation algorithm and field schema have not been supplied; the 95 dramatic turns are not necessarily equivalent to canonical retrieval passages. Before including this work in S1, compare the real frozen ingestion schema, assign stable passage IDs through that exact procedure, prepare a separate corpus snapshot and BM25 index, and perform exact-span and attribution checks. Preserve the old corpus and evaluation fingerprints. DAPT checkpoints and P1A contracts are not modified.
