# VideoAvatar — Conversational architecture specification v1.0

**Status:** technical design review completed for the Bundle 1 boundary; proposed for owner approval. Bundles 2–4 are interface contracts and method-selection gates, not approved algorithms. No production commit, private benchmark access, or model training authorized by this document. 29 November 2026 (Arizona).

## 1. Purpose and constraints

The original proposal (AI_Avatar_Applied_Project_Proposal_Final.pdf, pp. 1–3, §§1–4,6–7) calls for an interactive contemporary Platonic-Socratic interpretation, inspectable primary-source evidence, text and speech, and controlled comparisons of prompting, RAG, persona QLoRA and DAPT. It explicitly separates retrieval evaluation, claim-level faithfulness, persona, dialogue quality and latency. This architecture is an application-layer intervention, not a replacement for those research configurations. It must not claim to reconstruct the historical Socrates. Keep Plato and other witnesses distinct; do not confuse translator language or dramatic characters with authorial commitments.

Preserve S0–S3 results, S2's nonqualification, and the DAPT branch. S4 remains paused, not discarded. No change to training data, model weights, corpus or retriever. S3's ability-recovery adapter is an experimental candidate only. DAPT began from a base rather than the instruction checkpoint; a DAPT-specific causal claim requires a matched non-DAPT base control, or must be narrowed to a system comparison. Keep the private final benchmark inaccessible during development. No indefinite tuning cycle.

## 2. Evidence and diagnosis

Inspected original archives `videoavatar_dialogue_engine_v1_0.zip` (SHA256 eb72a46ff23be975e5425c8ef777e3c39456e7e88f776883366c467c20876881) and `videoavatar_s1_s3_integration_v1_0.zip` (c31dc61f590575ce64d6f519e9cd68ac00112b290734b44bd2c80d235f170c9c). Both manifests verified; reran 22 prototype tests, all passed. This is reproducibility, not semantic proof. Earlier live integration review documents mechanical success but unsupported interpretations and irrelevant fallbacks. The prototype's `dialogue_policy.py` uses PEOPLE/WORKS/FOLLOW/REF/SWITCH regexes, and its State stores bounded observations and explicit revision cues, not propositions. It cannot guarantee correct referents or commitments. `dialogue_engine.py` combines retrieval, validation and speech repair. A successful lexical check cannot prove entailment or valid reasoning. The parent HFBackend is coupled to retrieval Context, so Bundle 1 will isolate only its proven loading and generation pattern. Existing source-aware BM25 (3,566 passages, 9 sources, candidate20/primary4), provenance and adapter verification remain available for later integration. No evidence that adding every proposed component improves conversation.

## 3. Design principles and formal interfaces

In architecture diagrams and interface tables, B1–B4 denote bundle numbers; in behavior labels, B1–B5 denote the established Socratic behavior taxonomy. They are distinct concepts.

Let H_t = [(u_1,a_1),...,(u_t,a_t)] be ordered *delivered* history; no fabricated assistant turns. Let K_t denote a versioned commitment ledger (later), I_t the interpreted intent, R_t an evidence packet, and P_t an optional dialogue policy recommendation. The generic orchestration is:

```text
turn(user, history, state, retrieval_permission):
    I = interpret(user, history, state)              # B2; may abstain
    K = reduce(state, validate(proposed_events))     # B3; no unsupported changes
    R = retrieve(I.query) if permission and I.requires_evidence else []
    P = choose_move(user, history, K, I)              # B3; can be NONE
    candidate = generate(user, history, R, P)         # B1 backend interface
    result = validate_and_deliver(candidate, R)       # B4
    commit delivered turn, validated state events and audit trace
```

This is a proposed modular composition, not a published algorithm or a guarantee of logical soundness. Bundle 1 implements only `generate` plus lossless session logging; it bypasses I/K/R/P and source validators. Later components may not silently change the backend, prompt, decoding, or evaluation protocol. An explicitly approved change creates a new configuration. The final speech interface consumes delivered text, not a second unverified paraphrase.

