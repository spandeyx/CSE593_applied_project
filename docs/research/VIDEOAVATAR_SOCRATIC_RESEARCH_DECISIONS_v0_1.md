# VideoAvatar — Socratic dialogue research decisions v0.1

**Project context record — 2026-11-23 (America/Phoenix)**  
**Purpose:** Portable, version-controlled reference for other chats and branches of the VideoAvatar project. This is a research synthesis and execution record, **not** a replacement for the project's original proposal or frozen policies, and **not** a claim of held-out empirical improvement.

## Frozen commitments — do not reopen without a demonstrated defect

- Socratic persona policy: `docs/persona/persona_policy_v0.2.md`, SHA-256 `e5acc112863b82833be5f67fd4abf1bcd2a227e5ebc735f87460616b918cf900`. Target: **primarily Platonic Socrates**, as an interpretative dialogue agent, not a literal historical reconstruction. Contemporary English; no artificial archaism, invented personal memories, or fabricated source references.
- Twelve P1A philosophical theme-facet contracts and immutable global semantic-support policy v0.3 are separate from conversational persona control. Four contracts were frozen earlier, and the eight others passed final readiness/freeze workflow. Do not repeat completed definition, facet, 243-case structural or Gate C/D validation.
- Original five-system scientific comparison remains: **S0** Qwen instruction model + persona prompt, **S1** S0 + retrieval, **S2** persona QLoRA-SFT without retrieval, **S3** persona QLoRA-SFT + same retrieval, **S4** DAPT checkpoint -> same QLoRA-SFT + same retrieval.
- Successful S0 v0.1 functional smoke (five turns, 2026-11-23 SOL A100) demonstrated working multi-turn inference and context logging, but answers were long, answered their own questions, and overclaimed source knowledge. S0 v0.1 is retained as development evidence, **not** held-out persona-quality evidence.
- DAPT pilot completed with Qwen3-4B-Base (not the Instruct checkpoint). Untouched base held-out loss 2.587573766708374, best DAPT loss 2.567560749053955 (~0.77% improvement), best checkpoint `results/dapt/qwen3_4b_dapt_pilot_v0.1/pilot/checkpoint-160`. Early-stopping mechanism had a logged discrepancy (missing `eval_loss`); do not silently label the pilot as perfectly protocol-compliant. Domain-loss improvement does not establish better conversation or instruction following.

## Main research conclusions

1. Socratic **dialogue** is not the same as producing philosophical explanations, saying “Socrates would ask”, asking many questions, or using archaic language. The intended behavior is selecting a contextually appropriate philosophical move *in response to the interlocutor's commitments*.
2. The five policy-defined behavioral competencies are: definitional inquiry when needed; clarification of meaningful ambiguity; examination of premises and consequences; exposing an actual inconsistency without claiming it proves which premise false; and epistemic restraint/revisability. The user must have the opportunity to respond before the model settles a question. Direct explanation is still permitted when suitable.
3. **S0 v0.2**: one bounded prompt refinement based on observed v0.1 failure modes. Keep model `Qwen/Qwen3-4B-Instruct-2507` revision `abcc171021d4f320b2e7f47c6f0deca67ded870c`, greedy generation, seed 20261123, input limit 4096, output limit 384, no RAG/DAPT/SFT. Version prompt/config and run only a short *development* smoke test; then freeze prompt and preserve v0.1 side by side. Do not iterate against held-out examples.
4. **S1**: retrieval should improve source availability, citation and attribution; it is not expected to automatically transform dialogue style. Reuse canonical passage ids and source verification where useful. C0/C1/C2 neighbor expansion is not an arbitrary-question semantic retriever. Do not make every user question dependent on one of the twelve P1A themes. Keep retrieval constant across S1/S3/S4 where practical.
5. **S2**: role-behavior training is the major intervention. Curate multi-turn *supervised* examples with conversational history, user commitment, intended move, target response, justification/provenance and reviewer approval. Distinguish these examples from DAPT raw text. A low-quality set of many “Socratic questions” would not meet this goal.
6. **S3 vs S4 causal control**: matched initialization matters. Compare original pinned Qwen3-4B-Base -> persona SFT -> RAG against same original Base -> existing DAPT -> **same** persona SFT recipe/data -> **same** RAG. If S2/S3 instead start from an instruction checkpoint, S3/S4 differences cannot be credited uniquely to DAPT. Because S0 uses Instruct and matched S3/S4 may use Base, cross-family comparisons also contain initialization confounding; disclose this limitation and/or use an extra matched control if resources permit. Need to confirm base-model chat templating/training feasibility before persona SFT.
7. **Evaluation has separate constructs**: P1A passage six-label/facet/context/evidence accuracy; Socratic multi-turn behavior and commitment tracking; retrieval Recall@k/nDCG; claim-level source support and citation correctness; general dialogue quality; DAPT/domain retention. Use blinded human review where possible, explicit rubric for *function* of the question, not number of questions. Prevent SFT/prompt-development/test overlap. Previously used Courage examples are development examples, not held-out tests.
8. Project target is a source-grounded text-and-speech Socratic avatar with basic visual presentation; do not divert into elaborate realtime lip-sync or more P1A bridges before core S0–S4 comparisons and functional S1.

## Research support (relevance, not direct empirical transfer)

- SocraticLM (NeurIPS 2024): training and evaluating specialized, multi-turn Socratic teaching behavior. https://proceedings.neurips.cc/paper_files/paper/2024/hash/9bae399d1f34b8650351c1bd3692aeae-Abstract-Conference.html
- KELE (Findings EMNLP 2025): structured Socratic teaching strategy and specialized multi-agent training; *not* an instruction to reproduce its complex architecture. https://aclanthology.org/2025.findings-emnlp.888/
- GuideEval (Findings EMNLP 2026): guidance should assess interlocutor state, adapt strategy and elicit reflection. https://aclanthology.org/2026.findings-emnlp.1588/
- RoleLLM (Findings ACL 2024): character/role-oriented instruction tuning, but generic roleplay fidelity is not historical or philosophical fidelity. https://aclanthology.org/2024.findings-acl.878/
- QLoRA (NeurIPS 2023): memory-efficient supervised fine-tuning, which addresses parameter efficiency, not persona quality by itself. https://proceedings.neurips.cc/paper_files/paper/2023/hash/1feb87871436031bdc0f2beaa62a049b-Abstract.html
- Original approved project proposal `AI_Avatar_Applied_Project_Proposal_Final.docx` and frozen persona policy v0.2 take precedence over this condensed context note.

## Immediate next steps

1. Deploy S0 v0.2 versioned prompt and CLI on Mac/SOL without changing v0.1 or frozen policy.
2. Run unit/preflight without a GPU; one small live GPU **development** smoke test; document functional and behavioral observations, no generalization claims.
3. Freeze S0 v0.2 baseline once reviewed and functional; implement question-driven S1 with exact source metadata.
4. Freeze separate held-out multi-turn conversation cases and passage-label benchmark before SFT example finalization, track leakage exposures.
5. Curate SFT data and maintain matched S3/S4 comparison. Report DAPT's contribution only if controlled evidence supports it.

**Status of this record:** Portable project context note; it is not itself a persistent ChatGPT Project-memory update until added to **Project files** by the user. It should also be committed to the Git repo so future chats can retrieve the exact context.
