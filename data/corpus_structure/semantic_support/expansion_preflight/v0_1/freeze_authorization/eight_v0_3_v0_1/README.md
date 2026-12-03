# Eight-contract exact-hash freeze authorization v0.1

This package is **prepared but not signed**. Existing definition/facet approvals and the frozen policy/four contracts remain untouched.

1. Install at repository root with `unzip -n ZIP -d "$(pwd -P)"` (after `cd "$HOME/PycharmProjects/VideoAvatar"`).
2. Review `eight_contract_freeze_owner_signoff_v0_1.md`; inspect its eight hashes against your READY_TO_FREEZE JSON. If and only if you approve, change all four checkboxes to `[x]`, set `Freeze decision` to `APPROVE_AND_FREEZE`, type `Sarthak Pandey` in `Owner confirmation`, and enter the actual date `YYYY-MM-DD`. Do not edit existing pinned candidate or policy JSON.
3. On Mac, with `BASE=data/corpus_structure/semantic_support/expansion_preflight/v0_1/freeze_authorization/eight_v0_3_v0_1` run `python3 "$BASE/finalize_eight_contract_freeze_v0_1.py" precheck --repo-root .`.
4. Only after reviewing the PASS, run `python3 "$BASE/finalize_eight_contract_freeze_v0_1.py" freeze --repo-root .`.
5. This guarded finalizer reuses the previous audit read-only, checks hashes and approvals, copies exact v0.3 contract bytes to `contracts/v0_3/themes/<slug>/`, and writes 8 immutable-by-permissions attestations plus a consolidated manifest under `freeze_evidence_v0_3`. It refuses existing outputs; never overwrites the previous four frozen contracts or global policy.
6. After freezing on Mac, transfer the signed worksheet, generated frozen contracts, manifest and attestations to SOL, then verify exact hashes there. Do not rerun synthetic checks.

Limitations: owner confirmation is an explicit typed approval recorded in a file, not a cryptographic e-signature. OS read-only permissions are a safeguard, not cryptographic immutability; the SHA pins provide integrity detection. No passage-level accuracy certification is implied.
