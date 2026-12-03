# S1 v0.3 Final-Gate Failure — Evidence-Based Diagnosis

**Source:** Uploaded `s1_v03_failure_diagnostic_evidence.zip`, including original two-turn JSONL trace, audit JSON, review CSV, exact v0.3 runtime, v0.3 quality guard, v0.2 quotation retry, and v0.3 audit code. **No retrieval was rerun.**

## Observed outcome

- Two genuine Qwen turns ran; each used source-aware BM25 with 20 candidates and four selected passages. Eight retrieved-passage source and metadata checks succeeded.
- Six generations were retained (three per turn): original non-exact quotation rejection, exact-citation quote retry with detected quality risks, and bounded quality retry.
- Both final answers were rejected and the strict audit status is `BLOCKED`. The model had not reached its 384-token limit in either final attempt.
- The source records, existing result files and v0.3 code are **unchanged** by this diagnosis or patch.

## Failure-by-attempt

| Turn | Attempt 1 | Attempt 2 | Attempt 3 |
|---|---|---|---|
| *Apology* | Non-exact quotation; 330 tokens | Citation accepted; overlength and overclaiming flags; 254 tokens | Citation accepted; unsupported universal-language flag; 139 tokens |
| *Apology* + *Crito* | Non-exact quotation; 360 tokens | Citation accepted; overlength and interrogative-as-endorsement flags; 348 tokens | Non-exact quotation due to quoted user wording; 132 tokens; contains an assertion of an interrogative source |

## Proven code defects

1. **Provenance hash comparison:** v0.3 `checked_context()` places the hash of the running v0.3 script in the `source_aware_chat_cli_sha256` header field (at `s1_source_aware_chat_v0_3.py` line 77). The v0.3 auditor (line 128) incorrectly compares that header value to the hash of the **v0.2** runtime. This mismatch is a validator expectation defect, not evidence that frozen sources drifted. The new version checks the exact running new file and independently pins the preserved v0.3 runtime.
2. **Final citation disclosure mismatch:** runtime v0.3 sets turn-level `verified_citation_indices` to `[]` unless the final answer was fully accepted (`s1_source_aware_chat_v0_3.py` line 348). The v0.3 auditor line 95 compares that empty public list to the citation-only verified IDs from the rejected last attempt. New accounting compares against the attempt's IDs only if that attempt was fully accepted. Attempts retain their internal IDs for forensics.

## Substantive remaining defects

- Turn 1 final attempt uses an unsupported universal formulation about *all men*, which the v0.3 risk screen correctly detects. The issue is neither the BM25 ranking nor the audit hash mismatch.
- Turn 2 final attempt uses a quotation of the user's terminology without a literal quotation in source evidence; the unchanged validator rejects it. It also turns an interrogative utterance in *Crito* into an asserted Socratic position.
- The third-attempt refinement in v0.3.1 is **prompt-only within the already authorized bounded quality retry**; it disallows quotation marks anywhere, includes user phrasing, and emphasizes source speech acts and narrow quantification. It may still fail. It does not assert semantic correctness or change underlying ranking.

## Result and boundaries

**Do not freeze S1 based on v0.3.** The v0.3.1 patch corrects audit integrity expectations and strengthens one retry instruction. It preserves v0.3 as the failed regression baseline, the v0.3 risk screen, v0.2 citation validator and Qwen configuration. The final decision still requires one successful live transcript and an independent, claim-level human review. Even a `PASS_MECHANICAL_HUMAN_REVIEW_PENDING` is not semantic certification.
