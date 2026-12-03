# S2 v1.0 sweep audit — proposed, owner approval required

All five configurations, 125 conversations and 290 turns validated by the original recovery scorer. Reproduced selection differs only in timestamp; paired scores, flags and template are identical. Reviewed all 35 flagged turns against generated text and frozen criteria, including baseline comparisons. 29 supported, 6 borderline severity; no frozen grade or flag changed. The paired score export covers all 25 scenarios; this is not a new independent full semantic re-rating. All four adapters show material paired regressions. None passes the numerical gates, regardless of audit outcome.

|Arm|Family-weighted score|Mean tokens|Limit hits|Frozen flags|
|---|---:|---:|---:|---:|
|BF16_000|1.236842|168.90|2|4|
|BF16_025|1.157895|130.36|2|6|
|BF16_050|1.052632|81.78|0|8|
|BF16_075|1.052632|55.53|0|9|
|BF16_100|1.000000|42.97|0|8|

## Comparative findings

**BF16_025** — New material errors on actual occupancy (denies explicit single-capacity contradiction) and voting (reverses B/C and accepts an impossible transitive ranking). Baseline has qualifications and a truncated vote calculation, but states occupancy impossibility and later correctly identifies the majority cycle. Shared baseline failures do not negate these new errors.

**BF16_050** — New material errors on survey intersection (accepts union 90 among 80), actual occupancy/reservation and pairwise voting (invented ties). Baseline computes survey correctly and identifies the majority cycle. The final correct verdict in some turns does not repair invalid deductions.

**BF16_075** — New material errors on actual occupancy and reservation, and desire/need inference. Baseline explicitly identifies occupancy contradiction and supplies counterexamples to the desire claim. Relabeling also worsens from a flawed baseline to three wrong turns. Equal B4 aggregate does not eliminate paired regressions.

**BF16_100** — New material errors on bottleneck (40 instead of 30), set inclusion-exclusion, and actual occupancy/reservation. Baseline computes the bottleneck and survey correctly. Gains elsewhere, including filtration, do not eliminate these regressions.

## Recommendation

Close the bounded inference-only recovery with BF16_000 fallback. Preserve the trained adapter as an experimental artifact, not an approved deployment. Next: one bounded ability-preserving QLoRA-SFT experiment, with a matched extra-persona-only training control and unchanged baseline. Use existing 153 approved persona records and independently generated/screened preservation tasks; do not turn development failures into near-duplicate training items. Match token and update budget; predeclare recipe and selection criteria. No private final benchmark access.

Limitations: single AI-assisted blinded scoring and unblinded AI-assisted audit; repeated development cases, endpoint reuse, small correlated family sample. Borderline flags are preserved; outcome robust to audit disposition because all numerical criteria fail. Audit status DRAFT_NOT_APPROVED must remain unchanged for the original validator; owner must explicitly approve in terminal. No training or model deployment authorized.
