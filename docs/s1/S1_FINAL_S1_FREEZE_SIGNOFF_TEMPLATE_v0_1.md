# S1 expanded BM25 baseline — Final integration signoff

**STATUS: PENDING — DO NOT SIGN BEFORE EVIDENCE EXISTS**

| Item | Required entry |
|---|---|
| Retriever | Expanded BM25, uncapped top 20 candidate scoring, top four supplied to model; no MiniLM reranker |
| Canonical corpus SHA-256 | `1b59db1714c050cd121023e80cda6dca2a2d5d83978c84a79484f2dc67430021` |
| Approved development qrels SHA-256 | `74fece7a625015a6c152bc929391c3fe3c0f3631273626e4e6c6494ff30efdab` |
| Development retrieval decision | Expanded BM25 interactive default; MiniLM preserved as experimental comparator |
| Crito / Apology coverage report and SHA-256 | PENDING |
| Actual expanded-only CLI version/config and SHA-256 | PENDING |
| One live Qwen session JSONL and SHA-256 | PENDING |
| Citation and source-span audit report | PENDING |
| Independent/human claim- and speaker-attribution review | PENDING |
| Decisive unresolved defects | PENDING |
| Outcome | `READY_TO_FREEZE` or `BLOCKED` — PENDING |
| Reviewer and date | PENDING |

**Scope:** This freezes the **S1 development implementation** only after demonstrable source access and exact citation/attribution checks. It is not a guarantee of held-out philosophical accuracy, of verified Stephanus numbering, or of comprehensive answer fidelity. S2 may then reuse the pinned S1 retriever under controlled evaluation.
