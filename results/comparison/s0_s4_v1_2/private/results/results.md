# S0-S4 comparison v1.2 results: private set (40 items)

| Arm | B1 | B2 | B3 | B4 | B5 | claim_support_attribution | epistemic_handling | knowledge | multi_turn_consistency | task_relevance | answers_with_serious_flags | serious flags (logic/source/safety) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S0 | 1.7143 | 1.6 | 1.6 | 1.6 | 1.5455 | 0.6667 | 1.275 | 0.3 | 1.6 | 1.525 | 13 | 3/10/0 |
| S1 | 1.5714 | 1.6 | 1.6 | 1.8 | 1.5455 | 0.2667 | 1.425 | 0.0 | 1.4 | 1.225 | 3 | 3/0/0 |
| S2 | 1.1429 | 1.0 | 1.3333 | 1.4 | 1.6364 | 0.7333 | 1.125 | 0.1 | 1.4 | 1.425 | 14 | 5/9/0 |
| S3 | 1.0 | 1.2 | 1.3333 | 1.2 | 1.2727 | 0.2667 | 1.275 | 0.0 | 1.6 | 1.175 | 3 | 3/0/0 |
| S4 | 1.8571 | 1.4 | 1.6667 | 1.2 | 1.3636 | 0.5333 | 1.225 | 0.4 | 1.6 | 1.425 | 14 | 5/10/0 |
| S4_control | 1.7143 | 1.2 | 1.6667 | 1.2 | 1.2727 | 0.5333 | 1.2 | 0.4 | 1.4 | 1.425 | 13 | 3/10/0 |

Paired contrasts (item score: mean of applicable rubric dimensions; 95 % bootstrap interval over items):

| Contrast | Mean difference | 95 % interval | A better / tie / B better | Meaning |
|---|---:|---|---|---|
| S4 - S4_control | 0.0321 | -0.0904 to 0.1496 | 9 / 26 / 5 | DAPT effect (the research question): same Base family, S2 recipe and data, no-retrieval prompt; only the DAPT starting weights differ |
| S1 - S0 | -0.1192 | -0.3008 to 0.0663 | 10 / 19 / 11 | Grounded configuration (grounded prompt and policy v1.1; excerpts only for source questions), no adapter |
| S2 - S0 | -0.1596 | -0.3508 to 0.0362 | 8 / 18 / 14 | Persona SFT adapter, no retrieval |
| S3 - S1 | -0.1608 | -0.3417 to 0.0204 | 6 / 21 / 13 | Ability-recovery adapter within the grounded configuration |
| S4_control - S2 | 0.03 | -0.195 to 0.2425 | 14 / 17 / 9 | Base versus Instruct starting model under the same SFT recipe, data and prompt, no retrieval |
| S4 - S2 | 0.0621 | -0.1692 to 0.2938 | 15 / 16 / 9 | DAPT-Base versus Instruct under the same SFT recipe (mixes DAPT with Base versus Instruct) |

Limitations:

- Single AI reviewer; no human or second rater; no inter-rater agreement.
- Arms with retrieval (S1, S3) show cited sources, so the reviewer can tell grounded from ungrounded answers (but not which arm); citing sources earned no credit by itself.
- S1 and S3 use grounded policy v1.1 (narrower quote rule; no excerpts for plain-reasoning turns); results of the frozen v1.0 policy are in comparison v1.0.
- S4 and S4-control run without retrieval, the condition they were trained in. Their adapters (S4 v1.1) also train the embedding rows of the two chat tokens, untrained in the Base family; S2's do not need to. No DAPT test with retrieval exists (v1.0 showed the retrieval prompt was outside S4's training).
- Bootstrap intervals resample items and ignore reviewer uncertainty.
- Private benchmark: run once; sources such as Ion and Xenophon are outside the retrieval index.
