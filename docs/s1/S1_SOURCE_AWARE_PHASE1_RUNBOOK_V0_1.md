# VideoAvatar S1 — Source-aware retrieval Phase 1 v0.1

**Status:** Implementation candidate. Offline tests pass. **Not yet executed on SOL's real 3,566-passage index, not frozen, and not evidence of better philosophical relevance.**

## Goal and boundary

Solve the general class of *explicitly named dialogue omitted by global top-20 lexical retrieval* failures without adding any special-case rule for **Apology** or **Crito**. Preserve the already-approved S1 experiment and the separate versioned Crito expansion. Source identity, passage relevance, and citable evidence remain separate.

Do not modify, overwrite, regenerate, or delete:
- `data/corpus_structure/themes/batches/theme_mapping_batches_v0.1.jsonl` (3,466-passages, frozen);
- `results/s1/v0_1/index/canonical_bm25_v0_1.json`;
- `data/corpus_structure/expansions/crito_gutenberg_v0_1/canonical_batches_plus_crito_v0_1.jsonl` (3,566-passages);
- `results/s1/crito_expansion_v0_1/index/canonical_bm25_plus_crito_v0_1.json`;
- preexisting S0/S1 code, DAPT, P1A, qrels or evaluation reports.

### Additive implementation

| New repository path | Role |
|---|---|
| `src/retrieval/s1_source_aware_bm25_v0_1.py` | Corpus-derived registry; conservative source interpretation; scoped/legacy BM25; balanced comparisons; exact neighboring context |
| `src/inference/s1_source_aware_chat_v0_1.py` | Pinned Qwen adapter, source-aware search/chat/preflight; NO MiniLM |
| `src/evaluation/s1_source_aware_phase1_probe_v0_1.py` | 40-query smoke comparison; metadata scope, candidate coverage, latency, unscoped parity; no fabricated relevance grades |
| `src/evaluation/s1_source_aware_phase1_audit_v0_1.py` | Versioned trace replay, source/offset/hash verification, citation indices, separate human review CSV |
| `configs/s1/s1_source_aware_aliases_v0_1.json` | Empty reviewed aliases; existing work names automatically derived from index, not title-by-title rules |
| `data/evaluation/s1/s1_source_aware_phase1_probe_queries_v0_1.jsonl` | Draft mixed-query acceptance suite (40; human approval pending) |
| `tests/test_s1_source_aware_phase1_v0_1.py` | 17 offline retrieval regressions |
| `tests/test_s1_source_aware_integration_v0_1.py` | 3 offline adapter/auditor regressions |

## Architecture and unchanged components

1. Read **only** validated metadata in `index.documents`: `source_id`, `work`, `tradition`, passage IDs and full text hashes. Derive title aliases from actual work fields; add reviewed aliases only via a separately versioned manifest. The registry gets a SHA-256.
2. Distinguish `EXPLICIT_SINGLE`, `EXPLICIT_COMPARISON`, `UNSCOPED`, `UNSCOPED_AMBIGUOUS_REFERENCE`, `CONTEXT_INHERITED_SOURCE`, and `AMBIGUOUS_SOURCE_IDENTITY`. A named character or an ambiguous title does not automatically become a work restriction.
3. Source-scoped BM25 uses **the exact S1 v0.2 candidate-pool scorer** over a document view. It retains the **original expanded-index** document count, global average passage length and global document frequencies: same score for each surviving document, unchanged index. Explicit work restrictions limit eligible documents, not alter philosophical relevance labels.
4. Comparison queries retrieve per requested work then interleave the candidate pool to preserve representation in the top four. If a requested work has no matching lexical passages, the chat refuses to fabricate a complete comparison.
5. Unscoped questions use the original BM25 candidate-pool function and unchanged query, preserving its ordering and numerical scores. In the chat adapter, the original preceding-question concatenation remains for unscoped history; explicit source queries take precedence over prior context. Limited anaphora may inherit the immediately preceding explicit work; this is heuristic and logged.
6. Adjacent canonical passage context is available as **non-citable sidecar metadata** with exact offsets, source hashes and original speaker status. It is **not supplied to Qwen by default**. `--context-in-prompt` is an explicitly labeled experimental variant; do not mix that condition into the default Phase 1 evaluation.
7. Qwen base model, persona, decoding, citation validator, old index/corpus, BM25 tokenizer and reranker experiment stay unchanged. No MiniLM loaded by this adapter.

