# S1 Crito Gutenberg canonical-corpus expansion — implementation v0.1

**Scope:** add the previously normalized, SHA-verified Gutenberg/Jowett *Crito* to S1 as an *additional*, versioned read-only source snapshot and new BM25 index. The original 3,466-passage S1 dataset, index, previously approved qrels, benchmark, frozen P1A policy, and trained DAPT weights remain unchanged.

## Evidence and known constraints

- Verified normalized primary text: `data/sources/normalized/plato_crito_jowett_gutenberg_1657.txt` SHA-256 `4bfe860a921312773e382ef567f481210e38cf52303bfb3c64dd0fda0c8d6386`.
- Verified original canonical S1 batch: `data/corpus_structure/themes/batches/theme_mapping_batches_v0.1.jsonl` SHA-256 `1b59db1714c050cd121023e80cda6dca2a2d5d83978c84a79484f2dc67430021` (3,466 passages, 24 batches).
- The original index on SOL had SHA-256 `9fb0d9b1c1e87f3cb236e5f461529b3ef9a13fa2125d6cfc9f8afc3dc6e1cef9` when the upstream reconciliation report was created. Preflight pins this observed byte fingerprint; if it differs, investigate rather than bypassing verification.
- The original paragraph splitter yields exactly 100 *Crito* paragraphs: 48 with an explicit `SOCRATES:` prefix; 47 with `CRITO:`; 5 with no such prefix. The five must remain unverified under S1 speaker policy. The personified Laws must not be confused with an independently speaking historical entity.
- Existing `build_theme_mapping_batches.py` used `Qwen/Qwen3-4B-Base` tokenizer commit `906bfd4b4dc7f14ee4320094d8b41684abff8539`, `max_source_tokens=8000`. This package reuses the algorithm and calls that **exact tokenizer**; no guessed token counts or silent fallback.
- Original S1's immutable auditor is **not edited**. A new, version-bound auditor handles the expanded corpus.
- A verified source/index build does **not** establish successful live Qwen generation, philosophical fidelity, or freeze readiness.

## A. Install the new files into the *Mac* checkout

Download `videoavatar_s1_crito_canonical_expansion_v0_1_repo_install.zip` into `~/Downloads`.

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/videoavatar_s1_crito_canonical_expansion_v0_1_repo_install.zip"
test -s "$ZIP" || { echo 'ERROR: ZIP absent'; exit 1; }
unzip -l "$ZIP"
unzip -n "$ZIP" -d "$(pwd -P)"
python3 -m unittest discover -s tests -p 'test_s1_crito_canonical_expansion_v0_1.py' -v
```

The ZIP contains only new, versioned files:

```
src/corpus_structure/s1_crito_canonical_expansion_v0_1.py
src/inference/s1_expanded_bm25_crito_chat_v0_1.py
src/evaluation/s1_crito_expansion_audit_v0_1.py
tests/test_s1_crito_canonical_expansion_v0_1.py
docs/s1/S1_CRITO_CANONICAL_EXPANSION_RUNBOOK_V0_1.md
docs/s1/S1_CRITO_CANONICAL_EXPANSION_INSTALL_MANIFEST_V0_1.json
```

## B. Transfer only these new files Mac -> SOL

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
rsync -avR \
  ./src/corpus_structure/s1_crito_canonical_expansion_v0_1.py \
  ./src/inference/s1_expanded_bm25_crito_chat_v0_1.py \
  ./src/evaluation/s1_crito_expansion_audit_v0_1.py \
  ./tests/test_s1_crito_canonical_expansion_v0_1.py \
  ./docs/s1/S1_CRITO_CANONICAL_EXPANSION_RUNBOOK_V0_1.md \
  ./docs/s1/S1_CRITO_CANONICAL_EXPANSION_INSTALL_MANIFEST_V0_1.json \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

No *Crito* source file is transferred or overwritten: the original normalized Gutenberg file is already present and SHA-verified on SOL. The alternate MIT version remains in its independent staging directory.

## C. SOL login node — preflight, build, verify and targeted BM25 retrieval

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1

"$PYTHON" -m unittest discover -s tests -p 'test_s1_crito_canonical_expansion_v0_1.py' -v

"$PYTHON" src/corpus_structure/s1_crito_canonical_expansion_v0_1.py \
  preflight --repo-root .

"$PYTHON" src/corpus_structure/s1_crito_canonical_expansion_v0_1.py \
  build --repo-root .

"$PYTHON" src/corpus_structure/s1_crito_canonical_expansion_v0_1.py \
  verify --repo-root .

"$PYTHON" src/corpus_structure/s1_crito_canonical_expansion_v0_1.py \
  search --repo-root . \
  --query 'In Crito, why does Socrates reject the opinion of the many in matters of justice?'

"$PYTHON" src/evaluation/s1_crito_expansion_audit_v0_1.py \
  coverage --repo-root .

"$PYTHON" src/inference/s1_expanded_bm25_crito_chat_v0_1.py \
  preflight --repo-root .
```

