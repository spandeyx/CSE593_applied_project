# P1A v0.5.3 — Four flagged theme definitions, outside review v0.1

**Scope:** Four *original* v0.4/v0.5 definition candidates; NOT new facet contracts or a freeze. The older eight-theme review file, both original JSONL files, frozen global policy v0.3 and four frozen contracts are not overwritten.

## Package contents

- `four_flagged_theme_definition_review_preverified_v0_1.md` — **one master worksheet** with four independent outside-review decisions, 20 pre-reviewed evidence checks, exact originals, three proposed replacements and one unchanged-original boundary, plus one human signoff at the end.
- `pre_review_manifest_v0_1.json` — the four original source IDs/definitions, exact proposed replacement wordings, decisions, source fingerprints and analyst-content fingerprint.
- `validate_four_flagged_review_v0_1.py` — **read-only** integrity and signoff checker.
- `README.md` — this guide.

## Recommended decisions (outside reviewer, not owner)

1. *Apology*, `the relationship between knowledge and belief` — `REVISE_AS_SEPARATE_VERSION`.
2. *Laches*, `nature_of_virtue` — `ACCEPT_UNCHANGED` **only with strict virtue-level evidence boundary** (updated from prior review; full explanation in worksheet).
3. *Laches*, `courage_as_multifaceted_quality` — `REVISE_AS_SEPARATE_VERSION`.
4. *Gorgias*, `knowledge_vs_belief_in_arts_and_discourse` — `REVISE_AS_SEPARATE_VERSION`.

Read Sections **A (rules)**, **C1–C4 (individual reviews)**, **D–E (boundaries and next gate)**, and **F (one owner signoff)**. Do not approve if any replacement or boundary misstates your intention.

## Safe installation — **Mac VideoAvatar project root only**

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/p1a_four_flagged_theme_definition_review_v0_1_repo_install.zip"
test -f "$ZIP" && test -d data/corpus_structure/semantic_support/contracts/v0_3/policy || { echo 'Missing ZIP or wrong root'; exit 1; }
unzip -l "$ZIP"
unzip -o "$ZIP" -d "$(pwd -P)"
BASE=data/corpus_structure/semantic_support/expansion_preflight/v0_1/definition_reviews/four_flagged_v0_1
python3 "$BASE/validate_four_flagged_review_v0_1.py" --repo-root .
```

The default precheck should report that original sources and 20 analyst checks **PASS** but owner signoff is **PENDING**.

## Personal review and single signoff

Read the master worksheet. If you agree with **all four exact proposed decisions and replacement wordings**, edit **only Section F**:

```text
**Owner overall decision:** `APPROVE_ALL_FOUR_AS_REVIEWED`
**Owner full-name confirmation:** `Sarthak Pandey`
**Owner signoff date (YYYY-MM-DD):** `YOUR_ACTUAL_DATE`
```

Then run:

```bash
python3 "$BASE/validate_four_flagged_review_v0_1.py" --repo-root . --require-owner-signoff
```

If you disagree with any theme, **do not sign Section F**; record that difference in the conversation so a new worksheet version can reflect the revised decision. This script intentionally rejects changes to the already pre-reviewed substantive sections rather than silently accepting them.

**Next stage after signed review:** Reconcile these four approved decisions into the existing eight-theme owner worksheet (leave other four pending); then create three separately versioned candidate replacement proposals (with new identities), preserve `nature_of_virtue` unchanged with its approved strict boundary, and do source-grounded evidence checks before any facet JSONs. This approval does not authorize changes to v0.4/v0.5, global policy or existing frozen contracts. No need to upload this review to SOL merely for initial human signoff.