**Important:** Phase 1 does **not** change morphological stemming, stopwords, negation handling, or dense retrieval. A BM25-retrieved passage from the correct work may still fail to answer the question. Source compliance is not semantic relevance.

## Install on your Mac

In a **local Mac terminal** (not SOL):

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/videoavatar_s1_source_aware_phase1_v0_1_repo_install.zip"
test -s "$ZIP" || { echo "Package not found in Downloads"; exit 1; }
unzip -l "$ZIP"
unzip -n "$ZIP" -d "$(pwd -P)"
python3 -m unittest discover -s tests -p 'test_s1_source_aware*.py' -v
```

Expected: **20 offline tests pass**. These are synthetic tests; they do not load Qwen, run SOL's full index, or validate philosophical accuracy.

## Transfer new files from Mac to SOL

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
rsync -avR \
  ./src/retrieval/s1_source_aware_bm25_v0_1.py \
  ./src/inference/s1_source_aware_chat_v0_1.py \
  ./src/evaluation/s1_source_aware_phase1_probe_v0_1.py \
  ./src/evaluation/s1_source_aware_phase1_audit_v0_1.py \
  ./configs/s1/s1_source_aware_aliases_v0_1.json \
  ./data/evaluation/s1/s1_source_aware_phase1_probe_queries_v0_1.jsonl \
  ./tests/test_s1_source_aware_phase1_v0_1.py \
  ./tests/test_s1_source_aware_integration_v0_1.py \
  ./docs/s1/S1_SOURCE_AWARE_PHASE1_RUNBOOK_V0_1.md \
  ./docs/s1/S1_SOURCE_AWARE_PHASE1_SIGNOFF_TEMPLATE_V0_1.md \
  ./docs/s1/S1_SOURCE_AWARE_PHASE1_INSTALL_MANIFEST_V0_1.json \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

## Run the real 3,566-passage index checks on SOL (CPU, **no GPU**) 

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
unset HF_HUB_CACHE

"$PYTHON" -m unittest discover -s tests -p 'test_s1_source_aware*.py' -v

"$PYTHON" src/inference/s1_source_aware_chat_v0_1.py \
  preflight --repo-root .
```

Preflight verifies the previously pinned S0/S1 code and model configuration, the original frozen corpus/index and the versioned Crito expansion, without loading Qwen or MiniLM. It prints the derived registry SHA-256, actual 3,566-passage index count, and retrieval modes.

### Targeted searches

```bash
"$PYTHON" src/inference/s1_source_aware_chat_v0_1.py search --repo-root . \
  --query 'In Apology, what does Socrates claim about knowing that he has no wisdom?' \
  --out-file results/s1/source_aware_phase1_v0_1/search_apology_v0_1.json

"$PYTHON" src/inference/s1_source_aware_chat_v0_1.py search --repo-root . \
  --query 'In Crito, why does Socrates reject the opinion of the many?' \
  --out-file results/s1/source_aware_phase1_v0_1/search_crito_v0_1.json

"$PYTHON" src/inference/s1_source_aware_chat_v0_1.py search --repo-root . \
  --query 'Compare Apology and Crito on the role of public opinion.' \
  --out-file results/s1/source_aware_phase1_v0_1/search_compare_v0_1.json

"$PYTHON" src/inference/s1_source_aware_chat_v0_1.py search --repo-root . \
  --query 'Is courage simply fearlessness?' \
  --out-file results/s1/source_aware_phase1_v0_1/search_unscoped_v0_1.json
```

Do not rerun a command with the same `--out-file`; the programs intentionally refuse overwrites. Use a new output name to preserve the old evidence.

