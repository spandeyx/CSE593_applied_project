# P1A v0.5.3 — Expansion preflight v0.1

This is a **source-and-audit package**, not a facet-contract or freeze package. It installs only within `data/corpus_structure/semantic_support/expansion_preflight/v0_1/` and never writes under `contracts/v0_3/`.

Contents:

- `remaining_eight_source_registry_v0_1.jsonl`: eight exact source candidate records in review-registry form, with record-level hashes, provenance and v0.5 refinement issues.
- `source_manifest_v0_1.json`: source-file hashes, pinned frozen contract hashes and eight/four candidate IDs.
- `cross_theme_boundary_review_v0_1.md`: full exact candidate definitions, provisional boundaries and human suitability questions; **no facet proposals**.
- `four_contract_freeze_evidence_baseline_v0_1.md`: verified archived pins and outstanding host attestation questions.
- `audit_four_contract_freeze_evidence_v0_1.py`: **read-only** audit of your actual Mac or SOL repository, no file writes.
- `validate_eight_theme_registry_v0_1.py`: **read-only** byte/metadata validation of all eight registry entries against both original source JSONLs.
- `eight_theme_definition_review_decisions_v0_1.md`: owner decision form; deliberately unsigned, with every original definition present.

### Safe Mac install (project root only)

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/p1a_eight_theme_source_boundary_preflight_v0_1_repo_install.zip"
test -d data/corpus_structure/semantic_support/contracts/v0_3/policy && test -f "$ZIP" || exit 1
unzip -l "$ZIP"  # first confirm every entry begins with data/corpus_structure/semantic_support/expansion_preflight/v0_1/
unzip -o "$ZIP" -d "$(pwd -P)"
python3 data/corpus_structure/semantic_support/expansion_preflight/v0_1/validate_eight_theme_registry_v0_1.py --repo-root .
python3 data/corpus_structure/semantic_support/expansion_preflight/v0_1/audit_four_contract_freeze_evidence_v0_1.py --repo-root .
```

### SOL audit

Transfer only this new `expansion_preflight/v0_1/` directory from the Mac, preserving relative path with `rsync -avR`, then on SOL from `/scratch/spande96/VideoAvatar` run the same script with the available Python environment. Compare the printed per-contract statuses; do not copy fake attestations or rerun freeze just to satisfy the audit.

The script is intentionally non-destructive and reports missing evidence rather than claiming a freeze occurred. It does not replace the existing v0.3 contract validators or freeze finalizers.

### Next gate

Approve or revise the eight **original definitions** and their cross-theme boundaries before generating any new facet JSONs. Preserve the frozen policy, four frozen contracts and their original source records unchanged. No passage-level evaluation is performed here.
