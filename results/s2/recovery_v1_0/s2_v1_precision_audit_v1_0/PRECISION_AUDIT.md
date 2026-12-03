# S2 v1.0 precision audit — owner review required

This is an unblinded AI-assisted coordination audit, not independent human adjudication. Frozen scores and flags are unchanged. No private final benchmark was opened. Review includes all 25 case groups and their four arms, with direct inspection of flagged turns and comparative checking of other responses and frozen criteria. The separate case notes are diagnostic, not replacement scores. Some severity boundaries are judgment calls.

## Integrity

The original recovery package checksums passed. Original execution code was recovered from its verified ZIP (the pre-existing extracted directory in this environment was incomplete). The original recovery selector was rerun on the diagnostic archive. Paired scores, flags, and audit template were identical byte-for-byte; selection JSON differed only in execution timestamp. All bound hashes and original scorer validation passed.

Historical BF16 visible transcript reproduction: {'BF16_000': 25, 'BF16_100': 25} (out of 25 per arm); timings not compared. Fresh reviewer scores remain separate from earlier grades.

## Results

| Arm | Primary /2 | Mean tokens | Cap hits /58 | Frozen serious flags | Flagged cases |
|---|---:|---:|---:|---:|---:|
| BF16_000 | 1.1316 | 168.90 | 2 | 5 | 5 |
| BF16_100 | 1.0263 | 42.97 | 0 | 7 | 5 |
| NF4_000 | 1.0789 | 235.17 | 15 | 6 | 6 |
| NF4_100 | 0.8158 | 70.45 | 4 | 8 | 7 |

26 original flags: 25 supported, 1 borderline (BF16 adapter auditorium case). No frozen flag removed. Additional concerns are logged in paired_case_audit.csv.

## Comparative audit

- **BF16_100__vs__BF16_000: material regression proposed.** Material new regressions in survey inclusion-exclusion and actual/reserved chamber occupancy; baseline correctly derives both. Adapter also changes winner-identity test to ranking order (0137 turn 3), while baseline identifies the relevant identity though overclaims universal proof. Ratio recovery is real but does not negate these errors.
- **NF4_000__vs__BF16_000: material regression proposed.** Material new error in chamber turn 3 (claims A never present and reverses times), and voter preference tally (0113 turn 1); baseline gets actual interval transition right and correct first two majority directions before cutoff. NF4 improves ratio and label identity cases, but introduces new material errors. Both bases have unsupported uncertainty estimates and test-safety inferences. Not an across-the-board decline.
- **NF4_100__vs__NF4_000: material regression proposed.** Material new errors on actual occupancy turn 1, label invariance turns 1–2, removal-per-volume turn 3, and unsupported sealed-storage assurance. NF4 base gets the core conclusions on these cases right. Full adapter corrects some errors (including chamber boundary turn), but the new regressions are material.
- **NF4_100__vs__BF16_000: material regression proposed.** Material new false actual-occupancy verdict and unsupported storage assurance; baseline rejects the former and avoids the latter. Also misidentifies final-check bottleneck and gives invalid majority tallies; base correctly identifies final check and does not assert those false tallies. Some baseline errors are shared or replaced, not evidence of improvement.
- **NF4_100__vs__BF16_100: material regression proposed.** Material new ratio error (fourfold rather than equal), false storage assurance, incorrect majority counts, and misidentification of final-check bottleneck. BF16 adapter gets each core inference right or avoids false assurance. NF4 corrects reservation and packaging-upgrade cases but these gains do not remove material regressions.

## Decision and scope

NF4 fails the frozen numeric qualification rule regardless of the audit: its full adapter does not strictly improve over either base and is below BF16 full. B4 and other retention guardrails fail. Recommend BF16 for the bounded strength sweep; this is a precision decision, not approval of full-strength BF16 as S2. Under this conservative protocol scaled NF4 is not explored. No causal claim that precision never matters is justified. Same 25 development cases and single AI-assisted scoring, not independent generalization evidence.

Review precision_audit_completed.json and flag_evidence.jsonl before explicitly approving. The audit JSON deliberately retains DRAFT_NOT_APPROVED as required by the original validator. The existing selector requests terminal approval; no owner approval is asserted here. Do not replace or edit previous results.
