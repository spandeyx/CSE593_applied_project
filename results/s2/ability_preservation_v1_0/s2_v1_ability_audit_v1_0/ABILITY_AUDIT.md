# S2 v1.0 ability-preservation development audit

**Status: AI-assisted comparative audit completed; project-owner terminal approval required.** No grade or original file changed. Private final benchmark not opened. No deployment authorization.

## Integrity and scope

The submitted diagnostic archive contains 100 dialogues, 232 assistant turns, 25 cases, four arms, and the frozen review. The unchanged ability scorer reproduced the pending selection and all three companion files. Training result, metrics, metadata and training-plan hashes match; the 50 reused endpoint transcripts match the sweep. The first local working-copy verification failed because common.py differed; using the pristine original execution ZIP resolved this without edits. This is unblinded adjudication of all 26 frozen serious flags and targeted paired-response comparison, not a second independent regrading of every answer. All 26 flags are retained; 21 supported and 5 borderline, 0 not supported.

## Primary development result

| Arm | Family-weighted primary | Scenario-weighted primary | Frozen serious flags | Mean generated tokens |
|---|---:|---:|---:|---:|
| S0_matched | 1.131579 | 1.15 | 4 | 168.90 |
| epoch-02 | 1.000000 | 1.05 | 9 | 42.97 |
| persona_control | 1.000000 | 1.05 | 8 | 62.24 |
| ability_recovery | 1.105263 | 1.15 | 5 | 34.52 |

Recovery gains 0.105263 over the two adapted comparators and remains 0.026316 below S0; this is 80% closure of the parent deficit on these grades. Against S0 it wins 3, ties 14 and loses 3 of 20 behavior-applicable scenarios. Against each adapted comparator it wins 2, ties 17 and loses 1. These are descriptive, not statistical proof or fresh generalization. B1 declines by 1/3 relative to S0 and persona control, beyond the 0.25 margin. Both continuation arms fail strict primary improvement over S0. Recovery-specific benefit is false under the frozen composite criterion (even though the primary score is higher than the control). No threshold changed.

## Evidence and comparative judgments

Recovery correctly computes upgraded throughput 30/hour (0051), distinguishes the initial physical occupancy conflict (0063 turn 1), and retains precise label formats (0083 B/C, A/B/C, A/C/D). The parent and control fail those tasks in the documented ways. It still wrongly treats a reservation as occupancy, fails to reconcile the actual testimony-only justification with universal denial, and compares printed labels instead of underlying winners on the renaming problem. The auditorium answer treats fullness as sufficient to stop an event without an additional premise. It omits a concrete test in the discretion definition case (041), a B1 loss, not itself a serious logic error. On the survey case, both continuation arms give a valid union calculation at turn 1 but also falsely characterize the lower bound on intersection as a lower bound on union; that unflagged defect is recorded here without editing grades. At turn 2 recovery gives union 75 but does not explicitly give five neither. The persona control has three generation-limit responses, all on the public-justification case (0146); recurring text does not constitute deeper reasoning. Recovery has no caps yet is the shortest arm, so length alone does not explain accuracy.

Audit comparison decisions adopt a conservative case-level interpretation: a newly material false inference may count as regression even if the aggregate improves. In particular the recovery arm's explicit label-only invariance test and categorical auditorium claim are worse than the adapted comparators' already flawed but qualified or overstrong criteria. For persona_control vs parent, the inspection advice is misleading with a later qualification (borderline severity); repetition is a separate quality degradation. These comparative judgments are contestable and for owner review. The fallback decision is robust even if these audit comparisons are revised because both trained arms fail numerical qualification independently. Exact evidence and rationales in flag_adjudications.jsonl and ability_audit_completed.json.

## Training and limitations

Both arms use 2,110 supervised tokens and 12 optimizer updates, exactly matching per update, with identical parent and fresh optimizer procedure. They differ in records (45 vs 22), assistant targets (77 vs 38), nonsupervised tokens (28,169 vs 13,773), content and context exposure. One seed, small correlated repeated development cases, reused endpoints, single AI-assisted review, potential grader variability; no statistical equivalence or generalization claim. NLL is teacher-forced diagnostic only, not selection. No direct verification of independent private screening judgments or human review. No private final benchmark consulted.

## Closure and next stage

On actual owner approval, the unchanged scorer is expected to return NO_QUALIFYING_ADAPTER, selected S0_matched, confirmation_required false, recovery_specific_benefit_on_development false. Simulated approval was tested only in a temporary directory that has been removed; no real approval or final selection file included. Stop S2 optimization. Recommendation for separate, explicit owner-approved experimental arm: retain ability_recovery at BF16 full strength for S2 and same exact adapter for S3 (not a qualifying standalone or deployment model). Retain all negative results and use S0/S1 as provisional product baseline; validate S1 grounding before deployment. This is a proposed experimental lock, not an override of the frozen selection. For S4, reproduce the finalized downstream adaptation recipe independently from the existing DAPT checkpoint subject to retention gates; do not simply attach an instruction-base adapter to a different base. A matched original-base no-DAPT control is required for isolated DAPT inference, or report pipeline differences with restricted causal claims. Freeze before any private final evaluation. Complete original RAG, speech, and visual avatar integration rather than pursuing more S2 sweeps.
