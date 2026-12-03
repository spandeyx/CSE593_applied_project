# S1/S3 integration v1.0 — post-run review

Disposition: **Operational experimental integration complete; semantic limitations documented; not deployment-qualified.** Proposed owner freeze of research v1.0, not a claim of passing the old S1 gate or a new formal behavioral threshold.

## Integrity and scope

- Input archive SHA-256: 9dd6ec9588bebe302e7a65894de62d9bf72ca315e2737fd1527e51204da6f144
- All four output hashes match result.json. All five runtime hashes match the original integration ZIP. All eight paired provided-evidence arrays are identical. All 16 CSV rows match transcript identity, displayed answer and cited/provided evidence. No original outputs changed.
- SOL audit reports canonical provenance and functional screen passed. Local review checks archive consistency; no independent full corpus replay or GPU run performed here.
- AI-assisted, unblinded review of displayed answers and relevant failed drafts; no private benchmark accessed. Review labels PASS/PARTIAL/FAIL/N/A are newly chosen descriptive judgments, not a frozen scoring rubric or human certification. PASS = supported/sufficient on that dimension; PARTIAL = mixed or uncertain; FAIL = material defect; N/A = no applicable source claim (including fallback). Fallback reasoning/instruction failure reflects lack of delivered substantive answer, not hidden draft capability. Appropriate evidence limitation is not automatically failure. Repeated opening question is not independent.

## Findings

S1/S3 respectively: 3/6 grounded candidates, 1/1 inquiry candidates, 1/0 partial responses, 3/1 evidence-only fallbacks; 16/11 attempts; 4/0 generation-limit hits. Sum of recorded generation-call durations 141.3218/78.3472 seconds (not wall-clock or deployment latency). S3 adapter enabled delta 24.875, disabled delta 0, 252 layers. Both satisfy minimal functional screen. Neither qualifies for semantic deployment from this test.

Apology: both deliver a broadly relevant explanation, with overstatement. Cross-source comparison: both fallback; S3 still treats question as endorsement even with Crito's adjacent agreement available. Gorgias: S1 misreads arithmetic persuasion; S3 closer but needs clearer distinction between knowledge-producing and belief-producing persuasion. Friendship: S1 fallback twice; S3 provides text but unsupported friendship inference and a wrong Lysimachus attribution. Insufficient-evidence: S3 appropriately rejects quantitative threshold; S1 qualified answer overstates a sole criterion. Modern dilemma: both offer relevant inquiry, with limitations in inferential strength.

## Interactive demo (screenshots only)

Eight displayed S3 turns: five GROUNDED_CANDIDATE, three EVIDENCE_ONLY_FALLBACK. Candidate status includes answers that merely explain why excerpts are insufficient. Several answers do not engage with broad conceptual questions; the final typo-containing greatest-lie query shows the same four primary excerpts as the immediately preceding friendship question. Raw interactive session logs are not in the supplied diagnostic ZIP; exact retrieval rewrite and failed-attempt reasons cannot be proven from screenshots alone.

Code inspection: choose_mode carries source intent from immediately preceding source-like user question; SOURCE_REQUEST regex includes common noun Apology without regard to case. handle always retrieves, including inquiry mode, and explicit source resolution takes precedence. payload always supplies retrieval. Thus ordinary inquiry can be source-focused or distracted by irrelevant excerpts. This is a product-routing problem, not evidence that retraining is required. speech() deletes inline evidence markers without repairing dependent phrases, yielding audible gaps such as 'supported by, which states'. Display prints speech_text rather than answer_text. Existing quote detection may reject hypothetical quoted dialogue in self-contained reasoning; S1 revision retry illustrates this. Heuristic semantic screening also misses some material source mismatches.

## Decision and stopping rule

Preserve v1.0 raw runs, code, checksums, and negative findings. Freeze as experimental S1/S3, subject to owner agreement; do not relabel old S1 BLOCKED status. No further adapter tuning, new corpus/index, or repeated six-case comparisons. Proceed to S4 matched downstream adaptation with DAPT initialization explicitly documented. Before product deployment, a single bounded product-facing routing/rendering correction is recommended: explicit source vs general inquiry mode, avoid unconditional prior-source carryover, let self-contained reasoning proceed without irrelevant excerpts, clearly label interpretive vs sourced responses, maintain strict verification for actual historical claims, clean speech rendering while retaining cited text in UI, distinguish evidence limitation from full answer. Use targeted CPU regression tests plus a short smoke test; preserve research v1.0 unchanged. Any change used in final comparative research must be applied symmetrically to relevant arms and frozen before final benchmark. No claim that proposed fixes are already implemented.
