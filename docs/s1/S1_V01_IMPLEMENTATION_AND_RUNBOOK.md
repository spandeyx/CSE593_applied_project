# S1 v0.1 — Canonical BM25 RAG, relative to frozen S0 v0.2

**Status:** Implemented and CPU-tested using synthetic fixtures. Live canonical SOL search and Qwen A100 inference are **not yet executed**. Do not claim end-to-end S1 completion until the SOL runs pass.

## Purpose and experimental boundaries

Original S0/S1 comparison: `S0 = instruction model + persona prompt`; `S1 = S0 + retrieval-augmented generation`. This package only adds retrieval and source-safe evidence presentation to the existing, reviewed S0 v0.2 implementation.

**S0 components are never overwritten.** The S1 config requires the exact archived S0 SHA-256 fingerprints:

- `configs/s0/s0_config_v0_2.json`: `ff615ba24e3422d110cbe25814ce90416307336a10e6e35cfa7aaf518b21b54a`
- `configs/s0/s0_system_prompt_v0_2.txt`: `94e6a320e6fa672a1e82ec8191fe7fef7f47b8e2de5025872d5e9be75cf1bb79`
- `src/inference/s0_cli_v0_2.py`: `8d203cfa5f3af66ff9a2df1c7f9027e838378b5d9491c79a0b5b9d6642d29ed8`
- Frozen persona policy v0.2: S0 itself verifies `e5acc112863b82833be5f67fd4abf1bcd2a227e5ebc735f87460616b918cf900`.

**Necessary source-access exception:** The frozen S0 **persona prompt file remains byte-identical**; S0 explicitly says `NO RAG / NO verified citation access`. S1 derives an in-memory prompt by replacing exactly *one* S0 source-access clause with an S1 source-access clause. An assertion ensures the remaining text is unchanged. This versioned, auditable override is intrinsic to adding retrieval; otherwise the persona instructions would contradict verified source access. The source-access override must be reported as part of the S1 intervention (not described as a verbatim-identical full prompt).

All other S0 settings identical: `Qwen/Qwen3-4B-Instruct-2507`, revision `abcc171021d4f320b2e7f47c6f0deca67ded870c`, greedy generation (`do_sample=false`), seed `20261123`, `max_new_tokens=384`, `max_input_tokens=4096`. DAPT, SFT and P1A model classification are off.

## Retriever implementation

`src/retrieval/s1_canonical_bm25_v0_1.py` consumes *exactly* the existing, previously validated canonical batch source:

`data/corpus_structure/themes/batches/theme_mapping_batches_v0.1.jsonl`

This file was reported present on SOL (~1.4 MB), not present on Mac. **Do not recreate or replace it.**

- Indexes each canonical paragraph/passage by `passage_id`, `source_id`, work and exact text SHA-256. Rejects duplicate batch IDs, duplicate passages, source-provided mismatched text hashes, malformed IDs and unknown source traditions.
- Byte-pins the full canonical JSONL file; if changed, the stored index is rejected. It is a generated cache under `results/s1/v0_1/index/` and should not be committed.
- Uses dependency-free BM25 with conservative morphological normalization. **This is a lexical RAG baseline, not a dense semantic retriever**. Retrieval relevance must later be measured with Recall@k and nDCG on human-annotated query/passage pairs. Do not claim strong retrieval coverage from a synthetic fixture.
- Defaults to Plato-only passages. No Xenophon passages are retrieved by default; supplementing traditions needs a separately documented experimental configuration.
- Ranks question terms plus the latest prior user turn for anaphoric follow-ups. At most four passages are provided; up to three may originate from one source.
- Excerpts are exact source Unicode substrings with `start_char`, exclusive `end_char`, and passage text SHA-256. These are **derived code-point offsets, not sentence IDs or verified Stephanus identifiers**.
- A speaker is displayed only if a single all-caps speaker label can be read at the beginning of the passage without conflicting labels; this identifies the *dramatic speaker in the text*, not historically verified Socrates.

## Citation generation and limitations

The model receives untrusted source evidence as JSON, with markers `[E1]..[E4]`, plus the original user question. The deterministic output layer:

- validates that all cited markers resolve to the retrieved canonical records;
- rejects out-of-range/unsupported bracket citations, invented raw passage IDs, unverified Stephanus-style numbers, unrecognized historical-work titles, and direct quotes not copied exactly from the retrieved excerpts;
- conservatively rejects strongly worded claims attributing personal historical beliefs or statements to Socrates;
- prints source IDs, exact excerpt text, source text hashes, character offsets and explicit/unknown speaker status directly from the source index (not from model prose);
- **does not claim to verify logical entailment, philosophical correctness or claim-level semantic support**. Human claim-level review is still necessary and is a separate research metric.

