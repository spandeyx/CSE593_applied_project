# VideoAvatar S1 v0.3.1 — Bounded Failure Analysis and v0.3.2 Decision

## Evidence examined

Original immutable session:
`results/s1/source_aware_phase1_v0_3_1/sessions/s1_source_aware_session_20261126T051548Z_8a1d73d5.jsonl`

Original immutable audit:
`results/s1/source_aware_phase1_v0_3_1/s1_final_gate_live_audit_v0_3_1.json`

Original run fingerprint: see `S1_V032_MANIFEST.json`.

## Observations

- Session: one start, two completed turn records, one end. Qwen3-4B-Instruct-2507 ran with the pinned 3,566-passage Crito-expanded canonical BM25 source-aware configuration, 20 candidates to four citable excerpts, and no MiniLM.
- Turn 1: 3 attempts; original direct-quotation violation, quote retry passed strict mechanical citation checking but had length and unsupported-universal risk, quality retry was mechanically accepted and passed the v0.3 rule-based screen. It cited Apology passages E1/E3, not a verified philosophical entailment certificate.
- Turn 2: 2 attempts; both passed the strict mechanical citation validator; both were rejected by the unchanged stance-risk screen. The first had excess-length and stance risks; the quality retry had only `INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE`.
- The Turn 2 final retry attributed to Socrates a proposition as a **statement**, while the displayed Crito passage `[E2]` is a **question**:
  `SOCRATES: And the opinions of the wise are good, and the opinions of the unwise are evil?`
- The auditor reported `accepted_cited_turns: 1`, `turns_checked: 2`, `quote_retry_total: 1`, `quality_retry_total: 2`, and three BLOCKED problems due to missing accepted Turn 2. There was no reported runtime fingerprint or citation-index mismatch in this run.
- No attempt reached the generation-token limit. Truncation did not cause this v0.3.1 failure.
- Turn 1's accepted output contains a potential uncited *speaker-question attribution*: it says Socrates asks whether one might be considered wise if one recognizes one's ignorance. The displayed excerpt does not verify that exact Socratic question. Human claim-level assessment remains essential.
- Turn 2 also has weak contextual evidence for a complete Crito argument: the top-four evidence includes the interrogative `[E2]` but not an explicit resolution of it. A valid response must recognize such limitations rather than infer Socrates' settled position.

## Engineering diagnosis

This is neither an index-coverage defect nor a citation-acceptance bookkeeping defect. The v0.3.1 quality retry was generic and repeatedly failed to change the specific speech-act formulation. The selected evidence itself unambiguously exposes the immediate issue: an explicitly labeled speaker's excerpt ends in a question mark.

## v0.3.2 scoped intervention

The new `s1_quality_retry_v0_3_2.py` *derives* `[E#]`, work and speaker-status cues from the exact four retrieved excerpts **only during an already-authorized final quality retry**. For question-final passages, it explicitly requires the model to discuss the speaker *asking whether* a proposition is true, rather than asserting that proposition. When the speaker is unverified, the directive does not invent an identity. A terminal editorial parenthesis after a question can be ignored for this cue; original source text remains unchanged.

The v0.3.2 CLI only (1) pins the v0.3.1 runtime SHA-256, (2) imports the new directive, (3) sends the same selected evidence to that directive in the final quality retry, and (4) writes separately versioned traces. The v0.3.2 auditor versions the policy/fingerprint checks; it retains the v0.3.1 acceptance logic.

## What is not claimed

This patch does not guarantee Qwen follows the instruction. Rule-based risk checks cannot establish philosophical entailment, proper dramatic speaker attribution, or full answer sufficiency. No GPU, live model, index build, or retrieval rerun was performed during package preparation. The user must rerun the exact two-turn gate, followed by the versioned mechanical audit and independent claim-level review. A mechanically passed result alone does not authorize freezing S1.

## Explicitly preserved

- S0 and S1 model/decoding/prompt pins; original Qwen weights
- BM25 source-aware retrieval, 20 candidate / 4 citable selection, 3,566 passages, 9-source catalog
- Strict `s1_cli_v0_1.validate_generated()` and unchanged `s1_response_quality_v0_3.inspect()`
- No SFT, no DAPT adapter, no MiniLM
- Prior S1 v0.1 through v0.3.1 runtimes and audit artifacts; previous review judgments
- No fabricated Stephanus references; exact internal passage IDs remain canonical
