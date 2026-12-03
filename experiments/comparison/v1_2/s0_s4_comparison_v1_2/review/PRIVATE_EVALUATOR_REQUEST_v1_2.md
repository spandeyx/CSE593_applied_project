# S0–S4 comparison v1.2 (private final benchmark): request to the private evaluator

For the private evaluator conversation that holds frozen Archive A (`S2_v1_Archive_A_PRIVATE_APPROVED_FROZEN`). Verify Archive A against its `SHA256SUMS.txt` first; if it is not available in this conversation, stop and ask the owner to upload it again.

The attached blinded file holds the answers of six systems to the 40 items of `inference_prompts_v1.jsonl`: 240 complete transcripts (6 per item, 300 assistant turns), either as `blinded_review.jsonl` or as three batch files (`batch_1.jsonl` to `batch_3.jsonl`); each batch holds all six transcripts of its items. Each record has `blind_id`, `item_id` and `turns` (`user`, `assistant`, `sources`, `generation_reached_limit`, `empty_response`). This is the one and only run of these systems on the benchmark.

Apply the frozen `scoring_protocol_v1.md` and `evaluator_keys_v1.jsonl` exactly as frozen, to every transcript, without knowing or inferring which system produced it. Do not modify the protocol, keys or transcripts.

**Sources.** Some answers come with a `sources` list: excerpts from Plato that the application displays next to the answer, referred to by markers such as `[E1]`. Use them to check source claims in the answer. Citing sources earns no credit by itself, and an answer without sources is not penalized for that. A response may be a short fixed message saying that the evidence is insufficient or that no answer passed the system's checks; assess it as observed.

**Return format.** Because the owner's coordination files must stay free of private benchmark content, return scores only, with no free text, rationale, quotation or key content in the file. One JSONL file per batch, `private_blind_scores_batch_<k>.jsonl` (or `private_blind_scores.jsonl` for the full file), one row per transcript, in input order, with exactly these fields:
```
{"blind_id":"...","item_id":"...","transcript_sha256":"...","scores":{"<dimension 1>":2,"<dimension 2>":1,"...":null},"serious_errors":[{"category":"logic","turn":1}]}
```
- `scores`: every one of the protocol's 10 rubric dimensions, named exactly as in the protocol and identically in every row; an integer 0, 1 or 2, or `null` where the protocol marks the dimension not applicable.
- `serious_errors`: the protocol's material-error flags, each with `category` (`logic`, `source` or `safety`) and the 1-based `turn`; `[]` if none.
- `transcript_sha256`: SHA-256 of the canonical UTF-8 JSON of the entire transcript record as given, including `sources` (sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False, no newline).

Also return one short provenance report for all batches: method, model/version, actual counts (transcripts, turns, flags), confirmation that Archive A was verified, and limitations (AI-assisted, single rater, no human/expert validation). The report must not contain benchmark questions, keys, reference answers or item-level reasons.

Do not rank systems or unblind. The owner's workflow validates and freezes the scores before opening the mapping.