If a model output fails these mechanical safeguards, the user sees a source-safe fallback, while the raw model output and failure reason are saved in the private JSONL trace for debugging. The aim is **fail closed**, not to silently repair or bless unsupported citations. The model might also make unsupported paraphrases that cannot be detected mechanically; treat this as an S1 limitation rather than a solved problem.

## Installation on Mac (CPU tests only)

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
unzip -l "$HOME/Downloads/videoavatar_s1_canonical_rag_v0_1_repo_install.zip"
unzip -n "$HOME/Downloads/videoavatar_s1_canonical_rag_v0_1_repo_install.zip" -d "$(pwd -P)"
python3 src/inference/s1_cli_v0_1.py preflight --repo-root .
python3 -m unittest discover -s tests -p 'test_s1_cli_v0_1.py' -v
```

Preflight verifies S0 hashes and reports batch file presence. The Mac may correctly say the canonical batch file is absent.

## Transfer new S1 files to SOL

From Mac repo root (not from an SSH session):

```bash
rsync -avR \
  ./src/inference/s1_cli_v0_1.py \
  ./src/retrieval/s1_canonical_bm25_v0_1.py \
  ./configs/s1/s1_config_v0_1.json \
  ./docs/s1/S1_V01_IMPLEMENTATION_AND_RUNBOOK.md \
  ./tests/test_s1_cli_v0_1.py \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

The Mac and SOL repositories should eventually be synchronized through the same Git remote; rsync is a direct initial deployment path. Do **not** transfer model weight files into Git.

## Phase A: SOL CPU-only preflight and search (LOGIN NODE OK)

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
"$PYTHON" src/inference/s1_cli_v0_1.py preflight --repo-root .
"$PYTHON" -m unittest discover -s tests -p 'test_s1_cli_v0_1.py' -v
"$PYTHON" src/inference/s1_cli_v0_1.py build-index --repo-root .
"$PYTHON" src/inference/s1_cli_v0_1.py search --repo-root . --query "What is courage and does it mean fearlessness?"
```

`build-index` intentionally refuses to overwrite an index already present. Run it **once**. For subsequent searches, just use `search`. If the source file really changes later, version the index explicitly and document the provenance; do not silently overwrite the frozen corpus.

Inspect the search output: source/passage IDs must correspond to the real canonical Plato records, text SHA-256 and excerpts must be present, and no scholarly Stephanus number should appear unless already verified in the source (this v0.1 does not emit any). At least one relevant hit for a known philosophical query is a smoke condition, not a statistical retrieval-quality result.

## Phase B: SOL GPU first S1 conversation

Obtain an allocated GPU compute node (similar to the successful S0 run):

```bash
salloc -p htc -q public -N 1 -n 1 -c 4 --mem=32G -G a100:1 -t 00:45:00
srun --pty bash
```

After confirming `nvidia-smi` displays an A100:

```bash
cd /scratch/spande96/VideoAvatar || exit 1
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
"$PYTHON" src/inference/s1_cli_v0_1.py chat --repo-root . --max-turns 2
```

Suggested *development-only* turns (do not reuse as held-out evaluations):

1. `Is courage simply the absence of fear? Can you ground your response in a passage from Plato?`
2. `Does that passage support your conclusion, or should we remain uncertain?`

Inspect the model response and `results/s1/v0_1/sessions/s1_v01_session_<UTC>_<id>.jsonl`. Verify source panel identities, excerpts, citations, and any safely rejected output. Preserve the error traces: do not automatically classify a mechanical source check as semantic truth.

## Completion criterion and future comparison

A functioning S1 smoke pass requires a successful CPU index/search over *actual* canonical batches, a successful GPU multi-turn response with at least one validated citation marker, and a saved trace with hashes and provenance. A rejected output is a useful detected failure, **not** a successful S1 conversational result. If rejected, inspect the exact failure before touching prompts or changing guards.

Before any scored evaluation, freeze the corpus/index, retrieval configuration, S0 reference, S1 source-access clause, and a predeclared held-out query set. S3 and S4 must use equivalent retrievers and source presentations to preserve the comparison. Semantic citations require a separate claim-support evaluation; passage identity matching alone is not that evaluation.

## Git hygiene

Commit only `src`, `configs`, `docs`, `tests`, and other small reproducible manifests. Keep model checkpoints, cache directories, generated indexes, private session transcripts and sensitive prompts/logs out of a public repository. Add patterns `results/s0/**/sessions/`, `results/s1/**/sessions/`, `results/s1/**/index/` to `.gitignore` after checking existing exclusions. Do not commit the entire SOL `results/dapt` weight directory to ordinary Git.
