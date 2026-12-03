# VideoAvatar — S1 Phase 1 source-aware retrieval: development evaluation v0.1

**Status:** `PRELIMINARY_RETRIEVAL_REVIEW—NO_ARCHITECTURE_CHANGE`  
**Evaluated configuration:** `BM25_POOL20_SOURCE_AWARE_V0_1` on 3,566 canonical passages.  
**Evidence:** 40-query scope report plus 160 passages from original `probe_40_top4_UNGRADED_review_v0_1.csv`.  
**Review provenance:** AI-assisted preliminary single-pass textual judgments; **not** independently approved human labels, blind review, or held-out evaluation.

## Executive decision

**Preserve Phase 1 unchanged; approve source-scoping functionality provisionally, but do not declare complete retrieval-quality acceptance or implement Phase 2 yet.** The source-aware mechanism passed the supplied development scope checks, and legacy results for genuinely unscoped queries were identical. The textual review finds meaningful philosophical evidence gaps, particularly for unscoped topics and two-work comparisons. Those gaps must first be confirmed by human adjudication and comparison with legacy passages on the *same* expanded corpus; they are not sufficient evidence by themselves to select a Phase 2 architecture.

## Frozen inputs and reproducibility

| Artifact | SHA-256 |
|---|---|
| Original 40-query report | `8c5327e32a422d9564dfd1f0a692cb397621e2af63e5aa35d1513ba556a342b4` |
| Original ungraded CSV (unaltered) | `0133b78344c1e511573bc6f544bfcff9140d79a941ff733d863f163189a2d689` |
| New AI-assisted annotated CSV | `2182152e3db4e3db682f25e31488185a5fe9562b8590aadd200549f23f816cf2` |
| 40-query probe list | `f4f0378a43d10e82545e17569af01730c433755f0e14a68f9f4d852d5932519a` |
| Source registry | `894457023bb4c31d31e020f1b3a2f1c02bf8ebee433cdeff97574cb858e37a52` |
| Expanded 3,566-passage corpus | `1954d485366b3015972b202ce9e4e3422727fc5d80e3709cf27e4e10618a3f3a` |

These fingerprints are for the supplied evaluation artifacts; no claim is made here that the full SOL repository was independently rehashed. Original S0, P1A, DAPT, 3,466-passage S1 corpus/index, approved 181 qrels and their historical three-arm evaluation are out of scope and have not been modified.

## 1. Deterministic scope smoke tests

| Test | Result | Interpretation |
|---|---:|---|
| Declared scope outcomes matched | **40/40** | The parser and source-selection behavior match the development-authored expected outcomes. |
| Legacy top-four identity on eligible unscoped/ambiguous questions | **15/15** | No top-four change for these checked questions. |
| Explicitly named single-work questions: all four from that work | **10/10** | Positive source compliance, not proof of answer relevance. |
| Comparisons: both requested works present in top four | **10/10** | Source representation succeeds. |
| Legacy comparison queries with both works present | **3/10** | Source-aware mode resolves source exclusion in this probe. |

The tests are **development probes**, not independent held-out evidence. Candidate-pool recall and response faithfulness are not assessed by these smoke tests.

## 2. Preliminary philosophical relevance review

**Rubric.** Grade 2: passage directly addresses the requested philosophical proposition *within its own work* (for comparative queries, one side of the requested comparison). Grade 1: related, informative but insufficient to answer that proposition. Grade 0: unrelated, overly generic, or insufficient for the proposition. Unassessable: passage grade intentionally blank with a `CONTEXT_REQUIRED_NOT_SCORED` status because the question requires a prior utterance, omitted inference, or missing referent. Every row has a reason; exact canonical passage text and the original query/ID/rank are preserved.

- **128/160** passages received provisional grades, covering **32/40** questions.
- **32 passages across 8 queries** remain unscored, rather than assuming what pronouns/previous arguments refer to.
- Of the 128 scored: **41 Grade 2**, **44 Grade 1**, **43 Grade 0**.
- **85/128** (66.4%) are Grade 1 or 2; only **41/128** (32.0%) are Grade 2.
- **12/32** assessable questions have a Grade 2 first-ranked passage.

| Query category | Scored questions | Grade 2 | Grade 1 | Grade 0 | Grade ≥1 among new top four | Queries with no Grade 2 |
|---|---:|---:|---:|---:|---:|---:|
| Explicit single work | 10 | 14 | 22 | 4 | 90.0% | 0 |
| Two-work comparison | 10 | 15 | 10 | 15 | 62.5% | 1 |
| Unscoped philosophy | 10 | 12 | 7 | 21 | 47.5% | 4 |
| Ambiguous/follow-up (assessable subset) | 2 | 0 | 5 | 3 | 62.5% | 2 |

