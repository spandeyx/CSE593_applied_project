# Crito canonical corpus expansion — source reconciliation and contract export v0.1

## Critical finding

Previous VideoAvatar normalization artifacts already contain an upstream **Gutenberg Jowett *Crito***, `plato_crito_jowett_gutenberg_1657`. The September 2026 normalized corpus validation reported PASS for this dialogue. Its output manifest records normalized SHA-256 `4bfe860a921312773e382ef567f481210e38cf52303bfb3c64dd0fda0c8d6386`. The newer MIT source is a distinct transcription and must not silently replace the Gutenberg text. The S1 canonical thematic batch, by contrast, had no *Crito* passages.

## Purpose

This is **read-only discovery** before exact implementation. It confirms the upstream source's SHA-256, checks the original frozen 3,466-passage snapshot, identifies the live batch/index builder functions, and exports the minimum relevant repository code, original Gutenberg text, and schema samples for a safe separately versioned expansion. It does **not** perform corpus rebuilding or S1 testing and must not be reported as having done so.

## Mac installation

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/videoavatar_crito_upstream_reconciliation_v0_1_repo_install.zip"
test -s "$ZIP" || exit 1
unzip -l "$ZIP"
unzip -n "$ZIP" -d "$(pwd -P)"
python3 -m unittest discover -s tests -p 'test_s1_crito_expansion_contract_audit_v0_1.py' -v
```

## Mac → SOL

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
rsync -avR \
  ./src/evaluation/s1_crito_expansion_contract_audit_v0_1.py \
  ./tests/test_s1_crito_expansion_contract_audit_v0_1.py \
  ./docs/s1/CRITO_CANONICAL_EXPANSION_RECONCILIATION_RUNBOOK_V0_1.md \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

## SOL read-only audit

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
"$PYTHON" -m unittest discover -s tests -p 'test_s1_crito_expansion_contract_audit_v0_1.py' -v
"$PYTHON" src/evaluation/s1_crito_expansion_contract_audit_v0_1.py \
  --repo-root . \
  --out-dir results/s1/crito_expansion_contract_v0_1
```

The report will explicitly fail closed if either baseline SHA-256 differs, a required script is missing, or Crito is already indexed. Do not force or overwrite results on a mismatch. The exported ZIP contains only allowlisted files.

## Get exact repository contract bundle onto the Mac

```bash
scp spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/results/s1/crito_expansion_contract_v0_1/s1_crito_exact_repo_contract_review_v0_1.zip "$HOME/Downloads/"
```

Upload this ZIP for exact implementation of canonical passages and a separately versioned BM25 index. No DAPT/P1A training or reannotation is involved. Original canonical hashes and experimental comparisons remain valid for the original corpus.