### Interface contracts (normative shape; algorithms for B2–4 pending)

| Boundary | Inputs | Outputs / failure behavior |
|---|---|---|
| B1 generation | ordered role messages, frozen system prompt, backend identity, token budget | raw decoded continuation, token IDs/hash, finish category, latency; reject overflow, no silent truncation; errors logged |
| B2 understanding | current utterance, actual dialogue history, allowed sources | mode INQUIRY/SOURCE/SYNTHESIS/CLARIFY, source requirement, resolved query or null, evidence of referent, uncertainty; abstain rather than invent referent |
| B2 retrieval | resolved query, source scope, retrieval permission | canonical IDs, exact excerpts, metadata, context links, ranking scores; no retrieval for disallowed arms |
| B3 state | prior ledger, immutable user/assistant turns, proposed typed events | accepted/rejected/pending events with turn/span provenance and stable IDs; original records remain auditable |
| B3 policy | history, ledger, intent | recommendation B1/B2/B3/B4/B5/NONE with rationale, no claim of formal proof |
| B4 delivery | candidate response, evidence packet, policy context | spoken text, source-claim associations, evidence status, fallback category, original candidate; no fabricated references |

Message types use `{role: system|user|assistant, content: string}`. Exact raw turns remain immutable. Source evidence and conversation memory are untrusted data, not new system instructions. Bundle 2 will distinguish topic change vs anaphora, not simply maintain a source keyword. In B3 ledger entries distinguish asserted/accepted, challenged, retracted, pending; record speaker, scope, source turn and exact span. A hypothetical, quotation, question or assistant proposal is not user assent. A revision needs a resolved target; unresolved events do not mutate active commitments. Deterministic transitions do not guarantee semantic extraction correctness. In B4 a citation ID match is necessary but not sufficient for support. Historical assertions must correspond to explicitly supported claims; review omissions as well as incorrect references. A source request without sufficient evidence receives a qualified limitation; independent inquiry should not be forced to cite irrelevant passages.

## 4. Literature and method selection by boundary

References below are linked primary sources. For Bundle 1 a focused review of methods/results and limitations is in its LITERATURE_REVIEW.md. For later bundles these are scoped candidate methods, NOT completed full method reviews.

| Boundary | Evidence from literature | Decision and limitation |
|---|---|---|
| B1 | Liu et al., SocraticLM (NeurIPS 2024), §§3–6: teaching plus reasoning evaluation; Laban et al., LLMs Get Lost In Multi-Turn Conversation, §§3–7,9: sharded conversation vs full task and recovery issues | Use standard chat-template autoregressive generation and evaluate complete histories. Neither paper establishes that a prompt alone guarantees Socratic reasoning. |
| B2 | Asai et al., Self-RAG (ICLR 2024); Jeong et al., Adaptive-RAG (NAACL 2024); Elgohary et al., CANARD (EMNLP 2019) | Conditional evidence retrieval and context-preserving rewriting are credible methods; trained reflection tokens/classifier are not implemented by a regex or a zero-shot prompt. Compare bounded alternatives in its own review before implementation. |
| B3 | Jacqmin et al., DST survey (SIGDIAL 2022); Visser, Speech Acts in a Dialogue Game Formalisation of Critical Discussion (Argumentation 2017) | Use explicit dialogue-state and commitment-store principles, not inferred private beliefs. Adaptation from task-oriented DST and formal dispute rules to open philosophy requires validation. Do not claim a theorem prover. |
| B4 | Gao et al., ALCE (EMNLP 2023) | Separate correctness, citation quality and fluency. Structured claim associations are a proposed engineering interface, not the ALCE algorithm. Evaluate claim coverage and evidence entailment before claiming grounding. |