**Do not interpret this as recall or a validated benchmark.** The denominator here is only retrieved passages from the new system. We have not judged all relevant documents in each source or the original system's distinct outputs. We have **not** computed defensible Recall@20, Recall@4, or a comparable baseline/new nDCG@4 difference. A local top-four-only nDCG calculation is stored in the JSON diagnostics but is not suitable for comparison with the earlier approved 10-query benchmark.

### Cross-work representation versus evidence quality

- Source-aware retrieval supplies the requested two works on all **10/10** comparison questions, versus **3/10** for the global legacy BM25 outputs.
- But only **3/10** comparisons have at least one provisionally **Grade 2** passage from **each** requested work (`q11, q17, q18`).
- On q19 (Socrates' use of analogies in *Euthyphro* and *Crito*), all four results were provisionally Grade 0. This is a candidate-quality failure despite correct source identities.
- On q13 and q20, the *Meno* side is provisionally unrelated to the requested topic; no full comparison can be justified from these top-four passages.

### General philosophical questions

- q21 (what makes someone genuinely wise?) and q28 (how to examine claims of expertise?) return four passages judged Grade 0; they are strong examples of topical/lexical matching without substantive support.
- q26 (retaliation against injustice) misses the direct *Crito* discussion despite that source being available; source routing cannot help an unscoped question unless its evidence discovery improves.
- q22 (fearlessness versus courage), q23 (teaching virtue), q25 (belief versus knowledge), and q29 (temperance as self-knowledge) have useful direct evidence without requiring a named-work constraint.

### Speaker and conversation-context risk

Many *Apology* passages retain `UNVERIFIED_OR_MULTIPLE` speaker metadata. High philosophical relevance does **not** license filling that field with `SOCRATES` automatically. In addition, q31, q32, q33, q34, q36, q38, q39, and q40 require missing antecedent or argument context. The harness verified source-context inheritance where specified, but **not** whether those context-dependent passages answer the intended previous claim.

## 3. Internal runtime measurements

| Query category | Questions | Legacy mean BM25 (ms) | Source-aware mean BM25 (ms) |
|---|---:|---:|---:|
| explicit_single | 10 | 2.908 | 1.067 |
| comparison | 10 | 2.353 | 1.341 |
| unscoped | 10 | 1.648 | 1.644 |
| ambiguous_followup | 10 | 1.672 | 1.649 |

Both configurations were evaluated against the same 3,566-passage corpus in this probe. These are **reported internal BM25 timings**, not whole-application latency or controlled repeated-run hardware benchmarks; treat small differences with caution. The mean across all forty is 2.145 ms (legacy) versus 1.425 ms (source-aware). This does not account for Qwen generation, optional neighbor loading or postprocessing in a full session.

## 4. Question-level audit register

A four-character grade string follows rank order (rank 1 → rank 4). `CCTX` indicates intentionally unscored context-dependent queries, not four irrelevant passages.

| ID | Query (abridged) | Grades | Review outcome |
|---|---|---|---|
| q01 | In Apology, why does Socrates distinguish genuine wisdom from rep… | `2221` | At least one directly relevant passage |
| q02 | What is Socrates arguing in Crito about whether one should return… | `2211` | At least one directly relevant passage |
| q03 | In Laches, how does Nicias define courage? | `0211` | Mixed: direct evidence and unrelated passages |
| q04 | In Euthyphro, why does Socrates demand a definition of piety? | `1120` | Mixed: direct evidence and unrelated passages |
| q05 | In Gorgias, how does Socrates distinguish rhetoric from genuine k… | `2110` | Mixed: direct evidence and unrelated passages |
| q06 | Within Meno, how is the question whether virtue can be taught int… | `1112` | At least one directly relevant passage |
| q07 | In Charmides, what account of temperance is challenged? | `1121` | At least one directly relevant passage |
| q08 | In Protagoras, what is argued about the unity of the virtues? | `1201` | Mixed: direct evidence and unrelated passages |
| q09 | In Lysis, how does Socrates investigate friendship? | `1121` | At least one directly relevant passage |
| q10 | According to the dialogue Crito, what grounds Socrates' refusal t… | `1122` | At least one directly relevant passage |
| q11 | Compare Apology and Crito on the authority of public opinion. | `2022` | Mixed: direct evidence and unrelated passages |
| q12 | How does Laches differ from Protagoras in their discussion of cou… | `1020` | Mixed: direct evidence and unrelated passages |
| q13 | Contrast Meno and Gorgias on the relationship between knowledge a… | `2020` | Mixed: direct evidence and unrelated passages |
| q14 | Compare Euthyphro with Apology on claims about religious knowledge. | `1211` | At least one directly relevant passage |
| q15 | In Apology and Meno, what limits on Socratic knowledge are stated? | `2011` | Mixed: direct evidence and unrelated passages |
| q16 | Compare Crito and Gorgias on whether it is right to do wrong in r… | `2111` | At least one directly relevant passage |
| q17 | What differences appear between Lysis and Charmides in Socratic i… | `0220` | Mixed: direct evidence and unrelated passages |
| q18 | Compare Protagoras with Laches on the relationship of courage and… | `2122` | At least one directly relevant passage |
| q19 | In Euthyphro and Crito, how does Socrates use an argument by anal… | `0000` | No direct support in selected top four |
| q20 | What similarities and differences exist between Gorgias and Meno … | `0020` | Mixed: direct evidence and unrelated passages |
| q21 | What makes someone genuinely wise? | `0000` | No direct support in selected top four |
| q22 | Is courage merely fearlessness? | `2110` | Mixed: direct evidence and unrelated passages |
| q23 | Can virtue be taught? | `2221` | At least one directly relevant passage |
| q24 | Does popular approval determine justice? | `2000` | Mixed: direct evidence and unrelated passages |
| q25 | What distinguishes belief from knowledge? | `1022` | Mixed: direct evidence and unrelated passages |
| q26 | Is retaliating against injustice ever justified? | `0100` | No direct support in selected top four |
| q27 | Why might a definition need to identify something common to examp… | `0020` | Mixed: direct evidence and unrelated passages |
| q28 | How should a philosopher examine claims of expertise? | `0000` | No direct support in selected top four |
| q29 | Is temperance best understood as self-knowledge? | `2222` | At least one directly relevant passage |
| q30 | What is the difference between persuasion and proof? | `0101` | No direct support in selected top four |
| q31 | Does Socrates agree with Crito? | `CCTX` | Missing conversational/argument context |
| q32 | Why does he say that? | `CCTX` | Missing conversational/argument context |
| q33 | What does this imply? | `CCTX` | Missing conversational/argument context |
| q34 | Does the name Crito refer to a dialogue or a person here? | `CCTX` | Missing conversational/argument context |
| q35 | What does Nicias think of courage? | `1110` | No direct support in selected top four |
| q36 | Is that inference justified? | `CCTX` | Missing conversational/argument context |
| q37 | Does Plato always criticize the majority? | `1100` | No direct support in selected top four |
| q38 | What about his next objection? | `CCTX` | Missing conversational/argument context |
| q39 | How does he respond elsewhere? | `CCTX` | Missing conversational/argument context |
| q40 | Does the argument become stronger with another example? | `CCTX` | Missing conversational/argument context |

## 5. Reproducibility and acceptance gates

**No architecture changes now.** Preserve the existing Phase 1 source-aware implementation and both indexed corpus versions. Do not change tokenizer, BM25 formula, source registry, candidate-pool size, cross-work allocation, or MiniLM while this review is being adjudicated.

1. **Human adjudication:** Independently review the 128 AI-proposed grades against the complete canonical passages; resolve uncertainties and record corrections. The CSV deliberately labels them as provisional.
2. **Context supplementation:** Supply the actual prior user turns or anchor claims for eight context-dependent questions, then grade their 32 passages; do not assume the source-inheritance tag supplies philosophical context.
3. **Fair before/after comparison:** Export the **legacy top-four canonical texts** for exactly these 40 questions from the same versioned 3,566-passage index; grade them blind to variant, alongside any new-only passages. Then calculate a comparative grade-based P@4 and nDCG@4. An exhaustive pooled recall requires judgment of additional top-20 candidates and any known relevant passages; do not manufacture recall denominators.
4. **End-to-end citation test:** Only after relevance acceptance, run the planned two-turn actual Qwen session, verify hashes, excerpts, speakers, and source identity, and manually judge whether citations support each generated claim.
5. **Freeze versus Phase 2:** Freeze Phase 1 only with stated supported scope and limitations if the reviewed accuracy is acceptable. Consider Phase 2 **only if** failures on unscoped conceptual discovery and/or within-source ranking persist under adjudication and materially affect answers.

**Current gate:** `SCOPE_FUNCTIONALITY_PASS / RELEVANCE_PRELIMINARY_REVIEW / PHASE2_DEFERRED / S1_FREEZE_PENDING`.

## Source artifact references

- `probe_40_scope_v0_1.json` — deterministic source interpretation and legacy-parity report.
- `probe_40_top4_UNGRADED_review_v0_1.csv` — untouched original source-exact retrieval review sheet.
- `probe_40_top4_AI_assisted_preliminary_review_v0_1.csv` — individual grades/notes and context reasons; human approval needed.
- `phase1_preliminary_evaluation_metrics_v0_1.json` — category metrics, fingerprints, and computation limitations.
