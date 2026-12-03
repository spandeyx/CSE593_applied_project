# Justice and Piety v0.3 — Step 4 human signoff and freeze

## Scope and verified basis

This package **does not freeze anything on installation**. It adds exactly three repo-relative files:

1. `themes/the_relationship_between_justice_and_piety/the_relationship_between_justice_and_piety_theme_contract_freeze_signoff_v0_3.md` — fully assistant-pre-reviewed signoff, **not yet owner-approved**.
2. `validation/finalize_the_relationship_between_justice_and_piety_freeze_v0_3.py` — read-only-by-default strict verification and guarded `--freeze`.
3. `themes/the_relationship_between_justice_and_piety/STEP4_README.md` — this guide.

The accepted original worksheet remains untouched and pinned by SHA-256 `22dfedddffb7470f6da357298114b8f4743446afa8da0b6ddda5a7b2edec1ba4`.
The proposed v0.3 contract stays at SHA-256 `4bd147fcc69c8046eed6ab6c3e22f7e65bfb0c1c59b6b95b7381879dbc4aa473`.
The global policy and earlier Rhetoric/Wisdom/Epistemic contracts are **not included** in this ZIP and must not be modified.

The finalizer expects independently generated Mac and SOL `results_local.json` and `results_sol.json` from Step 3, with 83/83 structural checks per machine and matching validator/artifact hashes, check names, test counts and failures. The user reported a PASS comparison; the script independently reopens the reports, which are **not** distributed inside this package. It also verifies original v0.4/v0.5 source snapshots and their canonical copies.

## Install ONLY from the project root (Mac)

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
BASE=data/corpus_structure/semantic_support/contracts/v0_3
ZIP="$HOME/Downloads/p1a_v0_5_3_justice_piety_step4_freeze_signoff_v0_3_repo_install.zip"
test -d "$BASE/policy" && test -d "$BASE/themes/the_relationship_between_justice_and_piety" || { echo 'Wrong project root'; exit 1; }
test -f "$ZIP" || { echo "ZIP missing: $ZIP"; exit 1; }
echo "Destination: $(pwd -P)"
unzip -l "$ZIP"
unzip -o "$ZIP" -d "$(pwd -P)"
```

The archive contains no `data/` subdirectory *inside* a theme folder. Its three entries start with `data/corpus_structure/semantic_support/contracts/v0_3/`.

## Read the completely pre-reviewed signoff

Open:

`data/corpus_structure/semantic_support/contracts/v0_3/themes/the_relationship_between_justice_and_piety/the_relationship_between_justice_and_piety_theme_contract_freeze_signoff_v0_3.md`

The 14 checkboxes are **assistant-prechecked recommendations**, with full audit rationale in the file. They are **not owner signature**. Read them all. Uncheck anything you disagree with and do not freeze if a concern remains. In particular inspect F1, the direction of F2 (`just action -> piety?`), the AND formula and lack of ONE_OF, the INQUIRY challenge boundary, and the DEVELOPMENT_SET_INFORMED limitation. Once you personally approve the exact contract, set the three initially pending fields:

```text
**Freeze decision:** `APPROVE_AND_FREEZE`
**Owner confirmation (type your full name):** `Sarthak Pandey`
**Freeze-signoff date (YYYY-MM-DD):** `YYYY-MM-DD`   # replace with your actual signoff date
```

Do not change the accepted calibration worksheet date `2026-11-21`.

## Verify and freeze on Mac

```bash
BASE=data/corpus_structure/semantic_support/contracts/v0_3
python3 "$BASE/validation/finalize_the_relationship_between_justice_and_piety_freeze_v0_3.py"
# Only after VERIFIED: Ready to freeze
python3 "$BASE/validation/finalize_the_relationship_between_justice_and_piety_freeze_v0_3.py" --freeze
```

Pre-signature verification **must fail** (by design) if any approval field remains PENDING. Once signed, it rechecks exact source/policy/contract/worksheet/validator hashes, actual 83/83 Mac/SOL JSON reports, full check identities, deterministic test counts and approval. `--freeze` creates `freeze_evidence_v0_3/` under this theme, snapshots reports/contract/worksheet/signoff and an attestation, then makes *this theme's* approved files and the snapshots read-only. A second freeze is blocked; creating a new approved version is required for any substantive edits.

## Sync just the required materials to SOL

From your Mac's project root **after** the Mac freeze succeeds:

```bash
BASE=data/corpus_structure/semantic_support/contracts/v0_3
rsync -avR \
  "./$BASE/validation/finalize_the_relationship_between_justice_and_piety_freeze_v0_3.py" \
  "./$BASE/themes/the_relationship_between_justice_and_piety/the_relationship_between_justice_and_piety_theme_contract_freeze_signoff_v0_3.md" \
  "./$BASE/validation/the_relationship_between_justice_and_piety_v0_3/results_local.json" \
  spande96@sol.asu.edu:/scratch/spande96/VideoAvatar/
```

The frozen policy, previously frozen theme contracts, candidate JSON, worksheet and source snapshots were already sent for Step 3; this transfer does not overwrite them.

On SOL:

```bash
cd /scratch/spande96/VideoAvatar
BASE=data/corpus_structure/semantic_support/contracts/v0_3
PYTHON=/home/spande96/.conda/envs/avatar-dapt-v01/bin/python
"$PYTHON" "$BASE/validation/finalize_the_relationship_between_justice_and_piety_freeze_v0_3.py"
# Only after VERIFIED: Ready to freeze
"$PYTHON" "$BASE/validation/finalize_the_relationship_between_justice_and_piety_freeze_v0_3.py" --freeze
```

Do not claim SOL freeze success until its actual `FROZEN` output is observed.

## Research integrity and limitations

This contract is `INQUIRY`, with two `REQUIRED` facets and `DIRECT_SUPPORT = F1 AND F2`. The frozen policy prohibits facet-level `CHALLENGED` for an INQUIRY; a theme-level `CHALLENGES` label is reserved for an explicitly evidenced challenge to necessary inquiry framing. Structural deterministic tests and source-span membership checks do not prove philosophical entailment, human agreement, reliability of LLM judgments, or held-out generalization. This contract was developed on material with prior project exposure and is correctly labeled `DEVELOPMENT_SET_INFORMED`.

The finalizer verifies contents of two JSON reports, but does not cryptographically authenticate the physical machine that produced them: correct Mac/SOL provenance depends on running Step 3 independently as previously documented. Read-only filesystem permissions discourage accidental changes but are not tamper-proof.
