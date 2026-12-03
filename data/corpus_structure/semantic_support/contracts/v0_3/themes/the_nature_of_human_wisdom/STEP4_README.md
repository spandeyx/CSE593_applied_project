# Step 4 — Human Wisdom v0.3 freeze signoff

Step 3 has passed on Mac and SOL. **This ZIP does not automatically approve or freeze anything.** It adds only two new files: the signoff form and finalization gate. The global v0.3 policy, frozen rhetoric contract, accepted wisdom worksheet (including `19-10-2026`), wisdom JSON and Step 3 validator are unchanged.

## 1. Install (Mac project root)

```bash
unzip -o "$HOME/Downloads/p1a_wisdom_step4_freeze_signoff_v0_3_repo_install.zip" -d .
```

## 2. Owner signoff (Mac)

Open `data/corpus_structure/semantic_support/contracts/v0_3/themes/the_nature_of_human_wisdom/wisdom_theme_contract_freeze_signoff_v0_3.md`. Review the original definition, 11 confirmations and pinned SHA. If you approve **this exact JSON**, check all 11 boxes `[x]`, replace `PENDING` in **Freeze decision** with `APPROVE_AND_FREEZE`, type `Sarthak Pandey` in **Owner confirmation**, and enter the **actual** freeze-signoff date in ISO `YYYY-MM-DD`. The worksheet's `19-10-2026` remains unchanged. This is a new signoff event, not a change to the historic worksheet.

If you do not approve, leave decision pending. **Do not** run `--freeze`.

## 3. Verify then freeze on Mac

```bash
BASE=data/corpus_structure/semantic_support/contracts/v0_3
python3 "$BASE/validation/finalize_human_wisdom_freeze_v0_3.py"
python3 "$BASE/validation/finalize_human_wisdom_freeze_v0_3.py" --freeze
```

The first command checks the exact SHA-256 of the global policy, frozen rhetoric, wisdom JSON, worksheet, and validator, verifies completed signoff, and compares local and SOL `results_*.json` (46/46). It changes no files. The second snapshots reports to `themes/the_nature_of_human_wisdom/freeze_evidence_v0_3/`, creates an attestation JSON, then sets the wisdom contract, checksum, worksheet, signoff and evidence snapshots **read-only**. It does **not** modify global policy or rhetoric. Read-only permissions are not cryptographic immutability; verify hashes when consuming the contract.

## 4. Transfer to SOL and freeze there

Run from the Mac project root **after successful Mac freeze**:

```bash
BASE=data/corpus_structure/semantic_support/contracts/v0_3
rsync -avR   "./$BASE/themes/the_nature_of_human_wisdom/wisdom_theme_contract_freeze_signoff_v0_3.md"   "./$BASE/validation/finalize_human_wisdom_freeze_v0_3.py"   "./$BASE/validation/human_wisdom_v0_3/results_local.json"   spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

On SOL (the previously generated `results_sol.json` must still be present):

```bash
cd /scratch/spande96/VideoAvatar
BASE=data/corpus_structure/semantic_support/contracts/v0_3
/home/spande96/.conda/envs/avatar-dapt-v01/bin/python "$BASE/validation/finalize_human_wisdom_freeze_v0_3.py"
/home/spande96/.conda/envs/avatar-dapt-v01/bin/python "$BASE/validation/finalize_human_wisdom_freeze_v0_3.py" --freeze
```

Run Step 4 only once per machine. On subsequent audits, confirm the pinned SHA-256 and consult preserved `freeze_evidence_v0_3`. For any substantive change, create a new version and hash rather than editing v0.3.

## Interpretation

`APPROVE_AND_FREEZE` establishes approved, versioned **theme-specific calibration rules** for development. It does not prove the LLM labels actual Plato passages correctly. Later passage-level evaluation remains essential.
