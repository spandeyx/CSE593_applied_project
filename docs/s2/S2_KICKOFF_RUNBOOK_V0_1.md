# VideoAvatar — S2 kick-off/readiness v0.1

**Status:** Pre-training inventory, not S2 training authorization and not a change to any S1 freeze criteria.

## Experimental question

Does persona QLoRA supervised fine-tuning of the pinned instruction checkpoint improve defined Socratic dialogue behaviors relative to frozen S0, without retrieval? Later, S3 uses the same S2-trained weights/adapter with the frozen S1 retrieval configuration, and S4 tests DAPT's *incremental* contribution under a matched SFT dataset/evaluation protocol.

## First step: recover previous work before writing S2 code

Prior repository inventory indicated an archived persona-SFT specification, JSON schema, source plan, and evidence-bank extraction script. **This bundle does not assume their content or approval state.** The included Python script inventories those files and other relevant paths, hashes files up to 20 MiB, and writes only a new result JSON. It does not run GPU inference, parse the corpus, modify source files, or train.

### On Mac: install and upload

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/videoavatar_s2_kickoff_readiness_v0_1.zip"
test -s "$ZIP" || exit 1
unzip -t "$ZIP" || exit 1
unzip -n "$ZIP" -d "$PWD" || exit 1

python3 -m unittest discover -s tests -p 'test_s2_readiness_inventory_v0_1.py' -v || exit 1

rsync -avR \
  ./src/evaluation/s2_readiness_inventory_v0_1.py \
  ./tests/test_s2_readiness_inventory_v0_1.py \
  ./docs/s2/S2_KICKOFF_RUNBOOK_V0_1.md \
  ./docs/s2/S2_EXPERIMENT_CONTRACT_DRAFT_V0_1.md \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

### On SOL login node: inventory, no GPU allocation

```bash
cd /scratch/spande96/VideoAvatar || exit 1
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
"$PYTHON" -m unittest discover -s tests -p 'test_s2_readiness_inventory_v0_1.py' -v || exit 1
"$PYTHON" src/evaluation/s2_readiness_inventory_v0_1.py \
  --repo-root . \
  --out-file results/s2/readiness_v0_1/s2_readiness_inventory_v0_1.json
```

The script refuses to overwrite an existing report; use a new report filename for any repeat.

### Collect the archive specifications for the next S2 design decision

Run on Mac (or `scp` the files from SOL), after confirming the files exist:

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ls -lh docs/archive/persona_sft_v0.1/ || true
```

Share the inventory JSON and these archived files if present:
`persona_sft_data_spec_v0.1.md`, `persona_sft_example_schema_v0.1.json`, `persona_sft_source_plan_v0.1.csv`, and `build_persona_evidence_bank.py`.

## Next gate

1. Review the old SFT design and whether its speaker, source and split assumptions are valid.
2. Pin the exact S0 model, revision, prompting/decoding and the comparison protocol. **Do not silently reuse v0.3.x retry layers in S2.**
3. Pre-register an evaluation set and leakage rules *before* tuning or choosing examples.
4. Approve a new versioned S2 dataset contract and source-stratified sampling. Only then generate SFT examples or train QLoRA.

## Preserved boundaries

- No changes to S0, S1, DAPT, corpus, index, P1A, existing test sets, reviewed grades or source text.
- S2 has no retrieval. S3 and S4 have matched RAG settings.
- Source accuracy and philosophical fidelity take priority over imitating antiquated English.
- The rejected S1 outputs remain diagnostic/evaluation data; they are not automatically included in SFT training.
- Abstentions and unsupported claims are measured separately, not optimized by retry prompt chasing.
