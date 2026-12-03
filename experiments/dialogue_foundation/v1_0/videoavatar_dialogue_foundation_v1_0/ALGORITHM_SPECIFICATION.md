# Bundle 1 — approved-for-build technical contract (owner review pending)

For immutable delivered history H, new user utterance u, fixed prompt P and model weights W, form messages M = [system(P), H, user(u)]. Apply the checkpoint's native chat template once, producing IDs x. Require 0 < |x| <= 8192 and |x|+384 <= model context. Reject empty inputs, nonalternating role history and control-token injection; reject overflow without state mutation. Generate greedy continuation y, with checkpoint EOS configuration, at most 384 tokens. Decode continuation only, no semantic repairs or retries. Append exact decoded response to history if nonempty. A cap hit remains recorded as such and output is retained. Empty response or infrastructure failure stops the run; no substitution by canned philosophical text. Input error in manual chat ends the run with diagnostic rather than a silent context change. Keep raw token IDs, exact messages, metadata, latency and output text in append-only JSONL. No claims that a successful generation is logically correct.

```text
for each scenario, arm:
    H = []
    for u in frozen scripted user turns:
        x = native_template(system + H + [user(u)])
        check input budget and context
        y = generate_once(x, greedy, max_new_tokens=384)
        a = decode(y, skip_special_tokens=True)
        log raw IDs, M, x hash, a, limit and timing
        if a empty: fail, preserve diagnostic
        H = H + [user(u), assistant(a)]
```

Backend identity must verify pinned offline model revision, model type, config/tokenizer identity hashes, BF16 base, and ADAPTED training-result + adapter manifest + complete file hashes. For adapter assert expected LoRA topology/rank/scaling and compare logits on an identical probe with adapter absent, disabled, and active (tolerance .02 inherited from parent). Log package versions and full generation configuration; no assumption of exact deterministic GPU reproducibility. Snapshot path and configuration fingerprints do not constitute a full model-weight cryptographic audit. Only read known training/adapter files; no private eval materials. No retrieval module imported. Model interface is `prepare(messages) -> tokenized prompt`, `generate(prepared) -> continuation record`.

Preprocessing O(sum over t of tokenized history length), as full histories are rebuilt each turn; transformer prefill attention worst-case O(n²) and generation uses KV caching; no claim of optimized runtime. Memory bounded by explicit input cap; on-disk log scales with full prompts plus generated IDs (roughly quadratic in number of turns). Logs contain conversation content, local only. No persistent belief memory or semantic reasoning verifier. Downstream bundles consume the same message schema. Unit tests use synthetic backend and tokenizer fixtures; they cannot test actual Qwen semantics. Real inference on SOL required.