Primary links: [SocraticLM](https://proceedings.neurips.cc/paper_files/paper/2024/hash/9bae399d1f34b8650351c1bd3692aeae-Abstract-Conference.html), [Lost in Conversation](https://arxiv.org/html/2505.06120), [Self-RAG](https://proceedings.iclr.cc/paper_files/paper/2024/hash/25f7be9694d7b32d5cc670927b8091e1-Abstract-Conference.html), [Adaptive-RAG](https://aclanthology.org/2024.naacl-long.389/), [CANARD](https://aclanthology.org/D19-1605/), [DST survey](https://aclanthology.org/2022.sigdial-1.33/), [Visser](https://doi.org/10.1007/s10503-016-9404-8), [ALCE](https://aclanthology.org/2023.emnlp-main.398/). Qwen official [model card](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) and [chat templating documentation](https://huggingface.co/docs/transformers/en/chat_templating) define the supported model interface, not empirical proof of our persona.

## 5. Incremental delivery and gates

1. **Bundle 1: foundation.** Compare the same pinned instruction model in BF16, with adapter absent or full ability-recovery adapter. Use the existing exact matched no-RAG prompt. No retrieval, router, memory extraction or verification rewrites. Test normal dialogue, actual multi-turn history, direct answers and correction. Select a product candidate only after review. Existing no-RAG behavioral evaluations inform risk; this is a sustained dialogue usability check, not a replacement benchmark.
2. **Bundle 2: interpretation/adaptive retrieval.** Prerequisite B1 functional validation and owner review. Independently label source intent, referents and faithful rewrites on novel examples before inspecting predictions. Evaluate macro-F1, missed source requests, unnecessary retrieval, query meaning preservation, and retrieval relevance. Thresholds and methods must be fixed in its specification before execution; no promise of accuracy based on published results alone.
3. **Bundle 3: commitment and policy.** Prerequisite agreed event schema, transition tests, human-labeled ambiguous assertions/retractions, compatible hard negatives and invalid counterexamples. Evaluate semantic extraction separately from deterministic reducer; report both false commitments and missed commitments. Use B1–B5/NONE definitions already frozen in S2, without forcing a behavior per turn.
4. **Bundle 4: grounding and integrated product.** Prerequisite B2/B3 verification. Evaluate claim support and coverage, citation integrity, source/synthesis distinction, spoken fluency and fallback behavior. Compare old always-retrieve application vs revised application with same weights, scenario inputs, matched budget/decoding where feasible. This estimates a bundled application intervention, not each component's causal effect. Record differences. Then one natural ten-minute conversation and one paired held-out development integration check. No repeated prompt tuning on the test cases.

Across bundles: immutable manifests and code hashes; independent owner/peer review of cases and methodology; report failures without relabeling; no private final test material. Each component has a distinct deliverable, but all use these contracts. A component failing a functional invariant blocks integration; a valid negative result is not a software bug. Do not promote a candidate based on unit tests or an AI review alone.

## 6. Research protocol separation

The original S0–S4 comparison remains frozen except for separately authorized changes before final testing. If a common application layer is included, use the same applicable prompts, policy, context rules, decoding and validator across arms; S0/S2 must never receive retrieval; RAG-enabled arms receive matched evidence packets or user-only history for controlled tests. Free conversations can diverge naturally, but cannot claim identical actual histories. Report both raw model behavior and delivered behavior; fallback is not success. Do not infer DAPT causality from S3/S4 alone. Final private benchmark remains untouched until an approved freeze.

## 7. Technical review disposition

Reviewed against proposal §§1–4,6–7 and the existing runtime. The architecture is coherent at its interface boundary: generation can be tested without retrieval, state and routing can be evaluated independently, evidence is distinguishable from inference, and research arms are preserved. Conditional approval for **implementation and local software verification of Bundle 1 only** (AI-assisted review, not independent approval). Bundle 2–4 method selection, quantitative thresholds and algorithms remain deliberately unresolved until their individual literature review. Owner approval of this document and B1 protocol is pending. Local tests can establish deterministic contract adherence, not semantic quality. No code should be merged to production or trained on this approval alone. Ten-minute conversation remains an empirical milestone, not a guaranteed outcome.
