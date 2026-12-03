# Method selection — Bundle 1

| Alternative | Decision | Rationale |
|---|---|---|
| Native chat template + actual turn history | Select | Established model-native inference, simplest control, no auxiliary interpretation errors |
| Reuse existing matched no-RAG system prompt byte-for-byte | Select | Already developed and used in prior S2 evaluation; avoids simultaneous prompt changes |
| Always-on or adaptive RAG | Defer | B1 deliberately tests generation independent of evidence; B2 is a separate intervention |
| Rule-based or LLM-extracted state | Defer | Needs separate correctness and provenance tests; no benefit established yet |
| Multi-agent planning or self-critique | Defer | Extra generation, cost and confounds; SocraticLM is not proof this runtime needs such a method |
| Sampling sweep or new fine-tuning | Reject for this stage | Not needed to establish current capability; avoid repeated experiments |
| Greedy decoding, one generation per turn | Select | Matches previous development protocol in principle; no answer repair, no hidden retries |

Use 8,192 input tokens (explicitly increased from prior shared S1/S3 cap of 4,096 to retain full longer sessions), 384 new tokens as in shared runtime, seed 20261123, BF16 base, same template and prompt for both arms. At budget overflow stop with a clear error; never silently truncate. The selected maximum is an engineering budget, not optimized or experimentally established. For baseline vs adapter use distinct names `BASE` and `ADAPTED`; do not relabel this application evaluation S0/S2/S1/S3. Full adapter strength is not deployment qualification. No extra training or dependencies installed. Reuse parent adapter lineage checks independently of corpus dependencies. GPU tests pending.
