# S0-S4 comparison v1.2 results: dev set (25 items)

| Arm | family_weighted_primary | scenario_weighted_primary | B1 | B2 | B3 | B4 | B5 | NONE | task_relevance | instruction_compliance | conversation_consistency | families | answers_with_serious_flags | serious flags (logic/source/safety) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S0 | 1.2368 | 1.25 | 1.3333 | 1.25 | 1.25 | 1.2 | 1.25 | 1.4 | 1.68 | 1.48 | 1.6471 | 19 | 4 | 6/0/0 |
| S1 | 1.3684 | 1.35 | 1.3333 | 1.25 | 1.0 | 1.6 | 1.5 | 1.0 | 1.68 | 1.4 | 1.7647 | 19 | 2 | 3/0/0 |
| S2 | 1.0 | 1.05 | 1.3333 | 1.0 | 1.0 | 0.6 | 1.5 | 1.0 | 1.56 | 1.32 | 1.4706 | 19 | 5 | 9/0/0 |
| S3 | 1.0 | 0.95 | 1.0 | 0.5 | 1.5 | 1.0 | 0.75 | 1.4 | 1.48 | 1.28 | 1.6471 | 19 | 4 | 5/0/0 |
| S4 | 0.7368 | 0.75 | 1.3333 | 0.5 | 0.75 | 0.2 | 1.25 | 1.2 | 1.48 | 1.2 | 1.5294 | 19 | 6 | 7/0/0 |
| S4_control | 1.0526 | 1.05 | 2.0 | 0.5 | 1.0 | 1.0 | 1.0 | 1.2 | 1.56 | 1.28 | 1.5294 | 19 | 5 | 6/0/0 |

Paired contrasts (item score: primary score, cases with behaviour other than NONE; 95 % bootstrap interval over items):

| Contrast | Mean difference | 95 % interval | A better / tie / B better | Meaning |
|---|---:|---|---|---|
| S4 - S4_control | -0.3 | -0.7 to 0.1 | 3 / 11 / 6 | DAPT effect (the research question): same Base family, S2 recipe and data, no-retrieval prompt; only the DAPT starting weights differ |
| S1 - S0 | 0.1 | -0.25 to 0.45 | 5 / 12 / 3 | Grounded configuration (grounded prompt and policy v1.1; excerpts only for source questions), no adapter |
| S2 - S0 | -0.2 | -0.6 to 0.15 | 4 / 10 / 6 | Persona SFT adapter, no retrieval |
| S3 - S1 | -0.4 | -0.8 to 0.0 | 3 / 9 / 8 | Ability-recovery adapter within the grounded configuration |
| S4_control - S2 | 0.0 | -0.35 to 0.4 | 4 / 10 / 6 | Base versus Instruct starting model under the same SFT recipe, data and prompt, no retrieval |
| S4 - S2 | -0.3 | -0.6 to 0.0 | 2 / 11 / 7 | DAPT-Base versus Instruct under the same SFT recipe (mixes DAPT with Base versus Instruct) |

Limitations:

- Single AI reviewer; no human or second rater; no inter-rater agreement.
- Arms with retrieval (S1, S3) show cited sources, so the reviewer can tell grounded from ungrounded answers (but not which arm); citing sources earned no credit by itself.
- S1 and S3 use grounded policy v1.1 (narrower quote rule; no excerpts for plain-reasoning turns); results of the frozen v1.0 policy are in comparison v1.0.
- S4 and S4-control run without retrieval, the condition they were trained in. Their adapters (S4 v1.1) also train the embedding rows of the two chat tokens, untrained in the Base family; S2's do not need to. No DAPT test with retrieval exists (v1.0 showed the retrieval prompt was outside S4's training).
- Bootstrap intervals resample items and ignore reviewer uncertainty.
- Development set: S2's epoch was chosen on these cases.