**Expectations:** Apology-only query should only return canonical Apology passages if there are positive lexical matches. The Crito query should likewise remain within Crito. Comparisons should cover both requested works where matching evidence exists. Unscoped retrieval must match legacy expanded-BM25 exactly. Source-aware filters cannot guarantee the actual returned passage *supports* the philosophical claim; review is still required.

### Run the proposed mixed-query probe set (CPU)

```bash
"$PYTHON" src/evaluation/s1_source_aware_phase1_probe_v0_1.py \
  --repo-root . \
  --out-file results/s1/source_aware_phase1_v0_1/probe_40_scope_v0_1.json \
  --review-csv results/s1/source_aware_phase1_v0_1/probe_40_top4_UNGRADED_review_v0_1.csv
```

This also writes a separate **ungraded** top-four passage-review CSV for human relevance judgments. It reports source interpretation correctness against **draft** expected scopes, candidate source representation, exact unscoped parity and per-query latency, comparing to original expanded BM25 on the same expanded index. It does **NOT** compute Recall@20, Recall@4, nDCG@4, MRR@10, speaker accuracy or claim entailment: these require approved passage-level relevance/answer judgments. Human review and approval of the draft 40 questions and expected source scopes are needed before a formal evaluation claim.

## One real Qwen conversation (only after CPU checks pass)

Request an appropriate SOL GPU allocation under your current ASU partition policy; the prior working example was:

```bash
salloc -p htc -q public -N 1 -n 1 -c 4 --mem=32G -G a100:1 -t 00:45:00
srun --pty bash
```

On the compute node:

```bash
cd /scratch/spande96/VideoAvatar || exit 1
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
unset HF_HUB_CACHE
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python

"$PYTHON" src/inference/s1_source_aware_chat_v0_1.py chat \
  --repo-root . --max-turns 2
```

Suggested turns (source-aware, **default context sidecar only**):

1. `In Apology, what does Socrates mean when he says he is not wise? Cite the actual dialogue and distinguish his claim from what others say about him.`
2. `Compare that view with what Socrates says in Crito about the judgment of the wise and the opinion of the many. Cite both dialogues and attribute the claims correctly.`

This is an integration test, not evidence of generalization accuracy. A comparing turn inherits the original reference only when explicitly named or in the narrow documented follow-up rule.

### Audit the saved trace (after exiting the GPU node)

On SOL login node:

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
TRACE=$(ls -t results/s1/source_aware_phase1_v0_1/sessions/*.jsonl | head -n 1)
echo "$TRACE"
"$PYTHON" src/evaluation/s1_source_aware_phase1_audit_v0_1.py audit-trace \
  --repo-root . --trace-file "$TRACE" \
  --out-file results/s1/source_aware_phase1_v0_1/source_aware_live_audit_v0_1.json
```

The auditor **replays each retrieval** from the source-scoped index, verifying candidate order, top four, source interpretation, original passage hashes, exact excerpt offsets, speaker metadata and original citation-validation status. It writes a separate human-review CSV for philosophical support, speaker stance and generated quotation accuracy.

## Acceptance / freeze boundary

- [ ] All installed files match the separate installation manifest.
- [ ] Local/SOL tests and source-pinned preflight pass.
- [ ] Actual SOL 40-query draft probe passes scope/parity smoke assertions; any mismatches explained.
- [ ] Human review of representative Apology, Crito, comparison and unscoped top-four passages; evidence relevance is not inferred from title match.
- [ ] One real Qwen two-turn conversation saved under the **new** path.
- [ ] Mechanical trace replay passes; human citation-support, speaker-stance and generated-quotation review signed off.
- [ ] Known limitations (lexical ambiguity, negation stopwords, empty source matches, paragraph context, Apology relevance) documented.

**Do not claim S1 is frozen or that source-aware retrieval improves nDCG/Recall until actual SOL evaluation and human source-evidence review are complete.** Existing 3,466-passages qrels and evaluation are unchanged and not silently used to grade the 3,566-passage index.
