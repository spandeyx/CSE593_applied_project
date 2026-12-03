# S1/S3 grounded policy v1.1

Two bounded corrections to the frozen S1/S3 integration package v1.0 (`experiments/s1_s3/integration_v1_0/`), used by the grounded arms S1 and S3 in the S0–S4 comparison v1.2. The frozen package is not edited: `runtime/integration_v1_1.py` imports it, checks its pinned SHA-256s and replaces only what is listed below. Both corrections apply to S1 and S3 alike and were frozen before the final benchmark.

## What changes

**1. Quote rule.** v1.0 required every quotation-marked span to appear word for word in a cited excerpt. That also rejected the user's own words (*What do you mean by "twice as effective"?*) and invented examples (*she might say: "…"*); on development questions, most fallback answers of the frozen policy discarded a draft for this reason alone. v1.1 accepts a quoted span if it is:

- (a) word for word in a cited excerpt (as v1.0); or
- (b) the user's own words from this conversation, as whole words, outside source mode; or
- (c) in an answer that refers to no source at all, judged outside the quotation marks: no evidence marker, no source language (Plato, Socrates, the works…), no dialogue speaker, no phrase such as "the passage" or "the provided evidence".

Any other quote is rejected as before. The rule judges the whole answer, not single sentences: a sentence-level version would accept a quote invented for Socrates (*He asks, "Would you agree?"*, with the marker in the next sentence), as found in the integration's live run. Rule (b) is not applied in source mode, where the user's words could be presented as a source's.

**2. No excerpts for plain reasoning.** In inquiry mode (no source request in this or the previous user turn, no explicit source), v1.0 still placed retrieved Plato excerpts in the prompt, and drafts then often brought Plato in unasked, the main cause of source-related rejections. v1.1 sends no excerpts in inquiry mode. Retrieval still runs and its passage IDs are recorded (`evidence_policy.retrieved_not_sent`). Source mode is unchanged. A fallback in such a turn says *"I could not give an answer that passed my own checks. Could you narrow or rephrase the question?"* instead of a message about source evidence.

Everything else is the frozen code: routing (`choose_mode`), retrieval, system prompt and policy text, every other check, the retry, history and speech text. `run_turn` is a copy of the frozen function; an AST comparison shows exactly three differences (the user's words collected, the inquiry fallback text, the user's words passed to the quote check).

## Evidence

The checks are deterministic, so they can be replayed on recorded drafts. Replaying v1.1 on all 27 drafts of the integration live run (source-oriented scenarios, `results/s1_s3/integration_v1_0/live_v1_0/`) changes at most 2 decisions (a hypothetical example; the user's word "loyalty"), both in inquiry mode, and the invented Socrates quote stays rejected. The effect on whole conversations comes from the comparison run, since a changed turn also changes later turns.

## Tests

From the repository root:

```bash
cd experiments/s1_s3/integration_v1_1/videoavatar_s1_s3_integration_v1_1 && ../../../../.venv-demo/bin/python -m unittest discover -s tests -v
```

19 tests: the frozen files match their pins; real drafts (user's words and invented examples accepted; the invented Socrates quote, quotes presented as "the provided evidence", an inexact Laches quotation and user's words in source mode rejected; whole-word matching); `run_turn` returns exactly the frozen record wherever neither correction applies (source answers, retries, missing requested source, budget trimming, every fallback); with the real retrieval index, a plain reasoning question gets no excerpts while retrieval is recorded, and a source question is handled exactly as by the frozen `handle`; the replay of the live run changes only quote findings in inquiry mode and never admits the invented quote.

## On Sol

Copied next to the comparison package as `/scratch/spande96/VideoAvatar/videoavatar_s1_s3_integration_v1_1/`. The comparison pins `runtime/integration_v1_1.py` by SHA-256 and passes `--integration-v11-dir` (see its `jobs/comparison_paths.sh`).
