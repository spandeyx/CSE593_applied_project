# P1A v0.5.3 — Eight-theme facet calibration index (ANALYST PRE-REVIEW)

**Status:** No new facet contracts approved; eight owner decisions pending. All three definition replacements are separately versioned review candidates, not frozen contracts.

| # | Theme | Work | Draft facets | Proposed formula | Owner decision |
|---|---|---|---:|---|---|
| 1 | `the relationship between knowledge and belief` | Apology | 2 | `F1 AND F2` | `PENDING` |
| 2 | `the role of inquiry in moral and intellectual life` | Apology | 2 | `F1 AND F2` | `PENDING` |
| 3 | `the nature of piety and impiety` | Euthyphro | 2 | `F1 AND F2` | `PENDING` |
| 4 | `the independence of moral value from divine will` | Euthyphro | 2 | `F1 AND F2` | `PENDING` |
| 5 | `nature_of_virtue` | Laches | 2 | `F1 AND F2` | `PENDING` |
| 6 | `courage_as_multifaceted_quality` | Laches | 1 | `F1` | `PENDING` |
| 7 | `nature_of_rhetoric_as_persuasive_art` | Gorgias | 2 | `F1 AND F2` | `PENDING` |
| 8 | `knowledge_vs_belief_in_arts_and_discourse` | Gorgias | 2 | `F1 AND F2` | `PENDING` |

**Implementation notes:** Each facet draft is an independent, inspectable proposal. Do not equate a draft with the finalized v0.3 contract schema. The six-way deterministic label policy, exact-span checks, context reason codes, and `CHALLENGES` precedence must remain globally frozen. There is no passage-level classification in these files.

**One-facet question:** `courage_as_multifaceted_quality` has one proposed decisive facet because the definitional non-restriction is part of the same cross-context claim. Review whether the schema allows this structure; a second redundant facet must not be added only for uniformity.

## Human workflow

1. Read the three versioned replacement candidates: confirm exact approved replacement wording and the links to their unchanged originals.
2. Open each of the eight `facet_calibration_*_v0_1.md` worksheets and review type, each facet, formula, exclusions and hypothetical labels.
3. Record **one independent decision per theme** (accept, revise or reject), including reasons. Do not edit the signed source reviews or original v0.4/v0.5 JSONLs.
4. Only after human calibration, generate strict v0.3 contract freeze candidates and run local + SOL validation before a separate freeze signoff.
