# P1A held-out v1.0: label provenance

Recorded 2026-12-10 from the project author's statement in the working session.

## Annotators (PLAN_v1_0.md section 5)

| Form | Initials | Who | Plato experience |
|---|---|---|---|
| A | LM | A friend of the author; MBA student | None |
| B | SP | Sarthak Pandey, the project author (reported as required by section 5.1) | None |

- Both labelled the 8 practice items (anchor set) alone, then compared answers, before the held-out items (section 5.3).
- No AI tools were used by either annotator (section 5.4).
- Each used their own Google Form with its own seeded item order (A and B file orders were checked against the A and B sheets).
- Submitted 2026-12-10: B at 3:14 PM MST, A at 5:48 PM MST.

## Files

| File | What |
|---|---|
| `annotator_A.csv`, `annotator_B.csv` | Google Forms response exports, pre-adjudication, read-only (checksums in `SHA256SUMS_pre_adjudication.txt`) |
| `../agreement/agreement_20261211T005629Z.json` | Section 7A human agreement, before adjudication |
| `gold_adjudicated.csv` | Adjudicated gold (section 5.6), read-only |

## Adjudication (section 5.6)

- Done jointly by LM and SP on the 42 disagreements, using `../agreement/adjudication_sheet_with_text.csv` (theme, definition and passage only; no stratum or model output).
- Edited in Apple Numbers and exported to CSV on 2026-12-10.
- Checked before freezing: 144 items, same keys as the agreement sheet, `label_A`/`label_B` and the 102 agreed rows unchanged, every `final_label` one of the six labels.
- Outcome of the 42: 24 took A's label, 16 took B's label, 2 took a third label. No item was marked UNRESOLVED.
- Gold counts: NO_SUPPORT 82, RELATED_ONLY 28, DIRECT_SUPPORT 18, QUALIFIED_SUPPORT 8, CONTEXT_REQUIRED 7, CHALLENGES 1.
- The gold was frozen before any model was run on the held-out items (section 5.7).
