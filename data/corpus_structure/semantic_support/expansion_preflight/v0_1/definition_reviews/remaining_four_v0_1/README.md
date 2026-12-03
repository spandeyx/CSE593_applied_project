# P1A v0.5.3 — Remaining four human definition reviews (v0.1)

**Scope:** Human suitability decisions only. This package contains exactly one consolidated, thoroughly pre-reviewed Markdown worksheet, one immutable-intent source manifest, this guide, and a **read-only** Python verifier. It does not overwrite `eight_theme_definition_review_decisions_v0_2.md`, any v0.4/v0.5 candidate JSONL, frozen global policy, or any of the four frozen contracts. It does not generate facet contracts.

## Installation on Mac (from the actual VideoAvatar root)

```bash
cd "$HOME/PycharmProjects/VideoAvatar" || exit 1
ZIP="$HOME/Downloads/p1a_remaining_four_definition_suitability_review_v0_1_repo_install.zip"
BASE=data/corpus_structure/semantic_support/expansion_preflight/v0_1

test -f "$ZIP" || { echo 'ZIP not found'; exit 1; }
test -f "$BASE/eight_theme_definition_review_decisions_v0_2.md" || { echo 'Wrong project root'; exit 1; }
test -d data/corpus_structure/semantic_support/contracts/v0_3/policy || { echo 'Wrong project root'; exit 1; }
printf 'Install destination: '; pwd -P
unzip -l "$ZIP"                    # inspect exact four paths
unzip -n "$ZIP" -d "$(pwd -P)"      # never overwrite an existing review
python3 "$BASE/definition_reviews/remaining_four_v0_1/validate_remaining_four_definition_review_v0_1.py" --repo-root .
```

The precheck should finish with **`REVIEW PRECHECK: PASS — final four-theme human approval NOT YET RECORDED`**, and show **24/24** analyst checks and four untouched pending records in v0.2. This is the correct state *before* human authorization.

## What the owner should review

Open:

`data/corpus_structure/semantic_support/expansion_preflight/v0_1/definition_reviews/remaining_four_v0_1/remaining_four_theme_definition_review_preverified_v0_1.md`

Read Section A (review rules), four separate Sections C1–C4 (exact original definitions, primary-text cross-check, strict boundaries, six checked analyst assertions each), and Section D (cross-theme boundaries). The analyst recommends **ACCEPT_UNCHANGED** for each with its own strict boundary. That recommendation does not mean the owner already approved anything. If any theme is disputed, leave the signoff pending and request a separately reviewed revision. Do not change pre-reviewed analytical text to make validation pass.

If you agree with all four, edit only three fields in Section F:

```text
**Owner overall decision:** `APPROVE_ALL_FOUR_AS_REVIEWED`
**Owner full-name confirmation:** `Sarthak Pandey`
**Owner signoff date (YYYY-MM-DD):** `YYYY-MM-DD`  # your actual signoff date
```

Then run:

```bash
BASE=data/corpus_structure/semantic_support/expansion_preflight/v0_1
python3 "$BASE/definition_reviews/remaining_four_v0_1/validate_remaining_four_definition_review_v0_1.py" \
  --repo-root . --require-owner-signoff
```

The validator requires the exact owner confirmation, a real ISO date not predating the earlier accepted review, all four original candidate IDs/definitions and issue metadata, 24/24 analyst checks, the original v0.2 worksheet unchanged, and all four frozen contracts and policy matching their exact documented hashes. It does **not** edit files or freeze anything.

## Next state

After signed verification succeeds, **prepare a new `eight_theme_definition_review_decisions_v0_3.md`** reconciling the four approved definitions with the four earlier approved decisions. That is a *separate* step with its own integrity validation; do not rewrite v0.2 in place. Three of the earlier decisions authorize only preparation of separately versioned replacement proposals—not completed facet contracts. Any later contract construction requires its own definition/facet approval and Mac–SOL validation.

No need to transfer this review-only package to SOL until your workflow specifically calls for synchronized audit records. Keep SOL free of unnecessary files.