**Tokenizer availability:** `build` loads the historical **Base tokenizer** revision using `local_files_only=True`. If it is not present under the exported `HF_HOME`, build blocks without creating guessed token counts. Locate an existing pinned cache or stage that exact tokenizer using the previously approved procedure. Do **not** substitute the Instruct tokenizer merely because it loads. Use a CPU compute allocation if local SOL policy disallows significant CPU processing on login nodes.

**Outputs only under new paths:**

- `data/corpus_structure/expansions/crito_gutenberg_v0_1/canonical_batches_plus_crito_v0_1.jsonl`: original canonical file bytes unchanged at the beginning, new *Crito* batches appended.
- `data/corpus_structure/expansions/crito_gutenberg_v0_1/plato_crito_jowett_gutenberg_1657_passages_v0_1.jsonl`: 100 new canonical paragraph records.
- `results/s1/crito_expansion_v0_1/index/canonical_bm25_plus_crito_v0_1.json`: **separate 3,566-document BM25 index**, with original tokenizer/scoring logic.
- `results/s1/crito_expansion_v0_1/expansion_manifest_v0_1.json`: hashes, counts, source validation and limitation flags.
- `results/s1/crito_expansion_v0_1/unverified_speaker_review_v0_1.jsonl`: five paragraphs whose speaker cannot be explicitly established from prefix alone.
- `results/s1/crito_expansion_v0_1/coverage_audit_v0_1.json`: Crito/Apology retrieval diagnostics using the **new** index.

All versioned artifact writers reject different existing output bytes and do not alter the prior S1 canonical file or index. On rerun with identical bytes, they accept existing identical artifacts. If a prior run stopped halfway, inspect its new versioned outputs before attempting a new run; do not delete frozen paths.

## D. SOL GPU — one live two-turn conversation on the **new** index

Only after Section C reports PASS, use the SOL GPU allocation procedure previously used for Qwen (the following command was the previously proposed request; cluster resource policy may vary):

```bash
salloc -p htc -q public -N 1 -n 1 -c 4 --mem=32G -G a100:1 -t 00:45:00
srun --pty bash
```

On the GPU compute node (`srun --pty bash` once):

```bash
cd /scratch/spande96/VideoAvatar || exit 1
export HF_HOME=/scratch/spande96/p1a_qwen_hf_cache
export HF_HUB_OFFLINE=1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
nvidia-smi
"$PYTHON" src/inference/s1_expanded_bm25_crito_chat_v0_1.py \
  chat --repo-root . --max-turns 2
```

Prompts (enter separately):

1. `In Crito, why does Socrates think we should not follow the opinion of the many in questions of justice? Quote a source-exact excerpt and distinguish Socrates from Crito.`
2. `When Socrates imagines the Laws of Athens speaking, are those the narrator's words or an independent historical speaker? What argument about escaping prison is being made? Cite the retrieved passage.`

A given question may retrieve passages from several works. The auditor checks the actual cited index records; it does **not** guarantee an answer or that the model cites *Crito* specifically. If citations fail, that is a real finding, not an approved fallback.

## E. Audit the real transcript on SOL login node

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
TRACE=$(ls -t results/s1/crito_expansion_v0_1/sessions/*.jsonl | head -n 1)
test -n "$TRACE" && test -s "$TRACE" || { echo 'ERROR: transcript not found'; exit 1; }
echo "$TRACE"

"$PYTHON" src/evaluation/s1_crito_expansion_audit_v0_1.py \
  audit-trace --repo-root . --trace-file "$TRACE" \
  --out-file results/s1/crito_expansion_v0_1/live_trace_audit_v0_1.json
```

Review the sibling `live_trace_audit_v0_1_review.csv` to grade every citation's philosophical support and speaker attribution. The automated audit is mechanical only; the human review is a separate gate. If you repeat a session, choose a new `--out-file` so older reports remain unchanged.

**Freeze gate:** both old baseline artifacts unchanged; new Crito source/index valid; *Crito* retrieval for a targeted question demonstrated; one real two-turn live conversation with mechanically valid citations; manual review of the claims and speakers (including the imagined Laws) accepted. Preserve the old 181-qrels development benchmark as the original-corpus result. Do not claim its metrics generalize numerically to the new corpus without a new controlled evaluation.
