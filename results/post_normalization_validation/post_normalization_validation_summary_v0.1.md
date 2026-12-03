# Post-Normalization Validation Summary v0.1

- Generated (UTC): `2026-09-20T05:50:07.860355+00:00`
- Validator version: `0.1`
- Expected sources: **13**
- PASS / WARN / FAIL: **11 / 2 / 0**
- Global manifest/inventory failures: **0**
- Validated normalized words: **209,301**
- Editorial note blocks reported: **1,035**
- Extracted note blocks automatically flagged for semantic review: **44**

## Automated validation

| Source | Work | Status | Hashes | Boundaries | Reconstruction | Word order | Notes | Flags |
|---|---|---|---|---|---|---|---:|---|
| `plato_apology_jowett_gutenberg_1656` | Apology | **PASS** | ✓ | ✓ | ✓ | ✓ | 0 | — |
| `plato_charmides_jowett_gutenberg_1580` | Charmides | **PASS** | ✓ | ✓ | ✓ | ✓ | 0 | — |
| `plato_crito_jowett_gutenberg_1657` | Crito | **PASS** | ✓ | ✓ | ✓ | ✓ | 0 | — |
| `plato_euthyphro_jowett_gutenberg_1642` | Euthyphro | **PASS** | ✓ | ✓ | ✓ | ✓ | 0 | — |
| `plato_gorgias_jowett_gutenberg_1672` | Gorgias | **PASS** | ✓ | ✓ | ✓ | ✓ | 0 | — |
| `plato_ion_jowett_gutenberg_1635` | Ion | **PASS** | ✓ | ✓ | ✓ | ✓ | 0 | — |
| `plato_laches_jowett_gutenberg_1584` | Laches | **PASS** | ✓ | ✓ | ✓ | ✓ | 0 | — |
| `plato_lysis_jowett_gutenberg_1579` | Lysis | **PASS** | ✓ | ✓ | ✓ | ✓ | 0 | — |
| `plato_meno_jowett_gutenberg_1643` | Meno | **PASS** | ✓ | ✓ | ✓ | ✓ | 0 | — |
| `plato_protagoras_jowett_gutenberg_1591` | Protagoras | **PASS** | ✓ | ✓ | ✓ | ✓ | 0 | — |
| `xenophon_apology_dakyns_gutenberg_1171` | Apology | **PASS** | ✓ | ✓ | ✓ | ✓ | 0 | — |
| `xenophon_memorabilia_dakyns_gutenberg_1177` | Memorabilia | **WARN** | ✓ | ✓ | ✓ | ✓ | 671 | 23 extracted note block(s) flagged for manual semantic review |
| `xenophon_symposium_dakyns_gutenberg_1181` | Symposium | **WARN** | ✓ | ✓ | ✓ | ✓ | 364 | 21 extracted note block(s) flagged for manual semantic review |

## Manual semantic review still required

Automated PASS does **not** freeze the corpus. Before admission to downstream datasets, a human must review:

1. The start and end boundary sample for each of the 13 works.
2. The deterministic extracted-note samples for every source with note blocks.
3. Every automatically flagged suspicious note block included in those samples.

Checklist: `results/post_normalization_validation/manual_review_checklist_v0.1.csv`

## Gate

**AUTOMATED GATE PASSED:** no critical automated failure was detected. Complete the manual boundary/note review before declaring normalized corpus v0.1 verified.
