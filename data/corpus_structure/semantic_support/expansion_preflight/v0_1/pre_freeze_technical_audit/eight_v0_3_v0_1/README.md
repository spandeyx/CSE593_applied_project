# Eight-contract pre-freeze technical audit v0.1

This **read-only** package installs only in a new `expansion_preflight/v0_1/pre_freeze_technical_audit/eight_v0_3_v0_1/` folder. It includes:

- `audit_eight_pre_freeze_v0_1.py` — replays the installed strict candidate validator without writing reports, compares already-existing Mac/SOL reports, confirms Courage/F1 and frozen policy identity, then lists likely downstream code consumers without executing them.
- `PRE_FREEZE_AUDIT_FINDINGS_v0_1.md` — current audited evidence, limitations, and required real-consumer integration tests.
- This README.

**Mac — from real VideoAvatar repo root:**

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/p1a_eight_pre_freeze_technical_audit_v0_1_repo_install.zip"
BASE=data/corpus_structure/semantic_support/expansion_preflight/v0_1
AUDIT="$BASE/pre_freeze_technical_audit/eight_v0_3_v0_1/audit_eight_pre_freeze_v0_1.py"
test -f "$ZIP" && test -f "$BASE/strict_contracts/eight_v0_3_corrected_v0_2/candidate_manifest_v0_2.json" || exit 1
unzip -l "$ZIP"
unzip -n "$ZIP" -d "$(pwd -P)"
python3 "$AUDIT" --repo-root .
```

Expected **if all prior source, owner, and Mac/SOL checks remain valid**: Gate A PASS, Gate B PASS, Gate C UNVERIFIED, Gate D NOT_DEMONSTRATED, overall `PARTIAL_PASS` pending actual downstream integration evidence. A failed prerequisite is **not** a signal to change frozen artifacts.

The script never writes to source, contract, policy, report, or signoff files. It does not run unknown modules located during consumer discovery and it does not attempt to re-freeze anything.

**Next:** Review the reported candidate consumer files. Identify the real generic contract loader and labeling pipeline, supply representative non-held-out fixture inputs, then run the actual pipeline on one of the 2-facet contracts and the single-facet Courage contract. Preserve evidence of C0/C1/C2, exact spans and precedence. Repeat only the **new integration test** on SOL if cross-machine confirmation is required; the completed 243-test regression is not being repeated for its own sake.

**Freeze authorization after integration passes:** use one consolidated eight-hash owner signoff and eight individual attestation records, not eight redundant review worksheets.
